"""layerfx.py: fine layer splitting for plan.py (gap2 spec section 4.6, P1 items 1-4).

plan.py binds itself here (layerfx.bind) and calls:
  expand(plan, shot, layers)       before resolve: text split (words/chars/lines, order, step, jitter, phase2, blur,
                                    collapse, range fallback), typewriter + caret, v3 counters, vector shape builders
                                    ("shape": {"type": line|path|check|ring|rect}), "draw" fallback to a pen-mask reveal
  counter3(plan, shot, L, c)       v3 counter pieces (prefix / head digits / rolling tail / echo / suffix)
  shape_keys(plan, L, sh, c0, s0)  "draw" -> shape trim_keys, "paint" -> shape paint_keys (clip-local seconds)
  grow_segs(plan, L, rest, comp, disp, s0)   "grow" -> stretch_y + position_y on the same key objects
  text_blur_block(plan, L)         "_tblur" -> Default Mod legacy-blur block for vfx.in of a text unit

Engine facts used (astracut-build references, AstraCut source, gap2 tools report section 7.4):
  - text overlays: no colour keys -> colour phases are two overlays that cross-fade (opacity keys);
    per-char colour through text-range-animator is impossible (its glyph changes carry no colour).
  - AstraCut lays text out with ab_glyph: advance + tracking (letter_spacing * size / 20), no GPOS kerning (Inter has
    no 'kern' table), so per-unit positions from Pillow advances match the whole-string layout.
  - text-range-animator: unit window = overlap * D, unit delay = (1 - overlap) * rank / (count - 1) * D.
  - Default Mod in-10 (typewriter): grapheme rank k (spaces not counted) shows when progress >= (k + 1) / count.
  - legacy-blur: sigma ~= 0.5 + 24 * strength project px; in vfx.in it is mixed out linearly over the block.
  - stretch_y scales about the picture centre (anchor ignored): a baseline grow needs position_y on the same keys.
  - shape trim_keys / paint_keys times are clip-local seconds; the curve sits on the segment's start key.
"""
import copy
import math
import random
import re
import zlib

import ui

H = None     # the plan module (bound by plan.py)


def bind(mod):
    global H
    H = mod


# ---------------------------------------------------------------- small helpers
SPLIT_KEYS = ("split", "order", "step", "jitter", "phase2", "hero", "collapse", "word_color", "unit_in", "shape")
GROUP_MOTION = ("keys", "out")
SPLIT_DEF = {   # entrance per unit (tools section 6, spec 3.10 / 5.2)
    "chars": {"step": "2f", "dur": "14f", "ease": "out-soft", "fade": "4f", "dy_em": 0.35, "scale": 0.7},
    "words": {"step": ["8f", "6f", "9f", "7f"], "dur": "18f", "ease": "out-soft", "fade": "8f", "dy_cap": 0.38},
    "lines": {"step": "6f", "dur": "20f", "ease": "out-soft", "fade": "10f", "dy_cap": 0.5},
}
# motion_version 4 (spec v4 1.9 / 2.4): split units enter on the v4 `enter` curve (slow-in, linear fade in plan.py) and the
# stagger has an irregular "shape" ("jitter" by default; v3 keeps the even step and out-soft). Words use one base step
# (7f) shaped by jitter instead of the fixed 8/6/9/7 list (CV 0.15 < the P-TIME 0.2 bar).
SPLIT_V4 = {"chars": {"ease": "enter"}, "words": {"ease": "enter", "step": "7f"}, "lines": {"ease": "enter"}}
JITTER_SEQ = [1.0, 0.6, 1.4, 0.8, 1.2, 0.7, 1.3]   # step multipliers, rotated by crc32(id) % 7 (raw CV 0.29)
SHAPE_CV = 0.2                                       # P-TIME bar: the realised integer steps are tuned up to it
MAX_UNITS = {"chars": 16, "words": 8, "lines": 8}     # above: one overlay with text-range-animator (by grapheme/word/line)
PHASE2_DEF = {"from": 0.5, "to": "ink", "dur": "16f", "lag": "6f", "ease": "out-std"}
RANGE_EASE = {"linear": "linear", "in": "in", "in-strong": "in", "inout": "in-out", "inout-soft": "in-out"}


def T(plan, v, default=0.0):
    """seconds of a plan time ('12f', '+7f', '-3f', 0.4) or default."""
    if v is None:
        return default
    if isinstance(v, str) and v.startswith("+"):
        v = v[1:]
    return plan.t(v)


def fs(plan, s):
    """seconds -> exact frame string (shot-relative times written back into layer fields)."""
    return f"{round(s * plan.F)}f"


def seed_of(*parts):
    return zlib.crc32("|".join(str(p) for p in parts).encode("utf-8"))


def theme_of(plan, L):
    t = L.get("theme") or plan.p.get("theme")
    if t in ui.THEMES:
        return ui.THEMES[t]
    ink = ui.rgba(L.get("color", "#FFFFFF"))
    return ui.THEMES["light" if ui.luma(ink) < 0.5 else "dark"]


def colour(plan, L, c, default="ink"):
    """Colour value: 'ink' (the layer colour), a theme token (accent, fg2, good ...), a number 0..1 (ink mixed
    toward the theme surface: 0.55 = a 55 % grey of the ink), or any ui.rgba colour."""
    if c is None:
        c = default
    ink = ui.rgba(L.get("color", "#FFFFFF"))
    if isinstance(c, (int, float)) and not isinstance(c, bool):
        return ui.mix(theme_of(plan, L)["surface"], ink, float(c))
    if c == "ink":
        return ink
    th = theme_of(plan, L)
    if isinstance(c, str) and c in th:
        return ui.rgba(th[c])
    return ui.rgba(c)


def hue_rotate(c, deg):
    """Rotate the hue of an RGBA colour by deg (YIQ rotation; keeps luma)."""
    r, g, b, a = [float(v) for v in ui.rgba(c)]
    y = 0.299 * r + 0.587 * g + 0.114 * b
    i = 0.596 * r - 0.274 * g - 0.322 * b
    q = 0.211 * r - 0.523 * g + 0.312 * b
    h = math.radians(deg)
    i, q = i * math.cos(h) - q * math.sin(h), i * math.sin(h) + q * math.cos(h)
    out = (y + 0.956 * i + 0.621 * q, y - 0.272 * i - 0.647 * q, y - 1.106 * i + 1.703 * q)
    return tuple(int(round(min(max(v, 0), 255))) for v in out) + (int(a),)


def em_px(L):
    f = ui.font(H.text_font(L), 1000)
    a, d = f.getmetrics()
    return L.get("size", 64) * 1000.0 / (a + d)


def metrics(L):
    """(ascent share, cap share) of the AstraCut font size (block height = font_size)."""
    f = ui.font(H.text_font(L), 1000)
    a, d = f.getmetrics()
    return a / (a + d), H.text_cap(L)


def gap_px(L):
    return L.get("spacing", 0) * L.get("size", 64) / 20.0


def align_of(L):
    a = L.get("align") or (L.get("set") or {}).get("align") or "Center"
    return str(a).capitalize()


def strip_split(L):
    U = {k: copy.deepcopy(v) for k, v in L.items() if k not in SPLIT_KEYS and not (k.startswith("_") and k not in ("_shot",))}
    U.pop("_shot", None)
    return U


# ---------------------------------------------------------------- text units (layout = AstraCut flat_caption_laid)
def units_of(L, mode):
    """Units of a text layer: [{text, idx (order in the text), line, cx, cy (display px from the block centre), w}].
    chars skip whitespace; words split on spaces; lines on newlines."""
    text = L["text"]
    lines = text.split("\n")
    size = L.get("size", 64)
    ls = (L.get("set") or {}).get("line_spacing", L.get("line_spacing", 0))
    line_h = size * (1 + ls / 20.0)
    widths = [H.text_adv(L, ln) for ln in lines]
    meas = max(widths) if widths else 0.0
    block_h = size + line_h * (len(lines) - 1)
    al = align_of(L)
    gap = gap_px(L)
    out = []
    for li, ln in enumerate(lines):
        left = -meas / 2 + {"Left": 0.0, "Right": meas - widths[li]}.get(al, (meas - widths[li]) / 2)
        cy = -block_h / 2 + size / 2 + li * line_h
        if mode == "lines":
            if ln.strip():
                out.append({"text": ln, "idx": len(out), "line": li, "cx": left + widths[li] / 2, "cy": cy, "w": widths[li]})
            continue
        k = 0
        while k < len(ln):
            if ln[k].isspace():
                k += 1
                continue
            j = k + 1
            if mode == "words":
                while j < len(ln) and not ln[j].isspace():
                    j += 1
            piece = ln[k:j]
            start = H.text_adv(L, ln[:k]) + (gap if k > 0 else 0.0)
            w = H.text_adv(L, piece)
            out.append({"text": piece, "idx": len(out), "line": li, "k": k, "cx": left + start + w / 2, "cy": cy, "w": w,
                        "x0": left + start})
            k = j
    return out, meas, block_h


def block_centre(L, meas):
    pos = list(L.get("pos", [0, 0]))
    org = L.get("origin", "center")
    if org == "left":
        pos[0] += meas / 2
    elif org == "right":
        pos[0] -= meas / 2
    return pos


def ranks_of(units, order, lid):
    n = len(units)
    idx = list(range(n))
    order = order or "ltr"
    if order == "ltr":
        seq = idx
    elif order == "rtl":
        seq = idx[::-1]
    elif order == "center":
        mx_ = (min(u["cx"] for u in units) + max(u["cx"] for u in units)) / 2 if units else 0
        my_ = (min(u["cy"] for u in units) + max(u["cy"] for u in units)) / 2 if units else 0
        seq = sorted(idx, key=lambda i: (round(math.hypot(units[i]["cx"] - mx_, units[i]["cy"] - my_), 3), i))
    elif str(order).startswith("random"):
        sd = str(order).split(":", 1)[1] if ":" in str(order) else lid
        seq = idx[:]
        random.Random(seed_of("order", sd)).shuffle(seq)
    else:
        raise ValueError(f"layer {lid}: order is ltr, rtl, center or random:SEED")
    rank = [0] * n
    for r, i in enumerate(seq):
        rank[i] = r
    return rank


def motion_version(plan):
    v = getattr(plan, "motion_version", None)
    if v is None:
        v = (getattr(plan, "p", None) or {}).get("motion_version", 4)
    try:
        return int(v)
    except (TypeError, ValueError):
        return 4


def _ez(name):
    """a v4 ease name if this plan.py has it, else its v3 neighbour (out-soft)."""
    return name if H is None or name in getattr(H, "EASE", {}) else "out-soft"


def shape_steps(step_f, n, shape="jitter", key=""):
    """Stagger shape (spec v4 1.9): the n - 1 gaps (whole frames) of an n-unit stagger with base step step_f frames.
    even   step x n
    jitter step x JITTER_SEQ rotated by crc32(key) % 7, rounded with error diffusion (no 1 f gaps: AstraCut / check
           want 0 or >= 2), then tuned until CV(gaps) >= 0.2 (the P-TIME bar) when there are >= 2 gaps
    decel  step x 0.85^i, >= 2 f;  accel  the reverse of decel.  Deterministic for the same key."""
    m = max(int(n) - 1, 0)
    if m == 0:
        return []
    b = float(step_f)
    if shape in (None, "even"):
        return [b] * m
    if shape in ("decel", "accel"):
        g = [max(2, int(round(b * 0.85 ** i))) for i in range(m)]
        return g if shape == "decel" else g[::-1]
    if shape != "jitter":
        raise ValueError(f"stagger shape {shape!r}: even, jitter, decel or accel")
    base = list(getattr(H, "JITTER", None) or JITTER_SEQ)      # plan.py's multipliers when it has them (one sequence)
    rot = zlib.crc32(str(key).encode("utf-8")) % len(base)
    seq = base[rot:] + base[:rot]
    lo = 2 if b >= 1.5 else 0
    g, err = [], 0.0
    for i in range(m):
        x = b * seq[i % len(seq)] + err
        v = max(lo, int(math.floor(x + 0.5)))
        if v == 1:
            v = 2
        err = x - v
        g.append(v)

    def _cv(v):
        mu = sum(v) / len(v)
        return (sum((a - mu) ** 2 for a in v) / len(v)) ** 0.5 / mu if mu else 0.0
    # small steps round to an even row (2f x 0.6..1.4 -> 2, 2, 2): lengthen the gaps whose multiplier is largest, one
    # frame each in turn, until the realised CV reaches the bar
    order = sorted(range(m), key=lambda k: (-seq[k % len(seq)], k))
    for c in range(8 * m):
        if m < 2 or _cv(g) >= SHAPE_CV:
            break
        g[order[c % m]] += 1
    return g


def start_frames(plan, n, step, jitter, lid):
    """Cumulative unit start offsets (frames, by rank). step: '2f' or a list (cycled). jitter: +-frames, deterministic;
    gaps of exactly 1 f are widened to 2 f (check warns on entrances 1 f apart)."""
    steps = step if isinstance(step, list) else [step]
    off, cur = [], 0.0
    rnd = random.Random(seed_of("jitter", lid))
    for r in range(n):
        if r:
            cur += plan.t(steps[(r - 1) % len(steps)]) * plan.F
        j = rnd.randint(-int(jitter), int(jitter)) if jitter else 0
        off.append(max(0, round(cur) + j))
    out = []
    for f in off:
        if out:
            f = max(f, out[-1])
            if f - out[-1] == 1:
                f += 1
        out.append(f)
    return out


def gradient_slice(fg, u0, u1, meas):
    """A text fill_gradient (whole-block box units) remapped to a unit whose box spans x0..x0+w (display px) of the
    block's measured width: linear axes only."""
    if not fg or fg.get("kind", "linear") != "linear":
        return fg
    x0, w = u0, max(u1, 1e-6)
    out = copy.deepcopy(fg)
    A, B = [[(p[0] * meas - x0) / w, p[1]] for p in fg.get("axis", [[0, 0], [1, 0]])]
    if all(abs(v) <= 7.99 for v in A + B):
        out["axis"] = [[round(v, 5) for v in A], [round(v, 5) for v in B]]
        return out
    # AstraCut rejects axis coordinates beyond +-8 (narrow glyphs): keep only the part of the ramp the glyph box
    # covers, on an axis through the box centre (a linear gradient depends only on the projection on the axis)
    dx, dy = B[0] - A[0], B[1] - A[1]
    l2 = dx * dx + dy * dy
    proj = lambda x, y: ((x - A[0]) * dx + (y - A[1]) * dy) / l2      # noqa: E731
    ts = [proj(x, y) for x in (0, 1) for y in (0, 1)]
    t0, t1 = max(min(ts), 0.0), min(max(ts), 1.0)
    stops = fg["stops"]
    if t1 - t0 < 1e-4:
        c = ramp(stops, (t0 + t1) / 2)
        out.update({"axis": [[0, 0.5], [1, 0.5]], "stops": [{"position": 0.0, "rgba": c}, {"position": 1.0, "rgba": c}]})
        return out
    tc = proj(0.5, 0.5)
    P = lambda t: [round(0.5 + (t - tc) * dx, 5), round(0.5 + (t - tc) * dy, 5)]     # noqa: E731
    st = [{"position": 0.0, "rgba": ramp(stops, t0)}]
    st += [{"position": round((s["position"] - t0) / (t1 - t0), 6), "rgba": list(s["rgba"])} for s in stops
           if t0 + 1e-6 < s["position"] < t1 - 1e-6]
    st.append({"position": 1.0, "rgba": ramp(stops, t1)})
    out.update({"axis": [P(t0), P(t1)], "stops": st[:16]})
    return out


def ramp(stops, p):
    """Colour of a gradient ramp at p (AstraCut: clamp to [0, 1], linear between stops; opaque stops)."""
    p = min(max(p, 0.0), 1.0)
    if p <= stops[0]["position"]:
        return list(stops[0]["rgba"])
    for a, b in zip(stops, stops[1:]):
        if p <= b["position"]:
            u = (p - a["position"]) / max(b["position"] - a["position"], 1e-9)
            return [int(round(a["rgba"][i] + (b["rgba"][i] - a["rgba"][i]) * u)) for i in range(4)]
    return list(stops[-1]["rgba"])


def gradient_hue(fg, deg):
    out = copy.deepcopy(fg)
    for s in out.get("stops", []):
        s["rgba"] = list(hue_rotate(s["rgba"], deg))
    return out


def text_gradient(L):
    """The layer's text fill gradient: "gradient": {stops: [c0, c1, ...] | [{position, rgba}], angle 0} or set.fill_gradient."""
    g = L.get("gradient")
    if g is None:
        return (L.get("set") or {}).get("fill_gradient")
    if "axis" in g and "stops" in g and all(isinstance(s, dict) for s in g["stops"]):
        return g
    stops = g.get("stops") or g.get("colors") or []
    st = [s if isinstance(s, dict) else {"position": i / max(len(stops) - 1, 1), "rgba": list(ui.rgba(s))} for i, s in enumerate(stops)]
    for s in st:
        s["rgba"] = list(ui.rgba(s["rgba"]))
    ang = math.radians(g.get("angle", 0))
    cx, cy, dx, dy = 0.5, 0.5, 0.5 * math.cos(ang), 0.5 * math.sin(ang)
    return {"kind": "linear", "axis": [[round(cx - dx, 5), round(cy - dy, 5)], [round(cx + dx, 5), round(cy + dy, 5)]], "stops": st}


def set_fill(U, rgba=None, grad=None):
    st = dict(U.get("set") or {})
    st.pop("fill_gradient", None)
    U.pop("gradient", None)
    if grad is not None:
        st["fill_gradient"] = grad
    if rgba is not None:
        U["color"] = "#%02x%02x%02x%02x" % tuple(rgba)
    U["set"] = st


def is_split3(L):
    sp = L.get("split")
    if L.get("kind", "png") != "text":
        return False
    if sp in ("chars", "lines"):
        return True
    if sp is None and L.get("hero"):
        return True
    return sp == "words" and any(k in L for k in ("order", "jitter", "phase2", "collapse", "hero")) or \
        (sp == "words" and isinstance(L.get("blur"), list))


def motion_tpl(L):
    """Template layer for the group motion (keys / out) that every piece follows (baked by plan.bake_counter)."""
    tpl = strip_split(L)
    for k in ("in", "anim", "counter", "type", "phase2", "blur", "sweep", "reveal"):
        tpl.pop(k, None)
    tpl["kind"] = "text"
    tpl.pop("origin", None)
    return tpl


def tag_group(pieces, L, tpl):
    n = len(pieces)
    for i, P in enumerate(pieces):
        P["_ctr"] = {"i": i, "n": n, "id": L["id"], "own": True}
        P["_ctr_tpl"] = tpl


# ---------------------------------------------------------------- 1. text split
def expand_split(plan, shot, L):
    lid = f"{shot['id']}.{L['id']}"
    mode = L.get("split") or ("chars" if L.get("hero") else "words")
    if mode not in SPLIT_DEF:
        raise ValueError(f"layer {lid}: split is words, chars or lines")
    D = SPLIT_DEF[mode]
    units, meas, block_h = units_of(L, mode)
    if not units:
        return [L]
    if L.get("counter"):
        raise ValueError(f"layer {lid}: \"counter\" and \"split\" do not mix")
    centre = block_centre(L, meas)
    size = L.get("size", 64)
    asc, capr = metrics(L)
    inn = dict(L.get("in") or {})
    t0 = T(plan, inn.get("t"), 0.0)
    dur = inn.get("dur", D["dur"])
    v4 = motion_version(plan) >= 4
    ease = inn.get("ease", _ez(SPLIT_V4[mode]["ease"]) if v4 else D["ease"])
    fade = inn.get("fade", D["fade"])
    held = inn.get("p") == "none" and motion_version(plan) == 5      # visible from its first frame; "from" is a pose it moves out of
    if held and not inn.get("from") and not L.get("word_color") and not L.get("phase2"):
        L = {k: v for k, v in L.items() if k not in ("split", "order", "step", "jitter", "shape", "hero", "collapse")}
        return [L]                       # nothing to tell the words apart: one layer
    if "from" in inn or held:
        frm = dict(inn.get("from") or {})
    else:
        dy = D.get("dy_em", 0) * em_px(L) + D.get("dy_cap", 0) * capr * size
        frm = {"dy": round(dy, 2), "opacity": 0}
        if D.get("scale"):
            frm["scale"] = D["scale"]
    step = L.get("step", SPLIT_V4[mode].get("step", D["step"]) if v4 else D["step"])
    shape = L.get("shape", "jitter" if v4 else "even")
    if shape not in (None, "even") and not isinstance(step, list) and len(units) <= MAX_UNITS[mode]:
        # v4: an irregular stagger from the base step (P-TIME wants CV >= 0.2); a step list is kept as written
        step = [f"{g:g}f" for g in shape_steps(T(plan, step) * plan.F, max(len(units), 2), shape, f"{shot['id']}.{L['id']}")]
    jitter = L.get("jitter", 0)
    order = L.get("order", "random:" + str(L["id"]) if L.get("hero") else "ltr")
    p2 = L.get("phase2")
    if p2 is True:
        p2 = {}
    p2 = dict(PHASE2_DEF, **p2) if isinstance(p2, dict) else None
    blur = L.get("blur") if isinstance(L.get("blur"), list) else (p2 or {}).get("blur")
    grad = text_gradient(L)
    if "anim" in L:
        plan.warn.append(f"{lid}: \"anim\" is ignored on a split text layer (each unit gets the split entrance)")
    if L.get("blur") is not None and not isinstance(L.get("blur"), list):
        plan.warn.append(f"{lid}: \"blur\" on a split text layer is [from_px, to_px] over the unit entrance (legacy-blur); ignored")

    if len(units) > MAX_UNITS[mode]:
        return split_range(plan, shot, L, mode, units, t0, dur, ease, frm, step, order, p2, blur, grad, lid)

    rank = ranks_of(units, order, L["id"])
    offs = start_frames(plan, len(units), step, jitter, L["id"])
    F = plan.F
    d_s, lag = T(plan, dur), T(plan, (p2 or {}).get("lag"), 0.0)
    p2d = T(plan, (p2 or {}).get("dur"), 0.0)
    if p2 and lag < 1.0 / F and p2.get("ease", "out-std") != ease:
        lag = 1.0 / F                    # a colour seg starting with the rise would need its curve (+1f, no conflict warn)
    starts = [t0 + offs[rank[i]] / F for i in range(len(units))]
    ends = [s + max(d_s, lag + p2d if p2 else 0.0) for s in starts]
    tail = T(plan, L.get("tail"), 0.0)
    clip_end = T(plan, L["until"]) if "until" in L else (shot["_t1"] - shot["_t0"]) + tail
    col = L.get("collapse", True)
    tc = None
    if col is not False and col is not None:
        tc = T(plan, col) if not isinstance(col, bool) else max(ends) + 1.0 / F
        tc = round(tc * F) / F
        if tc > clip_end - 2.0 / F:
            tc = None                    # nothing to collapse into: units run to the clip end
    has_group = any(k in L for k in GROUP_MOTION)
    final_rgba = colour(plan, L, (p2 or {}).get("to"), "ink") if p2 else ui.rgba(L.get("color", "#FFFFFF"))
    word_cols = {int(k): v for k, v in (L.get("word_color") or {}).items()}
    tb = None
    if blur:
        b0 = float(blur[0])
        if len(blur) > 1 and float(blur[1]) > 0.5:
            plan.warn.append(f"{lid}: blur ends at {blur[1]} px; text blur can only resolve to 0 (legacy-blur mixed out)")
        tb = {"px": b0, "dur": dur}
    pieces, twins = [], []
    tag = {"chars": "c", "words": "w", "lines": "l"}[mode]
    for i, u in enumerate(units):
        U = strip_split(L)
        for k in ("in", "keys", "out", "blur", "anim", "gradient", "origin"):
            U.pop(k, None)
        U.update({"id": f"{L['id']}.{tag}{u['idx']}", "text": u["text"], "pos": [round(centre[0] + u["cx"], 3), round(centre[1] + u["cy"], 3)],
                  "from": fs(plan, T(plan, L.get("from"), 0.0) if held else starts[i]),
                  "_word": u["idx"], "step": "0f"})     # _word: splitproxy family = the text layer (in.t already absolute)
        if tc is not None:
            U["until"] = fs(plan, tc)
            U.pop("tail", None)
        if frm or not held:
            U["in"] = {"p": "none", "t": fs(plan, starts[i]), "dur": dur, "ease": ease, "from": dict(frm), "fade": fade}
        ug = gradient_slice(grad, u.get("x0", u["cx"] - u["w"] / 2) + meas / 2, u["w"], meas) if grad else None
        if mode == "words" and u["idx"] in word_cols and not p2:
            U["color"] = word_cols[u["idx"]]
        if ug is not None and not p2:
            set_fill(U, grad=ug)
        if tb:
            U["_tblur"] = tb
        if p2:
            src = p2.get("from")
            if isinstance(src, dict) and "hue" in src and ug is not None:
                set_fill(U, grad=gradient_hue(ug, src["hue"]))
            elif isinstance(src, dict) and "hue" in src:
                set_fill(U, rgba=hue_rotate(final_rgba, src["hue"]))
            else:
                set_fill(U, rgba=colour(plan, L, src))
            p_end = starts[i] + lag + p2d
            if tc is None or p_end < tc - 1e-9:
                U["until"] = fs(plan, p_end)
                U.pop("tail", None)
            Q = copy.deepcopy(U)
            Q["id"] = U["id"] + "-p2"
            Q.pop("_tblur", None)
            if tb and lag < T(plan, dur):
                Q["_tblur"] = tb
            if ug is not None:
                set_fill(Q, grad=ug)
            else:
                set_fill(Q, rgba=word_cols.get(u["idx"]) and ui.rgba(word_cols[u["idx"]]) or final_rgba)
            Q["in"] = dict(Q.get("in") or {"p": "none", "t": fs(plan, starts[i]), "dur": dur, "ease": ease})
            Q["in"]["from"] = {k: v for k, v in frm.items() if k != "opacity"}
            Q["_fx_segs"] = [{"t": fs(plan, starts[i] + lag), "dur": p2["dur"], "from": {"opacity": 0}, "to": {"opacity": 1},
                              "ease": p2.get("ease", "out-std")}]
            if not Q["in"]["from"]:
                Q.pop("in")
            Q["until"] = fs(plan, tc) if tc is not None else L.get("until")
            if Q["until"] is None:
                Q.pop("until")
                if "tail" in L:
                    Q["tail"] = L["tail"]
            Q["_aux"] = True
            twins.append((U, Q))
        pieces.append(U)
    out = []
    for U in pieces:
        out.append(U)
        for a, b in twins:
            if a is U:
                out.append(b)
    if tc is not None:
        Wl = strip_split(L)
        for k in ("in", "blur", "anim", "gradient"):
            Wl.pop(k, None)
        Wl["from"] = fs(plan, tc)
        if grad is not None:
            set_fill(Wl, grad=grad)
        else:
            set_fill(Wl, rgba=final_rgba)
        if word_cols and not p2:
            plan.warn.append(f"{lid}: word_color after the collapse needs spans; the collapsed line uses the layer colour")
        out.append(Wl)
        plan.info.append(f"{lid}: split {mode} x{len(units)} -> 1 text layer at f{round((shot['_t0'] + tc) * F)} (collapse)")
    if has_group:
        tag_group([P for P in out], L, motion_tpl(L))
        for P in out:
            for k in GROUP_MOTION:
                P.pop(k, None)
    return out


def split_range(plan, shot, L, mode, units, t0, dur, ease, frm, step, order, p2, blur, grad, lid):
    """More units than MAX_UNITS: one overlay with the Default Mod text-range-animator (by grapheme / word / line).
    D = dur + step * (n - 1), overlap = dur / D (the mod's stagger). phase2 becomes one whole-text cross-fade."""
    F = plan.F
    n = len(units)
    steps = step if isinstance(step, list) else [step]
    st = sum(plan.t(s) for s in steps) / len(steps)
    d = T(plan, dur)
    Dt = d + st * (n - 1)
    ov = min(max(d / Dt, 0.02), 1.0)
    by = {"chars": "grapheme", "words": "word", "lines": "line"}[mode]
    od = "forward"
    if order == "rtl":
        od = "reverse"
    elif str(order).startswith("random"):
        od = "random"
    elif order not in (None, "ltr"):
        plan.warn.append(f"{lid}: order {order!r} is not available in text-range-animator (forward/reverse/random); forward used")
    easing = RANGE_EASE.get(ease if isinstance(ease, str) else "", "out")
    rp = {"by": by, "order": od, "overlap": round(ov, 4), "easing": easing, "offset_x": float(frm.get("dx", 0.0)),
          "offset_y": float(frm.get("dy", 0.0)), "start_scale": float(frm.get("scale", 1.0)),
          "start_opacity": float(frm.get("opacity", 1.0))}
    plan.info.append(f"{lid}: split {mode} has {n} units > {MAX_UNITS[mode]} layers: one text-range-animator overlay "
                     f"(by {by}, {od}, overlap {ov:.2f}, {round(Dt * F)}f)")
    A = strip_split(L)
    for k in ("in", "blur", "anim", "gradient"):
        A.pop(k, None)
    A["from"] = fs(plan, t0)
    A["anim"] = {"in": {"range": rp, "dur": fs(plan, Dt)}}
    if grad is not None:
        set_fill(A, grad=grad)
    if blur:
        A["_tblur"] = {"px": float(blur[0]), "dur": fs(plan, Dt)}
    out = [A]
    if p2:
        final = colour(plan, L, p2.get("to"), "ink")
        src = p2.get("from")
        if isinstance(src, dict) and "hue" in src:
            set_fill(A, grad=gradient_hue(grad, src["hue"])) if grad else set_fill(A, rgba=hue_rotate(final, src["hue"]))
        else:
            set_fill(A, rgba=colour(plan, L, src))
        Q = copy.deepcopy(A)
        Q["id"] = A["id"] + "-p2"
        set_fill(Q, grad=grad) if grad else set_fill(Q, rgba=final)
        lag = T(plan, p2.get("lag"))
        sweep = max(Dt - d, 0.0) + T(plan, p2.get("dur"))
        Q["_fx_segs"] = [{"t": fs(plan, t0 + lag), "dur": fs(plan, sweep), "from": {"opacity": 0}, "to": {"opacity": 1},
                          "ease": p2.get("ease", "out-std")}]
        Q["_aux"] = True
        A["until"] = fs(plan, t0 + lag + sweep)
        A.pop("tail", None)
        out.append(Q)
        plan.info.append(f"{lid}: phase2 over {n} units is one whole-text cross-fade (per-unit colour needs <= {MAX_UNITS[mode]} units)")
    return out


# ---------------------------------------------------------------- typewriter + caret
def expand_type(plan, shot, L):
    """"type": {"cps": 30, "t": "10f", "caret": true | {"blink": "10f", "color", "w", "h"}} -> Default Mod in-10
    (grapheme rank k shows at progress (k + 1) / count) + a caret shape that steps after each shown grapheme and blinks
    once typing ends."""
    lid = f"{shot['id']}.{L['id']}"
    ty = L.pop("type")
    ty = {} if ty is True else dict(ty)
    if L.get("split"):
        raise ValueError(f"layer {lid}: \"type\" and \"split\" do not mix")
    F = plan.F
    text = L["text"]
    if "\n" in text:
        raise ValueError(f"layer {lid}: \"type\" takes one line")
    cps = float(ty.get("cps", 30))
    t0 = T(plan, ty.get("t", (L.get("in") or {}).get("t")), 0.0)
    t0 = round(t0 * F) / F
    vis = [k for k, ch in enumerate(text) if not ch.isspace()]
    n = max(len(vis), 1)
    Dt = n / cps
    L["from"] = fs(plan, t0)
    L.pop("in", None)
    L["anim"] = {"in": {"mod": "in-10", "params": {"by": "grapheme"}, "dur": round(Dt, 6)}}
    out = [L]
    cr = ty.get("caret", True)
    if not cr:
        return out
    cr = {} if cr is True else dict(cr)
    meas = H.text_adv(L, text)
    centre = block_centre(L, meas)
    L["pos"] = centre
    L.pop("origin", None)
    size = L.get("size", 64)
    asc, capr = metrics(L)
    cap = capr * size
    base = centre[1] - size / 2 + asc * size
    ch = float(cr.get("h", cap * 1.3))
    cw = float(cr.get("w", max(2.0, round(size * 0.06))))
    cy = base - cap / 2
    left = centre[0] - meas / 2
    gap = float(cr.get("gap", size * 0.05))

    def x_after(k):      # caret centre x after grapheme index k (k = -1: before the text)
        return left + (H.text_adv(L, text[:k + 1]) if k >= 0 else 0.0) + gap + cw / 2
    tail = T(plan, L.get("tail"), 0.0)
    end = T(plan, L["until"]) if "until" in L else (shot["_t1"] - shot["_t0"]) + tail
    segs, x_prev = [], x_after(-1)
    f_show = []        # shot-relative frames at which grapheme rank r shows
    for r, k in enumerate(vis):
        f = math.ceil((t0 + (r + 1) / cps) * F - 1e-6)
        f_show.append(f)
        x_new = x_after(k)
        segs.append({"t": f"{f - 1}f", "dur": "1f", "from": {"x": round(x_prev, 3)}, "to": {"x": round(x_new, 3)}, "ease": "linear"})
        x_prev = x_new
    blink = T(plan, cr.get("blink", "10f"))
    hb = max(1, round(blink * F / 2))
    f_on = (f_show[-1] if f_show else round(t0 * F)) + hb
    f_end = round(end * F)
    on = True
    while f_on < f_end - 1:
        segs.append({"t": f"{f_on - 1}f", "dur": "1f", "from": {"opacity": 1 if on else 0}, "to": {"opacity": 0 if on else 1},
                     "ease": "linear"})
        on = not on
        f_on += hb
    L["_type_info"] = {"f_show": f_show, "count": n, "dur": Dt}
    col = colour(plan, L, cr.get("color"), "ink")
    C = {"id": f"{L['id']}-caret", "kind": "shape", "shape": {"type": "rect", "w": cw, "h": ch, "r": cw / 2, "fill": list(col)},
         "pos": [round(x_after(-1), 3), round(cy, 3)], "from": fs(plan, t0)}
    for k in ("z", "tilt", "rot", "rig", "screen", "until", "tail", "layer", "compensate"):
        if k in L:
            C[k] = copy.deepcopy(L[k])
    C["_fx_segs"] = segs
    build_shape(plan, C, shot)
    out.append(C)
    return out


# ---------------------------------------------------------------- 2. counters (v3)
def is_counter3(c):
    return isinstance(c, dict) and ("style" in c or isinstance(c.get("prefix"), dict) or isinstance(c.get("suffix"), dict)
                                    or "digit_blur" in c or "creep" in c or "to95" in c)


def text_number(text):
    """("$", "1,280", "/mo") from "$1,280/mo"; (text, None, "") without a number."""
    m = re.match(r"^(\D*?)(\d[\d,]*(?:\.\d+)?)(\D*)$", text.strip())
    return (m.group(1), m.group(2), m.group(3)) if m else (text, None, "")


def counter_values(plan, c, fa, fb, t0f, lid):
    """Per-frame values for frames fa..fb-1 (absolute), the landing frame and the cut value."""
    a, b = float(c.get("from", 0)), float(c["to"])
    style = c.get("style", "ramp-creep")
    F = plan.F
    span = b - a
    vals = []
    if style == "decay":
        q = float(c.get("decay", 0.92)) ** 0.5
        N = max(2, round(T(plan, c.get("dur"), (fb - t0f) / F) * F))
        land = t0f + N
        qN = q ** N
        crate = creep_rate(plan, c, a, b, fb, land, explicit=True)
        for f in range(fa, fb):
            k = f - t0f
            if k <= 0:
                v = a
            elif k < N:
                v = b - span * (q ** k - qN) / (1 - qN)
            else:
                v = b + crate * (k - N)
            vals.append(v)
    elif style == "ramp-creep":
        R = max(1, round(T(plan, c.get("to95"), 26 / 60.0) * F)) if c.get("to95") is not None else 26
        at = float(c.get("at", 0.95))
        land = t0f + R
        crate = creep_rate(plan, c, a, b, fb, land, explicit=False, at=at)
        for f in range(fa, fb):
            k = f - t0f
            if k <= 0:
                v = a
            elif k < R:
                v = a + span * at * k / R
            else:
                v = a + span * at + crate * (k - R)
            vals.append(v)
    else:
        raise ValueError(f"layer {lid}: counter style is decay or ramp-creep")
    return vals, land


def creep_rate(plan, c, a, b, fb, land, explicit, at=1.0):
    cr = c.get("creep", None if explicit else "0.4%/f")
    if cr in (None, 0, "0", False, "none"):
        return 0.0
    if cr == "fit":
        left = max(fb - 1 - land, 1)
        return (b - a) * (1 - at) / left
    if isinstance(cr, (int, float)):
        return float(cr)
    s = str(cr).replace(" ", "")
    if s.endswith("%/f"):
        return abs(b) * float(s[:-3]) / 100.0
    if s.endswith("%/s"):
        return abs(b) * float(s[:-3]) / 100.0 / plan.F
    if s.endswith("/f"):
        return float(s[:-2])
    raise ValueError(f"counter creep {cr!r}: use '0.4%/f', '24%/s', units per frame, 'fit' or 0")


def lcp(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def counter3(plan, shot, L, c):
    """v3 counter: prefix / stable head digits / changing digits / suffix as separate text overlays. Only the changing
    digits are re-drawn; while they roll (a new value every 1-2 frames) they are blurred ("digit_blur", legacy-blur
    hold); "small": 0.62 (ramp-creep default, the NJ look) draws the last "small_digits" (2) smaller with cap tops
    aligned; "echo" (decay default) adds a faint copy of the previous value raised by "roll" (0.35 cap). The suffix
    slot follows the number's right edge ("follow", see below). Prefix / suffix / "to" / decimals default to the parts
    of the layer text: "text": "$1,280/mo" -> prefix "$", to 1280, suffix "/mo".
    The group follows the layer's in/keys/out (baked by plan.bake_counter, merged with each piece's own motion)."""
    lid = f"{shot['id']}.{L['id']}"
    F, s0, sf0 = plan.F, shot["_t0"], shot["_f0"]
    if L.get("kind") != "text":
        raise ValueError(f"layer {lid}: \"counter\" needs kind text")
    if "ease" in c:
        plan.warn.append(f"{lid}: counter \"ease\" is deprecated in v3 (one eased count that stops); use \"style\": "
                         f"\"decay\" | \"ramp-creep\" - ignored")
    style = c.get("style", "ramp-creep")
    c = dict(c)
    tp, tn, ts = text_number(L.get("text", ""))
    if "to" not in c:
        if tn is None:
            raise ValueError(f"layer {lid}: counter needs \"to\" (or a number in the layer text)")
        c["to"] = float(tn.replace(",", ""))
        if "decimals" not in c:
            c["decimals"] = len(tn.split(".")[1]) if "." in tn else 0
    for k, v in (("prefix", tp if tn is not None else ""), ("suffix", ts)):
        if isinstance(c.get(k), dict) and "text" not in c[k]:
            c[k] = dict(c[k], text=v)
        elif k not in c and v and tn is not None and (tp or ts) and is_counter3(c):
            c[k] = v
    c0 = plan.snap(s0 + T(plan, L.get("from"), 0.0))
    c1 = plan.snap(s0 + T(plan, L["until"])) if "until" in L else plan.snap(shot["_t1"] + T(plan, L.get("tail"), 0.0))
    fa, fb = round(c0 * F), round(c1 * F)
    t0f = round((s0 + T(plan, c.get("t", (L.get("in") or {}).get("t")), 0.0)) * F)
    vals, land = counter_values(plan, c, fa, fb, t0f, lid)
    a, b = float(c.get("from", 0)), float(c["to"])
    dec = c.get("decimals")
    if dec is None:
        dec = 0 if a.is_integer() and b.is_integer() else 1
    fmt = c.get("format", "{:,}" if dec == 0 else "{:,.%df}" % dec)
    every = max(1, int(c.get("every", 1)))

    def num(v):
        v = round(v, dec)
        return fmt.format(int(v) if dec == 0 else v)
    strs = []
    for i, f in enumerate(range(fa, fb)):
        fs_ = fa + ((f - fa) // every) * every if f >= land else f
        strs.append(num(vals[fs_ - fa]))
    n = len(strs)
    # stable head per frame: common prefix with every later frame (h_i = min(lcp(s_i, s_i+1), h_i+1))
    head = [0] * n
    m = len(strs[-1])
    for i in range(n - 1, -1, -1):
        m = min(m, lcp(strs[i], strs[i + 1])) if i < n - 1 else len(strs[i])
        head[i] = m
    small = float(c.get("small", 0.62 if style == "ramp-creep" else 1.0))
    small_n = int(c.get("small_digits", 2)) if small < 1 else 0
    cuts = []                  # per frame: H = s[:head], M = s[head:cut] (full size), S = s[cut:] (small, raised)
    for i in range(n):
        s_, cut = strs[i], len(strs[i])
        if small_n and sum(ch.isdigit() for ch in s_) > small_n:      # "5" or "38" stay full size
            cnt = 0
            while cut > 0 and cnt < small_n:
                cut -= 1
                if s_[cut].isdigit():
                    cnt += 1
        head[i] = min(head[i], cut)
        cuts.append(cut)
    size = L.get("size", 64)
    asc, capr = metrics(L)
    gap = gap_px(L)
    Lt = dict(L, size=size * small)
    asc_t, capr_t = metrics(Lt)
    # colour schedule (accent -> ink), quantised to 2-frame steps
    cc = c.get("color", {"from": "accent", "dur": "16f"} if style == "ramp-creep" else None)
    if cc:
        cc = dict(cc)
        cf0 = t0f + round(T(plan, cc.get("t"), 0.0) * F)
        cdur = max(1, round(T(plan, cc.get("dur", "16f")) * F))
        ca, cb = colour(plan, L, cc.get("from", "accent")), colour(plan, L, cc.get("to"), "ink")

    def col_at(f):
        if not cc:
            return ui.rgba(L.get("color", "#FFFFFF")), 0
        u = min(max((f - cf0) / cdur, 0.0), 1.0)
        st = int(math.ceil(u * cdur / 2))
        u = min(1.0, st * 2 / cdur)
        return ui.mix(ca, cb, H.bezier_y(H.EASE["out-std"], u)), st

    def parts_of(i):
        s_ = strs[i]
        return s_[:head[i]], s_[head[i]:cuts[i]], s_[cuts[i]:]

    def width_of(i):
        h_, m_, t_ = parts_of(i)
        segs = [(H.text_adv(L, h_), h_), (H.text_adv(L, m_), m_), (H.text_adv(Lt, t_), t_)]
        segs = [w for w, x in segs if x]
        return sum(segs) + gap * max(len(segs) - 1, 0)

    pre = c.get("prefix", "")
    suf = c.get("suffix", "")
    pre = {"text": pre} if isinstance(pre, str) else dict(pre)
    suf = {"text": suf} if isinstance(suf, str) else dict(suf)
    pre.setdefault("t", "-3f")
    suf.setdefault("t", "+7f")
    p_txt, s_txt = pre.get("text", ""), suf.get("text", "")
    # suffix slot: Inter digits are proportional ("1" is 0.17 em narrower than "0"), so the number's right edge moves
    # with its digits. "follow": 1 (default) = exact (one suffix overlay per width change, like a re-laid-out line);
    # N = the widest value of each N-frame chunk (chunks also break where the character count changes; never covers
    # a digit, moves <= every N frames, gaps ~0.1 em); "ratchet" = widest so far (fewest moves, largest gaps)
    widths = [width_of(i) for i in range(n)]
    fol = suf.get("follow", 1)
    ratchet = []
    if fol == "ratchet":
        mx = 0.0
        for w in widths:
            mx = max(mx, w)
            ratchet.append(round(mx, 2))
    else:
        K, i = max(1, int(fol)), 0
        while i < n:
            j = i + 1
            while j < n and j - i < K and len(strs[j]) == len(strs[i]):
                j += 1
            ratchet += [round(max(widths[i:j]), 2)] * (j - i)
            i = j
    w_pre = H.text_adv(L, p_txt) if p_txt else 0.0
    w_suf = H.text_adv(L, s_txt) if s_txt else 0.0
    total = w_pre + (gap if p_txt else 0) + ratchet[-1] + (gap if s_txt else 0) + w_suf
    pos = list(L.get("pos", [0, 0]))
    org = L.get("origin", "left")
    gl = pos[0] if org == "left" else (pos[0] - total if org == "right" else pos[0] - total / 2)
    dl = gl + w_pre + (gap if p_txt else 0.0)
    y = pos[1]
    # small tail raised so its cap top meets the head's (cap top = centre - size/2 + ascent - cap)
    tdy = (size - size * small) * 0.5 - (asc * size - asc_t * size * small) + (capr * size - capr_t * size * small)
    ty = y - tdy if small != 1 else y
    base = strip_split(L)
    for k in ("counter", "in", "keys", "out", "sweep", "reveal", "blur", "anim", "origin", "split", "tail", "until", "from"):
        base.pop(k, None)
    pieces = []

    def piece(pid, text, x_left, yy, f0, f1, Lsz=None, color=None, extra=None):
        P = copy.deepcopy(base)
        P.update({"id": pid, "text": text, "from": f"{f0 - sf0}f", "until": f"{f1 - sf0}f"})
        w = H.text_adv(Lsz or L, text)
        P["pos"] = [round(x_left + w / 2, 3), round(yy, 3)]
        if Lsz is not None:
            P["size"] = Lsz["size"]
        if color is not None:
            set_fill(P, rgba=color)
        if extra:
            P.update(extra)
        pieces.append(P)
        return P
    blur_s = float(c.get("blur", 4.0)) if c.get("digit_blur", True) else 0.0
    roll = float(c.get("roll", 0.35)) * capr_t * size * small
    echo = bool(c.get("echo", style == "decay"))
    # runs per part: H runs on (H, colour), M runs on (H, M, colour), S runs on (H, M, S, colour)
    def runs_of(depth):
        out, i = [], 0
        while i < n:
            key = parts_of(i)[:depth] + (col_at(fa + i)[1],)
            j = i + 1
            while j < n and parts_of(j)[:depth] + (col_at(fa + j)[1],) == key:
                j += 1
            out.append((i, j) + parts_of(i))
            i = j
        return out
    nh = nt = ne = 0
    for (i, j, hs, ms, ts_) in runs_of(1):
        if hs:
            piece(f"{L['id']}-h{nh}", hs, dl, y, fa + i, fa + j, color=col_at(fa + i)[0])
            nh += 1
    for kind, depth in (("m", 2), ("s", 3)):
        prev = None
        for (i, j, hs, ms, ts_) in runs_of(depth):
            x = dl + (H.text_adv(L, hs) + gap if hs else 0.0)
            txt, Lsz, yy = (ms, None, y) if kind == "m" else (ts_, Lt if small != 1 else None, ty)
            if kind == "s" and ms:
                x += H.text_adv(L, ms) + gap
            if not txt:
                prev = None
                continue
            P = piece(f"{L['id']}-t{nt}", txt, x, yy, fa + i, fa + j, Lsz=Lsz, color=col_at(fa + i)[0])
            nt += 1
            fast = (j - i) <= 2 and fa + i >= t0f            # rolling: changes every 1-2 frames
            if blur_s and fast:
                P["_tblur_hold"] = {"px": blur_s * (small if kind == "s" else 1.0)}
                if echo and prev is not None and prev[1] != txt:
                    ce = ui.alpha(col_at(fa + i)[0], float(c.get("echo_alpha", 0.35)))
                    piece(f"{L['id']}-e{ne}", prev[1], prev[0], yy - (roll if kind == "s" else roll / max(small, 1e-6)),
                          fa + i, fa + j, Lsz=Lsz, color=ce, extra={"_aux": True, "_tblur_hold": {"px": blur_s * 1.5}})
                    ne += 1
            prev = (x, txt)
    # prefix / suffix
    if p_txt:
        pf = t0f + round(T(plan, pre["t"]) * F)
        pf = min(max(pf, fa), fb - 1)
        P = piece(f"{L['id']}-pre", p_txt, gl, y, pf, fb, color=colour(plan, L, pre.get("color"), "ink"))
        P["in"] = {"p": "none", "t": f"{pf - sf0}f", "dur": pre.get("fade", "4f"), "ease": "linear", "from": {"opacity": 0}}
    if s_txt:
        sf = t0f + round(T(plan, suf["t"]) * F)
        sf = min(max(sf, fa), fb - 1)
        sd = max(1, round(T(plan, suf.get("dur", "16f")) * F))
        lf = max(land, sf + sd)
        c_from = colour(plan, L, suf.get("from_color", "accent"))
        c_land = colour(plan, L, suf.get("land_color"), "ink")
        cuts_s = sorted({sf, fb} | ({lf} if lf < fb else set()) | {fa + k for k in range(1, n) if ratchet[k] != ratchet[k - 1] and sf < fa + k < fb})
        s_from = float(suf.get("scale", 0.6))
        fd = max(1, round(T(plan, suf.get("fade", "4f")) * F))
        pop_e = plan.ease(suf.get("ease", "out"))

        def pop(f):         # the pop (scale from -> 1 over dur, opacity 0 -> 1 over fade), sampled per frame so the
            u = min(max((f - sf) / sd, 0.0), 1.0)            # slot can move under it
            return {"scale": round(s_from + (1 - s_from) * H.bezier_y(pop_e, u), 6), "opacity": round(min(max((f - sf) / fd, 0.0), 1.0), 6)}
        ns = 0
        for f0_, f1_ in zip(cuts_s, cuts_s[1:]):
            sx = dl + ratchet[f0_ - fa] + (gap if s_txt else 0.0)
            P = piece(f"{L['id']}-suf" + (str(ns) if ns else ""), s_txt, sx, y, f0_, f1_, color=c_from if f0_ < lf else c_land)
            P["_fx_segs"] = [{"t": f"{f - sf0}f", "dur": "1f", "from": pop(f), "to": pop(f + 1), "ease": "linear"}
                             for f in range(f0_, min(f1_, sf + max(sd, fd)))]
            ns += 1
    tpl = copy.deepcopy(L)
    tpl["text"] = (p_txt + strs[-1] + s_txt) or strs[-1]
    for k in ("counter", "anim", "split", "sweep", "reveal", "blur"):
        tpl.pop(k, None)
    tpl["origin"] = "left"
    tpl["pos"] = [gl, y]
    tpl["from"] = f"{fa - sf0}f"
    tpl["until"] = f"{fb - sf0}f"
    tpl.pop("tail", None)
    # the template carries the group motion (in / keys / out); pieces keep only their own
    pieces.sort(key=lambda P: int(P["from"][:-1]))
    tag_group(pieces, L, tpl)
    changes = [fa + i for i in range(1, n) if strs[i] != strs[i - 1]]
    f_stop = changes[-1] if changes else fa
    plan.info.append(f"{lid}: counter {style} {num(vals[0])} -> {strs[-1]} at the cut; {len(pieces)} overlays ({nh} head, {nt} "
                     f"changing, {ne} echo, rest prefix / suffix); lands f{land}, last change f{f_stop}")
    stop_warning(plan, shot, L, f_stop, lid)
    return pieces


def stop_warning(plan, shot, L, f_stop, lid):
    """WARN when the counter stops > 30 f before the shot end and no other layer of the shot moves after it."""
    F, sf0, sf1 = plan.F, shot["_f0"], shot["_f1"]
    if sf1 - f_stop <= 30:
        return
    for o in shot.get("layers", []):
        if o.get("id") == L.get("id") or o.get("bg"):
            continue
        for a, b in motion_windows(plan, shot, o):
            if b > f_stop - sf0 + 1 and a < sf1 - sf0:
                return
    plan.warn.append(f"{lid}: the counter stops at f{f_stop}, {sf1 - f_stop}f before the shot ends, and nothing else moves "
                     f"after it: use \"style\": \"ramp-creep\" (creep to the cut) or a live loop")


def motion_windows(plan, shot, o):
    """Approximate animated windows (shot-relative frames) of a layer spec."""
    F = plan.F
    out = []
    end = round((shot["_t1"] - shot["_t0"]) * F)

    def w(t, d):
        a = round(T(plan, t) * F)
        out.append((a, a + max(1, round(T(plan, d) * F))))
    inn = o.get("in")
    if isinstance(inn, dict):
        w(inn.get("t", 0), inn.get("dur", "30f"))
    for k in o.get("keys", []) or []:
        w(k.get("t", 0), k.get("dur", "24f"))
    if isinstance(o.get("out"), dict):
        d = o["out"].get("dur", "14f")
        a = T(plan, o["out"]["t"]) if "t" in o["out"] else (T(plan, o["until"]) if "until" in o else end / F) - T(plan, d)
        w(a, d)
    for k in ("grow", "draw"):
        if isinstance(o.get(k), dict):
            w(o[k].get("t", (inn or {}).get("t", 0) if isinstance(inn, dict) else 0), o[k].get("dur", "16f"))
    for p in o.get("paint", []) or []:
        w(p.get("t", 0), p.get("dur", "12f"))
    c = o.get("counter")
    if isinstance(c, dict):
        if is_counter3(c) and (c.get("style", "ramp-creep") == "ramp-creep" or c.get("creep")):
            out.append((0, end))
        else:
            w(c.get("t", 0), c.get("dur", "72f"))
    if (isinstance(o.get("type"), dict) or o.get("type") is True) and o.get("kind") == "text":
        out.append((0, end))
    sw = o.get("sweep")
    for s in (sw if isinstance(sw, list) else [sw] if isinstance(sw, dict) else []):
        w(s.get("t", "10f"), s.get("dur", "40f"))
    return out


# ---------------------------------------------------------------- 3. vector shapes + draw / paint
def _arc(cx, cy, r, a0, a1):
    """Bezier points (at, in, out) for a circle arc a0 -> a1 (deg, 0 = right, + = clockwise on screen)."""
    n = max(1, int(math.ceil(abs(a1 - a0) / 90.0 - 1e-9)))
    da = (a1 - a0) / n
    k = 4.0 / 3.0 * math.tan(math.radians(da) / 4.0) * r
    pts = []
    for i in range(n + 1):
        a = math.radians(a0 + da * i)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        tx, ty = -math.sin(a), math.cos(a)          # tangent along increasing angle
        pts.append([[x, y], [-tx * k, -ty * k], [tx * k, ty * k]])
    pts[0][1] = [0.0, 0.0]
    pts[-1][2] = [0.0, 0.0]
    return pts


def _smooth(points, s):
    out = []
    n = len(points)
    for i, p in enumerate(points):
        a = points[max(i - 1, 0)]
        b = points[min(i + 1, n - 1)]
        tx, ty = (b[0] - a[0]) / 6.0 * s, (b[1] - a[1]) / 6.0 * s
        if i == 0 or i == n - 1:
            tx, ty = tx * 0.5, ty * 0.5
        out.append([[p[0], p[1]], [-tx, -ty] if i else [0.0, 0.0], [tx, ty] if i < n - 1 else [0.0, 0.0]])
    return out


def _bbox(pts):
    xs, ys = [], []
    for i, (at, ih, oh) in enumerate(pts):
        xs.append(at[0]); ys.append(at[1])
        if i + 1 < len(pts):
            p0 = at
            p1 = [at[0] + oh[0], at[1] + oh[1]]
            nx = pts[i + 1]
            p3 = nx[0]
            p2 = [p3[0] + nx[1][0], p3[1] + nx[1][1]]
            for k in range(1, 16):
                u = k / 16.0
                m = 1 - u
                xs.append(m ** 3 * p0[0] + 3 * m * m * u * p1[0] + 3 * m * u * u * p2[0] + u ** 3 * p3[0])
                ys.append(m ** 3 * p0[1] + 3 * m * m * u * p1[1] + 3 * m * u * u * p2[1] + u ** 3 * p3[1])
    return min(xs), min(ys), max(xs), max(ys)


SHAPE_TYPES = ("line", "path", "check", "ring", "rect")


def build_shape(plan, L, shot=None):
    """"shape": {"type": line|path|check|ring|rect, ...} (display px relative to the layer "pos") -> ShapeGraphic
    with a canvas fitted to the geometry (x "res", default 2, so camera pushes stay sharp); the layer pos moves to the
    canvas centre and "w" is set (1:1 display). Strokes are open paths so "draw" trims them from their start.
      line  {from: [x, y], to: [x, y], width, stroke, cap round}
      path  {points: [[x, y], ...], smooth: 0..1 (Catmull-Rom), closed, width, stroke, fill, cap, join}
      check {size: 40, width, stroke, points: optional 3 points as fractions of size}
      ring  {r, width, stroke, c: [x, y], start: -90 (deg, 0 = 3 o'clock, + clockwise), sweep: 360}
      rect  {w, h, r (corner radius), fill, stroke, width}
    all: "bands" = a fill of hard-edged colour bands (band_fill); "paint" then takes a list of colours"""
    sp = L.get("shape")
    if not isinstance(sp, dict) or "type" not in sp:
        return L
    sp = dict(sp)
    typ = sp.pop("type")
    lid = L.get("id")
    if typ not in SHAPE_TYPES:
        raise ValueError(f"layer {lid}: shape type is one of {SHAPE_TYPES}")
    res = float(sp.get("res", 2))
    wid = float(sp.get("width", 0 if typ == "rect" else 4))
    stroke = ui.rgba(sp.get("stroke", "#FFFFFF" if typ != "rect" else "#00000000"))
    fill = ui.rgba(sp.get("fill", "#00000000" if typ != "rect" else "#FFFFFF"))
    cap = sp.get("cap", "round")
    join = sp.get("join", "round")
    closed = False
    if typ == "line":
        a, b = sp.get("from", [-50, 0]), sp.get("to", [50, 0])
        pts = [[[float(a[0]), float(a[1])], [0, 0], [0, 0]], [[float(b[0]), float(b[1])], [0, 0], [0, 0]]]
    elif typ == "path":
        P = [[float(x), float(y)] for x, y in sp["points"]]
        s = sp.get("smooth", 0)
        s = 1.0 if s is True else float(s or 0)
        pts = _smooth(P, s) if s else [[p, [0, 0], [0, 0]] for p in P]
        closed = bool(sp.get("closed", False))
    elif typ == "check":
        size = float(sp.get("size", 40))
        fr = sp.get("points", [[-0.34, 0.02], [-0.10, 0.25], [0.36, -0.24]])
        pts = [[[x * size, y * size], [0, 0], [0, 0]] for x, y in fr]
        join = sp.get("join", "round")
    elif typ == "ring":
        r = float(sp.get("r", 40))
        cx, cy = sp.get("c", [0, 0])
        a0 = float(sp.get("start", -90))
        pts = _arc(float(cx), float(cy), r, a0, a0 + float(sp.get("sweep", 360)))
        cap = sp.get("cap", "round")
    else:   # rect
        w, h = float(sp.get("w", 100)), float(sp.get("h", 40))
        rr = min(float(sp.get("r", 0)), w / 2, h / 2)
        x0, y0 = -w / 2, -h / 2
        if rr > 0:
            K = 0.5522847498307936 * rr
            pts = [[[x0 + rr, y0], [-K, 0], [0, 0]], [[x0 + w - rr, y0], [0, 0], [K, 0]], [[x0 + w, y0 + rr], [0, -K], [0, 0]],
                   [[x0 + w, y0 + h - rr], [0, 0], [0, K]], [[x0 + w - rr, y0 + h], [K, 0], [0, 0]], [[x0 + rr, y0 + h], [0, 0], [-K, 0]],
                   [[x0, y0 + h - rr], [0, K], [0, 0]], [[x0, y0 + rr], [0, 0], [0, -K]]]
        else:
            pts = [[[x0, y0], [0, 0], [0, 0]], [[x0 + w, y0], [0, 0], [0, 0]], [[x0 + w, y0 + h], [0, 0], [0, 0]], [[x0, y0 + h], [0, 0], [0, 0]]]
        closed = True
    bx0, by0, bx1, by1 = _bbox(pts + ([pts[0]] if closed else []))
    pad = wid / 2 + (wid / 2 if cap in ("round", "square") and not closed else 0) + 2.0
    Wc = int(math.ceil((bx1 - bx0 + 2 * pad) * res / 2.0) * 2)
    Hc = int(math.ceil((by1 - by0 + 2 * pad) * res / 2.0) * 2)
    Wc, Hc = max(Wc, 2), max(Hc, 2)
    if max(Wc, Hc) > 2048:
        res2 = res * 2048.0 / max(Wc, Hc)
        plan.warn.append(f"layer {lid}: shape canvas {Wc}x{Hc} > 2048: res {res} -> {res2:.2f}")
        res = res2
        Wc = min(2048, int(math.ceil((bx1 - bx0 + 2 * pad) * res / 2.0) * 2))
        Hc = min(2048, int(math.ceil((by1 - by0 + 2 * pad) * res / 2.0) * 2))
    mx, my = (bx0 + bx1) / 2, (by0 + by1) / 2
    ox, oy = mx - Wc / (2 * res), my - Hc / (2 * res)
    r6 = lambda v: round(v, 6)    # noqa: E731
    path = [{"at": [r6((at[0] - ox) * res / Wc), r6((at[1] - oy) * res / Hc)],
             "in_handle": [r6(ih[0] * res / Wc), r6(ih[1] * res / Hc)],
             "out_handle": [r6(oh[0] * res / Wc), r6(oh[1] * res / Hc)]} for at, ih, oh in pts]
    g = {"width": Wc, "height": Hc, "path": path, "closed": closed, "fill": list(fill), "stroke": list(stroke),
         "stroke_width": round(wid * res, 3)}
    if wid > 0:
        g["stroke_style"] = {"cap": cap, "join": join}
    for k in ("gradient", "effects", "fill_stops", "fill_range", "fill_axis"):
        if k in sp:
            g[k] = sp[k]
    if sp.get("bands"):
        g.update(band_fill(lid, sp["bands"], pts))
    pos = L.get("pos", [0, 0])
    L["pos"] = [round(pos[0] + mx, 3), round(pos[1] + my, 3)]
    L["w"] = Wc / res
    L["shape"] = g
    L["_box"] = [bx1 - bx0, by1 - by0]
    L["kind"] = "shape"
    return L


def band_stops(bands, cols):
    """The colours of the hard-edged bands that lie inside the shape, twice each (a band starts and ends in its own colour)."""
    if len(cols) != len(bands["at"]) + 1:
        raise ValueError(f"bands: {len(bands['at'])} edges need {len(bands['at']) + 1} colours, not {len(cols)}")
    return [list(ui.rgba(c)) for i, c in enumerate(cols) if i in bands["_in"] for _ in (0, 1)]


def band_fill(lid, bands, pts):
    """"bands": {"dir": "x"|"y", "at": [edge, ...] (px, relative to the layer "pos"), "fill": [one colour more than edges]}
    -> one gradient fill with hard edges: one layer instead of one per band, and no other colour shines through at the rim."""
    k = {"x": 0, "y": 1}[bands.get("dir", "y")]
    v = [p[0][k] for p in pts]
    lo, size = min(v), max(max(v) - min(v), 1e-6)
    cuts = [(float(a) - lo) / size for a in bands["at"]]
    if cuts != sorted(cuts):
        raise ValueError(f"layer {lid}: bands \"at\" must rise")
    e = 0.3 / size                      # the edge is 0.6 px wide: clean, not stepped
    keep = [i for i in range(len(cuts) + 1) if (i == 0 or cuts[i - 1] < 1 - 2 * e) and (i == len(cuts) or cuts[i] > 2 * e)]
    bands["_in"] = keep
    if len(keep) > 8:
        raise ValueError(f"layer {lid}: at most 8 bands in one shape")
    st = band_stops(bands, bands["fill"])
    pos = [0.0] + [q for i in keep[:-1] for q in (cuts[i] - e, cuts[i] + e)] + [1.0]
    wide = max(range(len(keep)), key=lambda i: pos[2 * i + 1] - pos[2 * i])
    bands["_main"] = keep[wide]
    return {"fill": st[2 * wide],      # the gradient paints; "fill" only tells the checks the main colour
            "gradient": {"kind": "linear", "from": st[0], "to": st[-1], "angle": 0.0},
            "fill_axis": [[0.0, 0.0], [1.0, 0.0] if k == 0 else [0.0, 1.0]],
            "fill_stops": [{"position": round(q, 6), "rgba": c} for q, c in zip(pos[1:-1], st[1:-1])], "_bands": bands}


def shape_keys(plan, L, sh, c0, s0):
    """"draw" -> trim_keys, "paint" -> paint_keys on a shape layer (clip-local seconds). Returns the shape dict."""
    dr, pt = L.get("draw"), L.get("paint")
    bands = sh.get("_bands")
    if bands:
        sh = {k: v for k, v in sh.items() if k != "_bands"}
    if not dr and not pt:
        return sh
    sh = dict(sh)
    lid = f"{L['_shot']['id']}.{L['id']}"
    dur_c = None

    def local(t_rel):
        tl = plan.snap(s0 + t_rel) - c0
        if tl < -1e-6:
            plan.warn.append(f"{lid}: draw/paint key at {t_rel:.3f}s is before the clip start - clamped")
        return round(max(tl, 0.0), 6)
    if dr:
        dr = {} if dr is True else dict(dr)
        t = T(plan, dr.get("t", (L.get("in") or {}).get("t")), 0.0)
        d = T(plan, dr.get("dur", "24f"))
        e = plan.ease(dr.get("ease", "out"))
        a, b = float(dr.get("from", 0)), float(dr.get("to", 1))
        st0 = float(dr.get("start", 0))
        off = float(dr.get("offset", 0))
        steps = dr.get("steps") or []
        pts = [(0.0, a)]
        if steps:
            n = len(steps) + 1
            for i, s in enumerate(steps):
                if isinstance(s, (list, tuple)):
                    pts.append((T(plan, s[1]), float(s[0])))
                else:
                    pts.append((d * (i + 1) / n, float(s)))
        pts.append((d, b))
        keys = []
        for i, (tt, v) in enumerate(pts):
            k = {"time": local(t + tt), "start": st0, "end": v, "offset": off}
            if i < len(pts) - 1 and e:
                k["curve"] = list(e)
            if keys and k["time"] <= keys[-1]["time"] + 1e-9:
                continue
            keys.append(k)
        er = dr.get("erase")
        if er:
            er = dict(er)
            te = T(plan, er.get("t"), t + d + 0.5)
            de = T(plan, er.get("dur", "16f"))
            ee = plan.ease(er.get("ease", "in"))
            if local(te) <= keys[-1]["time"]:
                plan.warn.append(f"{lid}: draw.erase must start after the draw ends - ignored")
            else:
                keys.append({"time": local(te), "start": st0, "end": b, "offset": off, **({"curve": list(ee)} if ee else {})})
                keys.append({"time": local(te + de), "start": b, "end": b, "offset": off})
        sh["trim_keys"] = keys
    if pt and bands:
        cur, tracks = band_stops(bands, bands["fill"]), None
        for p in sorted(pt, key=lambda p: T(plan, p.get("t"), 0.0)):
            t, d = T(plan, p.get("t"), 0.0), T(plan, p.get("dur", "12f"))
            new = band_stops(bands, p["fill"])
            tracks = tracks or [[] for _ in cur]
            for tr, a, b in zip(tracks, cur, new):
                if not tr or local(t) > tr[-1]["time"] + 1e-9:
                    tr.append({"time": local(t), "rgba": a})
                tr.append({"time": local(t + d), "rgba": b})
            cur = new
        sh["fill_stop_keys"] = tracks
    elif pt:
        fill = list(ui.rgba(sh.get("fill", [255, 255, 255, 255])))
        stroke = list(ui.rgba(sh.get("stroke", [255, 255, 255, 255])))
        keys = []
        for p in sorted(pt, key=lambda p: T(plan, p.get("t"), 0.0)):
            t = T(plan, p.get("t"), 0.0)
            d = T(plan, p.get("dur", "12f"))
            nf = list(ui.rgba(p["fill"])) if "fill" in p else fill
            ns = list(ui.rgba(p["stroke"])) if "stroke" in p else stroke
            k0 = {"time": local(t), "fill": fill, "stroke": stroke}
            k1 = {"time": local(t + d), "fill": nf, "stroke": ns}
            if keys and k0["time"] <= keys[-1]["time"] + 1e-9:
                keys[-1] = k0 if k0["time"] > keys[-1]["time"] - 1e-9 else keys[-1]
            else:
                keys.append(k0)
            keys.append(k1)
            fill, stroke = nf, ns
        if sh.get("gradient"):
            plan.warn.append(f"{lid}: paint_keys do nothing while the shape has a gradient")
        sh["paint_keys"] = keys
    return sh


def draw_fallback(plan, shot, L):
    """"draw" on a png/ui layer: AstraCut can only trim vector shapes -> pen-mask reveal with a feather (+0.03 s/f)."""
    dr = L.pop("draw")
    dr = {} if dr is True else dict(dr)
    rv = {"t": dr.get("t", (L.get("in") or {}).get("t", 0)), "dur": dr.get("dur", "24f"), "dir": dr.get("dir", "left"),
          "ease": dr.get("ease", "out"), "feather": dr.get("feather", 0.04)}
    L["reveal"] = rv
    plan.info.append(f"{shot['id']}.{L['id']}: draw on a {L.get('kind', 'png')} layer -> pen-mask reveal {rv['dir']} with "
                     f"feather {rv['feather']} (trim_keys need a vector shape: \"kind\": \"shape\" with \"shape\": {{\"type\": ...}})")


# ---------------------------------------------------------------- 4. bar grow
def grow_segs(plan, L, rest, comp, disp, s0):
    """"grow": {from 0.15, dur 16f, ease out, anchor bottom|top|left|right|center, t, fade 4f, h (box px), follow}
    -> segs (t_abs, dur, from, to, curve, tag) on stretch_y + position_y (or stretch_x + position_x) sharing the key
    objects (one curve), so the anchored edge stays fixed (stretch scales about the picture centre).
    "follow": "<id of the body>" on a separate cap piece: translate with the body's moving edge (no stretch)."""
    g = L.get("grow")
    if not g:
        return []
    g = {} if g is True else dict(g)
    W, Hh = plan.W, plan.H
    shot = L["_shot"]
    lid = f"{shot['id']}.{L['id']}"
    follow = g.get("follow")
    if follow:
        body = next((o for o in shot.get("layers", []) if o.get("id") == follow), None)
        if body is None or not body.get("grow"):
            raise ValueError(f"layer {lid}: grow.follow {follow!r} is not a layer with \"grow\" in this shot")
        bg = {} if body["grow"] is True else dict(body["grow"])
        bg.update({k: v for k, v in g.items() if k not in ("follow",)})
        g = bg
        g.setdefault("t", (body.get("in") or {}).get("t", 0))
        bh = g.get("h") or (body.get("_box") or [0, 0])[1] or (body.get("ui") or {}).get("h") or \
            ((body.get("shape") or {}).get("h") if (body.get("shape") or {}).get("type") == "rect" else None)
        if not bh:
            raise ValueError(f"layer {lid}: grow.follow needs \"h\" (the body's box height in display px)")
        hb = float(bh) * (body.get("size", 1.0) if body.get("ui") else 1.0)
    s_from = float(g.get("from", 0.15))
    t = s0 + T(plan, g.get("t", (L.get("in") or {}).get("t")), 0.0)
    d = T(plan, g.get("dur", "16f"))
    e = plan.ease(g.get("ease", "out"))
    anc = g.get("anchor", "bottom")
    if anc not in ("bottom", "top", "left", "right", "center"):
        raise ValueError(f"layer {lid}: grow anchor is bottom, top, left, right or center")
    vert = anc in ("bottom", "top", "center")
    sch, pch = ("stretch_y", "position_y") if vert else ("stretch_x", "position_x")
    if follow:
        hbox = hb
    else:
        hbox = g.get("h")
        if hbox is None:
            box = L.get("_box")
            uisp = L.get("ui") if isinstance(L.get("ui"), dict) else {}
            if box:
                hbox = box[1] if vert else box[0]
            elif ("h" if vert else "w") in uisp:
                hbox = uisp["h" if vert else "w"] * L.get("size", 1.0)
            elif disp:
                hbox = disp[1] if vert else disp[0]
            else:
                hbox = 0.0
        hbox = float(hbox) * L.get("scale", 1.0)
    sign = {"bottom": 1, "right": 1, "top": -1, "left": -1, "center": 0}[anc]

    def shift(s):        # display px the centre sits away from rest along the grow axis
        return sign * (1 - s) * hbox / 2 * (2 if follow else 1)
    rot = math.radians(rest.get("rotation", 0.0))
    if vert:
        ux, uy = -math.sin(rot), math.cos(rot)
    else:
        ux, uy = math.cos(rot), math.sin(rot)
    def pos(s):
        dpx = shift(s)
        return (rest["position_x"] + ux * dpx / (W / 2) / comp, rest["position_y"] + uy * dpx / (Hh / 2) / comp)
    px0, py0 = pos(s_from)
    frm, to = {}, {}
    if not follow:
        frm[sch], to[sch] = s_from, 1.0
    if abs(px0 - rest["position_x"]) > 1e-9:
        frm["position_x"], to["position_x"] = px0, rest["position_x"]
    if abs(py0 - rest["position_y"]) > 1e-9:
        frm["position_y"], to["position_y"] = py0, rest["position_y"]
    segs = [(t, d, frm, to, e, "grow")]
    fd = T(plan, g.get("fade", "4f"))
    if fd > 0:
        # v4: opacity is linear (rule 10; the key lands on its own sub-frame curve slot), v3: the grow curve
        segs.append((t, min(fd, d), {"opacity": 0.0}, {"opacity": rest.get("opacity", 1.0)},
                     None if getattr(plan, "v4", False) else e, "grow-fade"))
    return segs


# ---------------------------------------------------------------- text blur blocks
def text_blur_block(plan, L, hold_dur=None):
    """Default Mod legacy-blur (sigma ~= 0.5 + 24 * strength project px) for a text overlay: "_tblur" {px, dur} goes
    into vfx.in (mixed out linearly over dur), "_tblur_hold" {px} into vfx.hold (rolling counter digits)."""
    out = []
    if "_tblur" in L:
        tb = L["_tblur"]
        s = min(max((float(tb["px"]) * plan.W / 1920.0 - 0.5) / 24.0, 0.0), 1.0)
        out.append(("in", H.vblock(H.mod_source("legacy-blur", {"strength": round(s, 4)}, key="Mod"), T(plan, tb["dur"]))))
    if "_tblur_hold" in L and hold_dur:
        s = min(max((float(L["_tblur_hold"]["px"]) * plan.W / 1920.0 - 0.5) / 24.0, 0.0), 1.0)
        out.append(("hold", H.vblock(H.mod_source("legacy-blur", {"strength": round(s, 4)}, key="Mod"), hold_dur)))
    return out


def fx_segs(plan, L, s0, user_to_ch, rest):
    """"_fx_segs" (internal, from the expansions): [{t, dur, from, to, ease}] with absolute from/to in plan move units."""
    out = []
    for k in L.get("_fx_segs") or []:
        t = s0 + T(plan, k["t"])
        d = max(T(plan, k.get("dur", "1f")), 1.0 / plan.F)
        out.append((t, d, user_to_ch(k.get("from", {}), rest, absolute=True), user_to_ch(k["to"], rest, absolute=True),
                    plan.ease(k.get("ease", "linear")), k.get("tag", "fx")))
    return out


# ---------------------------------------------------------------- entry
def expand(plan, shot, layers):
    """Applied to every layer plan.py is about to resolve (also the parts other expansions produce)."""
    out = []
    for L in layers:
        if isinstance(L.get("shape"), dict) and "type" in L["shape"]:
            build_shape(plan, L, shot)
        if L.get("draw") and L.get("kind", "png") != "shape":
            draw_fallback(plan, shot, L)
        if L.get("paint") and L.get("kind", "png") != "shape":
            plan.warn.append(f"{shot['id']}.{L['id']}: \"paint\" needs a vector shape layer (paint_keys); ignored")
        if "counter" in L and L.get("kind") == "text":
            out += expand(plan, shot, H.expand_counter(plan, shot, L))
        elif L.get("anim") == "rise-blur" and L.get("kind") == "text":
            out += H.expand_rise(plan, shot, L)
        elif (isinstance(L.get("type"), dict) or L.get("type") is True) and L.get("kind") == "text":
            out += expand_type(plan, shot, L)
        elif is_split3(L):
            out += expand_split(plan, shot, L)
        else:
            out.append(L)
    return out
