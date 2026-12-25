"""ailook.py: find the colour, motion and copy cliches that read as AI-made (numpy; Pillow and ffmpeg only for `frames`).

A clean result does not mean the work looks good: this finds known cliches, nothing else. Rules, numbers and the nearest
working combination for each forbidden one: ../references/color.md sections 7-9.

  python -X utf8 ailook.py plan PLAN.json [--theme theme.json] [--all]    the plan format itself: text, shapes, ui parts and
                                                             card items, backgrounds, glows, gradients, blobs, mods, joins
  python -X utf8 ailook.py palette theme.json|palette.json|facts.json     bg + accents (+ headline, gradients, blobs, glows)
  python -X utf8 ailook.py frames VIDEO.mp4 | FRAME.png ...  rendered pixels, one frame per second (PNG or raw, never JPEG)
  python -X utf8 ailook.py copy TEXT.json                    {"headlines":[],"buttons":[],"labels":[],"ui_values":[]}
      -> one line per finding "LEVEL RULE: message", exit 1 on any FAIL.

From Python (plan.py, palette.py):
  check_plan(plan, theme=None, base_dir=None, extra=False) -> [(level, rule, message)], level FAIL | WARN | INFO.
      plan = the plan dict, or plan.py's Plan object (its .p and .path are used). theme = a theme / palette dict; without it
      the plan's own "palette" path is read (relative to base_dir). Never writes, never renders.
  check_hook(plan)  for plan.py check: appends "FAIL ailook ..." / "ailook ..." lines to plan.warn (FAIL also to plan.fails) and
      plan.info, never raises.
  check_theme(theme) -> findings of the palette file itself.   shot_colors(plan, theme) -> per shot: bases, dark, uses, glows,
      gradients, blobs, hues, accent_pct (estimated share of the frame) for other checks.

"brand" in a palette or theme file = the client's own official hexes: they are exempt from C8, and C3 / C6 become WARN.
Facts file: {"bg": hex, "accents": [hex], "headline": "sans|serif", "brand": [hex],
             "gradients": [{"kind": "linear|radial|conic", "stops": [hex], "use": "headline|text|bg|ribbon|button"}],
             "blobs": [hex], "glows": [{"color": hex, "alpha": 0-1, "blur": px, "dx": px, "dy": px, "span": 0-1}]}
A glow with span <= 0.5 is a rim light (uneven edge light, 20-40 % of the outline) and never a halo.
"""
import argparse
import json
import math
import os
import re
import statistics
import subprocess
import sys
from itertools import combinations

import numpy as np

# ------------------------------------------------------------------ colour math (OKLCH)
_M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                [0.0883024619, 0.2817188376, 0.6299787005]])
_M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
                [0.0259040371, 0.7827717662, -0.8086757660]])
HEX = re.compile(r"^#(?:[0-9A-Fa-f]{3,4}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})$")


def oklch(rgb):
    """(..., 3) sRGB 0..255 -> L, C, h (degrees)."""
    c = np.asarray(rgb, float) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    o = np.cbrt(c @ _M1.T) @ _M2.T
    return o[..., 0], np.hypot(o[..., 1], o[..., 2]), np.degrees(np.arctan2(o[..., 2], o[..., 1])) % 360


def lch(hx):
    s = hx.lstrip("#")
    return tuple(float(x) for x in oklch([int(s[i:i + 2], 16) for i in (0, 2, 4)]))


def de_ok(a, b):
    (l1, c1, h1), (l2, c2, h2) = lch(a), lch(b)
    r1, r2 = math.radians(h1), math.radians(h2)
    return math.sqrt((l1 - l2) ** 2 + (c1 * math.cos(r1) - c2 * math.cos(r2)) ** 2 + (c1 * math.sin(r1) - c2 * math.sin(r2)) ** 2)


def hue_dist(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def _in(h, lo, hi):
    return lo <= h < hi if lo < hi else (h >= lo or h < hi)


DARK = 0.35                       # OKLCH L below = dark base
SAT = 0.09                        # chroma from which a colour counts as saturated


def is_cyan(t):
    return t[1] >= .10 and _in(t[2], 190, 235)


def is_magenta(t):
    return t[1] >= .13 and _in(t[2], 325, 10)


def is_violet(t):
    return t[1] >= .10 and _in(t[2], 265, 315)


def is_cream(t):
    return t[0] >= .93 and .004 <= t[1] <= .045 and _in(t[2], 50, 115)


def is_terracotta(t):
    return .50 <= t[0] <= .76 and .08 <= t[1] <= .17 and _in(t[2], 25, 60)


def is_tinted_dark(t):
    return t[0] < DARK and t[1] >= .025 and _in(t[2], 255, 300)


DEFAULTS = "#6366F1 #4F46E5 #818CF8 #8B5CF6 #7C3AED #A78BFA #A855F7 #9333EA #667EEA #764BA2 #D946EF".split()
EXACT = {"#6366F1", "#8B5CF6", "#A855F7", "#667EEA", "#764BA2"}      # drawn on 0 of 52 real pages
SERIF = re.compile(r"(?<!sans )(?<!sans-)\bserif\b|quadrant|tiempos|domaine|garamond|playfair|fraunces|melange|georgia|times|lora|"
                   r"canela|newsreader|recoleta|signifier|copernicus|cooper|baskerville|didot|bodoni|caslon|instrument serif", re.I)


def families(hexes):
    """Hue centres of the saturated colours, strongest first, each 30 deg or more from the others."""
    out = []
    for t in sorted((lch(h) for h in hexes), key=lambda t: -t[1]):
        if t[1] >= SAT and all(hue_dist(t[2], f) >= 30 for f in out):
            out.append(t[2])
    return out


# ------------------------------------------------------------------ C rules
def rules_palette(p, trio_level="FAIL"):
    """C1-C10 on one set of colour facts (see the module doc)."""
    out = []
    bg = lch(p["bg"])
    brand = {b.upper()[:7] for b in p.get("brand", [])}
    acc = [(a.upper()[:7], lch(a)) for a in p.get("accents", [])]
    dark = bg[0] < DARK

    def pick(test):
        return next((a for a, t in acc if test(t)), None)
    cy, mg, vi, te = pick(is_cyan), pick(is_magenta), pick(is_violet), pick(is_terracotta)
    if dark and cy and mg:
        out.append(("FAIL", "C1 neon pair", f"cyan {cy} + magenta {mg} on dark {p['bg']}: keep one hue"))
    if is_tinted_dark(bg) and cy and vi:
        out.append((trio_level, "C2 navy + cyan + violet", f"{cy} + {vi} on tinted dark {p['bg']}: neutral dark base, one of the two"))
    if is_cream(bg) and p.get("headline") == "serif" and te:
        out.append(("WARN" if te in brand else "FAIL", "C3 cream + serif + terracotta",
                    f"{p['bg']} + serif headline + {te}: change one of the three (sans headline, or another accent)"))
    for g in p.get("glows", []):
        t = lch(g["color"])
        if (t[1] >= .06 and abs(g.get("dx", 0)) <= 1 and abs(g.get("dy", 0)) <= 1 and g.get("blur", 0) >= 12
                and g.get("alpha", 1) >= .10 and g.get("span", 1.0) > .5):
            out.append(("FAIL" if g["alpha"] >= .20 else "WARN", "C4 halo glow",
                        f"{g['color'][:7]} alpha {g['alpha']:.2f} blur {g['blur']:.0f} px with no offset: no glow, or an uneven rim "
                        f"(ui edge_light span .2-.4)" + _at(g)))
    for g in p.get("gradients", []):
        out += _gradient(g, brand, p.get("measured") or [])
    for a, _ in acc:
        near = next((d for d in DEFAULTS if de_ok(a, d) <= .02), None)
        if near and a not in brand:
            out.append(("FAIL" if a in EXACT else "WARN", "C8 library default hue", f"{a} ~ {near}: take the client's own hex"))
    blobs = [b for b in p.get("blobs", []) if lch(b)[1] >= .06]
    if dark and len(blobs) >= 2:
        two = max(hue_dist(lch(a)[2], lch(b)[2]) for a, b in combinations(blobs, 2)) >= 25
        out.append(("FAIL" if two else "WARN", "C10 blurred colour blobs",
                    f"{len(blobs)} on {p['bg']} ({', '.join(b[:7] for b in blobs[:4])}): one light source per shot"))
    fam = families([a for a, _ in acc])
    if len(fam) >= 4:
        out.append(("WARN", "C9 hue families", f"{len(fam)} saturated hues in one frame: fine for illustration or a logo wall, else cut to 1-2"))
    return out


def _at(d):
    return f" [{d['at']}]" if d.get("at") else ""


def _gradient(g, brand, measured):
    st = [(c, lch(c)) for c in g["stops"]]
    sat = [(c, t) for c, t in st if t[1] >= SAT]
    span = max([hue_dist(a[1][2], b[1][2]) for a, b in combinations(sat, 2)] or [0])
    violet = any(is_violet(t) for _, t in sat)
    use, kind = g.get("use"), g.get("kind", "linear")
    name = " > ".join(c[:7] for c, _ in st[:6]) + _at(g)
    own = bool(measured) and all(min(de_ok(c, m) for m in measured) <= .02 for c, _ in sat)     # the reference's own ramp
    soft = any(c.upper()[:7] in brand for c, _ in st)
    if use == "headline" and violet and span >= 25:
        return [("FAIL", "C5 violet gradient headline", f"{name} hue spread {span:.0f}: two solid tones (ink + muted, or white + accent)")]
    if use == "text" and violet and span >= 25:
        return [("WARN", "C5 violet gradient text", f"{name} hue spread {span:.0f}: solid accent, or keep the spread under 25")]
    if (use in ("bg", "ribbon", "button") and kind == "linear" and len(sat) >= 2 and len(sat) == len(st)
            and all(_in(t[2], 250, 335) and t[1] >= .10 for _, t in sat) and span >= 15):
        return [("WARN" if use == "button" or soft or own else "FAIL", "C6 indigo-violet ramp", f"{name}: solid fill, or stay in one hue")]
    if use in ("bg", "ribbon") and span > 60 and not own:
        return [("WARN", "C7 wide-hue gradient", f"{name} hue spread {span:.0f}: fine only as the whole picture of one shot, >= 5 stops")]
    return []


def check_theme(th):
    """Findings of a palette.json / theme.json itself."""
    if isinstance(th.get("accents"), list):                        # a facts file
        return rules_palette(th)
    f = theme_facts(th)
    T = f["T"]
    if not f["bg"]:
        return [("INFO", "palette", "no bg yet: run palette.py theme")]
    acc = [T[k] for k in ("accent", "accent2") if _solid(T.get(k))]
    return rules_palette({"bg": f["bg"], "accents": acc, "brand": f["brand"], "headline": th.get("headline")})


def theme_facts(th):
    th = th or {}
    m = re.compile(r"#[0-9A-Fa-f]{6}")
    pal = th.get("palette") if isinstance(th.get("palette"), dict) else th
    acc = [m.search(v).group(0).upper() for v in (pal.get("accents") or {}).values() if isinstance(v, str) and m.search(v)] \
        if isinstance(pal.get("accents"), dict) else []
    T = th.get("theme") if isinstance(th.get("theme"), dict) else {}
    fill = {k: T[k][:7].upper() for k in (th.get("fill_only") or []) if isinstance(T.get(k), str)}
    return {"bg": th.get("bg"), "T": T, "brand": [b for b in th.get("brand") or [] if _solid(b)], "measured": acc,
            "fill_only": fill, "small_text": th.get("small_text") or {}}


# ------------------------------------------------------------------ plan -> colour facts
def _solid(v):
    return isinstance(v, str) and bool(HEX.match(v.strip()))


def _hex(v):
    """'#rgb[a]' / '#rrggbb[aa]' / [r,g,b(,a)] ints 0-255 or floats 0-1 -> ('#RRGGBB', alpha) or None."""
    if _solid(v):
        s = v.strip().lstrip("#")
        if len(s) in (3, 4):
            s = "".join(c * 2 for c in s)
        return "#" + s[:6].upper(), (int(s[6:8], 16) / 255 if len(s) == 8 else 1.0)
    if isinstance(v, (list, tuple)) and len(v) in (3, 4) and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
        unit = max(v) <= 1                                                          # the rule of modlib.py
        c = [x * 255 if unit else x for x in v[:3]]
        return "#%02X%02X%02X" % tuple(int(round(min(255, max(0, x)))) for x in c), ((v[3] if unit else v[3] / 255) if len(v) == 4 else 1.0)
    return None


def _frames(x, F=60):
    """Plan time ('24f' | '1.5s' | '400ms' | seconds) -> frames, None when it is a reference."""
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return round(x * F)
    m = re.match(r"^\s*(-?[\d.]+)\s*(f|s|ms)?\s*$", str(x))
    if not m:
        return None
    v = float(m[1])
    return round(v if m[2] == "f" else v * F / 1000 if m[2] == "ms" else v * F)


def _num(v, ref, default):
    if isinstance(v, str) and v.strip().endswith("%"):
        try:
            return float(v.strip()[:-1]) / 100 * ref
        except ValueError:
            return default
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


# parts drawn in the accent colour when the spec names none: item type -> (paint, share of its box)
IMPLICIT = {"progress": ("accent-grad", .6), "sparkline": ("accent-grad", .10), "area_chart": ("accent-grad", .15), "donut": ("accent", .3),
            "progress_ring": ("accent", .3), "checkbox": ("accent-grad", .9), "bar_chart": ("accent-grad-v", .1), "input": ("accent-grad", .1)}
ART = {"image", "art", "avatar", "avatar_stack", "avatar_art", "app_icon", "collage", "lut", "noise", "cursor", "screen"}   # pictures
RIM = re.compile(r"edge|rim|comet|orbit|outline", re.I)
BLOB = re.compile(r"blob|orb|aurora|mesh|bokeh", re.I)


class Facts:
    """Colours of one shot. uses: (hex, area px, role text|fill|line|glow|mod, place, big text?)."""

    def __init__(self, sid, W, H, T, presets):
        self.id, self.W, self.H, self.T, self.presets = sid, W, H, T, presets
        self.bases, self.uses, self.glows, self.gradients, self.blobs = [], [], [], [], []
        self.headline, self.texts, self.values = "sans", [], []
        self.dur = 0

    # --- paints
    def tok(self, v, T):
        if v == "accent-grad":
            return {"linear": [T.get("accent"), T.get("accent2")]}
        if v == "accent-grad-v":
            return T.get("accent")
        return T.get(v, v) if isinstance(v, str) else v

    def paint(self, v, T):
        """-> (kind, [(hex, alpha)...]) or None."""
        v = self.tok(v, T)
        c = _hex(v)
        if c:
            return "solid", [c]
        if isinstance(v, list) and v and isinstance(v[0], dict) and "rgba" in v[0]:  # set.fill_gradient [{position, rgba}]
            v = {"linear": v}
        elif isinstance(v, list) and v and not isinstance(v[0], (int, float)):        # border [colour, width]
            return self.paint(v[0], T)
        if isinstance(v, dict):
            kind = next((k for k in ("linear", "radial", "conic") if k in v), None)
            raw = v.get(kind) if kind else (v.get("stops") or v.get("fill_stops"))
            if raw is None and "from" in v and "to" in v:                            # native shape gradient
                kind, raw = v.get("kind", "linear"), [v["from"], v["to"]]
            if isinstance(raw, list):
                st = []
                for s in raw:
                    if isinstance(s, dict):
                        s = s.get("rgba", s.get("color"))
                    elif isinstance(s, list) and len(s) == 2 and not isinstance(s[1], (int, float)):
                        s = s[1]
                    c = _hex(self.tok(s, T))
                    if c:
                        st.append(c)
                if st:
                    return kind or v.get("kind", "linear"), st
            c = _hex(self.tok(v.get("color"), T)) if "color" in v else None
            return ("solid", [c]) if c else None
        return None

    def use(self, v, area, role, at, T, op=1.0, big=False, grad=None):
        p = self.paint(v, T)
        if not p:
            return
        kind, st = p
        for hx, a in st:
            if a * op > .02:
                self.uses.append((hx, area / len(st) * a * op, role, at, big))
        vis = [hx for hx, a in st if a * op >= .3]
        if kind != "solid" and len(vis) >= 2 and grad:
            self.gradients.append({"kind": kind, "stops": vis, "use": grad, "at": at})

    def glow(self, g, at, T, op=1.0, blur=24.0, area=1e9):
        """CSS-like glow / shadow dict -> halo candidate."""
        for s in g if isinstance(g, list) else [g]:
            if not isinstance(s, dict):
                continue
            c = _hex(self.tok(s.get("color", "accent"), T))
            if c and area >= 1600:                                                   # a 40 px dot may shine
                self.glows.append({"color": c[0], "alpha": c[1] * s.get("opacity", 1.0) * op, "blur": _num(s.get("blur"), 1, blur),
                                   "dx": _num(s.get("x"), 1, 0), "dy": _num(s.get("y"), 1, 0), "at": at})

    # --- ui specs
    def theme_of(self, spec, T):
        ui = _ui()
        if spec.get("theme") in (ui.THEMES if ui else {}):
            T = dict(ui.THEMES[spec["theme"]])
        T = dict(T)
        for k in ("accent", "accent2", "good", "bad", "fg", "fg2", "fg3"):
            if k in spec:
                T[k] = self.tok(spec[k], T)
        return T

    def text(self, v, size, at, T, color, op=1.0, grad=True, content=False):
        s = v if isinstance(v, str) else ""
        n = max(1, len(s))
        words = len(s.split())
        big = size >= .05 * self.H
        self.use(color, n * size * .5 * size * .22, "text", at, T, op, big,
                 grad=("headline" if big and words >= 3 else "text") if grad else None)
        if s.strip():
            self.texts.append((s.strip(), "headline" if size >= .035 * self.H and not content else "content", at))

    def part(self, spec, at, op=1.0):
        if not isinstance(spec, dict):
            return
        t = spec.get("type")
        T = self.theme_of(spec, self.T)
        if t == "bg":
            return self.background(spec, at, op)
        if t in ART:
            return
        if t == "glow":
            c = _hex(self.tok(spec.get("color", "accent"), T))
            r = _num(spec.get("r"), self.W, 300)
            if c and c[1] * op >= .08 and r >= .06 * self.W:
                self.blobs.append(c[0])
                self.uses.append((c[0], math.pi * r * r * .25 * spec.get("squash", 1.0) * c[1] * op, "glow", at, False))
            return
        if t == "ribbon":
            ln = 1.2 * _num(spec.get("w"), self.W, self.W)
            return self.use({"linear": spec.get("colors") or [T.get("accent2"), T.get("accent")]}, ln * _num(spec.get("width"), 1, 200) * .5,
                            "glow", at, T, op * spec.get("opacity", 1.0), grad="ribbon")
        if t == "bokeh":
            cols = [c for c in (_hex(self.tok(x, T)) for x in spec.get("colors") or []) if c and lch(c[0])[1] >= .06]
            if len(families([c[0] for c in cols])) >= 2:
                self.blobs += [c[0] for c in cols]
            return
        if t == "sparkle":
            return
        if t == "text":
            size = _num(spec.get("size"), 1, 0) or _num(spec.get("cap"), 1, 0) * (self.H if _num(spec.get("cap"), 1, 0) <= 1 else 1) * 1.38 or 120
            if SERIF.search(str(spec.get("font", ""))) and size >= .05 * self.H:
                self.headline = "serif"
            if spec.get("text"):
                self.text(spec["text"], size, at, T, spec.get("fill", spec.get("color", "#FFFFFF")), op)
            self.runs(spec, size, at, T, op)
            if spec.get("key"):
                self.text(str(spec["key"]), size, at, T, spec.get("key_fill", T.get("accent")), op)
            if spec.get("glow"):
                self.glow(spec["glow"], at, T, op, 40)
            return
        w, h = _num(spec.get("w"), self.W, 320), _num(spec.get("h"), self.H, 80)
        area = w * h
        role = "bg" if area >= .25 * self.W * self.H else "button"
        if t in ("card", "pill"):
            if spec.get("fill") is not None:
                self.use(spec["fill"], area, "fill", at, T, op, grad=role)
            if spec.get("text"):
                self.text(str(spec["text"]), _num(spec.get("size"), 1, 20), at, T, spec.get("color", "#FFFFFF"), op)
                if t == "pill":
                    self.texts[-1] = (self.texts[-1][0], "button", at)
            self.dress(spec, w, h, at, T, op)
            self.items(spec.get("items"), w, h, at, T, op)
        elif t == "ring":
            self.use(spec.get("color", "#FFFFFF"), math.pi * _num(spec.get("size"), 1, 56) * _num(spec.get("width"), 1, 3), "line", at, T, op)
        else:                                                                        # a card item as a standalone part
            self.items([dict(spec, t=t)], self.W, self.H, at, T, op)

    def dress(self, d, w, h, at, T, op):
        """border, glow, shadow, edge light of a box."""
        b = d.get("border")
        if b:
            wd = b.get("width", 1.5) if isinstance(b, dict) else (b[1] if isinstance(b, list) and len(b) > 1 and isinstance(b[1], (int, float)) else 1)
            self.use(b, 2 * (w + h) * wd, "line", at, T, op)
        if isinstance(d.get("glow"), dict):
            self.glow(d["glow"], at, T, op, 24, w * h)
        if isinstance(d.get("shadow"), (dict, list)):
            self.glow([s for s in (d["shadow"] if isinstance(d["shadow"], list) else [d["shadow"]]) if isinstance(s, dict)], at, T, op, 24, w * h)
        el = d.get("edge_light")
        if el:
            el = el if isinstance(el, dict) else {}
            c = _hex(self.tok(el.get("color", "accent"), T))
            if c:
                self.glows.append({"color": c[0], "alpha": min(1.0, .5 * el.get("glow", 1.0)), "blur": 2 * el.get("blur", 10), "at": at,
                                   "span": el.get("span", .3)})
                self.uses.append((c[0], 2 * (w + h) * el.get("span", .3) * el.get("width", 2), "line", at, False))

    def runs(self, it, size, at, T, op):
        for line in it.get("lines") or []:
            for r in line if isinstance(line, list) else [line]:
                if isinstance(r, str):
                    self.texts.append((r, "headline" if size >= .035 * self.H else "content", at))
                elif isinstance(r, dict):
                    self.text(str(r.get("text", "")), _num(r.get("size"), 1, size), at, T, r.get("fill", r.get("color", it.get("fill", "fg"))), op)

    def items(self, items, W, H, at, T, op):
        for it in items or []:
            if not isinstance(it, dict):
                continue
            t = it.get("t", "")
            T2 = self.theme_of(it, T)
            here = f"{at}/{it['id']}" if it.get("id") else f"{at}/{t}"
            if t in ART:
                continue
            w, h = _num(it.get("w"), W, None), _num(it.get("h"), H, None)
            d = _num(it.get("d", it.get("size")), min(W, H), 24)
            if t == "text":
                size = _num(it.get("size"), 1, 16)
                if it.get("text") is not None:
                    self.text(str(it["text"]), size, here, T2, it.get("fill", it.get("color", "fg")), op, content=True)
                    self.values.append(str(it["text"]))
                self.runs(it, size, here, T2, op)
                continue
            if t in ("badge", "icon", "app_icon", "dots", "sparkle", "divider", "tabs"):
                area = {"badge": 26 * (20 + 8 * len(str(it.get("text", "")))) * (1.0 if it.get("solid") else .18), "divider": 200, "tabs": 0}.get(t, .3 * d * d)
                for k in ("fill", "color"):
                    self.use(it.get(k), area, "text" if t == "badge" and k == "color" else "fill", here, T2, op, grad="button")
                if it.get("text"):
                    self.texts.append((str(it["text"]), "label", here))
                continue
            if w is None or h is None:
                w, h = (w or d), (h or (w * .5 if w else d))
            area = w * h
            if t == "progress":
                area = w * h * float(it.get("value", 1) if isinstance(it.get("value", 1), (int, float)) else 1)
            elif t in ("line", "sparkline"):
                area = w * 3 + 0.0
            elif t == "circle":
                area = d * d * .785
            for k in ("fill", "hfill", "on_fill", "icon_fill", "button_fill", "spark_color", "stroke"):
                if k in it and not (t == "toggle" and k == "on_fill" and not it.get("on")):
                    self.use(it[k], area * (1.0 if k == "fill" else .3), "fill", here, T2, op, grad="bg" if area >= .25 * self.W * self.H else "button")
            if "color" in it:
                self.use(it["color"], area * .1, "line", here, T2, op, grad="button")
            if "accent" in it and t in ("kanban_col", "tabs"):
                self.use(it["accent"], 90, "fill", here, T2, op)
            if t in IMPLICIT and not any(k in it for k in ("fill", "color", "hfill", "segments", "button_fill")):
                p, share = IMPLICIT[t]
                self.use(p, (w * h if t != "progress" else area) * share, "fill", here, T2, op, grad="button")
            self.dress(it, w, h, here, T2, op)
            for k in ("title", "label", "sub", "value", "delta", "placeholder"):
                if isinstance(it.get(k), str):
                    self.texts.append((it[k], "label", here))
                    if k in ("value", "delta"):
                        self.values.append(it[k])
            for row in it.get("rows") or []:
                for cell in row if isinstance(row, list) else [row]:
                    v = cell if isinstance(cell, str) else (cell.get("text") if isinstance(cell, dict) else None)
                    if isinstance(v, str):
                        self.values.append(v)
                        self.texts.append((v, "label", here))
            self.items(it.get("items") if isinstance(it.get("items"), list) else None, w, h, here, T2, op)

    def background(self, spec, at, op):
        spec = {**self.presets.get(spec.get("preset"), {}), **{k: v for k, v in spec.items() if k != "preset"}}
        g = self.paint(spec.get("gradient"), self.T) if spec.get("gradient") else None
        base = _hex(self.tok(spec.get("base"), self.T))
        if g:
            st = [c for c, a in g[1]]
            self.bases.append(sorted(st, key=lambda c: lch(c)[0])[len(st) // 2])
            self.gradients.append({"kind": g[0], "stops": st, "use": "bg", "at": at})
        elif base:
            self.bases.append(base[0])
        for m in spec.get("mesh") or []:
            c = _hex(self.tok(m[2], self.T)) if isinstance(m, list) and len(m) > 2 else None
            if c and lch(c[0])[1] >= .06 and c[1] * op >= .08:
                self.blobs.append(c[0])
        for b in spec.get("blobs") or []:
            c = _hex(self.tok(b.get("color"), self.T)) if isinstance(b, dict) else None
            if c and lch(c[0])[1] >= .06 and c[1] * op >= .08:
                self.blobs.append(c[0])

    # --- layers
    def layer(self, l):
        at = f"{self.id}.{l.get('id', '?')}"
        op = l.get("opacity", 1.0) if isinstance(l.get("opacity", 1.0), (int, float)) else 1.0
        kind = l.get("kind", "png")
        T = self.T
        if kind == "text":
            size = _num(l.get("size"), self.H, 64)
            grad = l.get("gradient") or (l.get("set") or {}).get("fill_gradient")
            self.text(str(l.get("text", "")), size, at, T, grad or l.get("color", "#FFFFFF"), op)
            if SERIF.search(str(l.get("font", ""))) and size >= .05 * self.H:
                self.headline = "serif"
            for c in (l.get("word_color") or {}).values() if isinstance(l.get("word_color"), dict) else []:
                self.use(c, 4 * size * .5 * size * .22, "text", at, T, op, size >= .05 * self.H)
            st = l.get("set") or {}
            if st.get("glow_color") and st.get("glow_intensity", 0):
                c = _hex(st["glow_color"])
                if c:
                    self.glows.append({"color": c[0], "alpha": c[1] * st["glow_intensity"] / 100, "blur": st.get("glow_blur", 0) + st.get("glow_range", 0), "at": at})
        elif kind == "shape":
            sh = l.get("shape") or {}
            w = _num(l.get("w", sh.get("width") if sh.get("type") != "line" else None), self.W, _num(sh.get("w"), self.W, 200))
            h = _num(sh.get("h", sh.get("height")), self.H, w if sh.get("type") in ("circle", "ellipse", "ring") else 80)
            if sh.get("type") in ("line", "check", "path", "curve"):
                a, b = sh.get("from", [0, 0]), sh.get("to", [w, 0])
                ln = math.hypot(b[0] - a[0], b[1] - a[1]) if isinstance(a, list) and isinstance(b, list) else w
                self.use(sh.get("stroke", sh.get("fill")), ln * _num(sh.get("width"), 1, 3), "line", at, T, op)
            else:
                big = w * h >= .25 * self.W * self.H
                self.use(sh.get("gradient") or sh.get("fill"), w * h, "fill", at, T, op, grad="bg" if big else "button")
                self.use(sh.get("stroke"), 2 * (w + h) * _num(sh.get("stroke_width", sh.get("width") if sh.get("type") == "ring" else 0), 1, 0), "line", at, T, op)
                if l.get("bg") and sh.get("fill") and _hex(sh["fill"]):
                    self.bases.append(_hex(sh["fill"])[0])
            for e in sh.get("effects") or []:
                c = _hex(e.get("color")) if e.get("kind") in ("glow", "drop_shadow") else None
                if c:
                    off = e.get("offset") or [0, 0]
                    self.glows.append({"color": c[0], "alpha": c[1] * e.get("amount", 1.0) * op, "blur": e.get("radius", 0), "dx": off[0], "dy": off[1], "at": at})
        elif isinstance(l.get("ui"), dict):
            self.part(l["ui"], at, op)
        for m in _mods(l):
            self.mod(m, at)

    def mod(self, m, at):
        name = m["mod"]
        feat = name.rsplit("/", 1)[-1]
        kind, defaults = _mod_feature(name, self.mod_dirs)
        par = {**defaults, **(m.get("params") or {})}
        cols = {k: c for k, c in ((k, _hex(self.tok(v, self.T))) for k, v in par.items()) if c and c[1] >= .1}
        for k, ks in (m.get("keys") or {}).items():                                 # keyed colours: the last key stays longest
            c = _hex(self.tok(ks[-1][1], self.T)) if isinstance(ks, list) and ks and isinstance(ks[-1], list) and len(ks[-1]) > 1 else None
            if c:
                cols[k] = c
        if not cols:
            return
        at = f"{at}:{feat}"
        under = m.get("under") or kind == "generator"
        sat = [c[0] for c in cols.values() if lch(c[0])[1] >= .06]
        if under:
            self.bases.append(min((c[0] for c in cols.values()), key=lambda h: lch(h)[0]) if any(self.dark_of(b) for b in self.bases) or not self.bases
                              else max((c[0] for c in cols.values()), key=lambda h: lch(h)[0]))
            if BLOB.search(feat):
                self.blobs += sat
            else:
                self.gradients.append({"kind": "linear", "stops": [c[0] for c in cols.values()], "use": "bg", "at": at})
        for k, (hx, a) in cols.items():
            self.uses.append((hx, (.02 if under else .002) * self.W * self.H * a, "mod", at, False))
            if re.search(r"glow|halo|bloom", k + feat, re.I) and not RIM.search(feat) and not m.get("_text"):
                num = [par[x] for x in ("alpha", "gain", "intensity", "strength", "opacity") if isinstance(par.get(x), (int, float))]
                blur = [par[x] for x in ("blur", "halo", "radius", "glow_px") if isinstance(par.get(x), (int, float))]
                self.glows.append({"color": hx, "alpha": min(1.0, a * (num[0] if num and num[0] <= 1 else .15)), "blur": blur[0] if blur else 24, "at": at})

    @staticmethod
    def dark_of(hx):
        return lch(hx)[0] < DARK

    # --- summary
    def shares(self):
        """{hex: share of the frame} (estimate: boxes, no overlap or camera), pictures left out."""
        out = {}
        for hx, area, _, _, _ in self.uses:
            out[hx] = out.get(hx, 0.0) + area / (self.W * self.H)
        return out

    def summary(self):
        sh = self.shares()
        acc = {h: v for h, v in sh.items() if lch(h)[1] >= SAT}
        base = self.bases[0] if self.bases else None
        return {"id": self.id, "dur": self.dur, "bases": list(dict.fromkeys(self.bases)), "dark": self.dark_of(base) if base else None,
                "field": bool(base) and lch(base)[1] >= SAT, "accents": dict(sorted(acc.items(), key=lambda kv: -kv[1])),
                "accent_pct": round(100 * min(1.0, sum(acc.values())), 2), "hues": [round(f) for f in families([h for h, v in acc.items() if v >= .0015])],
                "headline": self.headline, "uses": self.uses, "glows": self.glows, "gradients": self.gradients, "blobs": self.blobs,
                "texts": self.texts, "values": self.values}

    mod_dirs = ()


def _ui():
    """ui.py for its THEMES and BG_PRESETS (None when it cannot be imported: Pillow missing)."""
    if not hasattr(_ui, "mod"):
        try:
            import ui
            _ui.mod = ui
        except Exception:
            _ui.mod = None
    return _ui.mod


def _mods(o):
    """Mod items of a layer, a shot or the plan ({"mod": "mod.id/feature", params, keys, ...}, see modlib.py): "mods", "vfx",
    "anim", "join", at any depth outside "ui" and "shape"."""
    if isinstance(o, dict):
        if isinstance(o.get("mod"), str) and ("/" in o["mod"] or "params" in o):
            yield o
        for k, v in o.items():
            if k not in ("ui", "shape", "layers", "shots", "params", "keys"):
                for m in _mods(v):
                    yield dict(m, _text=True) if k == "anim" else m
    elif isinstance(o, list):
        for v in o:
            yield from _mods(v)


def _mod_feature(name, dirs=()):
    """-> (kind, {colour parameter: its default}) from the installed or shipped manifest; ("", {}) when it is not found."""
    if not hasattr(_mod_feature, "stores"):
        _mod_feature.stores = {}
    try:
        import modlib
        if dirs not in _mod_feature.stores:
            _mod_feature.stores[dirs] = modlib.Store([modlib.editor_dir(), *dirs, modlib.SHIPPED])
        mid, fid = name.split("/", 1)
        f = _mod_feature.stores[dirs].mods[mid].features[fid]
        return f.kind, {k: q.get("default") for k, q in f.params.items() if q.get("type") == "color"}
    except Exception:
        return "", {}


def _plan_of(plan, theme, base_dir):
    """Plan object or dict -> (dict, theme dict or None)."""
    p = plan if isinstance(plan, dict) else plan.p
    if theme is None and isinstance(p.get("palette"), str):
        base = base_dir or os.path.dirname(getattr(plan, "path", "") or "")
        path = p["palette"] if os.path.isabs(p["palette"]) else os.path.join(base, p["palette"])
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                theme = json.load(f)
    return p, theme


def shot_colors(plan, theme=None, base_dir=None):
    """Per shot colour facts read from the plan JSON alone (see Facts.summary)."""
    p, theme = _plan_of(plan, theme, base_dir)
    ui = _ui()
    W, H, F = (list(p.get("canvas") or []) + [1920, 1080, 60][len(p.get("canvas") or []):])[:3]
    T0 = dict((ui.THEMES if ui else {}).get("dark", {"accent": "#0099FF", "accent2": "#146EF5", "fg": "#FFFFFF"}))
    tf = theme_facts(theme)
    here = base_dir or os.path.dirname(getattr(plan, "path", "") or "")
    dirs = (os.path.join(here, p["mods_dir"]),) if isinstance(p.get("mods_dir"), str) else ()
    out = []
    for s in p.get("shots") or []:
        f = Facts(s.get("id", "?"), W, H, dict(T0), ui.BG_PRESETS if ui else {})
        f.dur, f.mod_dirs = _frames(s.get("dur", 0), F) or 0, dirs
        for l in s.get("layers") or []:
            if isinstance(l, dict):
                f.layer(l)
        for m in _mods({k: v for k, v in s.items() if k != "layers"}):
            f.mod(m, f.id)
        t0 = _frames(s.get("start", 0), F) or 0
        for m in _mods({"mods": p.get("mods")}):
            a = _frames(m.get("start", 0), F) or 0
            d = (_frames(m["until"], F) or 10 ** 9) - a if "until" in m else _frames(m.get("dur", 1e6), F) or 10 ** 9
            if a < t0 + f.dur and a + d > t0:
                f.mod(m, "plan")
        if not f.bases and tf["bg"]:
            f.bases.append(tf["bg"][:7])
        out.append(f.summary())
    return out


# ------------------------------------------------------------------ plan rules
MAIN = .0015            # share of the frame from which a hue counts (F1 uses .003 of rendered pixels)


def _merge(found, n=4):
    """[(level, rule, msg, place)] -> one finding per (level, rule, msg) with its places."""
    out = {}
    for lv, rule, msg, at in found:
        out.setdefault((lv, rule, msg), [])
        if at not in out[(lv, rule, msg)]:
            out[(lv, rule, msg)].append(at)
    return [(lv, rule, msg + (f" ({', '.join(ats[:n])}{f' +{len(ats) - n}' if len(ats) > n else ''})" if ats[0] else ""))
            for (lv, rule, msg), ats in out.items()]


def colour_rules(shots, theme):
    tf = theme_facts(theme)
    found = []
    facts = []
    for s in shots:
        share = {h: v for h, v in s["accents"].items()}
        for b in s["bases"] or []:
            facts.append((s, {"bg": b, "accents": [h for h, v in share.items() if v >= MAIN], "headline": s["headline"], "brand": tf["brand"],
                              "measured": tf["measured"], "glows": s["glows"], "gradients": s["gradients"], "blobs": s["blobs"]}))
    trio = sum(s["dur"] for s, f in facts if is_tinted_dark(lch(f["bg"])) and any(is_cyan(lch(a)) for a in f["accents"])
               and any(is_violet(lch(a)) for a in f["accents"]))
    for s, f in facts:
        for lv, rule, msg in rules_palette(f, "FAIL" if trio >= 180 else "WARN"):       # 3 s: a pro film touches it for 1 s
            m = re.match(r"^(.*?) \[(.*?)\](.*)$", msg)
            found.append((lv, rule, m[1] + m[3], m[2]) if m else (lv, rule, msg, s["id"]))
        for h, v in s["accents"].items():                                               # exact library hexes count at any size
            if .0002 <= v < MAIN and h in EXACT and h not in {b.upper()[:7] for b in tf["brand"]}:
                found.append(("FAIL", "C8 library default hue", f"{h}: take the client's own hex", s["id"]))
    for s in shots:                                                                     # colours that may only fill shapes
        for hx, area, role, at, big in s["uses"]:
            k = next((k for k, v in tf["fill_only"].items() if role == "text" and de_ok(hx, v) <= .01), None)
            if k and not any(lch(b)[0] < DARK for b in s["bases"]) == (lch(tf["bg"] or "#FFFFFF")[0] >= DARK):
                alt = tf["small_text"].get(k)
                found.append(("WARN", "C11 fill-only colour on words", f"{hx} is the theme's {k}, under 3:1 on the base: "
                              + (f"words use {alt}" if alt else "words use fg"), at))
    out = _merge(found)
    if shots:
        out.append(("INFO", "accent area", "estimate per shot: " + ", ".join(f"{s['id']} {s['accent_pct']:.1f}%" + (" (colour field)" if s["field"] else "")
                                                                             for s in shots) + "  (normal .5-2, the subject up to 10, colour-field shot 40+)"))
        over = [s for s in shots if 10 < s["accent_pct"] < 40 and not s["field"]]
        if len(shots) >= 3 and len(over) > len(shots) / 2:
            out.append(("WARN", "A1 accent everywhere", f"{len(over)} of {len(shots)} shots carry 10-40 % accent (estimate): keep it to .5-2 % "
                                                        f"and give one shot the colour"))
    if theme is None:
        out.append(("INFO", "palette", 'no "palette" file: colours were not compared with a reference'))
    return out


def _cv(g):
    return statistics.pstdev(g) / statistics.mean(g) if len(g) > 1 and statistics.mean(g) else 0.0


FADES = ("dissolve", "crossfade", "cross-fade", "fade")


def _join_of(s, prev):
    """Join name into shot s: the "join" field, else a background that fades in over the last shot, else the enter macro."""
    j = s.get("join")
    if isinstance(j, dict):
        j = j.get("type") or j.get("carry") or j.get("mod")
    if j:
        return str(j)
    for l in s.get("layers") or []:
        if l.get("bg") or (isinstance(l.get("ui"), dict) and l["ui"].get("type") == "bg"):
            i = l.get("in") or {}
            if i.get("p") == "fade" or (i.get("from") or {}).get("opacity") == 0:
                return "dissolve"
            break
    return (s.get("enter") or {}).get("type") or (((prev or {}).get("exit") or {}).get("type")) or "cut"


def motion_rules(p, extra=False):
    F = (p.get("canvas") or [1920, 1080, 60])[2]
    W = (p.get("canvas") or [1920])[0]
    S = p.get("shots") or []
    out = []
    body = S[:-1] if len(S) > 4 else S
    d = [_frames(s.get("dur", 0), F) or 0 for s in body]
    hit = next((i for i in range(len(d) - 3) if _cv(d[i:i + 4]) < .03), None)
    if hit is not None:
        out.append(("FAIL", "M1 metronome shots", f"shots {S[hit].get('id')}-{S[hit + 3].get('id')} are {d[hit:hit + 4]}f (CV {_cv(d[hit:hit + 4]):.3f} < .03): "
                                                  f"set the lengths by content"))
    elif len(S) >= 6 and _cv(d) < .30:
        out.append(("WARN", "M1 metronome shots", f"shot length CV {_cv(d):.2f} < .30 over {len(S)} shots (reference films .62-1.13)"))
    sig, ent, idle = [], [], {}
    for s in S:
        q = []
        for l in s.get("layers") or []:
            i = l.get("in") or {}
            if i and not l.get("bg") and isinstance(i, dict):
                t = _frames(i.get("t", 0), F) or 0
                f = i.get("from") or {}
                e = (i.get("p", "rise"), f.get("dx", 0), f.get("dy", 0), str(i.get("dur", "auto")), str(i.get("ease", "auto")))
                ent.append(e)
                q.append((l.get("kind", "png"), e[0], round(t / 3)))
            for z in l.get("life") or [] if isinstance(l.get("life"), list) else []:
                if z.get("p") in ("float", "bob", "sway", "pulse") or z.get("pingpong"):
                    key = (z["p"], str(z.get("period", z.get("every"))), str(z.get("rot", z.get("dy", z.get("scale", "auto")))))
                    idle.setdefault(key, set()).add(s.get("id"))
                    amp = _num(z.get("dy"), 1, 0)
                    if z.get("p") in ("float", "bob") and abs(amp) > .0055 * W:
                        out.append(("WARN", "M5 float amplitude", f"{s.get('id')}.{l.get('id')}: {amp:.0f} px > {.0055 * W:.0f} px"))
        sig.append(tuple(sorted(q, key=lambda x: x[2])))
    for a in set(sig):
        if len(a) >= 3 and sig.count(a) >= 3:
            who = [S[i].get("id") for i, x in enumerate(sig) if x == a]
            out.append(("FAIL", "M2 cloned scenes", f"{', '.join(map(str, who))} share one entrance score (same kinds, presets and start frames): direct each shot anew"))
    for k, ids in idle.items():
        if len(ids) >= 3:
            out.append(("WARN", "M5 same float in every shot", f"{k[0]} period {k[1]} in {len(ids)} shots: one living thing per hold, not one recipe"))
    joins = [_join_of(s, S[i]) for i, s in enumerate(S[1:])]
    n = sum(j in FADES for j in joins)
    if len(joins) >= 4 and n / len(joins) > .7:
        out.append(("WARN", "M6 dissolve everywhere", f"{n} of {len(joins)} joins dissolve: carry a shape, a direction or a place instead"))
    if extra:                                              # covered by plan.py's own `same timing`, P-TIME and look rules
        if len(ent) >= 8:
            k = max(set(ent), key=ent.count)
            r = ent.count(k) / len(ent)
            if r > .5:
                out.append(("FAIL" if r > .7 else "WARN", "M3 one entrance", f"{r:.0%} of {len(ent)} entrances are {k}"))
        for s in S:
            for g in s.get("stagger") or []:
                kinds = {l.get("kind", "png") for l in s.get("layers") or [] if l.get("id") in (g.get("ids") or [])}
                if len(g.get("ids") or []) >= 4 and g.get("shape") == "even" and kinds != {"text"}:
                    out.append(("WARN", "M4 even stagger on objects", f"{s.get('id')}: {len(g['ids'])} x {g.get('step')}"))
    return out


# ------------------------------------------------------------------ copy rules
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u26FF\u2728\u274C\u2B50]")
NEVER = re.compile(r"\b(elevate|unleash|empower(?:s|ing)?|unlock(?:s|ing)?|revolutioni[sz]e\w*|transform your|cutting[- ]edge|next[- ]gen(?:eration)?|"
                   r"game[- ]chang\w+|future of|take your .{2,30} to the next level|everything you need)\b", re.I)
RARE = re.compile(r"\b(supercharge\w*|seamless(?:ly)?|reimagine\w*|effortless(?:ly)?|world[- ]class|powerful|all[- ]in[- ]one|streamline\w*|10x)\b", re.I)
FAKE = re.compile(r"\b(john|jane) doe\b|lorem ipsum|\b1,234\b|\b12,345\b|[$€£]99\.99\b|\b1234\b", re.I)
VALUE = re.compile(r"^[+\-−–]?\s?[$€£₩¥]?\s?\d[\d,]*(?:\.\d+)?\s?(?:%|[KMBkmb]|pts|ms|/mo)?$")


def copy_rules(c):
    """c: {"headlines": [], "buttons": [], "labels": [], "ui_values": [], ...}: every list is scanned for placeholders."""
    out = []
    for k in ("headlines", "buttons", "labels"):
        for t in c.get(k, []):
            if EMOJI.search(t):
                out.append(("FAIL" if k != "labels" else "WARN", "T1 emoji as icon", f"{k[:-1]} {t!r}: draw an icon or drop it"))
    for t in c.get("headlines", []):
        m = NEVER.search(t)
        if m:
            out.append(("FAIL", "T2 filler headline", f"{t!r} ({m[0]}): say what the product does"))
        elif RARE.search(t):
            out.append(("WARN", "T2 filler headline", f"{t!r} ({RARE.search(t)[0]}): fine only next to a concrete result"))
        if re.search(r"\b(?:not|isn['’]t|no longer)\b[^.]{2,40}[.,;—-]\s*(?:it['’]?s|just|but)\b", t, re.I):
            out.append(("WARN", "T3 not-X-but-Y", repr(t)))
    seen = set()
    for t in (t for v in c.values() if isinstance(v, list) for t in v):
        if t not in seen and FAKE.search(t):
            out.append(("FAIL", "T4 placeholder", f"{t!r}: use a real-looking name or value"))
        elif t not in seen and re.search(r"\bacme\b", t, re.I):
            out.append(("WARN", "T4 placeholder", repr(t)))
        seen.add(t)
    v = [re.sub(r"[^\d]", "", x).lstrip("0").rstrip("0") for x in c.get("ui_values", [])]
    v = [x for x in v if x]
    if len(v) >= 4:
        r = sum(len(x) <= 1 for x in v) / len(v)
        if r > .45:
            out.append(("WARN", "T5 round UI numbers", f"{r:.0%} of {len(v)} values in the product UI have one significant digit: real UI shows 27.8K, 4.19 %"))
    return out


def plan_copy(shots):
    c = {"headlines": [], "buttons": [], "labels": [], "content": [], "ui_values": []}
    for s in shots:
        for t, role, _ in s["texts"]:
            key = {"headline": "headlines", "button": "buttons", "label": "labels"}.get(role, "content")
            if t not in c[key]:
                c[key].append(t)
        c["ui_values"] += [v for v in s["values"] if VALUE.match(v.strip()) and re.sub(r"\D", "", v) and not re.match(r"^\d{1,2}$", v.strip())
                           and not re.match(r"^(19|20)\d\d$", v.strip())]
    c["ui_values"] = list(dict.fromkeys(c["ui_values"]))
    return c


def check_plan(plan, theme=None, base_dir=None, extra=False):
    """All plan rules -> [(level, rule, message)], FAIL first."""
    p, theme = _plan_of(plan, theme, base_dir)
    shots = shot_colors(plan, theme, base_dir)
    out = colour_rules(shots, theme) + motion_rules(p, extra) + copy_rules(plan_copy(shots))
    return sorted(out, key=lambda f: ("FAIL", "WARN", "INFO").index(f[0]))


def check_hook(plan):
    """plan.py check: findings into plan.warn (FAIL lines keep their "FAIL " prefix) and plan.info. Never raises."""
    try:
        for lv, rule, msg in check_plan(plan):
            line = f"ailook {rule}: {msg}"
            (plan.info if lv == "INFO" else plan.warn).append(("FAIL " if lv == "FAIL" else "") + line)
            if lv == "FAIL":
                plan.fails.append(line)
    except Exception as e:
        plan.info.append(f"ailook skipped ({type(e).__name__}: {e})")


# ------------------------------------------------------------------ F rules (rendered pixels)
def frame_facts(a):
    """RGB array (360 px wide is enough) -> shares of the frame."""
    L, C, h = oklch(a)

    def sh(lo, hi, c=SAT):
        return float(((C >= c) & (((h >= lo) & (h < hi)) if lo < hi else ((h >= lo) | (h < hi)))).mean())
    return {"dark": float(np.median(L)) < DARK, "cyan": sh(190, 235), "magenta": sh(325, 10, .13), "violet": sh(270, 312),
            "navy": float(((L < DARK) & (C >= .025) & (h > 255) & (h < 300)).mean()), "fam": [sh(k, k + 30) for k in range(0, 360, 30)],
            "sat": float((C >= SAT).mean())}


def frame_rules(rows):
    """rows: [(second, facts)] sampled once per second -> findings for the whole film."""
    hit = {"F1": [], "F2": [], "F3": [], "F4": []}
    for t, f in rows:
        if f["dark"] and f["cyan"] >= .003 and f["magenta"] >= .003:
            hit["F1"].append(t)
        if f["dark"] and f["navy"] >= .4 and f["cyan"] >= .005 and f["violet"] >= .005:
            hit["F2"].append(t)
        if sum(x >= .01 for x in f["fam"]) >= 4:
            hit["F3"].append(t)
        if f["sat"] >= .40 and max(f["fam"]) < .8 * f["sat"]:
            hit["F4"].append(t)
    n = len(rows)

    def at(ts):
        return f"{len(ts)} of {n} sampled s (@{', '.join(f'{t:g}' for t in ts[:8])}{' ...' if len(ts) > 8 else ''})"
    out = []
    if hit["F1"]:
        out.append(("FAIL", "F1 cyan + magenta on dark", at(hit["F1"])))
    if hit["F2"]:
        out.append(("FAIL" if len(hit["F2"]) >= 3 else "WARN", "F2 navy + cyan + violet", at(hit["F2"])))
    if hit["F3"]:
        out.append(("WARN", "F3 four hue families", at(hit["F3"]) + ": fine for illustration, photos or a colour-per-act film"))
    if hit["F4"]:
        out.append(("WARN", "F4 saturated area without a leading hue", at(hit["F4"])))
    s = [100 * f["sat"] for _, f in rows]
    if s:
        band = [sum(lo <= x < hi for x in s) for lo, hi in ((0, 2), (2, 10), (10, 40), (40, 101))]
        out.append(("INFO", "saturated pixels", f"median {statistics.median(s):.1f} %, max {max(s):.0f} %; seconds under 2 % / 2-10 / 10-40 / 40+: "
                                                f"{' / '.join(map(str, band))}"))
    return out


def read_frames(paths):
    """PNG frames (one per second) or a video (raw frames through ffmpeg, never JPEG) -> [(second, facts)]."""
    rows, notes = [], []
    if len(paths) == 1 and paths[0].lower().endswith((".mp4", ".mov", ".webm", ".mkv", ".m4v")):
        q = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", paths[0]],
                           capture_output=True, text=True)
        dim = re.match(r"(\d+),(\d+)", q.stdout.strip())
        if not dim:
            raise SystemExit(f"cannot read {paths[0]}: {q.stderr.strip()[:300] or 'no video stream'}")
        w0, h0 = int(dim[1]), int(dim[2])
        w, h = 360, max(2, round(360 * h0 / w0 / 2) * 2)
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "0.5", "-i", paths[0], "-vf", f"select='gte(t+0.001,selected_n)',scale={w}:{h}:flags=area",
                            "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
        if r.returncode or not r.stdout:
            raise SystemExit(f"ffmpeg could not read {paths[0]}: {r.stderr.decode(errors='replace').strip()[:300]}")
        buf = np.frombuffer(r.stdout, np.uint8)
        for i in range(len(buf) // (w * h * 3)):
            rows.append((i + .5, frame_facts(buf[i * w * h * 3:(i + 1) * w * h * 3].reshape(h, w, 3))))
        return rows, notes
    from PIL import Image
    for i, p in enumerate(paths):
        im = Image.open(p)
        if im.format == "JPEG":
            notes.append(f"{os.path.basename(p)} is a JPEG: saturated colours can be up to 19 levels off, extract PNG")
        im = im.convert("RGB")
        im = im.resize((360, max(1, round(360 * im.height / im.width))), Image.BOX)
        rows.append((i, frame_facts(np.asarray(im))))
    return rows, notes


# ------------------------------------------------------------------ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="ailook.py", description="Find colour, motion and copy cliches that read as AI-made")
    ap.add_argument("mode", choices=["plan", "palette", "frames", "copy"])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--theme", help="theme.json / palette.json for plan mode (default: the plan's own \"palette\")")
    ap.add_argument("--all", action="store_true", help="plan: also M3 / M4, which plan.py check already covers")
    a = ap.parse_args(argv)

    def load(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    fails = 0
    if a.mode == "frames":
        rows, notes = read_frames(a.files)
        res = [("", frame_rules(rows) + [("INFO", "note", x) for x in notes])]
    else:
        res = []
        for f in a.files:
            d = load(f)
            r = (check_plan(d, load(a.theme) if a.theme else None, os.path.dirname(os.path.abspath(f)), a.all) if a.mode == "plan"
                 else check_theme(d) if a.mode == "palette" else copy_rules(d))
            res.append((f if len(a.files) > 1 else "", r))
    for name, r in res:
        if name:
            print(f"== {name}")
        for lv, rule, msg in r:
            print(f"{lv} {rule}: {msg}")
            fails += lv == "FAIL"
        if not any(x[0] != "INFO" for x in r):
            print("clean (no known cliche; this says nothing about quality)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
