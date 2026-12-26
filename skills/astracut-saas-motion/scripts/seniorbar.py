"""seniorbar.py - the senior bar on a compiled plan: checks B1-B25 and the field-name check.

plan.py check() calls check_hook(plan) after everything else; it prints one compact block (one line per finding, the worst
first, repeated findings joined, each line ends with what to change) and returns the lines for the WARN / FAIL count.

  python -X utf8 seniorbar.py PLAN.json [--json OUT]      the block alone (compiles in check mode)

Plan fields read here (all optional for plan.py; they do not change the project except where noted):
  plan   "director": {idea, tone, tone_not, signature, cut, world, palette, motif, frames, eye, joins, rhythm, camera, hero_moves,
                      curves, springs, mods, proof: id of the shot that proves the claim, energy_profile: "signature" (default) |
                      "quiet" with "reason", treatments}; "world": "one" | "acts"; "motif": "name" or {shape, source, jobs, becomes_logo}
  shot   "message": the one sentence of the shot; "kind": "montage" | "endcard" | "result"; "eye_from" / "eye_to": [x, y] screen share
         (0..1) or a layer / rig id; "motif"; "join" (written on the shot that starts at the cut): {carry: shape | leader |
         container | world | speed | place | plain, from, to: layer or rig ids, dir, peak, object, reason, + the mod fields}
  layer / rig  "role": message | support | ambient; "motif": true or its name; "bleed": true (may touch the frame edge);
         "playful": true (the one named springy part, overshoot up to 12 %)

Everything is measured on the sampled plan (principles.Samples, camera corner speed), never on the keys: springs, arcs and
follows are baked into short linear pieces. Frames below are frames at 60 fps; other rates are scaled.
A bug here never stops check: the block then says which check was skipped."""
import colorsys
import difflib
import json
import math
import os
import re
import sys

import numpy as np

SHOWPIECE = ("container", "shape", "leader")
CARRY = ("shape", "leader", "container", "world", "speed", "place", "plain")
ROLES = ("message", "support", "ambient")
LEVEL = {"FAIL": 0, "WARN": 1, "INFO": 2}
T = {"arrive_gap": 18, "arrivals": 3, "ambient": 1, "rest": 30, "rest_num": 45, "count_rest": 20, "calm": 36, "calm_win": 360,
     "calm_px": 2.0, "big_px": 154.0, "big_scale": 0.20, "peak": 2.1, "peak_fail": 1.3, "tail": 0.25, "half": 0.40, "steep": 3.2, "steep_f": 12, "drift": 6.0,
     "over_text": 0.004, "over_big": 0.015, "over_small": 0.04, "over_max": 0.12, "handover": 0.15, "eye": 0.15, "cr": 4.5,
     "cap": 0.033, "text_min": 0.02, "margin": 0.05, "curves": 4, "springs": 2, "antic": 2, "loud": 0.4,
     # energy (B23): %W the picture travels in 10 s; professional films 73-700, a film that only cuts and fades 20-60
     "travel": 90.0, "travel_goal": (150, 400), "go": 6.0, "land": 8.0, "new_frame": 12.0, "land_f": 15, "film_s": 6.0, "stage": 0.25,
     "gone": 0.0015, "gone_v": 32.0, "text_v": 16.0, "text_small": 0.06, "text_v_f": 4, "last": 84}
BANDS = {"ui": (1, 12), "small": (18, 30), "wave": (26, 55), "hero": (36, 64), "camera": (45, 80), "exit": (14, 54)}

# ------------------------------------------------------------------ field names
_COMMON = "note notes comment label"
FIELDS = {
    "plan": "project assets export canvas lens rigs camera camera_parent camera_legacy sfxdir focus look mods mods_dir motion_version "
            "structure curve_slots palette palette_de theme shots director world motif brand title data version principles groups "
            "sfx music pyramid",
    "shot": "id start dur intent enter exit rig rigs camera long layers stagger sfx mods join focus message kind eye_from eye_to "
            "motif world look structure lens",
    "layer": "id kind pos z compensate tilt rot scale opacity anchor blend blur bloom sweep reveal glass backdrop blur_motion vfx set "
             "layer rig from until tail in keys out screen bg read endcard cap ui size src w h tip_at_pos shape text font color "
             "bold italic spacing line_spacing align origin split step order jitter phase2 collapse gradient type word_color unit_in "
             "hero anim rise counter explode parts assemble life draw paint grow pivot mech class press spin focus piece role motif "
             "bleed playful reason follow bind mask stretch group fit theme reference",
    "rig": "pos tilt rot z zoom parent keys class group in out fade_members follow mods vfx press antic spring pivot role motif "
           "playful bleed w h life anchor scale opacity",
    "in": "p t dur ease amount from fade spring arc squash antic to press side dir dx dy blur",
    "out": "p t dur ease amount to fade spring arc squash antic from side dir",
    "key": "t dur to from by ease abs spring antic arc squash press spin label",
    "join": "carry from to dir peak reason object mod dur params label",
    "director": "idea tone tone_not signature cut world palette motif frames eye joins rhythm camera hero_moves curves springs mods "
                "refs data sound approved proof energy_profile reason treatments",
}
_SH = "type width stroke res cap join fill bands gradient effects fill_stops fill_range fill_axis "
SHAPES = {k: set((_SH + v).split()) for k, v in {"line": "from to", "path": "points smooth closed", "check": "size points",
                                                 "ring": "r c start sweep", "rect": "w h r"}.items()}
FIELDS = {k: set((v + " " + _COMMON).split()) for k, v in FIELDS.items()}


NO_FONT = re.compile(r"^(Inter|Pretendard)[ -]?(Bold|Regular|Display)$", re.I)


def fields_check(src):
    """[(level, where, key, level name, guess or None)] of keys no part of plan.py reads."""
    out = []

    def shape(L, where):
        sh = L.get("shape")
        ok = SHAPES.get(sh.get("type")) if isinstance(sh, dict) and isinstance(sh.get("type"), str) else None
        for k in sh if ok else ():
            if k not in ok and not k.startswith("_"):
                m = difflib.get_close_matches(k, sorted(ok), 1, 0.6)
                out.append(("WARN", where, k, "shape " + sh["type"], m[0] if m else "one of " + ", ".join(sorted(ok - set(_SH.split())) + ["width (stroke width)"])))

    def scan(obj, level, where):
        if not isinstance(obj, dict):
            return
        for k in obj:
            if k in FIELDS[level] or k.startswith("_"):
                continue
            m = difflib.get_close_matches(k, sorted(FIELDS[level]), 1, 0.74)
            out.append(("WARN" if m else "INFO", where, k, level, m[0] if m else None))

    def rigs(d, where):
        for n, r in (d or {}).items() if isinstance(d, dict) else ():
            scan(r, "rig", f"{where}{n}")
            if isinstance(r, dict):
                scan(r.get("in"), "in", f"{where}{n}.in")
                for i, k in enumerate(r.get("keys") or []):
                    scan(k, "key", f"{where}{n}.keys[{i}]")

    scan(src, "plan", "plan")
    scan(src.get("director"), "director", "director")
    rigs(src.get("rigs"), "rig ")
    for s in src.get("shots") or []:
        sid = s.get("id", "?")
        scan(s, "shot", f"shot {sid}")
        scan(s.get("join"), "join", f"{sid}.join")
        rigs(s.get("rigs"), f"{sid}/")
        for L in s.get("layers") or []:
            w = f"{sid}.{L.get('id', '?')}"
            scan(L, "layer", w)
            shape(L, w + ".shape")
            if L.get("kind") == "text" and NO_FONT.match(str(L.get("font") or "")):
                out.append(("WARN", w, "font " + str(L["font"]), "font", '"font": "Inter", "bold": true (700) or "Inter SemiBold"; an unknown name is drawn in Arial'))
            scan(L.get("in"), "in", w + ".in")
            scan(L.get("out"), "out", w + ".out")
            for i, k in enumerate(L.get("keys") or [] if isinstance(L.get("keys"), list) else []):
                scan(k, "key", f"{w}.keys[{i}]")
    return out


# ------------------------------------------------------------------ helpers
def shape_stats(p):
    """(half, tail, peak, over) of a sampled progress 0 -> 1 (pro-bar D3 definitions)."""
    p = np.asarray(p, float)
    n = len(p) - 1
    uu = np.linspace(0, 1, 601)
    y = np.maximum.accumulate(np.clip(np.interp(uu, np.linspace(0, 1, n + 1), p), 0, 1))
    t = lambda v: float(uu[min(np.searchsorted(y, v), 600)])   # noqa: E731
    span = max(t(0.98) - t(0.02), 1e-6)
    return (t(0.5) - t(0.02)) / span, (t(0.98) - t(0.90)) / span, float(np.abs(np.diff(p)).max() * n), float(p.max() - 1)


def progress(x, y, z):
    """(travel px at 1920, scale ratio - 1, progress or None) of a sampled path: position leads unless the size change is larger."""
    dx, dy = x[-1] - x[0], y[-1] - y[0]
    d = math.hypot(dx, dy)
    lz = np.log(np.maximum(z, 1e-3))
    sr = math.exp(abs(lz[-1] - lz[0])) - 1
    if d >= 16 and d / T["big_px"] >= sr / T["big_scale"]:
        return d, sr, ((x - x[0]) * dx + (y - y[0]) * dy) / d ** 2
    return d, sr, (lz - lz[0]) / (lz[-1] - lz[0]) if sr >= 0.03 else None


def runs(mask):
    """[(a, b)) index ranges where mask is true."""
    m = np.concatenate([[0], np.asarray(mask, int), [0]])
    d = np.diff(m)
    return list(zip(np.where(d == 1)[0].tolist(), np.where(d == -1)[0].tolist()))


def _rgb(c):
    if isinstance(c, str) and c.startswith("#"):
        c = c[1:]
        c = "".join(x * 2 for x in c) if len(c) in (3, 4) else c
        try:
            return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
        except ValueError:
            return None
    return None


def _wcag(rgb):
    v = [(c / 255.0) / 12.92 if c / 255.0 <= 0.04045 else ((c / 255.0 + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def contrast(a, b):
    la, lb = _wcag(a), _wcag(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def luma(rgb):
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def cv(v):
    v = np.asarray(v, float)
    return float(v.std() / v.mean()) if len(v) and v.mean() > 0 else 0.0


def _join(items, n=4):
    items = list(dict.fromkeys(items))
    return ", ".join(items[:n]) + (f" +{len(items) - n} more" if len(items) > n else "")


# ------------------------------------------------------------------ the measured plan
class Bar:
    def __init__(self, plan):
        import principles as R
        self.R, self.plan, self.F = R, plan, plan.F
        self.P = sys.modules.get(type(plan).__module__) or __import__("plan")
        self.k = plan.F / 60.0
        self.out = []                      # (level, id, key, where, text, fix)
        self.src = getattr(plan, "src", plan.p)
        c = getattr(plan, "_principles_ctx", None)
        self.c = c if c is not None else R.Ctx(plan)
        self.sh = [s for s in plan.p["shots"] if "_f0" in s]
        self.order = sorted(self.sh, key=lambda s: (s["_f0"], s["_f1"]))
        self.raw = {s["id"]: s for s in self.src["shots"]}
        self.layers = {(s["id"], str(L["id"])): L for s in self.src["shots"] for L in s.get("layers") or []}
        self.recs = {s["id"]: [r for r in self.c.recs if r.sid == s["id"]] for s in self.sh}
        self.whole = {}
        for sid, rs in self.recs.items():      # the joined line that replaces the split units is not an arrival of its own
            split = {self.base(r) for r in rs if "_word" in r.L}
            self.whole.update({(sid, self.base(r)): r for r in rs if r.kind == "text" and "_word" not in r.L and self.base(r) in split})
            self.recs[sid] = [r for r in rs if not (r.kind == "text" and "_word" not in r.L and self.base(r) in split)]
        self.cam_sh = {s["id"]: s for s in (getattr(plan.cam, "shots", None) or [])} if getattr(plan, "cam", None) else {}
        self.f_end = max(s["_f1"] for s in self.sh)
        self.corner = np.zeros(self.f_end + 2)
        if getattr(plan, "cam", None):
            cuts = {s["_f0"] for s in self.sh}
            for f in range(1, self.f_end + 1):
                self.corner[f] = 0.0 if f in cuts else float(plan.cam.corner(f))
        self.moves = self._moves()
        self.quads = {}
        self.montage = {s["id"] for s in self.sh if self.raw[s["id"]].get("kind") == "montage"}
        self.end = self._endcard()

    def add(self, level, bid, key, where, text, fix):
        self.out.append((level, bid, key, where, text, fix))

    # ---- names, roles
    def base(self, rec):
        """raw layer id of a record: split units (line.w0), counters and assembled parts belong to their layer."""
        i = str(rec.id)
        if (rec.sid, i) not in self.layers:
            i = re.sub(r"-(caret|matte|mask|n\d+)$", "", i)
        while (rec.sid, i) not in self.layers and "." in i:
            i = i.rsplit(".", 1)[0]
        return i

    def rawl(self, rec):
        return self.layers.get((rec.sid, self.base(rec))) or {}

    def rig_raw(self, name):
        n = str(name or "")
        for part in (n, n.split("·")[0]):
            if "/" in part:
                sid, r = part.split("/", 1)
                d = (self.raw.get(sid, {}).get("rigs") or {}).get(r)
            else:
                d = (self.src.get("rigs") or {}).get(part)
            if isinstance(d, dict):
                return d
        return {}

    def chain(self, name):
        return self.R._chain(self.plan, name)

    def attr(self, rec, key):
        """a layer field, or the same field on a rig above it."""
        v = self.rawl(rec).get(key, rec.L.get(key))
        if v is not None:
            return v
        for n in self.chain(getattr(rec, "rig", None)):
            v = self.rig_raw(n).get(key)
            if v is not None:
                return v
        return None

    def role(self, rec):
        v = self.attr(rec, "role")
        return v if v in ROLES else "support" if self.is_cursor(rec) else None

    def is_cursor(self, rec):
        return isinstance(rec.L.get("ui"), dict) and rec.L["ui"].get("type") == "cursor"

    def unit(self, rec):
        return self.R.stage_key(self.plan, rec)

    def kf(self, f60):
        return f60 * self.k

    def f60(self, f):
        return int(round(f / self.k))

    # ---- starts, moves
    def life0(self, rec):
        t = self.R._life0(self.plan, rec)
        if t is not None:
            return round(t * self.F)
        raw = self.rawl(rec).get("life")
        if raw and rec.sid in self.raw:
            f0 = next(s["_f0"] for s in self.sh if s["id"] == rec.sid)
            try:
                return f0 + round(min(self.plan.t(l.get("t", 0)) for l in (raw if isinstance(raw, list) else [raw])) * self.F)
            except Exception:
                return None
        return None

    def start(self, rec):
        """first frame the layer is there to see: its entrance, its rig's entrance, or the start of its clip."""
        ts = [s[0] for s in (rec.segs or []) if s[5] in ("in", "in-fade")]
        f = round((min(ts) if ts else rec.c0) * self.F)
        for n in self.chain(getattr(rec, "rig", None)):
            if self.rig_raw(n).get("in"):
                k = [m["ta"] for m in self.rmoves.get(n, [])]
                if k:
                    f = max(f, round(k[0] * self.F))
        return f

    def _moves(self):
        """every layer, rig and camera move with its sampled shape."""
        c, plan, F, out = self.c, self.plan, self.F, []
        ends = {s["id"]: s["_f1"] for s in self.sh}
        self.rmoves = {}

        def put(kind, sid, name, tag, a, x, y, z, **kw):
            d, sr, p = progress(x, y, z)
            n = len(x) - 1
            m = dict(kind=kind, sid=sid, name=name, tag=tag, f0=a, f1=a + n, d=d, sr=sr, dur=n / self.k, over=0.0, half=None, **kw)
            if p is not None and n >= 3:
                m["half"], m["tail"], m["peak"], m["ov"] = shape_stats(p)
                size = max(kw.get("size") or 0.0, 1.0)
                big = d >= 16 and d / T["big_px"] >= sr / T["big_scale"]
                if not big and sr >= 0.03:       # a curve drives the plain scale: x2 -> x1 on `enter-long` is .26 there and .23 on log size
                    m["tail"] = max(m["tail"], shape_stats((z - z[0]) / (z[-1] - z[0]))[1])
                m["over"] = max(m["ov"], 0) * (d / size if big else sr)
                m["speed"] = (d / 19.2 + 50 * sr * (kw.get("size") or 1920) / 1920) / max(n / F, 1e-6)
            m["v"] = np.hypot(np.diff(x), np.diff(y)) + 0.5 * (kw.get("size") or 960) * np.abs(np.diff(z))
            out.append(m)
        for r in c.recs:
            S = c.S(r)
            life = self.life0(r)
            merged = []           # split units and paths are baked into many short linear keys: one run = one move
            for m in c.moves(r):
                if m["tag"] == "gen" and merged and m["ta"] - merged[-1]["tb"] <= 1.5 / F and (life is None or c.fr(m["ta"]) < life):
                    merged[-1]["tb"] = max(merged[-1]["tb"], m["tb"])
                    merged[-1]["chs"] |= m["chs"]
                else:
                    merged.append(dict(m, chs=set(m["chs"])))
            for m in merged:
                a, b = S.i(c.fr(m["ta"])), S.i(c.fr(m["tb"]))
                if b - a < 1:
                    continue
                f = int(S.f[a])
                loop = life is not None and f >= life and m["tag"] not in ("in", "out")
                put("layer", r.sid, self.R._label(plan, r), "life" if loop else m["tag"], f, S.lx[a:b + 1], S.ly[a:b + 1], S.s[a:b + 1],
                    size=max(S.w, S.h) * float(np.median(S.zoom[a:b + 1])), rec=r, curve=m.get("curve"), chs=m["chs"],
                    out=m["tag"] == "out" or c.fr(m["tb"]) >= ends.get(r.sid, 0) - 1)
        for n in (getattr(plan, "rig_info", None) or {}):
            try:
                ms = self.R.rig_moves(plan, n)
            except Exception:
                continue
            self.rmoves[n] = ms
            sid = n.split("/")[0] if "/" in n else None
            kids = [r for r in c.recs if n in self.chain(getattr(r, "rig", None))]
            size = max([max(c.S(r).w, c.S(r).h) for r in kids] or [0.0])
            for m in ms:
                f = np.arange(c.fr(m["ta"]), c.fr(m["tb"]) + 1)
                if len(f) < 2:
                    continue
                M = np.array([plan.poser.world(n, q / F) for q in f])
                own = sid or next((s["id"] for s in self.sh if s["_f0"] <= f[0] < s["_f1"]), self.sh[0]["id"])
                put("rig", own, n, "key", int(f[0]), M[:, 0, 3] * 1920.0 / plan.W, M[:, 1, 3] * 1920.0 / plan.W,
                    np.linalg.norm(M[:, :3, 0], axis=1), size=size, recs=kids, curve=m.get("curve"), chs={"position_x"},
                    out=int(f[-1]) >= ends.get(own, 0) - 1)
        for g in (getattr(plan.cam, "groups", None) or []) if getattr(plan, "cam", None) else []:
            if g["preset"] in ("floor", "lock", "drift", "carry") or not g["moves"]:
                continue
            a, b = int(round(g["f0"])), int(round(g["f1e"]))
            ms = [m for m in g["moves"] if m.kind != "step" and abs(m.d) > 1e-9]
            if b - a < 3 or not ms:
                continue
            lead = max(ms, key=lambda m: float(np.ptp([m.at(f) for f in range(a, b + 1)])) * (1.0 if m.ch in ("x", "y", "z", "lm") else 0.02))
            fa, fb = int(round(lead.f0)), int(round(lead.f1))
            p = np.array([lead.at(f) for f in range(fa, fb + 1)]) / (lead.d or 1.0)
            v = self.corner[a + 1:b + 1]
            m = dict(kind="camera", sid=g["shot"], name=f"camera {g['preset']}", tag="cam", f0=a, f1=b, d=float(v.sum() / F * 19.2), sr=0.0,
                     dur=(b - a) / self.k, over=0.0, half=None, v=v * 19.2 / F, role=g["role"], preset=g["preset"], cam=g,
                     speed=float(v.mean()) if len(v) else 0.0, zoom=lead.ch in ("z", "lm"), out=g["role"] == "exit", chs=set())
            if len(p) >= 4 and lead.d:
                m["half"], m["tail"], m["peak"], m["ov"] = shape_stats(p)
                m["over"] = max(m["ov"], 0.0)
            out.append(m)
        return out

    # ---- screen geometry (shares of the frame, 0..1)
    def box(self, rec, f):
        k = (id(rec), f)
        if k not in self.quads:
            b = None
            try:
                if rec.wsize and rec.c0 * self.F - 0.5 <= f <= rec.c1 * self.F + 0.5:
                    pts, zc, Hm = self.P.layer_quad(self.plan, rec, f)
                    if pts is not None:
                        q = self.P.content_quad(self.plan, rec, f, Hm)
                        if (rec.L.get("src") or "_box" in rec.L) and rec.kind != "text":     # parts: the drawn body without its shadow pad
                            import splitproxy as SP
                            p = SP._rec_png(self.plan, rec) if rec.L.get("src") else None
                            t = SP._png_tone(p) if p else None
                            w, h = rec.plane(f / self.F, self.plan.geo)[3:]
                            sh = rec.L.get("shape") or {}
                            res = sh.get("width", 0) / rec.L["w"] if "_box" in rec.L and rec.L.get("w") else 0
                            fr = t[2] if t else None
                            if res:
                                bw, bh = [min((v + (sh.get("stroke_width") or 0) / res) * res / sh[k], 1.0) for v, k in zip(rec.L["_box"], ("width", "height"))]
                                fr = ((1 - bw) / 2, (1 - bh) / 2, (1 + bw) / 2, (1 + bh) / 2)
                            if fr:
                                q = []
                                for u, v in ((fr[0], fr[1]), (fr[2], fr[1]), (fr[2], fr[3]), (fr[0], fr[3])):
                                    z = Hm @ np.array([(2 * u - 1) * w / 2, (1 - 2 * v) * h / 2, 1.0])
                                    q.append((z[0] / z[2], z[1] / z[2]) if z[2] > 1e-9 else (0.0, 0.0))
                        xs, ys = [p[0] / self.plan.W + 0.5 for p in q], [0.5 + p[1] / self.plan.H for p in q]
                        b = (min(xs), min(ys), max(xs), max(ys))
            except Exception:
                b = None
            self.quads[k] = b
        return self.quads[k]

    def opacity(self, rec, f):
        S = self.c.S(rec)
        return float(S.op[S.i(f)])

    def find(self, sid, name):
        """records of a layer or rig id inside one shot."""
        rs = self.recs.get(sid, [])
        hit = [r for r in rs if self.base(r) == name or str(r.id) == name]
        return hit or [r for r in rs if any(n == name or n == f"{sid}/{name}" for n in self.chain(getattr(r, "rig", None)))]

    def union(self, recs, f, op=0.05):
        bs = [self.box(r, f) for r in recs if self.opacity(r, f) >= op]
        bs = [b for b in bs if b]
        return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)) if bs else None

    def _endcard(self):
        for s in reversed(self.order):
            raw = self.raw[s["id"]]
            if raw.get("kind") == "endcard" or any(w == "endcard" for _, _, w in self.cam_sh.get(s["id"], {}).get("locks") or []) \
                    or any(L.get("endcard") for L in raw.get("layers") or []):
                return s
        return None

    def bg(self, sid):
        """(list of (rgb, weight) colours, png path or None) of the shot background."""
        import ui
        for L in self.raw[sid].get("layers") or []:
            u = L.get("ui") if isinstance(L.get("ui"), dict) else {}
            if u.get("type") != "bg":
                continue
            sp = dict(getattr(ui, "BG_PRESETS", {}).get(u.get("preset"), {}), **u)
            cs = [(_rgb(sp.get("base")), 1.0)] if _rgb(sp.get("base")) else []
            g = sp.get("gradient")
            if isinstance(g, dict):
                st = next((v for v in g.values() if isinstance(v, list)), [])
                cs += [(_rgb(x[1] if isinstance(x, list) else x), 1.0) for x in st if _rgb(x[1] if isinstance(x, list) and len(x) > 1 else x)]
            elif isinstance(g, list):
                cs += [(_rgb(x), 1.0) for x in g if _rgb(x)]
            for m in sp.get("mesh") or []:
                if isinstance(m, list) and len(m) >= 3 and _rgb(m[2]):
                    cs.append((_rgb(m[2]), float(m[3]) if len(m) > 3 else 1.0))
            path = (self.plan._res.get(f"{sid}.{L['id']}") or {}).get("path") if getattr(self.plan, "_res", None) else None
            return cs, path if path and os.path.exists(path) else None
        for r in self.plan.recs or []:
            if r.sid == sid and r.bg and isinstance(r.L.get("shape"), dict):
                f = r.L["shape"].get("fill")
                f = _rgb(f) if isinstance(f, str) else tuple(f[:3]) if isinstance(f, (list, tuple)) and len(f) >= 3 else None
                if f:
                    return [(f, 1.0)], None
        return [], None

    def bg_mean(self, sid):
        cs, path = self.bg(sid)
        if path:
            try:
                from PIL import Image
                with Image.open(path) as im:
                    return tuple(np.asarray(im.convert("RGB").resize((32, 18)), float).reshape(-1, 3).mean(0))
            except Exception:
                pass
        if not cs:
            return None
        w = np.array([c[1] for c in cs])
        return tuple((np.array([c[0] for c in cs], float) * w[:, None]).sum(0) / w.sum())

    # ------------------------------------------------------------------ checks
    def b1(self):
        miss = [s["id"] for s in self.order if not str(self.raw[s["id"]].get("message") or "").strip()]
        if miss:
            self.add("FAIL", "B1", "message", miss, "no \"message\"", "write the one sentence a viewer keeps from this shot; if it needs "
                     "\"and\", split the shot")
        mont = [s["id"] for s in self.order if s["id"] in self.montage]
        if len(mont) > 1:
            self.add("FAIL", "B1", "montage", mont, f"{len(mont)} shots are \"kind\": \"montage\"", "keep one dense shot in the film")
        nor, bad = [], []
        for s in self.order:
            grp, amb, lanes = {}, set(), {}
            for r in self.recs[s["id"]]:
                ro = self.role(r)
                if (getattr(r, "piece", None) or {}).get("kind") in ("stage", "plate"):
                    continue          # the plate arrives with its parts, a collapse stage replaces them
                if ro is None:
                    ent = any(g[5] in ("in", "in-fade") for g in r.segs or []) or any(self.rig_raw(n).get("in")
                                                                                       for n in self.chain(getattr(r, "rig", None)))
                    if ent:
                        (bad if self.attr(r, "role") is not None else nor).append(f"{r.sid}.{self.base(r)}")
                elif ro == "ambient":
                    amb.add(self.base(r))
                else:
                    f = max(self.start(r), s["_f0"])
                    if self.is_cursor(r) or f <= s["_f0"] and (self.opacity(r, f) >= 0.3 or not any(g[5] in ("in", "in-fade") for g in r.segs or [])):
                        continue      # there on the cut: the frame the shot opens on, not an arrival; a cursor carries the eye
                    pc = getattr(r, "piece", None) or {}
                    if pc.get("lane"):            # a lane is one arrival, however long it draws
                        lanes[(self.base(r), pc["lane"])] = min(f, lanes.get((self.base(r), pc["lane"]), f))
                    else:
                        grp.setdefault(self.base(r), []).append(f)
            if s["id"] in self.montage:
                continue
            fs = sorted([f for v in grp.values() for f in v] + list(lanes.values()))
            cl = [fs[0]] if fs else []
            for a, b in zip(fs, fs[1:]):
                if b - a >= self.kf(T["arrive_gap"]):
                    cl.append(b)
            if len(cl) > T["arrivals"]:
                self.add("FAIL", "B1", "arrivals", [s["id"]], f"{len(cl)} arrivals at " + ", ".join(f"{self.f60(f - s['_f0'])}f" for f in cl)
                         + f" (max {T['arrivals']})", "bring them in together (starts < 18f apart), or move one to the next shot")
            if len(amb) > T["ambient"]:
                self.add("FAIL", "B1", "ambient", [s["id"]], f"{len(amb)} ambient movers ({_join(sorted(amb), 3)}; max 1)", "keep one alive, "
                         "stop the rest")
        if nor:
            self.add("FAIL", "B1", "role", nor, f"{len(set(nor))} entering layer(s) without \"role\"", "message for what the sentence says, support "
                     "for what helps it, ambient for the one living thing; delete what is none of them (a role on a rig covers its layers)")
        if bad:
            self.add("FAIL", "B1", "badrole", bad, "unknown \"role\"", "use message, support or ambient")

    def _message_moves(self, s, exits=False):
        for m in self.moves:
            if m["sid"] != s["id"] or m["kind"] == "camera" or m["tag"] == "life" or (m["out"] and not exits):
                continue
            rs = [m["rec"]] if m["kind"] == "layer" else m.get("recs") or []
            if any(self.role(r) == "message" for r in rs):
                yield m, rs

    def is_number(self, sid):
        return any("_ctr" in r.L and self.role(r) == "message" for r in self.recs[sid]) or self.raw[sid].get("kind") == "result"

    def exit_frame(self, s):
        """first frame of the way out: a leaving message layer, an exit move, or the cut."""
        e = [m["f0"] for m, _ in self._message_moves(s, True) if m["out"] and (m["f0"] > s["_f0"] + 0.5 * (s["_f1"] - s["_f0"]))]
        for r in self.recs[s["id"]]:
            if self.role(r) == "message":
                e += [round(g[0] * self.F) for g in r.segs or [] if g[5] in ("out", "out-fade")]
        e += [m["f0"] for m in self.moves if m["kind"] == "camera" and m["sid"] == s["id"] and m["out"]]
        return min(e + [s["_f1"]])

    def last_message(self, s):
        """(frame the last message move or fade-in ends, its name)."""
        best = (s["_f0"], None)
        for m, _ in self._message_moves(s):
            best = max(best, (m["f1"], m["name"]), key=lambda x: x[0])
        for r in self.recs[s["id"]]:
            if self.role(r) == "message" and (getattr(r, "piece", None) or {}).get("kind") != "stage":
                for g in r.segs or []:
                    if g[5] == "in-fade":
                        best = max(best, (round((g[0] + g[1]) * self.F), self.R._label(self.plan, r)), key=lambda x: x[0])
        return best

    def b2(self):
        for s in self.order:
            sid = s["id"]
            if sid in self.montage or s is self.end or not any(self.role(r) == "message" for r in self.recs[sid]):
                continue
            f, who = self.last_message(s)
            num = self.is_number(sid)
            need = T["rest_num"] if num else T["rest"]
            rest = self.f60(s["_f1"] - f)
            if rest < need:
                self.add("FAIL", "B2", "rest", [f"{sid} ({who or 'message'} lands {rest}f before the cut)"],
                         f"the message has no rest (need {T['rest']}f, {T['rest_num']}f for a number)",
                         "start it earlier, cut parts, or make the shot longer; do not speed it up")
            ctr = [m["f1"] for m in self.moves if m["sid"] == sid and m["kind"] == "layer" and "_ctr" in m["rec"].L and not m["out"]]
            ctr += [round((g[0] + g[1]) * self.F) for r in self.recs[sid] if "_ctr" in r.L for g in r.segs or [] if g[5] not in ("out", "out-fade")]
            ex = self.exit_frame(s)
            if ctr and self.f60(ex - max(ctr)) < T["count_rest"] and max(ctr) < ex + self.kf(60):
                self.add("FAIL", "B2", "counter", [f"{sid} ({self.f60(ex - max(ctr))}f)"], "a counter still runs less than 20f before the exit",
                         "end the count earlier; a number is read after it stops")

    def activity(self):
        """per frame: (fastest unit px/f at 1920, number of units being animated)."""
        if hasattr(self, "_act"):
            return self._act
        n = self.f_end + 1
        vmax, units = np.zeros(n), [set() for _ in range(n)]
        for r in self.c.recs:
            if (getattr(r, "piece", None) or {}).get("kind") == "stage":
                continue              # a cross-fade between identical pixels
            S = self.c.S(r)
            v = S.speed()
            chg = np.concatenate([[0.0], np.abs(np.diff(S.op))])
            vis = S.op > 0.03
            u = self.unit(r)
            for f, vi, dc, ok in zip(S.f, v, chg, vis):
                if 0 <= f < n and ok:
                    vmax[f] = max(vmax[f], vi)
                    if vi > 0.25 or dc > 0.004:
                        units[f].add(u)
        self._act = vmax, np.array([len(u) for u in units])
        return self._act

    def holds(self):
        """calm runs >= 36f inside a shot: nothing moves > 2 px/f, the camera creeps at most, <= 1 unit animated."""
        v, n = self.activity()
        calm = (v <= T["calm_px"] / self.k) & (n <= 1) & (self.corner[:len(v)] <= T["calm_px"] * 60 / 19.2)
        out = []
        for s in self.order:
            for a, b in runs(calm[s["_f0"]:s["_f1"]]):
                if b - a >= self.kf(T["calm"]):
                    out.append((s["id"], s["_f0"] + a, s["_f0"] + b))
        return out

    def b3(self):
        hs = self.holds()
        self._holds = hs
        if self.montage and len(self.sh) == 1:
            return
        win, a, miss = int(self.kf(T["calm_win"])), 0, []
        while a < self.f_end:
            b = min(a + win, self.f_end)
            if b - a < 0.5 * win and a:
                break
            if b - a >= self.kf(90) and not any(min(y, b) - max(x, a) >= self.kf(T["calm"]) for _, x, y in hs) and not all(
                    s["id"] in self.montage for s in self.order if s["_f0"] < b and s["_f1"] > a):
                miss.append(f"f{a}-f{b}")
            a = b
        if miss:
            self.add("WARN", "B3", "calm", miss, "no calm hold of 36f (0.6 s)", "end one build earlier and leave the frame alone: at most one small "
                     "thing alive, camera at a creep")
        ln = [(h[0], self.f60(h[2] - h[1])) for h in hs]
        same = [f"{a[0]} {a[1]}f / {b[0]} {b[1]}f" for a, b in zip(ln, ln[1:]) if abs(a[1] - b[1]) <= 3]
        if same:
            self.add("WARN", "B3", "same", same, "neighbouring holds have the same length", "make one clearly longer")

    def cuts(self):
        """[(shot a, shot b, join dict)] in time order; the join is on b (plan.joins), on a, or in director.joins."""
        J = getattr(self.plan, "joins", None) or {s["id"]: s["join"] for s in self.src["shots"] if isinstance(s.get("join"), dict)}
        D = (self.src.get("director") or {}).get("joins") if isinstance(self.src.get("director"), dict) else None
        out = []
        for i, (a, b) in enumerate(zip(self.order, self.order[1:])):
            j = J.get(b["id"]) or next((d for d in D or [] if isinstance(d, dict) and d.get("a") == a["id"] and d.get("b") == b["id"]), None)
            if not j and i == 0:
                j = J.get(a["id"])
            out.append((a, b, dict(j or {})))
        return out

    def b4(self):
        cs = self.cuts()
        miss = [f"{a['id']}>{b['id']}" for a, b, j in cs if not j.get("carry")]
        if miss:
            self.add("FAIL", "B4", "carry", miss, "no \"join\": {\"carry\": ...}", "say what lives through the cut (shape, leader, container, world, "
                     "speed, place), or \"plain\" with a reason")
        bad = [f"{b['id']} {j['carry']!r}" for a, b, j in cs if j.get("carry") and j["carry"] not in CARRY]
        if bad:
            self.add("FAIL", "B4", "word", bad, "unknown carry", "use one of " + ", ".join(CARRY))
        plain = [b["id"] for a, b, j in cs if j.get("carry") == "plain" and not j.get("reason")]
        lim = math.ceil(self.f_end / self.F / 20.0)
        if len(plain) > lim:
            self.add("WARN", "B4", "plain", plain, f"{len(plain)} plain cuts without a reason (max {lim}: one per 20 s)", "carry something over, or write "
                     "\"reason\"")
        obj = {}
        for a, b, j in cs:
            if j.get("carry") in SHOWPIECE:
                obj.setdefault((j["carry"], str(j.get("mod") or j.get("object") or "")), []).append(b["id"])
        rep = [f"{k[0]} at {', '.join(v)}" for k, v in obj.items() if len(v) > 1]
        if rep:
            self.add("WARN", "B4", "repeat", rep, "the same showpiece join more than once", "keep the best one; join the others by speed, place or world")
        soft = [f"{a['id']}>{b['id']}" for a, b, j in cs if j.get("carry") in ("shape", "container", "place") and not (j.get("from") and j.get("to"))]
        if soft:
            self.add("INFO", "B4", "ids", soft, "join without \"from\" / \"to\" layer or rig ids", "name them, then B5 can measure the match")

    def painted(self, r, f):
        """the fill a shape has at frame f after its "paint" steps (bands: the widest band), None = never repainted."""
        c, bands = None, (r.L.get("shape") or {}).get("_bands")
        t = (f - next(s["_f0"] for s in self.order if s["id"] == r.sid)) / self.F
        for p in r.L.get("paint") or []:
            if p.get("fill") and self.plan.t(p.get("t", 0)) + self.plan.t(p.get("dur", "12f")) / 2 <= t:
                c = p["fill"][bands["_main"]] if bands and isinstance(p["fill"], list) else p["fill"]
        return c

    def mean_light(self, s, f):
        """estimated mean luma 0..255 of the frame: background, then every visible layer over it (area x alpha x tone)."""
        import splitproxy as SP
        m = self.bg_mean(s["id"])
        if m is None:
            return None
        L = luma(m)
        for r in sorted((r for r in self.recs[s["id"]]), key=lambda r: getattr(r, "z", 0.0) or 0.0):
            b = self.box(r, f)
            if not b or self.opacity(r, f) < 0.05:
                continue
            w, h = min(b[2], 1) - max(b[0], 0), min(b[3], 1) - max(b[1], 0)
            if w <= 0 or h <= 0 or w * h < 0.02 or r.kind == "text":
                continue
            sh = r.L.get("shape") if isinstance(r.L.get("shape"), dict) else None
            if sh is not None:
                c = self.painted(r, f) or sh.get("fill")
                c = _rgb(c) if isinstance(c, str) else tuple(c[:3]) if isinstance(c, (list, tuple)) and len(c) >= 3 else None
                tone, al = (luma(c), 1.0 if not isinstance(sh.get("fill"), str) or len(sh["fill"]) != 9 else int(sh["fill"][7:9], 16) / 255.0) if c else (None, 0)
            else:
                p = SP._rec_png(self.plan, r)
                t = SP._png_tone(p) if p else None
                tone, al = (255 * (t[0] ** (1 / 2.2)), t[1]) if t else (None, 0)
                u = r.L.get("ui") if isinstance(r.L.get("ui"), dict) else {}
                if tone is None and _rgb(u.get("fill")):
                    tone, al = luma(_rgb(u["fill"])), int(u["fill"][7:9], 16) / 255.0 if len(u["fill"]) == 9 else 1.0
            if tone is not None:
                a = min(w * h, 1.0) * al * self.opacity(r, f)
                L = L * (1 - a) + tone * a
        return L

    def rig_enter(self, s, j):
        """an assembled card brings its whole rig in (dy 40, zoom .95): a carried object on that rig starts displaced."""
        L = next((x for x in self.raw[s["id"]].get("layers") or [] if x.get("id") == j.get("to")), {})
        by = [x["id"] for x in self.raw[s["id"]].get("layers") or [] if isinstance(x.get("assemble"), dict) and x["assemble"].get("enter") is not False
              and x.get("rig") and x.get("rig") == L.get("rig") and x is not L]
        return f"; {by[0]} moves the rig in with it: \"assemble\": {{\"enter\": false}} there, or another rig for {j['to']}" if by else ""

    def b5(self):
        for a, b, j in self.cuts():
            cy = j.get("carry")
            if cy not in ("shape", "container", "speed", "place") or a["_f1"] < b["_f0"] - 1:
                continue
            nm, cut = f"{a['id']}>{b['id']}", b["_f0"]
            fa = min(a["_f1"], cut) - 1
            A, B = (self.find(a["id"], str(j["from"])) if j.get("from") else []), (self.find(b["id"], str(j["to"])) if j.get("to") else [])
            for k, rs, sh in (("from", A, a), ("to", B, b)):
                if j.get(k) and not rs:
                    self.add("FAIL", "B5", "ids", [f"{nm} {k}={j[k]!r}"], "the join names an object that is not in the shot", f"use a layer or rig id")
            if A and B:
                qa, qb = self.union(A, fa), self.union(B, cut)
                if not qa or not qb:
                    self.add("FAIL", "B5", "gone", [f"{nm} ({j['from'] if not qa else j['to']} not visible at the cut)"], "the carried object is missing on one side",
                             "it must be fully visible on the last frame of A and on the first frame of B")
                    continue
                ca, cb = ((qa[0] + qa[2]) / 2, (qa[1] + qa[3]) / 2), ((qb[0] + qb[2]) / 2, (qb[1] + qb[3]) / 2)
                ar = self.plan.H / self.plan.W
                dist = math.hypot(cb[0] - ca[0], (cb[1] - ca[1]) * ar) * 100
                pa = self.union(A, fa - 1, 0.0) or qa
                step = math.hypot((qa[0] + qa[2] - pa[0] - pa[2]) / 2, (qa[1] + qa[3] - pa[1] - pa[3]) / 2 * ar) * 100
                lim = 5.0 if cy == "place" else 1.0
                if dist > max(lim, 2.5 * step if cy == "speed" else 0):
                    self.add("FAIL", "B5", "place", [f"{nm} {dist:.1f} %W"], "the carried object jumps at the cut (max 1 %W; place 5 %W)",
                             "give both sides the same centre on the cut frames" + self.rig_enter(b, j))
                if cy != "place":
                    size = lambda q: math.log(max((q[2] - q[0]) * (q[3] - q[1]), 1e-9)) / 2   # noqa: E731
                    sa, sx = size(qa) - size(pa), size(qb) - size(qa)
                    qn = self.union(B, cut + 3, 0.0) or qb
                    sb = (size(qn) - size(qb)) / 3
                    if abs(sa) >= 0.004:
                        r = sx / sa
                        if not 0.8 <= r <= 2.8:
                            self.add("FAIL", "B5", "size", [f"{nm} step {100 * (math.exp(sx) - 1):+.0f} % after {100 * (math.exp(sa) - 1):+.1f} %/f"],
                                     "the size does not run through the cut (the step must be 1-2.5x the last step of A, same direction)",
                                     "start B at the size A would have on the next frame")
                        if abs(sb) < 0.001:
                            self.add("FAIL", "B5", "stop", [nm], "A arrives at the cut moving, B starts standing still", "start B at full speed and slow down in "
                                     "20-36f (ease [0.1, 0.9, 0.2, 1])")
                    elif abs(sx) > 0.03:
                        self.add("FAIL", "B5", "size", [f"{nm} {100 * (math.exp(sx) - 1):+.0f} %"], "the carried object changes size at the cut without moving",
                                 "match the size, or let it grow through the cut" + self.rig_enter(b, j))
            if cy == "speed" and not (A and B):
                va, vb = float(self.corner[max(fa - 1, 0):fa + 1].max()), float(self.corner[cut + 1:cut + 4].min()) if cut + 4 < len(self.corner) else 0.0
                if va < 60 or vb < 30:
                    self.add("FAIL", "B5", "slow", [f"{nm} {va:.0f} / {vb:.0f} %W/s"], "a speed join must be cut at the speed peak (>= 60 %W/s before, moving on "
                             "for 3f after)", "use exit and enter {\"type\": \"speed\", \"dir\": \"left\"} on the two shots, same dir")
            la, lb = self.mean_light(a, fa), self.mean_light(b, cut)
            if la is not None and lb is not None and abs(la - lb) > 25 and cy != "place":
                self.add("WARN", "B5", "light", [f"{nm} {la:.0f} / {lb:.0f}"], "mean light differs by more than 25/255 over the cut (estimated from the plan)",
                         "carry the ground too, or let the object cover the frame at the cut")

    def exempt(self, m):
        """moves without a speed-shape rule: exits, loops, machines, type-on, followers, drifts, ambient."""
        if m["half"] is None or m["out"] or m["tag"] in ("life", "out") or m.get("speed", 0) < T["drift"]:
            return True
        if m["kind"] == "camera":
            return m["preset"] in ("follow", "drift", "floor") or m["cam"].get("ease_name") == "cruise"
        rs = [m["rec"]] if m["kind"] == "layer" else m["recs"]
        for a, b, j in self.cuts():   # the object of a shape / container join runs INTO the cut: B5 looks at it, a tail would stop it
            if j.get("carry") in ("shape", "container") and j.get("from") and m["f1"] >= b["_f0"] - self.kf(4) and m["f0"] < b["_f0"] \
                    and any(r in self.find(a["id"], str(j["from"])) for r in rs[:1]):
                return True
        q = self.union(rs, m["f1"], 0.0) if rs and m["sr"] >= T["big_scale"] else None
        if q and q[0] <= 0 and q[1] <= 0 and q[2] >= 1 and q[3] >= 1:
            return True                   # it grows out over the frame: nobody sees it land
        for r in rs[:1]:
            if self.R._is_mech(r) or self.role(r) == "ambient" or r.L.get("type") or "_ctr" in r.L or self.rawl(r).get("type") \
                    or self.is_cursor(r) and m["kind"] == "layer" and len(m["v"]) < self.kf(8):
                return True
        return bool(m["kind"] == "layer" and m["chs"] <= {"stretch_x", "stretch_y", "opacity", "rotation"})

    def b6(self):
        big = [m for m in self.moves if (m["d"] >= T["big_px"] or m["sr"] >= T["big_scale"]) and not self.exempt(m)]
        self._big = big
        const, slow, tail, half, steep = [], [], [], [], []
        name = lambda m: f"{m['sid']}.{m['name'].split('.', 1)[-1].split('/', 1)[-1]} f{self.f60(m['f0'])}"   # noqa: E731
        for m in big:
            if m["peak"] < T["peak_fail"]:
                const.append((m["peak"], f"{name(m)} {m['peak']:.2f}"))
                continue
            if m["peak"] < T["peak"]:
                slow.append((m["peak"], f"{name(m)} {m['peak']:.2f}"))
            # a camera that comes out of a cut already on its way is fastest on its first frame: nothing jumps there
            if m["peak"] > T["steep"] and not (m["kind"] == "camera" and m["preset"] in ("enter", "arrive", "whip")) and m["dur"] / m["peak"] < T["steep_f"]:
                steep.append((-m["peak"], f"{name(m)} {m['peak']:.2f} in {m['dur']:.0f}f (needs {T['steep_f'] * m['peak']:.0f}f)"))
            if m["tail"] < T["tail"] - 0.005:
                tail.append((m["tail"], f"{name(m)} {m['tail']:.2f}"))
            push = m["kind"] == "camera" and m["preset"] in ("push", "punch", "dolly_zoom", "orbit", "enter") or m["d"] < T["big_px"]
            if m["half"] > T["half"] + 0.005 and not push:
                half.append((-m["half"], f"{name(m)} {m['half']:.2f}"))
        n = len(big)
        w = lambda v: [x[1] for x in sorted(v)]    # noqa: E731
        if const:
            self.add("FAIL", "B6", "const", w(const), f"{len(const)} of {n} large moves run at constant speed (peak < 1.3)", "use an ease with one speed "
                     "peak (`enter`, `move`, `move-long`), or mark a real machine with \"mech\": true")
        if tail:
            self.add("WARN", "B6", "tail", w(tail), f"{len(tail)} of {n} large moves stop too early (tail < .25)", "use `enter-long`, `move-long`, "
                     "`pan` or `truck`, and give the move more frames, not a second key")
        if steep:
            self.add("WARN", "B6", "steep", w(steep), f"{len(steep)} of {n} large moves cross most of the way in a few frames (peak > 3.2, too short)",
                     "leave the ease out or use `move`, `move-long`, `pan`; to keep the curve give the move the frames named here")
        if slow:
            self.add("WARN", "B6", "peak", w(slow), f"{len(slow)} of {n} large moves have no clear speed peak (< 2.1)", "use `move`, `move-long` or `pan`")
        if half:
            self.add("WARN", "B6", "half", w(half), f"{len(half)} of {n} large moves reach half way late (> .40)", "bring the speed peak forward: `move` or `enter-long`")

    def b7(self):
        off, n = [], 0
        for m in self.moves:
            if m["half"] is None or m["tag"] == "life" or m["kind"] == "layer" and (self.R._is_mech(m["rec"]) or self.is_cursor(m["rec"]) or "_ctr" in m["rec"].L or m["rec"].L.get("type")):
                continue
            if m["kind"] == "camera":
                if m["out"] or m["preset"] in ("follow", "whip", "enter") or m["d"] < T["big_px"]:
                    continue
                band = "camera"
            elif m["out"]:
                band = "exit" if m["tag"] == "out" else None
            elif m["tag"] == "in" or m["kind"] == "rig":
                r = m["rec"] if m["kind"] == "layer" else (m["recs"] or [None])[0]
                if r is None:
                    continue
                part = "_word" in r.L or (getattr(r, "piece", None) or {}).get("kind") not in (None, "layer")
                part |= m["kind"] == "rig" and not self.rig_raw(m["name"])         # group rigs made by assemble
                band = "wave" if part else "hero" if (m.get("size") or 0) >= 0.2 * 1920 else "small"
            else:
                band = None
            if m["kind"] == "rig" and m["dur"] <= 9 and any(x["kind"] == "antic" for x in self.R.rig_macros(self.plan, m["name"])):
                continue                      # the wind-up itself, not the move
            if band is None:
                continue
            n += 1
            lo, hi = BANDS[band]
            hi = BANDS["hero"][1] if band == "small" and self.role(r) == "message" else hi
            if not lo - 1 <= m["dur"] <= hi + 1:
                off.append(f"{m['sid']}.{m['name'].split('.', 1)[-1].split('/', 1)[-1]} {m['dur']:.0f}f ({band} {lo}-{hi}f)")
        if off:
            self.add("INFO", "B7", "len", off, f"{len(set(off))} of {n} moves are outside the length of their role", "leave \"dur\" out (auto), unless the short or "
                     "long time is meant")

    def b8(self):
        hard, soft, tx, named = [], [], [], set()
        for m in self.moves:
            if m["half"] is None or m["over"] < 0.002 or m["tag"] in ("life", "out", "press") or m["out"]:
                continue
            if m["kind"] == "camera":
                if m["over"] > T["over_text"] and m["d"] > 20:
                    tx.append(f"{m['sid']} {m['name']} {m['over'] * 100:.0f} %")
                continue
            rs = [m["rec"]] if m["kind"] == "layer" else m["recs"]
            if not rs or self.is_cursor(rs[0]):
                continue
            nm = f"{m['sid']}.{m['name'].split('.', 1)[-1].split('/', 1)[-1]}"
            over = m["over"]
            play = any(self.attr(r, "playful") for r in rs)
            if play:
                named.add(nm)
            if over > T["over_max"]:
                hard.append((over, nm))
                continue
            if play:
                continue
            b = self.union(rs, min(m["f1"], self.f_end - 1))
            area = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1]) if b else 0.0
            if m["kind"] == "layer" and rs[0].kind == "text":
                if over > T["over_text"]:
                    tx.append(f"{nm} {over * 100:.1f} %")
            elif over > (T["over_big"] if area > 0.03 else T["over_small"]) + 0.002:
                soft.append((over, nm))
        f = lambda v: [f"{n} {o * 100:.0f} %" for o, n in sorted(v, reverse=True)]    # noqa: E731
        if hard:
            self.add("FAIL", "B8", "max", f(hard), "overshoot over 12 % of the size", "remove the spring; if this is the one playful part, set \"playful\": true "
                     "and \"spring\": {\"over\": 0.1}")
        if tx:
            self.add("WARN", "B8", "text", tx, "text or camera overshoots", "no spring on type and camera: use `enter` / `pan`")
        if soft:
            self.add("WARN", "B8", "soft", f(soft), "overshoot over the budget (1.5 % on things over 3 % of the frame, 4 % on small parts)",
                     "lower \"spring\".over or drop it")
        if len(named) > 1:
            self.add("WARN", "B8", "named", sorted(named), f"{len(named)} \"playful\" parts", "keep one per film")

    def b9(self):
        bad = []
        cj = {a["id"]: j.get("carry") for a, b, j in self.cuts()}
        for m in self.moves:
            if not m["out"] or m["tag"] == "life" or cj.get(m["sid"]) == "place" or m["d"] < 16 and m["sr"] < 0.05 or len(m["v"]) < 6:
                continue
            s = next(x for x in self.sh if x["id"] == m["sid"])
            if m["kind"] == "layer" and m["tag"] != "out" or m["kind"] == "rig" and s is self.order[-1]:
                continue
            f = np.arange(m["f0"], m["f0"] + len(m["v"]))
            ok = f < s["_f1"] - 1
            if m["kind"] == "layer":        # what nobody sees any more does not count
                S = self.c.S(m["rec"])
                ok &= np.array([S.op[S.i(int(q))] > 0.05 for q in f])
            v = m["v"][ok][-6:]
            if len(v) >= 3 and v[-1] < 0.8 * v.max():
                bad.append(f"{m['sid']}.{m['name'].split('.', 1)[-1].split('/', 1)[-1]}")
        if bad:
            self.add("WARN", "B9", "exit", bad, "an exit slows down before it is gone", "end it on an accelerating ease (`leave`, [0.6, 0, 0.9, 0.7]) and let the "
                     "path end outside the frame, or let it stay and set \"carry\": \"place\"")

    def b10(self):
        for s in self.order:
            sid, parts = s["id"], {}
            hero = [L for L in self.raw[sid].get("layers") or [] if L.get("assemble")]
            for r in self.recs[sid]:
                pc = getattr(r, "piece", None) or {}
                if r.kind == "text" and "_word" in r.L and not pc or self.is_cursor(r) or pc.get("kind") in ("stage", "plate") or "_ctr" in r.L:
                    continue
                if hero and not pc or not any(g[5] in ("in", "in-fade") for g in r.segs or []):
                    continue
                parts.setdefault(str(r.id) if pc else self.base(r), r)
            if len(parts) < (3 if hero else 6) or s is self.end:
                continue
            if hero:                             # layers on the card's own rig that follow the assembly belong to the same reveal (events on a calendar)
                rigs, last = {L.get("rig") for L in hero} - {None, "none", "shot"}, max(self.start(r) for r in parts.values())
                late = [r for r in self.recs[sid] if not (getattr(r, "piece", None) or {}) and r.L.get("rig") in rigs and r.kind != "text"
                        and not self.is_cursor(r) and any(g[5] in ("in", "in-fade") for g in r.segs or [])]
                for r in sorted(late, key=self.start):
                    if last < self.start(r) <= last + self.kf(48):
                        parts[str(r.id)], last = r, self.start(r)
            rows = []
            for r in parts.values():
                f = self.start(r)
                S = self.c.S(r)
                i = S.i(min(round((r.c1) * self.F), s["_f1"] - 1))
                d = [m["dur"] for m in self.moves if m.get("rec") is r and m["tag"] == "in"]
                rows.append((f, S.x[i], S.y[i], max(d or [0])))
            rows.sort(key=lambda x: x[0])
            st = sorted({x[0] for x in rows})
            if len(st) == 1:
                self.add("FAIL", "B10", "one", [sid], f"the first UI reveal starts {len(rows)} parts on one frame", "\"assemble\" with two or three lanes in reading order, "
                         "step 3-6f")
                return
            waves = [[st[0]]]
            for a, b in zip(st, st[1:]):
                waves.append([b]) if b - a > self.kf(12) else waves[-1].append(b)
            why = []
            if len(st) < 8 and len(rows) >= 8:
                why.append(f"{len(st)} starts (>= 8)")
            if not 2 <= len(waves) <= 3 and len(st) >= 8:
                why.append(f"{len(waves)} wave(s) (2-3)")
            rest = [self.f60(b[0] - a[-1]) for a, b in zip(waves, waves[1:])]
            if rest and min(rest) < 17:
                why.append(f"{min(rest)}f of rest between waves (18-42f)")
            steps = [self.f60(b - a) for w in waves for a, b in zip(w, w[1:])]
            med = float(np.median(steps)) if steps else 0.0
            if steps and not 2.5 <= med <= 6.5:
                why.append(f"median step {med:.0f}f (3-6f)")
            durs = [x[3] for x in rows if x[3]]
            if steps and durs and np.median(durs) < 3 * med - 0.5:
                why.append(f"parts last {np.median(durs):.0f}f (>= 3 steps)")
            mono = 0
            for w in waves:
                q = [x for x in rows if w[0] <= x[0] <= w[-1]]
                if len({x[0] for x in q}) < 3:
                    mono += 1
                    continue
                rk = [abs(self.R.spearman([x[0] for x in q], [x[j] for x in q]) or 0) for j in (1, 2)]
                lin = abs(self.R.spearman([x[0] for x in q], [x[2] * 4 + x[1] for x in q]) or 0)
                mono += max(rk + [lin]) >= 0.6
            if mono < len(waves):
                why.append(f"{len(waves) - mono} wave(s) run in no direction")
            if why:
                self.add("WARN", "B10", "waves", [sid], "the first UI reveal is not an ordered wave: " + ", ".join(why), "two or three lanes in reading order, step 3-6f, "
                         "18-42f between the last start of a lane and the next lane")
            return

    def b11(self):
        bad, by = [], {}
        for m in self.moves:
            if m["tag"] in ("life", "press") or m["d"] < 32 and m["sr"] < 0.05:
                continue
            if m["kind"] == "layer" and (self.is_cursor(m["rec"]) or "_ctr" in m["rec"].L or self.R._is_mech(m["rec"]) or self.rawl(m["rec"]).get("type")) \
                    or m["kind"] == "camera" and (m["preset"] == "follow" or m["out"]):
                continue
            by.setdefault((m["kind"], m["sid"], m["name"] if m["kind"] != "camera" else ""), []).append(m)
        for (kind, sid, nm), ms in by.items():
            ms.sort(key=lambda m: m["f0"])
            for a, b in zip(ms, ms[1:]):
                gap = b["f0"] - a["f1"]
                if not -self.kf(60) < gap < self.kf(18) or not len(a["v"]) or not len(b["v"]) or b["out"] and gap > self.kf(6):
                    continue
                n = b["f1"] - a["f0"]
                v = np.zeros(n + 1)
                v[:len(a["v"])] += a["v"]
                v[b["f0"] - a["f0"]:b["f0"] - a["f0"] + len(b["v"])] += b["v"]
                pa, pb = int(np.argmax(a["v"])), b["f0"] - a["f0"] + int(np.argmax(b["v"]))
                lo = min(float(a["v"].max()), float(b["v"].max()))
                if pb > pa + 1 and lo > 1.0 and v[pa:pb + 1].min() < T["handover"] * lo:
                    bad.append(f"{sid} {'camera' if kind == 'camera' else nm.split('.', 1)[-1].split('/', 1)[-1]} f{self.f60(a['f1'])}")
        if bad:
            self.add("WARN", "B11", "legs", bad, "two moves of one object stop dead between them", "start the second before the first ends (overlap 30-50 %), or rest "
                     ">= 18f between them")

    def eye_point(self, s, v, f):
        if isinstance(v, (list, tuple)) and len(v) == 2:
            return float(v[0]), float(v[1])
        if isinstance(v, str):
            b = self.union(self.find(s["id"], v), f, 0.0)
            return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) if b else None
        return None

    def b12(self):
        ar = self.plan.H / self.plan.W
        jump, unk = [], []
        for a, b, j in self.cuts():
            sb, sa = self.raw[b["id"]], self.raw[a["id"]]
            pa, pb = self.eye_point(a, sa.get("eye_to"), a["_f1"] - 1), self.eye_point(b, sb.get("eye_from"), b["_f0"] + int(self.kf(12)))
            for s, k, p in ((sa, "eye_to", pa), (sb, "eye_from", pb)):
                if s.get(k) is not None and p is None:
                    unk.append(f"{s['id']}.{k}")
            if pa and pb and j.get("carry") not in ("leader", "speed") and math.hypot(pb[0] - pa[0], (pb[1] - pa[1]) * ar) > T["eye"]:
                jump.append(f"{a['id']}>{b['id']} {math.hypot(pb[0] - pa[0], (pb[1] - pa[1]) * ar) * 100:.0f} %W")
        for s in self.order:
            if s["id"] in self.montage:
                continue
            ev = {}
            for r in self.recs[s["id"]]:
                if self.role(r) == "message" and not self.is_cursor(r):
                    f = max(self.start(r), s["_f0"])
                    k = self.base(r)
                    e = [round((g[0] + g[1]) * self.F) for g in r.segs or [] if g[5] in ("in", "in-fade", "key")]
                    x = ev.setdefault(k, [f, f, []])
                    x[0], x[1] = min(x[0], f), max([x[1]] + e)
                    x[2].append(r)
            seq = sorted(ev.items(), key=lambda kv: kv[1][0])
            cams = [m for m in self.moves if m["kind"] == "camera" and m["sid"] == s["id"] and m["d"] >= T["big_px"]]
            for (ka, (fa, ea, ra)), (kb, (fb, eb, rb)) in zip(seq, seq[1:]):
                if fb - fa < self.kf(6) or any(m["f0"] < fb + self.kf(6) and m["f1"] > fa for m in cams):
                    continue
                at = min(max(fb, fa), s["_f1"] - 1)
                qa, qb = self.union(ra, at, 0.0), self.union([min(rb, key=self.start)], min(fb + 1, s["_f1"] - 1), 0.0)
                if not qa or not qb:
                    continue
                dx, dy = max(qa[0] - qb[2], qb[0] - qa[2], 0.0), max(qa[1] - qb[3], qb[1] - qa[3], 0.0) * ar
                if math.hypot(dx, dy) > T["eye"]:
                    jump.append(f"{s['id']} {ka}>{kb} {math.hypot(dx, dy) * 100:.0f} %W")
        if unk:
            self.add("INFO", "B12", "ids", unk, "eye point not found", "use [x, y] as screen shares or a layer / rig id")
        if jump:
            self.add("WARN", "B12", "eye", jump, "the next thing starts more than 15 %W from where the eye is", "start it next to the last mover, or let a line, the "
                     "cursor or the camera travel there first")

    def clicks(self):
        """[(cursor record, click frame, arrival frame)]: the deepest frame of each scale dip of a cursor."""
        out = []
        for r in self.c.recs:
            if not self.is_cursor(r):
                continue
            S = self.c.S(r)
            s = S.ws / max(float(np.median(S.ws)), 1e-6)
            for a, b in runs((s < 0.955) & (S.op > 0.5)):
                i = a + int(np.argmin(s[a:b]))
                if i < 2:
                    continue
                v = np.hypot(np.diff(S.x), np.diff(S.y))
                k = i
                while k > 0 and v[k - 1] < 0.4:
                    k -= 1
                out.append((r, int(S.f[i]), int(S.f[k]) if k > 0 else None))
        return out

    def b13(self):
        late, rest, cover, cam = [], [], [], []
        for r, f, arr in self.clicks():
            sid, nm = r.sid, f"{r.sid} f{self.f60(f)}"
            st = []
            for m in self.moves:
                if m["sid"] == sid and m["kind"] != "camera" and m["tag"] != "life" and not (m["kind"] == "layer" and m["rec"] is r) \
                        and f - self.kf(3) <= m["f0"] <= f + self.kf(40):
                    st.append(m["f0"])
            for q in self.recs[sid]:
                if q is not r:
                    st += [x for x in (round(g[0] * self.F) for g in q.segs or []) if f - self.kf(3) <= x <= f + self.kf(40)]
            if not st or min(st) > f + self.kf(2):
                late.append(f"{nm} ({'nothing answers' if not st else '%df late' % self.f60(min(st) - f)})")
            if arr is not None and not T_ARR[0] <= self.f60(f - arr) <= T_ARR[1]:
                rest.append(f"{nm} ({self.f60(f - arr)}f)")
            res = [q for q in self.recs[sid] if q is not r and q.kind != "null" and f - 1 <= self.start(q) <= f + self.kf(40)
                   and self.role(q) != "ambient" and not (isinstance(q.L.get("ui"), dict) and q.L["ui"].get("type") in ("ring", "glow"))]
            g = min(f + int(self.kf(40)), next(s["_f1"] for s in self.sh if s["id"] == sid) - 1)
            cb = self.box(r, g) if self.opacity(r, g) > 0.3 else None
            for q in res:
                qb = self.box(q, g) if self.opacity(q, g) > 0.3 else None
                if cb and qb and min(cb[2], qb[2]) - max(cb[0], qb[0]) > 0.2 * (cb[2] - cb[0]) and min(cb[3], qb[3]) - max(cb[1], qb[1]) > 0.2 * (cb[3] - cb[1]):
                    cover.append(f"{nm} over {self.base(q)}")
            a, b = max(f - int(self.kf(20)), 0), min(f + int(self.kf(20)), self.f_end)
            w = self.corner[a:b + 1]
            if len(w) > 4 and w.max() > 25 and 2 < int(np.argmax(w)) < len(w) - 3:
                cam.append(f"{nm} {w.max():.0f} %W/s")
        if late:
            self.add("FAIL", "B13", "late", late, "no answer within 2f of the click", "start the result on the click frame (`enter` 6-12f for the control, then the panel)")
        if rest:
            self.add("FAIL", "B13", "rest", rest, "the cursor must rest 5-14f before it clicks", "move the arrival, not the click")
        if cover:
            self.add("FAIL", "B13", "cover", cover, "the cursor hides the result", "move it 60-120 px away, or fade it out within 20f")
        if cam:
            self.add("FAIL", "B13", "cam", cam, "a camera speed peak within 20f of a click", "lock the camera (reason click) and move after the answer")
        ph = []
        for s in self.order:
            for r in self.recs[s["id"]]:
                i = self.base(r).lower()
                if ("placeholder" in i or "skeleton" in i) and (r.c1 - r.c0) * 60 > 13 + 12:
                    ph.append(f"{s['id']}.{self.base(r)} {(r.c1 - r.c0) * 60:.0f}f")
        if ph:
            self.add("FAIL", "B13", "ph", ph, "a placeholder stays longer than 12f", "show the real content")

    def ground(self, rec, f):
        """(rgb samples under the text box, exact?) at frame f: the nearest card / shape below it, else the background."""
        b = self.box(rec, f)
        cs, path = self.bg(rec.sid)
        if b is None:
            return [], False
        mid = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        below = [r for r in self.recs[rec.sid] if r is not rec and r.kind != "text" and (getattr(r, "z", 0) or 0) <= (getattr(rec, "z", 0) or 0) + 1e-6
                 and self.opacity(r, f) > 0.6 and self.box(r, f)]
        best = None
        for r in below:
            q = self.box(r, f)
            if q[0] <= mid[0] <= q[2] and q[1] <= mid[1] <= q[3] and (q[2] - q[0]) >= 0.8 * (b[2] - b[0]):
                u = r.L.get("ui") if isinstance(r.L.get("ui"), dict) else {}
                sh = r.L.get("shape") if isinstance(r.L.get("shape"), dict) else {}
                fill = u.get("fill", sh.get("fill"))
                col = [_rgb(fill)] if _rgb(fill) and (len(fill) != 9 or int(fill[7:9], 16) > 200) else []
                if isinstance(fill, dict):
                    col = [_rgb(x) for v in fill.values() if isinstance(v, list) for x in v if _rgb(x)]
                if isinstance(fill, (list, tuple)) and len(fill) >= 3 and (len(fill) < 4 or fill[3] > 200):
                    col = [tuple(fill[:3])]
                if col:
                    best = col
                elif u.get("type") in ("card", "toast", "app") or r.L.get("src"):
                    return [], False              # a picture or a themed card: not known from the plan
        if best:
            return best, True
        if path:
            try:
                from PIL import Image
                with Image.open(path) as im:
                    w, h = im.size
                    c = im.convert("RGB").crop((int(max(b[0], 0) * w), int(max(b[1], 0) * h), int(max(min(b[2], 1), .01) * w) + 1, int(max(min(b[3], 1), .01) * h) + 1))
                    return [tuple(x) for x in np.asarray(c.resize((24, 8)), float).reshape(-1, 3)], True
            except Exception:
                pass
        return [c[0] for c in cs], len(cs) == 1

    def b14(self):
        low, dim, order, tiny, small = [], [], [], [], []
        seen = set()
        for s in self.order:
            for r in self.recs[s["id"]]:
                if r.kind != "text":
                    continue
                f = min(max(self.last_message(s)[0], self.start(r) + int(self.kf(30))), s["_f1"] - 1, round(r.c1 * self.F) - 1)
                b = self.box(r, f)
                h = (b[3] - b[1]) if b else 0.0
                nm = f"{r.sid}.{self.base(r)}"
                own = any(m.get("rec") is r and m["tag"] in ("in", "key") and (m["d"] > 2 or m["sr"] > 0.01) for m in self.moves)
                if b and 0 < h < T["text_min"] and own and "_ctr" not in r.L and self.opacity(r, f) > 0.2:
                    tiny.append(f"{nm} {h * 100:.1f} %H")
                if self.role(r) != "message" or nm in seen or "_ctr" in r.L:
                    continue
                seen.add(nm)
                raw = self.rawl(r)
                if raw.get("split") and raw.get("order", "ltr") not in ("ltr", "ttb", "reading"):
                    order.append(f"{nm} {raw['order']}")
                if b and h * 0.7 < T["cap"] and s is not self.end:
                    small.append(f"{nm} {h * 70:.1f} %H")
                col = _rgb(r.L.get("color", "#ffffff"))
                g, exact = self.ground(r, f)
                if col and g:
                    al = 1.0
                    c0 = r.L.get("color")
                    if isinstance(c0, str) and len(c0) == 9:
                        al = int(c0[7:9], 16) / 255.0
                    cr = sorted(contrast(tuple(al * a + (1 - al) * q for a, q in zip(col, x)), x) for x in g)
                    med, worst = cr[len(cr) // 2], cr[len(cr) // 10]
                    if med < T["cr"] or worst < T["cr"] and exact and len(g) > 8:
                        low.append((worst, f"{nm} {worst:.1f}:1"))
                    elif worst < T["cr"]:
                        dim.append(f"{nm} {worst:.1f}:1")
        if low:
            self.add("FAIL", "B14", "contrast", [x[1] for x in sorted(low)], "message text under 4.5:1 on its ground", "make the text or the ground clearly lighter or darker; no "
                     "shadow as a fix")
        if order:
            self.add("FAIL", "B14", "order", order, "message text does not arrive in reading order", "\"order\": \"ltr\"")
        if tiny:
            self.add("FAIL", "B14", "tiny", tiny, "text under 2 % of the height moves on its own", "leave it in the panel (no own keys), or make it readable")
        if dim:
            self.add("WARN", "B14", "worst", dim, "message text falls under 4.5:1 on one colour of the background", "check the poster frame there")
        if small:
            self.add("WARN", "B14", "cap", small, "message capitals under 3.3 % of the height", "larger type or a closer camera")

    def b15(self):
        bad = []
        for s in self.order:
            f = min([s["_f1"] - 1] + [m["f0"] for m in self.moves if m["sid"] == s["id"] and m["out"] and m["f0"] > s["_f0"] + 0.5 * (s["_f1"] - s["_f0"])
                                      and m["kind"] != "layer"])
            for r in self.recs[s["id"]]:
                if self.role(r) != "message" or self.attr(r, "bleed") or self.opacity(r, f) < 0.2:
                    continue
                b = self.box(r, f)
                if b and min(b[0], b[1], 1 - b[2], 1 - b[3]) < T["margin"] - 0.002:
                    bad.append(f"{s['id']}.{self.base(r)} {min(b[0], b[1], 1 - b[2], 1 - b[3]) * 100:.0f} %")
        if bad:
            self.add("WARN", "B15", "margin", bad, "message closer than 5 % to the frame edge at the end of the shot", "reframe, or set \"bleed\": true when it is cropped on purpose")

    def world(self):
        d = self.src.get("director") if isinstance(self.src.get("director"), dict) else {}
        return self.src.get("world") or d.get("world") or "one"

    def b16(self):
        if self.world() == "acts":
            return
        cls, hues = [], []
        for s in self.order:
            m = self.bg_mean(s["id"])
            if m is None:
                continue
            y = luma(m)
            cls.append(("dark" if y < 85 else "light" if y > 150 else "mid", s["id"]))
            h, l, sat = colorsys.rgb_to_hls(*[v / 255.0 for v in m])
            if sat * (1 - abs(2 * l - 1)) > 0.12:
                hues.append((h * 360, s["id"]))
        seq = [c for c in cls if c[0] != "mid"]
        flips = [f"{a[1]}>{b[1]}" for a, b in zip(seq, seq[1:]) if a[0] != b[0]]
        lim = max(1, math.floor(self.f_end / self.F / 15.0))
        if len(flips) > lim:
            self.add("WARN", "B16", "light", flips, f"the background changes between dark and light {len(flips)}x (max {lim})", "keep one ground, or declare \"world\": \"acts\"")
        fam = []
        for h, sid in hues:
            if not any(min(abs(h - x[0]), 360 - abs(h - x[0])) <= 45 for x in fam):
                fam.append((h, sid))
        if len(fam) > 2:
            self.add("WARN", "B16", "hue", [f"{sid} {h:.0f} deg" for h, sid in fam], f"{len(fam)} background hue families (max 2)", "one palette for the film")

    def b17(self):
        d = self.src.get("director") if isinstance(self.src.get("director"), dict) else {}
        mo = self.src.get("motif") or d.get("motif")
        name = (mo.get("shape") if isinstance(mo, dict) else mo) or next((s.get("motif") for s in self.src["shots"] if isinstance(s.get("motif"), str)), None)
        if not name:
            if len(self.sh) >= 4:
                self.add("WARN", "B17", "none", ["plan"], "no motif", "\"motif\": one shape of the product that does three jobs or more")
            return
        n = sum(1 for s in self.src["shots"] if s.get("motif"))
        words = [w for w in str(name).lower().replace("-", " ").split() if len(w) > 2]
        for s in self.src["shots"]:
            j = s.get("join") if isinstance(s.get("join"), dict) else {}
            n += any(w in " ".join(str(j.get(k, "")) for k in ("from", "to", "object")).lower() for w in words)
            for L in list(s.get("layers") or []) + [dict(r, id=k) for k, r in (s.get("rigs") or {}).items() if isinstance(r, dict)]:
                n += bool(L.get("motif")) or any(w in str(L.get("id", "")).lower() for w in words)
        if n < 3 and len(self.sh) >= 2:
            self.add("WARN", "B17", "few", [str(name)], f"the motif is named {n}x (min 3)", "set \"motif\" on the layers and joins where it works, or drop the idea")

    def b18(self):
        ln = [self.f60(s["_f1"] - s["_f0"]) for s in self.order]
        c = cv(ln)
        if len(ln) >= 4 and c < 0.03:
            self.add("FAIL", "B18", "grid", ["plan"], f"all shots have the same length ({ln[0]}f)", "cut where the thought ends, not on a grid")
        elif len(ln) >= 6 and c < 0.30:
            self.add("WARN", "B18", "cv", ["plan"], f"shot lengths are even (CV {c:.2f}, want >= .30)", "make the main point clearly longer and one shot clearly shorter")
        four = [self.order[i]["id"] for i in range(len(ln) - 3) if max(ln[i:i + 4]) - min(ln[i:i + 4]) <= 0.05 * np.mean(ln[i:i + 4])]
        if four and c >= 0.03:
            self.add("WARN", "B18", "four", four, "four neighbours of the same length", "change one of them")
        rate = []
        for s in self.order:
            sec = (s["_f1"] - s["_f0"]) / self.F
            if sec >= 1.0 and s is not self.end:
                st = {self.start(r) for r in self.recs[s["id"]]}
                rate.append((max(len(st) / sec, 0.25), s["id"]))
        if len(rate) >= 4 and max(rate)[0] / min(rate)[0] < 2:
            self.add("WARN", "B18", "rate", [f"{max(rate)[1]} {max(rate)[0]:.1f}/s", f"{min(rate)[1]} {min(rate)[0]:.1f}/s"], "every shot is equally busy (busiest / calmest < 2)",
                     "take parts out of the calm shot; do not add to the busy one")

    def mark_rig(self, rec):
        """the rig with "motif": true a layer hangs on (directly or through its parents): a mark built from parts is one element."""
        return next((n for n in self.chain(getattr(rec, "rig", None)) if self.rig_raw(n).get("motif")), None)

    def b19(self):
        s = self.end
        if s is None:
            return
        sid = s["id"]
        els = {}
        for r in self.recs[sid]:
            if self.role(r) == "ambient" or self.is_cursor(r) or round(r.c1 * self.F) <= s["_f0"] + self.kf(20):    # the picture before, fading under the cut
                continue
            els.setdefault(self.mark_rig(r) or self.base(r), []).append(r)
        if len(els) > 3:
            self.add("FAIL", "B19", "count", [f"{sid}: {_join(sorted(els), 7)}"], f"the end card has {len(els)} elements (max 3)", "mark, name and one line; delete chips, "
                     "buttons and badges")
        last, who = s["_f0"], ""
        for m in self.moves:
            if m["sid"] == sid and m["kind"] != "camera" and not m["out"]:
                rs = [m["rec"]] if m["kind"] == "layer" else m["recs"]
                if any(self.role(r) == "ambient" for r in rs) or m["d"] < 1 and m["sr"] < 0.004:
                    continue
                if m["f1"] > last:
                    last, who = m["f1"], m["name"]
        for r in self.recs[sid]:
            for g in r.segs or []:
                e = round((g[0] + g[1]) * self.F)
                if g[5] == "in-fade" and e > last:
                    last, who = e, self.R._label(self.plan, r)
        n, rest = self.f60(last - s["_f0"]), self.f60(s["_f1"] - last)
        black = sum(x["_f1"] - x["_f0"] for x in self.order if x["_f0"] >= s["_f1"] - 1 and x is not s)
        if n > 60:
            self.add("FAIL", "B19", "late", [f"{sid} {who} {n}f"], "the end card is not complete after 60f (1.0 s)", "start all parts within 24f and stop the loops")
        if rest < (36 if black >= self.kf(60) else 60):
            self.add("FAIL", "B19", "rest", [f"{sid} {rest}f"], "the end card rests less than 60f (1.0 s)", "make the shot longer and lock the camera (reason endcard)")
        elif rest < T["last"] and black < self.kf(60):
            self.add("WARN", "B19", "short", [f"{sid} {rest}f"], f"the closing line rests less than {T['last']}f (1.4 s): it is the last thing to be read", "make the shot longer, not the build faster")

    def b20(self):
        curves, springs, antic, chars, whips = {}, set(), set(), set(), []
        for r in self.c.recs:
            for m in self.R.macros_of(r, self.plan):
                if m["kind"] == "spring":
                    springs.add(self.base(r) if not (getattr(r, "piece", None) or {}) else f"{self.base(r)} parts")
                if m["kind"] == "antic":
                    antic.add(self.base(r))
            for g in r.segs or []:
                if g[5] in ("in", "key", "key-abs", "out") and g[4] is not None and len(g[4]) == 4:
                    if any(ch.startswith(("position", "scale", "stretch", "rotation")) for ch in set(g[2] or {}) | set(g[3] or {})):
                        k = tuple(round(float(v), 2) for v in g[4])
                        curves[k] = curves.get(k, 0) + 1
            raw = self.rawl(r)
            if raw.get("split") in ("chars", "letters") or raw.get("split") == "auto" and "_word" in r.L and len(str(r.L.get("text", ""))) == 1:
                chars.add(f"{r.sid}.{self.base(r)}")
        for n in (getattr(self.plan, "rig_info", None) or {}):
            for m in self.R.rig_macros(self.plan, n):
                if m["kind"] in ("spring", "antic"):
                    (springs if m["kind"] == "spring" else antic).add(n.split("/")[-1])
        names = {tuple(round(float(x), 2) for x in v): k for k, v in reversed(list(getattr(self.P, "EASE", {}).items())) if isinstance(v, (list, tuple)) and len(v) == 4}
        if len(curves) > T["curves"]:
            top = sorted(curves.items(), key=lambda kv: -kv[1])
            self.add("WARN", "B20", "curves", [f"{names.get(k, list(k))} x{v}" for k, v in top], f"{len(curves)} different element curves (max 4)", "keep the most used and change "
                     "the rest to them")
        if len(springs) > T["springs"]:
            self.add("WARN", "B20", "springs", sorted(springs), f"{len(springs)} springs (max 2)", "keep one or two small parts, use `enter` for the rest")
        if len(antic) > T["antic"]:
            self.add("WARN", "B20", "antic", sorted(antic), f"{len(antic)} wind-ups (max 2)", "keep them for the main move")
        if len(chars) > 1:
            self.add("WARN", "B20", "letters", sorted(chars), f"{len(chars)} letter-by-letter texts (max 1)", "\"split\": \"words\" for the others")
        whips = [f"{m['sid']} f{self.f60(m['f0'])}" for m in self.moves if m["kind"] == "camera" and m["preset"] == "whip"]
        if len(whips) > 1:
            self.add("WARN", "B20", "whips", whips, f"{len(whips)} whips (max 1)", "keep the one at the main turn")
        loud = []
        for s in self.src["shots"]:
            v = [x for x in s.get("sfx") or [] if isinstance(x.get("vol", 1), (int, float))]
            top = max([x.get("vol", 1) for x in v] or [0])
            n = sum(1 for x in v if x.get("vol", 1) >= max(T["loud"], 0.5 * top + 1e-6))
            if n > 1:
                loud.append(f"{s['id']} {n}")
        if loud:
            self.add("WARN", "B20", "loud", loud, "more than one loud sound hit per shot", "keep one, set the others 6 dB lower (half the \"vol\")")

    def b21(self):
        never, short = [], []
        for s in self.order:
            if s["id"] in self.montage:
                continue
            by = {}
            for r in self.recs[s["id"]]:
                if r.kind == "text" and self.role(r) == "message" and "_ctr" not in r.L:
                    by.setdefault(self.base(r), []).append(r)
            for k, rs in by.items():
                a, b = s["_f0"], s["_f1"]
                for r in rs:
                    e = [round((g[0] + g[1]) * self.F) for g in r.segs or [] if g[5] in ("in", "in-fade")]
                    x = [round(g[0] * self.F) for g in r.segs or [] if g[5] in ("out", "out-fade")]
                    r1 = self.whole.get((s["id"], k), r).c1 if "_word" in r.L else r.c1
                    a, b = max([a, round(r.c0 * self.F)] + [min(q - 0.25 * (q - self.start(r)), q) for q in e]), min([b, round(r1 * self.F)] + x)
                raw = self.layers.get((s["id"], k)) or {}
                n = max(len(str(raw.get("text", "")).split()), 1)
                need = max(0.5, 0.2 * n)
                if b - a <= 0:
                    never.append(f"{s['id']}.{k}")
                elif (b - a) / self.F < need - 0.02:
                    short.append(f"{s['id']}.{k} {(b - a) / self.F:.2f} s of {need:.1f} s")
        if never:
            self.add("FAIL", "B21", "never", never, "the message line is never whole on screen", "land the last word before the first one leaves")
        if short:
            self.add("WARN", "B21", "short", short, "the message line cannot be read (0.2 s per word, at least 0.5 s)", "fewer words or a longer hold")

    def b22(self):
        """the proof of the claim is the climax: no shot between the hook and the ending is longer and louder than it."""
        if len(self.order) < 4:
            return
        d = self.src.get("director") if isinstance(self.src.get("director"), dict) else {}
        ids = [s["id"] for s in self.order]
        pid = d.get("proof")
        if pid is None:                      # else the row with the highest energy of the rhythm map
            rows = [r for r in d.get("rhythm") or [] if isinstance(r, dict) and r.get("shot") in ids and isinstance(r.get("energy"), (int, float))]
            pid = max(rows, key=lambda r: (r["energy"], ids.index(r["shot"])))["shot"] if rows else None
        if pid not in ids:
            self.add("WARN", "B22", "none", ["plan"], f"director.proof {pid!r} is no shot" if pid else "no shot is named as the proof of the claim",
                     "\"director\": {\"proof\": \"shot id\"}: the shot that shows the claim instead of saying it")
            return

        def loud(s):
            v = [x.get("vol", 1) for x in s.get("sfx") or [] if isinstance(x.get("vol", 1), (int, float))]
            return len({self.start(r) for r in self.recs[s["id"]]}), sum(v)
        q = next(s for s in self.order if s["id"] == pid)
        n0, (e0, v0) = q["_f1"] - q["_f0"], loud(q)
        bad = []
        for s in self.order[1:]:
            n, (e, v) = s["_f1"] - s["_f0"], loud(s)
            if s is not q and s is not self.end and n > n0 and (e > e0 or v > v0 + 1e-6):
                bad.append(f"{s['id']} {self.f60(n)}f, {e} starts, sound {v:.1f} (proof {pid}: {self.f60(n0)}f, {e0}, {v0:.1f})")
        if bad:
            self.add("WARN", "B22", "climax", bad, "longer and louder than the shot that proves the claim", "cut this shot down, not the proof; the proof gets "
                     "60-75f of action, its own camera move and 10 quiet frames after it")

    # ---- energy: how far the picture travels, what a cut drops, how fast small type goes
    def travel(self):
        """per frame, %W/s: the camera, or a rig or layer that covers a quarter of the frame (the stage), whichever is faster."""
        if not hasattr(self, "_trav"):
            v = self.corner.copy()
            for m in self.moves:
                if m["kind"] == "camera" or m["tag"] == "life" or m["d"] < 60 and m["sr"] < 0.06:
                    continue
                rs = [m["rec"]] if m["kind"] == "layer" else m.get("recs") or []
                if m["kind"] == "layer" and (rs[0].bg or "_word" in rs[0].L):
                    continue
                q = max((self.share(self.union(rs, f)) for f in (m["f0"] + 1, (m["f0"] + m["f1"]) // 2, m["f1"] - 1)), default=0)
                if q >= T["stage"]:
                    a, b = m["f0"] + 1, min(m["f1"] + 1, len(v))
                    if b > a >= 0:
                        v[a:b] = np.maximum(v[a:b], np.minimum(m["v"][:b - a] * self.F / 19.2, 400.0))
            self._trav = v
        return self._trav

    @staticmethod
    def share(b):
        return max(min(b[2], 1) - max(b[0], 0), 0) * max(min(b[3], 1) - max(b[1], 0), 0) if b else 0.0

    def framings(self, s):
        """pictures of one shot the eye can rest on: the first, and one more after each travel of 12 %W that lands."""
        v = self.travel()[s["_f0"]:s["_f1"]]
        n, gone, calm = 1, 0.0, 0
        for i, x in enumerate(v):
            if x >= T["land"]:
                calm = 0
                gone += x / self.F
            else:
                calm += 1
                if gone >= T["new_frame"] and calm >= self.kf(T["land_f"]):
                    n, gone = n + (i - calm >= self.kf(T["land_f"])), 0.0     # a shot that lands from the cut has not left a picture yet
        return n

    def profile(self):
        d = self.src.get("director") if isinstance(self.src.get("director"), dict) else {}
        return str(d.get("energy_profile") or "signature").lower(), d.get("reason")

    def b23(self):
        prof, why = self.profile()
        if prof not in ("signature", "quiet"):
            self.add("WARN", "B23", "word", [f"energy_profile {prof!r}"], "unknown profile", "\"signature\" (default) or \"quiet\"")
        elif prof == "quiet":
            if not why:
                self.add("WARN", "B23", "quiet", ["director"], "a quiet film without a reason", "\"reason\": who asked for quiet, or why this subject needs it")
            return
        sec = (self.f_end - self.order[0]["_f0"]) / self.F
        if sec < T["film_s"] or all(s["id"] in self.montage for s in self.order):
            return
        v = self.travel()[self.order[0]["_f0"]:self.f_end]
        rate = float(v[v >= T["go"]].sum() / self.F / sec * 10)
        body = [s for s in self.order if s is not self.end and s["id"] not in self.montage] or self.order
        fr = {s["id"]: self.framings(s) for s in body}
        if rate >= T["travel"] and (max(fr.values()) > 1 or len(self.order) >= 3 * sec / 10 + 1):
            return
        # the shot to change first: the one that stands longest in one picture; what to go to: its last message that is not already large
        s = max(body, key=lambda s: ((s["_f1"] - s["_f0"]) / fr[s["id"]]))
        sec1, f = (s["_f1"] - s["_f0"]) / self.F, max(s["_f1"] - int(self.kf(20)), s["_f0"])
        cand = []
        for r in self.recs[s["id"]]:
            b = self.box(r, f)
            if b and self.opacity(r, f) > 0.3 and (self.role(r) == "message" or self.attr(r, "motif")) and not r.bg:
                cand.append((b[2] - b[0], self.start(r), self.base(r)))
        do = f"decide which picture {s['id']} starts on and which it ends on, and let the event of the shot take the camera there"
        if cand:
            w, _, n = min(cand, key=lambda c: (-bool(self.attr(self.find(s["id"], c[2])[0], "motif")), c[0]))
            do = (f"{s['id']} rests with {n} only {w * 100:.0f} %W wide: go to it when it is touched, or start on it and pull out to the whole" if w < 0.45 else
                  f"{s['id']} shows {n} {w * 100:.0f} %W wide from start to end: start on its detail and pull out to what it belongs to")
        cut = next((f"{a['id']}>{b['id']}" for a, b, j in self.cuts() if j.get("carry") in ("plain", "world", None)), None)
        if cut:
            do += f"; at {cut} let the object of the first shot become the ground or the subject of the next"
        self.add("WARN", "B23", "energy", ["plan"], f"the picture travels {rate:.0f} %W in 10 s (signature film {T['travel_goal'][0]}-{T['travel_goal'][1]}) and "
                 f"{s['id']} stands {sec1:.1f} s in {fr[s['id']]} framing(s)", do + ". A drift or a longer move is no answer. Is the film quiet by order: "
                 "\"director\": {\"energy_profile\": \"quiet\", \"reason\": ...}")

    def lives_on(self, r, a, b, fa, cut):
        """the rig of a layer goes on in the next shot under the same name, in the same place and size."""
        for n in self.chain(getattr(r, "rig", None)):
            k = str(n).split("/")[-1]
            q, w = (self.union([o for o in self.recs[s["id"]] if f"{s['id']}/{k}" in self.chain(getattr(o, "rig", None))], f) for s, f in ((a, fa), (b, cut)))
            if q and w:
                i = max(min(q[2], w[2]) - max(q[0], w[0]), 0) * max(min(q[3], w[3]) - max(q[1], w[1]), 0)
                if i >= 0.85 * max((q[2] - q[0]) * (q[3] - q[1]), (w[2] - w[0]) * (w[3] - w[1])):
                    return True
        return False

    def b24(self):
        """at a cut that hands an object over, everything else that was visible has to leave too: over, behind or with the object."""
        for a, b, j in self.cuts():
            if j.get("carry") not in SHOWPIECE or a["_f1"] < b["_f0"] - 1:
                continue
            cut = b["_f0"]
            fa = min(a["_f1"], cut) - 1
            hero = self.find(a["id"], str(j["from"])) if j.get("from") else []
            hq = self.union(hero, fa)
            hz = max([getattr(r, "z", 0.0) or 0.0 for r in hero] or [0.0])
            nxt = [(r, self.box(r, cut)) for r in self.recs[b["id"]] if self.opacity(r, cut) > 0.03 and not r.bg]
            if self.corner[fa] >= 100:
                continue                  # a whip: nothing else is seen
            lost = {}
            for r in self.recs[a["id"]]:
                if r in hero or r.bg or r.L.get("bg") or r.L.get("screen") or self.is_cursor(r) or self.opacity(r, fa) < 0.12:
                    continue
                if (getattr(r, "piece", None) or {}).get("kind") == "stage" or r.c1 * self.F > cut + 1.5:
                    continue              # goes on after the cut ("tail")
                q = self.box(r, fa)
                if not q or self.share(q) < T["gone"] or self.share(q) > 0.92:
                    continue
                if hq and ((getattr(r, "z", 0.0) or 0.0) <= hz or self.share(hq) < 0.12) and hq[0] - .004 <= max(q[0], 0) and hq[1] - .004 <= max(q[1], 0) \
                        and min(q[2], 1) <= hq[2] + .004 and min(q[3], 1) <= hq[3] + .004:
                    continue              # behind the object, or a part of it (the knob on a switch)
                if self.lives_on(r, a, b, fa, cut):
                    continue              # its group is on the other side of the cut too
                p = self.box(r, fa - 1) or q
                if math.hypot((q[0] + q[2] - p[0] - p[2]) / 2, (q[1] + q[3] - p[1] - p[3]) / 2) * 1920 * self.k >= T["gone_v"]:
                    continue

                def twin(o, w):
                    if not w or (o.kind == "text") != (r.kind == "text"):
                        return False
                    if r.kind == "text" and str(o.L.get("text", "")).strip() not in str(r.L.get("text", "")) and str(r.L.get("text", "")) not in str(o.L.get("text", "")):
                        return False
                    m = max(min(q[2], w[2]) - max(q[0], w[0]), 0) * max(min(q[3], w[3]) - max(q[1], w[1]), 0)
                    s0, s1 = max((q[2] - q[0]) * (q[3] - q[1]), 1e-9), max((w[2] - w[0]) * (w[3] - w[1]), 1e-9)
                    return m >= 0.55 * min(s0, s1) and (r.kind == "text" or 0.4 < s0 / s1 < 2.5)
                if not any(twin(o, w) for o, w in nxt):
                    lost[self.base(r)] = max(self.share(q), lost.get(self.base(r), 0))
            if lost:
                top = sorted(lost, key=lambda k: -lost[k])
                self.add("WARN", "B24", "gone", [f"{a['id']}>{b['id']} {_join(top, 3)}"], f"visible on the last frame and gone on the next, beside a {j['carry']} join",
                         f"take {top[0]} out before the cut (\"out\", 10-14f, done 2f before), let it live on in {b['id']} for 14f (same layer, \"in\": {{\"p\": \"none\"}}, "
                         "\"out\"), or let the object cover it")

    def b25(self):
        """5 shutter samples draw copies of thin strokes above 16 px a frame."""
        look = self.src.get("look") if isinstance(self.src.get("look"), dict) else {}
        by, rush = {}, np.zeros(len(self.corner), bool)
        for a, b, j in self.cuts():           # a speed join is not read: only its landing counts
            if j.get("carry") == "speed":
                rush[max(b["_f0"] - int(self.kf(12)), 0):b["_f0"] + int(self.kf(12))] = True
        for s in self.order:
            for r in self.recs[s["id"]]:
                it = [i for i in ((r.L.get("ui") or {}).get("items") or [] if isinstance(r.L.get("ui"), dict) else []) if isinstance(i, dict) and i.get("t") == "text"]
                if r.kind != "text" and not it or r.bg:
                    continue
                S = self.c.S(r)
                own = S.speed() * self.k
                fs = [int(f) for f, o, v in zip(S.f, S.op, own) if s["_f0"] < f < s["_f1"] and not rush[min(f, len(rush) - 1)] and o >= 0.3 and v + self.corner[min(f, len(self.corner) - 1)] * 19.2 / 60 > T["text_v"]]
                run, best = [], []
                for f in fs:
                    q, p = self.box(r, f), self.box(r, f - 1)
                    if not q or not p or self.share(q) <= 0:
                        continue
                    h = (q[3] - q[1]) / max(str(r.L.get("text", "")).count("\n") + 1, 1) if r.kind == "text" else \
                        min(i.get("size", 32) for i in it) * 1.2 / max(r.L.get("h") or (r.L.get("ui") or {}).get("h") or self.plan.H, 1) * (q[3] - q[1])
                    v = math.hypot((q[0] + q[2] - p[0] - p[2]) / 2 * 1920, (q[1] + q[3] - p[1] - p[3]) / 2 * 1920 * self.plan.H / self.plan.W) * self.k
                    if h < T["text_small"] and v > T["text_v"]:
                        run = run + [(v, f)] if run and f - run[-1][1] <= 1 else [(v, f)]
                        best = run if len(run) > len(best) else best
                if len(best) >= self.kf(T["text_v_f"]):
                    cam = self.corner[max(best, key=lambda z: z[0])[1]] * 19.2 / 60 > T["text_v"] / 2
                    if not (cam and look.get("whip_blur")):
                        by.setdefault(s["id"], []).append((max(best)[0], len(best), self.base(r), best[0][1] - s["_f0"], cam))
        if by:
            wh = []
            for sid, v in by.items():
                p, n, name, f, cam = max(v)
                wh.append(f"{sid} {name}{f' +{len(set(x[2] for x in v)) - 1}' if len(set(x[2] for x in v)) > 1 else ''} {p:.0f} px/f for {self.f60(n)}f from {self.f60(f)}f ({'camera' if cam else 'own move'})")
            self.add("WARN", "B25", "fast", wh, "small text goes faster than 16 px per frame: its strokes are drawn as copies", "let it come in after the move or leave before it "
                     "(\"in\" / \"out\"), or make this move longer by speed / 16; a move nobody has to read in: \"look\": {\"whip_blur\": true}")

    def run(self):
        err = []
        for n in range(1, 26):
            try:
                getattr(self, f"b{n}")()
            except Exception as e:
                err.append(f"B{n} skipped ({type(e).__name__}: {e})")
                if os.environ.get("SENIORBAR_DEBUG"):
                    raise
        merged = {}
        for lv, bid, key, where, text, fix in self.out:
            k = (lv, bid, key) if key not in ("arrivals", "ambient", "waves", "one") else (lv, bid, key, text)
            m = merged.setdefault(k, [lv, bid, [], text, fix])
            m[2] += where
        res = sorted(merged.values(), key=lambda m: (LEVEL[m[0]], RANK.get(m[1], 50), -len(m[2])))
        return res, err


T_ARR = (5, 14)
# the order in which they separated a weak film from a strong one: message, rest, joins, speed, then the rest
RANK = {b: i for i, b in enumerate("B1 B2 B4 B5 B6 B14 B13 B19 B10 B9 B23 B24 B3 B8 B11 B12 B15 B16 B18 B22 B17 B25 B20 B21 B7".split())}


def lines(plan, res, err):
    """the printed block and the (level, line) list for the count."""
    out, cnt = [], []
    fl = fields_check(getattr(plan, "src", plan.p))
    typo = [f"{w}: {k!r} ({g if g.startswith('one of') else 'did you mean ' + repr(g) + '?'})" for lv, w, k, l, g in fl if lv == "WARN"]
    unk = {}
    for lv, w, k, l, g in fl:
        if lv == "INFO":
            unk.setdefault((l, k), []).append(w)
    rows = []
    if typo:
        rows.append(("WARN", "field", _join(typo, 6) + ": ignored by plan.py -> rename or delete it"))
    for lv, bid, where, text, fix in res:
        rows.append((lv, bid, f"{_join(where)}: {text} -> {fix}"))
    rows.sort(key=lambda r: LEVEL[r[0]])
    nf, nw = sum(r[0] == "FAIL" for r in rows), sum(r[0] == "WARN" for r in rows)
    out.append(f"\n== senior bar  {nf} FAIL, {nw} WARN  (B1-B25, references/plan-format.md section 12; worst first)")
    for lv, bid, txt in rows:
        out.append(f"  {lv:<4} {bid:<5} {txt}")
        if lv != "INFO":
            cnt.append((lv, f"{bid} {txt}"))
    if unk:
        out.append("  INFO field " + "; ".join(f"{k!r} on {l} {_join(w, 2)}" for (l, k), w in list(unk.items())[:6])
                   + (f" +{len(unk) - 6} more" if len(unk) > 6 else "") + ": no part of plan.py reads this; use \"note\" for remarks")
    for e in err:
        out.append(f"  INFO {e}")
    if not nf and not nw:
        out.append("  clean: now look at the posters (motioncheck.py review), a script cannot see composition or idea")
    return out, cnt


def check_hook(plan):
    """plan.py check(): print the block, return [(level, line)] for the count. Never raises."""
    try:
        b = Bar(plan)
        res, err = b.run()
        plan.bar = b
        out, cnt = lines(plan, res, err)
        print("\n".join(out))
        return cnt
    except Exception as e:
        print(f"\nINFO senior bar skipped ({type(e).__name__}: {e})")
        if os.environ.get("SENIORBAR_DEBUG"):
            raise
        return []


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 2
    import contextlib
    import io
    import plan as P
    pl = P.Plan(argv[1])
    with contextlib.redirect_stdout(io.StringIO()):
        P.compile_plan(pl, render=False)
    cnt = check_hook(pl)
    if "--json" in argv:
        b = pl.bar
        with open(argv[argv.index("--json") + 1], "w", encoding="utf-8") as f:
            json.dump({"findings": [{"level": a, "id": i, "where": w, "text": t, "fix": x} for a, i, w, t, x in b.run()[0]],
                       "holds": b.holds(), "moves": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in m.items()
                                                     if k in ("kind", "sid", "name", "tag", "f0", "f1", "d", "sr", "dur", "half", "tail", "peak", "over", "out")}
                                                    for m in b.moves]}, f, indent=1)
    return 1 if any(l == "FAIL" for l, _ in cnt) else 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.exit(main(sys.argv))
