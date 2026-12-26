"""assemble.py: ASSEMBLE an exploded UI card as many ordinary plan layers: parallel lanes, short per-kind entrances,
legible amplitudes, life loops, a second wave and stage collapse (spec gap2/spec/REPORT.md sections 2.4-2.6, 3, 4.4).

plan.py calls expand_shot() for every shot before its layers are resolved, so an "assemble" layer becomes plain image /
text layers that plan.py already knows (in, keys, reveal, sweep, set; plus the layerfx primitives "grow" and "counter"
"style", emitted with the section 4.6 syntax). Every emitted layer carries
    "piece": {"group", "kind", "lane", "life": bool, "src": <hero layer id>, "name", ("loops": [...])}
which resolve_layer copies to rec.piece (the split proxy reads it).

Hero layer
  {"id": "dash", "rig": "dash", "pos": [0, 40], "z": 0, "size": 1, "ui": {card spec}, "explode": "deep" | "item",
   "parts": "path/NAME.parts.json" (optional: use an existing explode instead of ui.explode),
   "in": {...} (optional: becomes the container entrance on the rig; its opacity becomes the plate fade),
   "assemble": {
     "content_at": "4f",             first lane start reference, from the container entrance start (< 1: fraction of it)
     "enter": {"from": {"dy": 48, "zoom": 0.94}, "dur": "28f", "ease": "out", "t": 0, "fade": "10f", "plate_from": 0}
               | false               container entrance on the rig (dx dy zoom z pitch yaw rot); false = plate fade only
     "lanes": [{"id", "groups": ["logo", "nav*", "nav.ind", "k1"],  exact part names first, then exact group names,
                                                             then fnmatch over groups (each matched group = one step
                                                             unit), a plain name also takes its sub-groups "k1.*" as
                                                             ONE unit, else fnmatch over part names
                "start": "4f", "steps": [5, 4, 5, 4],        frames between successive units (cycled), >= min_step
                "order": "list" | "reading" | "ltr" | "rtl" | "ttb" | "center" | "random:SEED",
                "per_frame": [1, 2],                         groups started together per step (seeded random)
                "cluster": false,                            true = steps may go down to cluster_step
                "chart": {"line": "28f", "area_lag": "2f", "area_feather": 24, "dots": "pass", "tip": "+4f",
                          "line_at": "4f", "bar_steps": [3, 4, 2, 4, 3, 5], "grow_from": 0.15},
                "count": {"style": "ramp-creep" | "decay", ...counter fields}   value parts -> counter text layers
                "kinds": {...},  "life": [...] | null,  "collapse": true}],
     "min_step": 4, "cluster_step": 2, "min_gap": 2, "intra": [2, 3, 2, 4],
     "kinds": {"label": {"dur": "10f", "ease": "out-soft", "p": "rise", "from": {"dy": 24}, "fade": "6f", "z": 0.015}},
     "amplitude_min": {"dy": 24, "scale": 0.7, "px": 60},
     "life": [{"p": "pulse", "on": "live", ...}],     assemble-level loops ("on" patterns over all parts; "hero")
     "second_wave": {"t": "96f", "lanes": ["kpi"]},  these lanes start at content_at + t + their own start
     "collapse": "stages" | false, "settle": "6f", "seed": 1,
     "rest": "plate" | "lift",       plate (default): a part's kind z is its entrance lift ("in" from z, not with
                                     overshooting eases) and it lands on the card plane, on the composite's geometry;
                                     lift: parts rest at the kind z (3D parallax, ~3-4 px off the layout on a tilted
                                     card) and sink slowly to the plate before their swap
     "sink": "24f",                  sink duration for "rest": "lift"
     "xfade": "24f"}}                collapse crossfade: stage k (only the parts it replaces, no plate) fades in above
                                     them; they are cut when it is opaque (translucent parts fade out under it on an
                                     alpha-matched curve); the plate and every stage stay to the hero end. 0 = hard swap
                                     (cumulative stages that hold the plate; each one cuts the plate / previous stage)
Revealed parts ("draw": line, area, fill, check) are drawn from a copy with a transparent border of feather + 2 px, because
plan.py's reveal mask keeps its feather on the clip and would otherwise dim the part's edge pixels.

Life presets (section 2.6; "t" default = the lane's last entrance end + 4 f, "until" = the hero end):
  tick {every 9f, dy 4}        creep {dx 0, dy -0.12 px/f}     roll {every 24f, dy 10}
  travel {on: line part, of: traveller part (default: a clone of the last dot), dur 40f, every 50f, ease inout-soft}
  pulse {period 26f, scale 1.08}  blink {period 10f}  cycle {every 8f, scale 0.85}  scroll {rate 1.5 px/f, max 90}
  sway {period 60f, rot 2}     drain {dur: to the end}   sweep {dur 16f, every 60f}   shimmer {n 3, gap 8f, dur 20f}
  scale-creep {rate 0.1 %/f; "on": "hero" puts it on the container rig}
  Periodic loops get start offsets so that no two loops with periods within 10 % are within 10 f of phase.
"""
import copy
import fnmatch
import hashlib
import inspect
import json
import math
import os
import random
import re
import sys
import tempfile

import numpy as np

# ---------------------------------------------------------------- tables
# per-kind entrance defaults (frames at 60 fps; scaled by fps/60). z = offset above the plate (0.01-0.03): the
# entrance lift ("rest": "plate", default) or the resting height ("rest": "lift")
KINDS = {
    "plate":   {"p": "fade", "dur": 10, "ease": "linear", "z": 0.0},
    "panel":   {"p": "rise", "from": {"dy": 24, "scale": 0.96}, "dur": 12, "ease": "out", "fade": 8, "z": 0.01},
    "row":     {"p": "rise", "from": {"dy": 24}, "dur": 12, "ease": "out-soft", "fade": 8, "z": 0.012},
    "text":    {"p": "rise", "from": {"dy": 28}, "dur": 14, "ease": "out-soft", "fade": 8, "z": 0.015},
    "label":   {"p": "rise", "from": {"dy": 24}, "dur": 10, "ease": "out-soft", "fade": 6, "z": 0.015},
    "word":    {"p": "rise", "from": {"dy": 24, "scale": 0.7}, "dur": 12, "ease": "out-soft", "fade": 6, "z": 0.015},
    "char":    {"p": "rise", "from": {"dy": 24, "scale": 0.7}, "dur": 8, "ease": "out-soft", "fade": 4, "z": 0.015},
    "value":   {"p": "rise", "from": {"dy": 28, "scale": 0.94}, "dur": 20, "ease": "out", "fade": 8, "z": 0.015},
    "chip":    {"p": "pop", "from": {"scale": 0.6}, "dur": 8, "ease": "overshoot-soft", "fade": 4, "z": 0.03},
    "icon":    {"p": "pop", "from": {"scale": 0.6}, "dur": 8, "ease": "overshoot-soft", "fade": 4, "z": 0.02},
    "avatar":  {"p": "pop", "from": {"scale": 0.6}, "dur": 8, "ease": "overshoot-soft", "fade": 4, "z": 0.02},
    "image":   {"p": "pop", "from": {"scale": 0.6}, "dur": 10, "ease": "out", "fade": 6, "z": 0.012},
    "dot":     {"p": "pop", "from": {"scale": 0.4}, "dur": 6, "ease": "overshoot-soft", "fade": 3, "z": 0.02},
    "tooltip": {"p": "pop", "from": {"scale": 0.6, "dy": 10}, "dur": 10, "ease": "overshoot", "fade": 4, "z": 0.03},
    "ind":     {"p": "right", "from": {"dx": -48}, "dur": 12, "ease": "snap", "fade": 4, "z": 0.012},
    "grid":    {"p": "fade", "dur": 8, "ease": "linear", "z": 0.01},
    "track":   {"p": "fade", "dur": 8, "ease": "linear", "z": 0.01},
    "line":    {"p": "draw", "dur": 28, "ease": "out", "z": 0.014},
    "area":    {"p": "draw", "dur": 28, "ease": "out", "z": 0.012},
    "fill":    {"p": "draw", "dur": 20, "ease": "out", "z": 0.014},
    "check":   {"p": "draw", "dur": 8, "ease": "out", "z": 0.02},
    "bar":     {"p": "grow", "from": 0.15, "dur": 16, "ease": "out", "z": 0.014},
    "cap":     {"p": "grow", "from": 0.15, "dur": 16, "ease": "out", "z": 0.015},
    "caret":   {"p": "fade", "dur": 2, "ease": "linear", "z": 0.02},
}
KINDS_V3 = KINDS      # motion_version 3 (byte-stable): the table above
# motion_version 4 (spec v4 2.4): v4 element curves, springs measured against the rest size, durations from travel and
# size ("auto", resolved here so lanes / stages can schedule), fades linear (plan.py v4). "spring": over = fraction of the
# rest size, zeta = damping (spring-leg curve); no overshoot on text (rule 10). Ease names resolve through _ez (v3
# fallbacks while plan.py lacks the v4 names).
KINDS_V4 = {
    "plate":   {"p": "fade", "dur": 10, "ease": "linear", "z": 0.0},
    "panel":   {"p": "rise", "from": {"dy": 24, "scale": 0.96}, "dur": "auto", "ease": "enter", "z": 0.01},
    "row":     {"p": "rise", "from": {"dy": 24}, "dur": "auto", "ease": "enter", "z": 0.012},
    "text":    {"p": "rise", "from": {"dy": 28}, "dur": "auto", "ease": "enter", "z": 0.015, "ghost": True},
    "label":   {"p": "rise", "from": {"dy": 24}, "dur": "auto", "ease": "enter", "z": 0.015, "ghost": True},
    "word":    {"p": "rise", "from": {"dy": 24, "scale": 0.7}, "dur": "auto", "ease": "enter", "z": 0.015, "ghost": True},
    "char":    {"p": "rise", "from": {"dy": 24, "scale": 0.7}, "dur": "auto", "ease": "enter", "z": 0.015, "ghost": True},
    "value":   {"p": "rise", "from": {"dy": 28, "scale": 0.94}, "dur": "auto", "ease": "enter-long", "z": 0.015, "ghost": True},
    "chip":    {"p": "pop", "from": {"scale": 0.6}, "dur": "auto", "spring": {"over": 0.12, "zeta": 0.45}, "z": 0.03},
    "icon":    {"p": "pop", "from": {"scale": 0.6}, "dur": "auto", "spring": {"over": 0.12, "zeta": 0.45}, "z": 0.02},
    "avatar":  {"p": "pop", "from": {"scale": 0.6}, "dur": "auto", "spring": {"over": 0.12, "zeta": 0.45}, "z": 0.02},
    "image":   {"p": "pop", "from": {"scale": 0.6}, "dur": "auto", "spring": {"over": 0.04, "zeta": 0.6}, "z": 0.012},
    "dot":     {"p": "pop", "from": {"scale": 0.4}, "dur": "auto", "spring": {"over": 0.18, "zeta": 0.4}, "z": 0.02},
    "tooltip": {"p": "pop", "from": {"scale": 0.6, "dy": 10}, "dur": "auto", "spring": {"over": 0.10, "zeta": 0.5}, "z": 0.03},
    "ind":     {"p": "right", "from": {"dx": -48}, "dur": "auto", "ease": "move", "z": 0.012},
    "grid":    {"p": "fade", "dur": 8, "ease": "linear", "z": 0.01},
    "track":   {"p": "fade", "dur": 8, "ease": "linear", "z": 0.01},
    "line":    {"p": "draw", "dur": 28, "ease": "enter", "z": 0.014},
    "area":    {"p": "draw", "dur": 28, "ease": "enter", "z": 0.012},
    "fill":    {"p": "draw", "dur": 20, "ease": "enter", "z": 0.014},
    "check":   {"p": "draw", "dur": 8, "ease": "enter", "z": 0.02},
    "bar":     {"p": "grow", "from": 0.15, "dur": 16, "ease": "enter", "z": 0.014},
    "cap":     {"p": "grow", "from": 0.15, "dur": 16, "ease": "enter", "spring": {"over": 0.04, "zeta": 0.6}, "z": 0.015},
    "caret":   {"p": "fade", "dur": 2, "ease": "linear", "z": 0.02},
}
# motion_version 5: UI parts start at scale .92-.96 and rise 14-24 px, no springs, lengths from the wave band (30-55 f,
# plan.BANDS_V5), so an item stays at least 3 steps long
KINDS_V5 = {k: dict(v) for k, v in KINDS_V4.items()}
for _k, _frm in {"panel": {"dy": 24, "scale": 0.97}, "row": {"dy": 20}, "text": {"dy": 20}, "label": {"dy": 16}, "word": {"dy": 20},
                 "char": {"dy": 16}, "value": {"dy": 20}, "ind": {"dx": -48}}.items():
    KINDS_V5[_k]["from"] = _frm
for _k, _s in {"chip": 0.92, "icon": 0.92, "avatar": 0.92, "image": 0.95, "dot": 0.85, "tooltip": 0.94}.items():
    KINDS_V5[_k].pop("spring", None)
    KINDS_V5[_k].update({"from": {"scale": _s}, "ease": "enter"})
KINDS_V5["tooltip"]["from"]["dy"] = 10
KINDS_V5["cap"].pop("spring", None)
for _k, _d in {"plate": 14, "grid": 18, "track": 18, "line": 48, "area": 48, "fill": 36, "check": 14, "bar": 36, "cap": 36}.items():
    KINDS_V5[_k]["dur"] = _d
V3_EASE = {"enter": "out-soft", "enter-long": "out", "enter-quick": "out-soft", "move": "snap", "move-long": "snap",
           "wind": "inout-soft", "release": "out", "leave": "in"}
GROUP_FOLLOW = {"lag": "2f", "step": "1f", "drag": 0.08, "settle": 0.05, "zeta": 0.45}   # v4 part-group rigs
ALIAS = {
    "plate": "panel", "panel": "panel", "rect": "panel", "field": "panel", "frame": "panel", "toast": "panel",
    "card": "row", "row": "row", "cell": "row",
    "text": "text", "title": "text", "heading": "text", "sub": "label", "subtitle": "label", "label": "label", "head": "label",
    "meta": "label", "time": "label", "name": "label",
    "labels": "grid", "axis": "grid", "grid": "grid", "divider": "grid", "rule": "grid",
    "value": "value", "number": "value", "count": "value", "kpi": "value",
    "delta": "chip", "badge": "chip", "chip": "chip", "pill": "chip", "tab": "chip", "tabs": "chip", "live": "chip", "tag": "chip",
    "button": "chip", "btn": "chip",
    "icon": "icon", "app_icon": "icon", "logo": "icon", "box": "icon", "glyph": "icon",
    "image": "image", "img": "image", "thumb": "image", "thumbnail": "image", "photo": "image",
    "avatar": "avatar", "av": "avatar", "avatars": "avatar",
    "dot": "dot", "circle": "dot", "knob": "dot", "point": "dot", "marker": "dot",
    "line": "line", "sparkline": "line", "spark": "line", "curve": "line", "stroke": "line",
    "area": "area", "bar": "bar", "body": "bar", "bars": "bar", "cap": "cap", "tooltip": "tooltip", "tip": "tooltip",
    "ind": "ind", "indicator": "ind", "active": "ind", "track": "track", "fill": "fill", "arc": "fill", "progress": "fill",
    "check": "check", "caret": "caret", "cursor": "caret", "w": "word", "word": "word", "c": "char", "char": "char",
    "glow": "grid", "fx": "grid", "shadow": "grid",          # explode's text shadow / glow part ("<group>.fx", kind glow): fade
}
# order inside a group (lower first)
RANK = {"panel": 0, "row": 0, "track": 1, "grid": 1, "image": 1, "icon": 2, "avatar": 2, "value": 3, "text": 3, "word": 3,
        "char": 3, "label": 4, "chip": 5, "line": 6, "area": 7, "bar": 7, "cap": 7, "fill": 8, "check": 8, "dot": 9,
        "ind": 10, "tooltip": 11, "caret": 12}
NO_AMP = {"grid", "track", "line", "area", "fill", "check", "bar", "cap", "caret", "plate"}   # draw / grow / fades
DEFAULTS = {"content_at": "4f", "min_step": 4, "cluster_step": 2, "min_gap": 2, "intra": [2, 3, 2, 4],
            "steps": [5, 4, 6, 4, 7, 5], "settle": "6f", "amplitude_min": {"dy": 24, "scale": 0.7, "px": 60},
            "enter": {"from": {"dy": 48, "zoom": 0.94}, "dur": "28f", "ease": "out", "t": 0, "fade": "10f"}}
DEFAULTS_V5 = {"content_at": "20f", "min_step": 3, "cluster_step": 3, "min_gap": 2, "intra": [3], "steps": [4], "settle": "6f",
               "amplitude_min": {}, "lane_rest": "24f",      # start of the next lane = last start of this lane + lane_rest
               "enter": {"from": {"dy": 40, "zoom": 0.95}, "dur": "48f", "ease": "enter-long", "t": 0, "fade": "14f"}}
CHART_V5 = {"line": "48f", "bar_steps": [4]}
CHART = {"line": "28f", "area_lag": "2f", "area_feather": 24, "dots": "pass", "tip": "+4f", "line_at": "4f",
         "bar_steps": [3, 4, 2, 4, 3, 5], "grow_from": 0.15}
LIFE = {
    "tick": {"every": "9f", "dy": 4},
    "creep": {"dx": 0.0, "dy": -0.12},
    "roll": {"every": "24f", "dy": 10},
    "travel": {"dur": "40f", "every": "50f", "ease": "inout-soft", "mode": "pingpong"},
    "pulse": {"period": "26f", "scale": 1.08, "ease": "inout-soft"},
    "blink": {"period": "10f"},
    "cycle": {"every": "8f", "scale": 0.85},
    "scroll": {"rate": 1.5, "max": 90},
    "sway": {"period": "60f", "rot": 2.0, "ease": "inout-soft"},
    "drain": {},
    "sweep": {"dur": "16f", "every": "60f", "angle": 20, "width": 14, "intensity": 0.35},
    "shimmer": {"n": 3, "gap": "8f", "dur": "20f", "angle": 20, "width": 12, "intensity": 0.3},
    "scale-creep": {"rate": 0.1},
}
LIFE_TARGET = {"pulse": ("chip", "dot", "icon", "avatar"), "blink": ("caret", "dot"), "tick": ("value", "label", "chip"),
               "roll": ("value",), "creep": ("value",), "cycle": ("icon", "chip", "avatar"), "scroll": ("row",),
               "sway": ("chip", "avatar", "icon"), "drain": ("fill", "bar", "track"), "sweep": None, "shimmer": None,
               "scale-creep": None, "travel": ("line",)}
PERIODIC = {"tick": "every", "roll": "every", "travel": "every", "pulse": "period", "blink": "period", "cycle": "every",
            "sway": "period", "sweep": "every"}
NUM = re.compile(r"^(\D*?)(\d[\d,]*(?:\.\d+)?)(\D*)$")


# ---------------------------------------------------------------- small helpers
def _pm(plan):
    """The running plan module (works when plan.py is __main__ or imported as plan)."""
    return sys.modules[type(plan).__module__]


def frames(plan, v, default=None):
    """Plan time -> frames (float): "12f", "+4f", seconds (number) or None."""
    if v is None:
        return default
    if isinstance(v, str):
        s = v.strip().lstrip("+")
        if s.endswith("f"):
            return float(s[:-1])
        return float(s) * plan.F
    return float(v) * plan.F


def nf(v):
    """A frame count from a step value: 5, "5f" (bare numbers are frames here)."""
    if isinstance(v, str):
        return float(v.strip().lstrip("+").rstrip("f"))
    return float(v)


def fs(f):
    """frames -> plan time string."""
    f = round(float(f), 3)
    return f"{int(f)}f" if f == int(f) else f"{f}f"


def _k60(plan, v):
    """Frames given at 60 fps -> this plan's fps."""
    return v * plan.F / 60.0


def _safe(s):
    return re.sub(r"[^\w.-]", "_", s)


def _bez(plan, ease, u):
    c = plan.ease(ease) if not isinstance(ease, list) else ease
    return u if c is None else _pm(plan).bezier_y(c, u)


def _overshoots(plan, ease):
    """True when the ease's progress leaves [0, 1] (overshoot / anticipate / back curves)."""
    PM = _pm(plan)
    if ease in (None, "linear"):
        return False
    c = PM.EASE.get(ease, ease) if isinstance(ease, str) else ease
    if not isinstance(c, (list, tuple)) or len(c) != 4:
        return True
    return any(_bez(plan, list(c), u / 40.0) > 1.0005 or _bez(plan, list(c), u / 40.0) < -0.0005 for u in range(41))


def _bez_inv(plan, ease, p):
    """Time fraction u at which the eased progress reaches p (bisection; progress is monotone for draw eases)."""
    lo, hi = 0.0, 1.0
    for _ in range(40):
        m = (lo + hi) / 2
        if _bez(plan, ease, m) < p:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


# ---------------------------------------------------------------- parts (explode output)
def _call_explode(fn, spec, out, depth, name):
    sig = inspect.signature(fn)
    kw = {}
    for k, v in (("depth", depth), ("name", name), ("crop_pad", 2), ("stages", False)):
        if k in sig.parameters:
            kw[k] = v
    return fn(spec, out, **kw)


def _named_ids(spec):
    """ui.explode names groups by item "id"; card specs written for render() often label items with "name" only (the
    proto dashboard, v2 demo specs). Copy name -> id where id is missing so lanes can address "k1", "chart", "bars"."""
    def walk(items):
        for it in items or []:
            if isinstance(it, dict):
                if "name" in it and "id" not in it:
                    it["id"] = it["name"]
                walk(it.get("items"))
    if isinstance(spec, dict):
        walk(spec.get("items"))
    return spec


def explode_parts(plan, L, render):
    """ui.explode the hero's card spec (cached by the spec hash) -> path of NAME.parts.json."""
    PM = _pm(plan)
    depth = L.get("explode", "deep")
    if depth in (True, None):
        depth = "deep"
    spec = _named_ids(copy.deepcopy(L["ui"]))
    if motion_version(plan) >= 5 and not isinstance(spec.get("explode"), str):      # a title inside a panel arrives as one line
        spec["explode"] = dict({"split_min": 1000}, **(spec.get("explode") or {}))
    key = hashlib.sha1(json.dumps([spec, depth], sort_keys=True, default=str).encode()).hexdigest()[:16]
    name = _safe(L["id"])
    if render:
        out = os.path.join(plan.assets, _safe(f"{L['_sid']}.{L['id']}") + ".parts")
    else:
        out = os.path.join(tempfile.gettempdir(), "astracut-assemble", key)
    pj = os.path.join(out, f"{name}.parts.json")
    stamp = os.path.join(out, ".spec")
    if os.path.exists(pj) and os.path.exists(stamp):
        with open(stamp, encoding="utf-8") as f_:      # verify: the bare open() left a ResourceWarning in every test run
            if f_.read().strip() == key:
                return pj
    fn = getattr(PM.ui, "explode", None)
    if fn is None:
        raise ValueError(f"layer {L['id']}: \"assemble\" needs ui.explode (not available in ui.py yet); give \"parts\": "
                         f"\"NAME.parts.json\" from an earlier explode instead")
    os.makedirs(out, exist_ok=True)
    res = _call_explode(fn, spec, out, depth, name)
    if isinstance(res, dict) and "parts" in res and not os.path.exists(pj):
        with open(pj, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1)
    elif isinstance(res, str) and res.endswith(".json") and os.path.abspath(res) != os.path.abspath(pj):
        pj = res
    if not os.path.exists(pj):
        cand = [os.path.join(out, x) for x in os.listdir(out) if x.endswith(".parts.json")]
        if not cand:
            raise ValueError(f"layer {L['id']}: ui.explode wrote no *.parts.json into {out}")
        pj = cand[0]
    with open(stamp, "w") as f:
        f.write(key)
    return pj


def load_parts(plan, L, render):
    if L.get("parts") or (isinstance(L.get("assemble"), dict) and L["assemble"].get("parts")):
        p = L.get("parts") or L["assemble"]["parts"]
        pj = p if os.path.isabs(p) else os.path.join(os.path.dirname(plan.path), p)
    else:
        if not isinstance(L.get("ui"), dict):
            raise ValueError(f"layer {L['id']}: \"assemble\" needs a ui card spec or \"parts\"")
        pj = explode_parts(plan, L, render)
    with open(pj, encoding="utf-8") as f:
        doc = json.load(f)
    base = os.path.dirname(os.path.abspath(pj))
    for p in doc.get("parts", []):
        path = p["path"].replace("\\", "/")
        if not os.path.isabs(path):
            path = os.path.join(base, path)
            if not os.path.exists(path):
                path = os.path.join(base, os.path.basename(p["path"]))
        p["path"] = os.path.abspath(path)
    doc["_json"] = pj
    return doc


def _tokens(s):
    out = []
    for t in re.split(r"[.\s/:-]+", str(s).lower()):
        if not t:
            continue
        out.append(t)
        if "_" in t:
            out += [x for x in t.split("_") if x]
    return out


def canon_kind(p, plate=False):
    """explode kind / name -> one of the KINDS keys. The last token of the part name is the most specific (bar3.cap,
    tabs.ind, chart.dot4), then the kind (from its end), then the rest of the name."""
    if plate:
        return "plate"
    role = p.get("role")
    if role in KINDS:
        return role
    ntok = _tokens(p.get("name", ""))
    order = ntok[-1:] + list(reversed(_tokens(p.get("kind", "")))) + list(reversed(ntok[:-1]))
    for tok in order:
        t2 = re.sub(r"\d+$", "", tok)
        k = ALIAS.get(t2) or ALIAS.get(tok)
        if k:
            if k == "text" and p.get("_h", 99) <= 22:
                return "label"
            return k
    return "text" if p.get("_h", 99) > 22 else "label"


def _group_of(p, hero_name):
    if p.get("group"):
        return str(p["group"])
    n = p["name"]
    for pre in (hero_name + ".", "dash."):
        if n.startswith(pre):
            n = n[len(pre):]
    return n.split(".")[0]


def build_parts(plan, doc, L, size):
    """parts.json -> part records (display px scaled by the hero size)."""
    from PIL import Image
    raw = doc["parts"]
    hero = _safe(L["id"])
    pidx = next((i for i, p in enumerate(raw) if p.get("kind") == "plate" or p["name"] in ("plate", f"{hero}.plate")), 0)
    plate_off = raw[pidx].get("off", [0, 0])
    out = []
    for i, p in enumerate(raw):
        with Image.open(p["path"]) as im_:
            pw, ph = im_.size
        w = float(p.get("w", pw / 2))
        h = w * ph / pw
        q = dict(p)
        q["_h"] = h
        rec = {"name": p["name"], "raw_kind": p.get("kind", ""), "path": p["path"], "px": (pw, ph), "w": w * size, "h": h * size,
               "w0": w, "off": ((p["off"][0] - plate_off[0]) * size, (p["off"][1] - plate_off[1]) * size),
               "off0": (p["off"][0] - plate_off[0], p["off"][1] - plate_off[1]),
               "box": p.get("box"), "x_frac": p.get("x_frac"), "order": p.get("order", i), "item": p.get("item"),
               "text": p.get("text"), "plate": i == pidx}
        rec["kind"] = canon_kind(q, plate=(i == pidx))
        rec["group"] = "plate" if i == pidx else _group_of(p, hero)
        b = p.get("box")
        rec["anchor"] = tuple(p["anchor"]) if p.get("anchor") else ((b[0], b[1]) if b else (rec["off0"][0] - w / 2, rec["off0"][1] - h / 2))
        rec["size"] = max(rec["w"], rec["h"])
        out.append(rec)
    return out


# ---------------------------------------------------------------- lanes
def _match(pat, s):
    return fnmatch.fnmatchcase(s, pat)


def _order_groups(groups, anchors, order, rng_seed):
    if order in (None, "list", "reading"):
        band = 48.0
        return sorted(groups, key=lambda g: (round(anchors[g][1] / band), anchors[g][0]))
    if order == "ltr":
        return sorted(groups, key=lambda g: (anchors[g][0], anchors[g][1]))
    if order == "rtl":
        return sorted(groups, key=lambda g: (-anchors[g][0], anchors[g][1]))
    if order == "ttb":
        return sorted(groups, key=lambda g: (anchors[g][1], anchors[g][0]))
    if order == "center":
        cx = sum(anchors[g][0] for g in groups) / max(len(groups), 1)
        cy = sum(anchors[g][1] for g in groups) / max(len(groups), 1)
        return sorted(groups, key=lambda g: math.hypot(anchors[g][0] - cx, anchors[g][1] - cy))
    if isinstance(order, str) and order.startswith("random"):
        seed = int(order.split(":")[1]) if ":" in order else rng_seed
        g2 = sorted(groups, key=lambda g: (anchors[g][1], anchors[g][0]))
        random.Random(seed).shuffle(g2)
        return g2
    raise ValueError(f"assemble lane order {order!r}: list, reading, ltr, rtl, ttb, center or random:SEED")


def auto_lanes5(groups, anchors):
    """motion_version 5, no "lanes": 2 waves (3 from 12 groups on) in reading order, cut at the largest gaps between rows."""
    gs = _order_groups(groups, anchors, "reading", 0)
    n = min(3 if len(gs) >= 12 else 2, len(gs))
    if n < 2:
        return [{"id": "auto0", "groups": gs}]
    want = [round(len(gs) * k / n) for k in range(1, n)]
    cuts = []
    for w in want:      # move the cut to the nearest row break
        near = sorted(range(1, len(gs)), key=lambda i: (abs(i - w) - 3 * (anchors[gs[i]][1] - anchors[gs[i - 1]][1] > 24), i))
        cuts.append(next((i for i in near if i not in cuts), w))
    cuts = [0] + sorted(cuts) + [len(gs)]
    return [{"id": f"auto{k}", "groups": gs[a:b]} for k, (a, b) in enumerate(zip(cuts, cuts[1:])) if b > a]


def auto_lanes(groups, anchors, n=None):
    """No "lanes": cluster the groups into 3-5 spatial lanes (k-means on the group anchors, deterministic)."""
    gs = sorted(groups, key=lambda g: (anchors[g][0], anchors[g][1]))
    n = n or max(1, min(5, max(3, len(gs) // 4)))
    n = min(n, len(gs))
    if n <= 1:
        return [{"id": "auto0", "groups": gs, "start": "0f"}]
    pts = np.array([anchors[g] for g in gs], float)
    cent = pts[np.linspace(0, len(gs) - 1, n).round().astype(int)]
    for _ in range(20):
        lab = np.argmin(((pts[:, None, :] - cent[None]) ** 2).sum(-1), axis=1)
        for k in range(n):
            if (lab == k).any():
                cent[k] = pts[lab == k].mean(0)
    lanes = []
    for k in np.argsort(cent[:, 0]):
        mem = [g for g, l in zip(gs, lab) if l == k]
        if mem:
            lanes.append({"id": f"auto{len(lanes)}", "groups": mem, "start": f"{6 * len(lanes)}f"})
    return lanes


def assign_lanes(parts, A, warn, lid, v5=False):
    """-> (lanes, anchors). Each lane: {"spec", "id", "units": [unit, ...], "members": {unit: [parts]}}.
    Exact part names (no wildcard) claim their part first (e.g. "nav.ind" out of group "nav"); then group patterns
    claim whole groups (one unit per group); a wildcard that matches no group matches part names (one unit per part).
    Parts left over go to a lane "rest" (warned)."""
    content = [p for p in parts if not p["plate"]]
    groups = {}
    for p in content:
        groups.setdefault(p["group"], []).append(p)
    names = {p["name"]: p for p in content}
    anchors = {g: (min(p["anchor"][0] for p in ps), min(p["anchor"][1] for p in ps)) for g, ps in groups.items()}
    for p in content:
        anchors[f"{p['group']}:{p['name']}"] = tuple(p["anchor"])
    specs = A.get("lanes")
    if not specs:
        specs = auto_lanes5(list(groups), anchors) if v5 else auto_lanes(list(groups), anchors)
    lanes = []
    for li, ls in enumerate(specs):
        ls = dict(ls)
        ls.setdefault("id", f"lane{li}")
        lanes.append({"spec": ls, "id": ls["id"], "units": [], "members": {}})
    claimed = {}

    def wild(pat):
        return any(c in pat for c in "*?[")

    def exact(pat):
        return pat in names and pat not in groups and not wild(pat)
    for ln in lanes:
        for pat in ln["spec"].get("groups", []):
            if exact(pat) and pat not in claimed:
                claimed[pat] = (ln["id"], f"{names[pat]['group']}:{pat}")
    owner = {}           # exact group names beat prefixes: "k1.delta" in one lane, "k1" (= k1.*) in another
    for ln in lanes:
        for pat in ln["spec"].get("groups", []):
            if not wild(pat) and pat in groups and pat not in owner:
                owner[pat] = ln["id"]
    used = set()
    for ln in lanes:
        sp = ln["spec"]
        order = sp.get("order")
        units = []
        for pat in sp.get("groups", []):
            if exact(pat):
                used.add(pat)
                if claimed[pat][0] == ln["id"]:
                    units.append(claimed[pat][1])
                continue
            if not wild(pat) and pat in groups:
                hit = [pat] if owner.get(pat) == ln["id"] else []
                if not hit:
                    used.add(pat)
                    continue
            elif wild(pat):
                hit = [g for g in groups if _match(pat, g)]
            else:
                # plain prefix: "k1" = the groups k1.label, k1.value, ... (explode names groups by item id) as ONE unit
                hit = [g for g in groups if g.startswith(pat + ".") and g not in owner]
                free = [p for g in hit for p in groups[g] if p["name"] not in claimed]
                for p in free:
                    claimed[p["name"]] = (ln["id"], pat)
                if free:
                    anchors[pat] = (min(p["anchor"][0] for p in free), min(p["anchor"][1] for p in free))
                    used.add(pat)
                    units += _order_groups([pat], anchors, "reading", 0)
                    continue
            new = []
            for g in hit:
                free = [p for p in groups[g] if p["name"] not in claimed]
                for p in free:
                    claimed[p["name"]] = (ln["id"], g)
                if free:
                    new.append(g)
            if not hit:
                for p in content:
                    if _match(pat, p["name"]) and p["name"] not in claimed:
                        u = f"{p['group']}:{p['name']}"
                        claimed[p["name"]] = (ln["id"], u)
                        new.append(u)
                        hit.append(u)
            if hit:
                used.add(pat)
            units += _order_groups(new, anchors, "reading" if order in (None, "list") or str(order).startswith("random") else order, 0)
        if str(order or "").startswith("random"):
            seed = int(str(order).split(":")[1]) if ":" in str(order) else int(A.get("seed", 1))
            random.Random(seed).shuffle(units)
        ln["units"] = units
        for pat in sp.get("groups", []):
            if pat not in used:
                warn(f"assemble {lid}: lane {ln['id']} group pattern {pat!r} matches no part group or part name")
    rest = [p for p in content if p["name"] not in claimed]
    if rest:
        rg = []
        for p in rest:
            claimed[p["name"]] = ("rest", p["group"])
            if p["group"] not in rg:
                rg.append(p["group"])
        rg = _order_groups(rg, anchors, "reading", 0)
        warn(f"assemble {lid}: {len(rest)} parts in no lane (groups {', '.join(rg[:8])}) -> lane 'rest'")
        lanes.append({"spec": {"id": "rest", "groups": rg, "start": A.get("rest_start", "+6f")}, "id": "rest",
                      "units": rg, "members": {}})
    by = {ln["id"]: ln for ln in lanes}
    for nm, (lid_, u) in claimed.items():
        by[lid_]["members"].setdefault(u, []).append(names[nm])
    for ln in lanes:
        ln["units"] = [u for u in ln["units"] if u in ln["members"]]
    return [ln for ln in lanes if ln["units"]], anchors


# ---------------------------------------------------------------- per-part entrance specs
def motion_version(plan):
    """plan "motion_version" (default 4; 3 = the v3 tables and paths, byte-stable)."""
    v = getattr(plan, "motion_version", None)
    if v is None:
        v = (getattr(plan, "p", None) or {}).get("motion_version", 4)
    try:
        return int(v)
    except (TypeError, ValueError):
        return 4


def kinds_table(plan):
    mv = motion_version(plan)
    return KINDS_V5 if mv >= 5 else KINDS_V4 if mv >= 4 else KINDS_V3


def defaults(plan):
    return DEFAULTS_V5 if motion_version(plan) >= 5 else DEFAULTS


def chart_defaults(plan):
    return dict(CHART, **CHART_V5) if motion_version(plan) >= 5 else CHART


def _ez(plan, name):
    """an ease name this plan.py knows: the v4 names fall back to their v3 neighbours on an older plan.py."""
    PM = _pm(plan)
    if name is None or isinstance(name, list) or name in PM.EASE:
        return name
    return V3_EASE.get(name, "out")


def auto_dur(plan, w, h, frm, text=False, curve="enter", blur=False):
    """spec v4 1.3, frames at this plan's fps from the effective travel and the size:
    d_eff = |dpos| + 0.5 w |dscale| + 0.5 h |dsy| (px at 1920); dur = clamp(round(8 + 12 sqrt(d_eff / 400) + m), 6, 40),
    m = -2 (w < 60), 0 (< 240), +1 (< 700), +2; ghost floor max(dur, ceil(pk * d_eff / g)), g 16 text / 32 images."""
    frm = frm or {}
    k = 1920.0 / plan.W
    d = math.hypot(frm.get("dx", 0.0), frm.get("dy", 0.0)) * k
    sc = frm.get("scale", frm.get("zoom", 1.0))
    d += 0.5 * w * k * abs(1 - sc) + 0.5 * h * k * abs(1 - frm.get("sy", 1.0))
    if motion_version(plan) >= 5:      # an item of an ordered wave: 30-55 f, the travel places it in the band
        return _pm(plan).band_frames(plan, "wave", d, None, None)
    wk = w * k
    m = -2 if wk < 60 else (0 if wk < 240 else (1 if wk < 700 else 2))
    f = min(max(int(round(8 + 12 * math.sqrt(d / 400.0) + m)), 6), 40)
    if not blur:
        try:
            import camlib
            c = _pm(plan).EASE.get(curve) if isinstance(curve, str) else curve
            pk = camlib.stats(c or [0.25, 0, 0.10, 1])["pk"]   # only plans of version 4 and 3 come here
        except Exception:
            pk = 3.08
        f = min(max(f, int(math.ceil(pk * d / (16.0 if text else 32.0)))), 40)
    return _k60(plan, f)


def fade_v4(plan, dur):
    """v4 linear fade length: clamp(round(0.5 dur), 4, 10) frames at 60 fps, never longer than dur (v5: 6-14 f)."""
    if motion_version(plan) >= 5:
        return min(dur, min(max(float(round(0.5 * dur)), _k60(plan, 6)), _k60(plan, 14)))
    return min(dur, min(max(float(round(0.5 * dur)), _k60(plan, 4)), _k60(plan, 10)))


def kind_spec(plan, A, lane_spec, kind, part=None):
    tab = kinds_table(plan)
    d = copy.deepcopy(tab.get(kind, tab["text"]))
    if d["dur"] == "auto":
        w, h = (part["w"], part["h"]) if part else (120.0, 40.0)
        d["dur"] = auto_dur(plan, w, h, d.get("from") if isinstance(d.get("from"), dict) else {}, text=bool(d.get("ghost")),
                            curve=d.get("ease") or "enter")
        if d.get("p") != "fade":
            d["fade"] = fade_v4(plan, d["dur"])
    else:
        d["dur"] = _k60(plan, d["dur"])
        if "fade" in d:
            d["fade"] = _k60(plan, d["fade"])
    if "ease" in d:
        d["ease"] = _ez(plan, d["ease"])
    for src in ((A.get("kinds") or {}).get(kind), ((lane_spec or {}).get("kinds") or {}).get(kind)):
        if src:
            for k, v in src.items():
                if k in ("dur", "fade"):
                    d[k] = frames(plan, v)
                elif k == "from" and isinstance(v, dict):
                    d["from"] = dict(v)
                else:
                    d[k] = v
    return d


def _small(p, A):
    return p["size"] < (A.get("amplitude_min") or {}).get("px", 60)


def generic_timeline(plan, A, ls, members, t0, cluster, intra):
    """Parts of one group: semantic order, cluster offsets (cluster_step for repeated small items, intra otherwise)."""
    ms = sorted(members, key=lambda p: (RANK.get(p["kind"], 5), round(p["anchor"][1] / 24), p["anchor"][0], p["order"]))
    t, prev, j = t0, None, 0
    for p in ms:
        if prev is not None:
            if p["kind"] == prev["kind"] and (_small(p, A) or p["kind"] in ("avatar", "dot", "char", "chip", "icon")):
                t += cluster
            else:
                t += intra[j % len(intra)]
                j += 1
        p["t"] = t
        prev = p
    return ms


def chart_timeline(plan, A, ls, members, t0, cluster, intra):
    """Line chart group: grid/labels, line draw, area (lag + feather), dots on pass, tooltip after the tip."""
    co = dict(chart_defaults(plan), **((ls or {}).get("chart") or {}))
    lines = [p for p in members if p["kind"] == "line"]
    areas = [p for p in members if p["kind"] == "area"]
    dots = [p for p in members if p["kind"] == "dot"]
    grids = [p for p in members if p["kind"] in ("grid", "track")]
    tips = [p for p in members if p["kind"] == "tooltip"]
    other = [p for p in members if p not in lines + areas + dots + grids + tips]
    t = t0
    if other:
        generic_timeline(plan, A, ls, other, t0, cluster, intra)
        t = max(p["t"] for p in other) + A["min_step"]
    for i, g in enumerate(sorted(grids, key=lambda p: p["anchor"][1])):
        g["t"] = t + i * cluster
    lt = t + (frames(plan, co["line_at"]) if grids else 0)
    ld = frames(plan, co["line"])
    line = max(lines, key=lambda p: p["w"])
    ease = kind_spec(plan, A, ls, "line").get("ease", "out")
    o = 0.02
    for i, ln in enumerate(sorted(lines, key=lambda p: -p["w"])):
        ln["t"] = lt + i * cluster
        ln["draw"] = {"dur": ld, "ease": ease, "dir": "left", "feather_px": 0.04 * ln["w"]}
    for a in areas:
        a["t"] = lt + frames(plan, co["area_lag"])
        a["draw"] = {"dur": ld, "ease": ease, "dir": "left", "feather_px": float(co["area_feather"])}
    lx0 = line["off"][0] - line["w"] / 2
    ref = max(areas, key=lambda p: p["w"]) if areas else None
    for d in dots:
        if co.get("dots", "pass") != "pass":
            d["t"] = lt + ld + 2
            continue
        inflated = d["w"] > 2.2 * d["h"] or d["w"] > 0.3 * line["w"]
        if not inflated:
            xf = (d["off"][0] - lx0) / line["w"]
        elif d.get("x_frac") is not None and ref is not None:
            xf = (ref["off"][0] - ref["w"] / 2 + d["x_frac"] * ref["w"] - lx0) / line["w"]
        else:
            xf = d.get("x_frac") or 1.0
        pad = _reveal_pad(line["draw"]["feather_px"])          # the line is drawn padded (see _padded)
        xp = (pad + xf * line["w"]) / (line["w"] + 2 * pad)
        p = min(max((xp + o) / (1 + 2 * o), 0.0), 1.0)
        d["t"] = max(lt, lt + ld * _bez_inv(plan, ease, p) - 2)
        d["xf"] = xf
    for tp in tips:
        tp["t"] = lt + ld + frames(plan, co["tip"])
    return members


def bars_timeline(plan, A, ls, members, t0, cluster, intra):
    """Bar chart group: grid/labels, bars grow from the baseline at irregular cluster steps, caps ride the body top,
    value chips pop after the last bar."""
    co = dict(chart_defaults(plan), **((ls or {}).get("chart") or {}))
    grids = [p for p in members if p["kind"] in ("grid", "track")]
    bars = [p for p in members if p["kind"] == "bar"]
    caps = [p for p in members if p["kind"] == "cap"]
    other = [p for p in members if p not in grids + bars + caps]
    for i, g in enumerate(sorted(grids, key=lambda p: p["anchor"][1])):
        g["t"] = t0 + i * cluster
    t = t0 + (A["min_step"] if grids else 0)
    steps = [nf(s) for s in co["bar_steps"]]
    gf = float(co.get("grow_from", 0.15))
    for i, b in enumerate(sorted(bars, key=lambda p: (p["off"][0], p["order"]))):
        b["t"] = t
        b["grow"] = {"from": gf}
        t += steps[i % len(steps)]
    bkey = {re.sub(r"\.(body|cap)$", "", b["name"]): b for b in bars}
    for c in caps:
        b = bkey.get(re.sub(r"\.(body|cap)$", "", c["name"]))
        c["t"] = b["t"] if b else t0
        c["cap_of"] = b
    last = max([b["t"] for b in bars] + [t0])
    for i, o_ in enumerate(sorted(other, key=lambda p: p["anchor"][0])):
        o_["t"] = last + 4 + i * cluster
    return members


def _timeline_for(members):
    ks = {p["kind"] for p in members}
    if "line" in ks and ("dot" in ks or "area" in ks or "grid" in ks or len(members) > 1):
        return chart_timeline
    if "bar" in ks:
        return bars_timeline
    return generic_timeline


def schedule(plan, A, lanes, warn, lid, t_content):
    """Lane starts, step ticks (per_frame groups per tick), group timelines. Sets p["t"] (shot frames), p["lane"]."""
    F, v5 = plan.F, motion_version(plan) >= 5
    ms, cs = float(A["min_step"]), float(A["cluster_step"])
    intra = [nf(x) for x in A["intra"]]
    wave = A.get("second_wave") or {}
    wave_lanes = set(wave.get("lanes", []))
    wave_t = frames(plan, wave.get("t"), 0.0)
    rng = random.Random(int(A.get("seed", 1)))
    first = []
    last_first = t_content
    for ln in lanes:
        sp = ln["spec"]
        st = sp.get("start", "0f")
        after = None
        if v5 and "start" not in sp and ln["id"] != "rest":      # v5: one wave after the other, lane_rest between them
            done = [x for x in lanes if "ticks" in x and (x["id"] in wave_lanes) == (ln["id"] in wave_lanes)]
            if done:
                after = max(t for x in done for t, _ in x["ticks"]) + frames(plan, A.get("lane_rest", "24f"))
        if after is not None:
            base = after
        elif isinstance(st, str) and st.strip().startswith("+") and ln["id"] == "rest":
            base = max([x["t0"] for x in lanes if "t0" in x] + [t_content]) + frames(plan, st)
        else:
            base = t_content + frames(plan, st, 0.0) + (wave_t if ln["id"] in wave_lanes else 0.0)
        ln["t0"] = round(base)
        ln["wave"] = 2 if ln["id"] in wave_lanes else 1
        if ln["wave"] == 1 and ln["id"] != "rest":
            first.append(ln)
        steps = sp.get("steps", A.get("steps"))
        steps = [nf(s) for s in (steps if isinstance(steps, list) else [steps])]
        floor = cs if sp.get("cluster") else ms
        bad = [s for s in steps if s < floor]
        if bad:
            warn(f"assemble {lid}: lane {ln['id']} steps {bad} < min_step {floor:g} f raised to {floor:g} "
                 f"(steps under 4 f merge into one event; use \"cluster\": true for tiny repeated items)")
            steps = [max(s, floor) for s in steps]
        pf = sp.get("per_frame")
        units = list(ln["units"])
        ticks = []
        while units:
            n = 1
            if pf:
                a, b = (pf, pf) if isinstance(pf, (int, float)) else (int(pf[0]), int(pf[-1]))
                n = rng.randint(min(a, b), max(a, b))
            ticks.append(units[:n])
            units = units[n:]
        t = ln["t0"]
        ln["ticks"] = []
        for i, tk in enumerate(ticks):
            if i:
                t += steps[(i - 1) % len(steps)]
            ln["ticks"].append((t, tk))
            for u in tk:
                mem = ln["members"][u]
                for p in mem:
                    p["lane"] = ln["id"]
                    p["unit"] = u
                _timeline_for(mem)(plan, A, sp, mem, t, cs, intra)
    if len(first) >= 3 and not v5:
        s3 = sorted(x["t0"] for x in first)[:3]
        if s3[2] - s3[0] > 28 * F / 60 + 1e-6:
            warn(f"assemble {lid}: the first 3 lanes start over {s3[2] - s3[0]:.0f} f (> 28 f): parallel lanes must overlap "
                 f"(starts {', '.join(str(int(x)) for x in s3)})")
    return lanes


def snap_collisions(parts, min_gap=2):
    """No two distinct starts closer than min_gap: same kind snaps back to the earlier frame, the rest is pushed."""
    moved = 0
    for _ in range(200):
        starts = sorted({round(p["t"]) for p in parts})
        hit = None
        for a, b in zip(starts, starts[1:]):
            if 0 < b - a < min_gap:
                hit = (a, b)
                break
        if hit is None:
            break
        a, b = hit
        ka = {p["kind"] for p in parts if round(p["t"]) == a}
        for p in parts:
            if round(p["t"]) == b:
                p["t"] = a if p["kind"] in ka else a + min_gap
                moved += 1
    for p in parts:
        p["t"] = int(round(p["t"]))
    return moved


def apply_amplitude(p, spec, A):
    """Legibility: pieces >= px move >= dy px or scale from <= scale (section 2.1)."""
    am = A.get("amplitude_min") or {}
    if p["kind"] in NO_AMP or not am or p["size"] < am.get("px", 60):
        return False
    fr_ = spec.setdefault("from", {})
    dmin, smax = am.get("dy", 24), am.get("scale", 0.7)
    tx = max(abs(fr_.get("dx", 0)), abs(fr_.get("dy", 0)))
    if tx > 0:
        if tx < dmin:
            k = "dy" if abs(fr_.get("dy", 0)) >= abs(fr_.get("dx", 0)) else "dx"
            fr_[k] = math.copysign(dmin, fr_.get(k, 1) or 1)
            return True
        return False
    if "scale" in fr_ or spec.get("p") in ("pop", "grow"):
        s = fr_.get("scale", 0.82)
        if s > smax:
            fr_["scale"] = smax
            return True
        return False
    if spec.get("p") == "fade":
        return False
    return False


# ---------------------------------------------------------------- life loops
def _line_path(p):
    """Polyline (display px, relative to the part centre) through the stroke core of a line PNG, by column."""
    from PIL import Image
    a = np.asarray(Image.open(p["path"]).convert("RGBA"))[:, :, 3].astype(float)
    ph, pw = a.shape
    s = pw / p["w"]
    pts = []
    cols = np.linspace(0, pw - 1, 48).astype(int)
    for x in cols:
        c = a[:, max(0, x - 1):x + 2].max(axis=1)
        m = c.max()
        if m < 60:
            continue
        ys = np.nonzero(c >= 0.7 * m)[0]
        pts.append(((x - pw / 2) / s, (float(ys.mean()) - ph / 2) / s))
    return pts


def _poly_at(pts, u):
    seg = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
    tot = sum(seg) or 1.0
    d = min(max(u, 0.0), 1.0) * tot
    for (a, b), l in zip(zip(pts, pts[1:]), seg):
        if d <= l or l == seg[-1]:
            k = d / l if l else 0
            return a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k
        d -= l
    return pts[-1]


def life_specs(plan, lst):
    out = []
    for s in (lst or []):
        if isinstance(s, str):
            s = {"p": s}
        if s.get("p") not in LIFE:
            raise ValueError(f"life preset {s.get('p')!r}: one of {sorted(LIFE)}")
        out.append(dict(LIFE[s["p"]], **s))
    return out


def _period(plan, s):
    k = PERIODIC.get(s["p"])
    return frames(plan, s[k]) if k and s.get(k) is not None else None


def phase_offsets(plan, loops, min_off=10):
    """Periodic loops never in phase (section 2.6.4): for each loop (in start order) take the smallest start delay
    (< its period) that keeps it >= min_off f (mod period) from every earlier loop whose period is within 10 %; when no
    delay works (too many loops for one period), stretch its period by 12 % and retry. Returns the number of changes."""
    acc, changed = [], 0
    for lp in sorted(loops, key=lambda x: x["t0"]):
        P = lp.get("period")
        if not P:
            continue
        for _ in range(8):
            def ok(t, P=P):
                for q in acc:
                    Q = q["period"]
                    if abs(P - Q) / max(P, Q) >= 0.10:
                        continue
                    d = (t - q["t0"]) % Q
                    if min(d, Q - d) < min_off:
                        return False
                return True
            sh = next((s for s in range(int(P)) if ok(lp["t0"] + s)), None)
            if sh is not None:
                if sh:
                    lp["t0"] += sh
                    changed += 1
                break
            P = round(P * 1.12, 2)
            lp["period"] = P
            k = PERIODIC.get(lp["p"])
            lp["spec"] = dict(lp["spec"], **{k: fs(P)})
            changed += 1
        acc.append(lp)
    return changed


def build_life(plan, s, part, t0, t1, ctx):
    """One loop on one part -> {"keys": [...], "sweep": [...], "pen": [...]} (shot frames)."""
    p, F = s["p"], plan.F
    out = {"keys": [], "sweep": [], "pen": []}
    if t1 - t0 < 4:
        return out
    K = out["keys"]

    def key(t, d, to, ease="linear"):
        if t + d <= t1 - 1:
            K.append({"t": fs(t), "dur": fs(max(d, 1)), "to": to, "ease": ease})
            return True
        return False
    if p == "pulse":
        P = frames(plan, s["period"]); h = max(2, round(P / 2)); t = t0
        while key(t, h, {"scale": s["scale"]}, s["ease"]) and key(t + h, P - h, {"scale": 1.0}, s["ease"]):
            t += P
    elif p == "tick":
        P = frames(plan, s["every"]); t = t0
        while key(t, 2, {"dy": -abs(s["dy"])}, "out") and key(t + 2, 4, {"dy": abs(s["dy"])}, "inout-soft"):
            t += max(P, 7)
    elif p == "roll":
        P = frames(plan, s["every"]); t = t0; a = abs(s["dy"])
        while (key(t, 4, {"dy": -a, "opacity": 0.0}, "in") and key(t + 4, 1, {"dy": 2 * a}, "linear")
               and key(t + 5, 6, {"dy": -a, "opacity": 1.0}, "out")):
            t += max(P, 12)
    elif p == "blink":
        P = frames(plan, s["period"]); h = max(2, round(P / 2)); t = t0
        while key(t + h - 1, 1, {"opacity": 0.0}) and key(t + P - 1, 1, {"opacity": 1.0}):
            t += P
    elif p == "cycle":
        P = frames(plan, s["every"]); t = t0
        while key(t, 1, {"scale": s["scale"]}) and key(t + 1, 4, {"scale": 1.0}, "out"):
            t += max(P, 6)
    elif p == "sway":
        P = frames(plan, s["period"]); h = max(4, round(P / 2)); a = abs(s["rot"]); t = t0
        if key(t, round(h / 2), {"rot": a}, s["ease"]):
            t += round(h / 2); sgn = -1
            while key(t, h, {"rot": 2 * a * sgn}, s["ease"]):
                t += h; sgn = -sgn
    elif p == "creep":
        n = t1 - 1 - t0
        key(t0, n, {"dx": s["dx"] * n, "dy": s["dy"] * n}, "linear")
    elif p == "scroll":
        n = min(t1 - 1 - t0, s["max"] / max(abs(s["rate"]), 1e-6))
        key(t0, n, {"dy": -abs(s["rate"]) * n}, "linear")
    elif p == "scale-creep":
        n = t1 - 1 - t0
        key(t0, n, {"scale": 1 + s["rate"] / 100.0 * n}, "linear")
    elif p == "drain":
        d = frames(plan, s.get("dur"), t1 - 1 - t0)
        out["pen"].append((t0, min(t0 + d, t1 - 1), s.get("ease", "linear")))
    elif p in ("sweep", "shimmer"):
        if p == "sweep":
            P = frames(plan, s["every"]) if s.get("every") else None
            d = frames(plan, s["dur"]); t = t0
            while t + d <= t1 - 1:
                out["sweep"].append({"t": fs(t), "dur": fs(d), "angle": s["angle"], "width": s["width"],
                                     "intensity": s["intensity"], "mode": "glsl"})
                if not P:
                    break
                t += P
        else:
            d, g = frames(plan, s["dur"]), frames(plan, s["gap"])
            for i in range(int(s["n"])):
                if t0 + i * g + d <= t1 - 1:
                    out["sweep"].append({"t": fs(t0 + i * g), "dur": fs(d), "angle": s["angle"], "width": s["width"],
                                         "intensity": s["intensity"], "mode": "glsl"})
    elif p == "travel":
        pts, origin = ctx["path"], ctx["origin"]
        if len(pts) < 2:
            return out
        d, P = frames(plan, s["dur"]), max(frames(plan, s["every"]), frames(plan, s["dur"]) + 2)
        u0 = ctx.get("u0", 1.0)
        t, leg = t0, 0
        step = 2 if F >= 50 else 1
        while t + 8 <= t1 - 1:             # the last leg may run into the cut (motion through the end, no parking)
            fwd = (leg % 2 == 1) if u0 >= 0.5 else (leg % 2 == 0)
            for k in range(0, int(d), step):
                if t + k >= t1 - 1:
                    break
                a, b = k, min(k + step, d, t1 - 1 - t)
                ub = _bez(plan, s["ease"], b / d)
                u = ub if fwd else 1 - ub
                x, y = _poly_at(pts, u)
                key(t + a, b - a, {"x": round(origin[0] + x, 2), "y": round(origin[1] + y, 2)}, "linear")
            t += P
            leg += 1
            if s.get("mode") == "once":
                break
    return out


# ---------------------------------------------------------------- counters
def _flat_items(items, out=None):
    out = [] if out is None else out
    for it in items or []:
        out.append(it)
        if isinstance(it, dict) and it.get("items"):
            _flat_items(it["items"], out)
    return out


def _value_text(L, part):
    if part.get("text"):
        return str(part["text"])
    spec = L.get("ui") or {}
    items = _flat_items(spec.get("items"))
    tail = part["name"].split(".")
    for it in items:
        if not isinstance(it, dict):
            continue
        nm = it.get("name")
        if nm and (nm == part["name"] or part["name"].endswith("." + nm) or nm == ".".join(tail[-2:]) or nm == part["group"]):
            return str(it.get("value", it.get("text", "")))
    if isinstance(part.get("item"), int) and 0 <= part["item"] < len(spec.get("items", [])):
        it = spec["items"][part["item"]]
        return str(it.get("value", it.get("text", "")))
    return None


def counter_layer(plan, L, part, lay, cnt, t_in):
    """A value part -> text layer with "counter" (layerfx "style"), placed over the PNG's ink box."""
    PM = _pm(plan)
    txt = _value_text(L, part)
    m = NUM.match(txt or "")
    if not m:
        return None
    pre, num, suf = m.groups()
    dec = len(num.split(".")[1]) if "." in num else 0
    val = float(num.replace(",", ""))
    font_name = "Inter Bold"
    fnt = PM.ui.font(font_name, 1000)
    a, d = fnt.getmetrics()
    bb = fnt.getbbox(txt)
    k = part["h"] / max((bb[3] - bb[1]) * 1.06, 1)            # PNG ink height -> 1000-unit ink height (+ crop pad)
    size = round((a + d) * k, 2)                                 # AstraCut font_size (ascent + descent = size)
    left = lay["pos"][0] - part["w"] / 2 - bb[0] * k
    cy = lay["pos"][1] + size / 2 - (bb[1] + bb[3]) / 2 * k
    c = {"from": 0, "to": val, "t": fs(t_in + 2), "prefix": pre.strip() and pre or "", "suffix": suf, "decimals": dec,
         "format": "{:,}" if ("," in num or val < 1000) and dec == 0 else ("{:,.%df}" % dec if dec else "{}")}
    c.update({k_: v for k_, v in cnt.items() if k_ not in ("from", "to")})
    c.setdefault("dur", "60f")
    c.setdefault("small", 1.0)            # the value PNG it replaces has one digit size
    out = {"id": lay["id"], "kind": "text", "text": txt, "font": "Inter", "bold": True, "size": size, "color": "#FFFFFF",
           "origin": "left", "pos": [round(left, 2), round(cy, 2)], "rig": lay["rig"], "z": lay["z"],
           "from": lay["from"], "in": dict(lay.get("in", {})), "counter": c}
    col = (L.get("ui") or {}).get("theme")
    if col == "light":
        out["color"] = "#0B0B10"
    if "until" in lay:
        out["until"] = lay["until"]
    return out


# ---------------------------------------------------------------- padded reveal parts
def _core_rows(p):
    """(top, bottom) display px of transparent / glow padding around a bar part's opaque core along y: rows whose
    centre-column alpha is < 50 % of the column maximum (glow, shadow, crop pad). The grow anchor and the cap travel
    use the core: a highlighted bar's PNG carries its glow (~45 px under the baseline on the v2 dash), and anchoring
    the PNG edge put the bar's bottom below the baseline and its cap inside the body at the grow start."""
    if "_core" in p:
        return p["_core"]
    pt = pb = 0.0
    try:
        from PIL import Image
        with Image.open(p["path"]) as im_:
            a_ = np.asarray(im_.convert("RGBA"))[:, :, 3].astype(float)
        H_ = a_.shape[0]
        c0, c1 = int(a_.shape[1] * 0.4), max(int(a_.shape[1] * 0.6), int(a_.shape[1] * 0.4) + 1)
        col = a_[:, c0:c1].max(axis=1)
        if col.max() > 0:
            rows = np.nonzero(col >= 0.5 * col.max())[0]
            k = p["h"] / float(H_)
            pt, pb = float(rows[0]) * k, float(H_ - 1 - rows[-1]) * k
    except (OSError, KeyError, ValueError):
        pass
    p["_core"] = (pt, pb)
    return p["_core"]


# 1 - u(t), u = (1 - t) / (1 - t a): the opacity of a part of core alpha a under a stage fading in linearly (t) that
# keeps its coverage at a (max error <= 0.01, fitted on 21 points)
FADE_FIT = {0.2: [0.57, 0.45, 1.0, 1.0], 0.35: [0.41, 0.3, 0.58, 0.4], 0.5: [0.68, 0.3, 1.0, 1.0],
            0.65: [0.6, 0.2, 0.81, 0.51], 0.8: [0.7, 0.1, 0.9, 0.5], 0.9: [0.71, 0.11, 0.9, 0.1]}


def _fade_curve(a):
    if a < 0.12:
        return "linear"
    return list(FADE_FIT[min(FADE_FIT, key=lambda k: abs(k - a))])


def _alpha_rep(p):
    """Core alpha (0-1) of a part: the 95th percentile over its pixels with alpha > 5 %."""
    if "_arep" in p:
        return p["_arep"]
    v = 1.0
    try:
        from PIL import Image
        with Image.open(p["path"]) as im_:
            a_ = np.asarray(im_.convert("RGBA"))[:, :, 3]
        a_ = a_[a_ > 12]
        if a_.size:
            v = float(np.percentile(a_, 95)) / 255.0
    except (OSError, KeyError, ValueError):
        pass
    p["_arep"] = v
    return v


def _reveal_pad(feather_px):
    """Transparent border (display px) for a revealed part: plan.py's reveal ends on the rect -0.02..1.02 and keeps its
    feather on the clip, so without a border the feather dims the part's own edge pixels until the collapse swap."""
    return float(feather_px) + 2.0


def _cache_dir(plan, render):
    return plan.assets if render else os.path.join(tempfile.gettempdir(), "astracut-assemble", "pad")


def _padded(plan, lid, p, pad_disp, render):
    """Copy of the part PNG with a transparent border of pad_disp display px -> (path, display w, border px)."""
    from PIL import Image
    pw, ph = p["px"]
    s = pw / p["w"]
    m = int(math.ceil(pad_disp * s))
    d = _cache_dir(plan, render)
    os.makedirs(d, exist_ok=True)
    key = hashlib.sha1(f"{os.path.abspath(p['path'])}|{os.path.getmtime(p['path'])}|{m}".encode()).hexdigest()[:10]
    path = os.path.join(d, _safe(f"{lid}.{p['name']}") + f".pad{key}.png")
    if not os.path.exists(path):
        with Image.open(p["path"]) as im:
            canvas = Image.new("RGBA", (pw + 2 * m, ph + 2 * m), (0, 0, 0, 0))
            canvas.paste(im.convert("RGBA"), (m, m))
            canvas.save(path)
    return path, (pw + 2 * m) / s, m / s


# ---------------------------------------------------------------- stage composites
def _disp_box(p, inset=3.0):
    """A part's PNG box in hero display px (centre-relative), inset by the crop pad / anti-aliasing margin."""
    x, y = p["off"]
    hw, hh = max(p["w"] / 2 - inset, 0.5), max(p["h"] / 2 - inset, 0.5)
    return (x - hw, y - hh, x + hw, y + hh)


def _boxes_overlap(a, b):
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def composite(plate, parts, out_path, include_plate=True):
    """plate + parts (in draw order) at their exact pixel offsets -> one RGBA PNG; returns (max sub-px error, notes).
    include_plate=False: the parts alone on a transparent canvas of the plate's size and placement."""
    from PIL import Image
    base = Image.open(plate["path"]).convert("RGBA")
    if not include_plate:
        base = Image.new("RGBA", base.size, (0, 0, 0, 0))
    W0, H0 = base.size
    s = W0 / plate["w0"]
    err = 0.0
    notes = []
    for p in parts:
        im = Image.open(p["path"]).convert("RGBA")
        sp = im.size[0] / p["w0"]
        if abs(sp - s) > 1e-3:
            im = im.resize((max(1, round(p["w0"] * s)), max(1, round(im.size[1] * s / sp))), Image.LANCZOS)
            notes.append(f"{p['name']}: resampled x{s / sp:.3f}")
        x = W0 / 2 + p["off0"][0] * s - im.size[0] / 2
        y = H0 / 2 + p["off0"][1] * s - im.size[1] / 2
        xi, yi = int(round(x)), int(round(y))
        err = max(err, abs(x - xi), abs(y - yi))
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        layer.paste(im, (xi, yi))
        base = Image.alpha_composite(base, layer)
    if out_path:
        base.save(out_path)
    return err, notes, base


# ---------------------------------------------------------------- main expansion
def _hero_window(plan, shot, L):
    F = plan.F
    sd = round((shot["_t1"] - shot["_t0"]) * F)
    h0 = round(frames(plan, L.get("from"), 0.0))
    h1 = round(frames(plan, L["until"])) if "until" in L else sd + round(frames(plan, L.get("tail"), 0.0))
    return h0, h1


def _entrance(plan, L, A):
    """Container entrance: hero "in" (motion -> rig, opacity -> plate fade) or assemble "enter" or the default."""
    PM = _pm(plan)
    if "in" in L:
        spec = L["in"]
        pre = dict(PM.IN.get(spec.get("p", "rise"), {}))
        amt = spec.get("amount", 1.0)
        pre = {k: (v * amt if k in ("dx", "dy") else v) for k, v in pre.items() if not k.startswith("_")}
        pre.update(spec.get("from", {}))
        frm = {}
        for k, v in pre.items():
            if k in ("dx", "dy", "z"):
                frm[k] = v
            elif k == "scale":
                frm["zoom"] = v
            elif k == "rx":
                frm["pitch"] = v
            elif k == "ry":
                frm["yaw"] = v
            elif k == "rot":
                frm["rot"] = v
        fade = frames(plan, spec.get("fade"), frames(plan, spec.get("dur", "30f")) * 0.6) if "opacity" in pre else 0
        return {"from": frm, "t": frames(plan, spec.get("t"), 0.0), "dur": frames(plan, spec.get("dur", "30f")),
                "ease": spec.get("ease", _ez(plan, "enter") if motion_version(plan) >= 4
                                 else PM.IN.get(spec.get("p", "rise"), {}).get("_ease", "out")), "fade": fade,
                "plate_from": pre.get("opacity", 0) if "opacity" in pre else 1.0}
    en = A.get("enter", defaults(plan)["enter"])
    if en is False or en is None:
        return {"from": {}, "t": 0.0, "dur": 0.0, "ease": "out", "fade": _k60(plan, 10), "plate_from": 0.0}
    ease0 = en.get("ease") if isinstance(en, dict) else None
    en = dict(defaults(plan)["enter"], **en)
    if ease0 is None and motion_version(plan) == 4:
        en["ease"] = _ez(plan, "enter")          # v4: the container enters slow-in (panel class), not on "out"
    t = frames(plan, en.get("t"), 0.0)
    return {"from": dict(en.get("from") or {}), "t": t, "dur": frames(plan, en["dur"]),
            "ease": en.get("ease", "out"), "fade": frames(plan, en.get("fade"), _k60(plan, 10)),
            "plate_from": float(en.get("plate_from", 0.5 if t == 0 else 0.0))}


def _rig_setup(plan, shot, L, ctx, ent, hero_pos):
    """Pick the rig the parts hang on; put the container entrance on it. Returns (rig name for layers, rig abs pos)."""
    rigs, s0 = ctx["rigs"], shot["_t0"]
    base = ctx["rig_ref"](shot, L["rig"], ctx["shot_rig"]) if "rig" in L else ctx["shot_rig"]
    F = plan.F
    seg_t, seg_d = s0 + ent["t"] / F, ent["dur"] / F
    moving = bool(ent["from"]) and ent["dur"] > 0
    need = bool(L.get("tilt")) or bool(L.get("rot")) or base is None
    if moving and not need:
        for (a, d, *_r) in rigs[base]["segs"]:
            if not (plan.snap(a + d) <= plan.snap(seg_t) + 1e-6 or plan.snap(a) >= plan.snap(seg_t + seg_d) - 1e-6):
                need = True
                plan.info.append(f"assemble {L['id']}: rig {L.get('rig')} already moves during the entrance; the entrance "
                                 f"goes on a child rig asm-{L['id']}")
                break
    if need:
        local = f"asm-{_safe(L['id'])}"
        key = f"{shot['id']}/{local}"
        spec = {"pos": list(hero_pos), "tilt": list(L.get("tilt", [0, 0])), "rot": L.get("rot", 0)}
        ctx["add_rig"](key, spec, s0)
        rigs[key]["parent"] = base
        target, name, abs_ = key, local, tuple(hero_pos)
    else:
        target, name, abs_ = base, L["rig"] if "rig" in L else "shot", tuple(rigs[base]["abs"])
    if moving:
        rd = ctx["rig_delta"]
        frm = {}
        for k, v in ent["from"].items():
            frm["rot" if k == "rot" else k] = v
        rigs[target]["segs"].append((plan.snap(seg_t), seg_d, {}, plan.ease(ent["ease"]), rd(frm, f"assemble {L['id']}") or None))
    return name, abs_, target


def _group_rigs(plan, shot, L, A, ctx, content, rig_name, rig_key, hero_pos):
    """v4 (spec 2.4): one child rig "asm-<id>/<group>" per part group with >= 2 travelling parts, under the hero's rig.
    Its pos is the group's bbox centre (the pivot), the group's lane entrance (dy) moves onto it on `enter` with an
    auto duration, and it carries `follow` (lag 2f, step 1f) so its parts drag and settle. Parts that start while the
    rig still moves drop their own dy (they ride it); later ones keep it. Returns {part name: (rig name, drop dy)}.
    "group_rigs": false in the assemble spec turns it off."""
    if A.get("group_rigs", True) is False or not rig_key:
        return {}
    F = plan.F
    s0 = shot["_t0"]
    rigs = ctx["rigs"]
    groups = {}
    for p in content:
        fr_ = (p.get("spec") or {}).get("from")
        if p["kind"] in NO_AMP or p.get("count") or not isinstance(fr_, dict) or not fr_.get("dy") or "draw" in p:
            continue
        groups.setdefault(p["group"], []).append(p)
    out = {}
    for g, ps in groups.items():
        if len(ps) < 2 or g in ("plate", "stage"):
            continue
        x0 = min(p["off"][0] - p["w"] / 2 for p in ps)
        x1 = max(p["off"][0] + p["w"] / 2 for p in ps)
        y0 = min(p["off"][1] - p["h"] / 2 for p in ps)
        y1 = max(p["off"][1] + p["h"] / 2 for p in ps)
        dy = min(abs(p["spec"]["from"]["dy"]) for p in ps) * (1 if ps[0]["spec"]["from"]["dy"] > 0 else -1)
        tg = min(p["t"] for p in ps)
        dg = auto_dur(plan, x1 - x0, y1 - y0, {"dy": dy}, text=False, curve="enter")
        local = f"asm-{_safe(L['id'])}/{_safe(g)}"
        key = f"{shot['id']}/{local}"
        if key in rigs:
            continue
        spec = {"pos": [round(hero_pos[0] + (x0 + x1) / 2, 3), round(hero_pos[1] + (y0 + y1) / 2, 3)],
                "label": f"{L.get('label', L['id'])} · {g}"}
        if motion_version(plan) < 5:        # v5: a group moves as one piece, no drag and settle on its parts
            spec["follow"] = dict(GROUP_FOLLOW)
        ctx["add_rig"](key, spec, s0)
        rigs[key]["parent"] = rig_key
        if "follow" in spec:
            rigs[key]["follow"] = dict(GROUP_FOLLOW)
        rigs[key]["label"] = spec["label"]
        rigs[key]["segs"].append((plan.snap(s0 + tg / F), dg / F, {}, plan.ease(_ez(plan, "enter")),
                                  ctx["rig_delta"]({"dy": dy}, f"assemble {L['id']} group {g}")))
        for p in ps:
            out[p["name"]] = (local, p["t"] < tg + dg - _k60(plan, 2))
    if out:
        plan.info.append(f"assemble {shot['id']}.{L['id']}: {len(set(v[0] for v in out.values()))} group rigs "
                         f"(lane entrances on the rigs, parts follow)")
    return out


def expand(plan, shot, L, ctx, render=True):
    """One hero layer with "assemble" -> ordinary layers (plate, parts, counters, travel clones, stage composites)."""
    PM = _pm(plan)
    F = plan.F
    L = copy.deepcopy(L)
    L["_sid"] = shot["id"]
    lid = f"{shot['id']}.{L['id']}"
    v5 = motion_version(plan) >= 5
    A = copy.deepcopy(defaults(plan)) if v5 else dict(DEFAULTS)
    A.update(L["assemble"] if isinstance(L["assemble"], dict) else {})
    A["amplitude_min"] = dict(defaults(plan)["amplitude_min"], **(A.get("amplitude_min") or {})) if A.get("amplitude_min") is not False else {}
    A["min_step"] = float(A["min_step"])
    warn = plan.warn.append
    size = float(L.get("size", 1.0))
    doc = load_parts(plan, L, render)
    parts = build_parts(plan, doc, L, size)
    plate = next(p for p in parts if p["plate"])
    hero_pos = list(L.get("pos", [0, 0]))
    h0, h1 = _hero_window(plan, shot, L)
    hz = float(L.get("z", 0.0))
    ent = _entrance(plan, L, A)
    ent["t"] = max(ent["t"], h0)
    rig_name, rig_abs, rig_key = _rig_setup(plan, shot, L, ctx, ent, hero_pos)
    ca = A.get("content_at", "4f")
    t_content = ent["t"] + (ca * ent["dur"] if isinstance(ca, (int, float)) and ca < 1 else frames(plan, ca, 0.0))
    if ent["dur"] and t_content > ent["t"] + ent["dur"] and not v5:
        warn(f"assemble {lid}: content starts at f{t_content:.0f}, after the container landed (f{ent['t'] + ent['dur']:.0f}): "
             f"children should start +2..+6 f while the container still moves")

    lanes, anchors = assign_lanes(parts, A, warn, lid, v5)
    schedule(plan, A, lanes, warn, lid, t_content)
    content = [p for p in parts if not p["plate"] and "t" in p]
    moved = snap_collisions(content, int(A.get("min_gap", 2)))
    if moved:
        plan.info.append(f"assemble {lid}: collision snap moved {moved} part starts (no two starts 1 f apart)")
    lane_by = {ln["id"]: ln for ln in lanes}

    # ---- per-part entrance specs (kind defaults, overrides, amplitude)
    amp = 0
    for p in content:
        ls = lane_by[p["lane"]]["spec"]
        ks = kind_spec(plan, A, ls, p["kind"], p)
        p["spec"] = ks
        p["dur"] = ks["dur"] if "draw" not in p else p["draw"]["dur"]
        if apply_amplitude(p, ks, A):
            amp += 1
        p["end"] = p["t"] + p["dur"]
    for p in content:
        if p["kind"] == "cap" and p.get("cap_of") is not None:
            p["spec"] = dict(p["cap_of"]["spec"])
    grp_rig = _group_rigs(plan, shot, L, A, ctx, content, rig_name, rig_key, hero_pos) if motion_version(plan) >= 4 else {}
    if amp:
        plan.info.append(f"assemble {lid}: amplitude_min raised {amp} pieces to dy >= {A['amplitude_min'].get('dy', 24)} px / "
                         f"scale <= {A['amplitude_min'].get('scale', 0.7)}")
    small_alone = [p["name"] for p in content if _small(p, A) and len(lane_by[p["lane"]]["members"][p["unit"]]) == 1
                   and p["kind"] not in NO_AMP and not lane_by[p["lane"]]["spec"].get("cluster")]
    if small_alone and not v5:
        warn(f"assemble {lid}: {len(small_alone)} pieces < {A['amplitude_min'].get('px', 60)} px start alone "
             f"({', '.join(small_alone[:6])}): the split metric cannot see them; put them in a cluster group")

    # ---- life loops
    loops = []
    pname = {p["name"]: p for p in content}

    def targets(pat, pool, preset):
        if pat:
            pats = pat if isinstance(pat, list) else [pat]
            return [p for p in pool if any(_match(x, p["name"]) or _match(x, p["group"]) for x in pats)]
        pref = LIFE_TARGET.get(preset)
        if pref is None:
            big = [p for p in pool if p["kind"] not in ("grid", "track")]
            return [max(big, key=lambda p: p["w"] * p["h"])] if big else []
        for k in pref:
            hit = [p for p in pool if p["kind"] == k]
            if hit:
                return hit[:1] if preset not in ("scroll",) else hit
        return []
    life_lists = [(ln["id"], [p for p in content if p["lane"] == ln["id"]], ln["spec"].get("life")) for ln in lanes]
    life_lists.append((None, content, A.get("life")))
    clones = []
    rig_life = []
    for lane_id, pool, lst in life_lists:
        if not lst:
            continue
        ends = [p["end"] for p in pool] or [t_content]
        for s in life_specs(plan, lst):
            pr = s["p"]
            t0 = frames(plan, s["t"]) if "t" in s and not str(s["t"]).startswith("+") else max(ends) + 4 + frames(plan, s.get("t"), 0.0)
            t1 = min(h1, frames(plan, s.get("until"), h1))
            if s.get("on") == "hero":
                rig_life.append((s, t0, t1))
                continue
            if pr == "travel":
                path = targets(s.get("on"), pool, "travel")
                if not path:
                    warn(f"assemble {lid}: life travel finds no line part ({s.get('on')})")
                    continue
                line = path[0]
                tv = targets(s.get("of"), pool, None) if s.get("of") else []
                dots = sorted([p for p in pool if p["kind"] == "dot"], key=lambda p: p.get("xf", p.get("x_frac") or 0))
                src = tv[0] if tv else (dots[-1] if dots else None)
                if src is None:
                    warn(f"assemble {lid}: life travel has no traveller (no dot part; give \"of\")")
                    continue
                pts = [(x + line["off"][0], y + line["off"][1]) for (x, y) in _line_path(line)]
                if len(pts) < 2:
                    warn(f"assemble {lid}: life travel: no stroke found in {line['name']}")
                    continue
                pts = [(x, y) for (x, y) in pts]
                us = [math.hypot(x - src["off"][0], y - src["off"][1]) for (x, y) in pts]
                u0 = us.index(min(us)) / max(len(pts) - 1, 1)
                # path relative to the traveller's own rest position
                rel = [(x - src["off"][0], y - src["off"][1]) for (x, y) in pts]
                clone = dict(src, name=src["name"] + ".travel", kind=src["kind"], t=round(t0), clone_of=src)
                clone["path"] = src["path"]
                lp = {"p": pr, "spec": s, "part": clone, "t0": t0, "t1": t1, "period": _period(plan, s), "lane": lane_id,
                      "ctx": {"path": rel, "origin": None, "u0": u0}}
                loops.append(lp)
                clones.append(clone)
                continue
            for p in targets(s.get("on"), pool, pr):
                loops.append({"p": pr, "spec": s, "part": p, "t0": max(t0, p["end"] + 1), "t1": t1,
                              "period": _period(plan, s), "lane": lane_id})
    shifted = phase_offsets(plan, loops)
    if shifted:
        plan.info.append(f"assemble {lid}: {shifted} life loop starts offset to stay out of phase (>= 10 f)")
    for lp in loops:
        lp["part"].setdefault("life", []).append(lp)

    # ---- counters (value parts of lanes with "count")
    counted = set()
    for ln in lanes:
        cnt = ln["spec"].get("count")
        if cnt:
            for p in content:
                if p["lane"] == ln["id"] and p["kind"] == "value":
                    p["count"] = cnt if isinstance(cnt, dict) else {}
                    counted.add(p["name"])

    # ---- collapse
    collapse = A.get("collapse", "stages")
    settle = frames(plan, A.get("settle", "6f"))
    stages = []
    xfade = int(round(frames(plan, A.get("xfade"), _k60(plan, 24)))) if collapse else 0
    if collapse:
        # live parts (life loops, counters) stay above every stage composite, so a settled part that is drawn after an
        # overlapping live part (the "+9" avatar after a cycling avatar, the line and dots over a sweeping area) must stay
        # live too; collapsed into a stage it would end up under the live part (a draw-order flip at the swap)
        live = [p for p in content if p.get("life") or p["name"] in counted]
        blocked = set()
        for q in sorted(content, key=lambda p: p["order"]):
            if q.get("life") or q["name"] in counted:
                continue
            bq = _disp_box(q)
            if any(q["order"] > p["order"] and _boxes_overlap(bq, _disp_box(p)) for p in live):
                blocked.add(q["name"])
                live.append(q)         # what is drawn over a blocked part must stay live as well
        if blocked:
            plan.info.append(f"assemble {lid}: {len(blocked)} part(s) drawn over live parts stay live (not collapsed): "
                             f"{', '.join(sorted(blocked)[:8])}{' ...' if len(blocked) > 8 else ''}")
        lane_sw = []
        for ln in lanes:
            if ln["spec"].get("collapse") is False:
                continue
            cands = [p for p in content if p["lane"] == ln["id"] and not p.get("life") and p["name"] not in counted
                     and p["name"] not in blocked]
            if not cands:
                continue
            sw = math.ceil(max(p["end"] for p in cands) + settle)
            if A.get("rest", "plate") == "lift":
                sw = max(sw, math.ceil(max(p["end"] for p in cands) + frames(plan, A.get("sink"), _k60(plan, 24)) + 2))
            if sw < h1 - 2:
                lane_sw.append([sw, [ln["id"]], cands])
        lane_sw.sort(key=lambda x: x[0])
        merged = []
        for sw, ids, cands in lane_sw:
            if merged and sw - merged[-1][0] <= 6:      # lanes whose swaps are <= 6 f apart share one stage
                merged[-1][0] = sw
                merged[-1][1] += ids
                merged[-1][2] += cands
            else:
                merged.append([sw, list(ids), list(cands)])
        stages = merged
        if xfade > 0 and len(stages) > 1:
            # crossfade mode: each stage holds only the parts it replaces and stays to the hero end (no stage -> stage
            # handoff: a cumulative stage fading in over the previous one doubled every translucent pixel of the earlier
            # lanes, rgba text and fills, and stepped back at the cut; smoke r2: -13..-19 luma levels on fg2 text at
            # every later swap [M]). A part that must stay above an overlapping part of a later stage moves to that stage,
            # so the stages stacked in time order still reproduce the explode draw order.
            moved = True
            while moved:
                moved = False
                for k in range(len(stages)):
                    for j in range(k + 1, len(stages)):
                        bad = [q for q in stages[k][2] if any(q["order"] > p_["order"] and
                                                               _boxes_overlap(_disp_box(q), _disp_box(p_)) for p_ in stages[j][2])]
                        if bad:
                            stages[k][2] = [q for q in stages[k][2] if q not in bad]
                            stages[j][2] = stages[j][2] + bad
                            moved = True
                stages = [st_ for st_ in stages if st_[2]]
    # composites
    zoff = {p["name"]: p["spec"].get("z", kinds_table(plan).get(p["kind"], {}).get("z", 0.015)) for p in content}
    for c in clones:
        zoff[c["name"]] = zoff.get(c["clone_of"]["name"], 0.02) + 0.002
    rest_lift = A.get("rest", "plate") == "lift"
    # draw order. "rest": "plate" (default): every part rests on the card plane, AstraCut keeps the authored (track) order
    # for equal depths, so the explode draw order is kept and plate + parts == the one-piece card. "lift": parts rest at
    # their kind z and AstraCut sorts by depth, so the tracks follow (kind z, draw order).
    def draw_key(p):
        return (zoff[p["name"]], p["order"]) if rest_lift else (p["order"], zoff[p["name"]])
    # entrance lift ("rest": "plate"): a lifted part is sorted above every part at the plate depth, so a part that a
    # later-drawn part overlaps (nav pill under its icon, image under its tag) enters without lift
    covered = set()
    for p in content:
        b = _disp_box(p)
        for q in content:
            if q is not p and q["order"] > p["order"] and _boxes_overlap(b, _disp_box(q)):
                covered.add(p["name"])
                break
    stage_files = []
    cum = []
    for k, (sw, ids, cands) in enumerate(stages):
        cum = (cum + cands) if xfade <= 0 else list(cands)     # hard swap: cumulative stages (each one cuts the last)
        order = sorted(cum, key=draw_key)
        path = os.path.join(plan.assets, _safe(f"{lid}") + f".stage{k + 1}.png")
        if render:
            os.makedirs(plan.assets, exist_ok=True)
            # crossfade: the stage holds the parts only and the plate stays under it to the hero end. A stage fading in
            # over the plate it contains doubles every translucent plate pixel (glass body, glow halo) until the plate
            # is cut: a whole-card step at the cut (smoke r1: +1-1.5 luma levels frame mean at each swap) [M]
            err, notes, _ = composite(plate, order, path, include_plate=xfade <= 0)
            if err > 0.05:
                warn(f"assemble {lid}: stage {k + 1} composite: part offsets are {err:.2f} px off the pixel grid (rounded)")
            for n in notes:
                plan.info.append(f"assemble {lid}: stage {k + 1}: {n}")
        else:
            path = plate["path"]       # check mode: same geometry, no files written
        stage_files.append(path)
        for p in cands:
            p["swap"] = sw

    # ---- emit
    out = []
    keep = {k: L[k] for k in ("layer", "focus", "blur", "bloom") if k in L}
    hero_out = L.get("out")

    def base_layer(p, ident, path, w):
        X, Y = hero_pos[0] + p["off"][0], hero_pos[1] + p["off"][1]
        lay = {"id": ident, "src": path, "w": round(w, 3), "pos": [round(X, 3), round(Y, 3)], "rig": rig_name,
               "z": round(hz + (zoff.get(p["name"], 0.0) if rest_lift else 0.0), 4)}
        lay.update(copy.deepcopy(keep))
        return lay

    # plate
    pl = base_layer(plate, f"{L['id']}.plate", plate["path"], plate["w"])
    pl["z"] = hz
    pl["from"] = fs(ent["t"])
    if ent["fade"] > 0 and ent["plate_from"] < 1:
        pl["in"] = {"p": "fade", "t": fs(ent["t"]), "dur": fs(ent["fade"]), "fade": fs(ent["fade"]), "ease": "linear"}
        if ent["plate_from"] > 0:
            pl["in"]["from"] = {"opacity": ent["plate_from"]}
    pl["until"] = fs(min(stages[0][0], h1)) if stages and xfade <= 0 else fs(h1)   # hard swap: the stage holds the plate
    pl["piece"] = {"group": "plate", "kind": "plate", "lane": "", "life": False, "src": L["id"], "name": plate["name"]}
    out.append(pl)
    stage_layers = []
    for k, (sw, ids, cands) in enumerate(stages):
        st = base_layer(plate, f"{L['id']}.stage{k + 1}", stage_files[k], plate["w"])
        st["z"] = hz
        st["from"] = fs(sw)
        st["until"] = fs(min(stages[k + 1][0], h1)) if (k + 1 < len(stages) and xfade <= 0) else fs(h1)
        if xfade > 0:
            # crossfade: the composite fades in ABOVE the parts it replaces (AstraCut samples each texture on its own
            # grid, so a part and the same pixels inside the composite differ by up to ~0.3 px of resampling; a hard cut
            # shows that as an edge flicker); the covered layers are cut when it is opaque
            st["in"] = {"p": "fade", "t": fs(sw), "dur": fs(xfade), "fade": fs(xfade), "ease": "linear"}
        st["piece"] = {"group": "stage", "kind": "stage", "lane": "+".join(ids), "life": False, "src": L["id"],
                       "name": f"stage{k + 1}"}
        if hero_out and (k == len(stages) - 1 or xfade > 0):
            st["out"] = copy.deepcopy(hero_out)
        stage_layers.append(st)
    if hero_out and (not stages or xfade > 0):
        pl["out"] = copy.deepcopy(hero_out)

    def emit_part(p):
        ks = p["spec"]
        ident = f"{L['id']}.{_safe(p['name'].split(L['id'] + '.', 1)[-1])}"
        lay = base_layer(p, ident, p["path"], p["w"])
        t = int(p["t"])
        lay["from"] = fs(t)
        lay["until"] = fs(min(p["swap"] + xfade, h1)) if p.get("swap") else fs(h1)
        if p.get("swap") and xfade > 0 and p["swap"] + xfade <= h1:
            a_rep = _alpha_rep(p)
            if a_rep < 0.95:
                # a translucent part (rgba text, fill, glass) under its fading-in stage: coverage stays a_rep when the
                # part's opacity follows u(t) = (1 - t) / (1 - t a_rep) (stage opacity t): ease of 1 - u, bezier fit
                lay.setdefault("keys", []).append({"t": fs(p["swap"]), "dur": fs(xfade), "to": {"opacity": 0.0},
                                                   "ease": _fade_curve(a_rep)})
        if "draw" in p:
            dr = p["draw"]
            fpx = dr.get("feather_px", dr.get("feather", 0.04) * p["w"])
            lay["src"], wpad, _ = _padded(plan, lid, p, _reveal_pad(fpx), render)
            lay["w"] = round(wpad, 3)
            lay["reveal"] = {"t": fs(t), "dur": fs(dr["dur"]), "dir": dr["dir"], "ease": dr["ease"],
                             "feather": round(min(0.5, fpx / wpad), 4)}
        elif "grow" in p or ks.get("p") == "grow":
            gf = (p.get("grow") or {}).get("from", ks.get("from", 0.15) if not isinstance(ks.get("from"), dict) else 0.15)
            if p["kind"] == "cap" and p.get("cap_of") is not None:
                b = p["cap_of"]
                bt, bb = _core_rows(b)     # the cap rides the body's top edge: travel = (1 - from) x the body's core height
                lay["in"] = {"p": "none", "t": fs(t), "from": {"dy": round((1 - gf) * (b["h"] - bt - bb), 2)},
                             "dur": fs(ks["dur"]), "ease": ks.get("ease", "out")}
                if ks.get("spring"):                   # v4: the cap lands with a small spring (bars grow on enter)
                    lay["in"]["spring"] = dict(ks["spring"])
            else:
                lay["grow"] = {"t": fs(t), "from": gf, "dur": fs(ks["dur"]), "ease": ks.get("ease", "out"), "anchor": "bottom"}
                _, bb = _core_rows(p)
                if bb > 0.5:               # anchor on the core's bottom (the baseline), not on the PNG's glow / pad edge
                    lay["grow"]["h"] = round(p["h"] - 2 * bb, 2)
        elif ks.get("p") == "draw":
            fpx = float(ks.get("feather", 0.04)) * p["w"]
            lay["src"], wpad, _ = _padded(plan, lid, p, _reveal_pad(fpx), render)
            lay["w"] = round(wpad, 3)
            lay["reveal"] = {"t": fs(t), "dur": fs(ks["dur"]), "dir": ks.get("dir", "left"), "ease": ks.get("ease", "out"),
                             "feather": round(min(0.5, fpx / wpad), 4)}
        elif ks.get("p") in ("fade",):
            lay["in"] = {"p": "fade", "t": fs(t), "dur": fs(ks["dur"]), "ease": ks.get("ease", "linear")}
        else:
            e = {"p": ks.get("p", "rise"), "t": fs(t), "dur": fs(ks["dur"])}
            if ks.get("spring"):
                e["spring"] = dict(ks["spring"])          # v4: overshoot from the spring macro (plan.py), not a curve
            else:
                e["ease"] = ks.get("ease", "out")
            if ks.get("from"):
                e["from"] = dict(ks["from"])
            if (not rest_lift and zoff.get(p["name"], 0.0) > 0 and ks.get("lift", True) and "spring" not in e
                    and not _overshoots(plan, e["ease"]) and p["name"] not in covered):
                # the kind's z offset is the entrance lift: the part comes in above the card and lands on its plane.
                # Not with an overshooting ease: z would dip below the plate and AstraCut would sort the part behind it.
                e.setdefault("from", {}).setdefault("z", zoff[p["name"]])
            if ks.get("fade") is not None:
                e["fade"] = fs(min(ks["fade"], ks["dur"]))
            lay["in"] = e
        g_ = grp_rig.get(p["name"])
        if g_:                                         # v4: the part rides its group rig (the lane entrance is on it)
            lay["rig"] = g_[0]
            fr_ = (lay.get("in") or {}).get("from")
            if g_[1] and isinstance(fr_, dict) and "dy" in fr_:
                fr_.pop("dy")
        keys, sweeps, pens = [], [], []
        loops_meta = []
        for lp in p.get("life", []):
            ctxl = dict(lp.get("ctx") or {})
            if lp["p"] == "travel":
                ctxl["origin"] = (lay["pos"][0], lay["pos"][1])
            r = build_life(plan, lp["spec"], p, int(round(lp["t0"])), int(lp["t1"]), ctxl)
            keys += r["keys"]
            sweeps += r["sweep"]
            pens += r["pen"]
            loops_meta.append({"p": lp["p"], "t": int(round(lp["t0"])), "period": lp.get("period")})
        if p.get("swap") and rest_lift:
            # "rest": "lift": the part rests above the card; sink it to the plate plane before the swap. On a tilted card a
            # local-z offset also shifts the projection sideways (parallax, ~3-4 px for z 0.015 at 14 deg yaw), which
            # this magnification compensation does not model, so the sink is slow ("sink", default 24f): <= ~0.2 px/f.
            c = plan.zscale(lay["z"]) / plan.zscale(hz)
            dz = hz - lay["z"]
            Xr, Yr = lay["pos"][0] - rig_abs[0], lay["pos"][1] - rig_abs[1]
            if abs(dz) > 1e-9:
                sk = frames(plan, A.get("sink"), _k60(plan, 24))
                k1 = p["swap"] - 2
                k0 = max(math.ceil(p["end"]), k1 - sk)
                keys.append({"t": fs(k0), "dur": fs(max(2, k1 - k0)), "to": {"z": round(dz, 6), "dx": round(Xr * (c - 1), 4),
                             "dy": round(Yr * (c - 1), 4), "scale": round(c, 6)}, "ease": "inout-soft"})
        if keys:
            lay["keys"] = sorted(keys, key=lambda k: nf(k["t"]))
        if sweeps:
            lay["sweep"] = sweeps
        if pens:
            PMr = PM.rect_path
            e, o = 0.0005, 0.02
            c0 = t
            ks_ = []
            if "reveal" in lay:
                rv = lay.pop("reveal")
                ks_.append({"time": 0.0, "path": PMr(-o, -o, -o + e, 1 + o), "curve": plan.ease(rv["ease"])})
                ks_.append({"time": round(nf(rv["dur"]) / F, 6), "path": PMr(-o, -o, 1 + o, 1 + o)})
            for (a, b, ez) in pens:
                k0 = {"time": round((a - c0) / F, 6), "path": PMr(-o, -o, 1 + o, 1 + o)}
                if plan.ease(ez):
                    k0["curve"] = plan.ease(ez)
                ks_ += [k0, {"time": round((b - c0) / F, 6), "path": PMr(-o, -o, -o + e, 1 + o)}]
            lay.setdefault("set", {})["pen_mask"] = {"keys": ks_, "feather": 0.0}
        if hero_out and not p.get("swap"):
            lay["out"] = copy.deepcopy(hero_out)
        lay["piece"] = {"group": p["group"], "kind": p["kind"], "lane": p.get("lane", ""), "life": bool(p.get("life")),
                        "src": L["id"], "name": p["name"]}
        if loops_meta:
            lay["piece"]["loops"] = loops_meta
        if p.get("count"):
            cl = counter_layer(plan, L, p, lay, p["count"], t)
            if cl is not None:
                cl["piece"] = dict(lay["piece"], kind="value", life=True)
                return cl
            warn(f"assemble {lid}: count: no number found for {p['name']} (kept as a png)")
        return lay
    ordered = sorted(content, key=draw_key)
    # track order (ties at the plate depth keep it): plate, [parts of stage 1, stage 1], [parts of stage 2, stage 2], ...,
    # then the parts that stay live. A stage covers exactly the parts it replaces; later lanes stay above it.
    for k, (sw, ids, cands) in enumerate(stages):
        names = {p["name"] for p in cands}
        for p in ordered:
            if p["name"] in names:
                out.append(emit_part(p))
        out.append(stage_layers[k])
    done = {p["name"] for (_, _, cands) in stages for p in cands}
    for p in ordered:
        if p["name"] not in done:
            out.append(emit_part(p))
    for c in clones:
        c2 = dict(c)
        c2.pop("swap", None)
        c2["t"] = int(round(min(lp["t0"] for lp in c["life"])))
        c2["spec"] = {"p": "fade", "dur": 1, "ease": "linear"}
        lay = emit_part(c2)
        lay["piece"]["kind"] = c["kind"]
        out.append(lay)
    for (s, t0, t1) in rig_life:            # scale-creep etc. on the container rig (after the entrance)
        if s["p"] == "scale-creep":
            n = t1 - 1 - t0
            seg_t = shot["_t0"] + t0 / F
            ctx["rigs"][rig_key]["segs"].append((plan.snap(seg_t), n / F, {"zoom": 1 + s["rate"] / 100.0 * n}, None, None))
        else:
            warn(f"assemble {lid}: life {s['p']} with \"on\": \"hero\" is not supported (scale-creep only)")

    # ---- validation and summary
    _validate(plan, A, lid, lanes, content, out, h0, h1, shot, warn)
    plan.info.append(_summary(plan, lid, lanes, content, loops, stages, out, h1))
    for lay in out:
        lay.pop("_sid", None)
    return out


def _validate(plan, A, lid, lanes, content, out, h0, h1, shot, warn):
    F = plan.F
    first = [p for p in content if lanes and next(ln for ln in lanes if ln["id"] == p["lane"])["wave"] == 1]
    starts = sorted({p["t"] for p in first})
    gaps = [(a, b) for a, b in zip(starts, starts[1:]) if b - a > 10 * F / 60]
    v5 = motion_version(plan) >= 5       # v5: rest between waves is wanted (seniorbar B10 checks the waves)
    if gaps and not v5:
        a, b = max(gaps, key=lambda g: g[1] - g[0])
        warn(f"assemble {lid}: no new onset f{a}-f{b} ({b - a} f > 10 f) inside the build")
    if len(lanes) < 3 and len(content) >= 12 and not v5:
        warn(f"assemble {lid}: {len(lanes)} lanes for {len(content)} pieces: a panel build needs >= 3 parallel lanes")
    sig = {}
    for p in content:
        e = p["spec"].get("ease", "out") if "draw" not in p else p["draw"]["ease"]
        sig.setdefault(e, []).append(p["dur"])
    worst = 0
    for e, ds in sig.items():
        for d in ds:
            worst = max(worst, sum(1 for x in ds if abs(x - d) <= 2))
    if content and worst / len(content) > 0.5 and not v5:
        warn(f"assemble {lid}: {100 * worst / len(content):.0f} % of pieces share one ease and duration (+-2 f) "
             f"(<= 50 %; the split proxy's 'same timing' rule FAILs a shot above 70 %): vary the lane / kind eases")
    wave = A.get("second_wave")
    if wave and (h1 - h0) >= 2.5 * F and not v5:
        wt = frames(plan, wave.get("t"), 0.0)
        if not (56 * F / 60 <= wt <= 100 * F / 60):
            warn(f"assemble {lid}: second wave at +{wt:.0f} f (references +56..+100 f into shots >= 2.5 s)")
    # visible layers of this hero per frame
    vis = np.zeros(max(h1, 1) + 1, int)
    for lay in out:
        a = round(frames(plan, lay.get("from"), 0.0))
        b = round(frames(plan, lay.get("until"), h1)) if lay.get("until") is not None else h1
        vis[max(a, 0):max(min(b, h1), 0)] += 1
    if vis.max() > 36:      # INFO: the split proxy's 'layers S peak N' WARN covers the whole shot
        plan.info.append(f"assemble {lid}: {vis.max()} visible layers at f{int(vis.argmax())} (budget <= 36; collapse more "
                         f"lanes, a shorter xfade, or fewer live parts)")
    plan._asm = getattr(plan, "_asm", {})
    plan._asm[lid] = {"vis_peak": int(vis.max()), "vis_mean": float(vis[h0:h1].mean()) if h1 > h0 else 0.0}


def _summary(plan, lid, lanes, content, loops, stages, out, h1):
    lt = ", ".join(f"{ln['id']}@{ln['t0']}({len(ln['units'])})" for ln in lanes)
    ons = proxy(content, h1, plan.F)
    st = ", ".join(f"f{sw}:{'+'.join(ids)}" for sw, ids, _ in stages) or "none"
    a = plan._asm.get(lid, {})
    return (f"assemble {lid}: {len(content)} pieces in {len(lanes)} lanes [{lt}]; {len(loops)} life loops; collapse {st}; "
            f"layers peak {a.get('vis_peak')} / mean {a.get('vis_mean', 0):.1f}; proxy onsets/s {ons['onsets_s']:.1f}, "
            f"concurrency {ons['conc']:.2f}, share>=3 {ons['ge3']:.2f}")


def proxy(content, n, fps=60):
    """Plan proxy of section 2.3 over this hero's pieces: an onset counts when >= 4 f after the previous onset of the
    same group; concurrency = groups in motion per frame (life loops count as motion)."""
    groups = {}
    for p in content:
        groups.setdefault(p["group"], []).append(p)
    conc = np.zeros(max(n, 1))
    ons = 0
    for g, ps in groups.items():
        act = np.zeros(max(n, 1), bool)
        last = -99
        for p in sorted(ps, key=lambda q: q["t"]):
            a, b = int(p["t"]), int(p["t"] + p.get("dur", 10))
            act[max(a, 0):min(b, n)] = True
            if p["t"] - last >= 4:
                ons += 1
            last = p["t"]
            for lp in p.get("life", []):
                act[int(lp["t0"]):int(lp["t1"])] = True
        conc += act
    dur_s = n / fps
    return {"onsets_s": ons / max(dur_s, 1e-6), "conc": float(conc.mean()), "ge3": float((conc >= 3).mean())}


# ---------------------------------------------------------------- life on ordinary layers + the plan.py hook
def expand_life(plan, shot, L):
    """"life": [...] on an ordinary layer -> keys / sweep / pen_mask (loops start after its entrance + 4 f)."""
    L = copy.deepcopy(L)
    lst = L.pop("life")
    if not lst:
        return [L]
    F = plan.F
    h0, h1 = _hero_window(plan, shot, L)
    inn = L.get("in") or {}
    end = frames(plan, inn.get("t"), h0) + frames(plan, inn.get("dur"), 30.0 if inn else 0.0)
    loops = []
    for s in life_specs(plan, lst):
        t0 = frames(plan, s["t"]) if "t" in s and not str(s["t"]).startswith("+") else end + 4 + frames(plan, s.get("t"), 0.0)
        t1 = min(h1, frames(plan, s.get("until"), h1))
        if s["p"] == "travel":
            plan.warn.append(f"{shot['id']}.{L['id']}: life travel needs an assemble chart lane (skipped)")
            continue
        loops.append({"p": s["p"], "spec": s, "t0": t0, "t1": t1, "period": _period(plan, s)})
    prev = getattr(plan, "_life_loops", {}).get(shot["id"], [])
    phase_offsets(plan, prev + loops)
    plan.__dict__.setdefault("_life_loops", {}).setdefault(shot["id"], []).extend(loops)
    keys, sweeps = list(L.get("keys", [])), []
    for lp in loops:
        r = build_life(plan, lp["spec"], {}, int(round(lp["t0"])), int(lp["t1"]), {})
        keys += r["keys"]
        sweeps += r["sweep"]
        if r["pen"]:
            plan.warn.append(f"{shot['id']}.{L['id']}: life drain on a plain layer is not supported (use it inside assemble)")
    if keys:
        L["keys"] = sorted(keys, key=lambda k: nf(k["t"]) if isinstance(k["t"], str) else k["t"] * F)
    if sweeps:
        sw = L.get("sweep")
        L["sweep"] = ([sw] if isinstance(sw, dict) else list(sw or [])) + sweeps
    L.setdefault("piece", {"group": L["id"], "kind": "layer", "lane": "", "life": True, "src": L["id"], "name": L["id"]})
    L["piece"]["life"] = True
    L["piece"]["loops"] = [{"p": lp["p"], "t": int(round(lp["t0"])), "period": lp.get("period")} for lp in loops]
    return [L]


def expand_shot(plan, shot, ctx, render=True):
    """plan.py hook: the shot's layers with every "assemble" hero exploded into parts and every "life" expanded."""
    out = []
    for L0 in shot["layers"]:
        if isinstance(L0, dict) and L0.get("assemble"):
            out += expand(plan, shot, L0, ctx, render)
        elif isinstance(L0, dict) and L0.get("life"):
            out += expand_life(plan, shot, L0)
        else:
            out.append(L0)
    return out
