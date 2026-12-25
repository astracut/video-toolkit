"""palette.py: reference colour palette -> plan theme -> off-palette check (numpy + Pillow, no AstraCut, no render).

Colours in a motion graphic come from real references (official screenshots, key art, brand pages), never from taste.
See ../references/palette.md for the research procedure (ego-browser first, web search otherwise) and
../references/color.md for how to choose, the 18 measured presets, area shares and forbidden combinations.

  python -X utf8 palette.py extract IMG [IMG ...] [--out palette.json] [--k-base 8] [--k-accent 7]
                                    [--mask-bg auto|none|#RRGGBB] [--source TEXT] [--mood TEXT] [--max-side 480]
      -> palette.json {source, mood, images, base{role: hex}, accents{role: hex}, shares, swatches[], swatch, contact}
         + <out>.swatch.png (strip: base dark->light, then accents by share) + <out>.contact.png (inputs + strip)
         base = k-means (CIELAB) on all pixels; accents = k-means on saturated pixels only (HSV s > 0.5 and v > 0.5).
         Base roles by L*: black < 6 <= shadow < 15 <= deep < 28 <= mid < 45 <= fog < 65 <= light.
         Accent roles by hue: red orange yellow green teal blue violet (repeats get _2, _3).
         --mask-bg auto drops flat grey, black or white borders (image-viewer page, letterbox / pillarbox bars) before clustering.
         A flat border with a colour stays: it is the ground of a poster.
         Deterministic: the same files and flags give the same JSON.
  python -X utf8 palette.py theme palette.json [--name X] [--base dark|light] [--bg ROLE|HEX] [--surface ROLE|HEX]
                                  [--fg ROLE|HEX] [--accent ROLE|HEX] [--accent2 ..] [--good ..] [--bad ..] [--warn ..]
                                  [--fill-only ROLE,ROLE] [--out theme.json]
      -> theme JSON: "theme" = a dict with exactly the keys of ui.THEMES["dark"] (surface surface2 raised line track
         fg fg2 fg3 accent accent2 good bad warn invert invert_fg border chip), "bg" (bg layer base), "overrides"
         (the keys a card/part spec may carry: accent accent2 good bad fg fg2 fg3), "roles" (which swatch each key
         came from), "contrast" (WCAG ratios), "nudged" (text colours whose lightness was moved to pass), "derived"
         (keys that are not a reference swatch), "cta" (neutral main button), "fill_only" (accent keys under 3:1 on bg or
         surface: shapes only, never text or thin lines), "small_text" {key: hex} (the same hue moved in lightness to
         4.5:1, for words). Reference accents are never repainted. --bg fixes the background (a saturated canvas such as a
         green field is otherwise read as an accent); without it the darkest / lightest neutral is taken.
         Guarantees: fg vs bg/surface/raised >= 4.5:1, fg2 on surface >= 4.5:1.
  python -X utf8 palette.py presets [--base dark|light] [--json]
      -> the 18 measured combinations of assets/palettes/combos.json: id, base family, mood, when to use.
  python -X utf8 palette.py preset ID [OUT.json]
      -> one combination as a ready theme file (same keys as `theme`, plus glow, gradient, mats, shares_pct).
  python -X utf8 palette.py board ID|theme.json ... [--out board.png] [--cols 3]
      -> small PNG board: one mini UI per combination, so an extracted theme can be looked at next to presets.
  python -X utf8 palette.py check palette.json|theme.json plan.json [--de 12] [--strict]
      -> WARN for every hex colour in the plan whose CIEDE2000 distance to the nearest reference swatch (base, accents,
         and theme values when a theme file is given) is > --de. Pure black/white and fully transparent colours are
         exempt. Named generator palettes ("palette": "candy") and unfilled source/mood are warned too.
         Then the AI-look rules of ailook.py on the palette file and on the plan (--no-ailook leaves them out).
         --strict: exit 1 when anything was warned. A FAIL of ailook always gives exit 1.
"""
import argparse
import colorsys
import json
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ------------------------------------------------------------------ colour math
HEX_RE = re.compile(r"#[0-9A-Fa-f]{6}(?![0-9A-Fa-f])")
HEX_FULL = re.compile(r"^#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{4}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})$")
WHITE = np.array([0.95047, 1.0, 1.08883])
M_RGB2XYZ = np.array([[0.4124564, 0.3575761, 0.1804375],
                      [0.2126729, 0.7151522, 0.0721750],
                      [0.0193339, 0.1191920, 0.9503041]])
M_XYZ2RGB = np.linalg.inv(M_RGB2XYZ)


def hex_rgb(h):
    """'#RGB' / '#RGBA' / '#RRGGBB' / '#RRGGBBAA' -> (r, g, b, a) ints."""
    s = h.strip().lstrip("#")
    if len(s) in (3, 4):
        s = "".join(c * 2 for c in s)
    if len(s) == 6:
        s += "FF"
    if len(s) != 8:
        raise ValueError(f"bad hex colour {h!r}")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4, 6))


def rgb_hex(rgb):
    return "#%02X%02X%02X" % tuple(int(round(min(255, max(0, v)))) for v in rgb[:3])


def first_hex(v):
    """First #RRGGBB inside a palette value (values may carry notes: '#D48862 (measured; ...)')."""
    if not isinstance(v, str):
        return None
    m = HEX_RE.search(v)
    return m.group(0).upper() if m else None


def _lin(c):
    c = np.asarray(c, float) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _delin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055) * 255.0


def rgb_to_lab(rgb):
    """(..., 3) sRGB 0..255 -> (..., 3) CIELAB (D65)."""
    xyz = _lin(rgb) @ M_RGB2XYZ.T / WHITE
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def lab_to_rgb(lab):
    """(..., 3) CIELAB -> (..., 3) sRGB 0..255, unclipped (out of gamut when outside 0..255)."""
    lab = np.asarray(lab, float)
    fy = (lab[..., 0] + 16) / 116
    fx, fz = fy + lab[..., 1] / 500, fy - lab[..., 2] / 200
    f = np.stack([fx, fy, fz], -1)
    xyz = np.where(f ** 3 > 216 / 24389, f ** 3, (116 * f - 16) / (24389 / 27)) * WHITE
    return _delin(xyz @ M_XYZ2RGB.T)


def hex_lab(h):
    return rgb_to_lab(np.array(hex_rgb(h)[:3], float))


def de2000(lab1, lab2):
    """CIEDE2000 colour difference (Sharma, Wu, Dalal 2005), broadcasting over (..., 3)."""
    lab1, lab2 = np.asarray(lab1, float), np.asarray(lab2, float)
    L1, a1, b1 = lab1[..., 0], lab1[..., 1], lab1[..., 2]
    L2, a2, b2 = lab2[..., 0], lab2[..., 1], lab2[..., 2]
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cb7 = ((C1 + C2) / 2) ** 7
    G = 0.5 * (1 - np.sqrt(Cb7 / (Cb7 + 25.0 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360
    zero = (C1p * C2p) == 0
    dh = h2p - h1p
    dh = np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh))
    dh = np.where(zero, 0.0, dh)
    dLp, dCp = L2 - L1, C2p - C1p
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh / 2))
    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    hsum = h1p + h2p
    hbp = np.where(np.abs(h1p - h2p) <= 180, hsum / 2, np.where(hsum < 360, (hsum + 360) / 2, (hsum - 360) / 2))
    hbp = np.where(zero, hsum, hbp)
    T = (1 - 0.17 * np.cos(np.radians(hbp - 30)) + 0.24 * np.cos(np.radians(2 * hbp))
         + 0.32 * np.cos(np.radians(3 * hbp + 6)) - 0.20 * np.cos(np.radians(4 * hbp - 63)))
    dtheta = 30 * np.exp(-(((hbp - 275) / 25) ** 2))
    Cbp7 = Cbp ** 7
    Rc = 2 * np.sqrt(Cbp7 / (Cbp7 + 25.0 ** 7))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / np.sqrt(20 + (Lbp - 50) ** 2)
    Sc = 1 + 0.045 * Cbp
    Sh = 1 + 0.015 * Cbp * T
    Rt = -np.sin(np.radians(2 * dtheta)) * Rc
    return np.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


def de_hex(h1, h2):
    return float(de2000(hex_lab(h1), hex_lab(h2)))


def rel_lum(rgb):
    lin = _lin(np.asarray(rgb, float)[..., :3])
    return float(lin @ np.array([0.2126, 0.7152, 0.0722]))


def contrast(c1, c2):
    """WCAG 2.x contrast ratio of two opaque colours (hex or rgb)."""
    l1 = rel_lum(hex_rgb(c1)[:3] if isinstance(c1, str) else c1)
    l2 = rel_lum(hex_rgb(c2)[:3] if isinstance(c2, str) else c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def over(fg_hex, a, bg_hex):
    """fg at alpha a (0..1) composited on an opaque bg (sRGB space, like the renderer) -> rgb."""
    f, b = np.array(hex_rgb(fg_hex)[:3], float), np.array(hex_rgb(bg_hex)[:3], float)
    return b + (f - b) * a


def lch(h):
    L, a, b = hex_lab(h)
    return float(L), float(math.hypot(a, b)), float(math.degrees(math.atan2(b, a)) % 360)


# ------------------------------------------------------------------ roles
L_BANDS = [(6, "black"), (15, "shadow"), (28, "deep"), (45, "mid"), (65, "fog"), (101, "light")]
HUE_BANDS = [(15, "red"), (40, "orange"), (70, "yellow"), (160, "green"), (200, "teal"), (255, "blue"), (345, "violet"),
             (361, "red")]


def luminance_role(L):
    for top, name in L_BANDS:
        if L < top:
            return name
    return "light"


def hue_role(hex_or_rgb):
    rgb = hex_rgb(hex_or_rgb)[:3] if isinstance(hex_or_rgb, str) else hex_or_rgb
    h, _, _ = colorsys.rgb_to_hsv(*(np.asarray(rgb, float)[:3] / 255.0))
    deg = h * 360
    for top, name in HUE_BANDS:
        if deg < top:
            return name
    return "red"


def _unique_names(names):
    seen, out = {}, []
    for n in names:
        seen[n] = seen.get(n, 0) + 1
        out.append(n if seen[n] == 1 else f"{n}_{seen[n]}")
    return out


# ------------------------------------------------------------------ background mask
def _flat_edges(arr, tol):
    """Colour shared by >= 2 flat edges (outer 2 px of an edge >= 90 % within tol of its median), else None.
    A viewer page gives 2-4 flat edges, a letterbox top+bottom, a pillarbox left+right; one flat edge (a black sky)
    is not enough."""
    edges = [arr[:2].reshape(-1, 3), arr[-2:].reshape(-1, 3), arr[:, :2].reshape(-1, 3), arr[:, -2:].reshape(-1, 3)]
    flat = []
    for e in edges:
        med = np.median(e, 0)
        if (np.abs(e - med).max(1) <= tol).mean() >= 0.9:
            flat.append(med)
    for c in flat:
        if sum(np.abs(c - d).max() <= tol for d in flat) >= 2:
            return c
    return None


def _trim(arr, colour, tol, frac=0.9):
    """Rows/columns trimmed from each edge while >= frac of their pixels are within tol of colour -> (t, b, l, r)."""
    near = np.abs(arr.astype(np.int16) - colour.astype(np.int16)).max(2) <= tol
    rows, cols = near.mean(1), near.mean(0)
    H, W = near.shape
    t = 0
    while t < H and rows[t] >= frac:
        t += 1
    b = H
    while b > t and rows[b - 1] >= frac:
        b -= 1
    l = 0
    while l < W and cols[l] >= frac:
        l += 1
    r = W
    while r > l and cols[r - 1] >= frac:
        r -= 1
    return t, b, l, r


def _grey(c):
    """a viewer page or a letterbox bar is grey, black or white. A flat ground with a colour belongs to the picture (a poster)."""
    return int(max(c)) - int(min(c)) <= 14


def content_box(img, mode="auto", tol=6):
    """(left, top, right, bottom) of the picture inside a flat viewer page / letterbox. mode: auto | none | #RRGGBB."""
    W, H = img.size
    if mode in (None, "none"):
        return (0, 0, W, H), None
    arr = np.asarray(img.convert("RGB"))
    if mode != "auto":
        colour = np.array(hex_rgb(mode)[:3])
        t, b, l, r = _trim(arr, colour, tol)
        return ((l, t, r, b) if r - l > 8 and b - t > 8 else (0, 0, W, H)), rgb_hex(colour)
    colour = _flat_edges(arr, tol)
    if colour is None or not _grey(colour):
        return (0, 0, W, H), None
    t, b, l, r = _trim(arr, colour, tol)
    if r - l <= 8 or b - t <= 8:   # the whole image is flat: keep it
        return (0, 0, W, H), None
    masked = rgb_hex(colour)
    # second pass: a symmetric letterbox / pillarbox inside the viewer page (bars on both opposite sides)
    sub = arr[t:b, l:r]
    c2 = _flat_edges(sub, tol)
    if c2 is not None and _grey(c2):
        t2, b2, l2, r2 = _trim(sub, c2, tol, 0.98)
        h2, w2 = sub.shape[:2]
        tb, bb, lb, rb = t2, h2 - b2, l2, w2 - r2

        def sym(x, y, n):
            return x > 0.01 * n and y > 0.01 * n and abs(x - y) <= 0.3 * max(x, y)
        if sym(tb, bb, h2) and b2 - t2 > 8:
            t, b = t + t2, t + b2
        if sym(lb, rb, w2) and r2 - l2 > 8:
            l, r = l + l2, l + r2
    return (l, t, r, b), masked


# ------------------------------------------------------------------ k-means (deterministic)
def kmeans(X, k, seed=0, iters=40):
    """Lloyd's k-means with k-means++ init from a seeded generator. Returns (centres, labels). Fewer than k centres
    when the data has fewer distinct points."""
    X = np.asarray(X, float)
    n = len(X)
    if n == 0:
        return np.zeros((0, X.shape[1] if X.ndim == 2 else 3)), np.zeros(0, int)
    rng = np.random.default_rng(seed)
    C = [X[rng.integers(n)]]
    d2 = ((X - C[0]) ** 2).sum(1)
    while len(C) < k:
        tot = d2.sum()
        if tot <= 1e-9:
            break
        C.append(X[rng.choice(n, p=d2 / tot)])
        d2 = np.minimum(d2, ((X - C[-1]) ** 2).sum(1))
    C = np.array(C)
    lab = np.zeros(n, int)
    for _ in range(iters):
        D = ((X[:, None, :] - C[None]) ** 2).sum(2)
        lab = D.argmin(1)
        newC = np.array([X[lab == i].mean(0) if np.any(lab == i) else C[i] for i in range(len(C))])
        if np.allclose(newC, C, atol=1e-4):
            C = newC
            break
        C = newC
    counts = np.bincount(lab, minlength=len(C))
    keep = np.flatnonzero(counts)
    remap = np.full(len(C), -1)
    remap[keep] = np.arange(len(keep))
    return C[keep], remap[lab]


def _clusters(lab_px, k, seed, merge_de=5.0):
    """k-means then merge centres closer than merge_de (CIEDE2000; < 5 reads as one colour at a glance, and k-means
    splits a big flat area into near-twins). Returns [(lab, count)] sorted by count desc."""
    C, lab = kmeans(lab_px, k, seed)
    counts = np.bincount(lab, minlength=len(C)).astype(float)
    groups = [[C[i], counts[i]] for i in range(len(C))]
    merged = True
    while merged and len(groups) > 1:
        merged = False
        best = None
        for i in range(len(groups)):
            for j in range(i + 1, len(groups)):
                d = float(de2000(groups[i][0], groups[j][0]))
                if d < merge_de and (best is None or d < best[0]):
                    best = (d, i, j)
        if best:
            _, i, j = best
            wi, wj = groups[i][1], groups[j][1]
            groups[i] = [(groups[i][0] * wi + groups[j][0] * wj) / (wi + wj), wi + wj]
            del groups[j]
            merged = True
    groups.sort(key=lambda g: -g[1])
    return groups


def _lab_hex(lab):
    return rgb_hex(np.clip(lab_to_rgb(lab), 0, 255))


# ------------------------------------------------------------------ extract
def _is_accent(hx):
    r, g, b = (np.array(hex_rgb(hx)[:3], float) / 255.0)
    mx, mn = max(r, g, b), min(r, g, b)
    return mx > 0.5 and (mx - mn) / mx > 0.5


def load_pixels(paths, mask_bg="auto", max_side=480):
    """Per image: crop away the flat background, box-downsample to fit max_side x (max_side*9/16) -> RGB arrays."""
    out, info = [], []
    for p in paths:
        im = Image.open(p).convert("RGB")
        box, masked = content_box(im, mask_bg)
        crop = im.crop(box)
        w, h = crop.size
        s = min(1.0, max_side / w, (max_side * 9 / 16) / h) if max_side else 1.0
        if s < 1.0:
            crop = crop.resize((max(1, int(round(w * s))), max(1, int(round(h * s)))), Image.BOX)
        out.append(np.asarray(crop))
        info.append({"path": os.path.abspath(p).replace("\\", "/"), "size": list(im.size), "content_box": list(box),
                     "masked_bg": masked, "sampled": list(crop.size)})
        if Image.open(p).format == "JPEG":
            info[-1]["jpeg"] = True
    return out, info


def extract(paths, k_base=8, k_accent=7, mask_bg="auto", max_side=480, seed=0, cap=200000, min_share=0.003,
            min_accent=0.01):
    arrs, info = load_pixels(paths, mask_bg, max_side)
    rgb = np.concatenate([a.reshape(-1, 3) for a in arrs]).astype(float)
    if len(rgb) > cap:   # deterministic stride sample
        rgb = rgb[np.linspace(0, len(rgb) - 1, cap).astype(int)]
    N = len(rgb)
    mx, mn = rgb.max(1), rgb.min(1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-9), 0)
    acc_mask = (sat > 0.5) & (mx / 255.0 > 0.5)
    lab = rgb_to_lab(rgb)
    base_groups = [g for g in _clusters(lab, k_base, seed) if g[1] / N >= min_share]
    # a base cluster whose centre itself passes the accent rule is an accent, and the accent pass names it
    dropped = [g for g in base_groups if _is_accent(_lab_hex(g[0]))]
    base_groups = [g for g in base_groups if not _is_accent(_lab_hex(g[0]))]
    base_groups.sort(key=lambda g: g[0][0])  # dark -> light
    acc_px = lab[acc_mask]
    acc_groups = []
    if len(acc_px) >= max(30, 0.0005 * N):
        acc_groups = [g for g in _clusters(acc_px, k_accent, seed + 1) if g[1] / len(acc_px) >= min_accent]
    base_hex = [_lab_hex(g[0]) for g in base_groups]
    base_names = _unique_names([luminance_role(float(g[0][0])) for g in base_groups])
    acc_hex = [_lab_hex(g[0]) for g in acc_groups]
    acc_names = _unique_names([hue_role(h) for h in acc_hex])
    swatches = []
    for name, hx, g in zip(base_names, base_hex, base_groups):
        L, C, H = lch(hx)
        swatches.append({"role": name, "group": "base", "hex": hx, "share": round(float(g[1]) / N, 4),
                         "L": round(L, 1), "C": round(C, 1), "h": round(H, 1), "hue": hue_role(hx)})
    for name, hx, g in zip(acc_names, acc_hex, acc_groups):
        L, C, H = lch(hx)
        swatches.append({"role": name, "group": "accent", "hex": hx, "share": round(float(g[1]) / N, 4),
                         "share_of_saturated": round(float(g[1]) / max(1, len(acc_px)), 4),
                         "L": round(L, 1), "C": round(C, 1), "h": round(H, 1), "hue": hue_role(hx)})
    L_all = lab[:, 0]
    sat_share = float(acc_mask.mean())
    mean_L = float(L_all.mean())
    dark = mean_L < 50
    nonsat = ~acc_mask
    dominant = float(((L_all < 40) if dark else (L_all >= 60))[nonsat].sum() / N)
    shares = {
        "dominant": round(dominant, 3),
        "neutral_rest": round(1 - sat_share - dominant, 3),
        "saturated": round(sat_share, 3),
        "dominant_side": "dark (L*<40)" if dark else "light (L*>=60)",
        "mean_L": round(mean_L, 1),
        "summary": f"~{dominant * 100:.0f}% {'dark' if dark else 'light'} base / ~{(1 - sat_share - dominant) * 100:.0f}% "
                   f"other neutrals / ~{sat_share * 100:.0f}% saturated (s>0.5, v>0.5)",
    }
    return {
        "source": "FILL: where the images came from (official store/site/press URLs, capture tool, date)",
        "mood": "FILL: 3-6 mood words read from the references",
        "images": info,
        "base": dict(zip(base_names, base_hex)),
        "accents": dict(zip(acc_names, acc_hex)),
        "shares": shares,
        "swatches": swatches,
        "params": {"k_base": k_base, "k_accent": k_accent, "mask_bg": mask_bg, "max_side": max_side, "seed": seed,
                   "pixels": N, "accent_rule": "HSV s>0.5 and v>0.5",
                   "base_saturated_dropped": [{"hex": _lab_hex(g[0]), "share": round(float(g[1]) / N, 4)} for g in dropped]},
    }, arrs


# ------------------------------------------------------------------ drawing
def _font(size):
    for f in ("arial.ttf", "DejaVuSans.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def swatch_strip(swatches, w=120, h=150):
    n = max(1, len(swatches))
    img = Image.new("RGB", (w * n, h), (128, 128, 128))
    d = ImageDraw.Draw(img)
    f = _font(13)
    for i, s in enumerate(swatches):
        rgb = hex_rgb(s["hex"])[:3]
        d.rectangle([i * w, 0, (i + 1) * w - 1, h - 1], fill=rgb)
        txt = (0, 0, 0) if rel_lum(rgb) > 0.25 else (255, 255, 255)
        d.text((i * w + 6, h - 50), s["role"], fill=txt, font=f)
        d.text((i * w + 6, h - 34), s["hex"], fill=txt, font=f)
        d.text((i * w + 6, h - 18), f"{s['share'] * 100:.1f}%", fill=txt, font=f)
    return img


def contact_sheet(arrs, strip, cols=3, tw=320):
    thumbs = []
    for a in arrs:
        im = Image.fromarray(a)
        thumbs.append(im.resize((tw, max(1, int(round(im.height * tw / im.width)))), Image.BOX))
    th = max([t.height for t in thumbs] or [1])
    rows = (len(thumbs) + cols - 1) // cols
    W = max(cols * tw, strip.width)
    sheet = Image.new("RGB", (W, rows * th + strip.height), (24, 24, 24))
    for i, t in enumerate(thumbs):
        sheet.paste(t, ((i % cols) * tw, (i // cols) * th))
    if strip.width > W:
        strip = strip.resize((W, strip.height))
    sheet.paste(strip, (0, rows * th))
    return sheet


# ------------------------------------------------------------------ theme
THEME_KEYS = ["surface", "surface2", "raised", "line", "track", "fg", "fg2", "fg3", "accent", "accent2", "good", "bad",
              "warn", "invert", "invert_fg", "border", "chip"]
OVERRIDE_KEYS = ["accent", "accent2", "good", "bad", "fg", "fg2", "fg3"]   # what ui._theme copies from a spec
ALPHA = {"dark": {"fg2": 0xA6, "fg3": 0x5C, "line": 0x14, "track": 0x1A, "border": 0x1F, "chip": 0x0F},
         "light": {"fg2": 0xA6, "fg3": 0x66, "line": 0x12, "track": 0x0F, "border": 0x14, "chip": 0x0A}}
# built-in fallbacks (= ui.THEMES values) for status colours the reference does not have; reported under "derived"
FALLBACK = {"dark": {"good": "#34D399", "bad": "#FB7185", "warn": "#FBBF24", "accent": "#0099FF", "accent2": "#146EF5"},
            "light": {"good": "#16A34A", "bad": "#E11D48", "warn": "#D97706", "accent": "#0068D6", "accent2": "#0099FF"}}
BUILTIN = "built-in default (no matching reference swatch)"   # check does not accept these as reference colours
GIVEN = "given by hand (not a reference swatch)"          # nor these: write the hex and its source into palette.json
FAMILY = {"good": ("green", "teal"), "bad": ("red",), "warn": ("yellow", "orange")}
ACCENT_KEYS = ("accent", "accent2", "good", "bad", "warn")
COMBOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "palettes", "combos.json")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def palette_swatches(pal):
    """[(group, role, hex)] from a palette.json (base/accents values may carry notes) or a theme.json."""
    out = []
    src = pal.get("palette", pal)
    for group in ("base", "accents"):
        for role, v in (src.get(group) or {}).items():
            hx = first_hex(v)
            if hx:
                out.append((group, role, hx))
    return out


def _in_gamut_lab(L, a, b):
    """Lab with chroma reduced until it is inside sRGB -> hex."""
    lo, hi = 0.0, 1.0
    rgb = lab_to_rgb([L, a, b])
    if np.all((rgb >= -0.5) & (rgb <= 255.5)):
        return rgb_hex(np.clip(rgb, 0, 255))
    for _ in range(24):
        m = (lo + hi) / 2
        rgb = lab_to_rgb([L, a * m, b * m])
        if np.all((rgb >= -0.5) & (rgb <= 255.5)):
            lo = m
        else:
            hi = m
    return rgb_hex(np.clip(lab_to_rgb([L, a * lo, b * lo]), 0, 255))


def nudge(hx, against, ratio, up):
    """Move hx's L* (hue and chroma kept, chroma clipped to gamut) until contrast(hx, each of against) >= ratio."""
    L, a, b = hex_lab(hx)
    cur = hx
    step = 0.5 if up else -0.5
    while min(contrast(cur, c) for c in against) < ratio:
        L += step
        if L > 100 or L < 0:
            break
        cur = _in_gamut_lab(L, a, b)
    return cur


def _interp(sw, target_L):
    """Colour at L* = target_L along the palette's own neutrals: the swatch within 4 L* of it, else a Lab blend of the
    two swatches around it (else the nearest one moved in L*). -> (hex, how)."""
    labs = sorted(((float(hex_lab(h)[0]), h, r) for r, h in sw), key=lambda t: t[0])
    near = min(labs, key=lambda t: abs(t[0] - target_L))
    if abs(near[0] - target_L) <= 4:
        return near[1], near[2]
    lo = [t for t in labs if t[0] <= target_L]
    hi = [t for t in labs if t[0] >= target_L]
    if lo and hi:
        a, b = lo[-1], hi[0]
        u = (target_L - a[0]) / max(1e-6, b[0] - a[0])
        lab = hex_lab(a[1]) * (1 - u) + hex_lab(b[1]) * u
        return _in_gamut_lab(*lab), f"blend {a[2]}->{b[2]} {u:.2f}"
    la = hex_lab(near[1])
    return _in_gamut_lab(target_L, la[1], la[2]), f"{near[2]} at L*{target_L:.0f}"


def accent_limits(T, bg, dark):
    """-> (small_text {key: hex at >= 4.5:1 on bg and surface}, fill_only [keys under 3:1 on bg or surface]).
    The accents themselves stay as measured. Near-neutral accents (C* < 8) get no small-text variant: use fg."""
    small, fill = {}, []
    for key in ACCENT_KEYS:
        r = min(contrast(T[key], bg), contrast(T[key], T["surface"]))
        if r < 3.0:
            fill.append(key)
        if r < 4.5 and lch(T[key])[1] >= 8:
            v = nudge(T[key], [bg, T["surface"]], 4.5, up=dark)
            if min(contrast(v, bg), contrast(v, T["surface"])) >= 4.5:
                small[key] = v
    return small, fill


def make_theme(pal, name="ref", base=None, pick=None, bg=None, surface=None, text=None, fill_only=()):
    """bg / surface / text: a swatch role or a hex. pick: {accent|accent2|good|bad|warn: role or hex}."""
    pick = pick or {}
    sw = palette_swatches(pal)
    base_sw = [(r, h) for g, r, h in sw if g == "base"]
    acc_sw = [(r, h) for g, r, h in sw if g == "accents"]
    if not base_sw:
        raise SystemExit("palette has no base swatches")

    def take(key, v):
        """ROLE or HEX -> (role, hex). A hex within dE2000 2 of a swatch is that swatch's role."""
        if HEX_FULL.match(v.strip()):
            hx = rgb_hex(hex_rgb(v)[:3])
            d, role = min((de_hex(hx, h), r) for r, h in base_sw + acc_sw)
            return (role if d <= 2 else GIVEN), hx
        hx = dict(acc_sw).get(v) or dict(base_sw).get(v)
        if hx is None:
            raise SystemExit(f"--{key} {v}: no such swatch (have {', '.join(r for r, _ in base_sw + acc_sw)})")
        return v, hx

    shares = pal.get("shares") or {}
    fixed = take("bg", bg) if bg else None
    if base is None and fixed:   # the side whose text reads better on the fixed background
        lums = sorted((h for _, h in base_sw), key=lambda h: float(hex_lab(h)[0]))
        base = "dark" if contrast(lums[-1], fixed[1]) >= contrast(lums[0], fixed[1]) else "light"
    if base is None:
        mean_L = shares.get("mean_L") if isinstance(shares, dict) else None
        if not isinstance(mean_L, (int, float)):
            mean_L = float(np.median([hex_lab(h)[0] for _, h in base_sw]))
        base = "dark" if mean_L < 50 else "light"
    dark = base == "dark"
    by_L = sorted(base_sw, key=lambda rh: float(hex_lab(rh[1])[0]))
    roles, derived, nudged = {}, [], []
    # background: dark = the darkest swatch, but a pure black (L* < 3) gives way to a near-black (L* < 15) above it
    # (pure black flattens fog and shadow layers); light = the lightest, a pure white (L* > 98) gives way the same way
    Ls = [float(hex_lab(h)[0]) for _, h in by_L]
    if dark:
        i = 1 if len(by_L) > 1 and Ls[0] < 3 and Ls[1] < 15 else 0
    else:
        i = len(by_L) - (2 if len(by_L) > 1 and Ls[-1] > 98 and Ls[-2] > 88 else 1)
    bg_role, bg = fixed or by_L[i]
    roles["bg"] = bg_role
    if bg_role == GIVEN:
        derived.append("bg")
    bgL, bgC, _ = lch(bg)
    canvas = fixed is not None and bgC > 25      # a colour field: panels are the page's own neutrals, not a lighter field
    if fixed:                                    # the text end of the neutrals must not be the background itself
        by_L = [rh for rh in by_L if de_hex(rh[1], bg) > 2] or by_L
    sgn = 1 if dark else -1
    T = {}
    targets = {"surface": bgL + 7, "surface2": bgL + 12, "raised": bgL + 17} if dark else \
              {"surface": min(99.0, bgL + 3), "surface2": bgL - 4, "raised": min(100.0, bgL + 3)}
    if canvas and dark:                          # same hue, lighter: a neutral panel on a blue field turns grey
        la = hex_lab(bg)
        near_bg = [(r, h) for r, h in base_sw if lch(h)[1] > 15]
    for key, tL in targets.items():
        if surface and key in ("surface", "raised"):
            hx, how = take("surface", surface)[::-1]
        elif canvas and dark:
            role = next((r for r, h in near_bg if abs(float(hex_lab(h)[0]) - tL) <= 4), None)
            hx, how = (dict(near_bg)[role], role) if role else (_in_gamut_lab(tL, la[1], la[2]), f"bg at L*{tL:.0f}")
        elif canvas:
            hx, how = by_L[-1][1], by_L[-1][0]   # the lightest neutral as the panel
        else:                                    # a fixed bg is never its own panel
            hx, how = _interp([rh for rh in base_sw if not fixed or de_hex(rh[1], bg) > 0.5] or base_sw, tL)
        T[key] = hx
        roles[key] = how
        if how not in dict(base_sw):
            derived.append(key)
    # text: the far end of the neutrals
    fg_role, fg = take("fg", text) if text else (by_L[-1] if dark else by_L[0])
    roles["fg"] = fg_role
    fg_new = nudge(fg, [bg, T["surface"], T["raised"]], 4.5, up=dark)
    if fg_new != fg:
        nudged.append({"key": "fg", "from": fg, "to": fg_new, "de": round(de_hex(fg, fg_new), 1), "why": "text >= 4.5:1"})
        fg = fg_new
    T["fg"] = fg
    al = dict(ALPHA[base])
    # muted text fg2 must still read on the panel: raise its alpha if needed
    while contrast(rgb_hex(over(fg, al["fg2"] / 255, T["surface"])), T["surface"]) < 4.5 and al["fg2"] < 255:
        al["fg2"] = min(255, al["fg2"] + 8)
    if al["fg2"] != ALPHA[base]["fg2"]:
        nudged.append({"key": "fg2", "from": f"alpha {ALPHA[base]['fg2']:02X}", "to": f"alpha {al['fg2']:02X}",
                       "why": "muted text >= 4.5:1 on surface"})
    for key in ("fg2", "fg3", "line", "track", "border", "chip"):
        T[key] = f"{fg}{al[key]:02X}"
    # accents: taken as measured, never repainted; what is too weak for text is marked, not moved
    used = {}

    def by_family(fams, avoid=()):
        for fam in fams:   # families in order of preference, swatches by share within one
            for r, h in acc_sw:
                if hue_role(h) == fam and r not in avoid and de_hex(h, bg) > 5:
                    return r, h
        return None

    free = [rh for rh in acc_sw if de_hex(rh[1], bg) > 5]      # the canvas colour itself is not an accent
    acc = take("accent", pick["accent"]) if pick.get("accent") else (free[0] if free else None)
    if acc:
        used["accent"] = acc
        if pick.get("accent2"):
            used["accent2"] = take("accent2", pick["accent2"])
        else:
            fam = hue_role(acc[1])
            alt = [rh for rh in free if rh[0] != acc[0] and hue_role(rh[1]) != fam and de_hex(rh[1], acc[1]) > 20]
            used["accent2"] = alt[0] if alt else next((rh for rh in free if rh[0] != acc[0]), None)
    for key in ("good", "bad", "warn"):
        if pick.get(key):
            used[key] = take(key, pick[key])
        else:
            used[key] = by_family(FAMILY[key])
    if used.get("warn") and used.get("bad") and used["warn"][0] == used["bad"][0]:
        used["warn"] = by_family(FAMILY["warn"], avoid=(used["bad"][0],))
    for key in ("accent", "accent2", "good", "bad", "warn"):
        rh = used.get(key)
        if rh is None:                           # not a reference colour, so it may be moved to read
            role, hx = BUILTIN, nudge(FALLBACK[base][key], [bg, T["surface"]], 3.0, up=dark)
        else:
            role, hx = rh
        if role in (BUILTIN, GIVEN):
            derived.append(key)
        roles[key], T[key] = role, hx
    T["invert"], T["invert_fg"] = fg, bg
    roles["invert"], roles["invert_fg"] = roles["fg"], roles["bg"]
    T = {k: T[k] for k in THEME_KEYS}
    con = {"fg/bg": contrast(fg, bg), "fg/surface": contrast(fg, T["surface"]), "fg/raised": contrast(fg, T["raised"]),
           "fg2/surface": contrast(rgb_hex(over(fg, al["fg2"] / 255, T["surface"])), T["surface"]),
           "fg3/surface": contrast(rgb_hex(over(fg, al["fg3"] / 255, T["surface"])), T["surface"])}
    for key in ("accent", "accent2", "good", "bad", "warn"):
        con[f"{key}/bg"] = contrast(T[key], bg)
        con[f"{key}/surface"] = contrast(T[key], T["surface"])
    con = {k: round(v, 2) for k, v in con.items()}
    spare = [r for r, _ in acc_sw if r not in {rh[0] for rh in used.values() if rh}]
    small, weak = accent_limits(T, bg, dark)
    marked = set(pal.get("fill_only") or []) | set(fill_only)    # by hand: swatch roles or theme keys
    weak = [k for k in ACCENT_KEYS if k in weak or k in marked or roles[k] in marked]
    return {
        "name": name,
        "base": base,
        "source": pal.get("source", ""),
        "mood": pal.get("mood", ""),
        "bg": bg,
        "theme": T,
        "overrides": {k: T[k] for k in OVERRIDE_KEYS},
        "cta": {"bg": T["invert"], "fg": T["invert_fg"]},
        "fill_only": weak,
        "small_text": small,
        **({"brand": pal["brand"]} if pal.get("brand") else {}),      # official hexes: ailook.py exempts them
        "roles": roles,
        "contrast": con,
        "nudged": nudged,
        "derived": derived,
        "spare_accents": spare,
        "palette": {"base": dict(base_sw), "accents": dict(acc_sw)},
        "usage": (f'카드·파트 spec: "theme": "{base}", "fill": theme.surface, 그리고 overrides의 키를 그대로 펼쳐 넣는다 '
                  f'(ui._theme가 accent accent2 good bad fg fg2 fg3를 spec에서 읽는다). 배경 레이어: '
                  f'{{"type": "bg", "base": bg}}. surface2/raised/line/track/border/chip은 같은 Python 프로세스에서 '
                  f'ui.THEMES["{name}"] = theme 로 등록했을 때만 쓰인다.'),
    }


# ------------------------------------------------------------------ presets and board
def load_presets(path=None):
    """{id: preset} of assets/palettes/combos.json, in file order."""
    return {c["id"]: c for c in load_json(path or COMBOS)["combos"]}


def get_preset(pid):
    pre = load_presets()
    if pid not in pre:
        raise SystemExit(f"no preset {pid!r} (have {', '.join(pre)})")
    return pre[pid]


def _stops(grad):
    """["#RRGGBB[AA] .35", ...] -> [(pos, rgba)], positions filled evenly when missing."""
    out = []
    for i, st in enumerate(grad["stops"]):
        w = st.split()
        out.append((float(w[1]) if len(w) > 1 else i / max(1, len(grad["stops"]) - 1), hex_rgb(w[0])))
    return out


def _ramp(stops, w, h, over_hex):
    """Horizontal strip of a gradient on an opaque colour -> PIL image."""
    x = np.linspace(0, 1, w)
    c = np.stack([np.interp(x, [p for p, _ in stops], [col[i] for _, col in stops]) for i in range(4)], -1)
    a = c[:, 3:] / 255
    row = np.array(hex_rgb(over_hex)[:3]) * (1 - a) + c[:, :3] * a
    return Image.fromarray(np.repeat(row[None].round().astype(np.uint8), h, 0))


def board_tile(th, w=480, h=300, S=2):
    """One mini UI: headline in two solid tones, main button, accents, a panel with rows, small text, mats, gradient."""
    T, bg = th["theme"], th["bg"]
    im = Image.new("RGB", (w * S, h * S), hex_rgb(bg)[:3])
    d = ImageDraw.Draw(im)

    def on(c, under):                                         # hex with alpha -> opaque on `under`
        r, g, b, a = hex_rgb(c)
        return tuple(int(round(v)) for v in over(rgb_hex((r, g, b)), a / 255, under))

    def box(x, y, bw, bh, r, fill, line=None):
        d.rounded_rectangle([x * S, y * S, (x + bw) * S - 1, (y + bh) * S - 1], r * S, fill=fill, outline=line, width=S if line else 0)

    def text(x, y, s, size, c, anchor="la"):
        d.text((x * S, y * S), s, fill=c, font=_font(size * S), anchor=anchor)
    cta = th.get("cta") or {"bg": T["invert"], "fg": T["invert_fg"]}
    fg, fg2, sf = on(T["fg"], bg), on(T["fg2"], bg), T["surface"]
    text(24, 18, th.get("id") or th.get("name", "theme"), 25, fg)
    text(24, 48, "second line in muted", 16, fg2)
    box(24, 78, 104, 28, 14, hex_rgb(cta["bg"])[:3])
    text(76, 92, "Get started", 12, hex_rgb(cta["fg"])[:3], "mm")
    for i, k in enumerate(("accent", "accent2")):
        box(138 + i * 84, 78, 76, 28, 6, hex_rgb(T[k])[:3])
        if k in (th.get("fill_only") or []):
            text(138 + i * 84 + 38, 116, "fill only", 10, fg2, "mm")
    box(24, 128, 260, 148, 10, hex_rgb(sf)[:3], on(T["border"], bg))
    text(38, 138, "Pipeline", 13, on(T["fg"], sf))
    small = th.get("small_text") or {}
    text(270, 139, "+12 %", 12, hex_rgb(small.get("accent", T["accent"]))[:3], "ra")
    for i, k in enumerate(("good", "warn", "bad", "accent")):
        y = 162 + i * 28
        d.line([38 * S, y * S, 270 * S, y * S], fill=on(T["line"], sf), width=S)
        box(38, y + 11, 78 + i * 24, 7, 3, on(T["fg2"], sf))
        d.ellipse([256 * S, (y + 8) * S, 268 * S, (y + 20) * S], fill=hex_rgb(T[k])[:3])
    for i, m in enumerate((th.get("mats") or [])[:4]):
        box(300 + i * 42, 240, 36, 36, 8, hex_rgb(m)[:3], on(T["border"], bg))
    if th.get("gradient"):
        im.paste(_ramp(_stops(th["gradient"]), 162 * S, 26 * S, bg), (300 * S, 204 * S))
    if th.get("shares_pct"):
        x = 300.0
        tot = max(1, sum(th["shares_pct"].values()))
        for v, c in zip(th["shares_pct"].values(), (bg, sf, T["fg"], T["accent"])):
            ww = 162 * v / tot
            d.rectangle([x * S, 128 * S, (x + ww) * S, 142 * S], fill=on(c, bg), outline=on(T["fg3"], bg))
            x += ww
        text(300, 146, "base / surface / type / accent", 10, fg2)
    return im.resize((w, h), Image.LANCZOS)


def board(themes, out, cols=3, gap=8):
    tiles = [board_tile(t) for t in themes]
    cols = min(cols, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    w, h = tiles[0].size
    sheet = Image.new("RGB", (cols * (w + gap) + gap, rows * (h + gap) + gap), (112, 112, 112))
    for i, t in enumerate(tiles):
        sheet.paste(t, (gap + (i % cols) * (w + gap), gap + (i // cols) * (h + gap)))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    sheet.save(out)
    return sheet.size


# ------------------------------------------------------------------ check
def _walk(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _walk(v, f"{path}.{k}" if path else str(k))
            if k == "palette" and isinstance(v, str):
                yield ("palette", f"{path}.{k}" if path else k, v)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _walk(v, f"{path}[{i}]")
    elif isinstance(obj, str) and HEX_FULL.match(obj.strip()):
        yield ("hex", path, obj.strip())


def _bg_presets(obj, path=""):
    """(path, name) of every coloured {"type": "bg", "preset": name}; the neutral plates are fine."""
    if isinstance(obj, dict):
        if obj.get("type") == "bg" and obj.get("preset") not in (None, "black", "dark", "light", "light-grad", "white"):
            yield path, obj["preset"]
        for k, v in obj.items():
            yield from _bg_presets(v, f"{path}.{k}" if path else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _bg_presets(v, f"{path}[{i}]")


def check(pal, plan, de_max=12.0):
    """-> (warn lines, info lines)."""
    allowed = [(f"{g}:{r}", h) for g, r, h in palette_swatches(pal)]
    if isinstance(pal.get("theme"), dict):
        roles = pal.get("roles") or {}
        allowed += [(f"theme:{k}", v[:7].upper()) for k, v in pal["theme"].items()
                    if isinstance(v, str) and HEX_FULL.match(v) and roles.get(k) not in (BUILTIN, GIVEN)]
        allowed += [(f"small_text:{k}", v.upper()) for k, v in (pal.get("small_text") or {}).items()]
    if isinstance(pal.get("bg"), str) and HEX_FULL.match(pal["bg"]) and (pal.get("roles") or {}).get("bg") != GIVEN:
        allowed.append(("theme:bg", pal["bg"][:7].upper()))
    warns, info = [], []
    for key in ("source", "mood"):
        v = pal.get(key)
        if not v or (isinstance(v, str) and v.startswith("FILL")):
            warns.append(f"palette: {key} is empty: write it into the palette file (palette.md step 3)")
    if not allowed:
        warns.append("palette: no swatches in the palette file")
        return warns, info
    labs = np.array([hex_lab(h) for _, h in allowed])
    uses, palettes = {}, {}
    for kind, path, v in _walk(plan):
        if kind == "palette":
            palettes.setdefault(v, []).append(path)
            continue
        r, g, b, a = hex_rgb(v)
        if a == 0:
            continue
        hx = rgb_hex((r, g, b))
        uses.setdefault(hx, []).append(path)
    exempt = 0
    off = 0
    for hx, paths in sorted(uses.items(), key=lambda kv: -len(kv[1])):
        if hx in ("#000000", "#FFFFFF"):
            exempt += len(paths)
            continue
        d = de2000(hex_lab(hx)[None], labs)
        i = int(np.argmin(d))
        if d[i] > de_max:
            off += 1
            warns.append(f"palette: {hx} x{len(paths)} (e.g. {paths[0]}) is dE2000 {d[i]:.1f} from the nearest reference "
                         f"swatch {allowed[i][0]} {allowed[i][1]}: invented colour? use a swatch or add a reference")
    for path, v in _bg_presets(plan):
        warns.append(f'palette: bg preset "{v}" ({path}) is a built-in gradient, not from the reference: write its '
                     f"base / gradient / mesh with reference colours")
    for v, paths in palettes.items():
        warns.append(f'palette: generator palette "{v}" x{len(paths)} (e.g. {paths[0]}) is a built-in set, not from the '
                     f"reference: pass explicit reference colours or accept it knowingly")
    info.append(f"palette: {len(uses)} distinct colour(s) in the plan, {off} off-palette (dE2000 > {de_max:g}), "
                f"{exempt} pure black/white use(s) exempt, {len(allowed)} reference swatch(es)")
    return warns, info


# ------------------------------------------------------------------ CLI
def _stem(out):
    return out[:-5] if out.lower().endswith(".json") else out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="palette.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract")
    e.add_argument("images", nargs="+")
    e.add_argument("--out", default="palette.json")
    e.add_argument("--k-base", type=int, default=8)
    e.add_argument("--k-accent", type=int, default=7)
    e.add_argument("--mask-bg", default="auto")
    e.add_argument("--max-side", type=int, default=480)
    e.add_argument("--seed", type=int, default=0)
    e.add_argument("--source")
    e.add_argument("--mood")
    t = sub.add_parser("theme")
    t.add_argument("palette")
    t.add_argument("--name", default=None)
    t.add_argument("--base", choices=["dark", "light"])
    t.add_argument("--bg", help="swatch role or #RRGGBB to keep as the background")
    t.add_argument("--surface", help="swatch role or #RRGGBB for panels")
    t.add_argument("--fg", help="swatch role or #RRGGBB for text")
    for k in ACCENT_KEYS:
        t.add_argument(f"--{k}", help="swatch role or #RRGGBB to use")
    t.add_argument("--fill-only", default="", help="comma list of swatch roles or theme keys that may only fill shapes")
    t.add_argument("--out")
    ps = sub.add_parser("presets")
    ps.add_argument("--base", choices=["dark", "light"])
    ps.add_argument("--json", action="store_true")
    pr = sub.add_parser("preset")
    pr.add_argument("id")
    pr.add_argument("out", nargs="?")
    b = sub.add_parser("board")
    b.add_argument("ids", nargs="+", help="preset ids, theme files, or 'all'")
    b.add_argument("--out", default="board.png")
    b.add_argument("--cols", type=int, default=3)
    c = sub.add_parser("check")
    c.add_argument("palette")
    c.add_argument("plan")
    c.add_argument("--de", type=float, default=12.0)
    c.add_argument("--strict", action="store_true")
    c.add_argument("--no-ailook", action="store_true")
    a = ap.parse_args(argv)

    if a.cmd == "extract":
        missing = [p for p in a.images if not os.path.isfile(p)]
        if missing:
            ap.error(f"missing image(s): {', '.join(missing)}")
        pal, arrs = extract(a.images, a.k_base, a.k_accent, a.mask_bg, a.max_side, a.seed)
        if a.source:
            pal["source"] = a.source
        if a.mood:
            pal["mood"] = a.mood
        stem = _stem(a.out)
        strip = swatch_strip(pal["swatches"])
        pal["swatch"] = (stem + ".swatch.png").replace("\\", "/")
        pal["contact"] = (stem + ".contact.png").replace("\\", "/")
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        strip.save(pal["swatch"])
        contact_sheet(arrs, strip).save(pal["contact"])
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(pal, f, ensure_ascii=False, indent=1)
        for im in pal["images"]:
            print(f"image {os.path.basename(im['path'])}: content {im['content_box']}"
                  + (f", masked flat bg {im['masked_bg']}" if im["masked_bg"] else ""))
        jp = [os.path.basename(im["path"]) for im in pal["images"] if im.get("jpeg")]
        if jp:
            print(f"NOTE {len(jp)} JPEG input(s) ({jp[0]}): fine for an official picture, wrong for a video frame (saturated "
                  f"colours move by 7 levels at the median, up to 19): extract frames as PNG", file=sys.stderr)
        for s in pal["swatches"]:
            print(f"{s['group']:6s} {s['role']:10s} {s['hex']}  {s['share'] * 100:5.1f}%  L*{s['L']:5.1f} C*{s['C']:5.1f} {s['hue']}")
        print("shares:", pal["shares"]["summary"])
        print(f"wrote {a.out}, {pal['swatch']}, {pal['contact']}. Now fill source and mood (palette.md step 3).")
        return 0
    if a.cmd == "theme":
        pal = load_json(a.palette)
        name = a.name or os.path.basename(_stem(a.palette)).split(".")[0]
        th = make_theme(pal, name, a.base, {k: getattr(a, k) for k in ACCENT_KEYS}, a.bg, a.surface, a.fg,
                        [r.strip() for r in a.fill_only.split(",") if r.strip()])
        txt = json.dumps(th, ensure_ascii=False, indent=1)
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                f.write(txt)
        print(txt)
        for n in th["nudged"]:
            print(f"NUDGE {n['key']}: {n['from']} -> {n['to']} ({n['why']}" + (f", dE2000 {n['de']}" if "de" in n else "") + ")",
                  file=sys.stderr)
        for k in th["derived"]:
            print(f"DERIVED {k}: {th['roles'][k]}", file=sys.stderr)
        for k in th["fill_only"]:
            r = min(contrast(th["theme"][k], th["bg"]), contrast(th["theme"][k], th["theme"]["surface"]))
            print(f"FILL ONLY {k} {th['theme'][k]} ({r:.2f}:1): shapes, no text or thin lines"
                  + (f"; words use {th['small_text'][k]}" if k in th["small_text"] else ""), file=sys.stderr)
        return 0
    if a.cmd == "presets":
        rows = [c for c in load_presets().values() if a.base in (None, c["base"])]
        if a.json:
            print(json.dumps([{k: c[k] for k in ("id", "base", "family", "mood", "when", "note", "bg", "cta", "fill_only")}
                              | {"accent": c["theme"]["accent"]} for c in rows], ensure_ascii=False, indent=1))
            return 0
        for c in rows:
            print(f"{c['id']:17s} {c['base']:5s} {c['family']}  bg {c['bg']}  accent {c['theme']['accent']}  button {c['cta']['bg']}")
            print(f"{'':17s} {c['mood']}")
            print(f"{'':17s} 쓸 때: {c['when']}")
        print(f"{len(rows)} preset(s). palette.py preset ID theme.json | palette.py board ID...  (color.md section 2)")
        return 0
    if a.cmd == "preset":
        txt = json.dumps(get_preset(a.id), ensure_ascii=False, indent=1)
        if a.out:
            os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
            with open(a.out, "w", encoding="utf-8") as f:
                f.write(txt)
            print(f"wrote {a.out} ({a.id}). A preset is for when no reference fits: say so in the report.")
        else:
            print(txt)
        return 0
    if a.cmd == "board":
        ids = [i for x in a.ids for i in (list(load_presets()) if x == "all" else [x])]
        ths = [load_json(i) if i.lower().endswith(".json") else get_preset(i) for i in ids]
        bad = [i for i, t_ in zip(ids, ths) if "theme" not in t_]
        if bad:
            ap.error(f"{bad[0]} is not a theme file (run palette.py theme first)")
        size = board(ths, a.out, a.cols)
        print(f"wrote {a.out} {size[0]}x{size[1]} ({len(ths)} combination(s))")
        return 0
    if a.cmd == "check":
        pal, plan = load_json(a.palette), load_json(a.plan)
        warns, info = check(pal, plan, a.de)
        for w in warns:
            print("WARN", w)
        for i in info:
            print(i)
        fails = 0
        if not a.no_ailook:
            import ailook
            found = ailook.check_theme(pal) + ailook.check_plan(plan, theme=pal)
            for lv, rule, msg in found:
                print(f"{lv} ailook {rule}: {msg}")
                fails += lv == "FAIL"
                warns += [msg] if lv == "WARN" else []
            print(f"ailook: {fails} FAIL, {sum(f[0] == 'WARN' for f in found)} WARN")
        return 1 if fails or (a.strict and warns) else 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
