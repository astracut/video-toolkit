"""groups.py: components -> AstraCut groups (compound clips: the same thing as Cmd/Ctrl+G and the CLI "group").

AstraCut has one grouping feature: a group is a compound clip (Project::create_group, compound.rs). The old flat
`group` field on clips/texts (Project::group_items, the timeline group bars) is legacy and is never written here.

structure "groups" (plan default): every component becomes one AstraCut group, created by plan.py's runner as the
LAST step, after every add / set / key / @ptr command (grouping moves the members into /compounds/N/contents):
  component = a labelled shot-local rig with >= 2 members (rig "group": false opts out, "group": true opts in an
              unlabelled or plan-level rig), a HUD rig ("parent": "@camera.front"), a split text (its words / chars /
              lines), a counter (its value parts). Components inside components are nested groups (inner first).
Recipe (probe-verified on AstraCut, research groups/):
  1. ["group", member ids..., inner group clip ids...] -> {"group": gid}
  2. the group's own timeline /motion = {"layer_camera": false, nulls, parents}: what enter_group copied in (camera,
     rack, shot root: applied inside AND outside = wrong) is dropped. Kept inside: only the nulls between a member and
     the group boundary (parent cut at the boundary; 2D poses only, so the flat child reproduces them exactly), and a
     per-frame "depth" null for members with position_z != 0 (parallax, Variant A: zoom/x/y/rotation keys that
     reproduce the parent-timeline mapping exactly; the member keeps its z, so the inside order follows z)
  3. /motion/parents/<gid> = the component's own null (its tip chain level): primary motion, pivot, z, tilt and the
     camera stay on the null chain OUTSIDE, so the whole group moves in 3D like the members did. A group draws as ONE
     layer at its clip's depth: a top-level flat group whose members are off z 0 hangs on a "sort" null instead (child
     of the component null, per-frame z zs/4.5 + zoom 1 - zs/4.5 = the plane of a layer at z zs; zs = its back-most
     visible member's z), so a counter at z 0.015 still draws over its card plate at z 0
  4. /assets/<i>/duration = the clip duration as saved (else ungroup refuses: "Reset the compound clip's trim")
  5. /timeline_names/<gid>, /assets/<i>/name, child /name = "S{n} · {label}"
  6. the child's tracks / assets are pruned to the used ones (a clone carries every track and asset)
  7. equal depths draw in track order: the group clip moves to a new "Groups" track above / below the layers its
     members drew above / below with structure "nulls" (order_checks -> spec "order"; inner groups right after they
     are made, before the outer group copies the track order); a texts-only group goes on top of every clip track
     (its texts drew after every clip). Orders no track can give are WARNs.
Members that cannot be exact inside a group stay outside it, on their own null (INFO): blur_motion members (the
child timeline has no lens shutter), members whose chain to the boundary has z / tilt, or moves under a lens shutter
(the move would lose its blur), members that would leave the group canvas (a group renders into a W x H raster:
clipped), track-matte links that cross the boundary, glass backdrop effects (pen_clip). Nested groups whose chain has
z / tilt (or moves under a shutter), whose content leaves the outer canvas, or (flat) whose members are off z 0 stay
top-level groups on their own null.

Geometry: Scene is a port of motion.rs world()/view()/plane()/depth() and camera.rs Rig::view over the motion data as
written (null ids or names). plan_groups() computes the depth keys with it; simulate() emulates create_group /
enter_group and evaluates the written child timelines again, so tests can prove the picture is unchanged."""
import copy
import json
import math

import numpy as np

P = None          # plan module (bind)


def bind(plan_module):
    global P
    P = plan_module


# ---------------------------------------------------------------- AstraCut geometry port (motion.rs, camera.rs, model.rs)
MAX_CLIP_DEPTH = 4.0
FIELDS = ("zoom", "x", "y", "z", "pitch", "yaw", "rotation")
DEF = dict(zoom=1.0, x=0.0, y=0.0, z=0.0, pitch=0.0, yaw=0.0, rotation=0.0)
TOL_SIM = 1e-7        # non-similarity residue (relative) above which a depth null cannot be exact


def depth_scale(z):
    f = MAX_CLIP_DEPTH + 0.5
    return f / (f - max(-MAX_CLIP_DEPTH, min(MAX_CLIP_DEPTH, z)))


def bez(c, x):
    """penmask bezier_progress (x control points clamped to [0, 1], bisection)."""
    if not c:
        return x
    x1, y1, x2, y2 = c
    x1, x2 = min(max(x1, 0.0), 1.0), min(max(x2, 0.0), 1.0)
    x = min(max(x, 0.0), 1.0)
    lo, hi = 0.0, 1.0
    for _ in range(40):
        m = (lo + hi) / 2
        bx = 3 * (1 - m) ** 2 * m * x1 + 3 * (1 - m) * m * m * x2 + m ** 3
        lo, hi = (m, hi) if bx < x else (lo, m)
    m = (lo + hi) / 2
    return 3 * (1 - m) ** 2 * m * y1 + 3 * (1 - m) * m * m * y2 + m ** 3


def cam_at(pose, t):
    """Camera::at: whole-pose keys (missing fields = defaults), one curve per segment, hold outside the keys."""
    pose = pose or {}
    keys = pose.get("keys") or []
    if not keys:
        return {f: pose.get(f, DEF[f]) for f in FIELDS}
    kk = [{**DEF, **k} for k in keys]
    up = sum(1 for k in kk if k["time"] <= t)
    if up == 0:
        return {f: kk[0][f] for f in FIELDS}
    if up == len(kk):
        return {f: kk[-1][f] for f in FIELDS}
    a, b = kk[up - 1], kk[up]
    p = (t - a["time"]) / max(b["time"] - a["time"], 1e-9)
    p = bez(a.get("curve"), p)
    return {f: a[f] + (b[f] - a[f]) * p for f in FIELDS}


def _rot(pitch, yaw, roll):
    a, b, c = map(math.radians, (pitch, yaw, roll))
    rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return rx @ ry @ rz


def _T(x, y, z):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


class Scene:
    """motion.rs over one timeline's /motion (+ its /camera): world, view, plane, depth. Ids are str (null ids or
    plan.py null names); parents map layer id -> null id."""

    def __init__(self, W, H, motion, camera=None):
        motion = motion or {}
        self.W, self.H = W, H
        self.hx, self.hy, self.hz = W / 2, H / 2, 2.0 * max(W, H, 1)
        self.lc = bool(motion.get("layer_camera", False))
        self.rig = {"focal_mm": 72.0, **(motion.get("rig") or {})}
        cp = motion.get("camera_parent")
        self.cp = None if cp is None else str(cp)
        self.nulls = {str(k): v for k, v in (motion.get("nulls") or {}).items()}
        self.parents = {str(k): (None if v is None else str(v)) for k, v in (motion.get("parents") or {}).items()}
        self.camera = camera or {}
        self._w = {}

    def world(self, parent, t):
        if parent is None:
            return np.eye(4)
        key = (parent, t)
        if key in self._w:
            return self._w[key]
        m, n = np.eye(4), parent
        for _ in range(64):
            if n is None or n not in self.nulls:
                break
            nd = self.nulls[n]
            k = cam_at(nd.get("pose"), t)
            loc = _T(k["x"] * self.hx, k["y"] * self.hy, -k["z"] * self.hz)
            r = np.eye(4)
            r[:3, :3] = _rot(k["pitch"], k["yaw"], k["rotation"])
            s = np.diag([min(max(k["zoom"], 0.05), 50.0)] * 3 + [1.0])
            m = (loc @ r @ s) @ m
            p = nd.get("parent")
            n = None if p is None else str(p)
        self._w[key] = m
        return m

    def rig_view(self, t):
        k = cam_at(self.camera, t)
        sx, cx = math.sin(math.radians(k["pitch"])), math.cos(math.radians(k["pitch"]))
        sy, cy = math.sin(math.radians(k["yaw"])), math.cos(math.radians(k["yaw"]))
        sz, cz = math.sin(math.radians(k["rotation"])), math.cos(math.radians(k["rotation"]))
        right = np.array([cy * cz + sy * sx * sz, cx * sz, -sy * cz + cy * sx * sz])
        down = np.array([-cy * sz + sy * sx * cz, cx * cz, sy * sz + cy * sx * cz])
        fwd = np.array([sy * cx, -sx, cy * cx])
        zoom, dist = max(k["zoom"], 0.001), max(1.0 - k["z"], 0.001)
        f = self.rig["focal_mm"] / 72.0
        zoom *= f
        dist *= f
        axis = np.array([0, 0, 1.0]) if self.rig.get("one_node") else fwd
        eye = np.array([k["x"] * self.hx, k["y"] * self.hy, 0.0]) - axis * (dist * self.hz)
        a = np.eye(4)
        a[:3, :3] = np.vstack([right, down, fwd])
        return a @ _T(*(-eye)), zoom

    def view_of(self, parent, t):
        """(view, zoom) of a layer parented to `parent` (None = unparented)."""
        if not self.lc:
            return _T(0, 0, self.hz) @ self.world(parent, t), 1.0
        orbit, zoom = self.rig_view(t)
        if parent == self.cp:
            rel = np.eye(4)
        elif self.cp is not None:
            rel = np.linalg.inv(self.world(self.cp, t)) @ self.world(parent, t)
        else:
            rel = self.world(parent, t)
        return orbit @ rel, zoom

    def plane_of(self, parent, t, z, parented=True):
        """motion.rs plane(): 3x3 pixel homography of a layer already projected by project_depth."""
        if not self.lc and not parented:
            return np.eye(3)
        view, zoom = self.view_of(parent, t)
        k = 1.0 / depth_scale(z)
        lift = _T(-self.hx * k, -self.hy * k, self.hz * (k - 1)) @ np.diag([k, k, k, 1.0])
        pm = np.zeros((4, 4))
        pm[0, 0] = zoom
        pm[1, 1] = zoom
        pm[0, 2] = self.hx / self.hz
        pm[1, 2] = self.hy / self.hz
        pm[3, 2] = 1 / self.hz
        m = pm @ view @ lift
        idx = [0, 1, 3]
        return m[np.ix_(idx, idx)] / k

    def plane(self, lid, t, z):
        lid = str(lid)
        return self.plane_of(self.parents.get(lid), t, z, parented=lid in self.parents)

    def depth_of(self, parent, t, z):
        view, _ = self.view_of(parent, t)
        zz = self.hz * (1.0 / depth_scale(z) - 1.0)
        return -(view[2, 2] * zz + view[2, 3]) / self.hz


def similarity(g, hx, hy):
    """3x3 homography -> (sigma, theta deg, tau (2,), residue): g(q) = c + sigma R(theta) (q - c) + tau, c = centre."""
    g = g / g[2, 2]
    a, b = (g[0, 0] + g[1, 1]) / 2, (g[1, 0] - g[0, 1]) / 2
    s = math.hypot(a, b)
    th = math.atan2(b, a)
    res = max(abs(g[0, 0] - g[1, 1]), abs(g[1, 0] + g[0, 1])) / max(s, 1e-12) + (abs(g[2, 0]) * hx + abs(g[2, 1]) * hy)
    c = np.array([hx, hy])
    tau = g[:2, 2] - (c - g[:2, :2] @ c)
    return s, math.degrees(th), tau, res


def depth_null_key(g, z, hx, hy):
    """Variant A: the pose (zoom, x, y, rotation) of a null inside a flat child (layer_camera off) under which a layer
    at position_z = z is drawn through the similarity g (child-canvas px of its project_depth pose -> group canvas px)."""
    s, th, tau, res = similarity(g, hx, hy)
    k = 1.0 / depth_scale(z)
    zoom = s / (k - s * (k - 1))
    tn = tau * (1 + zoom * (k - 1))
    return {"zoom": zoom, "x": tn[0] / hx, "y": tn[1] / hy, "rotation": th}, res


# ---------------------------------------------------------------- compile side: which layers go into which group
def _null_flat(nd):
    """True when a null's pose (rest and keys) has no z, pitch or yaw: a 2D similarity, exact inside a flat child."""
    pose = nd.get("pose") or {}
    for src in [pose] + list(pose.get("keys") or []):
        if any(abs(src.get(k, 0.0) or 0.0) > 1e-12 for k in ("z", "pitch", "yaw")):
            return False
    return True


def _null_moving(nd):
    """True when a null's pose changes over time (keys with differing values in any field)."""
    ks = (nd.get("pose") or {}).get("keys") or []
    if len(ks) < 2:
        return False
    kk = [{**DEF, **k} for k in ks]
    return any(len({round(float(k[f]), 12) for k in kk}) > 1 for f in FIELDS)


def parent_motion(entry):
    """The parent timeline's /motion with plan.py null names as ids (what execute() writes, before the ids)."""
    nulls = {n: {"pose": v["pose"], **({"parent": v["_parent"]} if v.get("_parent") else {})}
             for n, v in entry["nulls"].items()}
    m = dict(entry["motion"])
    m["nulls"] = nulls
    m["parents"] = dict(entry["parents"])
    if entry.get("camera_parent"):
        m["camera_parent"] = entry["camera_parent"]
    return m


def quad2d(plan, rec, t):
    """Member corner points (4 corners + centre) in canvas px after its 2D pose and project_depth (rest box, rotation;
    tilt and stretch ignored): identical in both structures, so only the plane chain differs."""
    hx, hy = plan.W / 2, plan.H / 2
    z = rec.val("position_z", t)
    kd = depth_scale(z)
    px, py = rec.val("position_x", t) * kd, rec.val("position_y", t) * kd
    w, h = rec.wsize if rec.wsize else (0.0, 0.0)
    s = rec.val("scale", t) / (rec.base_vals.get("scale", 1.0) or 1.0) * kd
    r = math.radians(rec.val("rotation", t))
    c, sn = math.cos(r), math.sin(r)
    cx, cy = hx * (1 + px), hy * (1 + py)
    pts = []
    for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2), (0, 0)):
        dx, dy = dx * s, dy * s
        pts.append((cx + c * dx - sn * dy, cy + sn * dx + c * dy))
    return pts, z


def _apply(hm, pts):
    out = []
    for q in pts:
        v = hm @ np.array([q[0], q[1], 1.0])
        out.append((v[0] / v[2], v[1] / v[2]) if abs(v[2]) > 1e-12 else (float("nan"), float("nan")))
    return np.array(out)


def plan_groups(plan, recs, nulls, parents, rigs, effects, entry, names):
    """structure "groups": the group specs execute() runs (creation order: inner first). Each spec:
    {"name", "key", "members": [layer binds], "inner": [spec index], "parent": null name the group clip hangs on,
     "keep": {null name: kept parent name | None}, "member_parent": {bind: null name | "#k"},
     "inner_parent": {spec index: null name | None}, "depth": [{"name", "z", "keys": [[f, zoom, x, y, rot], ...]}],
     "f0", "f1"}. INFO lines for members left outside, WARN for depth interleaving."""
    if getattr(plan, "structure_mode", None) != "groups":
        return []
    F, W, H = plan.F, plan.W, plan.H
    hx, hy = W / 2, H / 2
    PP = plan.p
    sids = {s["id"]: i for i, s in enumerate(PP["shots"])}
    rbase = getattr(plan, "_rig_base", {})
    roots = getattr(plan, "_shot_roots", set())

    def up(n):
        return (nulls.get(n) or {}).get("_parent")

    # ---- component rigs
    comps = {}
    for rk, r in rigs.items():
        if "chain_of" in r or rk in roots:
            continue
        spec = r.get("spec") or {}
        flag = spec.get("group", r.get("group"))
        if flag is False:
            continue
        label = spec.get("label") or r.get("label")
        local = "/" in rk and rk.split("/", 1)[0] in sids
        if flag is not True and not (label and (local or r.get("hud"))):
            continue
        comps[rk] = {"tip": r["levels"][-1], "levels": list(r["levels"]), "name": r.get("display") or rk}

    def enclosing(n, path=()):
        """Walk up from null n: (component whose tip is on the way, nulls passed before it) | (None, path)."""
        path = list(path)
        while n is not None:
            b = rbase.get(n, n)
            if b in comps:
                if n == comps[b]["tip"]:
                    return b, path
                return False, path       # on a non-tip chain level of a component: its own moves would be skipped
            path.append(n)
            n = up(n)
        return None, path

    by = {r.lid: r for r in recs}
    order = {r.lid: i for i, r in enumerate(recs)}

    # ---- units: components, split texts, counters
    units = {}
    for rk, c in comps.items():
        units["rig:" + rk] = {"key": "rig:" + rk, "name": c["name"], "B": c["tip"], "kind": "rig", "members": {},
                              "rig": rk}

    def src_of(rec):
        L = rec.L
        if "_ctr" in L:
            return "counter", str(L["_ctr"]["id"])
        if "_word" in L and "." in str(L["id"]):
            return "split", str(L["id"]).rsplit(".", 1)[0]
        return None, None
    parts = {}
    for rec in recs:
        k, src = src_of(rec)
        if k and rec.kind == "text":
            parts.setdefault((rec.sid, k, src), []).append(rec)
    split_of = {}
    for (sid, k, src), grp in parts.items():
        if k == "split":
            grp = grp + [r for r in recs if r.sid == sid and r.kind == "text" and str(r.L["id"]) == src and "_word" not in r.L]
        pars = {parents.get(r.lid) for r in grp}
        if len(grp) < 2 or len(pars) != 1:
            continue
        B = pars.pop()
        n = sids[sid] + 1
        lab = P.layer_label(dict(grp[0].L, id=src, label=grp[0].L.get("label")))
        comp = getattr(grp[0], "component", None)
        cl = None
        if comp and comp in comps:
            cl = (rigs[comp].get("spec") or {}).get("label") or comp.split("/", 1)[-1]
        head = f"S{n} · {cl} · {lab}" if cl and k == "split" else f"S{n} · {lab}"
        if k == "split":
            tail = str(next((r for r in grp if "_word" in r.L), grp[0]).L["id"]).rsplit(".", 1)[-1][:1]
            noun = {"c": "글자", "l": "줄"}.get(tail, "단어")
        else:
            noun = "카운터"
        key = f"{k}:{sid}.{src}"
        units[key] = {"key": key, "name": f"{head} · {noun} {len(grp)}", "B": B, "kind": k, "members": {}}
        for r in grp:
            split_of[r.lid] = key

    notes = {}

    def note(u, lid, why):
        notes.setdefault((u, why), []).append(lid)

    # ---- assign every layer to its innermost unit
    pen = set()
    for b in effects or []:
        pc = b.get("pen_clip")
        if isinstance(pc, str) and pc.startswith("@clip:"):
            pen.add(pc[6:])
    flat_ok = {n: _null_flat(nd) for n, nd in nulls.items()}
    # lens shutter: AstraCut integrates camera + parent-null motion over the shutter only in a layer_camera timeline.
    # A group's own timeline has none, so a null that MOVES inside a group would lose its shutter blur: under a shutter
    # such members stay outside (on their null) and such nested groups stay top-level (their null chain outside).
    shutter = bool((plan.lens.get("shutter") or 0) > 0 and (entry.get("motion") or {}).get("layer_camera"))
    moving = {n for n, nd in nulls.items() if shutter and _null_moving(nd)}
    assign = {}           # lid -> (unit key, path)
    for rec in recs:
        lid = rec.lid
        par = parents.get(lid)
        if par is None:
            continue
        if lid in split_of:
            assign[lid] = (split_of[lid], [])
            continue
        owner, path = enclosing(par)
        if not owner:
            continue
        assign[lid] = ("rig:" + owner, path)

    # track-matte links: a source and every consumer go into the same group or all stay outside
    links = []
    for rec in recs:
        tm = (rec.extra or {}).get("track_matte") if isinstance(getattr(rec, "extra", None), dict) else None
        src = (tm or {}).get("source")
        if isinstance(src, str) and src.startswith("@clip:"):
            links.append((rec.lid, src[6:]))
    root = {}

    def find(a):
        root.setdefault(a, a)
        while root[a] != a:
            root[a] = root[root[a]]
            a = root[a]
        return a
    for a, b in links:
        root[find(a)] = find(b)
    sets = {}
    for a, b in links:
        for x in (a, b):
            sets.setdefault(find(x), set()).add(x)
    for s in sets.values():
        us = {assign[x][0] for x in s if x in assign}
        sp = [u for u in us if not u.startswith("rig:")]
        if sp and all(parents.get(x) == units[sp[0]]["B"] for x in s):      # rise-blur mask joins its split text
            for x in s:
                assign[x] = (sp[0], [])
            continue
        if len(us) == 1 and all(x in assign for x in s):
            continue
        for x in s:
            if x in assign:
                note(assign[x][0], x, "track matte crosses the group boundary")
                assign.pop(x)

    # exclusions that keep a member exact by leaving it on its null outside the group
    scene = Scene(W, H, parent_motion(entry), entry.get("camera"))
    cache = {}

    def plane_p(par, f, z):
        key = (par, f, round(z, 12))
        if key not in cache:
            cache[key] = scene.plane_of(par, f / F, z, parented=par is not None)
        return cache[key]

    for lid in list(assign):
        u, path = assign[lid]
        rec = by[lid]
        why = None
        if rec.L.get("blur_motion") and getattr(rec, "motion_null", None):
            why = "blur_motion (the group's own timeline has no lens shutter)"
        elif lid in pen:
            why = "glass backdrop effect (pen_clip) points at it"
        elif any(not flat_ok.get(n, True) for n in path):
            why = "its null chain inside the group has z / tilt"
        elif any(n in moving for n in path):
            why = "its null inside the group moves: a group's own timeline has no lens shutter, the move would lose its blur"
        if why:
            note(u, lid, why)
            assign.pop(lid)

    def zkeyed(rec):
        lst = rec.chk.get("position_z") or []
        return len({round(v, 12) for _, v, _ in lst}) > 1

    def zstatic(rec):
        lst = rec.chk.get("position_z") or []
        return lst[0][1] if lst else (rec.base_vals.get("position_z", 0.0) or 0.0)

    def zfn(rec):
        return zkeyed(rec) or abs(zstatic(rec)) > 1e-12

    def life(rec):
        f0, f1 = round(rec.c0 * F), round(rec.c1 * F)
        return f0, max(f0, f1)

    def canvas_ok(lid, B, step=2, zs=None):
        """The member stays inside the group canvas [0, W] x [0, H] (a group renders into its own raster) and its
        mapping into the canvas is a similarity (exact through a depth null). zs(f) = the group clip's sort depth
        (its plane is that of a layer at z = zs on B), None = 0."""
        rec = by[lid]
        par = parents.get(lid)
        f0, f1 = life(rec)
        for f in list(range(f0, f1, step)) + [max(f0, f1 - 1)]:
            t = f / F
            if rec.val("opacity", t) <= 0.01:
                continue
            pts, z = quad2d(plan, rec, t)
            ho = plane_p(par, f, z)
            m = plane_p(B, f, zs(f) if zs else 0.0)
            try:
                g = np.linalg.inv(m) @ ho
            except np.linalg.LinAlgError:
                return "its group plane is degenerate"
            if abs(z) > 1e-12 or par != B or zs:
                _, _, _, res = similarity(g, hx, hy)
                if res > TOL_SIM:
                    return "its depth cannot be reproduced inside the group (not a similarity)"
            q = _apply(g, pts)
            if not np.all(np.isfinite(q)):
                return "behind the eye"
            if rec.wsize and (q[:4, 0].min() < -0.5 or q[:4, 0].max() > W + 0.5 or q[:4, 1].min() < -0.5 or q[:4, 1].max() > H + 0.5):
                return f"it leaves the group canvas at f{f} (a group renders into a {W}x{H} raster: clipped)"
        return None

    def vis(rec, f):
        f0, f1 = life(rec)
        return f0 <= f < f1 and rec.val("opacity", f / F) > 0.01

    def sort_track(lids, f0, f1):
        """The sort depth of a flat group (members straight on its null): per frame the z of its back-most visible
        member, held across gaps. A group draws as ONE layer at its clip's depth; at z 0 it would sort behind every
        layer its z-raised members covered (a counter at z 0.015 over its card plate at z 0). None = 0 throughout."""
        mem = [by[l] for l in lids]
        out, last = {}, None
        for f in range(f0, f1 + 1):
            zz = [r.val("position_z", f / F) for r in mem if vis(r, f)]
            if zz:
                last = min(zz)
            out[f] = last
        first = next((v for v in out.values() if v is not None), 0.0)
        for f in out:
            if out[f] is not None:
                break
            out[f] = first
        return out if out and max(abs(v) for v in out.values()) > 1e-12 else None

    def zs_fn(zt):
        """sort depth at a (fractional) frame: linear between the per-frame keys, held outside them."""
        if not zt:
            return None
        lo, hi = min(zt), max(zt)

        def at(ff):
            a = min(max(math.floor(ff), lo), hi)
            b = min(a + 1, hi)
            u_ = min(max(ff - a, 0.0), 1.0)
            return zt[a] + (zt[b] - zt[a]) * u_
        return at

    for lid in list(assign):
        u, path = assign[lid]
        why = canvas_ok(lid, units[u]["B"])
        if why:
            note(u, lid, why)
            assign.pop(lid)
    # matte partners of an excluded member leave too
    for s in sets.values():
        if any(x not in assign for x in s) and any(x in assign for x in s):
            for x in s:
                if x in assign:
                    note(assign[x][0], x, "track matte partner stays outside")
                    assign.pop(x)

    # ---- nesting: a unit inside another unit (its chain to the outer boundary must be 2D)
    for key, u in units.items():
        if u["kind"] == "rig":
            c = comps[u["rig"]]
            owner, path = enclosing(up(c["levels"][0]), path=c["levels"][::-1])
        else:
            owner, path = enclosing(u["B"])
        u["owner"] = ("rig:" + owner) if owner else None
        u["path"] = path if owner else []
        if owner and any(not flat_ok.get(n, True) for n in path):
            plan.info.append(f"group {u['name']}: stays a top-level group (its null chain inside {units['rig:' + owner]['name']} "
                             f"has z / tilt)")
            u["owner"], u["path"] = None, []
        elif owner and any(n in moving for n in path):
            plan.info.append(f"group {u['name']}: stays a top-level group (its null moves inside {units['rig:' + owner]['name']}; "
                             f"lens shutter: a group's own timeline has none, the move keeps its blur on the null outside)")
            u["owner"], u["path"] = None, []
    for lid, (u, path) in assign.items():
        units[u]["members"][lid] = path

    # a nested flat unit whose members are not at z 0 would sort at z 0 inside the outer group (its clip carries no
    # depth there): it stays a top-level group, where its clip sorts at its members' z (sort null, below)
    for k, u in units.items():
        if u["owner"] and u["members"] and not any(u["members"].values()) \
                and not any(v["owner"] == k for v in units.values()):
            lv = [life(by[l]) for l in u["members"]]
            if sort_track(list(u["members"]), min(a for a, _ in lv), max(b for _, b in lv)):
                plan.info.append(f"group {u['name']}: stays a top-level group (its members' z is not 0: nested, it would "
                                 f"sort at z 0 inside {units[u['owner']]['name']})")
                u["owner"], u["path"] = None, []

    # dissolve units with < 2 items: members move up to the enclosing unit (path extended) or stay outside
    for _ in range(64):
        cnt = {k: len(u["members"]) for k, u in units.items()}
        for k, u in units.items():
            if u["owner"] in units:
                cnt[u["owner"]] += 1
        bad = [k for k, u in units.items() if cnt[k] < 2]
        if not bad:
            break
        k = bad[0]
        u = units.pop(k)
        for kk, v in units.items():
            if v["owner"] == k:
                v["owner"], v["path"] = u["owner"], (v["path"] + u["path"]) if u["owner"] else []
        if u["owner"] in units:
            for lid, path in u["members"].items():
                if canvas_ok(lid, units[u["owner"]]["B"]) is None:
                    units[u["owner"]]["members"][lid] = path + u["path"]

    # nested units whose content leaves the outer canvas stay top-level
    def all_members(k):
        out = list(units[k]["members"])
        for kk, v in units.items():
            if v["owner"] == k:
                out += all_members(kk)
        return out
    for k, u in units.items():
        if u["owner"] in units:
            bad = next((w for w in (canvas_ok(lid, units[u["owner"]]["B"], step=3) for lid in all_members(k)) if w), None)
            if bad:
                plan.info.append(f"group {u['name']}: stays a top-level group (inside {units[u['owner']]['name']} {bad})")
                u["owner"], u["path"] = None, []

    # ---- creation order (deepest first) and specs
    def level(k):
        d, o = 0, units[k]["owner"]
        while o in units and d < 16:
            d += 1
            o = units[o]["owner"]
        return d
    keys = sorted(units, key=lambda k: (-level(k), min([order.get(l, 1 << 30) for l in all_members(k)] or [0])))
    idx = {k: i for i, k in enumerate(keys)}
    specs = []
    span = {}
    for k in keys:
        u = units[k]
        inner = [kk for kk in keys if units[kk]["owner"] == k]
        f0 = min([life(by[l])[0] for l in u["members"]] + [span[kk][0] for kk in inner])
        f1 = max([life(by[l])[1] for l in u["members"]] + [span[kk][1] for kk in inner])
        span[k] = (f0, f1)
        # sort depth: a top-level flat group (members straight on B, no inner groups) whose members are not at z 0
        # hangs its clip on a "sort" null = a layer at z = zs on B (z zs/4.5, zoom 1 - zs/4.5), so the group sorts at
        # its members' depth; every member then gets a depth null (the group plane is no longer B's z 0 plane)
        zt = None
        if u["owner"] is None and u["B"] is not None and not inner and not any(u["members"].values()):
            zt = sort_track(list(u["members"]), f0, f1)
            if zt:
                bad = next((w for w in (canvas_ok(l, u["B"], zs=zs_fn(zt)) for l in u["members"]) if w), None)
                if bad:
                    plan.info.append(f"group {u['name']}: sorts at its null's z 0, not its members' z (at their z a "
                                     f"member: {bad})")
                    zt = None
        zf = zs_fn(zt) or (lambda ff: 0.0)
        need = (lambda rec: True) if zt else zfn
        keep, mpar, ipar, dn = {}, {}, {}, []
        for lid, path in u["members"].items():
            if path and not need(by[lid]):
                for n in path:
                    keep[n] = None
                mpar[lid] = path[0]
        for kk in inner:
            p = units[kk]["path"]
            for n in p:
                keep[n] = None
            ipar[str(idx[kk])] = p[0] if p else None
        for n in keep:
            keep[n] = up(n) if up(n) in keep else None
        # depth nulls (Variant A): one per (original parent, static z), one per member with z keys
        groups_z = {}
        for lid in sorted(u["members"], key=lambda l: order[l]):
            rec = by[lid]
            if not need(rec):
                continue
            if zkeyed(rec):     # z keys: one null per lane of members that never overlap in time (counter parts)
                lanes = groups_z.setdefault((parents.get(lid), None), [])
                lane = next((ln for ln in lanes if life(by[ln[-1]])[1] <= life(rec)[0]), None)
                if lane is None:
                    lanes.append([lid])
                else:
                    lane.append(lid)
            else:
                groups_z.setdefault((parents.get(lid), round(zstatic(rec), 9)), [[]])[0].append(lid)
        for (par, z), lanes in groups_z.items():
            for lids in lanes:
                rec = by[lids[0]]
                keys_ = []      # keys over the members' lives only (a null holds its first / last key outside them)
                cur = None
                for f in range(min(life(by[l])[0] for l in lids), max(life(by[l])[1] for l in lids) + 1):
                    act = rec
                    if z is None:       # z keys: the lane member shown at f (a switch holds, then jumps)
                        act = next((by[l] for l in lids if life(by[l])[0] <= f < life(by[l])[1]), None) or cur or rec
                    pts = [(f, act)] if act is cur or cur is None else [(f - 1e-3, cur), (f, act)]
                    cur = act
                    for ff, rr in pts:
                        zz = rr.val("position_z", min(ff, life(rr)[1]) / F)
                        g = np.linalg.inv(plane_p(u["B"], ff, zf(ff))) @ plane_p(par, ff, zz)
                        kd, _ = depth_null_key(g, zz, hx, hy)
                        keys_.append([ff, round(kd["zoom"], 12), round(kd["x"], 12), round(kd["y"], 12),
                                      round(kd["rotation"], 10)])
                keys_ = [k_ for i_, k_ in enumerate(keys_)      # constant runs collapse (linear between keys)
                         if i_ in (0, len(keys_) - 1) or not (keys_[i_ - 1][1:] == k_[1:] == keys_[i_ + 1][1:])]
                lab = f"{z:+.3g}" if z is not None else P.layer_label(rec.L) + (" …" if len(lids) > 1 else "")
                dn.append({"name": f"{u['name']} · 깊이 {lab}", "z": z, "keys": keys_})
                for lid in lids:
                    mpar[lid] = f"#{len(dn) - 1}"
        sort = None
        if zt:      # per-frame keys, constant runs collapsed (linear between keys = the per-frame values)
            fr = sorted(zt)
            sort = [[f, round(zt[f], 12)] for i, f in enumerate(fr)
                    if i in (0, len(fr) - 1) or not (zt[fr[i - 1]] == zt[f] == zt[fr[i + 1]])]
        texts = all(by[l].kind == "text" for l in u["members"]) and all(specs[idx[kk]]["texts"] for kk in inner)
        specs.append({"name": u["name"], "key": k, "members": sorted(u["members"], key=lambda l: order[l]),
                      "inner": [idx[kk] for kk in inner], "parent": u["B"], "keep": keep, "member_parent": mpar,
                      "inner_parent": ipar, "depth": dn, "sort": sort, "order": [], "texts": texts, "f0": f0, "f1": f1})
    for (u, why), lids in sorted(notes.items(), key=lambda x: str(x[0])):
        nm = units[u]["name"] if u in units else u.split(":", 1)[-1]
        plan.info.append(f"group {nm}: {', '.join(sorted(lids)[:6])}{' …' if len(lids) > 6 else ''} stay"
                         f"{'s' if len(lids) == 1 else ''} outside on {'its' if len(lids) == 1 else 'their'} null ({why})")
    order_checks(plan, specs, by, parents, plane_p, scene)
    if specs:
        plan.info.append(f"structure groups: {len(specs)} AstraCut group(s) (compound clips, created last, inner first): "
                         + ", ".join(f"{g['name']} ({len(g['members'])}{' + ' + str(len(g['inner'])) + ' inner' if g['inner'] else ''})"
                                     for g in specs[:12]) + (" …" if len(specs) > 12 else ""))
    return specs


def sort_at(g, f):
    """A spec's sort depth (z of its sort null as a layer depth) at frame f (0 without a sort null)."""
    ks = g.get("sort")
    if not ks:
        return 0.0
    if f <= ks[0][0]:
        return ks[0][1]
    for (fa, za), (fb, zb) in zip(ks, ks[1:]):
        if f <= fb:
            return za + (zb - za) * (f - fa) / max(fb - fa, 1e-9)
    return ks[-1][1]


def sort_pose(g, F, start=0.0):
    """The sort null's pose: a layer at z = zs is a null at z zs/4.5 with zoom 1 - zs/4.5 (motion.rs plane lift)."""
    ks = [{"time": round(f / F - start, 9), "zoom": 1.0 - z / 4.5, "x": 0.0, "y": 0.0, "z": z / 4.5, "rotation": 0.0}
          for f, z in g["sort"]]
    pose = {k: ks[0][k] for k in ("zoom", "x", "y", "z", "rotation")}
    if len(ks) > 1:
        pose["keys"] = ks
    return pose


def order_checks(plan, specs, by, parents, plane_p, scene, step=2):
    """A top-level group draws as ONE layer at its clip's depth (its null at z 0, or the sort null). For every outside
    layer / other group that overlaps a member on screen, compare the draw order with structure "nulls" (each member at
    its own depth; equal depths keep the authored order, texts after clips):
      - different depths, other order -> WARN (a group sorts at one depth);
      - equal depth with a loose text -> the text draws above the group clip (texts after clips): WARN if it was below;
      - equal depth with a clip / another group clip -> the track order decides: spec "order" gets ("above" | "below",
        {"lid"} | {"group": i}) for run_groups to place the group clip's track (WARN when members were on both sides)."""
    F = plan.F
    inner_of = {j for g in specs for j in g["inner"]}
    top = [i for i in range(len(specs)) if i not in inner_of]

    def leaves(i):
        return list(specs[i]["members"]) + [l for j in specs[i]["inner"] for l in leaves(j)]
    owner = {l: i for i in top for l in leaves(i)}
    sources = set()
    for r in by.values():
        tm = (r.extra or {}).get("track_matte") if isinstance(getattr(r, "extra", None), dict) else None
        src = (tm or {}).get("source")
        if isinstance(src, str) and src.startswith("@clip:"):
            sources.add(src[6:])
    order = {lid: n for n, lid in enumerate(by)}
    drawn = [r for r in by.values() if r.wsize and r.lid not in sources]
    cache = {}

    def look(r, f):
        """(before sort key, screen bbox) of a visible layer at frame f, else None."""
        key = (r.lid, f)
        if key not in cache:
            t = f / F
            out = None
            if round(r.c0 * F) <= f < round(r.c1 * F) and r.val("opacity", t) > 0.01:
                pts, z = quad2d(plan, r, t)
                q = _apply(plane_p(parents.get(r.lid), f, z), pts)
                if np.all(np.isfinite(q)):
                    d = scene.depth_of(parents.get(r.lid), t, z)
                    out = ((round(d * 1e9), 1 if r.kind == "text" else 0, order[r.lid]),
                           (q[:4, 0].min(), q[:4, 1].min(), q[:4, 0].max(), q[:4, 1].max()))
            cache[key] = out
        return cache[key]

    def gdepth(i, f):
        g = specs[i]
        return round(scene.depth_of(g["parent"], f / F, sort_at(g, f)) * 1e9)

    def hit(a, b):
        return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
    flips, ties = {}, {}
    for i in top:
        g = specs[i]
        mine = [by[l] for l in leaves(i) if l in by and by[l].wsize and l not in sources]
        for f in range(g["f0"], g["f1"] + 1, step):
            ml = [(r, look(r, f)) for r in mine]
            ml = [(r, v) for r, v in ml if v]
            if not ml:
                continue
            dg = gdepth(i, f)
            for o in drawn:
                j = owner.get(o.lid)
                if j == i or (j is not None and j < i):     # a group pair is checked once (from the earlier group)
                    continue
                vo = look(o, f)
                if not vo:
                    continue
                pairs = [(r, v[0] > vo[0]) for r, v in ml if hit(v[1], vo[1])]
                if not pairs:
                    continue
                do = vo[0][0] if j is None else gdepth(j, f)
                ref = ("lid", o.lid) if j is None else ("group", j)
                if do != dg:
                    after = dg > do
                    bad = next(((r, b) for r, b in pairs if b != after), None)
                    if bad:
                        flips.setdefault((i, ref), (f, bad[0].lid, o.lid, after))
                elif j is None and o.kind == "text":
                    bad = next((r for r, b in pairs if b), None)
                    if bad:
                        flips.setdefault((i, ref), (f, bad.lid, o.lid, False))
                else:
                    ties.setdefault((i, ref), set()).update(b for _, b in pairs)
    # nested: an inner group clip sits in its outer group's flat timeline at z 0 (no sort null there): against the outer
    # group's own members (their z) and its other inner groups. Ties keep the parent's track order of the moment the
    # outer group is made, so run_groups places each inner group clip right after creating it.
    for i, g in enumerate(specs):
        for j in g["inner"]:
            mine = [by[l] for l in leaves(j) if l in by and by[l].wsize and l not in sources]
            sibs = [("lid", m) for m in g["members"]] + [("group", k) for k in g["inner"] if k > j]
            for f in range(specs[j]["f0"], specs[j]["f1"] + 1, step):
                ml = [(r, look(r, f)) for r in mine]
                ml = [(r, v) for r, v in ml if v]
                if not ml:
                    continue
                for kind, ref in sibs:
                    if kind == "lid":
                        olist = [by[ref]] if by[ref].wsize and ref not in sources else []
                    else:
                        olist = [by[l] for l in leaves(ref) if l in by and by[l].wsize and l not in sources]
                    for o in olist:
                        vo = look(o, f)
                        if not vo:
                            continue
                        pairs = [(r, v[0] > vo[0]) for r, v in ml if hit(v[1], vo[1])]
                        if not pairs:
                            continue
                        zo = round(by[ref].val("position_z", f / F) * 1e9) if kind == "lid" else 0
                        key = (j, (kind, ref))
                        if zo != 0:
                            bad = next(((r, b) for r, b in pairs if b != (zo < 0)), None)
                            if bad:
                                flips.setdefault(key, (f, bad[0].lid, o.lid, zo < 0))
                        elif kind == "lid" and o.kind == "text":
                            bad = next((r for r, b in pairs if b), None)
                            if bad:
                                flips.setdefault(key, (f, bad.lid, o.lid, False))
                        else:
                            ties.setdefault(key, set()).update(b for _, b in pairs)
    # a member on a kept 2D null inside the group sorts at z 0 in the flat timeline (outside: its null's origin depth,
    # which a tilted component plane moves): against the other members only the authored order is left
    for i, g in enumerate(specs):
        kept = [l for l, pn in g["member_parent"].items() if not pn.startswith("#") and by[l].wsize and l not in sources]
        for a_ in kept:
            for f in range(g["f0"], g["f1"] + 1, step):
                va = look(by[a_], f)
                if not va:
                    continue
                for m in g["members"]:
                    vm = look(by[m], f) if m != a_ and by[m].wsize and m not in sources else None
                    if not vm or not hit(va[1], vm[1]):
                        continue
                    zm = round(by[m].val("position_z", f / F) * 1e9)
                    after = (0, va[0][1], va[0][2]) > (zm, vm[0][1], vm[0][2])
                    if (va[0] > vm[0]) != after and (a_, m) not in flips:
                        plan.warn.append(f"group {g['name']}: {a_} draws {'above' if after else 'below'} {m} inside the "
                                         f"group (f{f}); with structure \"nulls\" it drew {'below' if after else 'above'} "
                                         f"it (its null's origin depth): give it a z step, or the rig \"group\": false")
                        flips[(a_, m)] = None
    flips = {k: v for k, v in flips.items() if v is not None}
    for (i, ref), (f, m, o, after) in sorted(flips.items(), key=lambda x: str(x[0])):
        if ref[0] == "group":
            o = f"group {specs[ref[1]]['name']} ({o})"
        plan.warn.append(f"group {specs[i]['name']}: {o} now draws {'below' if after else 'above'} the whole group where it "
                         f"overlaps {m} (f{f}); with structure \"nulls\" it drew {'above' if after else 'below'} it. A group "
                         f"draws as one layer at one depth: put {o} on the component's rig (or into the same z range), "
                         f"or give the rig \"group\": false")
    for (i, ref), bs in sorted(ties.items(), key=lambda x: str(x[0])):
        name = ref[1] if ref[0] == "lid" else f"group {specs[ref[1]]['name']}"
        if len(bs) > 1:
            plan.warn.append(f"group {specs[i]['name']}: {name} sits between its members in the draw order at the same "
                             f"depth (above some, below others); the group clip draws on one side of it")
            continue
        above = bs.pop()        # the group's members drew above it
        if ref[0] == "lid":
            specs[i]["order"].append(["above" if above else "below", {"lid": ref[1]}])
        else:                   # place the later-created group relative to the earlier one
            specs[ref[1]]["order"].append(["below" if above else "above", {"group": i}])


# ---------------------------------------------------------------- runner side: the group's own timeline
def child_motion(g, copied, start, F, null_id, member_id, inner_id, alloc):
    """The /motion of a group's own timeline. copied = what enter_group copied in (keys already shifted by -start);
    null_id(name) / member_id(bind) / inner_id(spec index) -> ids (None = not created); alloc() -> a new null id."""
    cn = {str(k): v for k, v in ((copied or {}).get("nulls") or {}).items()}
    nulls, parents = {}, {}
    for name, pname in g["keep"].items():
        k = str(null_id(name))
        nd = copy.deepcopy(cn[k])
        nd.pop("parent", None)
        if pname:
            nd["parent"] = null_id(pname)
        nulls[k] = nd
    dids = []
    for d in g["depth"]:
        nid = alloc()
        ks = [{"time": round(f / F - start, 9), "zoom": z_, "x": x_, "y": y_, "rotation": r_} for f, z_, x_, y_, r_ in d["keys"]]
        pose = {k_: ks[0][k_] for k_ in ("zoom", "x", "y", "rotation")}
        if len(ks) > 1:
            pose["keys"] = ks
        nulls[str(nid)] = {"name": d["name"], "pose": pose}
        dids.append(nid)
    for lid, pn in g["member_parent"].items():
        mid = member_id(lid)
        if mid is None:
            continue
        parents[str(mid)] = dids[int(pn[1:])] if pn.startswith("#") else null_id(pn)
    for j, pn in g["inner_parent"].items():
        gid = inner_id(int(j))
        if gid is not None and pn:
            parents[str(gid)] = null_id(pn)
    m = {"layer_camera": False}
    if nulls:
        m["nulls"] = nulls
        m["parents"] = parents
    return m


def _find_clip(tracks, gid):
    for ti, tr in enumerate(tracks or []):
        for ci, c in enumerate(tr.get("clips", [])):
            if int(c["id"]) == int(gid):
                return c, f"/tracks/{ti}/clips/{ci}"
    raise RuntimeError(f"group clip {gid} not found on the timeline")


def run_groups(backend, groups, ids, nmap, F, log=print):
    """Create the groups (inner first) on the live editor (MCP) or the project file (headless). Returns
    {spec index: group clip id}. Runs after every other command: members move into /compounds/N/contents."""
    made, aids = {}, {}
    if not groups:
        return made
    try:
        n_comp = len(backend.get("/compounds") or [])
    except Exception:
        n_comp = 0
    js = lambda v: json.dumps(v, ensure_ascii=False, separators=(",", ":"))   # noqa: E731
    for gi, g in enumerate(groups):
        mem = [str(ids[lid]) for lid in g["members"] if lid in ids]
        inner = [str(made[j]) for j in g["inner"] if j in made]
        if len(mem) + len(inner) < 2:
            log(f"  group {g['name']}: fewer than 2 items, skipped")
            continue
        res = backend.batch([["group"] + mem + inner])[0]
        gid = int(res["group"] if isinstance(res, dict) else res)
        clip, clip_ptr = _find_clip(backend.get("/tracks"), gid)
        aid = clip["asset_id"]
        n = None
        try:
            if int(backend.get(f"/compounds/{n_comp}/asset_id")) == int(aid):
                n = n_comp
        except Exception:
            pass
        if n is None:
            comps = backend.get("/compounds") or []
            n = next(i for i, s in enumerate(comps) if int(s["asset_id"]) == int(aid))
            n_comp = len(comps) - 1
        n_comp += 1
        assets = backend.get("/assets") or []
        ai = next(i for i, a in enumerate(assets) if int(a["id"]) == int(aid))
        child = f"/compounds/{n}/contents"
        try:
            copied = backend.get(child + "/motion") or {}
        except Exception:
            copied = {}
        nxt = [int(backend.get(child + "/next_id"))]

        def alloc():
            nxt[0] += 1
            return nxt[0] - 1
        motion = child_motion(g, copied, float(clip["start"]), F, lambda nm: nmap[nm],
                              lambda lid: int(ids[lid]) if lid in ids else None, lambda j: made.get(j), alloc)
        sets = []
        if g["depth"]:
            sets.append(["set", child + "/next_id", str(nxt[0])])
        sets.append(["set", child + "/motion", js(motion)])
        if g.get("sort"):       # the group clip hangs on its sort null (child of the component null): sorts at zs
            sn = int(backend.get("/next_id"))
            nd = {"name": f"{g['name']} · 정렬", "pose": sort_pose(g, F)}
            if g["parent"] is not None:
                nd["parent"] = nmap[g["parent"]]
            sets += [["set", "/next_id", str(sn + 1)], ["set", f"/motion/nulls/{sn}", js(nd)],
                     ["set", f"/motion/parents/{gid}", str(sn)]]
        elif g["parent"] is not None:
            sets.append(["set", f"/motion/parents/{gid}", str(nmap[g["parent"]])])
        sets.append(["set", f"/assets/{ai}/duration", js(clip["duration"])])
        sets += [["set", f"/timeline_names/{gid}", js(g["name"])], ["set", f"/assets/{ai}/name", js(g["name"])],
                 ["set", child + "/name", js(g["name"])]]
        used = []
        try:          # prune: a group's timeline is a clone (every track and media asset of the project)
            ct = backend.get(child + "/tracks") or []
            ca = backend.get(child + "/assets") or []
            used = [t for t in ct if t.get("clips")]
            if not any(t.get("kind") == "Video" for t in used):
                v = next((t for t in ct if t.get("kind") == "Video"), None)
                used = ([v] if v else []) + used
            ua = {c["asset_id"] for t in used for c in t.get("clips", [])}
            if len(used) < len(ct):
                sets.append(["set", child + "/tracks", js(used)])
            if len([a for a in ca if a["id"] in ua]) < len(ca):
                sets.append(["set", child + "/assets", js([a for a in ca if a["id"] in ua])])
        except Exception as e:
            log(f"  group {g['name']}: prune skipped ({e})")
        if g.get("fx"):       # rig "mods" (the child's /effects) and "vfx" (the group clip), see modlib.py
            sets += P.modlib.group_sets(backend, g, gid, child, clip_ptr, used, ids, made, alloc)
        backend.batch(sets)
        made[gi] = gid
        aids[gi] = int(aid)
        place_track(backend, groups, gi, made, ids, log)     # before an outer group copies the track order
    # a nested group's source stays in the parent's /compounds (and its asset in /assets) as an orphan: the outer
    # group's own timeline carries its copy. Drop the orphans (indexes are looked up by asset_id, never by position).
    orphan = {aids[j] for g in groups for j in g["inner"] if j in aids and groups.index(g) in made}
    if orphan:
        try:
            comps = backend.get("/compounds") or []
            assets = backend.get("/assets") or []
            used = {int(c["asset_id"]) for t in backend.get("/tracks") or [] for c in t.get("clips", [])}
            orphan -= used
            if orphan:
                backend.batch([["set", "/compounds", js([c for c in comps if int(c["asset_id"]) not in orphan])],
                               ["set", "/assets", js([a for a in assets if int(a["id"]) not in orphan])]])
        except Exception as e:
            log(f"  groups: orphan sources of nested groups kept ({e})")
    log(f"  groups: {len(made)} AstraCut group(s) (compound clips): " + ", ".join(f"{groups[i]['name']} = {g}" for i, g in made.items()))
    return made


def place_track(backend, groups, gi, made, ids, log=print):
    """Equal sort depth falls back to the track order (tracks[0] draws last). create_group puts a group clip on the
    topmost free member track or the first free video track (often the empty bottom "Video 1"): a counter over its
    card plate then draws under the plate. The spec's "order" ([("above" | "below", {"lid"} | {"group": i})], from
    order_checks) moves the group clip to a new "Groups" track right above / below the tracks it must cover / not.
    A group of texts only (splits, counters) goes on top of every clip track: its texts drew after every clip, and a
    lowered effect (glass backdrop Blur above the bg track) never reached them; AstraCut may drop it on "Video 1".
    Runs right after the group is made: an inner group's track order is copied into its outer group's timeline."""
    js = lambda v: json.dumps(v, ensure_ascii=False, separators=(",", ":"))   # noqa: E731
    cons = groups[gi].get("order") or []
    top = bool(groups[gi].get("texts")) and not any(k == "below" for k, _ in cons)
    if not cons and not top:
        return
    tracks = backend.get("/tracks") or []
    where = {int(c["id"]): ti for ti, t in enumerate(tracks) for c in t.get("clips", [])}

    def tix(ref):
        cid = ids.get(ref["lid"]) if "lid" in ref else made.get(ref.get("group"))
        return None if cid is None else where.get(int(cid))
    me = where.get(int(made[gi]))
    above = [x for x in (tix(r) for k, r in cons if k == "above") if x is not None]     # me < x
    below = [x for x in (tix(r) for k, r in cons if k == "below") if x is not None]     # me > x
    if me is None or (me == 0 if top else (all(me < x for x in above) and all(me > x for x in below))):
        return
    lo, hi = max(below, default=-1), min(above, default=len(tracks))
    if lo >= hi:
        log(f"  group {groups[gi]['name']}: no track order satisfies its draw order (kept)")
        return
    at = 0 if top else (hi if above else lo + 1)
    old = tracks[me]
    clip = next(c for c in old["clips"] if int(c["id"]) == int(made[gi]))
    nid = int(backend.get("/next_id"))
    new = {k: copy.deepcopy(v) for k, v in old.items() if k != "clips"}
    new.update(id=nid, name="Groups", clips=[clip])
    out = [dict(t, clips=[c for c in t["clips"] if int(c["id"]) != int(made[gi])]) if ti == me else t
           for ti, t in enumerate(tracks)]
    out.insert(at, new)
    if old.get("name") == "Groups" and len(old["clips"]) == 1:      # its own empty "Groups" track goes
        out = [t for t in out if t is new or t["id"] != old["id"]]
    backend.batch([["set", "/next_id", str(nid + 1)], ["set", "/tracks", js(out)]])
    log(f"  group {groups[gi]['name']}: group clip moved to its own track at {at} (draw order of equal depths)")


def nested_ptrs(backend):
    """{item id: JSON pointer} for clips / texts inside groups (/compounds/N/contents/...), for commands that address a
    member after it was grouped."""
    out = {}
    try:
        comps = backend.get("/compounds") or []
    except Exception:
        return out

    def walk(cs, pre):
        for n, s in enumerate(cs):
            c = s.get("contents") or {}
            base = f"{pre}/compounds/{n}/contents"
            for ti, tr in enumerate(c.get("tracks", [])):
                for ci, cl in enumerate(tr.get("clips", [])):
                    out.setdefault(str(cl["id"]), f"{base}/tracks/{ti}/clips/{ci}")
            for oi, o in enumerate(c.get("overlays", [])):
                out.setdefault(str(o["id"]), f"{base}/overlays/{oi}")
            walk(c.get("compounds") or [], base)
    walk(comps, "")
    return out


# ---------------------------------------------------------------- identity: emulate create_group and evaluate
def enter_group(motion, selection, start):
    """motion.rs enter_group on a dict /motion (ids as str)."""
    m = copy.deepcopy(motion or {})
    sel = {str(s) for s in selection}
    parents = {str(k): v for k, v in (m.get("parents") or {}).items() if str(k) in sel}
    nulls = {str(k): v for k, v in (m.get("nulls") or {}).items()}
    used = set()
    for p in parents.values():
        n = str(p)
        while n not in used and n in nulls:
            used.add(n)
            nx = nulls[n].get("parent")
            if nx is None:
                break
            n = str(nx)
    nulls = {k: v for k, v in nulls.items() if k in used}
    for v in nulls.values():
        for k in (v.get("pose") or {}).get("keys") or []:
            k["time"] -= start
    return {"layer_camera": False, "nulls": nulls, "parents": parents}


def simulate(plan, entry, step=1):
    """Worst screen distance (px) between every grouped member's corners with structure "nulls" (members on their nulls
    in the parent timeline) and with the groups as run_groups writes them (create_group emulated: enter_group copy,
    child_motion, group clip parented, canonical clip pose), over every `step`-th frame of each member's life, and
    the draw order inside each group against the parent depth order (motion.rs depth: a pair strictly ordered one
    way outside must not be strictly reversed inside).
    Returns (worst px, {bind: worst px}, [(group name, frame, bind a, bind b) order flips])."""
    F, W, H = plan.F, plan.W, plan.H
    groups = entry.get("groups") or []
    pm = parent_motion(entry)
    sc0 = Scene(W, H, pm, entry.get("camera"))
    by = {r.lid: r for r in getattr(plan, "_all_recs", plan.recs)}
    start = {}

    def s_of(i):
        g = groups[i]
        if i not in start:
            start[i] = min([by[l].c0 for l in g["members"]] + [s_of(j) for j in g["inner"]])
        return start[i]
    gid = {i: f"#g{i}" for i in range(len(groups))}
    cur = copy.deepcopy(pm)          # the parent timeline's motion as groups are created
    childs, home = {}, {}
    counter = [0]
    for i, g in enumerate(groups):
        st = s_of(i)
        sel = list(g["members"]) + [gid[j] for j in g["inner"]]
        copied = enter_group(cur, sel, st)

        def alloc():
            counter[0] += 1
            return f"#d{counter[0]}"
        cm = child_motion(g, copied, st, F, lambda n: n, lambda l: l, lambda j: gid[j], alloc)
        childs[i] = Scene(W, H, cm)
        for l in g["members"]:
            home[l] = i
            cur.get("parents", {}).pop(l, None)
        for j in g["inner"]:
            home[gid[j]] = i
            cur.get("parents", {}).pop(gid[j], None)
        if g.get("sort"):
            cur.setdefault("nulls", {})[f"#s{i}"] = {"pose": sort_pose(g, F),
                                                     **({"parent": g["parent"]} if g["parent"] is not None else {})}
            cur.setdefault("parents", {})[gid[i]] = f"#s{i}"
        elif g["parent"] is not None:
            cur.setdefault("parents", {})[gid[i]] = g["parent"]
    sc1 = Scene(W, H, cur, entry.get("camera"))
    worst, per = 0.0, {}
    for l, i in home.items():
        if l.startswith("#g"):
            continue
        r = by[l]
        f0, f1 = round(r.c0 * F), round(r.c1 * F)
        for f in range(f0, max(f0 + 1, f1), step):
            t = f / F
            pts, z = quad2d(plan, r, t)
            a = _apply(sc0.plane(l, t, z), pts)
            q = _apply(childs[i].plane(l, t - s_of(i), z), pts)
            c = i
            while True:
                outer = home.get(gid[c])
                if outer is None:
                    q = _apply(sc1.plane(gid[c], t, 0.0), q)
                    break
                q = _apply(childs[outer].plane(gid[c], t - s_of(outer), 0.0), q)
                c = outer
            d = float(np.abs(a - q).max())
            per[l] = max(per.get(l, 0.0), d)
            worst = max(worst, d)
    flips = []
    rank = {r.lid: (1 if r.kind == "text" else 0, n) for n, r in enumerate(getattr(plan, "_all_recs", plan.recs))}
    for i, g in enumerate(groups):
        mem = [by[l] for l in g["members"]]
        for f in range(g["f0"], g["f1"] + 1, step):
            t = f / F
            dd = []
            for r in mem:
                if not (r.c0 <= t < r.c1):
                    continue
                z = r.val("position_z", t)
                dd.append((r.lid, (round(sc0.depth_of(pm["parents"].get(r.lid), t, z) * 1e9),) + rank[r.lid],
                           (round(childs[i].depth_of(childs[i].parents.get(r.lid), t - s_of(i), z) * 1e9),) + rank[r.lid]))
            for x in range(len(dd)):
                for y in range(x + 1, len(dd)):
                    if (dd[x][1] > dd[y][1]) != (dd[x][2] > dd[y][2]):     # draw order (equal depth: authored)
                        flips.append((g["name"], f, dd[x][0], dd[y][0]))
    return worst, per, flips
