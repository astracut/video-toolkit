"""principles.py: Disney 12 -> UI motion checks (P-*) for `plan.py check` (spec v4 §3, principles_rules; research
prototype d12check.py). Sampled, not inferred: every rule reads the compiled records (plan.recs) frame by frame with
the same maths AstraCut evaluates (channel keys: plan.chan_at semantics, vectorised with camlib.bez; rig chains:
plan.RigPoser.world). Units: screen px at 1920 wide; frame thresholds are given at 60 fps and scaled by fps/60.

  python -X utf8 principles.py PLAN.json [--table] [--dump-keys LAYER|RIG] [--spacing COMPONENT OUT.png]
  plan.py check calls check_hook(plan, table=...) right after splitproxy.check_hook (never raises).

Rules (WARN unless noted; FAIL lines go to plan.fails and plan.warn as "FAIL ...", INFO to plan.info):
  P-SQUASH  sx*sy outside 1 +- 0.04 (FAIL +- 0.10; grow windows + the held grow "from" and invisible frames skipped);
            text stretch > 3 %; stretch on a layer > 0.35 W
  P-ANTIC   INFO: antic on "in" (invisible). A hero move without a wind-up is normal; the budget (<= 2 per film) is B20
  P-STAGE   per hero onset: another component's motion energy (speed x sqrt(area) x opacity) > 0.67 x the primary's
            within +-6 f; > 2 secondaries moving > 30 % of the primary's amplitude; ambient loops > 3 % / 4 px / 3 deg
            during a hero window or a camera "read" lock
  P-FOLLOW  >= 3 layers off any component rig with equal start / duration / delta; container overshoot plus text-child
            overshoot
  P-TELE    entrance progress >= 35 % on the first frame with opacity >= 0.3; frame-1 jump without blur > 16 px
            (text GHOST_TEXT_PX, images GHOST_PX / 2) -> WARN, > 2x -> FAIL; starts from rest only (a baked / tracked
            segment that begins mid-flight is not a first frame)
  P-SLOW    linear position / scale / rotation segment >= 12 f off "mech"; linear draw / reveal / grow >= 12 f;
            inout / inout-soft on travel >= 300 px; >= 180 deg rotation on a symmetric S curve without "spin"
            ("role": "ambient" is exempt)
  P-ARC     sagitta > 30 % (a straight move is fine)
  P-TIME    rotation > 45 deg/f (FAIL); segment duration <= 0 (FAIL). Lengths and steps are B7 and B10
  P-EXAG    sampled scale overshoot vs rest > 23 % (FAIL); not settled within 0.4 % 60 f after the peak. The smaller limits
            by role are B8
  P-PIVOT   a declared "pivot" drifts > 2 px during a scale / stretch segment with no authored travel
  P-APPEAL  siblings (same stagger / split / component, kind, size +-20 %) whose entrance curve or duration alternates
            by index parity; INFO: > 3 entrance families inside one component
  P-STRUCT  > 12 layers in a shot and no component rig; INFO: a component rig with 1 member; "structure": false

Interface with plan.py v4 (all optional, read with getattr defaults so the checks run on v3 records too):
  rec.component (str rig key; a str rec.comp is accepted too - the float rec.comp is the z compensation),
  rec.label, rec.mech, rec.macros = [{"kind", "t" (absolute s), "dur" (s), "params": {...}}] (tuples
  (kind, t, dur, params) are accepted; "f0"/"f1" absolute frames are accepted instead of t/dur).
  Without rec.component the component is the layer's rig (blur_motion auto nulls skipped), unless it is a shot root.
"""
import json
import math
import os
import re
import sys
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

CHANS = ("position_x", "position_y", "position_z", "scale", "rotation", "stretch_x", "stretch_y", "pitch", "yaw")
HERO_PX, HERO_SCALE = 120.0, 0.20
HERO_SPEED, HERO_SCALE_RATE, HERO_BG_Z = 2.0, 0.01, -0.5   # px / 60 fps frame (120 px in 60 f), scale / frame, plate z
ANTIC_MIN_PX, ANTIC_MIN_SCALE, ANTIC_GAP_F, ANTIC_RATIO = 4.0, 0.03, 2, 3.0
STAGE_WIN_F, STAGE_RATIO, STAGE_AMP, STAGE_MAX_SEC = 6, 0.67, 0.30, 2
LOOP_PX, LOOP_SCALE, LOOP_ROT = 4.0, 0.03, 3.0
TELE_OP, TELE_PROG = 0.3, 0.35
SLOW_F, SLOW_PX, SLOW_SCALE, SLOW_ROT = 12, 8.0, 0.02, 3.0
MUSHY_PX = 300.0
ARC_MIN, ARC_MAX = 120.0, 0.30
CV_MIN_N, ROT_MAX = 4, 45.0
EXAG_FAIL = 0.23
SETTLE_TOL, SETTLE_F = 0.004, 60
SQ_WARN, SQ_FAIL, SQ_TEXT = 0.04, 0.10, 0.03
PIVOT_PX = 2.0
STRUCT_MAX = 12
PIVOTS = {"center": (0.5, 0.5), "centre": (0.5, 0.5), "bottom": (0.5, 1.0), "top": (0.5, 0.0), "left": (0.0, 0.5),
          "right": (1.0, 0.5)}
RULES = ("P-SQUASH", "P-ANTIC", "P-STAGE", "P-FOLLOW", "P-TELE", "P-SLOW", "P-ARC", "P-TIME", "P-EXAG", "P-PIVOT",
         "P-APPEAL", "P-STRUCT")


# ------------------------------------------------------------------ plumbing
def _pm(plan):
    """The plan module (plan.py imported as plan or run as __main__); imported lazily."""
    m = sys.modules.get(type(plan).__module__)
    if m is None or not hasattr(m, "chan_at"):
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import plan as m      # noqa: F811
    return m


def _bez(c, u):
    try:
        import camlib
        return camlib.bez(c, u)
    except Exception:       # pragma: no cover - camlib ships with the skill
        u = np.asarray(u, float)
        if c is None:
            return u.copy()
        x1, y1, x2, y2 = c
        lo, hi = np.zeros_like(u), np.ones_like(u)
        for _ in range(40):
            m = (lo + hi) / 2
            bx = 3 * (1 - m) ** 2 * m * x1 + 3 * (1 - m) * m ** 2 * x2 + m ** 3
            sel = bx < u
            lo, hi = np.where(sel, m, lo), np.where(sel, hi, m)
        m = (lo + hi) / 2
        return 3 * (1 - m) ** 2 * m * y1 + 3 * (1 - m) * m ** 2 * y2 + m ** 3


def chan_series(lst, ts, default):
    """plan.chan_at over an array of times (same left-key rule, same bisection solver)."""
    ts = np.asarray(ts, float)
    if not lst:
        return np.full(ts.shape, float(default))
    out = np.where(ts <= lst[0][0], float(lst[0][1]), float(lst[-1][1]))
    for (ta, va, ca), (tb, vb, _) in zip(lst, lst[1:]):
        m = (ts > lst[0][0]) & (ts >= ta) & (ts < tb)
        if m.any():
            u = (ts[m] - ta) / max(tb - ta, 1e-9)
            out[m] = va + (vb - va) * _bez(ca, u)
    return out


def _k60(plan):
    return plan.F / 60.0


def _ff(plan, f60):
    """frames given at 60 fps -> this plan's frames."""
    return f60 * plan.F / 60.0


def macros_of(rec, plan=None):
    """rec.macros normalised to [{"kind", "t", "dur", "params"}] (absolute seconds)."""
    raw = getattr(rec, "macros", None)
    if raw is None and isinstance(getattr(rec, "L", None), dict):
        raw = rec.L.get("_macros")
    out = []
    F = getattr(plan, "F", 60) if plan is not None else 60
    for m in raw or []:
        try:
            if isinstance(m, dict):
                kind = m.get("kind")
                if "f0" in m:
                    t = float(m["f0"]) / F
                    dur = (float(m.get("f1", m["f0"])) - float(m["f0"])) / F
                else:
                    t = m.get("t", 0.0)
                    t = float(t[:-1]) / F if isinstance(t, str) and t.endswith("f") else float(t)
                    d = m.get("dur", 0.0)
                    dur = float(d[:-1]) / F if isinstance(d, str) and d.endswith("f") else float(d or 0.0)
                params = m.get("params") or {k: v for k, v in m.items() if k not in ("kind", "t", "dur", "f0", "f1")}
            else:
                kind, t, dur = m[0], float(m[1]), float(m[2] or 0.0)
                params = m[3] if len(m) > 3 and isinstance(m[3], dict) else {}
            out.append({"kind": str(kind), "t": t, "dur": dur, "params": params})
        except Exception:
            continue
    return out


def _is_mech(rec):
    if getattr(rec, "mech", False) or rec.L.get("mech"):
        return True
    return any(m["kind"] == "spin" for m in macros_of(rec))


def _life0(plan, rec):
    """absolute time of the first life-loop key (assemble.build_life / expand_life), or None."""
    pc = getattr(rec, "piece", None) or {}
    loops = pc.get("loops") if isinstance(pc, dict) else None
    if not loops:
        return None
    sh = _shot(plan, rec.sid)
    try:
        return sh["_t0"] + min(float(lp.get("t", 0)) for lp in loops) / plan.F
    except Exception:
        return None


def _shot(plan, sid):
    for s in plan.p.get("shots", []):
        if s["id"] == sid:
            return s
    return None


def _nulls(plan):
    return getattr(getattr(plan, "poser", None), "nulls", None) or {}


def component_of(plan, rec):
    """component rig key of a record, or None (shot roots and camera nulls are not components)."""
    c = getattr(rec, "component", None)
    if isinstance(c, str) and c:
        return c
    c = getattr(rec, "comp", None)
    if isinstance(c, str) and c:
        return c
    n = getattr(rec, "rig", None)
    nulls = _nulls(plan)
    for _ in range(8):
        if not n:
            return None
        if n.endswith("/motion") and n in nulls:       # blur_motion auto null: its parent is the real rig
            n = nulls[n].get("_parent")
            continue
        break
    if not n or n.startswith("shot:") or n.startswith("@"):
        return None
    return n


def stage_key(plan, rec):
    """staging unit of a record: its component, else its split text / id-stem family (chars of one title, n0..n12),
    else the layer."""
    k = component_of(plan, rec)
    if k:
        return k
    if "_word" in rec.L:
        return f"{rec.sid}.{str(rec.id).rsplit('.', 1)[0]}"
    m = re.match(r"^([A-Za-z_]+?)(\d+)$", str(rec.id))
    if m:
        return f"{rec.sid}.{m.group(1)}*"
    return rec.lid


def rig_macros(plan, name):
    """plan.rig_info[rig]["macros"] (plan.py v4: rig in / antic / spring / press / arc / follow), normalised."""
    info = (getattr(plan, "rig_info", None) or {}).get(name) or {}
    class _R:
        macros = info.get("macros") or []
        L = {}
    return macros_of(_R, plan)


def _chain(plan, name):
    out, nulls = [], _nulls(plan)
    for _ in range(64):
        if not name:
            break
        out.append(name)
        name = (nulls.get(name) or {}).get("_parent")
    return out


def _label(plan, rec):
    return getattr(rec, "lid", None) or f"{rec.sid}.{rec.id}"


# ------------------------------------------------------------------ per-record samples
class Samples:
    """Per-frame world values of one record over its clip (frames f, absolute)."""

    def __init__(self, plan, rec):
        P = _pm(plan)
        F, W = plan.F, plan.W
        geo = plan.geo
        self.rec = rec
        f0, f1 = int(round(rec.c0 * F)), int(round(rec.c1 * F))
        self.f = np.arange(f0, max(f1, f0) + 1)
        ts = self.f / F
        tcl = np.clip(ts, rec.c0, rec.c1)
        bv = rec.base_vals

        def ser(ch, d):
            return chan_series(rec.chk.get(ch), tcl, bv.get(ch, d)) if rec.chk.get(ch) else np.full(ts.shape, float(bv.get(ch, d)))
        px, py, pz = ser("position_x", 0.0), ser("position_y", 0.0), ser("position_z", 0.0)
        self.s = ser("scale", 1.0) / (bv.get("scale", 1.0) or 1.0)
        self.rot = ser("rotation", 0.0)
        self.op = np.clip(ser("opacity", 1.0), 0, 1)
        self.sx = chan_series(rec.chk.get("stretch_x"), tcl, 1.0) if rec.chk.get("stretch_x") else np.ones(ts.shape)
        self.sy = chan_series(rec.chk.get("stretch_y"), tcl, 1.0) if rec.chk.get("stretch_y") else np.ones(ts.shape)
        comp = getattr(rec, "comp", 1.0)
        comp = comp if isinstance(comp, (int, float)) and comp else 1.0
        self.k = comp * 1920.0 / W
        Pl = np.stack([px * geo.hx, py * geo.hy, -pz * geo.hz / 4.5], 1)
        rig = getattr(rec, "rig", None)      # screen layers have none, except on a HUD rig (screen-space pose)
        if rig and getattr(plan, "poser", None) is not None:
            Ms = [plan.poser.world(rig, t) for t in ts]
            M3 = np.array([M[:3, :3] for M in Ms])
            T = np.array([M[:3, 3] for M in Ms])
            Wp = np.einsum("nij,nj->ni", M3, Pl) + T
            self.zoom = np.linalg.norm(M3[:, :, 0], axis=1)
            self.rrot = np.degrees(np.arctan2(M3[:, 1, 0], M3[:, 0, 0]))
        else:
            Wp = Pl
            self.zoom = np.ones(ts.shape)
            self.rrot = np.zeros(ts.shape)
        self.x, self.y = Wp[:, 0] * self.k, Wp[:, 1] * self.k
        # the layer's own motion (rig motion excluded, rig zoom applied): rig moves get the lens shutter blur
        self.lx, self.ly = px * geo.hx * self.k * self.zoom, py * geo.hy * self.k * self.zoom
        ws = rec.wsize or (0.0, 0.0)
        self.w, self.h = ws[0] * comp * 1920.0 / W, ws[1] * comp * 1920.0 / W
        self.ws = self.s * self.zoom

    def i(self, f):
        return int(min(max(f - self.f[0], 0), len(self.f) - 1))

    def speed(self):
        """world px/f per frame (position + half the size change), padded to len(f)."""
        d = np.hypot(np.diff(self.x), np.diff(self.y)) + 0.5 * max(self.w, self.h) * np.abs(np.diff(self.ws))
        return np.concatenate([[0.0], d])

    def area(self):
        return max(self.w * self.h, 1.0) * self.ws ** 2


def _samples(plan, rec, cache):
    k = id(rec)
    if k not in cache:
        cache[k] = Samples(plan, rec)
    return cache[k]


# ------------------------------------------------------------------ moves
def _amp(plan, S, ch, dv):
    R = 0.5 * max(S.w, S.h, 1.0)
    if ch == "position_x":
        return abs(dv) * plan.geo.hx * S.k
    if ch == "position_y":
        return abs(dv) * plan.geo.hy * S.k
    if ch == "position_z":
        return abs(dv) * 50.0
    if ch in ("scale",):
        return abs(dv) / (S.rec.base_vals.get("scale", 1.0) or 1.0) * R
    if ch in ("stretch_x", "stretch_y"):
        return abs(dv) * R
    return abs(dv) * math.pi / 180 * R


def moves_of(plan, rec, S):
    """Layer moves: channel segments starting within 1.5 f form one move; settle legs (a smaller move on the same
    channels starting where the previous one ends) and generated macro sub-segments merge into their move.
    Returns [{"ta", "tb", "chs", "tag", "curve", "legs": [(ta, tb, va, vb, curve, ch)], "src": seg or None}]."""
    F = plan.F
    tol = 1.5 / F
    segs = []
    for ch in CHANS:
        lst = rec.chk.get(ch) or []
        for (ta, va, ca), (tb, vb, _) in zip(lst, lst[1:]):
            if abs(vb - va) > 1e-7:
                segs.append((ta, tb, va, vb, ca, ch))
    segs.sort(key=lambda s: (s[0], CHANS.index(s[5])))
    groups = []
    for s in segs:
        if groups and s[0] - groups[-1]["ta"] <= tol:
            g = groups[-1]
            g["legs"].append(s)
            g["tb"] = max(g["tb"], s[1])
            g["chs"].add(s[5])
        else:
            groups.append({"ta": s[0], "tb": s[1], "chs": {s[5]}, "legs": [s]})
    for g in groups:
        g["amp"] = max(_amp(plan, S, s[5], s[3] - s[2]) for s in g["legs"])
        g["dir"] = {s[5]: math.copysign(1, s[3] - s[2]) for s in g["legs"]}
    # macro windows (spring legs, squash, arc bump, press): segments starting inside merge into the move at its start
    win = [(m["t"], m["t"] + m["dur"]) for m in macros_of(rec, plan) if m["kind"] in ("spring", "squash", "arc", "press", "bank")
           and m["dur"] > 0]
    # an authored segment (in / key / out) starting at a group is a new move even inside a macro window: a spring
    # tail cut by the "out" must not merge the exit into the entrance (its end value is not the entrance's rest)
    auth = [s[0] for s in (getattr(rec, "segs", None) or []) if s[5] in ("in", "key", "key-abs", "out")]
    out = []
    for g in groups:
        if out:
            p = out[-1]
            new = any(abs(g["ta"] - t) <= tol and abs(t - p["ta"]) > tol for t in auth)
            inside = any(a - tol <= p["ta"] <= b and a < g["ta"] <= b + tol for a, b in win) and not new
            settle = (g["chs"] <= p["chs"] and abs(g["ta"] - p["tb"]) <= tol and g["amp"] < p["amp"] - 1e-9 and not new
                      and any(g["dir"].get(c) == -p["dir"].get(c) for c in g["chs"] if c in p["dir"]))
            if inside or settle:
                p["legs"] += g["legs"]
                p["tb"] = max(p["tb"], g["tb"])
                p["chs"] |= g["chs"]
                continue
        out.append(dict(g, legs=list(g["legs"])))
    pri = {"in": 0, "key": 1, "key-abs": 1, "out": 2}
    for g in out:
        cands = [s for s in (getattr(rec, "segs", None) or []) if abs(s[0] - g["ta"]) <= tol and s[5] not in ("in-fade", "out-fade")]
        cands.sort(key=lambda s: pri.get(s[5], 3))
        g["src"] = cands[0] if cands else None
        g["tag"] = cands[0][5] if cands else "gen"
        first = sorted(g["legs"], key=lambda s: (s[0], ("position_x", "position_y", "scale").index(s[5])
                                                  if s[5] in ("position_x", "position_y", "scale") else 9))[0]
        g["curve"] = first[4]
        g["dur"] = max(s[1] for s in g["legs"] if s[0] - g["ta"] <= tol) - g["ta"]
    return out


def rig_moves(plan, name):
    """Moves of a rig null: consecutive pose keys with a change; settle legs merge. Values: world origin px at 1920,
    zoom ratio. [{"ta", "tb", "curve", "dx", "dy", "zoom0", "zoom1", "amp", "legs"}]"""
    nd = _nulls(plan).get(name) or {}
    keys = (nd.get("pose") or {}).get("keys") or []
    F = plan.F
    out = []
    win = [(m["t"], m["t"] + m["dur"]) for m in rig_macros(plan, name) if m["kind"] in ("spring", "arc", "press", "bank")
           and m["dur"] > 0]
    for a, b in zip(keys, keys[1:]):
        ch = {n: b.get(n, 1.0 if n == "zoom" else 0.0) - a.get(n, 1.0 if n == "zoom" else 0.0)
              for n in ("x", "y", "z", "zoom", "rotation", "pitch", "yaw")}
        if all(abs(v) < 1e-7 for v in ch.values()):
            continue
        Ma, Mb = plan.poser.world(name, a["time"]), plan.poser.world(name, b["time"])
        k = 1920.0 / plan.W
        dx, dy = (Mb[0, 3] - Ma[0, 3]) * k, (Mb[1, 3] - Ma[1, 3]) * k
        za, zb = float(np.linalg.norm(Ma[:3, 0])), float(np.linalg.norm(Mb[:3, 0]))
        amp = math.hypot(dx, dy) + 200.0 * abs(zb / max(za, 1e-6) - 1) + abs(ch["rotation"]) * 2
        mv = {"ta": a["time"], "tb": b["time"], "curve": a.get("curve"), "dx": dx, "dy": dy, "zoom0": za, "zoom1": zb,
              "amp": amp, "legs": 1, "rot": ch["rotation"]}
        inside = bool(out) and any(x - 1.5 / F <= out[-1]["ta"] <= y and x < mv["ta"] <= y + 1.5 / F for x, y in win)
        if out and abs(mv["ta"] - out[-1]["tb"]) <= 1.5 / F and (inside or amp < out[-1]["amp"] and (
                mv["dx"] * out[-1]["dx"] + mv["dy"] * out[-1]["dy"] < 0 or (zb - za) * (out[-1]["zoom1"] - out[-1]["zoom0"]) < 0)):
            p = out[-1]
            p["tb"] = mv["tb"]
            p["legs"] += 1
            p["dx"] += dx
            p["dy"] += dy
            p["zoom1"] = zb
            continue
        out.append(mv)
    return out


def _chord(S, fa, fb):
    ia, ib = S.i(fa), S.i(fb)
    return math.hypot(S.x[ib] - S.x[ia], S.y[ib] - S.y[ia])


def _scale_ratio(S, fa, fb):
    a, b = S.ws[S.i(fa)], S.ws[S.i(fb)]
    if a <= 1e-6 or b <= 1e-6:
        return 0.0
    return max(a / b, b / a) - 1


def _sagitta(S, fa, fb):
    ia, ib = S.i(fa), S.i(fb)
    x, y = S.x[ia:ib + 1], S.y[ia:ib + 1]
    if len(x) < 3:
        return 0.0, 0.0, 0.5
    cx, cy = x[-1] - x[0], y[-1] - y[0]
    c = math.hypot(cx, cy)
    if c < 1e-6:
        return 0.0, 0.0, 0.5
    d = ((x - x[0]) * cy - (y - y[0]) * cx) / c
    j = int(np.argmax(np.abs(d)))
    pl = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    return abs(float(d[j])), c, float(pl[j] / pl[-1]) if pl[-1] > 0 else 0.5


# ------------------------------------------------------------------ curve helpers
def _curve_eq(a, b, tol=1e-3):
    if a is None or b is None:
        return a is None and b is None
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def _symmetric_s(c):
    if c is None:
        return False
    x1, y1, x2, y2 = c
    return abs(x1 - (1 - x2)) < 0.06 and abs(y1 - (1 - y2)) < 0.06 and 0 <= y1 <= 0.2 and x1 >= 0.3


def _family(c, spring=False):
    if spring:
        return "spring"
    if c is None:
        return "linear"
    u = np.linspace(0, 1, 401)
    y = _bez(c, u)
    if y.max() > 1.002 or y.min() < -0.002:
        return "over"
    t50 = float(u[min(np.searchsorted(y, 0.5), 400)])
    return "front" if t50 < 0.3 else ("mid" if t50 < 0.55 else "back")


def spearman(a, b):
    def ranks(v):
        v = np.asarray(v, float)
        order = np.argsort(v, kind="mergesort")
        r = np.empty(len(v))
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            r[order[i:j + 1]] = (i + j) / 2.0
            i = j + 1
        return r
    ra, rb = ranks(a), ranks(b)
    if ra.std() == 0:
        return None
    if rb.std() == 0:
        return 0.0
    return float(np.corrcoef(ra, rb)[0, 1])


def cv(steps):
    s = np.asarray(steps, float)
    if len(s) == 0 or s.mean() <= 0:
        return None
    return float(s.std() / s.mean())


# ------------------------------------------------------------------ the checks
class Ctx:
    def __init__(self, plan):
        self.plan = plan
        self.F = plan.F
        self.k60 = _k60(plan)
        self.cache = {}
        self.out = []          # (level, code, sid, msg)
        self.recs = [r for r in (plan.recs or []) if not getattr(r, "aux", False) and not getattr(r, "bg", False)
                     and not getattr(r, "glow", False)]
        self.mv = {}

    def S(self, rec):
        return _samples(self.plan, rec, self.cache)

    def moves(self, rec):
        if id(rec) not in self.mv:
            self.mv[id(rec)] = moves_of(self.plan, rec, self.S(rec))
        return self.mv[id(rec)]

    def add(self, level, code, sid, msg):
        self.out.append((level, code, sid, f"{code} {msg}"))

    def fr(self, t):
        return int(round(t * self.F))


def _in_moves(c, rec):
    return [m for m in c.moves(rec) if m["tag"] == "in"]


def _px(plan, name):
    P = _pm(plan)
    return float(getattr(P, name, 16.0 if "TEXT" in name else 32.0))


def check_tele(c):
    plan = c.plan
    thr_t, thr_i = _px(plan, "GHOST_TEXT_PX"), _px(plan, "GHOST_PX") / 2
    for rec in c.recs:
        if rec.L.get("blur_motion") or "_ctr" in rec.L:
            continue
        S = c.S(rec)
        thr = thr_t if rec.kind == "text" else thr_i
        worst, prog_hit = None, None
        for m in c.moves(rec):
            if m["tag"] not in ("in", "key", "key-abs", "gen"):
                continue
            fa = c.fr(m["ta"])
            ia = S.i(fa)
            if ia + 1 >= len(S.f):
                continue
            if S.op[ia + 1] >= 0.05 and ("position_x" in m["chs"] or "position_y" in m["chs"] or "scale" in m["chs"]):
                j = math.hypot(S.lx[ia + 1] - S.lx[ia], S.ly[ia + 1] - S.ly[ia]) + 0.5 * max(S.w, S.h) * abs(S.ws[ia + 1] - S.ws[ia])
                # a start from rest only: baked / tracked keys (cursor paths, travel clones) split one flight into
                # many short segments, and a segment that begins mid-flight has no "first frame"
                jp = (math.hypot(S.lx[ia] - S.lx[ia - 1], S.ly[ia] - S.ly[ia - 1]) +
                      0.5 * max(S.w, S.h) * abs(S.ws[ia] - S.ws[ia - 1])) if ia > 0 else 0.0
                if jp > max(2.0, 0.25 * j):
                    j = 0.0
                if j and (worst is None or j > worst[0]):
                    worst = (j, fa, m["tag"])
            if m["tag"] == "in" and prog_hit is None:
                fb = c.fr(m["tb"])
                ib = S.i(fb)
                d0 = math.hypot(S.x[ia] - S.x[ib], S.y[ia] - S.y[ib]) + 0.5 * max(S.w, S.h) * abs(S.ws[ia] - S.ws[ib])
                if d0 < 4:
                    continue
                dist = lambda i: (math.hypot(S.x[i] - S.x[ib], S.y[i] - S.y[ib]) +   # noqa: E731
                                  0.5 * max(S.w, S.h) * abs(S.ws[i] - S.ws[ib]))
                for i in range(ia, ib + 1):
                    if S.op[i] >= TELE_OP:
                        # progress where the opacity crosses TELE_OP (linear between frames): a crossing just past a
                        # frame must not count the whole next frame's travel (v4 fades also start one sub-frame slot late)
                        d = dist(i)
                        if i > ia and S.op[i] > S.op[i - 1]:
                            a = (TELE_OP - S.op[i - 1]) / (S.op[i] - S.op[i - 1])
                            d = dist(i - 1) + a * (d - dist(i - 1))
                        p = 1 - d / d0
                        # 5: the fade starts 1 f after the move, and `enter` is already moving when it begins
                        if p >= TELE_PROG + (0.15 if getattr(plan, "v5", False) else 0):
                            prog_hit = (p, int(S.f[i]), int(S.f[i]) - fa)
                        break
        if worst and worst[0] > thr:
            lvl = "FAIL" if worst[0] > 2 * thr else "WARN"
            c.add(lvl, "P-TELE", rec.sid, f"{_label(plan, rec)} f{worst[1]}: {worst[0]:.1f} px on the first frame of its {worst[2]} "
                  f"(> {thr:.0f}{', FAIL > %.0f' % (2 * thr) if lvl == 'FAIL' else ''}) with no motion blur: start slow (v4 `enter`/`move`, "
                  f"auto dur), move it on a rig, or add blur_motion")
        if prog_hit:
            c.add("WARN", "P-TELE", rec.sid, f"{_label(plan, rec)} f{prog_hit[1]}: the entrance is {prog_hit[0] * 100:.0f} % done on the "
                  f"first frame it reads (opacity >= {TELE_OP}, +{prog_hit[2]}f): the eye sees it arrive, not travel; give it "
                  f"more frames or let it fade in sooner (linear), with `enter` or `enter-long`")


def check_squash(c):
    plan = c.plan
    k = c.k60
    by_shot = {}
    for rec in c.recs:
        S = c.S(rec)
        by_shot.setdefault(rec.sid, []).append(rec)
        has = rec.chk.get("stretch_x") or rec.chk.get("stretch_y")
        if not has:
            continue
        mask = S.op > 0.02            # an invisible layer has no volume to keep
        st_segs = [s for s in (getattr(rec, "segs", None) or []) if s[5] not in ("grow", "grow-fade") and
                   any(isinstance(d, dict) and ({"stretch_x", "stretch_y", "sx", "sy"} & set(d)) for d in (s[2], s[3]))]
        for s in getattr(rec, "segs", None) or []:
            if s[5] == "grow":      # a grow is a fill / reveal, not a squash: its window and the held "from" before it
                a = S.i(c.fr(s[0])) if any(x[0] < s[0] for x in st_segs) else 0
                b = S.i(c.fr(s[0] + s[1]) + int(round(16 * k)))
                mask[a:b + 1] = False
        if not mask.any():
            continue
        p = (S.sx * S.sy)[mask]
        dev = float(np.max(np.abs(p - 1)))
        st = float(np.max(np.maximum(np.abs(S.sx[mask] - 1), np.abs(S.sy[mask] - 1))))
        if dev > SQ_FAIL:
            c.add("FAIL", "P-SQUASH", rec.sid, f"{_label(plan, rec)}: sx*sy reaches {1 + float(p[np.argmax(np.abs(p - 1))] - 1):.3f} "
                  f"(volume off by {dev * 100:.0f} % > {SQ_FAIL * 100:.0f} %): squash keeps the area, cross = 1/along")
        elif dev > SQ_WARN:
            c.add("WARN", "P-SQUASH", rec.sid, f"{_label(plan, rec)}: sx*sy off by {dev * 100:.1f} % (> {SQ_WARN * 100:.0f} %): use the "
                  f"squash macro (area-exact keys)")
        # text: the squash amount a (along 1 - a, cross 1 / (1 - a) keeps the area): 1 - min(s, 1 / s) per axis, so the
        # documented text maximum 0.03 (cross 1.0309) is not over 3 %
        sq_t = float(np.max(np.maximum(1 - np.minimum(S.sx[mask], 1 / np.maximum(S.sx[mask], 1e-9)),
                                       1 - np.minimum(S.sy[mask], 1 / np.maximum(S.sy[mask], 1e-9)))))
        if rec.kind == "text" and sq_t > SQ_TEXT + 5e-4:
            c.add("WARN", "P-SQUASH", rec.sid, f"{_label(plan, rec)}: text squashed {sq_t * 100:.1f} % (> {SQ_TEXT * 100:.0f} %): glyph "
                  f"resampling shows; keep text squash <= 3 %")
        if S.w > 0.35 * 1920 and st > 0.005:
            c.add("WARN", "P-SQUASH", rec.sid, f"{_label(plan, rec)}: {S.w:.0f} px wide layer stretched {st * 100:.1f} %: big plates do "
                  f"not squash (rule 16); squash the small pieces on it")


def _heroes(c, sid):
    """[{kind: layer|rig|camera, visible, ta, tb, amp (px), rec / rig, mv}] of one shot."""
    plan = c.plan
    sh = _shot(plan, sid)
    out = []
    for rec in [r for r in c.recs if r.sid == sid]:
        S = c.S(rec)
        l0 = _life0(plan, rec)
        ks = rec.L.get("keys") or []
        pingpong = len(ks) >= 3 and all(
            (a.get("to", {}).get("dy", a.get("to", {}).get("dx", 0)) or 0) * (b.get("to", {}).get("dy", b.get("to", {}).get("dx", 0)) or 0) < 0
            for a, b in zip(ks, ks[1:]))
        for m in c.moves(rec):
            if m["tag"] not in ("in", "key", "key-abs", "out"):
                continue
            if m["tag"] != "in" and (pingpong or (l0 is not None and m["ta"] >= l0 - 1e-6)):
                continue
            fa, fb = c.fr(m["ta"]), c.fr(m["tb"])
            ch = _chord(S, fa, fb)
            sr = _scale_ratio(S, fa, fb)
            if ch >= HERO_PX or sr >= HERO_SCALE:
                # ambient drifts are not heroes: slow (travel < HERO_SPEED px per 60 fps frame on average and scale
                # < HERO_SCALE_RATE per frame), authored-linear long drifts, machines and background plates
                d60 = max((m["tb"] - m["ta"]) * 60.0, 1e-6)
                src = m.get("src")
                authored = src[4] if src else m["curve"]
                fast = (ch >= HERO_PX and ch / d60 >= HERO_SPEED) or (sr >= HERO_SCALE and sr / d60 >= HERO_SCALE_RATE)
                if (not fast or _is_mech(rec) or (authored is None and d60 >= 30)
                        or float(rec.base_vals.get("position_z", 0.0) or 0.0) < HERO_BG_Z):
                    continue
                vis = S.op[S.i(fa)] >= 0.5 and m["tag"] != "in"
                out.append({"kind": "layer", "rec": rec, "mv": m, "ta": m["ta"], "tb": m["tb"], "amp": max(ch, sr * max(S.w, S.h)),
                            "visible": vis, "tag": m["tag"], "comp": stage_key(plan, rec), "travel": ch >= HERO_PX})
    t0, t1 = sh["_t0"], sh["_t1"]
    for name in _shot_rigs(c, sid):
        mem = _members(c, name)
        if not mem:
            continue
        for mv in rig_moves(plan, name):
            if not (t0 - 1e-6 <= mv["ta"] < t1):
                continue
            zr = max(mv["zoom1"] / max(mv["zoom0"], 1e-6), mv["zoom0"] / max(mv["zoom1"], 1e-6)) - 1
            ch = math.hypot(mv["dx"], mv["dy"])
            ops = [c.S(r).op[c.S(r).i(c.fr(mv["ta"]))] for r in mem]
            vis = float(np.mean(ops)) >= 0.5
            # a component entrance (rig "in", or members still mostly transparent) is a hero onset at any size
            # (principles.md 1: "a component rig with `in`"); P-STAGE judges it, P-ANTIC does not (not visible)
            # A sub-rig of a component (assemble lanes, parts) enters as part of its parent: only top-level components
            base = name.split("·")[0]
            rin = any(m["kind"] == "in" and abs(m["t"] - mv["ta"]) <= 1.5 / c.F for m in rig_macros(plan, base))
            top = not any(n != name and n.split("·")[0] != base and not n.startswith(("shot:", "@")) and
                          not n.endswith("/motion") for n in _chain(plan, name))
            if ch >= HERO_PX or zr >= HERO_SCALE or ((rin or not vis) and top and (ch >= 1.0 or zr >= 0.01)):
                keys = {stage_key(plan, r) for r in mem}
                comp = name if name in keys else next((k for k in sorted(keys) if k.split("·")[0] == base), name)
                out.append({"kind": "rig", "rig": name, "mv": mv, "ta": mv["ta"], "tb": mv["tb"], "amp": max(ch, zr * 400),
                            "visible": vis, "tag": "key" if vis else "in", "comp": comp,
                            "travel": ch >= HERO_PX or zr >= HERO_SCALE})
    # camera: push-through / whip exits and big push presets
    ex = sh.get("exit") or {}
    if ex.get("type") in ("push", "whip-left", "whip-right", "whip-up", "whip-down") and ex.get("on") != "rig":
        P = _pm(plan)
        d = plan.t(ex.get("dur", P.SHOT_EXIT_DUR.get(ex["type"], "20f")))
        out.append({"kind": "camera", "ta": t1 - d, "tb": t1, "amp": 999.0, "visible": True, "tag": "camera",
                    "exit": ex["type"], "comp": "@camera"})
    for it in sh.get("camera", []) or []:
        if isinstance(it, dict) and isinstance(it.get("push"), dict):
            p = it["push"]
            if p.get("ratio", 1) >= 1.6 or p.get("z", 0) >= 0.35:
                ta = t0 + plan.t(it.get("t", 0))
                out.append({"kind": "camera", "ta": ta, "tb": ta + plan.t(p.get("dur", "36f")), "amp": 999.0, "visible": True,
                            "tag": "camera", "exit": "push", "comp": "@camera"})
    return out


def _shot_rigs(c, sid):
    names = set()
    for r in c.recs:
        if r.sid == sid:
            for n in _chain(c.plan, getattr(r, "rig", None)):
                if not n.startswith("@") and not n.endswith("/motion"):
                    names.add(n)
    return sorted(names)


def _members(c, name):
    return [r for r in c.recs if name in _chain(c.plan, getattr(r, "rig", None))]


def _cam_antic(c, h):
    cam = getattr(c.plan, "cam", None)
    if cam is None:
        return False
    fa = c.fr(h["ta"])
    ch = "z" if h["exit"] == "push" else ("x" if h["exit"] in ("whip-left", "whip-right") else "y")
    try:
        v1 = cam.value(min(fa + int(round(6 * c.k60)), c.fr(h["tb"])))[ch] - cam.value(fa)[ch]
        lo = int(round(14 * c.k60))
        vals = [cam.value(f)[ch] for f in range(fa - lo, fa + 1)]
    except Exception:
        return False
    if not vals or abs(v1) < 1e-9:
        return False
    rev = vals[-1] - max(vals) if v1 > 0 else vals[-1] - min(vals)     # moved against the main direction before it
    lim = 0.01 if ch == "z" else 0.02
    return (rev < -lim) if v1 > 0 else (rev > lim)


def _has_antic(c, h):
    plan = c.plan
    tol = (ANTIC_GAP_F + 0.5) / c.F * c.k60     # the reverse ends <= 2 f before the main move (+ round-off slack)
    if h["kind"] == "camera":
        return _cam_antic(c, h)
    recs = [h["rec"]] if h["kind"] == "layer" else _members(c, h["rig"])
    for r in recs:
        for m in macros_of(r, plan):
            if m["kind"] in ("antic", "press") and h["ta"] - 12 / c.F * c.k60 - 1e-6 <= m["t"] + m["dur"] <= h["ta"] + tol:
                return True
    rigs_ = [h["rig"]] if h["kind"] == "rig" else [n for n in _chain(plan, getattr(h["rec"], "rig", None))]
    for n in rigs_:                                     # rig-level macros (plan.rig_info)
        for m in rig_macros(plan, n):
            if m["kind"] in ("antic", "press") and h["ta"] - 12 / c.F * c.k60 - 1e-6 <= m["t"] + m["dur"] <= h["ta"] + tol:
                return True
    if h["kind"] == "layer":
        rec, S = h["rec"], c.S(h["rec"])
        mv = h["mv"]
        for p in c.moves(rec):
            if p is mv or not (0 <= mv["ta"] - p["tb"] <= tol):
                continue
            fa, fb = c.fr(p["ta"]), c.fr(p["tb"])
            dpx = np.array([S.x[S.i(fb)] - S.x[S.i(fa)], S.y[S.i(fb)] - S.y[S.i(fa)]])
            hpx = np.array([S.x[S.i(c.fr(mv["tb"]))] - S.x[S.i(c.fr(mv["ta"]))], S.y[S.i(c.fr(mv["tb"]))] - S.y[S.i(c.fr(mv["ta"]))]])
            ds = S.ws[S.i(fb)] / max(S.ws[S.i(fa)], 1e-9) - 1
            hs = S.ws[S.i(c.fr(mv["tb"]))] / max(S.ws[S.i(c.fr(mv["ta"]))], 1e-9) - 1
            pos_ok = np.linalg.norm(dpx) >= ANTIC_MIN_PX and float(dpx @ hpx) < 0 and np.linalg.norm(hpx) >= ANTIC_RATIO * np.linalg.norm(dpx)
            sc_ok = abs(ds) >= ANTIC_MIN_SCALE and ds * hs < 0 and abs(hs) >= ANTIC_RATIO * abs(ds)
            if pos_ok or sc_ok:
                return True
    else:
        mv = h["mv"]
        for p in rig_moves(plan, h["rig"]):
            if p is mv or not (0 <= mv["ta"] - p["tb"] <= tol):
                continue
            dp, hp = np.array([p["dx"], p["dy"]]), np.array([mv["dx"], mv["dy"]])
            ds, hs = p["zoom1"] / p["zoom0"] - 1, mv["zoom1"] / mv["zoom0"] - 1
            if (np.linalg.norm(dp) >= ANTIC_MIN_PX and dp @ hp < 0 and np.linalg.norm(hp) >= ANTIC_RATIO * np.linalg.norm(dp)) or \
                    (abs(ds) >= ANTIC_MIN_SCALE and ds * hs < 0 and abs(hs) >= ANTIC_RATIO * abs(ds)):
                return True
    return False


def _hname(c, h):
    if h["kind"] == "layer":
        return _label(c.plan, h["rec"])
    if h["kind"] == "rig":
        return f"rig {h['rig']}"
    return f"camera {h['exit']}"


def check_antic(c, heroes):
    plan = c.plan
    # a wind-up is a budget (seniorbar B20: at most two per film), not a duty: heroes without one are not named
    for rec in c.recs:
        if isinstance(rec.L.get("in"), dict) and rec.L["in"].get("antic"):
            c.add("INFO", "P-ANTIC", rec.sid, f"{_label(plan, rec)}: antic on \"in\" is invisible (the layer is transparent then); "
                  f"put it on a key or the rig")


def check_stage(c, heroes):
    plan = c.plan
    F = c.F
    win = int(round(STAGE_WIN_F * c.k60))
    for sid, hs in heroes.items():
        sh = _shot(plan, sid)
        recs = [r for r in c.recs if r.sid == sid]
        if not recs:
            continue
        f0, f1 = sh["_f0"], sh["_f1"]
        n = f1 - f0 + 1
        comps = {}
        for r in recs:
            S = c.S(r)
            E = np.zeros(n)
            D = np.zeros(n)
            sp = S.speed()
            e = sp * np.sqrt(S.area()) * S.op
            for i, f in enumerate(S.f):
                if f0 <= f <= f1:
                    E[f - f0] = e[i]
                    D[f - f0] = sp[i] * (S.op[i] > 0.05)
            key = stage_key(plan, r)
            cE, cD = comps.get(key, (np.zeros(n), np.zeros(n)))
            comps[key] = (np.maximum(cE, E), np.maximum(cD, D))
        loops = [r for r in recs if _life0(plan, r) is not None]
        seen = {}
        # staging onsets: visible hero moves, component (rig) entrances and entrances travelling >= 120 px; one per
        # staging unit and window (the chars of one title are one onset)
        for h in sorted(hs, key=lambda h: h["ta"]):
            fa = c.fr(h["ta"])
            if h["kind"] == "camera" or not (h["visible"] or h["kind"] == "rig" or h.get("travel")):
                continue
            if any(abs(fa - f) <= win * 2 for f in seen.get(h["comp"], [])):
                continue
            seen.setdefault(h["comp"], []).append(fa)
            fb = c.fr(h["tb"])
            a, b = max(fa - win, f0), min(fa + win, f1)
            hk = h["comp"]
            pe = float(comps.get(hk, (np.zeros(n),))[0][max(fa - f0, 0):max(fb - f0, 0) + 1].max(initial=0.0))
            if pe <= 0:
                continue
            why = []
            # a component and its own sub-rigs / parent rigs are one staging unit
            fam = set(_chain(plan, hk))
            other = {k: v for k, v in comps.items() if k != hk and k not in fam and hk not in _chain(plan, k)}
            strong = [k for k, (E, D) in other.items() if E[a - f0:b - f0 + 1].max(initial=0.0) > STAGE_RATIO * pe]
            if strong:
                why.append(f"{len(strong)} other component(s) move with > {STAGE_RATIO:.2f}x its energy ({', '.join(map(str, strong[:3]))})")
            sec = [k for k, (E, D) in other.items() if D[a - f0:min(fb, f1) - f0 + 1].sum() > STAGE_AMP * h["amp"]]
            if len(sec) > STAGE_MAX_SEC:
                why.append(f"{len(sec)} secondaries travel > {STAGE_AMP * 100:.0f} % of its amplitude")
            lw = _loud_loops(c, loops, fa, fb)
            if lw:
                why.append(f"loops above 3 % / 4 px / 3 deg: {', '.join(lw[:3])}")
            if why:
                c.add("WARN", "P-STAGE", sid, f"{sid} f{fa} hero {_hname(c, h)}: " + "; ".join(why) + ": one primary at a time, "
                      f"secondaries <= 0.67x and quiet loops during it")
        for (la, lb, why_) in ((getattr(plan.cam, "shots", None) and next((s.get("locks") for s in plan.cam.shots if s["id"] == sid), [])) or []):
            if why_ != "read":
                continue
            lw = _loud_loops(c, loops, la, lb)
            if lw:
                c.add("WARN", "P-STAGE", sid, f"{sid} read f{la}-f{lb}: loops above 3 % / 4 px / 3 deg while the text is read: "
                      f"{', '.join(lw[:4])}")


def _loud_loops(c, loops, fa, fb):
    out = []
    for r in loops:
        S = c.S(r)
        l0 = c.fr(_life0(c.plan, r))
        a, b = max(fa, l0), fb
        if b <= a:
            continue
        ia, ib = S.i(a), S.i(b)
        if ib <= ia or S.op[ia:ib + 1].max() < 0.3:
            continue
        px = max(np.ptp(S.x[ia:ib + 1]), np.ptp(S.y[ia:ib + 1]))
        sc = np.ptp(S.ws[ia:ib + 1]) / max(S.ws[ia:ib + 1].mean(), 1e-6)
        ro = np.ptp(S.rot[ia:ib + 1])
        if px > LOOP_PX or sc > LOOP_SCALE or ro > LOOP_ROT:
            out.append(r.id)
    return out


def check_follow(c):
    plan = c.plan
    F = c.F
    for sid in sorted({r.sid for r in c.recs}):
        recs = [r for r in c.recs if r.sid == sid]
        for name in _shot_rigs(c, sid):
            mem = _members(c, name)
            if len(mem) < 2:
                continue
            # container overshoot + text-child overshoot (rule 10)
            for mv in rig_moves(plan, name):
                if mv["legs"] < 2 and not (mv["curve"] and (max(mv["curve"][1], mv["curve"][3]) > 1)):
                    continue
                for r in mem:
                    if r.kind != "text":
                        continue
                    for m in c.moves(r):
                        if "scale" in m["chs"] and m["ta"] < mv["tb"] and m["tb"] > mv["ta"]:
                            S = c.S(r)
                            ia, ib = S.i(c.fr(m["ta"])), S.i(c.fr(m["tb"]) + int(SETTLE_F * c.k60))
                            end = S.s[S.i(c.fr(m["tb"]))]
                            if end > 0 and S.s[ia:ib + 1].max() / end - 1 > 0.005:
                                c.add("WARN", "P-FOLLOW", sid, f"{_label(plan, r)}: text overshoots on top of its overshooting "
                                      f"container {name} (rule 10: the container springs, text follows without overshoot)")
                                break
        # equal unrigged moves
        sig = {}
        for r in recs:
            if component_of(plan, r):
                continue
            S = c.S(r)
            for m in c.moves(r):
                if m["tag"] in ("gen", "out"):
                    continue
                fa, fb = c.fr(m["ta"]), c.fr(m["tb"])
                dvec = (round((S.x[S.i(fb)] - S.x[S.i(fa)]) / 2), round((S.y[S.i(fb)] - S.y[S.i(fa)]) / 2),
                        round(_scale_ratio(S, fa, fb), 2))
                if dvec == (0, 0, 0.0):
                    continue
                sig.setdefault(dvec, []).append((fa, fb - fa, r))
        for dvec, lst in sig.items():
            lst.sort(key=lambda x: x[0])
            used = set()
            for i, (fa, d, r) in enumerate(lst):
                if i in used:
                    continue
                grp = [j for j, (fb_, d2, r2) in enumerate(lst) if abs(fb_ - fa) <= 1 and abs(d2 - d) <= 1]
                ids = {lst[j][2].lid for j in grp}
                if len(ids) >= 3:
                    used.update(grp)
                    c.add("WARN", "P-FOLLOW", sid, f"{sid} f{fa}: {len(ids)} layers off any component rig move together (same "
                          f"start, {d}f, same delta: {', '.join(sorted(x.split('.', 1)[-1] for x in ids)[:5])}): group them under "
                          f"a component rig, primary on the rig, children follow")


def _linear_ok(rec, m, l0):
    return l0 is not None and m["ta"] >= l0 - 1e-6


def check_slow(c):
    plan = c.plan
    P = _pm(plan)
    ino = [P.EASE.get("inout"), P.EASE.get("inout-soft")]
    for rec in c.recs:
        S = c.S(rec)
        mech = _is_mech(rec) or rec.L.get("role") == "ambient"      # one slow drift behind the message may run evenly
        l0 = _life0(plan, rec)
        lin, mushy, breath = [], [], []
        if "_ctr" not in rec.L:
            for m in c.moves(rec):
                if _unseen(c, S, m):
                    continue
                for (ta, tb, va, vb, cv_, ch) in m["legs"]:
                    if ch not in ("position_x", "position_y", "scale", "rotation"):
                        continue
                    nfr = (tb - ta) * c.F
                    amp = _amp(plan, S, ch, vb - va)
                    big = (amp >= SLOW_PX if ch.startswith("position") else
                           abs(vb - va) / (rec.base_vals.get("scale", 1.0) or 1.0) >= SLOW_SCALE if ch == "scale" else abs(vb - va) >= SLOW_ROT)
                    if cv_ is None and nfr >= SLOW_F * c.k60 and big and not mech and not _linear_ok(rec, m, l0):
                        lin.append((int(round(ta * c.F)), int(round(nfr)), ch))
                    if ch == "rotation" and abs(vb - va) >= 180 and _symmetric_s(cv_) and not mech:
                        breath.append((int(round(ta * c.F)), vb - va))
                fa, fb = c.fr(m["ta"]), c.fr(m["tb"])
                if any(_curve_eq(m["curve"], e) for e in ino if e) and _chord(S, fa, fb) >= MUSHY_PX:
                    mushy.append((fa, _chord(S, fa, fb)))
        if lin:
            a = lin[0]
            c.add("WARN", "P-SLOW", rec.sid, f"{_label(plan, rec)}: {len(lin)} linear {a[2]} segment(s) >= {SLOW_F}f (f{a[0]}, {a[1]}f): "
                  f"slow in / out, or mark it \"mech\" / use `spin` if it is a machine")
        for fa, d in mushy[:1]:
            c.add("WARN", "P-SLOW", rec.sid, f"{_label(plan, rec)} f{fa}: inout on a {d:.0f} px travel (mushy symmetric S): use "
                  f"`move-long` (asymmetric)")
        for fa, d in breath[:1]:
            c.add("WARN", "P-SLOW", rec.sid, f"{_label(plan, rec)} f{fa}: {d:.0f} deg on a symmetric S curve: the machine breathes; "
                  f"use `spin` (ramp-in, linear body, ramp-out) and \"mech\"")
        L = rec.L
        for nm in ("draw", "reveal", "grow"):
            g = L.get(nm)
            for sp in (g if isinstance(g, list) else [g]):
                if isinstance(sp, dict) and sp.get("ease") == "linear" and plan.t(sp.get("dur", "24f")) * c.F >= SLOW_F * c.k60 and not _is_mech(rec):
                    c.add("WARN", "P-SLOW", rec.sid, f"{_label(plan, rec)}: {nm} {sp.get('dur')} linear: draws read as machines; "
                          f"use `enter-long`")


def _unseen(c, S, m, thr=0.3):
    """True when the layer is (nearly) transparent for the whole move: max opacity over [ta, tb] < thr (baked cursor /
    camera-compensation keys keep running after a fade-out; nobody sees that path)."""
    ia, ib = S.i(c.fr(m["ta"])), S.i(c.fr(m["tb"]))
    seg = S.op[ia:ib + 1]
    return len(seg) > 0 and float(np.max(seg)) < thr


def _explicit_arc(rec, m, plan):
    """True / False / None: the plan gave "arc" for this move (0 = opt out)."""
    t = m["ta"]
    sh = _shot(plan, rec.sid)
    for k in rec.L.get("keys") or []:
        if "arc" in k and abs(sh["_t0"] + plan.t(k.get("t", 0)) - t) <= 1.5 / plan.F:
            return bool(k["arc"])
    inn = rec.L.get("in")
    if isinstance(inn, dict) and "arc" in inn and m["tag"] == "in":
        return bool(inn["arc"])
    out = rec.L.get("out")
    if isinstance(out, dict):
        # plan.py: exits are straight unless they ask (arc default 0 = opt out); baked pieces of the exit (camera
        # compensation, tracked paths: "gen" moves inside the exit's window) follow the exit
        win = [(s[0], s[0] + s[1]) for s in (getattr(rec, "segs", None) or []) if s[5] == "out"]
        if m["tag"] == "out" or (m["tag"] == "gen" and any(a - 1e-6 <= t <= b + 1e-6 for a, b in win)):
            return bool(out.get("arc", 0))
    for mm in macros_of(rec, plan):
        if mm["kind"] == "arc" and abs(mm["t"] - t) <= 1.5 / plan.F:
            return bool((mm.get("params") or {}).get("arc", 1))
    return None


def check_arc(c):
    plan = c.plan
    for rec in c.recs:
        S = c.S(rec)
        done = False
        for m in c.moves(rec):
            if done or not ({"position_x", "position_y"} & m["chs"]) or _unseen(c, S, m):
                continue
            fa, fb = c.fr(m["ta"]), c.fr(m["tb"])
            sag, ch, apex = _sagitta(S, fa, fb)
            if ch < ARC_MIN:
                continue
            ia, ib = S.i(fa), S.i(fb)
            dx, dy = abs(S.x[ib] - S.x[ia]), abs(S.y[ib] - S.y[ia])
            two = min(dx, dy) >= 0.2 * ch
            ex = _explicit_arc(rec, m, plan)
            if ex is False:
                continue
            r = sag / ch
            if r > ARC_MAX:
                c.add("WARN", "P-ARC", rec.sid, f"{_label(plan, rec)} f{fa}: arc sagitta {r * 100:.0f} % of the {ch:.0f} px chord "
                      f"(> {ARC_MAX * 100:.0f} %): a loop, not an arc")
                done = True


def _sibling_sets(c):
    """[(sid, name, [recs ordered by entrance start])] of staggers, splits, id-stem rows and components."""
    plan = c.plan
    sets = []
    seen = set()
    by_shot = {}
    for r in c.recs:
        by_shot.setdefault(r.sid, []).append(r)
    for sid, recs in by_shot.items():
        sh = _shot(plan, sid)
        cand = []
        for st in sh.get("stagger", []) or []:
            ids = st.get("ids") or []
            cand.append((f"stagger {ids[0] if ids else ''}..", [r for r in recs if r.id in ids]))
        fam = {}
        for r in recs:
            if "_word" in r.L:
                fam.setdefault(str(r.id).rsplit(".", 1)[0], []).append(r)
        for k, v in fam.items():
            cand.append((f"split {k}", v))
        stem = {}
        for r in recs:
            m = re.match(r"^([A-Za-z_]+?)(\d+)$", str(r.id))
            if m and "_word" not in r.L:
                stem.setdefault(m.group(1), []).append(r)
        for k, v in stem.items():
            cand.append((f"{k}*", v))
        for name, lst in cand:
            lst = [r for r in lst if _in_moves(c, r) or (isinstance(r.L.get("in"), dict))]
            key = frozenset(r.lid for r in lst)
            if len(lst) < CV_MIN_N or key in seen:
                continue
            seen.add(key)
            sets.append((sid, name, sorted(lst, key=lambda r: _in_start(c, r))))
    return sets


def _in_start(c, r):
    ins = [s for s in (getattr(r, "segs", None) or []) if s[5] in ("in", "in-fade")]
    return min(s[0] for s in ins) if ins else r.c0


def _in_sig(c, r):
    ins = _in_moves(c, r)
    sp = any(m["kind"] == "spring" for m in macros_of(r, c.plan))
    if ins:
        m = ins[0]
        return (json.dumps(m["curve"]), int(round(m["dur"] * c.F)), sp)
    s = [x for x in (getattr(r, "segs", None) or []) if x[5] == "in-fade"]
    return (json.dumps(s[0][4]) if s else "none", int(round(s[0][1] * c.F)) if s else 0, sp)


def check_time(c):
    plan = c.plan
    # lengths go by role (seniorbar B7), steps inside a wave are even or slowing (B10)
    for r in c.recs:
        lst = r.chk.get("rotation")
        if lst:
            S = c.S(r)
            dr = np.abs(np.diff(S.rot))
            if len(dr) and dr.max() > ROT_MAX:
                i = int(dr.argmax())
                c.add("FAIL", "P-TIME", r.sid, f"{_label(plan, r)} f{int(S.f[i])}: rotation {dr.max():.0f} deg/f (> {ROT_MAX:.0f}): "
                      f"strobes (wagon wheel); use `spin` with deg_per_s")
        for s in getattr(r, "segs", None) or []:
            if s[1] <= 0 and s[5] not in ("in-fade", "out-fade"):
                c.add("FAIL", "P-TIME", r.sid, f"{_label(plan, r)}: a {s[5]} segment at f{c.fr(s[0])} lasts {s[1] * c.F:.0f}f (<= 0)")
                break


def check_exag(c):
    plan = c.plan
    k = c.k60
    for r in c.recs:
        if "_ctr" in r.L:
            continue
        S = c.S(r)
        msgs = []
        for m in c.moves(r):
            if "scale" not in m["chs"] or _unseen(c, S, m):
                continue
            fa, fb = c.fr(m["ta"]), c.fr(m["tb"])
            ia, ib = S.i(fa), S.i(fb)
            s0, s1 = S.s[ia], S.s[ib]
            if s1 <= 1e-6 or abs(s1 - s0) / s1 < 0.02:
                continue
            seg = S.s[ia:ib + 1] / s1
            if s0 < s1:
                j = int(np.argmax(seg))
                pk = float(seg[j]) - 1
            else:
                j = int(np.argmin(seg))
                pk = 1 - float(seg[j])
            if pk <= 5e-4:
                continue
            w = S.w * s1
            fp = int(S.f[ia + j])
            if pk > EXAG_FAIL:
                c.add("FAIL", "P-EXAG", r.sid, f"{_label(plan, r)} f{fp}: overshoot {pk * 100:.0f} % (> {EXAG_FAIL * 100:.0f} %): reads as a glitch")
                continue
            # tolerance: a class spring of exactly 3 / 4 % samples as 0.04 + 1e-17
            late = fp + int(round(SETTLE_F * k))
            if late < c.fr(m["tb"]) and abs(S.s[S.i(late)] / s1 - 1) > SETTLE_TOL:
                msgs.append(f"not settled 60f after its peak f{fp}")
        for msg in msgs[:2]:
            c.add("WARN", "P-EXAG", r.sid, f"{_label(plan, r)}: {msg}")
    # rig zoom overshoot (cards / components)
    for sid in sorted({r.sid for r in c.recs}):
        for name in _shot_rigs(c, sid):
            mem = _members(c, name)
            if not mem:
                continue
            w = max((c.S(r).w for r in mem), default=0.0)
            for mv in rig_moves(plan, name):
                if mv["legs"] < 2 or abs(mv["zoom1"] - mv["zoom0"]) / max(mv["zoom1"], 1e-6) < 0.02:
                    continue
                ts = np.arange(c.fr(mv["ta"]), c.fr(mv["tb"]) + 1) / c.F
                zz = np.array([np.linalg.norm(plan.poser.world(name, t)[:3, 0]) for t in ts]) / mv["zoom1"]
                pk = float(zz.max() - 1 if mv["zoom0"] < mv["zoom1"] else 1 - zz.min())
                if pk > EXAG_FAIL:
                    c.add("FAIL", "P-EXAG", sid, f"rig {name}: overshoot {pk * 100:.0f} % (> {EXAG_FAIL * 100:.0f} %)")


def check_pivot(c):
    plan = c.plan
    P = _pm(plan)
    for r in c.recs:
        pv = r.L.get("pivot")
        if pv is None:
            continue
        fx, fy = PIVOTS.get(pv, (0.5, 0.5)) if isinstance(pv, str) else (float(pv[0]), float(pv[1]))
        S = c.S(r)
        sh = _shot(plan, r.sid)
        for m in c.moves(r):
            if not ({"scale", "stretch_x", "stretch_y"} & m["chs"]):
                continue
            src = m.get("src")
            authored = False
            if m["tag"] == "in" and isinstance(r.L.get("in"), dict):
                pre = dict(P.IN.get(r.L["in"].get("p", "rise"), {}))
                pre.update(r.L["in"].get("from", {}))
                authored = bool({"dx", "dy", "x", "y"} & set(pre))
            elif src is not None and isinstance(src[3], dict):
                authored = bool({"dx", "dy", "x", "y"} & set(src[3]))
            if authored:
                continue
            ia, ib = S.i(c.fr(m["ta"])), S.i(c.fr(m["tb"]))
            ws = S.ws[ia:ib + 1]
            X = S.x[ia:ib + 1] + (fx - 0.5) * S.w * ws * S.sx[ia:ib + 1]
            Y = S.y[ia:ib + 1] + (fy - 0.5) * S.h * ws * S.sy[ia:ib + 1]
            d = float(np.max(np.hypot(X - X[0], Y - Y[0]))) if len(X) else 0.0
            if d > PIVOT_PX:
                c.add("WARN", "P-PIVOT", r.sid, f"{_label(plan, r)} f{c.fr(m['ta'])}: pivot {pv} drifts {d:.1f} px during the scale "
                      f"(> {PIVOT_PX:.0f}): scale acts about the centre; let plan.py compensate (one scale channel per segment) "
                      f"or put the scale on the component rig whose pos is the pivot")
                break


def check_appeal(c):
    plan = c.plan
    sets = list(_sibling_sets(c))
    comps = {}
    for r in c.recs:
        k = component_of(plan, r)
        if k:
            comps.setdefault((r.sid, k), []).append(r)
    for (sid, k), lst in comps.items():
        lst = [r for r in lst if _in_moves(c, r)]
        if len(lst) >= 4:
            sets.append((sid, f"component {k}", sorted(lst, key=lambda r: _in_start(c, r))))
    done = set()
    for sid, name, lst in sets:
        kinds = {r.kind for r in lst}
        ws = [max(c.S(r).w, 1.0) for r in lst]
        if len(kinds) != 1 or max(ws) > 1.2 * min(ws) / 0.8 + 1e-9 or len(lst) < 4:
            continue
        sig = [_in_sig(c, r) for r in lst]
        ev, od = set(sig[0::2]), set(sig[1::2])
        key = frozenset(r.lid for r in lst)
        if len(ev) == 1 and len(od) == 1 and ev != od and key not in done:
            done.add(key)
            a, b = sig[0], sig[1]
            c.add("WARN", "P-APPEAL", sid, f"{sid} {name}: entrances alternate by index ({a[1]}f / {b[1]}f, curves differ): parity "
                  f"variety reads as a pattern; vary by size / role, or jitter the stagger")
    for (sid, k), lst in comps.items():
        fams = set()
        for r in lst:
            for m in _in_moves(c, r):
                fams.add(_family(m["curve"], any(x["kind"] == "spring" for x in macros_of(r, plan))))
                break
        if len(fams) > 3:
            c.add("INFO", "P-APPEAL", sid, f"component {k}: {len(fams)} entrance families ({', '.join(sorted(fams))}): one voice per component")


def check_struct(c):
    plan = c.plan
    if plan.p.get("structure") is False:
        c.add("INFO", "P-STRUCT", "", "\"structure\": false: no shot root nulls, labels or AstraCut groups (timeline reads as loose layers)")
    by = {}
    for r in c.recs:
        by.setdefault(r.sid, []).append(r)
    for sid, recs in by.items():
        comps = {}
        for r in recs:
            k = component_of(plan, r)
            if k:
                comps.setdefault(k, set()).add(r.lid)
        n_own = len({re.sub(r"(-(n|h|t|e|m)\d+|-pre|-suf\d*|\.[cwl]\d+(-p2)?)$", "", r.lid) for r in recs})   # a counter or split text is one
        if n_own > STRUCT_MAX and not comps:
            c.add("WARN", "P-STRUCT", sid, f"{sid}: {n_own} layers and no component rig: one shot-local rig per visual unit "
                  f"(card, chip row, title), \"rig\": \"<name>\" on its layers, primary motion on the rig")
        for k, ids in comps.items():
            kids = [n for n in _nulls(plan) if (_nulls(plan)[n] or {}).get("_parent") == k]
            if len(ids) == 1 and not kids:
                c.add("INFO", "P-STRUCT", sid, f"component {k} has 1 member ({next(iter(ids))}): a rig earns its keep with >= 2")


def run(plan):
    """All P-* rules -> [(level, code, sid, msg)]."""
    c = Ctx(plan)
    heroes = {}
    for sid in [s["id"] for s in plan.p.get("shots", []) if "_f0" in s]:
        try:
            heroes[sid] = _heroes(c, sid)
        except Exception:
            heroes[sid] = []
    for fn in (check_squash, check_tele, check_slow, check_arc, check_time, check_exag, check_pivot, check_follow,
               check_appeal, check_struct):
        try:
            fn(c)
        except Exception as e:
            c.add("INFO", "P-ERR", "", f"{fn.__name__} skipped ({type(e).__name__}: {e})")
            if os.environ.get("PRINCIPLES_DEBUG"):
                import traceback
                traceback.print_exc()
    for fn in (check_antic, check_stage):
        try:
            fn(c, heroes)
        except Exception as e:
            c.add("INFO", "P-ERR", "", f"{fn.__name__} skipped ({type(e).__name__}: {e})")
            if os.environ.get("PRINCIPLES_DEBUG"):
                import traceback
                traceback.print_exc()
    c.heroes = heroes
    plan._principles_ctx = c
    return c.out


def table_lines(plan, res):
    shots = [s["id"] for s in plan.p.get("shots", [])]
    lines = ["\n== principles (Disney 12 -> UI, P-*)  W = WARN, F = FAIL, i = INFO"]
    head = f"  {'shot':<8}" + "".join(f"{r[2:]:>9}" for r in RULES)
    lines.append(head)
    for sid in shots + [""]:
        row = []
        any_ = False
        for r in RULES:
            w = sum(1 for lv, cd, s, _ in res if cd == r and s == sid and lv == "WARN")
            f = sum(1 for lv, cd, s, _ in res if cd == r and s == sid and lv == "FAIL")
            i = sum(1 for lv, cd, s, _ in res if cd == r and s == sid and lv == "INFO")
            any_ |= bool(w or f or i)
            cell = " ".join(x for x in (f"{f}F" if f else "", f"{w}W" if w else "", f"{i}i" if i else "") if x) or "-"
            row.append(f"{cell:>9}")
        if sid or any_:
            lines.append(f"  {sid or '(plan)':<8}" + "".join(row))
    ctx = getattr(plan, "_principles_ctx", None)
    if ctx is not None:
        for sid in shots:
            hs = ctx.heroes.get(sid, [])
            vis = [h for h in hs if h["visible"]]
            if hs:
                lines.append(f"  {sid}: {len(hs)} hero move(s), {len(vis)} visible, "
                             f"{sum(1 for h in vis if _has_antic(ctx, h))} anticipated")
    return lines


def _emit(plan, level, msg):
    if level == "INFO":
        plan.info.append(msg)
    elif level == "FAIL":
        if not isinstance(getattr(plan, "fails", None), list):
            plan.fails = []
        plan.fails.append(msg)
        plan.warn.append("FAIL " + msg)
    else:
        plan.warn.append(msg)


def check_hook(plan, table=False):
    """plan.py check(): add the P-* lines to plan.warn / plan.fails / plan.info; table=True prints the per-shot table
    (plan.py check --principles). Never raises. Returns [(level, code, sid, msg)]."""
    try:
        res = run(plan)
        for lv, code, sid, msg in res:
            _emit(plan, lv, msg)
        if table:
            for ln in table_lines(plan, res):
                print(ln)
        plan.principles = res
        return res
    except Exception as e:
        plan.info.append(f"principles skipped ({type(e).__name__}: {e})")
        if os.environ.get("PRINCIPLES_DEBUG"):
            import traceback
            traceback.print_exc()
        return []


# ------------------------------------------------------------------ verification without render
def _find_rec(plan, name):
    for r in plan.recs or []:
        if r.lid == name or r.id == name:
            return r
    return None


def _find_rig(plan, name):
    nulls = _nulls(plan)
    if name in nulls:
        return name
    hits = [n for n in nulls if n.endswith("/" + name) or n == f"shot:{name}" or (nulls[n] or {}).get("name") == name]
    if not hits:            # a rig label ("크루저 트럭") or display name ("S2 · 크루저 트럭")
        info = getattr(plan, "rig_info", None) or {}
        hits = [n for n, d in info.items() if n in nulls and name in ((d or {}).get("label"), (d or {}).get("display"))]
    return hits[0] if hits else None


def dump_keys(plan, name, out=print):
    """--dump-keys LAYER|RIG: per frame channel values, world centre px (1920), speed px/f, world scale, sx*sy, opacity
    and progress of the current move. Returns the lines."""
    lines = []
    rec = _find_rec(plan, name)
    if rec is not None:
        S = Samples(plan, rec)
        mvs = moves_of(plan, rec, S)
        sp = S.speed()
        lines.append(f"== dump {rec.lid}  rig {rec.rig}  clip f{int(S.f[0])}-f{int(S.f[-1])}  size {S.w:.0f}x{S.h:.0f} px")
        lines.append(f"  {'f':>5} {'x':>8} {'y':>8} {'v px/f':>7} {'scale':>7} {'sx*sy':>6} {'rot':>7} {'op':>5} {'prog':>5}  move")
        for i, f in enumerate(S.f):
            t = f / plan.F
            cur = next((m for m in mvs if m["ta"] - 1e-9 <= t <= m["tb"] + 1e-9), None)
            prog, tag = "", ""
            if cur:
                ia, ib = S.i(int(round(cur["ta"] * plan.F))), S.i(int(round(cur["tb"] * plan.F)))
                d0 = math.hypot(S.x[ia] - S.x[ib], S.y[ia] - S.y[ib]) + 0.5 * max(S.w, S.h) * abs(S.ws[ia] - S.ws[ib])
                d = math.hypot(S.x[i] - S.x[ib], S.y[i] - S.y[ib]) + 0.5 * max(S.w, S.h) * abs(S.ws[i] - S.ws[ib])
                prog = f"{(1 - d / d0) * 100:4.0f}%" if d0 > 1e-6 else ""
                tag = f"{cur['tag']} {sorted(cur['chs'])}"
            lines.append(f"  {int(f):5d} {S.x[i]:8.1f} {S.y[i]:8.1f} {sp[i]:7.2f} {S.ws[i]:7.4f} {S.sx[i] * S.sy[i]:6.3f} "
                         f"{S.rot[i] + S.rrot[i]:7.2f} {S.op[i]:5.2f} {prog:>5}  {tag}")
    else:
        rig = _find_rig(plan, name)
        if rig is None:
            lines.append(f"dump-keys: no layer or rig {name!r}")
        else:
            nd = _nulls(plan)[rig]
            keys = (nd.get("pose") or {}).get("keys") or []
            ts = [k["time"] for k in keys] or [0.0]
            f0, f1 = int(round(min(ts) * plan.F)) - 2, int(round(max(ts) * plan.F)) + 2
            lines.append(f"== dump rig {rig} ({nd.get('name')})  parent {nd.get('_parent')}  keys {len(keys)}")
            lines.append(f"  {'f':>5} {'x':>8} {'y':>8} {'v px/f':>7} {'zoom':>7} {'rot':>7}")
            prev = None
            k = 1920.0 / plan.W
            for f in range(max(f0, 0), f1 + 1):
                M = plan.poser.world(rig, f / plan.F)
                x, y = M[0, 3] * k, M[1, 3] * k
                v = math.hypot(x - prev[0], y - prev[1]) if prev else 0.0
                prev = (x, y)
                lines.append(f"  {f:5d} {x:8.1f} {y:8.1f} {v:7.2f} {np.linalg.norm(M[:3, 0]):7.4f} "
                             f"{math.degrees(math.atan2(M[1, 0], M[0, 0])):7.2f}")
    for ln in lines:
        out(ln)
    return lines


def spacing_chart(plan, name, path, every=2):
    """--spacing COMPONENT OUT.png: onion-skin boxes every 2 f of the component's layers (a still diagnostic drawn from
    sampled poses with PIL, not a render). name = rig key / rig name / layer id. Returns the PNG path."""
    from PIL import Image, ImageDraw
    rig = _find_rig(plan, name)
    recs = _members(Ctx(plan), rig) if rig else []
    if not recs:
        r = _find_rec(plan, name)
        recs = [r] if r is not None else []
    if not recs:
        raise ValueError(f"spacing: no component, rig or layer {name!r}")
    sc = 0.5
    im = Image.new("RGB", (int(1920 * sc), int(1080 * sc)), (18, 18, 24))
    g = ImageDraw.Draw(im, "RGBA")
    for x in range(0, 1920, 120):
        g.line([(x * sc, 0), (x * sc, 1080 * sc)], fill=(255, 255, 255, 14))
    for y in range(0, 1080, 120):
        g.line([(0, y * sc), (1920 * sc, y * sc)], fill=(255, 255, 255, 14))
    cols = [(124, 92, 255), (52, 211, 153), (255, 170, 60), (255, 90, 120), (90, 190, 255), (230, 230, 90)]
    for j, r in enumerate(recs):
        S = Samples(plan, r)
        mvs = moves_of(plan, r, S)
        if not mvs:
            continue
        fa = int(round(min(m["ta"] for m in mvs) * plan.F))
        fb = int(round(max(m["tb"] for m in mvs) * plan.F))
        col = cols[j % len(cols)]
        pts = []
        for f in range(fa, fb + 1, every):
            i = S.i(f)
            cx, cy = 960 + S.x[i], 540 + S.y[i]
            w, h = S.w * S.ws[i] * S.sx[i], S.h * S.ws[i] * S.sy[i]
            a = int(40 + 180 * (f - fa) / max(fb - fa, 1))
            g.rectangle([(cx - w / 2) * sc, (cy - h / 2) * sc, (cx + w / 2) * sc, (cy + h / 2) * sc],
                        outline=col + (int(a * max(S.op[i], 0.15)),))
            pts.append((cx * sc, cy * sc))
        for p in pts:
            g.ellipse([p[0] - 2, p[1] - 2, p[0] + 2, p[1] + 2], fill=col + (230,))
        if len(pts) > 1:
            g.line(pts, fill=col + (120,), width=1)
        g.text((8, 8 + 14 * j), f"{r.lid}  f{fa}-f{fb}  every {every}f", fill=col + (255,))
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    im.save(path)
    return path


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 2
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import contextlib
    import io
    import plan as P
    pl = P.Plan(argv[1])
    with contextlib.redirect_stdout(io.StringIO()):
        P.compile_plan(pl, render=False)
    if "--dump-keys" in argv:
        dump_keys(pl, argv[argv.index("--dump-keys") + 1])
        return 0
    if "--spacing" in argv:
        i = argv.index("--spacing")
        print(spacing_chart(pl, argv[i + 1], argv[i + 2]))
        return 0
    res = run(pl)
    for ln in table_lines(pl, res):
        print(ln)
    print()
    for lv, code, sid, msg in res:
        print(lv, msg)
    return 1 if any(lv == "FAIL" for lv, *_ in res) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
