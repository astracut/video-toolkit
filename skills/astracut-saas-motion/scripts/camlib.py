"""camlib.py: the premium camera ease library, composition helpers and camera checks of plan.py (camera v3).

No AstraCut, numpy only. plan.py imports it (CameraModel, check). Design: gap2/spec/REPORT.md section 1
(floor + bell composition, role menus, variety, desync, exit cap) and 4.1-4.2 (checks C-1..C-16).

Speeds are frame-corner speeds in %W/s (the gap/cam definition): zoom = log scale x 57.3, pan in %W,
roll 1 %W per degree; the corner speed is the fastest frame corner of the per-frame similarity transform.

  LIB[name]     role (enter | mid | exit | lock | floor), family, curve [x1, y1, x2, y2], dur (p10, p90 frames at 60 fps),
                pick (default-duration range), twin (mid curve for an enter curve used off the cut), abs / b (the
                reference group curve and its floor share: abs(u) ~ b*u + (1 - b)*curve(u), section 1.2 / C5)
  RETIRED       old camera eases that stay opt-in (land, land-hard, beat, exit, snap, whip-legacy, in-strong)
  choose(...)   deterministic role-menu scan for "ease": "auto" (section 1.8)
  pick_dur(...) default duration from the library range by a deterministic hash (no two consecutive equal)
  desync(...)   per-group start / end offsets (section 1.6)
  screen_motion(plan)  per-frame corner speed and velocity vector of the composed camera (NaN on cut frames)
  camera_checks(plan, bud)  C-1..C-13, C-16, C-17, C-19 and C-20 (C-14 / C-15 belong to the split / motioncheck tools)
  tempo_series / tempo_metrics / tempo_rows  camera tempo contrast (C-17): bands, still and creep runs, holds,
                mid-shot CLEAR, camera accents (pulses: heights, spread, shapes), one-tempo index; motioncheck camera
                computes the same metrics on a render (TEMPO_GATES are its teaser thresholds)
"""
import math
import os
import zlib

import numpy as np

LOG_W = 57.3          # %W at the frame corner per unit of log magnification (sqrt(16^2 + 9^2) / 2 / 16 = 0.5737)
DEG_W = 1.0           # %W at the frame corner per degree of roll (0.5737 * pi / 180 * 100)
TILT_W = 2.4          # %W per degree of pitch / yaw at focal 50 (eye distance 0.694 * 2W: 1 deg ~ 2.4 %W of pan)

FAMILIES = ("DECAY", "FRONT", "S-MID", "S-LATE", "GLIDE", "ACCEL")


def _e(role, family, curve, dur, pick, twin=None, abs_=None, b=None, use=""):
    return {"role": role, "family": family, "curve": curve, "dur": dur, "pick": pick, "twin": twin,
            "abs": abs_, "b": b, "use": use}


# spec section 1.2 (CSS cubic-bezier, x clamped to [0, 1] by AstraCut). dur = reference p10-p90 in f60 (hit: 10, not 8,
# so that FWHM x dur >= 3 f). abs / b: the absolute reference group fit (gap2/ease out/library_groups.json) and the
# floor share removed by gap2/spec/py/floorfit.py; abs(u) = b*u + (1 - b)*curve(u) within RMSE 0.011.
LIB = {
    "hit":         _e("enter", "DECAY", [0.12, 0.27, 0.27, 1.00], (10, 20), (12, 18), "lead",
                      [0.12, 0.243, 0.272, 0.89], 0.152, "short entry after a momentum cut; quick accent"),
    "settle":      _e("enter", "DECAY", [0.12, 0.46, 0.26, 1.00], (26, 46), (29, 42), "lead",
                      [0.124, 0.391, 0.26, 0.862], 0.187, "arrive at speed and decay into the floor"),
    "lead-in":     _e("enter", "FRONT", [0.32, 0.23, 0.27, 1.00], (10, 50), (18, 35), "lead",
                      [0.319, 0.25, 0.27, 0.849], 0.207, "entry that starts slower than its peak (cut on a calm camera)"),
    "glide-in":    _e("enter", "FRONT", [0.26, 0.10, 0.29, 1.00], (60, 107), (64, 91), "glide",
                      [0.255, 0.127, 0.287, 0.865], 0.190, "long opening reveal"),
    "settle-stop": _e("lock", "DECAY", [0.38, 0.99, 0.97, 1.00], (22, 40), (26, 38), "lead",
                      None, None, "decay into >= 0.5 s rest (the floor ramps to 0 at the same frame)"),
    "lead":        _e("mid", "FRONT", [0.22, 0.0, 0.23, 1.0], (10, 50), (16, 35), None,
                      [0.319, 0.25, 0.27, 0.849], 0.207, "push or pan to a new element; leaving a lock"),
    "glide":       _e("mid", "FRONT", [0.21, 0.0, 0.27, 1.0], (60, 107), (64, 91), None,
                      [0.255, 0.127, 0.287, 0.865], 0.190, "long explanatory push under a build"),
    "travel":      _e("mid", "S-MID", [0.46, 0.0, 0.40, 1.0], (12, 37), (17, 32), None,
                      [0.476, 0.031, 0.35, 0.894], 0.067, "point-to-point move; hop to the next card or word"),
    "travel-long": _e("mid", "S-MID", [0.52, 0.0, 0.34, 1.0], (42, 85), (44, 68), None,
                      [0.531, 0.091, 0.338, 0.913], 0.132, "long travel, tilt between sections"),
    "brake":       _e("mid", "S-LATE", [0.64, 0.0, 0.55, 1.0], (10, 49), (18, 40), None,
                      [0.655, 0.121, 0.552, 0.927], 0.165, "build-up that brakes late on the target"),
    "cruise":      _e("mid", "GLIDE", [0.64, 0.0, 0.83, 1.0], (8, 54), (16, 41), None,
                      [0.619, 0.336, 0.771, 0.825], 0.543, "near-constant follow or scroll (needs a floor >= 0.5x)"),
    "whip":        _e("mid", "S-MID", [0.45, 0.0, 0.56, 1.0], (12, 30), (14, 28), None,
                      [0.459, 0.067, 0.513, 0.872], 0.148, "mid-shot whip hop with whip_blur"),
    "launch":      _e("exit", "ACCEL", [0.84, 0.0, 0.91, 0.71], (20, 30), (20, 30), None,
                      [0.837, 0.179, 0.913, 0.753], 0.214, "accelerate into a cut, capped at 180 %W/s"),
    "creep":       _e("floor", "GLIDE", [0.40, 0.51, 0.46, 0.65], (13, 1000), (13, 57), None,
                      [0.402, 0.506, 0.464, 0.648], 0.0, "the per-shot floor (decelerating drift)"),
    # motion_version 5 (never in the "auto" menus of 3 / 4): tails >= .25 for mid moves, and the two halves of a join that
    # is cut at its fastest frame
    "pan":         _e("mid", "S-MID", [0.36, 0.0, 0.22, 1.0], (45, 80), (45, 80), None, None, None,
                      "pan to the next element, push, panel to card (motion_version 5 default)"),
    "truck":       _e("mid", "S-MID", [0.42, 0.0, 0.2, 1.0], (55, 80), (55, 80), None, None, None,
                      "sideways travel of a quarter frame or more"),
    "speed-out":   _e("exit", "ACCEL", [0.8, 0.0, 1.0, 0.4], (10, 14), (10, 14), None, None, None,
                      "first half of a speed join: accelerates into the cut"),
    "speed-in":    _e("enter", "DECAY", [0.1, 0.9, 0.2, 1.0], (20, 36), (20, 36), "pan", None, None,
                      "second half of a speed join: starts at the peak and settles"),
    "ramp-out":    _e("lock", None, [0.33, 0.66, 0.67, 1.0], (18, 60), (18, 24), None, None, None, "floor down into a lock"),
    "ramp-in":     _e("lock", None, [0.33, 0.0, 0.67, 0.34], (12, 60), (12, 18), None, None, None, "floor up after a lock"),
}
CARRY = {"role": "exit", "family": "GLIDE", "hold": (0.8, 1.0)}   # exit type: the last move's direction held at 0.9x
# retired camera defaults: opt-in only (check warns when one names more than 1 camera move); the family is for the stats
RETIRED = {"land": "DECAY", "land-hard": "DECAY", "beat": "S-MID", "exit": "ACCEL", "snap": "FRONT",
           "whip-legacy": "S-MID", "in-strong": "ACCEL"}
OTHER_FAMILY = {"exit-soft": "ACCEL", "pullback": "FRONT", "inout": "S-MID", "inout-soft": "S-MID", "out": "DECAY",
                "out-soft": "DECAY", "out-std": "DECAY", "in": "ACCEL", "linear": "GLIDE", "overshoot": "DECAY",
                "overshoot-soft": "DECAY", "overshoot-big": "DECAY", "anticipate": "S-MID", "back-inout": "S-MID",
                # motion v4 layer / rig curves (plan.py EASE): asymmetric enters are front-loaded, the S curves mid
                "enter": "FRONT", "enter-quick": "FRONT", "enter-long": "FRONT", "move": "S-MID", "move-long": "S-MID",
                "wind": "S-MID", "release": "FRONT", "leave": "ACCEL", "spring-leg": "S-MID",
                "spring-leg.3": "S-MID", "spring-leg.4": "S-MID", "spring-leg.5": "S-MID", "spring-leg.6": "S-MID",
                "spring-leg.7": "S-MID"}

def _zpct(g):
    """Zoom change of a camera move group as a fraction (its corner amplitude %W back to a magnification)."""
    return math.expm1(g["amps"].get("zoom", 0.0) / LOG_W)


def _zoom_antic(o, later, k60):
    """C-8 antic: o reverses the zoom by <= 4 % over <= 10 f and ends <= 2 f before a larger opposite zoom move."""
    if o.get("zsign", 0) == 0 or _zpct(o) > 0.04 + 1e-9 or (o["f1e"] - o["f0"]) > 10 * k60 + 1e-9:
        return False
    for g in later:
        gap = g["f0"] - o["f1e"]
        if gap > 2 * k60 + 1e-9:
            break
        if g["zsign"] == -o["zsign"] and g["amps"].get("zoom", 0.0) > o["amps"]["zoom"] and gap >= -10 * k60:
            return True
    return False


# 'auto' menus (section 1.8): reference-weight order inside each role. Exit-role presets that do not launch cut on a
# settling camera (brake / travel end at rest on the cut).
MENU = {"enter": ["settle", "hit", "lead-in", "glide-in"],
        "mid": ["lead", "glide", "travel", "travel-long", "brake", "cruise"],
        "exit": ["launch", "brake", "travel"]}
PREF = {("arrive", "enter"): ["settle", "hit", "glide-in", "lead-in"],
        ("enter", "enter"): ["settle", "hit", "glide-in", "lead-in"],
        ("push", "mid"): ["travel", "travel-long", "glide"],
        ("punch", "enter"): ["hit"], ("punch", "mid"): ["travel"],
        ("move", "mid"): ["travel", "brake"],
        ("follow", None): ["cruise"], ("orbit", None): ["glide"], ("dolly_zoom", None): ["glide", "travel"],
        ("whip", "mid"): ["whip"], ("exit", "exit"): ["launch"]}
# duration eligibility of a curve for a given (explicit or nominal) duration, frames at 60 fps
FIT = {"settle": (22, 60), "hit": (8, 21), "lead-in": (10, 60), "glide-in": (55, 140), "lead": (10, 60),
       "glide": (55, 140), "travel": (10, 39), "travel-long": (40, 100), "brake": (10, 60), "cruise": (8, 80),
       "whip": (10, 36), "launch": (16, 40), "settle-stop": (18, 60)}
# per preset: (nominal duration when "dur" is omitted, longest default) in frames at 60 fps
PRESET_DUR = {"arrive": (40, 110), "enter": (40, 110), "push": (36, 100), "punch": (18, 30), "move": (24, 60),
              "whip": (18, 36), "orbit": (72, 140), "dolly_zoom": (60, 120), "exit": (24, 40), "follow": (30, 400)}
TWIN_OF = {"settle": "lead", "hit": "lead", "lead-in": "lead", "glide-in": "glide", "settle-stop": "lead", "speed-in": "pan"}

EXIT_CAP = 180.0      # %W/s, max corner speed over the last CAP_FRAMES frames of a shot (86 % of reference shot ends)
WHIP_CAP = 400.0      # one whip cut per video, with look.whip_blur
CAP_FRAMES = 6
HOT_CUT = 30.0       # %W/s: after a cut this hot, "auto" enters choose only DECAY curves (settle / hit) for C-7
RAMP_OUT, RAMP_IN = 18, 12   # floor ramps into / out of a lock (frames at 60 fps)
BANDS = (4.5, 15, 30, 60, 120)


# ---------------------------------------------------------------- curve maths
def bez(c, u):
    """CSS cubic-bezier progress at time fractions u (array); c None = linear. x solved by bisection (as AstraCut)."""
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


_STATS = {}


def stats(c):
    """v0, v1 (start / end speed in units of the average), pk (peak/avg), pos (peak position), fwhm (share of the move
    where the speed is >= half its peak, around the peak), t50 (time of half the distance). Same method as
    gap2/spec/py/easestats.py (4000 steps; v0/v1 over the first / last 8 steps)."""
    key = tuple(c) if c is not None else None
    if key in _STATS:
        return _STATS[key]
    N = 4000
    u = np.linspace(0, 1, N + 1)
    y = bez(c, u)
    v = np.gradient(y, u)
    ip = int(v.argmax())
    pk = float(v[ip])
    half = v >= pk / 2
    a = ip
    while a > 0 and half[a - 1]:
        a -= 1
    b = ip
    while b < N and half[b + 1]:
        b += 1
    v0 = (y[8] - y[0]) / (u[8] - u[0])
    v1 = (y[-1] - y[-9]) / (u[-1] - u[-9])
    t50 = float(u[min(np.searchsorted(y, 0.5), N)]) if y.max() >= 0.5 else float("nan")
    out = {"v0": float(v0), "v1": float(v1), "pk": pk, "pos": float(u[ip]), "fwhm": (b - a) / N, "t50": t50}
    _STATS[key] = out
    return out


def curve_of(name):
    return LIB[name]["curve"] if name in LIB else None


def family_of(name, curve=None):
    if name in LIB:
        return LIB[name]["family"] or "GLIDE"
    if name in RETIRED:
        return RETIRED[name]
    if name in OTHER_FAMILY:
        return OTHER_FAMILY[name]
    if name == "carry":
        return "GLIDE"
    if curve is None:
        return "GLIDE"
    s = stats(curve)
    if s["v1"] > 0.5 and s["v0"] < 0.5:
        return "ACCEL"
    if s["v0"] > 0.5 and s["v1"] > 0.5:
        return "GLIDE"
    if s["pos"] < 0.12:
        return "DECAY"
    if s["pos"] < 0.33:
        return "FRONT"
    if s["pos"] < 0.55:
        return "S-MID"
    return "S-LATE"


def name_of(curve, ease_table):
    """Library / EASE name of a curve list (or 'custom')."""
    if curve is None:
        return "linear"
    t = [round(float(x), 4) for x in curve]
    for n, e in LIB.items():
        if [round(x, 4) for x in e["curve"]] == t:
            return n
    for n, c in ease_table.items():
        if c is not None and [round(float(x), 4) for x in c] == t:
            return n
    return "custom"


def fits(name, dur):
    lo, hi = FIT.get(name, LIB[name]["dur"] if name in LIB else (1, 10 ** 6))
    return lo <= dur <= hi


def hkey(*parts):
    return zlib.crc32("|".join(str(p) for p in parts).encode("utf-8")) & 0xFFFFFFFF


def pick_dur(name, key, prev=None, used=None, cap=None):
    """Default duration (frames at 60 fps) from the curve's pick range by a deterministic hash of key; never equal to
    prev (the previous camera move), and never a third move of the same preset with that duration (used: {dur: n})."""
    lo, hi = LIB[name]["pick"] if name in LIB else (18, 30)
    if cap:
        hi = max(lo, min(hi, cap))
    cand = list(range(int(lo), int(hi) + 1))
    i = hkey(key) % len(cand)
    for k in range(len(cand)):
        d = cand[(i + 3 * k) % len(cand)] if k < len(cand) // 3 + 1 else cand[(i + k) % len(cand)]
        if d != prev and (used or {}).get(d, 0) < 2:
            return d
    return cand[i]


def scale_dur(d, F):
    """Frames at 60 fps -> frames at the plan rate."""
    return max(1, int(round(d * F / 60.0)))


# ---------------------------------------------------------------- the 'auto' menu scan (section 1.7 / 1.8)
def entropy(labels):
    if not labels:
        return 0.0
    n = len(labels)
    cnt = {}
    for x in labels:
        cnt[x] = cnt.get(x, 0) + 1
    return max(0.0, -sum(c / n * math.log2(c / n) for c in cnt.values()))


def violations(name, role, preset, hist, n_shots, shot_enter_family=None):
    """Variety rules broken by choosing `name` now (hist = camera move groups so far, in time order)."""
    fam = family_of(name)
    v = []
    names = [h["name"] for h in hist] + [name]
    n = len(names)
    if n >= 3 and names.count(name) >= 2 and names.count(name) / n > 0.35:
        v.append("share")
    if len(hist) >= 4 and len({h["family"] for h in hist[-4:]} | {fam}) < 3:
        v.append("families")
    same = [h for h in hist if h["preset"] == preset]
    if same and same[-1]["name"] == name and role != "exit":     # exits: the launch share rules below
        v.append("repeat")
    if hist and hist[-1]["name"] == name:
        v.append("consecutive")
    rf = [h["family"] for h in hist if h["role"] == role] + [fam]
    if len(rf) >= 3 and entropy(rf) < 0.9:
        v.append("role-mono")
    if role == "enter":
        en = [h["family"] for h in hist if h["role"] == "enter"] + [fam]
        if len(en) >= 3 and en.count("DECAY") / len(en) > 0.6 and fam == "DECAY":
            v.append("enter-decay")
    if role == "exit" and name == "launch":
        lim = max(1, int(0.4 * n_shots + 1e-9))
        launches = sum(1 for h in hist if h["name"] == "launch")
        if launches + 1 > lim:
            v.append("launch-share")
        ex = [h["name"] for h in hist if h["role"] == "exit"] + [name]
        if len(ex) >= 3 and ex.count("launch") / len(ex) > 0.6:
            v.append("launch-exits")
        if shot_enter_family == "DECAY":
            br = sum(1 for h in hist if h.get("bracket"))
            if br + 1 > lim:
                v.append("bracket")
    return v


def choose(preset, role, dur, explicit_dur, hist, n_shots, prev_end_speed=None, prev_enter_family=None,
           shot_enter_family=None, cap=None):
    """Deterministic role-menu scan: preset preferences, then the role menu (reference-weight order); the first curve
    that keeps every variety rule wins (else the one with the fewest broken rules). With an explicit duration only
    curves that fit it are candidates; without one the duration follows the chosen curve (pick_dur)."""
    pref = PREF.get((preset, role)) or PREF.get((preset, None)) or []
    menu = list(dict.fromkeys(pref + MENU.get(role, MENU["mid"])))
    if role == "enter" and prev_end_speed is not None and prev_end_speed < 20 and prev_enter_family == "DECAY":
        menu = ["lead-in"] + [m for m in menu if m != "lead-in"]   # 2nd consecutive DECAY after a calm cut
    if role == "enter" and prev_end_speed is not None and prev_end_speed >= HOT_CUT:
        # verify: after a hot cut a FRONT enter (lead-in / glide-in start below their peak) dropped the speed at the cut
        # (180 -> 51 %W/s, C-7 in >= 0.8 x out). Keep the DECAY enters (fewest broken variety rules among them) unless
        # an explicit duration fits none of them.
        hot = [m for m in menu if LIB[m]["role"] == "enter" and LIB[m]["family"] == "DECAY"]
        if hot and (not explicit_dur or any(fits(m, dur) for m in hot)):
            menu = hot
    if explicit_dur:
        cands = [m for m in menu if fits(m, dur)]
    else:
        cands = [m for m in menu if fits(m, dur) or (LIB[m]["pick"][0] <= (cap or 10 ** 6))]
        if pref:      # nominal duration: the preset's own preferences first, the general menu only to keep variety
            cands = [m for m in cands if m in pref and fits(m, dur)] + [m for m in cands if not (m in pref and fits(m, dur))]
    if not cands:
        cands = [m for m in menu] or ["travel"]
    best = None
    for i, m in enumerate(cands):
        v = violations(m, role, preset, hist, n_shots, shot_enter_family)
        if not v:
            return m, []
        if best is None or len(v) < len(best[1]):
            best = (m, v)
    return best


# ---------------------------------------------------------------- desync (section 1.6)
def clampi(x, lo, hi):
    return int(max(lo, min(hi, x)))


def desync_auto(dur, role, groups, shot_idx):
    """Auto per-group timing for a multi-group move. groups: {'zoom'|'pan'|'orient': corner amplitude %W} (the
    significant ones). Returns {group: (start_offset, end_offset, use_twin)} in frames at 60 fps (end < 0 = earlier).
    < 20 f: in sync. 20-80 f: orient ends round(0.12 dur) (4-8) early; one of zoom / pan (zoom on even shots, pan on
    odd shots; the only one when the other is not significant) ends round(0.15 dur) (6-12) late and starts 2 f later
    (front-loaded curves reach t50 early, so a start lag is needed for a 3 f half-way lag); on an enter move that group
    takes the mid twin (it starts at rest, so it cannot start at speed off the cut). Exits keep every end on the cut and
    lag the late group's start by 2-4 f. >= 80 f with zoom and pan: staged (the lead group ends at 62.5 %, the other
    starts at 37.5 %: 25 % overlap of the whole, 40 % of each part)."""
    sig = [g for g in ("zoom", "pan", "orient") if g in groups]
    out = {g: (0, 0, False) for g in sig}
    if dur < 20 or len(sig) < 2:
        return out
    ds_rot = clampi(round(0.12 * dur), 4, 8)
    ds_z = clampi(round(0.15 * dur), 6, 12)
    both = "zoom" in groups and "pan" in groups
    lead_first = "pan" if shot_idx % 2 == 0 else "zoom"
    late = "zoom" if shot_idx % 2 == 0 else "pan"          # zoom late on even shots, pan late on odd shots
    if not both:
        late = "zoom" if "zoom" in groups else "pan" if "pan" in groups else None
    if dur >= 80 and both and role != "exit":
        L = int(round(dur / 1.6))
        out[lead_first] = (0, -(dur - L), False)
        out[late] = (dur - L, 0, role == "enter")
        if "orient" in groups:
            out["orient"] = (0, -(dur - L) - ds_rot, False)
        return out
    if "orient" in groups and role != "exit":
        out["orient"] = (0, -ds_rot, False)
    if late is None:
        return out
    if role == "exit":
        out[late] = (clampi(round(0.1 * dur), 2, 4), 0, False)
    elif role == "enter" and both:
        # the larger of zoom / pan keeps the enter curve (the cut stays hot), the smaller one is the secondary
        late = "zoom" if groups["zoom"] <= groups["pan"] else "pan"
        out[late] = (2, ds_z, True)
    elif role == "enter":
        out[late] = (0, ds_z, False)     # the only mover: same enter curve, stretched (it must start at speed)
    else:
        out[late] = (2, ds_z, False)
    return out


# ---------------------------------------------------------------- screen motion of the composed camera
_GRID = None


def _grid(W, H):
    xs = np.linspace(-0.45 * W, 0.45 * W, 9)
    ys = np.linspace(-0.45 * H, 0.45 * H, 5)
    S = np.array([[x, y, 1.0] for x in xs for y in ys])
    return S


def homog(geo, v, parent_w=None):
    """3x3: z=0 world plane (px) -> homogeneous screen (px from the centre) for camera value v."""
    V = geo.view(v, parent_w=parent_w)
    return geo.plane_h(V, np.zeros(3), np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]), v.get("zoom", 1.0))


def pair_motion(Ha, Hb, W, H, F, S=None):
    """Similarity of the screen between two homographies (frame a -> frame b) fitted on a 9x5 screen grid.
    Returns (zoom %W/s, pan x %W/s, pan y %W/s, roll %W/s, corner %W/s)."""
    S = _grid(W, H) if S is None else S
    try:
        T = Hb @ np.linalg.inv(Ha)
    except np.linalg.LinAlgError:
        return (np.nan,) * 5
    Q = S @ T.T
    ok = Q[:, 2] > 1e-9
    if ok.sum() < 3:
        return (np.nan,) * 5
    q = Q[ok, :2] / Q[ok, 2:3]
    p = S[ok, :2]
    za, zb = p[:, 0] + 1j * p[:, 1], q[:, 0] + 1j * q[:, 1]
    ma, mb = za.mean(), zb.mean()
    A = np.vdot(za - ma, zb - mb) / np.vdot(za - ma, za - ma)
    t = mb - A * ma
    corner = max(abs((A - 1) * (cx + 1j * cy) + t) for cx in (-W / 2, W / 2) for cy in (-H / 2, H / 2))
    k = 100.0 * F / W
    return (math.log(max(abs(A), 1e-9)) * LOG_W * F, t.real * k, t.imag * k, math.degrees(np.angle(A)) * DEG_W * F, corner * k)


def cut_frames(cam):
    return sorted({s["f0"] for s in cam.shots if s["f0"] > 0} | {f for f in getattr(cam, "cut_frames", set()) if f > 0})


def motion_series(cam, geo, W, H, F, f_lo, f_hi, value=None):
    """Pair motion for frames f in [f_lo, f_hi) (pair f-1 -> f), inside one shot. value(f) defaults to cam.value."""
    value = value or cam.value
    S = _grid(W, H)
    Hs = {}
    for f in range(max(f_lo - 1, 0), f_hi):
        Hs[f] = homog(geo, value(f), cam.parent_w(f))
    out = {}
    for f in range(max(f_lo, 1), f_hi):
        out[f] = pair_motion(Hs[f - 1], Hs[f], W, H, F, S)
    return out


def screen_motion(plan):
    """Per global frame f (0 .. end-1): the composed camera's motion from f-1 to f. Arrays: corner, zoom, panx, pany,
    roll (%W/s, gap/cam definition), V (n, 4) = (zoom, panx, pany, roll). NaN on frame 0 and on cut frames. Cached on
    the camera model (recomputed when its keys change)."""
    cam, geo = plan.cam, plan.geo
    end = max([s["f1"] for s in cam.shots] + [0])
    key = (len(cam.keys), cam.baked, end, id(cam))
    c = getattr(cam, "_motion_cache", None)
    if c is not None and c[0] == key:
        return c[1]
    n = end
    V = np.full((n, 4), np.nan)
    C = np.full(n, np.nan)
    cuts = set(cut_frames(cam))
    S = _grid(plan.W, plan.H)
    prevH = None
    for f in range(n):
        v = cam.value(f)
        Hf = homog(geo, v, cam.parent_w(f))
        if f > 0 and f not in cuts and prevH is not None:
            z, x, y, r, cc = pair_motion(prevH, Hf, plan.W, plan.H, plan.F, S)
            V[f] = (z, x, y, r)
            C[f] = cc
        prevH = Hf
    res = {"corner": C, "V": V, "zoom": V[:, 0], "panx": V[:, 1], "pany": V[:, 2], "roll": V[:, 3], "cuts": sorted(cuts),
           "end": end}
    cam._motion_cache = (key, res)
    return res


def jumps_exact(plan, eps=1e-3):
    """Plan-exact velocity discontinuities (C-1): at every move boundary inside a shot (a move's start or end frame,
    a step), the composed camera's one-sided velocities v- (b-eps -> b) and v+ (b -> b+eps) in %W/s (zoom, panx, pany,
    roll); a jump is |v+ - v-| >= 2 %W/s and > 25 % of max(|v-|, |v+|). Cut frames and the first 2 frames out of a
    lock are excluded. Returns [(frame, |dv|, speed)]."""
    cam, geo = plan.cam, plan.geo
    W, H, F = plan.W, plan.H, plan.F
    S = _grid(W, H)
    cuts = set(cut_frames(cam))
    out = []
    for sh in cam.shots:
        skip = set(cuts)
        for (a, b, _) in sh["locks"]:
            skip |= {b, b + 1, b + 2}
        bs = set()
        for m in list(sh.get("moves", ())) + [m for m in cam.raw if m.f1 > sh["f0"] and m.f0 < sh["f1"]]:
            if m.kind != "samp" and abs(m.d) < 1e-12:
                continue
            for b in ((m.f0,) if m.kind == "step" else (m.f0, m.f1)):
                if sh["f0"] < b < sh["f1"] and b not in skip:
                    bs.add(b)
        for b in sorted(bs):
            Hs = [homog(geo, cam.value(b + dt), cam.parent_w(b + dt)) for dt in (-eps, 0.0, eps)]
            vm = np.array(pair_motion(Hs[0], Hs[1], W, H, F / eps, S)[:4])
            vp = np.array(pair_motion(Hs[1], Hs[2], W, H, F / eps, S)[:4])
            dv = float(np.linalg.norm(vp - vm))
            sp = max(float(np.linalg.norm(vm)), float(np.linalg.norm(vp)))
            if dv >= 2.0 and dv > 0.25 * sp:
                out.append((b, dv, sp))
    return out


# ---------------------------------------------------------------- checks (section 1.10 / 4.2)
def _shot_of(cam, f):
    for s in cam.shots:
        if s["f0"] <= f < s["f1"]:
            return s
    return None


def _t50(g):
    """Half-way time (frames) per significant channel group of a move group (plan-exact)."""
    out = {}
    for grp, chs in (("zoom", ("lm", "z")), ("pan", ("x", "y")), ("orient", ("rot", "pitch", "yaw"))):
        if grp not in g["amps"]:
            continue
        best = None
        for ch in chs:
            if ch in g["chans"]:
                f0, f1, nm, curve, d = g["chans"][ch]
                if best is None or abs(d) > abs(best[4]):
                    best = (f0, f1, nm, curve, d)
        if best:
            f0, f1, nm, curve, d = best
            out[grp] = f0 + stats(curve)["t50"] * (f1 - f0) if curve is not None else f0 + 0.5 * (f1 - f0)
    return out


# ---------------------------------------------------------------- camera tempo contrast (C-17, motioncheck camera)
# "One tempo": every camera accent at one height on a camera that never rests (demo v3-r8: eight 51-85 %W/s bumps on
# a 4.5-6 %W/s floor creep, CLEAR 0.95, no hold). References rest (CLEAR <= 0.82, a still run >= 0.67 s in every clip)
# and their accents differ in height (pulse p75/p25 >= 1.63). Calibrated on 18 reference SaaS/UI clips (6-19 s, all
# 4 channels) against demos v1 / v2 / v3-r8: v3/polish/calibrate/REPORT.md sections 3-5. Speeds are frame-corner
# speeds in %W/s after the 0.2 s mean inside a shot (motioncheck camera); tempo_series() puts the composed camera of a
# plan through the same mean, so plan.py check (C-17) and motioncheck camera share tempo_metrics().
TEMPO_STILL = 4.5          # %W/s: below this the camera reads as still (band 0): floors <= 3 %W/s and locks
TEMPO_CREEP = 15.0         # %W/s: 4.5-15 is the creep band
TEMPO_CREEP_RUN = 1.0      # s: a continuous creep this long is a drift plateau (16 of 18 references have none)
TEMPO_HOLD = 0.7           # s: hold = a run without CLEAR this long inside one shot (motioncheck holds)
TEMPO_MID = (1.0, 0.4)     # mid-shot CLEAR: shots >= 1.0 s, frames >= 0.4 s from both cuts
TEMPO_CLEAR = (4.5, 3.0, 3.0)   # CLEAR: zoom >= 4.5 %/s or pan >= 3 %W/s or roll >= 3 deg/s (gap/cam, motioncheck)
PULSE_MIN = 10.0           # %W/s: a pulse (camera accent) is a local max of the per-shot trace >= this
PULSE_PROM = (0.4, 5.0)    # with prominence >= max(0.4 x peak, 5 %W/s); a cut counts as a 0 base
PULSE_MIN_SHOT = 0.15      # s: shorter shots (cut transitions) carry no pulse
SHS_TOL = 1.3              # same height = within x1.3 of the median pulse peak
TEMPO_MIN_PULSES = 4       # the one-tempo index, the peak spread and the shape share need >= 4 pulses
SNAP_PEAK, SNAP_FWHM = 100.0, 0.5    # snap: peak >= 100 %W/s and FWHM <= 0.5 s (references: median 2 per clip)
GLIDE_FWHM = 0.6           # s: a bell at least this wide (half height) is a glide
SHAPES = ("decay-entry", "travel", "accel-exit", "glide", "snap")
# limits: motioncheck camera --gate teaser uses the same numbers; plan.py check C-17 WARNs on them and FAILs only on
# the "one tempo" case (tempo_rows). Reference edge [M] in the comments (18 clips; r8 = demo v3-r8).
TEMPO_GATES = {
    "clear_max": 0.88,         # CLEAR share; refs max 0.82, r8 0.95
    "one_tempo_max": 0.45,     # SHS x mid-shot CLEAR; refs max 0.33 (0.31-0.41 over 27 detector variants), r8 0.61
    "creep_run_max": 0.15,     # time in 4.5-15 %W/s runs >= 1 s; refs max 0.12, r8 0.22
    "pulse_spread_min": 1.5,   # pulse peak p75/p25; refs min 1.63, r8 1.42 (1.28 masked)
    "move_dur_med_max": 1.10,  # median CLEAR run s; refs max 1.07, r8 1.36
    "holds_min": 0.10,         # time in holds >= 0.7 s; refs: only JF_0iN (0.00) below, r8 0.00
    "still_min": 0.25,         # time below 4.5 %W/s; refs p10 0.21 / median 0.38, r8 0.20
    "shape_share_max": 0.70,   # largest pulse-shape class share (SHAPES); report-level, see tempo_rows
}
# per-clip reference medians [M] (18 clips) for the report columns
TEMPO_REF = {"bands": [0.38, 0.17, 0.14, 0.09, 0.05, 0.02], "clear_share": 0.59, "midshot_clear": 0.50,
             "hold_share": 0.33, "still_longest_s": 2.07, "creep_ge1_share": 0.0, "creep_longest_s": 0.48,
             "move_dur_med": 0.59, "pulses_per_10s": 8.2, "pulse_peak_q": [33.0, 64.0, 132.0], "pulse_spread": 3.0,
             "same_height_share": 0.25, "one_tempo": 0.10, "snaps": 2}


def smooth_mean(x, w):
    """Centred moving mean over w samples (h = w // 2 each side, truncated at the ends), NaN ignored; NaN where the
    window holds no finite value (motioncheck _smooth, vectorised)."""
    x = np.asarray(x, float)
    n = len(x)
    if w <= 1 or n == 0:
        return x.copy()
    h = w // 2
    ok = np.isfinite(x)
    cs = np.concatenate([[0.0], np.cumsum(np.where(ok, x, 0.0))])
    cn = np.concatenate([[0], np.cumsum(ok)])
    i = np.arange(n)
    lo, hi = np.clip(i - h, 0, n), np.clip(i + h + 1, 0, n)
    k = cn[hi] - cn[lo]
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(k > 0, (cs[hi] - cs[lo]) / np.maximum(k, 1), np.nan)


def _runs(mask):
    """(start, end inclusive) of the True runs of a bool array."""
    m = np.concatenate([[False], np.asarray(mask, bool), [False]])
    d = np.diff(m.astype(np.int8))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0] - 1))


def _fill_nan(c):
    """float copy of a per-pair trace with NaN pairs interpolated; None when nothing is finite or < 3 pairs."""
    x = np.array(c, float)
    okx = np.isfinite(x)
    if not okx.any() or len(x) < 3:
        return None
    if not okx.all():
        ii = np.arange(len(x))
        x = np.interp(ii, ii[okx], x[okx])
    return x


def _prom_peaks(x):
    """Prominence peaks of a trace padded with 0 at both cuts (a hot cut entry is a peak): local maxima >= PULSE_MIN
    with prominence >= max(PULSE_PROM[0] x peak, PULSE_PROM[1]). Returns [{"k", "peak", "prom"}] (k = sample)."""
    n = len(x)
    xp = np.concatenate([[0.0], x, [0.0]])
    cand = []
    i = 1
    while i <= n:
        if xp[i] > xp[i - 1]:
            j = i
            while j + 1 <= n and xp[j + 1] == xp[i]:
                j += 1
            if xp[j + 1] < xp[i]:
                cand.append((i + j) // 2)
            i = j + 1
        else:
            i += 1
    peaks = []
    for k in cand:
        h = xp[k]
        if h < PULSE_MIN:
            continue
        L = k
        while L - 1 >= 0 and xp[L - 1] <= h:
            L -= 1
        R = k
        while R + 1 < len(xp) and xp[R + 1] <= h:
            R += 1
        prom = h - max(xp[L:k + 1].min(), xp[k:R + 1].min())
        if prom >= max(PULSE_PROM[0] * h, PULSE_PROM[1]):
            peaks.append({"k": k - 1, "peak": float(h), "prom": float(prom)})
    return peaks


def tempo_pulses(c, fps):
    """Camera accents of one shot: prominence peaks of the corner trace c (%W/s per pair, 0.2 s mean). NaN pairs are
    interpolated, the trace is padded with 0 at both cuts (a hot cut entry is a pulse). Returns dicts with k (sample),
    peak, prom, fwhm / rise / fall (s; rise = half-level to peak, fall = peak to half-level, bounded by the neighbour
    pulses), at_cut_in / at_cut_out, from_still and shape (pulse_shape)."""
    x = _fill_nan(c)
    if x is None:
        return []
    n = len(x)
    peaks = _prom_peaks(x)
    w = max(2, int(round(0.25 * fps)))
    edge = max(2, int(0.05 * fps))
    for q, p in enumerate(peaks):
        k, h = p["k"], p["peak"]
        half = 0.5 * h
        lo = peaks[q - 1]["k"] if q > 0 else 0
        hi = peaks[q + 1]["k"] if q + 1 < len(peaks) else n - 1
        a = k
        while a - 1 >= lo and x[a - 1] >= half:
            a -= 1
        fa = a - (x[a] - half) / max(x[a] - x[a - 1], 1e-9) if a - 1 >= lo else a - 0.5
        b = k
        while b + 1 <= hi and x[b + 1] >= half:
            b += 1
        fb = b + (x[b] - half) / max(x[b] - x[b + 1], 1e-9) if b + 1 <= hi else b + 0.5
        p["fwhm"] = float((fb - fa) / fps)
        p["rise"] = float((k - fa) / fps)
        p["fall"] = float((fb - k) / fps)
        p["at_cut_in"] = bool(k <= edge)
        p["at_cut_out"] = bool(k >= n - 1 - edge)
        a0 = int(math.floor(fa))
        pre = x[max(0, a0 - w):max(0, a0)]
        p["from_still"] = bool(len(pre) >= w // 2 and float(np.mean(pre)) < TEMPO_STILL)
        p["shape"] = pulse_shape(p)
    return peaks


def pulse_shape(p):
    """Speed-profile class of one camera accent (SHAPES): snap (>= 100 %W/s, FWHM <= 0.5 s), glide (FWHM >= 0.6 s),
    decay-entry (enters at speed: a cut entry or rise <= 0.5 x fall), accel-exit (into the cut or fall <= 0.5 x rise),
    travel (symmetric bell)."""
    if p["peak"] >= SNAP_PEAK and p["fwhm"] <= SNAP_FWHM:
        return "snap"
    if p["fwhm"] >= GLIDE_FWHM:
        return "glide"
    if p["at_cut_in"] or p["rise"] <= 0.5 * p["fall"]:
        return "decay-entry"
    if p["at_cut_out"] or p["fall"] <= 0.5 * p["rise"]:
        return "accel-exit"
    return "travel"


def tempo_metrics(shots, fps):
    """Camera tempo of a video from per-shot traces. shots: [{"t0", "t1" (s), "t" (time of each pair, s), "corner"
    (%W/s per pair after the 0.2 s mean, NaN = not measured), "clear" (bool per pair)}]. Returns a dict: bands (time
    shares <4.5/4.5-15/15-30/30-60/60-120/>=120), still_share, still_longest_s, creep_ge1_share, creep_longest_s,
    clear_share, midshot_clear, hold_share, move_dur_med (CLEAR runs >= 3 pairs), pulses (list), pulse_peak_q
    (p25/p50/p75), pulse_spread (p75/p25), same_height_share, one_tempo (= same_height_share x midshot_clear), snaps,
    shape_shares, max_shape / max_shape_share. The pulse statistics are None below TEMPO_MIN_PULSES pulses."""
    T = float(sum(s["t1"] - s["t0"] for s in shots))
    vals, clear_v, still, creep, moves, holds, mid, pulses, plateaus = [], [], [], [], [], [], [], [], []
    for si, s in enumerate(shots):
        c = np.asarray(s["corner"], float)
        cl = np.asarray(s["clear"], bool)
        t = np.asarray(s["t"], float)
        if len(c) == 0:
            continue
        ok = np.isfinite(c)
        vals.append(c[ok])
        clear_v.append(cl[ok])
        still += [(b - a + 1) / fps for a, b in _runs(np.nan_to_num(c, nan=99.0) < TEMPO_STILL)]
        c0 = np.nan_to_num(c, nan=0.0)
        for a, b in _runs((c0 >= TEMPO_STILL) & (c0 < TEMPO_CREEP)):
            creep.append((b - a + 1) / fps)
            if creep[-1] >= TEMPO_CREEP_RUN - 1e-9:
                plateaus.append({"shot": s.get("id", si), "t0": float(t[a]), "t1": float(t[b]), "dur": creep[-1],
                                 "speed_med": float(np.median(c0[a:b + 1]))})
        moves += [(b - a + 1) / fps for a, b in _runs(cl) if b - a + 1 >= 3]
        holds += [(b - a + 1) / fps for a, b in _runs(~cl) if (b - a + 1) / fps >= TEMPO_HOLD - 1e-9]
        dur = s["t1"] - s["t0"]
        if dur >= TEMPO_MID[0]:
            mid += list(cl[(t >= s["t0"] + TEMPO_MID[1]) & (t <= s["t1"] - TEMPO_MID[1])])
        if dur >= PULSE_MIN_SHOT:
            for p in tempo_pulses(c, fps):
                p["t"] = float(t[p["k"]])
                pulses.append(p)
    cv = np.concatenate(vals) if vals else np.zeros(0)
    edges = [0.0] + list(BANDS) + [np.inf]
    bands = [float(((cv >= lo) & (cv < hi)).mean()) if len(cv) else 0.0 for lo, hi in zip(edges[:-1], edges[1:])]
    Tn = max(T, 1e-9)
    m = {"time_s": T, "bands": bands, "still_share": bands[0],
         "still_longest_s": float(max(still, default=0.0)), "creep_longest_s": float(max(creep, default=0.0)),
         "creep_ge1_share": float(sum(r for r in creep if r >= TEMPO_CREEP_RUN - 1e-9) / Tn), "creep_runs": plateaus,
         "clear_share": float(np.concatenate(clear_v).mean()) if len(cv) else 0.0,
         "midshot_clear": float(np.mean(mid)) if mid else None,
         "hold_share": float(sum(holds) / Tn), "n_holds": len(holds),
         "n_moves": len(moves), "move_dur_med": float(np.median(moves)) if moves else 0.0,
         "n_pulses": len(pulses), "pulses_per_10s": 10.0 * len(pulses) / Tn,
         "pulses": [{k: p[k] for k in ("t", "peak", "fwhm", "rise", "fall", "shape", "at_cut_in", "at_cut_out", "from_still")}
                    for p in pulses]}
    ph = np.array([p["peak"] for p in pulses], float)
    m["snaps"] = int(sum(1 for p in pulses if p["shape"] == "snap"))
    m["shape_shares"] = {k: (sum(1 for p in pulses if p["shape"] == k) / len(pulses) if pulses else 0.0) for k in SHAPES}
    enough = len(pulses) >= TEMPO_MIN_PULSES
    if len(ph):
        med = float(np.median(ph))
        m["pulse_peak_q"] = [float(np.quantile(ph, q)) for q in (0.25, 0.5, 0.75)]
        m["accent_ratio"] = float(ph.max() / med)
    else:
        med = None
        m["pulse_peak_q"] = None
        m["accent_ratio"] = None
    m["pulse_spread"] = float(np.quantile(ph, 0.75) / np.quantile(ph, 0.25)) if enough else None
    m["same_height_share"] = float(np.mean((ph >= med / SHS_TOL) & (ph <= med * SHS_TOL))) if enough else None
    m["one_tempo"] = (m["same_height_share"] * m["midshot_clear"]) if enough and m["midshot_clear"] is not None else None
    top = max(SHAPES, key=lambda k: m["shape_shares"][k]) if pulses else None
    m["max_shape"] = top
    m["max_shape_share"] = m["shape_shares"][top] if enough else None
    return m


def tempo_series(plan):
    """Per shot of the composed camera, the traces tempo_metrics() reads: corner %W/s and the CLEAR flag per frame pair
    (f-1 -> f, f0 < f < f1), after the 0.2 s mean inside the shot as motioncheck camera measures a render. Plan-exact
    camera only: screen-locked plates and layer parallax are the motion budget's business."""
    sm = screen_motion(plan)
    F = plan.F
    w = max(3, int(round(0.2 * F)))
    out = []
    for sh in plan.cam.shots:
        f0, f1 = sh["f0"], sh["f1"]
        idx = np.arange(f0 + 1, min(f1, sm["end"]))
        if len(idx) == 0:
            continue
        c = smooth_mean(sm["corner"][idx], w)
        z = smooth_mean(sm["zoom"][idx] / LOG_W * 100.0, w)       # %/s (log zoom x 100)
        px, py = smooth_mean(sm["panx"][idx], w), smooth_mean(sm["pany"][idx], w)
        r = smooth_mean(sm["roll"][idx] / DEG_W, w)                # deg/s
        with np.errstate(invalid="ignore"):
            clear = (np.isfinite(c) & ((np.abs(z) >= TEMPO_CLEAR[0]) | (np.hypot(px, py) >= TEMPO_CLEAR[1])
                                       | (np.abs(r) >= TEMPO_CLEAR[2])))
        out.append({"id": sh["id"], "f0": f0, "f1": f1, "t0": f0 / F, "t1": f1 / F, "t": idx / F, "corner": c, "clear": clear})
    return out


TEMPO_VIDEO = (2, 6.0)     # video-level tempo rules need >= 2 shots and >= 6 s (the calibrated clips run 6-19 s)


def tempo_rows(m, n_shots, F=60):
    """C-17 from tempo_metrics() of the composed camera -> (rows, warns, fails, status). Video-level shares are judged
    when the plan is teaser-like (TEMPO_VIDEO); creep plateaus are judged at any length (a template's plateau is the
    chain's plateau). FAIL only for the clear one-tempo case the calibration supports: one-tempo index > 0.45 on a
    camera without holds (hold share < 0.10), as demo v3-r8 (0.61, holds 0.00). Everything else WARNs."""
    G = TEMPO_GATES
    video = n_shots >= TEMPO_VIDEO[0] and m["time_s"] >= TEMPO_VIDEO[1] - 1e-9
    rows, warns, fails, st = [], [], [], {}
    fmt = lambda v, nd=2: "-" if v is None else f"{v:.{nd}f}"     # noqa: E731
    vid = lambda bad: ("WARN" if bad else "ok") if video else "n/a"   # noqa: E731
    n, q = m["n_pulses"], m["pulse_peak_q"]
    qs = "/".join(f"{x:.0f}" for x in q) if q else "-"
    # one-tempo index
    tmi, holds, mid = m["one_tempo"], m["hold_share"], m["midshot_clear"]
    bad_t = tmi is not None and tmi > G["one_tempo_max"]
    fail_t = video and bad_t and holds < G["holds_min"]
    st["one_tempo"] = "FAIL" if fail_t else ("n/a" if tmi is None else vid(bad_t))
    if video and bad_t:
        med = q[1]
        k = int(round(m["same_height_share"] * n))
        txt = (f"cam one tempo: index {tmi:.2f} > {G['one_tempo_max']} ({k} of {n} camera accents within x{SHS_TOL} of "
               f"{med:.0f} %W/s, mid-shot CLEAR {mid:.2f}")
        if fail_t:
            fails.append(txt + f") on a camera without holds (holds >= {TEMPO_HOLD} s {holds:.2f} < {G['holds_min']:.2f}) (C-17; refs <= 0.33, "
                         f"demo v3-r8 0.61): rest in 0.7-1.5 s holds (lock, settle-stop, floor <= 2 %W/s), break them with 1-2 "
                         f"short snaps of 150-250 %W/s, drop the other accents to 20-40")
        else:
            warns.append(txt + f") (C-17; refs <= 0.33; the render gate motioncheck camera FAILs it): one or two snaps of "
                         f"150-250 %W/s from a hold, other accents at 20-40, more holds")
    rows.append(("C-17", "tempo: one-tempo index", f"{fmt(tmi)} = {fmt(m['same_height_share'])} x {fmt(mid)} ({n} accents)",
                 f"<= {G['one_tempo_max']:.2f} (refs 0.10)", st["one_tempo"]))
    # creep plateaus (any length)
    cr = m["creep_ge1_share"]
    bad_c = cr > G["creep_run_max"]
    st["creep"] = "WARN" if bad_c else "ok"
    if bad_c:
        where = ", ".join(f"{p['shot']} f{int(round(p['t0'] * F))}-f{int(round(p['t1'] * F))} {p['dur']:.2f}s ~{p['speed_med']:.0f}"
                          for p in m["creep_runs"][:4])
        warns.append(f"cam creep plateau: {cr:.2f} of the time in 4.5-15 %W/s runs >= {TEMPO_CREEP_RUN:.0f} s ({where} %W/s) "
                     f"(> {G['creep_run_max']:.2f}, C-17; 16 of 18 refs have none): a floor <= 3 %W/s reads as still (<= 2 for a "
                     f"motioncheck hold), or make the drift a short move that ends in a still")
    rows.append(("C-17", "tempo: creep runs >= 1 s (4.5-15)", f"{cr:.2f} of the time (longest {m['creep_longest_s']:.2f} s)",
                 f"<= {G['creep_run_max']:.2f} (refs 0)", st["creep"]))
    # rest: still band, CLEAR, holds
    still, b1, clear = m["still_share"], m["bands"][1], m["clear_share"]
    bad_r = clear > G["clear_max"] or holds < G["holds_min"]
    bad_s = still < G["still_min"] and b1 > still
    st["rest"] = vid(bad_r)
    st["still"] = vid(bad_s)
    if video and bad_r:
        parts = ([f"CLEAR {clear:.2f} > {G['clear_max']:.2f}"] if clear > G["clear_max"] else []) + \
                ([f"holds >= {TEMPO_HOLD} s {holds:.2f} < {G['holds_min']:.2f}"] if holds < G["holds_min"] else [])
        warns.append(f"cam never rests: {', '.join(parts)} (C-17; refs CLEAR <= 0.82, holds median 0.33): 3-4 holds of 0.7-1.5 s "
                     f"under builds and reads (lock, settle-stop, or a floor <= 2 %W/s)")
    if video and bad_s:
        warns.append(f"cam creeps instead of resting: {still:.2f} of the time below 4.5 %W/s, {b1:.2f} at 4.5-15 (C-17; refs median "
                     f"0.38 / 0.17): lower the floors (<= 3 %W/s reads as still) and let moves end in stills")
    rows.append(("C-17", "tempo: still <4.5 / creep 4.5-15", f"{still:.2f} / {b1:.2f} (refs 0.38 / 0.17)",
                 f"still >= {G['still_min']:.2f} or > creep", st["still"]))
    rows.append(("C-17", "tempo: CLEAR / holds >= 0.7 s", f"{clear:.2f} / {holds:.2f} (refs 0.59 / 0.33)",
                 f"<= {G['clear_max']:.2f} / >= {G['holds_min']:.2f}", st["rest"]))
    # accent heights and shapes
    sp, ms = m["pulse_spread"], m["max_shape_share"]
    bad_p = sp is not None and sp < G["pulse_spread_min"]
    bad_m = ms is not None and ms > G["shape_share_max"]
    st["accents"] = "n/a" if sp is None else vid(bad_p or bad_m)
    if video and bad_p:
        warns.append(f"cam accents one height: peaks p25/p50/p75 {qs} %W/s, p75/p25 {sp:.2f} < {G['pulse_spread_min']:.1f} (C-17; refs "
                     f"median 3.0 at 33/64/132): make 1-2 accents snaps (150-250 %W/s, FWHM <= 0.3 s) launched from a hold, keep others at 20-40")
    if video and bad_m:
        warns.append(f"cam one accent shape: {ms:.2f} of {n} accents are {m['max_shape']} (> {G['shape_share_max']:.2f}, C-17; refs max 0.60): "
                     f"mix decay entries, travels, a glide and a snap")
    rows.append(("C-17", "tempo: accent spread / top shape", f"{fmt(sp)} ({qs}) / {fmt(ms)} {m['max_shape'] or '-'}",
                 f">= {G['pulse_spread_min']:.1f} / <= {G['shape_share_max']:.2f}", st["accents"]))
    # move durations
    mv = m["move_dur_med"]
    bad_v = m["n_moves"] > 0 and mv > G["move_dur_med_max"]
    st["moves"] = vid(bad_v)
    if video and bad_v:
        warns.append(f"cam long carriers: median CLEAR run {mv:.2f} s > {G['move_dur_med_max']:.2f} (C-17; refs median 0.59): end moves "
                     f"in stills instead of decaying into a creep; mix 0.2-0.4 s snaps, 0.5-0.8 s travels and one >= 1 s glide")
    rows.append(("C-17", "tempo: median move (CLEAR run)", f"{mv:.2f} s ({m['n_moves']} runs)", f"<= {G['move_dur_med_max']:.2f} s (refs 0.59)",
                 st["moves"]))
    return rows, warns, fails, st


# ---------------------------------------------------------------- accent envelopes (C-18, motioncheck camera)
# "Same ease": demo v3-r9 had distinct heights but its two hero snaps (S3 KPI push, S4 punch) were both 'lead': a 2-4 f
# attack and a 10-13 f decay (asymmetry 0.17-0.24), one gesture at two sizes. The 0.2 s mean of C-17 / motioncheck turns
# an 18 f snap into a bell ('ease-in-out'), so C-18 reads the RAW per-frame corner speed (no mean): attack = frames from
# 10 % of the peak up to the peak, decay = peak down to 10 %, asymmetry = attack / (attack + decay). The pure library
# curves give (any duration; v3/polish/r10-tool/curve_env.py): settle / settle-stop 0.00, hit 0.07, lead / glide 0.21,
# glide-in 0.27, lead-in 0.31, travel 0.43, whip 0.51, brake 0.59, cruise 0.79, launch 0.95.
ENV_LEVEL = 0.10                  # attack / decay are measured between 10 % of the peak and the peak
ENV_FRONT, ENV_BACK = 0.30, 0.70  # asymmetry < 0.30 front-loaded, 0.30-0.70 symmetric, > 0.70 back-loaded
ENV_HERO_MIN = 30.0               # %W/s: the two hero accents (rule 1) peak at least this high
ENV_DRIVE = (60.0, 3)             # rule 2: one ease name drives >= 3 accents above 60 %W/s
ENV_FRONT_SHARE = (30.0, 0.70, 4)  # rule 3: >= 70 % of the accents above 30 %W/s front-loaded (judged from 4 accents)
ENV_SHORT_S = 0.6                 # motioncheck camera classifies the short accents only (attack + decay < 0.6 s)
ENV_LABEL = {"front": "front-loaded", "sym": "symmetric", "back": "back-loaded"}
ENV_ALT = {"front": "'brake' (asymmetry 0.59, attack ~ decay, peak late) or 'travel' (0.43) for a mid-shot push",
           "sym": "'lead' (0.21) or 'hit' (0.07) for the one hot accent, or 'cruise' (0.79) for a late build",
           "back": "'lead' (0.21) or 'travel' (0.43)"}


def env_family(asym):
    """Envelope family of an asymmetry attack / (attack + decay): front | sym | back."""
    return "front" if asym < ENV_FRONT else ("back" if asym > ENV_BACK else "sym")


def envelope_accents(c, fps, median3=False):
    """Raw envelopes of the accents of one shot. c: per-pair corner speed %W/s WITHOUT the 0.2 s mean (NaN pairs are
    interpolated); median3: a 3-pair median first (measured renders: single-pair estimator noise). Accents are the
    tempo_pulses prominence peaks (>= PULSE_MIN, the cuts count as a 0 base). Per accent: k (sample of the peak), peak,
    a / b (first / last sample >= 10 % of the peak, bounded by the valleys to the neighbouring accents), attack = k - a
    and decay = b - k (samples = frames), asym = attack / (attack + decay), family (env_family), dur (s), cut_in (the
    peak within 0.05 s of the shot start or the attack still >= 10 % there: an entry at speed), cut_out (the same at
    the shot end), mid (neither), ride_in / ride_out (bounded by a neighbouring accent above 10 %)."""
    x = _fill_nan(c)
    if x is None:
        return []
    if median3:
        m = x.copy()
        m[1:-1] = np.median(np.stack([x[:-2], x[1:-1], x[2:]]), axis=0)
        x = m
    n = len(x)
    peaks = _prom_peaks(x)
    edge = max(2, int(0.05 * fps))
    out = []
    for q, p in enumerate(peaks):
        k, h = p["k"], p["peak"]
        lv = ENV_LEVEL * h
        lo = peaks[q - 1]["k"] + int(np.argmin(x[peaks[q - 1]["k"]:k + 1])) if q > 0 else 0
        hi = k + int(np.argmin(x[k:peaks[q + 1]["k"] + 1])) if q + 1 < len(peaks) else n - 1
        a = k
        while a - 1 >= lo and x[a - 1] >= lv:
            a -= 1
        b = k
        while b + 1 <= hi and x[b + 1] >= lv:
            b += 1
        att, dec = k - a, b - k
        asym = att / (att + dec) if att + dec > 0 else 0.5
        cut_in = bool(k <= edge or (a == 0 and x[0] >= lv))
        cut_out = bool(k >= n - 1 - edge or (b == n - 1 and x[n - 1] >= lv))
        out.append({"k": int(k), "peak": float(h), "a": int(a), "b": int(b), "attack": int(att), "decay": int(dec),
                    "asym": float(asym), "family": env_family(asym), "dur": float((att + dec) / fps),
                    "cut_in": cut_in, "cut_out": cut_out, "mid": not (cut_in or cut_out),
                    "ride_in": bool(a == lo and lo > 0), "ride_out": bool(b == hi and hi < n - 1)})
    return out


def plan_envelopes(plan, sm=None):
    """C-18 accents of the composed camera: envelope_accents() per shot on the raw per-frame corner speed, each named
    by the camera moves (non-floor groups) whose window holds the peak frame, largest amplitude first ('floor' when
    none). Adds shot, f (peak frame), fa / fb (10 % frames), eases, presets, ease, preset."""
    sm = sm or screen_motion(plan)
    C, F = sm["corner"], plan.F
    groups = [g for g in getattr(plan.cam, "groups", []) if g["preset"] != "floor"]
    acc = []
    for sh in plan.cam.shots:
        idx = np.arange(sh["f0"] + 1, min(sh["f1"], sm["end"]))
        if len(idx) < 3:
            continue
        for e in envelope_accents(C[idx], F):
            f = int(idx[e["k"]])
            gs = sorted([g for g in groups if g["shot"] == sh["id"] and g["f0"] <= f <= max(g["f1e"], g["f1"])],
                        key=lambda g: -max(list(g["amps"].values()) + [0.0]))
            e.update(shot=sh["id"], f=f, fa=int(idx[e["a"]]), fb=int(idx[e["b"]]), eases=[g["name"] for g in gs],
                     presets=[g["preset"] for g in gs], ease=gs[0]["name"] if gs else "floor",
                     preset=gs[0]["preset"] if gs else "floor")
            acc.append(e)
    return acc


def envelope_rows(acc, ease_names=True):
    """C-18 rules on envelope accents -> (rows, warns, status). Rule 1: the two highest mid-shot accents (>= ENV_HERO_MIN,
    a mid-shot whip excluded; cut entries / exits are not mid-shot, so the whip cut is out) share one envelope family
    and (plan) one ease name. Rule 2 (plan): one ease name drives >= 3 accents above 60 %W/s. Rule 3: >= 70 % of the
    accents above 30 %W/s are front-loaded (from 4 such accents). WARN only. ease_names False (a render): rule 1 by
    family alone and only for a front- / back-loaded pair (3 of 18 calibrate clips pair two symmetric whip flicks of
    5-17 f; r10-tool refcam), rule 2 not judged."""
    rows, warns, st = [], [], {}

    def nm(e):
        return f"{e.get('shot', '#?')} {e.get('preset', 'accent')} f{e['f']}" if "f" in e else f"{e.get('where', 'accent')}"

    def env(e):
        return f"{e['peak']:.0f} %W/s, attack {e['attack']} / decay {e['decay']} f, {e['asym']:.2f}"

    mid = [e for e in acc if e["mid"] and e.get("preset") != "whip" and e.get("ease") != "whip"]
    hero = sorted([e for e in mid if e["peak"] >= ENV_HERO_MIN], key=lambda e: -e["peak"])[:2]
    if len(hero) < 2:
        st["hero"] = "n/a"
        val = f"{len(hero)} mid-shot accent(s) >= {ENV_HERO_MIN:.0f}"
    else:
        h0, h1 = hero
        same_f = h0["family"] == h1["family"]
        same_e = (h0.get("ease") == h1.get("ease")) if ease_names else h0["family"] != "sym"
        bad = same_f and same_e
        st["hero"] = "WARN" if bad else "ok"
        en = (lambda e: f" '{e.get('ease')}'") if ease_names else (lambda e: "")
        val = (f"{h0['peak']:.0f} {h0['family']}{en(h0)} / {h1['peak']:.0f} {h1['family']}{en(h1)}")
        if bad:
            what = (f"both {ENV_LABEL[h0['family']]}" + (f" '{h0.get('ease')}'" if ease_names else ""))
            warns.append(f"cam hero accents one envelope: {nm(h0)} ({env(h0)}) and {nm(h1)} ({env(h1)}) are {what} (C-18): "
                         f"the same gesture at two sizes reads as one ease; give {nm(h1)} its own envelope - "
                         f"{ENV_ALT[h0['family']]}; keep 'lead' / 'hit' for the one hot accent")
    rows.append(("C-18", "envelope: two hero accents", val, "differ in family" + (" or ease" if ease_names else " (front / back pair)"), st["hero"]))
    if ease_names:
        big = [e for e in acc if e["peak"] >= ENV_DRIVE[0] and e.get("ease") not in (None, "floor")]
        cnt = {}
        for e in big:
            cnt[e["ease"]] = cnt.get(e["ease"], 0) + 1
        top = max(cnt, key=lambda k: (cnt[k], k)) if cnt else None
        n2 = cnt.get(top, 0)
        bad2 = n2 >= ENV_DRIVE[1]
        st["drive"] = "WARN" if bad2 else "ok"
        if bad2:
            where = ", ".join(nm(e) + f" {e['peak']:.0f}" for e in big if e["ease"] == top)
            warns.append(f"cam one ease drives the accents: '{top}' makes {n2} of the {len(big)} accents above {ENV_DRIVE[0]:.0f} %W/s "
                         f"({where}) (>= {ENV_DRIVE[1]}, C-18): vary the envelope, not only the size - "
                         f"{ENV_ALT[env_family(LIB_ASYM.get(top, 0.2))]}")
        rows.append(("C-18", f"envelope: one ease >= {ENV_DRIVE[1]} accents > {ENV_DRIVE[0]:.0f}",
                     f"{n2} '{top}' of {len(big)}" if top else "0", f"< {ENV_DRIVE[1]}", st["drive"]))
    fs = [e for e in acc if e["peak"] >= ENV_FRONT_SHARE[0]]
    nf = sum(1 for e in fs if e["family"] == "front")
    share = nf / len(fs) if fs else None
    bad3 = len(fs) >= ENV_FRONT_SHARE[2] and share >= ENV_FRONT_SHARE[1] - 1e-9
    st["front"] = ("WARN" if bad3 else "ok") if len(fs) >= ENV_FRONT_SHARE[2] else "n/a"
    if bad3:
        warns.append(f"cam front-loaded accents: {nf} of {len(fs)} accents above {ENV_FRONT_SHARE[0]:.0f} %W/s attack in a few frames and "
                     f"decay long ({share:.2f} >= {ENV_FRONT_SHARE[1]:.2f}, C-18): make 1-2 mid-shot moves symmetric ('travel', "
                     f"'brake') or build into a cut ('launch'); keep 'lead' / 'hit' for hot entries")
    rows.append(("C-18", f"envelope: front-loaded share > {ENV_FRONT_SHARE[0]:.0f}", f"{nf} of {len(fs)}" + (f" ({share:.2f})" if fs else ""),
                 f"< {ENV_FRONT_SHARE[1]:.2f} (>= {ENV_FRONT_SHARE[2]} accents)", st["front"]))
    return rows, warns, st


def _lib_asym():
    """10 %-level asymmetry of every LIB curve (pure curve, 4000 steps)."""
    out = {}
    u = np.linspace(0, 1, 4001)
    for nm, e in LIB.items():
        v = np.gradient(bez(e["curve"], u), u)
        k = int(np.argmax(v))
        lv = ENV_LEVEL * v[k]
        a = k
        while a > 0 and v[a - 1] >= lv:
            a -= 1
        b = k
        while b < len(v) - 1 and v[b + 1] >= lv:
            b += 1
        out[nm] = (k - a) / max(b - a, 1)
    return out


LIB_ASYM = _lib_asym()


def envelope_line(acc, F=60):
    """Printable per-accent list (one entry per accent)."""
    out = []
    for e in acc:
        where = f"{e['shot']} f{e['f']}" if "f" in e else e.get("where", "")
        tag = "cut-in" if e["cut_in"] else ("cut-out" if e["cut_out"] else "mid")
        ez = f" {e.get('preset')} '{e.get('ease')}'" if e.get("ease") else ""
        out.append(f"{where} {e['peak']:.0f} %W/s{ez} attack {e['attack']} f / decay {e['decay']} f = {e['asym']:.2f} "
                   f"{ENV_LABEL[e['family']]} ({tag})")
    return out


# ---------------------------------------------------------------- a camera that moves, not objects (C-19, C-20)
REAL_PATH = (15.0, 60.0)     # %W the camera goes in a shot before something has to stand still behind it (WARN, FAIL)
REAL_DEPTH = 0.5             # layers that stand at least this far apart in z show the way of the camera by themselves
REAL_TOGETHER = 15.0         # %W that everything on screen moves as one before it is called a faked camera move


def _marks(rec):
    """Does this world background show that it stands still? A flat colour does not; lines, dots, a picture or a mod do."""
    L = rec.L
    if L.get("reference"):
        return True
    ui = L.get("ui")
    if isinstance(ui, dict):
        return bool(rec.bg and any(ui.get(k) for k in ("grid", "mesh", "blobs", "rays", "image", "noise")))
    return bool(rec.bg)


def real_camera(plan, corner):
    """-> (rows, warns, fails). C-19: the camera goes, and nothing stands behind the subject: over a flat colour the eye reads
    the same picture as an object that moves or grows. C-20: every object of the shot is moved or scaled together: that is a
    camera move made with objects; the editor then shows keys on layers, and no camera."""
    geo, F, W, cam = plan.geo, plan.F, plan.W, plan.cam
    rows, warns, fails, bare, faked = [], [], [], [], []
    for sh in cam.shots:
        a, b = sh["f0"], sh["f1"]
        c = corner[a:min(b, len(corner))]
        c = c[np.isfinite(c)]
        way = float(c[c >= 4.5].sum() / F)
        world = [r for r in plan.recs if not r.screen and r.c1 * F > a + 1 and r.c0 * F < b - 1]
        if way >= REAL_PATH[0]:
            half = [r for r in world if min(r.c1 * F, b) - max(r.c0 * F, a) >= (b - a) / 2]
            zs = [r.val("position_z", max(r.c0, a / F)) for r in half if not r.bg or _marks(r)]      # a plain ground shows nothing, however far away
            if not any(_marks(r) for r in half) and not (len(zs) > 1 and max(zs) - min(zs) >= REAL_DEPTH):
                bare.append((sh["id"], way))
        # objects moved as one
        things = {}
        for r in world:
            if not r.bg:
                things.setdefault(getattr(r, "component", None) or r.lid, r)
        gone, step, first = 0.0, 2, None
        for f in range(a, b - step, step):
            P, D = [], []
            for r in things.values():
                t, u = f / F, (f + step) / F
                if not (r.c0 <= t and u <= r.c1) or r.val("opacity", t) < 0.05:
                    continue
                q = []
                for x in (t, u):
                    Wl = plan.poser.world(r.rig, x)
                    p = np.append(r.point(x, geo), 1.0)
                    q.append(((Wl @ p) if Wl is not None else p)[:2])
                P.append(q[0]); D.append(q[1] - q[0])
            n = len(P)
            if n < 2:
                continue
            P, D = np.array(P), np.array(D)
            size = float(np.linalg.norm(D, axis=1).mean())
            if size < 0.001 * W * step:
                continue
            if n > 2:        # one shift + one scale for all of them
                A = np.vstack([np.column_stack([np.ones(n), np.zeros(n), P[:, 0]]), np.column_stack([np.zeros(n), np.ones(n), P[:, 1]])])
                y = np.concatenate([D[:, 0], D[:, 1]])
                off = np.linalg.norm(A @ np.linalg.lstsq(A, y, rcond=None)[0] - y) / math.sqrt(n)
            else:
                off = float(np.linalg.norm(D - D.mean(0), axis=1).mean())
            if off < 0.08 * size:
                gone += size / W * 100
                first = f if first is None else first
        if gone >= REAL_TOGETHER:
            faked.append((sh["id"], gone, first))
    for sid, way in bare:
        msg = (f"cam nothing stands still ({sid}): the camera goes {way:.0f} %W over a flat ground, which looks like an object that moves (C-19). "
               f"Give the world a ground with lines or dots that stays where it is (ui bg \"grid\", z -2, no \"screen\"), or things at another depth")
        (fails if way >= REAL_PATH[1] else warns).append(msg)
    for sid, gone, f in faked:
        warns.append(f"cam faked with objects ({sid}, from f{f}): everything on screen moves as one for {gone:.0f} %W (C-20). "
                     f"Leave the objects where they are and put the move on \"camera\"")
    rows.append(("C-19", "something stands still behind", f"{len(bare)} shot(s) without" + (f" (most {max(w for _, w in bare):.0f} %W)" if bare else ""),
                 f"< {REAL_PATH[0]:.0f} %W", "FAIL" if fails else ("WARN" if bare else "ok")))
    rows.append(("C-20", "objects moved instead of the camera", f"{len(faked)} shot(s)", "0", "WARN" if faked else "ok"))
    return rows, warns, fails


REPORT_ONLY = {"C-2", "C-3", "C-4", "C-9", "C-10", "C-11", "C-12", "C-13", "C-17", "C-18"}      # numbers without a verdict


def camera_checks(plan, bud=None, verbose=True):
    """Camera checks C-1..C-13, C-16 and C-17 (tempo contrast) on the composed camera (per-frame evaluation, plan-exact).
    Only C-1, C-5..C-8, C-16, C-19, C-20 and dead stops warn; the codes in REPORT_ONLY print their number and nothing else. A speed join
    (exit / enter type "speed", or "join": {"carry": "speed"}) has no exit cap.
    Prints the block, returns the WARN strings; FAIL strings go to plan.fails (and are printed here). C-14 (camera over
    a build) and C-15 (measured kinks) are computed by the split proxy / motioncheck."""
    cam = plan.cam
    F, W = plan.F, plan.W
    warns, fails, rows = [], [], []
    notes = []           # report only: variety, long moves, CLEAR share, tempo and envelopes do not follow the level of a film
    fast = {sh["id"] for sh in cam.shots if sh.get("speed_exit")}      # shots left through a declared speed join
    fast |= {a["id"] for a, b in zip(cam.shots, cam.shots[1:]) if (getattr(plan, "joins", None) or {}).get(b["id"], {}).get("carry") == "speed"}
    groups = [g for g in getattr(cam, "groups", [])]
    sm = screen_motion(plan)
    C, V, end = sm["corner"], sm["V"], sm["end"]
    k60 = F / 60.0
    in_shot = np.isfinite(C)
    secs = max(in_shot.sum() / F, 1e-9)
    lock_after = set()
    for sh in cam.shots:
        for (a, b, why) in sh["locks"]:
            lock_after |= {b, b + 1}
    # C-1 velocity jumps (section 1.4.5): a velocity step of >= 2 %W/s and > 25 % of the speed inside a shot, measured
    # plan-exact as the one-sided velocities at every move boundary (jumps_exact). Per-frame counts for reference:
    # raw_jumps = frames whose velocity changes by >= 2 %W/s and > 25 % in one frame (this also counts the smooth onset
    # of every rest-to-rest bell on a slow floor: travel on a 3 %W/s floor runs 3 -> 4.7 -> 8.4 -> 12.7).
    jumps = jumps_exact(plan)
    raw_jumps = 0
    for f in range(1, end - 1):
        if not (np.isfinite(C[f]) and np.isfinite(C[f + 1])) or f in lock_after:
            continue
        n1 = float(np.linalg.norm(V[f + 1] - V[f]))
        if n1 >= 2.0 and n1 > 0.25 * max(float(np.linalg.norm(V[f])), float(np.linalg.norm(V[f + 1]))):
            raw_jumps += 1
    jr = len(jumps) / secs * 10
    for f, dv, sp in jumps[:8]:
        sh = _shot_of(cam, f)
        warns.append(f"cam jump f{f} dv/v {dv:.1f}/{sp:.1f} %W/s ({sh['id'] if sh else '?'}): velocity step inside a shot; overlap the next "
                     f"move or use library curves (they start / end at rest on the floor)")
    if jr > 1.0:
        fails.append(f"cam jump: {len(jumps)} in-shot velocity jumps = {jr:.1f} per 10 s > 1 (C-1)")
    rows.append(("C-1", "in-shot velocity jumps", f"{len(jumps)} ({jr:.2f} / 10 s; per-frame rule {raw_jumps})", "<= 1 / 10 s",
                 "FAIL" if jr > 1 else "ok"))
    # dead stops: >= 2 px/f then < 0.05 px/f (at 1920) on the next frame, not at a cut
    pxk = 1920.0 / 100 / F      # %W/s -> px/f at 1920
    stops = [f for f in range(1, end - 1) if np.isfinite(C[f]) and np.isfinite(C[f + 1]) and C[f] * pxk >= 2 and C[f + 1] * pxk < 0.05]
    for f in stops[:6]:
        warns.append(f"cam dead stop f{f + 1}: {C[f] * pxk:.1f} -> {C[f + 1] * pxk:.2f} px/f in one frame; ramp into it (settle-stop, floor ramp-out) or keep moving")
    # C-16 spikes: FWHM x dur < 3 f
    spikes = []
    for g in groups:
        for ch, (f0, f1, nm, curve, d) in g["chans"].items():
            if curve is None or g["preset"] in ("floor", "carry") or nm in ("speed-out", "speed-in"):      # their peak is the cut
                continue
            w = stats(curve)["fwhm"] * (f1 - f0) / k60
            if w < 3.0:
                spikes.append((g, w))
                break
    for g, w in spikes:
        warns.append(f"cam spike f{g['f0']} {g['preset']} {g['name']}: speed peak {w:.1f} f wide (< 3 f); lengthen it or use a wider curve")
    rows.append(("C-16", "spike FWHM x dur >= 3 f", f"{len(spikes)} spike(s)", "0", "WARN" if spikes else "ok"))
    # C-2 / C-3 variety
    mv = [g for g in groups if g["preset"] not in ("floor",)]
    names = [g["name"] for g in mv]
    fams = [g["family"] for g in mv]
    top = max(names, key=names.count) if names else "-"      # list order: ties name the first-used curve (a set's
                                                              # order follows the per-process string hash)
    share = names.count(top) / len(names) if names else 0.0
    if len(names) >= 4 and share > 0.35:
        notes.append(f"cam ease repeat: '{top}' is {share * 100:.0f}% of {len(names)} camera moves (> 35 %, C-2)")
    rows.append(("C-2", "most-used curve share", f"{share * 100:.0f}% ({top}, {len(set(names))} curves)", "<= 35 %",
                 "WARN" if len(names) >= 4 and share > 0.35 else "ok"))
    T = end / F
    if T >= 10:
        fpw = min(len({g["family"] for g in mv if a * F <= g["f0"] < (a + 10) * F}) for a in np.arange(0, max(T - 10, 0) + 1e-9, 1.0)) if mv else 0
    else:
        fpw = len(set(fams))
    min5 = min((len(set(fams[i:i + 5])) for i in range(len(fams) - 4)), default=len(set(fams)))
    bad3 = len(mv) >= 4 and (fpw < 4 or (len(fams) >= 5 and min5 < 3))
    if bad3:
        notes.append(f"cam ease repeat: {fpw} families per 10 s window (>= 4), {min5} in the worst 5 consecutive moves (>= 3) (C-3)")
    rows.append(("C-3", "families per 10 s / worst 5 moves", f"{fpw} / {min5}", ">= 4 / >= 3", "WARN" if bad3 else "ok"))
    for a, b in zip(mv, mv[1:]):
        pass
    by_preset = {}
    for g in mv:
        by_preset.setdefault(g["preset"], []).append(g)
    for p, gs in by_preset.items():
        for a, b in zip(gs, gs[1:]):
            if a["name"] == b["name"] and p not in ("carry",) and not (a["role"] == b["role"] == "exit"):
                notes.append(f"cam ease repeat: {p} f{a['f0']} and f{b['f0']} both use '{a['name']}'")
                break
    # C-4 role entropy (roles with >= 3 moves); 0.9 bits: a 2:1 / 3:2 split of two families passes (1.0 is not reachable)
    ent = {}
    bad4 = []
    for role in ("enter", "mid", "exit"):
        fr = [g["family"] for g in mv if g["role"] == role]
        ent[role] = entropy(fr)
        if len(fr) >= 3 and ent[role] < 0.9:
            bad4.append(role)
            notes.append(f"cam role mono {role}: {len(fr)} {role} moves, family entropy {ent[role]:.2f} bits (< 0.9; refs 1.5-2.3, C-4)")
    rows.append(("C-4", "role entropy enter/mid/exit", "/".join(f"{ent[r]:.2f}" for r in ("enter", "mid", "exit")), ">= 0.9 bits (>= 3 moves)",
                 "WARN" if bad4 else "ok"))
    # C-5 exit speed: max corner over the last 6 frames of each shot
    whip_ok = bool((plan.p.get("look") or {}).get("whip_blur"))
    ends, hot = [], []
    n6 = max(1, int(round(CAP_FRAMES * k60)))
    for sh in cam.shots:
        seg = C[max(sh["f1"] - n6, sh["f0"] + 1):sh["f1"]]
        seg = seg[np.isfinite(seg)]
        mx = float(seg.max()) if len(seg) else 0.0
        ends.append((sh, mx))
    over = [(sh, mx) for sh, mx in ends if mx > EXIT_CAP + 0.5 and sh["id"] not in fast]
    allowed = None
    if whip_ok:
        w = [(sh, mx) for sh, mx in over if mx <= WHIP_CAP + 0.5]
        allowed = w[0][0]["id"] if w else None
    for sh, mx in over:
        if sh["id"] == allowed:
            plan.info.append(f"{sh['id']}: whip cut, exit {mx:.0f} %W/s (<= {WHIP_CAP:.0f} with whip_blur, once per video)")
            continue
        fails.append(f"cam exit hot f{sh['f1'] - 1} {mx:.0f} %W/s ({sh['id']}): last {CAP_FRAMES} frames > {EXIT_CAP:.0f} %W/s (C-5; refs median 7, p86 180)")
    if fast:
        plan.info.append("speed join out of " + ", ".join(sorted(fast)) + ": the exit cap (C-5) and the cut rules C-6 / C-7 do not apply")
    mxe = max([mx for _, mx in ends] + [0.0])
    rows.append(("C-5", "max shot-end speed (last 6 f)", f"{mxe:.0f} %W/s", f"<= {EXIT_CAP:.0f} (1 whip <= {WHIP_CAP:.0f})",
                 "FAIL" if any(sh["id"] != allowed for sh, _ in over) else "ok"))
    # C-6 exit peak / enter-or-mid peak
    bad6 = []
    for sh in cam.shots:
        gs = [g for g in mv if g["shot"] == sh["id"]]
        ex = [g for g in gs if g["role"] == "exit"]
        ot = [g for g in gs if g["role"] in ("enter", "mid")]
        if not ex or not ot:
            continue
        pk = lambda gl: max([float(np.nanmax(C[max(g["f0"] + 1, sh["f0"] + 1):max(g["f1e"], g["f0"] + 2)])) if np.isfinite(C[max(g["f0"] + 1, sh["f0"] + 1):max(g["f1e"], g["f0"] + 2)]).any() else 0.0 for g in gl] + [0.0])  # noqa: E731
        pe, po = pk(ex), pk(ot)
        if po > 1e-6 and pe / po > 1.6 and sh["id"] not in fast:
            bad6.append(sh["id"])
            warns.append(f"cam exit/enter {pe / po:.1f} {sh['id']}: exit peak {pe:.0f} vs enter/mid peak {po:.0f} %W/s (> 1.6, C-6; refs 0.78)")
    rows.append(("C-6", "exit peak / enter-mid peak", f"{len(bad6)} shot(s) > 1.6", "<= 1.6", "WARN" if bad6 else "ok"))
    # C-7 cut speeds
    cut_rows, bad7 = [], []
    for prev, sh in zip(cam.shots, cam.shots[1:]):
        c = sh["f0"]
        if c + 1 >= end:
            continue
        o = float(C[c - 1]) if c - 1 >= 0 and np.isfinite(C[c - 1]) else 0.0
        i_ = float(C[c + 1]) if np.isfinite(C[c + 1]) else 0.0
        cut_rows.append((c, o, i_))
        if o >= 10 and i_ < 0.8 * o and prev["id"] not in fast:
            bad7.append(c)
            warns.append(f"cam cut drop f{c}: out of the shot {o:.0f}, into the next {i_:.0f} %W/s = {i_ / o:.2f} (< 0.8, C-7): the next shot must enter at least as hot as this one leaves (hotter enter, or cap / soften the exit)")
    rows.append(("C-7", "cut in/out speed", " ".join(f"f{c}:{o:.0f}->{i_:.0f}" for c, o, i_ in cut_rows) or "-", ">= 0.8 (out >= 10)",
                 "WARN" if bad7 else "ok"))
    # C-8 zoom yo-yo after the enter move
    yoyo = []
    nsh = 0
    for sh in cam.shots:
        gs = sorted([g for g in mv if g["shot"] == sh["id"]], key=lambda g: g["f0"])
        en = [g for g in gs if g["role"] == "enter" and "zoom" in g["amps"]]
        nsh += 1
        if not en:
            continue
        e = en[0]
        nxt = [g for g in gs if g["f0"] > e["f0"] and "zoom" in g["amps"] and g is not e]
        fl = [g for g in getattr(cam, "groups", []) if g["shot"] == sh["id"] and g["preset"] == "floor" and "zoom" in g["amps"]]
        # antic exemption: a zoom reversal <= 4 % lasting <= 10 f that ends <= 2 f before a larger opposite zoom move
        # is the wind-up of that move (tagged "antic"), not a yo-yo: the check looks at the move after it
        while nxt and _zoom_antic(nxt[0], nxt[1:], k60):
            nxt[0]["antic"] = True
            plan.info.append(f"cam {sh['id']}: f{nxt[0]['f0']} zoom reversal {_zpct(nxt[0]) * 100:.1f} % over "
                             f"{(nxt[0]['f1e'] - nxt[0]['f0']) / k60:.0f} f is an antic (C-8 exempt)")
            nxt = nxt[1:]
        o = nxt[0] if nxt else (fl[0] if fl else None)
        if o is not None and np.sign(o["zsign"]) != np.sign(e["zsign"]) and o["zsign"] != 0 and e["zsign"] != 0:
            yoyo.append(sh["id"])
    bad8 = len(yoyo) > max(1, int(0.2 * nsh + 1e-9)) if nsh >= 5 else len(yoyo) > 1
    if yoyo:
        (warns if bad8 else plan.info).append(f"cam zoom yo-yo {', '.join(yoyo)}: the zoom reverses right after the enter move "
                                              f"({len(yoyo)} of {nsh} shots; <= 1 in 5, C-8)")
    rows.append(("C-8", "zoom yo-yo after the enter", f"{len(yoyo)} of {nsh} shots", "<= 1 in 5", "WARN" if bad8 else "ok"))
    # C-9 desync: multi-axis moves >= 20 f with a half-way lag >= 3 f
    multi, lagged, synced = 0, 0, []
    for g in mv:
        top = max(g["amps"].values()) if g["amps"] else 0.0
        sig = {k for k, a in g["amps"].items() if a >= 1.0 and a >= 0.25 * top}    # as the desync significance
        if g["dur"] / k60 < 20 or len(sig) < 2 or g["preset"] in ("follow", "dolly_zoom"):
            continue
        multi += 1
        t = {k: v for k, v in _t50(g).items() if k in sig}
        lag = (max(t.values()) - min(t.values())) / k60 if len(t) >= 2 else 0.0
        if lag >= 3:
            lagged += 1
        sig = {(f0, f1, tuple(c) if c else None) for ch, (f0, f1, nm, c, d) in g["chans"].items()}
        if len(sig) == 1:
            synced.append(g)
    for g in synced[:4]:
        plan.info.append(f"cam synced {g['preset']} f{g['f0']}-f{g['f1']}: every channel shares f0 / f1 / curve")
    sh9 = lagged / multi if multi else 1.0
    if multi >= 3 and sh9 < 0.4:
        notes.append(f"cam synced: {lagged} of {multi} multi-axis moves >= 20 f have a half-way lag >= 3 f ({sh9 * 100:.0f}% < 40 %, C-9)")
    rows.append(("C-9", "multi-axis moves with d50 lag >= 3 f", f"{lagged} of {multi}", ">= 40 %", "WARN" if multi >= 3 and sh9 < 0.4 else "ok"))
    # C-10 long moves
    longm = [g for g in mv if g["dur"] / k60 >= 60]
    per10 = len(longm) / max(T, 1e-9) * 10
    bad10 = bool(mv) and T >= 3 and per10 < 1.0
    if bad10:
        notes.append(f"cam no long move: {len(longm)} moves >= 60 f = {per10:.2f} per 10 s (< 1, C-10): add a glide / glide-in / travel-long")
    rows.append(("C-10", "moves >= 60 f", f"{len(longm)} ({per10:.2f} / 10 s)", ">= 1 / 10 s", "WARN" if bad10 else "ok"))
    # C-11 bracket, C-12 launch exits
    nsh = len(cam.shots)
    br, la = [], []
    for sh in cam.shots:
        gs = sorted([g for g in mv if g["shot"] == sh["id"]], key=lambda g: g["f0"])
        en = [g for g in gs if g["role"] == "enter"]
        ex = [g for g in gs if g["role"] == "exit"]
        if ex and ex[-1]["name"] == "launch" or (ex and ex[-1]["family"] == "ACCEL"):
            la.append(sh["id"])
            if en and en[0]["family"] == "DECAY":
                br.append(sh["id"])
    bad11 = nsh >= 2 and len(br) / nsh > 0.4
    bad12 = nsh >= 2 and len(la) / nsh > 0.4
    if bad11:
        notes.append(f"cam bracket {len(br) / nsh * 100:.0f}%: {', '.join(br)} enter on DECAY and leave on ACCEL (> 40 %, C-11; refs 18 %)")
    if bad12:
        notes.append(f"cam launch exits {len(la) / nsh * 100:.0f}%: {', '.join(la)} (> 40 % of shots, C-12): cut some shots on the creep or carry")
    rows.append(("C-11", "DECAY-in + ACCEL-out shots", f"{len(br)} of {nsh}", "<= 40 %", "WARN" if bad11 else "ok"))
    rows.append(("C-12", "shots ending on launch", f"{len(la)} of {nsh}", "<= 40 %", "WARN" if bad12 else "ok"))
    # durations (section 1.7.6) and retired names
    for a, b in zip(mv, mv[1:]):
        if a["dur"] == b["dur"] and a["dur_auto"] and b["dur_auto"]:
            notes.append(f"cam durations identical: f{a['f0']} {a['preset']} and f{b['f0']} {b['preset']} both {a['dur']} f")
            break
    for p, gs in by_preset.items():
        ds = [g["dur"] for g in gs]
        rep = [d for d in set(ds) if ds.count(d) >= 3]
        if rep:
            notes.append(f"cam durations identical: {ds.count(rep[0])} {p} moves of {rep[0]} f")
    for nm in sorted({g["name"] for g in mv if g["name"] in RETIRED}):
        n = sum(1 for g in mv if g["name"] == nm)
        if n > 1:
            warns.append(f"cam legacy ease '{nm}' on {n} camera moves (opt-in, retired as a default): use the library "
                         f"(settle/hit/lead-in/glide-in, lead/travel/brake/glide, launch)")
    # C-19 / C-20: a real camera in a world, not objects that move
    r19, w19, f19 = real_camera(plan, C)
    rows += r19
    warns += w19
    fails += f19
    # C-13 from the motion budget
    if bud:
        tt = bud["total"]
        ok13 = tt["clear"] >= 0.55 and tt["locked"] <= 0.20
        rows.append(("C-13", "CLEAR / LOCKED (predicted)", f"{tt['clear'] * 100:.0f}% / {tt['locked'] * 100:.0f}%", ">= 55 % / <= 20 %",
                     "ok" if ok13 else "WARN"))
    # C-17 tempo contrast (camera tempo; the same metrics motioncheck camera measures on the render)
    tm = tempo_metrics(tempo_series(plan), F)
    r17, w17, f17, st17 = tempo_rows(tm, len(cam.shots), F)
    rows += r17
    notes += w17 + f17
    tline = ("cam tempo: time share <4.5/4.5-15/15-30/30-60/60-120/>=120 (0.2 s mean) " + "/".join(f"{x:.2f}" for x in tm["bands"])
             + f" (refs " + "/".join(f"{x:.2f}" for x in TEMPO_REF["bands"]) + f"); accents {tm['n_pulses']}: "
             + (", ".join(f"f{int(round(p['t'] * F))} {p['peak']:.0f}/{p['fwhm']:.2f}s {p['shape']}" for p in tm["pulses"]) or "-"))
    # C-18 accent envelopes (raw per-frame corner speed, no mean): hero accents must differ in envelope, not only in name
    acc = plan_envelopes(plan, sm)
    r18, w18, st18 = envelope_rows(acc)
    rows += r18
    notes += w18
    eline = envelope_line(acc, F)
    # summary
    cs = C[np.isfinite(C)]
    bands = np.histogram(cs, [0] + list(BANDS) + [1e12])[0] / max(len(cs), 1)
    summ = (f"cam summary: {len(set(names))} curves / {len(set(fams))} families over {len(mv)} moves; role entropy enter/mid/exit "
            f"{ent['enter']:.2f}/{ent['mid']:.2f}/{ent['exit']:.2f} bits; jumps {jr:.2f}/10 s; max exit {mxe:.0f} %W/s; cuts "
            + (" ".join(f"f{c} {o:.0f}->{i_:.0f}" for c, o, i_ in cut_rows) or "-")
            + "; time share <4.5/4.5-15/15-30/30-60/60-120/>=120 " + "/".join(f"{x:.2f}" for x in bands)
            + (f"; CLEAR/LOCKED {bud['total']['clear']:.2f}/{bud['total']['locked']:.2f}" if bud else "")
            + (f"; corner median/p90 {np.median(cs):.1f}/{np.percentile(cs, 90):.1f} %W/s" if len(cs) else ""))
    if verbose:
        print("\n== camera checks (composed camera, per frame, plan-exact; spec C-1..C-13, C-16; C-17 tempo contrast; "
              "C-18 accent envelopes; C-19 / C-20 a real camera)")
        for code, what, val, tgt, st in rows:
            if code in REPORT_ONLY:
                tgt, st = "", "report"
            print(f"  {code:<5} {what:<36} {val:<40} {tgt:<24} {st}")
        print("  " + summ)
        print("  " + tline)
        print(f"  cam envelopes (C-18; raw per-frame corner speed, no mean; attack / decay between {ENV_LEVEL * 100:.0f} % of the peak and "
              f"the peak; < {ENV_FRONT:.2f} front-loaded, > {ENV_BACK:.2f} back-loaded): {len(acc)} accent(s)")
        for s in eline:
            print("    " + s)
        for s in fails:
            print("FAIL", s)
    plan.cam_summary = {"rows": rows, "summary": summ, "jumps": jumps, "stops": stops, "bands": bands.tolist(),
                        "ends": {sh["id"]: mx for sh, mx in ends}, "cuts": cut_rows, "yoyo": yoyo, "entropy": ent,
                        "names": names, "families": fams, "notes": notes, "lag": (lagged, multi),
                        "tempo": {"metrics": tm, "status": st17, "rows": r17},
                        "envelope": {"accents": acc, "status": st18, "rows": r18}}
    fl = getattr(plan, "fails", None)
    if fl is None:
        plan.fails = []
    plan.fails += fails
    return warns + ["FAIL " + s for s in fails]
