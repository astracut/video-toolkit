"""ui.py: draw SaaS UI parts as crisp PNGs for AstraCut (Pillow + numpy).

Every part is described in DISPLAY pixels (what you want on a 1920x1080 frame). The PNG is saved at
`scale` PNG px per display px (default OUT_SCALE = 2; bg/ribbon/noise default 1). Shapes are drawn with
analytic anti-aliasing (signed distance fields), so any scale stays crisp. plan.py calls render() and
computes the clip scale from the returned display size, so a higher `scale` (or `mag`) only adds detail.

  python -X utf8 ui.py demo OUTDIR                 # one of each legacy part
  python -X utf8 ui.py gallery OUTDIR              # every part + item, dark and light boards (01-22)
  python -X utf8 ui.py render SPEC.json|JSON OUT.png [SCALE]   # render one spec (file or inline JSON); prints the info JSON
  python -X utf8 ui.py lut LOOK OUT.png            # 512x512 LUT (neutral, warm-contrast, cool-teal, ...)
  python -X utf8 ui.py list                        # part types, card items, icons, palettes, looks
  python -X utf8 ui.py example NAME                # the reference doc's example JSON for an item or part
  python -X utf8 ui.py explode CARD.json OUTDIR [--depth item|deep] [--crop-pad 2] [--name NAME] [--stages [rows|JSON]]
                                                   # [--sheet] [--scale K] [--cache]: split a card / screen / pill / text /
                                                   # item spec into exact cropped part PNGs + NAME.parts.json (explode())

Full reference (Korean): ../references/ui-parts.md.

Part types (spec "type"):
  card pill cursor ring glow bg                    legacy parts (all old keys still work)
  text ribbon image art app_icon avatar_art icon sparkle bokeh noise lut collage screen toast
  any card item type (kpi, donut, area_chart, ...) as a standalone transparent PNG
Common keys on every part: scale (PNG px per display px), mag (expected camera magnification ->
  scale >= ceil(mag)), defocus (baked Gaussian blur, display px), chroma (R/B fringe px), opacity.
Colours: "#rgb", "#rgba", "#rrggbb", "#rrggbbaa" or [r,g,b,a].
Images ("image" part/item, card "image"): {"src"|"gen", fit, focus, dim, blur, tint, overlay, lut}.
Paint (any fill): colour | {"linear":[c...],"angle":deg,"stops":[0..1]} | {"radial":[c...],"center":[fx,fy],"r":f|[fx,fy]}
  | {"conic":[c...],"center":[fx,fy],"angle":start} | {"mesh":[[x,y,c,r],...],"base":c}. Angle 0 = left->right,
  45 = top-left->bottom-right, 90 = top->bottom (CSS 135deg = ui.py 45). Colour lists may hold [pos, colour] pairs.
Card items: text rect circle avatar bars line toggle progress (legacy) + image icon app_icon area_chart bar_chart
  donut progress_ring kpi checkbox avatar_stack table rows kanban_col input toast sparkline badge tabs panel
  divider glow sparkle dots. x/y/w/h/d accept display px or "N%" of the container.
"""
import glob, json, math, os, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops, ImageOps

SS = 4          # supersample factor for polygon/line masks (shapes use analytic AA)
OUT_SCALE = 2   # default PNG pixels per display pixel
FRAME_H = 1080  # frame height used by cap-height sizing
MAX_PX = 16000  # longest PNG side; scale is reduced to stay under it
MAX_AREA = 16_000_000  # PNG pixels; AstraCut's general renderer refuses rasters over 64 MiB RGBA (16.7 MP, export fails at frame 0)

def _font_dirs():
    """Where the fonts are, in this order: fonts/ beside the editor (ASTRACUT_EXE, else every installed live-* build),
    ASTRACUT_FONTS (else the folder named in fonts.path beside SKILL.md, optional), the installed fonts. The editor reads the
    first and the last, so the cards and the native text match."""
    exe = os.environ.get("ASTRACUT_EXE")
    live = glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "AstraCut", "MCP", "bin", "live-*"))
    out = []
    for d in ([os.path.dirname(os.path.abspath(exe))] if exe else sorted(live, key=os.path.getmtime, reverse=True)):
        out += [os.path.join(d, "fonts"), os.path.join(d, "fonts", "Inter")]
    own = os.environ.get("ASTRACUT_FONTS")
    note = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts.path")
    if not own and os.path.isfile(note):
        with open(note, encoding="utf-8-sig") as f:
            own = os.path.expandvars(f.read().strip())
    return out + [d for d in (own, os.path.join(own, "Inter") if own else None,
                              os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Microsoft\Windows\Fonts"),
                              os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")) if d]


FONT_DIRS = _font_dirs()
FONT_FILES = {
    "inter": "Inter-Regular.ttf", "inter thin": "Inter-Thin.ttf", "inter extralight": "Inter-ExtraLight.ttf",
    "inter light": "Inter-Light.ttf", "inter regular": "Inter-Regular.ttf", "inter medium": "Inter-Medium.ttf",
    "inter semibold": "Inter-SemiBold.ttf", "inter bold": "Inter-Bold.ttf", "inter extrabold": "Inter-ExtraBold.ttf",
    "inter black": "Inter-Black.ttf",
    "pretendard": "Pretendard-Regular.otf", "pretendard medium": "Pretendard-Medium.otf",
    "pretendard semibold": "Pretendard-SemiBold.otf", "pretendard bold": "Pretendard-Bold.otf",
    "pretendard extrabold": "Pretendard-ExtraBold.otf", "pretendard black": "Pretendard-Black.otf",
    "malgun gothic": "malgun.ttf", "malgun gothic bold": "malgunbd.ttf",
    "mono": "CascadiaMono.ttf", "mono bold": "consolab.ttf", "consolas": "consola.ttf", "consolas bold": "consolab.ttf",
    "cascadia mono": "CascadiaMono.ttf",
}
WEIGHTS = {"thin": "Thin", "extralight": "ExtraLight", "light": "Light", "regular": "", "medium": "Medium",
           "semibold": "SemiBold", "bold": "Bold", "extrabold": "ExtraBold", "black": "Black",
           100: "Thin", 200: "ExtraLight", 300: "Light", 400: "", 500: "Medium", 600: "SemiBold", 700: "Bold",
           800: "ExtraBold", 900: "Black"}
_font_cache = {}


def font(name, size_px):
    key = (name.lower(), round(size_px, 2))
    if key in _font_cache:
        return _font_cache[key]
    fn = FONT_FILES.get(name.lower(), name)
    for d in FONT_DIRS:
        p = os.path.join(d, fn)
        if os.path.exists(p):
            f = ImageFont.truetype(p, max(1, int(round(size_px))))
            _font_cache[key] = f
            return f
    raise FileNotFoundError(f"font {name!r} not found: put {fn} into fonts/ beside starcut.exe (ASTRACUT_EXE), name its folder in "
                            f"ASTRACUT_FONTS, or install it. Looked in {FONT_DIRS}")


def font_name(it, default="Inter Medium"):
    """Resolve a font name from {"font": ..., "weight": ...}. weight: thin..black or 100..900."""
    name = it.get("font", default)
    w = it.get("weight")
    if w is not None:
        fam = name.split()[0] if name.lower().split()[0] in ("inter", "pretendard") else "Inter"
        suf = WEIGHTS.get(w if isinstance(w, int) else str(w).lower().replace(" ", ""), "")
        name = (fam + " " + suf).strip()
    return name


def cap_ratio(name="Inter Bold"):
    """Cap height / em for a font (Inter 0.727)."""
    f = font(name, 1000)
    return -f.getbbox("H", anchor="ls")[1] / 1000.0


def size_for_cap(cap, mag=1.0, frame_h=None, name="Inter Bold"):
    """ui.py `size` (em px, display) so that the cap height is `cap` x frame height on screen after camera
    magnification `mag` (cap < 1 = fraction of frame H, cap >= 1 = screen px)."""
    fh = frame_h or FRAME_H
    cap_px = cap * fh if cap < 1 else cap
    return cap_px / max(mag, 1e-6) / cap_ratio(name)


# ------------------------------------------------------------------ colour and paint
NAMED = {"transparent": (0, 0, 0, 0), "none": (0, 0, 0, 0), "white": (255, 255, 255, 255), "black": (0, 0, 0, 255)}


def rgba(c, default=(255, 255, 255, 255)):
    if c is None:
        return default
    if isinstance(c, (list, tuple)):
        return tuple(int(round(v)) for v in (list(c) + [255])[:4])
    s = str(c).strip()
    if s.lower() in NAMED:
        return NAMED[s.lower()]
    s = s.lstrip("#")
    if len(s) not in (3, 4, 6, 8) or any(ch not in "0123456789abcdefABCDEF" for ch in s):
        raise ValueError(f"bad colour {c!r} (use #rgb/#rgba/#rrggbb/#rrggbbaa, [r,g,b,a] or a theme token inside cards)")
    if len(s) in (3, 4):
        s = "".join(ch * 2 for ch in s)
    if len(s) == 6:
        s += "ff"
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4, 6))


def hexc(c):
    return "#%02x%02x%02x%02x" % tuple(rgba(c))


def alpha(c, a):
    """Colour c with its alpha multiplied by a (0..1)."""
    r, g, b, a0 = rgba(c)
    return (r, g, b, int(round(a0 * a)))


def mix(c0, c1, t):
    a, b = np.array(rgba(c0), float), np.array(rgba(c1), float)
    return tuple(int(round(v)) for v in a + (b - a) * t)


def luma(c):
    r, g, b, _ = rgba(c)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0


def _first_colour(p):
    if isinstance(p, dict):
        for key in ("linear", "radial", "conic"):
            if key in p:
                c = p[key][0]
                return c[1] if isinstance(c, (list, tuple)) and len(c) == 2 and isinstance(c[0], (int, float)) and not isinstance(c[1], (int, float)) else c
        return p.get("base", "#808080")
    return p


def _stops(cols, positions=None):
    """Colour list (entries may be [pos, colour]) -> (N,4) float colours, (N,) positions."""
    cc, pp = [], []
    for c in cols:
        if isinstance(c, (list, tuple)) and len(c) == 2 and isinstance(c[0], (int, float)) and not isinstance(c[1], (int, float)):
            pp.append(float(c[0])); cc.append(rgba(c[1]))
        else:
            pp.append(None); cc.append(rgba(c))
    n = len(cc)
    if positions is not None:
        pp = [float(v) for v in positions]
        if len(pp) != n:  # [start, end] range: spread the colours evenly inside it
            pp = list(np.linspace(pp[0], pp[-1], n))
    if n == 1:
        cc, pp = cc * 2, [0.0, 1.0]
        n = 2
    if any(p is None for p in pp):
        if pp[0] is None:
            pp[0] = 0.0
        if pp[-1] is None:
            pp[-1] = 1.0
        idx = [i for i, p in enumerate(pp) if p is not None]
        pp = list(np.interp(range(n), idx, [pp[i] for i in idx]))
    return np.array(cc, np.float32) / 255.0, np.array(pp, np.float32)


def _ramp(t, cols, pos):
    """Map t (array) through colour stops; interpolates premultiplied so fades to transparent keep their hue."""
    t = np.clip(t, pos[0], pos[-1]).astype(np.float32)
    out = np.empty(t.shape + (4,), np.float32)
    a = np.interp(t, pos, cols[:, 3]).astype(np.float32)
    out[..., 3] = a
    for ch in range(3):
        pm = np.interp(t, pos, cols[:, ch] * cols[:, 3])
        out[..., ch] = np.where(a > 1e-6, pm / np.maximum(a, 1e-6), np.interp(t, pos, cols[:, ch]))
    return out


def _mesh_field(X, Y, bw, bh, pts, base, warp=0.0, seed=0):
    """Mesh gradient: normalised Gaussian-weighted blend of colour points (fractions of the box)."""
    base_c = np.array(rgba(base), np.float32) / 255.0
    if warp:
        rng = np.random.default_rng(seed)
        ph = rng.uniform(0, 6.28, 4)
        X = X + warp * bw * 0.08 * np.sin(Y / bh * 5.1 + ph[0]) + warp * bw * 0.04 * np.sin(Y / bh * 11.3 + ph[1])
        Y = Y + warp * bh * 0.08 * np.sin(X / bw * 4.3 + ph[2]) + warp * bh * 0.04 * np.sin(X / bw * 9.7 + ph[3])
    wsum = np.full(np.broadcast(X, Y).shape, 0.08, np.float32)
    acc = wsum[..., None] * base_c
    acc = acc * base_c[3]
    acc_a = wsum * base_c[3]
    for p in pts:
        x, y, c = p[0], p[1], np.array(rgba(p[2]), np.float32) / 255.0
        r = p[3] if len(p) > 3 else 0.45
        d2 = ((X - x * bw) ** 2 + (Y - y * bh) ** 2) / (r * max(bw, bh)) ** 2
        wgt = np.exp(-d2 * 2.2).astype(np.float32)
        wsum = wsum + wgt
        acc = acc + wgt[..., None] * c * c[3]
        acc_a = acc_a + wgt * c[3]
    out = np.empty(wsum.shape + (4,), np.float32)
    a = acc_a / wsum
    out[..., 3] = a
    out[..., :3] = acc[..., :3] / np.maximum(acc_a, 1e-6)[..., None]
    return out


def paint(spec, w, h, ox=0.0, oy=0.0, bw=None, bh=None):
    """Paint array (h, w, 4) float32 straight RGBA 0..1. Pixel (i, j) maps to shape coords
    (j + 0.5 - ox, i + 0.5 - oy) inside a shape box of bw x bh px."""
    bw = float(bw or w); bh = float(bh or h)
    if not isinstance(spec, dict):
        c = np.array(rgba(spec), np.float32) / 255.0
        out = np.empty((h, w, 4), np.float32)
        out[...] = c
        return out
    X = (np.arange(w, dtype=np.float32) + 0.5 - ox)[None, :]
    Y = (np.arange(h, dtype=np.float32) + 0.5 - oy)[:, None]
    if "mesh" in spec:
        out = _mesh_field(X, Y, bw, bh, spec["mesh"], spec.get("base", "#000000"), spec.get("warp", 0.0), spec.get("seed", 0))
    else:
        if "linear" in spec:
            cols = spec["linear"]
            ang = math.radians(spec.get("angle", 0))
            dx, dy = math.cos(ang), math.sin(ang)
            proj = (X - bw / 2) * dx + (Y - bh / 2) * dy
            half = abs(bw / 2 * dx) + abs(bh / 2 * dy) or 1.0
            t = (proj / half + 1) / 2
        elif "radial" in spec:
            cols = spec["radial"]
            cx, cy = spec.get("center", [0.5, 0.5])
            r = spec.get("r", 0.75)
            rx, ry = (r[0] * bw, r[1] * bh) if isinstance(r, (list, tuple)) else (r * max(bw, bh), r * max(bw, bh))
            t = np.sqrt(((X - cx * bw) / rx) ** 2 + ((Y - cy * bh) / ry) ** 2)
        elif "conic" in spec:
            cols = spec["conic"]
            cx, cy = spec.get("center", [0.5, 0.5])
            ang = np.degrees(np.arctan2(Y - cy * bh, X - cx * bw)) - spec.get("angle", -90)
            t = np.mod(ang, 360.0) / 360.0
        else:
            raise ValueError(f"unknown paint {spec!r}")
        c, p = _stops(cols, spec.get("stops"))
        out = _ramp(np.broadcast_to(t, (h, w)), c, p)
    if out.shape[:2] != (h, w):
        out = np.ascontiguousarray(np.broadcast_to(out, (h, w, 4)))
    if spec.get("noise"):
        rng = np.random.default_rng(spec.get("seed", 3))
        out[..., :3] = np.clip(out[..., :3] + rng.normal(0, spec["noise"], (h, w, 1)).astype(np.float32), 0, 1)
    return out


def _gradient(size, spec):
    """Legacy helper: linear gradient image (RGBA) for {"linear":[...],"angle":deg}."""
    w, h = size
    return Image.fromarray((paint(spec, w, h) * 255 + 0.5).astype(np.uint8), "RGBA")


# ------------------------------------------------------------------ canvas
class Cv:
    """RGBA canvas (uint8, straight alpha). Drawing coordinates are display px; (ox, oy) is the display
    point of the canvas' top-left corner, k = PNG px per display px."""

    def __init__(self, wd, hd, k, ox=0.0, oy=0.0):
        self.k = float(k)
        self.ox, self.oy = ox, oy
        self.w, self.h = max(1, int(math.ceil(wd * k - 1e-6))), max(1, int(math.ceil(hd * k - 1e-6)))
        self.a = np.zeros((self.h, self.w, 4), np.uint8)

    def like(self):
        """Empty canvas with the same geometry (EXPLODE draws each part on one)."""
        c = Cv.__new__(Cv)
        c.k, c.ox, c.oy, c.w, c.h = self.k, self.ox, self.oy, self.w, self.h
        c.a = np.zeros(self.a.shape, np.uint8)
        return c

    def px(self, x, y):
        return (x - self.ox) * self.k, (y - self.oy) * self.k

    def region(self, x0, y0, x1, y1, grow=2):
        """Display box -> (X0, Y0, Xg (1,w), Yg (h,1)) output-pixel grids clipped to the canvas, or None."""
        a0, b0 = self.px(x0, y0)
        a1, b1 = self.px(x1, y1)
        X0, Y0 = max(0, int(math.floor(min(a0, a1))) - grow), max(0, int(math.floor(min(b0, b1))) - grow)
        X1, Y1 = min(self.w, int(math.ceil(max(a0, a1))) + grow), min(self.h, int(math.ceil(max(b0, b1))) + grow)
        if X1 <= X0 or Y1 <= Y0:
            return None
        Xg = (np.arange(X0, X1, dtype=np.float32) + 0.5)[None, :]
        Yg = (np.arange(Y0, Y1, dtype=np.float32) + 0.5)[:, None]
        return X0, Y0, Xg, Yg

    def over(self, x0, y0, src):
        """Composite float RGBA (h, w, 4) straight alpha at output px (x0, y0); clips to the canvas and to
        the source's non-transparent bounding box."""
        h, w = src.shape[:2]
        X0, Y0 = max(0, x0), max(0, y0)
        X1, Y1 = min(self.w, x0 + w), min(self.h, y0 + h)
        if X1 <= X0 or Y1 <= Y0:
            return
        s = src[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
        nz = s[..., 3] > 0.0005
        rows = np.flatnonzero(nz.any(1))
        if not len(rows):
            return
        cols = np.flatnonzero(nz.any(0))
        r0, r1, c0, c1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
        s = s[r0:r1, c0:c1]
        X0, Y0 = X0 + c0, Y0 + r0
        X1, Y1 = X0 + (c1 - c0), Y0 + (r1 - r0)
        sa = s[..., 3:4]
        d = self.a[Y0:Y1, X0:X1].astype(np.float32) * (1.0 / 255)
        da = d[..., 3:4]
        keep = da * (1 - sa)
        oa = sa + keep
        rgb = (s[..., :3] * sa + d[..., :3] * keep) / np.maximum(oa, 1e-6)
        dst = self.a[Y0:Y1, X0:X1]
        dst[..., :3] = np.clip(rgb * 255 + 0.5, 0, 255).astype(np.uint8)
        dst[..., 3] = np.clip(oa[..., 0] * 255 + 0.5, 0, 255).astype(np.uint8)

    def over_cv(self, other, opacity=1.0):
        A = other.a[..., 3]
        nz = A > 0
        rows = np.flatnonzero(nz.any(1))
        if not len(rows):
            return
        cols = np.flatnonzero(nz.any(0))
        r0, r1, c0, c1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
        src = other.a[r0:r1, c0:c1].astype(np.float32) * (1.0 / 255)
        if opacity != 1.0:
            src[..., 3] *= opacity
        dx = int(round((other.ox - self.ox) * self.k)); dy = int(round((other.oy - self.oy) * self.k))
        self.over(dx + c0, dy + r0, src)

    def image(self):
        return Image.fromarray(self.a, "RGBA")

    def put_image(self, im, x0, y0, opacity=1.0):
        """Composite a PIL RGBA image at output px."""
        src = np.asarray(im.convert("RGBA")).astype(np.float32) / 255.0
        if opacity != 1.0:
            src[..., 3] *= opacity
        self.over(int(x0), int(y0), src)


def _cov(d):
    return np.clip(0.5 - d, 0.0, 1.0).astype(np.float32)


def _rr_sdf(X, Y, x0, y0, x1, y1, r):
    """Signed distance (px) to a rounded rectangle; r scalar or [tl, tr, br, bl]."""
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hw, hh = abs(x1 - x0) / 2, abs(y1 - y0) / 2
    px, py = X - cx, Y - cy
    m = max(0.0, min(hw, hh))
    if isinstance(r, (list, tuple)):
        tl, tr, br, bl = [min(max(float(v), 0.0), m) for v in r]
        rr = np.where(px < 0, np.where(py < 0, tl, bl), np.where(py < 0, tr, br)).astype(np.float32)
    else:
        rr = min(max(float(r), 0.0), m)
    qx = np.abs(px) - hw + rr
    qy = np.abs(py) - hh + rr
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rr


def _ell_sdf(X, Y, cx, cy, rx, ry):
    if abs(rx - ry) < 1e-3:
        return np.hypot(X - cx, Y - cy) - rx
    # first-order ellipse distance (good enough for AA)
    nx, ny = (X - cx) / rx, (Y - cy) / ry
    f = np.hypot(nx, ny) - 1
    g = np.hypot(nx / rx, ny / ry) / np.maximum(np.hypot(nx, ny), 1e-6)
    return f / np.maximum(g, 1e-6)


def _rr_perimeter(x0, y0, x1, y1, r):
    w, h = x1 - x0, y1 - y0
    r = min(r, w / 2, h / 2)
    return 2 * (w - 2 * r) + 2 * (h - 2 * r) + 2 * math.pi * r


def _rr_param(X, Y, x0, y0, x1, y1, r):
    """Arc-length position (px, clockwise from the top-left end of the top edge) of the nearest border point."""
    w, h = x1 - x0, y1 - y0
    r = min(r, w / 2, h / 2)
    lx, ly = w - 2 * r, h - 2 * r
    q = math.pi * r / 2
    cx = np.clip(X, x0 + r, x1 - r); cy = np.clip(Y, y0 + r, y1 - r)
    dx, dy = X - cx, Y - cy
    s = np.zeros(np.broadcast(X, Y).shape, np.float32)
    inside = (dx == 0) & (dy == 0)
    # straight edges (pick the nearest edge for points inside the inner rect)
    dt, db, dl, dr = Y - y0, y1 - Y, X - x0, x1 - X
    near = np.argmin(np.stack(np.broadcast_arrays(dt, dr, db, dl)), axis=0)
    top = ((dx == 0) & (dy < 0)) | (inside & (near == 0))
    right = ((dy == 0) & (dx > 0)) | (inside & (near == 1))
    bottom = ((dx == 0) & (dy > 0)) | (inside & (near == 2))
    left = ((dy == 0) & (dx < 0)) | (inside & (near == 3))
    Xb, Yb = np.broadcast_arrays(X, Y)
    s = np.where(top, np.clip(Xb - (x0 + r), 0, lx), s)
    s = np.where(right, lx + q + np.clip(Yb - (y0 + r), 0, ly), s)
    s = np.where(bottom, lx + q + ly + q + np.clip((x1 - r) - Xb, 0, lx), s)
    s = np.where(left, 2 * lx + 2 * q + ly + q + np.clip((y1 - r) - Yb, 0, ly), s)
    corner = (dx != 0) & (dy != 0)
    ang = np.arctan2(dy, dx)  # -pi..pi, y down
    tr = corner & (dx > 0) & (dy < 0)
    br = corner & (dx > 0) & (dy > 0)
    bl = corner & (dx < 0) & (dy > 0)
    tl = corner & (dx < 0) & (dy < 0)
    s = np.where(tr, lx + r * (ang + math.pi / 2), s)
    s = np.where(br, lx + q + ly + r * ang, s)
    s = np.where(bl, lx + q + ly + q + lx + r * (ang - math.pi / 2), s)
    s = np.where(tl, 2 * lx + 2 * q + ly + q + ly + r * (ang + math.pi), s)
    return s.astype(np.float32), 2 * lx + 2 * ly + 4 * q


def _rr_point(s, x0, y0, x1, y1, r):
    """Point on the rounded-rect border at arc length s (same parametrisation as _rr_param)."""
    w, h = x1 - x0, y1 - y0
    r = min(r, w / 2, h / 2)
    lx, ly, q = w - 2 * r, h - 2 * r, math.pi * r / 2
    L = 2 * lx + 2 * ly + 4 * q
    s = s % L
    segs = [("e", (x0 + r, y0), (1, 0), lx), ("c", (x1 - r, y0 + r), -90, q), ("e", (x1, y0 + r), (0, 1), ly),
            ("c", (x1 - r, y1 - r), 0, q), ("e", (x1 - r, y1), (-1, 0), lx), ("c", (x0 + r, y1 - r), 90, q),
            ("e", (x0, y1 - r), (0, -1), ly), ("c", (x0 + r, y0 + r), 180, q)]
    for kind, p, d, ln in segs:
        if s <= ln or ln == segs[-1][3] and kind == "c" and p == segs[-1][1]:
            if kind == "e":
                return p[0] + d[0] * s, p[1] + d[1] * s
            a = math.radians(d) + (s / r if r > 0 else 0)
            return p[0] + r * math.cos(a), p[1] + r * math.sin(a)
        s -= ln
    return x0 + r, y0


def _side_param(side, box, r):
    """Arc-length position for a side name or an angle (deg, 0 = right, -90 = top)."""
    x0, y0, x1, y1 = box
    names = {"right": 0, "bottom-right": 45, "bottom": 90, "bottom-left": 135, "left": 180, "top-left": -135,
             "top": -90, "top-right": -45}
    ang = names.get(side, side) if isinstance(side, str) else side
    ang = float(ang)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w, h = x1 - x0, y1 - y0
    # direction scaled to the box aspect so "top-left" means the corner
    tx, ty = math.cos(math.radians(ang)) * w / 2, math.sin(math.radians(ang)) * h / 2
    L = _rr_perimeter(x0, y0, x1, y1, r)
    best, bs = 1e18, 0.0
    for i in range(720):
        s = L * i / 720
        px, py = _rr_point(s, x0, y0, x1, y1, r)
        d = (math.atan2(py - cy, px - cx) - math.atan2(ty, tx) + math.pi) % (2 * math.pi) - math.pi
        if abs(d) < best:
            best, bs = abs(d), s
    return bs, L


# ------------------------------------------------------------------ primitives (display coords)
def _fill(cv, reg, cov, spec, sbox):
    """Composite coverage `cov` over region `reg`, painted with `spec` mapped to shape box sbox (display)."""
    X0, Y0 = reg[0], reg[1]
    h, w = cov.shape
    if not np.any(cov > 0.0005):
        return
    sx0, sy0 = cv.px(sbox[0], sbox[1])
    sx1, sy1 = cv.px(sbox[2], sbox[3])
    p = paint(spec, w, h, ox=sx0 - X0, oy=sy0 - Y0, bw=max(1e-3, sx1 - sx0), bh=max(1e-3, sy1 - sy0))
    p[..., 3] *= cov
    cv.over(X0, Y0, p)


def shape_cov(cv, box, r, grow=2):
    reg = cv.region(*box, grow=grow)
    if reg is None:
        return None, None
    X0, Y0, Xg, Yg = reg
    k = cv.k
    a0, b0 = cv.px(box[0], box[1]); a1, b1 = cv.px(box[2], box[3])
    rr = [v * k for v in r] if isinstance(r, (list, tuple)) else r * k
    return reg, _cov(_rr_sdf(Xg, Yg, a0, b0, a1, b1, rr))


def d_rrect(cv, box, r, spec, pbox=None):
    reg, cov = shape_cov(cv, box, r)
    if reg is not None:
        _fill(cv, reg, cov, spec, pbox or box)


def d_ellipse(cv, box, spec, pbox=None):
    reg = cv.region(*box)
    if reg is None:
        return
    X0, Y0, Xg, Yg = reg
    a0, b0 = cv.px(box[0], box[1]); a1, b1 = cv.px(box[2], box[3])
    cov = _cov(_ell_sdf(Xg, Yg, (a0 + a1) / 2, (b0 + b1) / 2, (a1 - a0) / 2, (b1 - b0) / 2))
    _fill(cv, reg, cov, spec, pbox or box)


def ring_cov(cv, box, r, width, align="inside", dash=None, grow=None):
    """Coverage of a rounded-rect border of `width` display px. Returns (reg, cov, s, L) (s = arc length px)."""
    k = cv.k
    wpx = width * k
    off = {"inside": 0.0, "center": wpx / 2, "outside": wpx}[align]
    g = int(math.ceil(off)) + 2
    reg = cv.region(*box, grow=g if grow is None else grow)
    if reg is None:
        return None, None, None, None
    X0, Y0, Xg, Yg = reg
    a0, b0 = cv.px(box[0], box[1]); a1, b1 = cv.px(box[2], box[3])
    rr = r * k if not isinstance(r, (list, tuple)) else [v * k for v in r]
    d = _rr_sdf(Xg, Yg, a0, b0, a1, b1, rr) - off
    cov = np.clip(_cov(d) - _cov(d + wpx), 0, 1)
    s = L = None
    if dash:
        rs = rr if not isinstance(rr, list) else max(rr)
        s, L = _rr_param(Xg, Yg, a0, b0, a1, b1, rs)
        on, offd = dash[0] * k, dash[1] * k
        per = on + offd
        n = max(1, int(round(L / per)))
        sc = L / (n * per)
        on, per = on * sc, per * sc
        m = np.mod(s, per)
        cov = cov * np.clip(np.clip(0.5 + np.minimum(m, on - m), 0, 1) + np.clip(m - per + 0.5, 0, 1), 0, 1)
    return reg, cov, s, L


def d_border(cv, box, r, border, ctx=None):
    """Border: legacy [colour, width] or {"color"|"stops"|"paint", "angle", "width", "dash", "align"}."""
    if not border:
        return
    if isinstance(border, (list, tuple)) and len(border) == 2 and not isinstance(border[0], (int, float)):
        col, width, dash, align, pnt = border[0], border[1], None, "inside", None
        pnt = col
    else:
        width = border.get("width", 1.5)
        dash = border.get("dash")
        align = border.get("align", "inside")
        if "paint" in border:
            pnt = border["paint"]
        elif "stops" in border:
            pnt = {"linear": border["stops"], "angle": border.get("angle", 45)}
        elif "linear" in border or "radial" in border or "conic" in border:
            pnt = {kk: v for kk, v in border.items() if kk not in ("width", "dash", "align")}
        else:
            pnt = border.get("color", "#ffffff33")
    reg, cov, _, _ = ring_cov(cv, box, r, width, align, dash)
    if reg is not None:
        _fill(cv, reg, cov, pnt, box)


def d_arc(cv, cx, cy, R, width, a0, a1, spec, cap="round", pbox=None):
    """Arc stroke centred on radius R (display px); angles in degrees, 0 = 3 o'clock, clockwise (y down)."""
    k = cv.k
    reg = cv.region(cx - R - width, cy - R - width, cx + R + width, cy + R + width)
    if reg is None:
        return
    X0, Y0, Xg, Yg = reg
    pcx, pcy = cv.px(cx, cy)
    Rp, hw = R * k, width * k / 2
    dx, dy = Xg - pcx, Yg - pcy
    rad = np.hypot(dx, dy)
    sweep = a1 - a0
    if abs(sweep) >= 359.999:
        d = np.abs(rad - Rp) - hw
    else:
        ang = np.degrees(np.arctan2(dy, dx))
        rel = np.mod(ang - a0, 360.0)
        within = rel <= sweep
        d_in = np.abs(rad - Rp) - hw
        ends = []
        for a in (a0, a1):
            ex, ey = pcx + Rp * math.cos(math.radians(a)), pcy + Rp * math.sin(math.radians(a))
            ends.append(np.hypot(Xg - ex, Yg - ey))
        if cap == "round":
            d_out = np.minimum(ends[0], ends[1]) - hw
        else:
            d_out = np.full(d_in.shape, 1e9, np.float32)
        d = np.where(within, d_in, d_out)
    cov = _cov(d)
    _fill(cv, reg, cov, spec, pbox or (cx - R - width / 2, cy - R - width / 2, cx + R + width / 2, cy + R + width / 2))


def _ss_mask(cv, bbox, draw_fn, ss=None):
    """Supersampled Pillow mask over display bbox. draw_fn(draw, tf, scale) where tf(x, y) maps display
    coords to mask px and scale = mask px per display px. Returns (reg, cov)."""
    reg = cv.region(*bbox, grow=3)
    if reg is None:
        return None, None
    X0, Y0, Xg, Yg = reg
    w, h = Xg.shape[1], Yg.shape[0]
    s = ss or (SS if w * h < 3_000_000 else 2)
    m = Image.new("L", (w * s, h * s), 0)
    d = ImageDraw.Draw(m)
    k = cv.k

    def tf(x, y):
        return (((x - cv.ox) * k - X0) * s, ((y - cv.oy) * k - Y0) * s)
    draw_fn(d, tf, k * s)
    if s > 1:
        m = m.resize((w, h), Image.BOX)
    return reg, np.asarray(m, np.float32) / 255.0


def d_poly(cv, pts, spec, closed=True, width=None, joint="curve", pbox=None, caps=True):
    """Filled polygon (width None) or polyline stroke of `width` display px."""
    if len(pts) < 2:
        return
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    g = (width or 0) + 2
    bbox = (min(xs) - g, min(ys) - g, max(xs) + g, max(ys) + g)

    def fn(d, tf, sc):
        q = [tf(x, y) for x, y in pts]
        if width is None:
            d.polygon(q, fill=255)
        else:
            lw = max(1, int(round(width * sc)))
            d.line(q + ([q[0]] if closed else []), fill=255, width=lw, joint=joint)
            if caps and not closed:
                rr = width * sc / 2
                for p in (q[0], q[-1]):
                    d.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=255)
    reg, cov = _ss_mask(cv, bbox, fn)
    if reg is not None:
        _fill(cv, reg, cov, spec, pbox or (min(xs), min(ys), max(xs), max(ys)))


def _blur_rgba(im, radius):
    """Gaussian blur in premultiplied space (no dark fringes from transparent pixels)."""
    radius = float(radius)
    if radius <= 0:
        return im
    return im.convert("RGBa").filter(ImageFilter.GaussianBlur(radius)).convert("RGBA")


def _gblur_np(a, sigma):
    """Approximate Gaussian blur of a float 2-D array (three box passes per axis, edge-clamped)."""
    sigma = float(sigma)
    if sigma <= 0.3:
        return a
    r = max(1, int(round(math.sqrt(12 * sigma * sigma / 3 + 1) / 2)))
    out = a.astype(np.float32)
    for axis in (0, 1):
        for _ in range(3):
            pad = [(0, 0), (0, 0)]
            pad[axis] = (r + 1, r)
            c = np.cumsum(np.pad(out, pad, mode="edge"), axis=axis, dtype=np.float64)
            n = out.shape[axis]
            hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
            lo = np.take(c, np.arange(0, n), axis=axis)
            out = ((hi - lo) / (2 * r + 1)).astype(np.float32)
    return out


def _soft_mask(size, draw_fn, sigma, max_down=8):
    """Blurred L mask of `size` px; drawn and blurred at reduced resolution when sigma is large."""
    W, H = size
    sigma = float(sigma)
    f = int(max(1, min(max_down, sigma / 3.0)))
    w, h = max(1, int(math.ceil(W / f))), max(1, int(math.ceil(H / f)))
    m = Image.new("L", (w, h), 0)
    draw_fn(ImageDraw.Draw(m), 1.0 / f)
    if sigma > 0:
        m = m.filter(ImageFilter.GaussianBlur(sigma / f))
    if f > 1:
        m = m.resize((W, H), Image.BILINEAR)
    return m


# ------------------------------------------------------------------ text
def _vshift(fnt, text, anchor_v):
    """Baseline offset from an anchor point with vertical anchor a/t/m/s/b/d (Pillow semantics)."""
    t = text or "H"
    return fnt.getbbox(t, anchor="l" + anchor_v)[1] - fnt.getbbox(t, anchor="ls")[1]


def _run_width(text, fnt, track):
    return fnt.getlength(text) + track * max(0, len(text) - 1) if text else 0.0


def wrap_text(text, fnt, max_w, track=0.0, max_lines=None):
    """Greedy word wrap (output px). Adds an ellipsis when max_lines cuts the text."""
    words, lines, cur = text.split(" "), [], ""
    for w_ in words:
        cand = (cur + " " + w_).strip()
        if cur and _run_width(cand, fnt, track) > max_w:
            lines.append(cur); cur = w_
        else:
            cur = cand
    if cur:
        lines.append(cur)
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and _run_width(last + "…", fnt, track) > max_w:
            last = last[:-1]
        lines[-1] = last.rstrip() + "…"
    return lines


def _ellipsize(text, fnt, max_w, track=0.0):
    if _run_width(text, fnt, track) <= max_w:
        return text
    while text and _run_width(text + "…", fnt, track) > max_w:
        text = text[:-1]
    return text.rstrip() + "…"


def _norm_lines(spec, default_font, default_paint, size):
    """spec text/lines/runs -> list of lines; line = list of run dicts {text, font, size, paint, track}."""
    lines = spec.get("lines")
    if lines is None:
        lines = str(spec.get("text", "")).split("\n")
    out = []
    preset = spec.get("preset")
    for li, ln in enumerate(lines):
        runs = ln if isinstance(ln, list) else [{"text": ln}]
        line = []
        for r in runs:
            r = {"text": r} if isinstance(r, str) else dict(r)
            fn = font_name(r, None) if ("font" in r or "weight" in r) else None
            pnt = r.get("fill", r.get("color"))
            if preset == "pair" and fn is None:
                fn = font_name({"font": "Inter", "weight": spec.get("heavy", "bold") if li == 0 else spec.get("light", "regular")})
                if pnt is None and li > 0:
                    pnt = alpha(default_paint if not isinstance(default_paint, dict) else "#ffffff", spec.get("light_alpha", 0.55))
            line.append({"text": r.get("text", ""), "font": fn or default_font,
                         "size": r.get("size", size * r.get("scale", 1.0)), "paint": pnt if pnt is not None else default_paint,
                         "track": r.get("tracking", spec.get("tracking", 0.0))})
        # key word: split a run so `key` gets key_fill
        key = spec.get("key")
        if key:
            nl = []
            for r in line:
                t = r["text"]
                i = t.find(key)
                if i < 0 or r.get("_key"):
                    nl.append(r); continue
                if t[:i]:
                    nl.append(dict(r, text=t[:i]))
                nl.append(dict(r, text=key, paint=spec.get("key_fill", THEMES["dark"]["accent"]), _key=True,
                               font=font_name({"font": "Inter", "weight": spec["key_weight"]}) if spec.get("key_weight") else r["font"]))
                if t[i + len(key):]:
                    nl.append(dict(r, text=t[i + len(key):]))
            line = nl
        out.append(line)
    return out


def text_layout(cv, x, y, lines, anchor="la", align=None, line_h=1.2, max_w=None):
    """Lay out lines of runs at display (x, y). Returns list of placed runs and block box (display)."""
    k = cv.k
    placed, widths, metrics = [], [], []
    for line in lines:
        wsum = 0.0
        asc = desc = 0.0
        for r in line:
            f = font(r["font"], r["size"] * k)
            tr = r["track"] / 100.0 * r["size"] * k  # tracking in % em
            if max_w and len(line) == 1:
                r["text"] = _ellipsize(r["text"], f, max_w * k, tr)
            r["_f"], r["_tr"] = f, tr
            r["_w"] = _run_width(r["text"], f, tr)
            wsum += r["_w"] + (tr if r is not line[-1] else 0)
            a, d = f.getmetrics()
            asc, desc = max(asc, a), max(desc, d)
        widths.append(wsum)
        metrics.append((asc, desc, max((r["size"] for r in line), default=16) * k))
    if not lines:
        return [], (x, y, x, y)
    bw = max(widths) if widths else 0.0
    lh = [m[2] * line_h for m in metrics]
    asc0, desc_last = metrics[0][0], metrics[-1][1]
    total_h = asc0 + sum(lh[1:]) + desc_last
    h_a, v_a = anchor[0], anchor[1] if len(anchor) > 1 else "a"
    align = align or {"l": "left", "m": "center", "r": "right"}[h_a]
    px, py = cv.px(x, y)
    bx0 = px - {"l": 0, "m": bw / 2, "r": bw}[h_a]
    f0 = lines[0][0]["_f"] if lines[0] else font("Inter", 16 * k)
    t0 = "".join(r["text"] for r in lines[0]) or "H"
    if len(lines) == 1:
        base0 = py + _vshift(f0, t0, v_a)
    else:
        top = {"a": py, "t": py, "m": py - total_h / 2, "s": py - asc0, "b": py - total_h, "d": py - total_h}[v_a]
        base0 = top + asc0
    base = base0
    for li, line in enumerate(lines):
        if li:
            base += lh[li]
        lx = bx0 + {"left": 0, "center": (bw - widths[li]) / 2, "right": bw - widths[li]}[align]
        for r in line:
            placed.append((r, lx, base))
            lx += r["_w"] + r["_tr"]
    box = ((bx0) / k + cv.ox, (base0 - asc0) / k + cv.oy, (bx0 + bw) / k + cv.ox, (base + desc_last) / k + cv.oy)
    return placed, box


def _run_mask(cv, r, lx, base):
    """Coverage mask (reg, cov) of one placed run (output px coords lx, base)."""
    f, tr, text = r["_f"], r["_tr"], r["text"]
    if not text.strip():
        return None, None
    a, d = f.getmetrics()
    sz = r["size"] * cv.k
    x0, x1 = int(math.floor(lx - sz * 0.3)), int(math.ceil(lx + r["_w"] + sz * 0.3))
    y0, y1 = int(math.floor(base - a - sz * 0.25)), int(math.ceil(base + d + sz * 0.25))
    X0, Y0 = max(0, x0), max(0, y0)
    X1, Y1 = min(cv.w, x1), min(cv.h, y1)
    if X1 <= X0 or Y1 <= Y0:
        return None, None
    m = Image.new("L", (x1 - x0, y1 - y0), 0)
    dr = ImageDraw.Draw(m)
    if abs(tr) < 1e-6:
        dr.text((lx - x0, base - y0), text, font=f, fill=255, anchor="ls")
    else:
        for i, ch in enumerate(text):
            cx = lx - x0 + f.getlength(text[:i]) + tr * i
            dr.text((cx, base - y0), ch, font=f, fill=255, anchor="ls")
    cov = np.asarray(m, np.float32)[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0] / 255.0
    Xg = (np.arange(X0, X1, dtype=np.float32) + 0.5)[None, :]
    Yg = (np.arange(Y0, Y1, dtype=np.float32) + 0.5)[:, None]
    return (X0, Y0, Xg, Yg), cov


def _wrap_spec(spec, fname, size, k):
    """"wrap": true + max_w -> split text into lines that fit (max_lines adds an ellipsis)."""
    if not (spec.get("wrap") and spec.get("max_w") and "lines" not in spec):
        return spec
    f = font(fname, size * k)
    tr = spec.get("tracking", 0.0) / 100.0 * size * k
    lines = wrap_text(str(spec.get("text", "")), f, spec["max_w"] * k, tr, spec.get("max_lines"))
    return dict(spec, lines=lines)


def draw_text(cv, x, y, spec, default_font="Inter Medium", default_paint="#ffffff", anchor=None):
    """Draw text spec at display (x, y). spec keys: text|lines, font, weight, size|cap(+mag), fill|color,
    tracking (% em), anchor, align, line_h, max_w, preset ("pair"), key/key_fill, opacity.
    Returns the block box (display)."""
    size = spec.get("size")
    fname = font_name(spec, default_font)
    if spec.get("cap") is not None:
        size = size_for_cap(spec["cap"], spec.get("mag", 1.0), spec.get("frame_h"), fname)
    size = size or 16
    spec = _wrap_spec(spec, fname, size, cv.k)
    pnt = spec.get("fill", spec.get("color", default_paint))
    lines = _norm_lines(spec, fname, pnt, size)
    placed, box = text_layout(cv, x, y, lines, spec.get("anchor", anchor or "la"), spec.get("align"), spec.get("line_h", 1.2), spec.get("max_w"))
    op = spec.get("opacity", 1.0)
    span = spec.get("fill_span", "run")
    for r, lx, base in placed:
        reg, cov = _run_mask(cv, r, lx, base)
        if reg is None:
            continue
        if op != 1.0:
            cov = cov * op
        k = cv.k
        cap = r["size"] * k * 0.727
        if span == "block":
            pb = box
        else:
            pb = ((lx) / k + cv.ox, (base - cap) / k + cv.oy, (lx + r["_w"]) / k + cv.ox, base / k + cv.oy)
        _fill(cv, reg, cov, r["paint"], pb)
    return box


# ------------------------------------------------------------------ shadows, glows, effects
SHADOW_PRESETS = {
    "soft": [{"y": 2, "blur": 6, "color": "#0000000F"}, {"y": 30, "blur": 80, "color": "#00000024"}],
    "float": [{"y": 6, "blur": 16, "color": "#0000001F"}, {"y": 40, "blur": 110, "color": "#00000038"}],
    "lift": [{"y": 1, "blur": 3, "color": "#00000014"}, {"y": 8, "blur": 24, "color": "#0000001A"}],
    "dark": [{"y": 24, "blur": 60, "color": "#000000B3"}],
    "deep": [{"y": 10, "blur": 24, "color": "#00000080"}, {"y": 50, "blur": 140, "color": "#000000CC"}],
}


def shadow_list(sh):
    if not sh:
        return []
    if isinstance(sh, str):
        return [dict(s) for s in SHADOW_PRESETS[sh]]
    if isinstance(sh, dict):
        return [sh]
    out = []
    for s in sh:
        out += shadow_list(s)
    return out


def shadow_pad(shs):
    return max([s.get("blur", 24) * 1.5 + abs(s.get("y", 12)) + abs(s.get("x", 0)) + max(0, s.get("spread", 0)) for s in shs] or [0])


def d_shadow(cv, box, r, sh, knock=False, ellipse=False, default_y=12, default_blur=24):
    """Blurred silhouette of a rounded rect (CSS-like: blur = 2 sigma, display px). knock=True removes it
    under the shape itself (for translucent / glass fills)."""
    k = cv.k
    dx, dy = sh.get("x", 0), sh.get("y", default_y)
    blur, spread = sh.get("blur", default_blur), sh.get("spread", 0)
    col = rgba(sh.get("color", "#00000066"))
    m = blur * 1.5 + spread + 2
    sb = (box[0] + dx - spread, box[1] + dy - spread, box[2] + dx + spread, box[3] + dy + spread)
    reg = cv.region(sb[0] - m, sb[1] - m, sb[2] + m, sb[3] + m, grow=0)
    if reg is None:
        return
    X0, Y0, Xg, Yg = reg
    W, H = Xg.shape[1], Yg.shape[0]
    a0, b0 = cv.px(sb[0], sb[1]); a1, b1 = cv.px(sb[2], sb[3])
    rr = (r * k + spread * k) if not isinstance(r, (list, tuple)) else max(r) * k

    def fn(d, s):
        bb = [(a0 - X0) * s, (b0 - Y0) * s, (a1 - X0) * s, (b1 - Y0) * s]
        if ellipse:
            d.ellipse(bb, fill=255)
        else:
            d.rounded_rectangle(bb, radius=max(0, rr * s), fill=255)
    mask = _soft_mask((W, H), fn, blur / 2 * k)
    cov = np.asarray(mask, np.float32) / 255.0
    if knock:
        a0, b0 = cv.px(box[0], box[1]); a1, b1 = cv.px(box[2], box[3])
        rr0 = r * k if not isinstance(r, (list, tuple)) else [v * k for v in r]
        sc = _ell_sdf(Xg, Yg, (a0 + a1) / 2, (b0 + b1) / 2, (a1 - a0) / 2, (b1 - b0) / 2) if ellipse else _rr_sdf(Xg, Yg, a0, b0, a1, b1, rr0)
        cov = cov * (1 - _cov(sc))
    p = np.empty((H, W, 4), np.float32)
    p[..., :3] = np.array(col[:3], np.float32) / 255.0
    p[..., 3] = cov * col[3] / 255.0
    cv.over(X0, Y0, p)


def d_inner_shadow(cv, box, r, sh):
    """Inner shadow inside a rounded rect: {"x","y","blur","color","spread"} (blur = 2 sigma)."""
    k = cv.k
    reg, S = shape_cov(cv, box, r, grow=1)
    if reg is None:
        return
    X0, Y0, Xg, Yg = reg
    W, H = Xg.shape[1], Yg.shape[0]
    dx, dy, blur = sh.get("x", 0), sh.get("y", 2), sh.get("blur", 6)
    sp = sh.get("spread", 0)
    a0, b0 = cv.px(box[0] + dx + sp, box[1] + dy + sp); a1, b1 = cv.px(box[2] + dx - sp, box[3] + dy - sp)
    rr = r * k if not isinstance(r, (list, tuple)) else max(r) * k

    def fn(d, s):
        d.rectangle([0, 0, W * s, H * s], fill=255)
        d.rounded_rectangle([(a0 - X0) * s, (b0 - Y0) * s, (a1 - X0) * s, (b1 - Y0) * s], radius=max(0, rr * s), fill=0)
    A = np.asarray(_soft_mask((W, H), fn, blur / 2 * k), np.float32) / 255.0
    _fill(cv, reg, S * A, sh.get("color", "#0000001F"), box)


def d_glow_blob(cv, cx, cy, rx, ry, color, sigma, opacity=1.0):
    """Soft ellipse blob (sigma display px)."""
    k = cv.k
    m = sigma * 3
    reg = cv.region(cx - rx - m, cy - ry - m, cx + rx + m, cy + ry + m, grow=0)
    if reg is None:
        return
    X0, Y0, Xg, Yg = reg
    W, H = Xg.shape[1], Yg.shape[0]
    pcx, pcy = cv.px(cx, cy)

    def fn(d, s):
        d.ellipse([(pcx - rx * k - X0) * s, (pcy - ry * k - Y0) * s, (pcx + rx * k - X0) * s, (pcy + ry * k - Y0) * s], fill=255)
    cov = np.asarray(_soft_mask((W, H), fn, sigma * k), np.float32) / 255.0 * opacity
    col = rgba(color)
    p = np.empty((H, W, 4), np.float32)
    p[..., :3] = np.array(col[:3], np.float32) / 255.0
    p[..., 3] = cov * col[3] / 255.0
    cv.over(X0, Y0, p)


def with_fx(cv, bbox, fx, draw, content=True):
    """Draw an element with drop shadows / glow / opacity. draw(tmp_cv) draws in display coords.
    content=False draws only the shadows / glow (EXPLODE: the effect of a split text is its own part)."""
    shs = shadow_list(fx.get("shadow"))
    glow = fx.get("glow")
    op = fx.get("opacity", 1.0)
    if not shs and not glow and op == 1.0:
        if content:
            draw(cv)
        return
    m = max(shadow_pad(shs), (glow.get("blur", 24) * 1.5 if glow else 0)) + 4
    tmp = Cv(bbox[2] - bbox[0] + 2 * m, bbox[3] - bbox[1] + 2 * m, cv.k, bbox[0] - m, bbox[1] - m)
    draw(tmp)
    A = tmp.image().getchannel("A")
    for s in shs + ([dict(glow, x=0, y=0)] if glow else []):
        sig = s.get("blur", 24) / 2 * cv.k
        f = int(max(1, min(8, sig / 3)))
        a = A.resize((max(1, A.width // f), max(1, A.height // f)), Image.BILINEAR) if f > 1 else A
        a = a.filter(ImageFilter.GaussianBlur(float(sig / f)))
        if f > 1:
            a = a.resize(A.size, Image.BILINEAR)
        col = rgba(s.get("color", "#00000066"))
        cov = np.asarray(a, np.float32) / 255.0 * s.get("opacity", 1.0)
        p = np.empty(cov.shape + (4,), np.float32)
        p[..., :3] = np.array(col[:3], np.float32) / 255.0
        p[..., 3] = cov * col[3] / 255.0
        dx, dy = cv.px(tmp.ox + s.get("x", 0), tmp.oy + s.get("y", 0))
        cv.over(int(round(dx)), int(round(dy)), p)
    if content:
        cv.over_cv(tmp, op)


# ------------------------------------------------------------------ icons (24-unit grid, stroke 2)
def _star_pts(cx, cy, ro, ri, n=5, rot=-90):
    pts = []
    for i in range(n * 2):
        a = math.radians(rot + i * 180 / n)
        rr = ro if i % 2 == 0 else ri
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def _spark_pts(cx, cy, r, n=48, power=2.6):
    """4-point sparkle (astroid-like)."""
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        pts.append((cx + r * math.copysign(abs(c) ** power, c), cy + r * math.copysign(abs(s) ** power, s)))
    return pts


def _heart_pts(cx, cy, s, n=60):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * s, cy + y * s))
    return pts


def _gear_pts(cx, cy, ro, ri, n=8):
    pts = []
    for i in range(n * 4):
        a = 2 * math.pi * (i - 0.5) / (n * 4)
        rr = ro if (i % 4) in (1, 2) else ri
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def _bubble_pts(x0, y0, x1, y1, r, tail, n=6):
    """Rounded-rect speech bubble outline; tail = [(x, y) ...] spliced into the bottom edge (right to left)."""
    pts = []
    for (cx, cy, a0) in ((x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        if a0 == 0:
            pts += list(tail)
    return pts


def _pin_pts(cx, cy, r, tip):
    pts = []
    for i in range(41):
        a = math.radians(140 - i * 280 / 40)
        pts.append((cx + r * math.cos(a), cy - r * math.sin(a)))
    pts.append((cx, tip))
    return pts


ICONS = {
    "check": [("l", [(5, 12.5), (10, 17.5), (19, 7)])],
    "x": [("l", [(6, 6), (18, 18)]), ("l", [(18, 6), (6, 18)])],
    "plus": [("l", [(12, 5), (12, 19)]), ("l", [(5, 12), (19, 12)])],
    "minus": [("l", [(5, 12), (19, 12)])],
    "arrow_up": [("l", [(12, 19.5), (12, 5)]), ("l", [(6, 11), (12, 5), (18, 11)])],
    "arrow_down": [("l", [(12, 4.5), (12, 19)]), ("l", [(6, 13), (12, 19), (18, 13)])],
    "arrow_right": [("l", [(4.5, 12), (19, 12)]), ("l", [(13, 6), (19, 12), (13, 18)])],
    "arrow_left": [("l", [(19.5, 12), (5, 12)]), ("l", [(11, 6), (5, 12), (11, 18)])],
    "arrow_up_right": [("l", [(7, 17), (17, 7)]), ("l", [(8.5, 7), (17, 7), (17, 15.5)])],
    "arrow_down_right": [("l", [(7, 7), (17, 17)]), ("l", [(17, 8.5), (17, 17), (8.5, 17)])],
    "chevron_right": [("l", [(9, 5.5), (15.5, 12), (9, 18.5)])],
    "chevron_left": [("l", [(15, 5.5), (8.5, 12), (15, 18.5)])],
    "chevron_down": [("l", [(5.5, 9), (12, 15.5), (18.5, 9)])],
    "chevron_up": [("l", [(5.5, 15), (12, 8.5), (18.5, 15)])],
    "search": [("c", 10.5, 10.5, 6.5), ("l", [(15.5, 15.5), (20, 20)])],
    "bell": [("l", [(6, 16.5), (6, 11)]), ("a", 12, 11, 6, 180, 360), ("l", [(18, 11), (18, 16.5)]),
             ("l", [(4, 17), (20, 17)]), ("a", 12, 18.5, 2.3, 0, 180)],
    "home": [("lc", [(4.5, 10.5), (12, 4), (19.5, 10.5), (19.5, 20), (4.5, 20)]), ("l", [(10, 20), (10, 14.5), (14, 14.5), (14, 20)])],
    "chart": [("l", [(6, 20), (6, 13)]), ("l", [(12, 20), (12, 5)]), ("l", [(18, 20), (18, 10)])],
    "trend": [("l", [(3, 17), (9, 11), (13, 15), (21, 7)]), ("l", [(15, 7), (21, 7), (21, 13)])],
    "pie": [("c", 12, 12, 8.5), ("l", [(12, 3.5), (12, 12), (19.4, 16.3)])],
    "calendar": [("r", 3.5, 5, 17, 15.5, 3), ("l", [(3.5, 10), (20.5, 10)]), ("l", [(8, 3), (8, 7)]), ("l", [(16, 3), (16, 7)])],
    "clock": [("c", 12, 12, 8.5), ("l", [(12, 7.5), (12, 12), (15.5, 14)])],
    "user": [("c", 12, 8, 4), ("a", 12, 21, 7.5, 180, 360)],
    "users": [("c", 9, 8.5, 3.6), ("a", 9, 20.5, 6.5, 180, 360), ("a", 16.5, 9, 3.2, -80, 110), ("a", 17, 20.5, 4.5, 250, 360)],
    "settings": [("gc", 12, 12, 9.5, 7.2, 8), ("c", 12, 12, 3)],
    "play": [("p", [(8, 5), (19, 12), (8, 19)])],
    "pause": [("rf", 6.5, 5, 4, 14, 1.5), ("rf", 13.5, 5, 4, 14, 1.5)],
    "star": [("pc", "star")],
    "star_fill": [("pf", "star")],
    "heart": [("pc", "heart")],
    "heart_fill": [("pf", "heart")],
    "bolt": [("lc", [(13, 2.5), (4.5, 13.5), (11.5, 13.5), (10.5, 21.5), (19.5, 10), (12.5, 10)])],
    "bolt_fill": [("p", [(13, 2.5), (4.5, 13.5), (11.5, 13.5), (10.5, 21.5), (19.5, 10), (12.5, 10)])],
    "mail": [("r", 3, 5.5, 18, 13, 2.5), ("l", [(3.5, 7), (12, 13), (20.5, 7)])],
    "chat": [("lc", _bubble_pts(3.5, 4.5, 20.5, 17, 4.2, [(11, 17), (6.5, 20.5), (7, 17)]))],
    "folder": [("lc", [(3, 6.5), (9.5, 6.5), (11.5, 9), (21, 9), (21, 19), (3, 19)])],
    "file": [("lc", [(6, 3), (14, 3), (19, 8), (19, 21), (6, 21)]), ("l", [(14, 3), (14, 8), (19, 8)])],
    "image": [("r", 3.5, 4.5, 17, 15, 3), ("c", 9, 9.5, 1.8), ("l", [(4.5, 18), (10, 12.5), (14, 16.5), (16.5, 14), (20, 17.5)])],
    "sparkle": [("pf", "spark")],
    "sparkles": [("pf", "spark"), ("pf", "spark2"), ("pf", "spark3")],
    "send": [("lc", [(3, 11), (21, 3), (14, 21), (11, 13)]), ("l", [(11, 13), (21, 3)])],
    "lock": [("r", 5, 10.5, 14, 10, 2.5), ("l", [(8, 10.5), (8, 8)]), ("a", 12, 8, 4, 180, 360), ("l", [(16, 8), (16, 10.5)])],
    "filter": [("lc", [(4, 5), (20, 5), (14, 12.5), (14, 19), (10, 21), (10, 12.5)])],
    "more": [("cf", 6, 12, 1.7), ("cf", 12, 12, 1.7), ("cf", 18, 12, 1.7)],
    "more_v": [("cf", 12, 6, 1.7), ("cf", 12, 12, 1.7), ("cf", 12, 18, 1.7)],
    "menu": [("l", [(4, 7), (20, 7)]), ("l", [(4, 12), (20, 12)]), ("l", [(4, 17), (20, 17)])],
    "grid": [("r", 4, 4, 7, 7, 1.5), ("r", 13, 4, 7, 7, 1.5), ("r", 4, 13, 7, 7, 1.5), ("r", 13, 13, 7, 7, 1.5)],
    "list": [("l", [(9, 7), (20, 7)]), ("l", [(9, 12), (20, 12)]), ("l", [(9, 17), (20, 17)]),
             ("cf", 4.5, 7, 1.3), ("cf", 4.5, 12, 1.3), ("cf", 4.5, 17, 1.3)],
    "inbox": [("lc", [(3, 13), (6, 5), (18, 5), (21, 13), (21, 19), (3, 19)]),
              ("l", [(3, 13), (8, 13), (9.5, 15.5), (14.5, 15.5), (16, 13), (21, 13)])],
    "tag": [("lc", [(3, 3.5), (11, 3.5), (20.5, 13), (13, 20.5), (3.5, 11)]), ("cf", 7.6, 7.6, 1.4)],
    "flag": [("l", [(5, 21), (5, 4)]), ("lc", [(5, 4), (19, 4), (15.5, 8.5), (19, 13), (5, 13)])],
    "globe": [("c", 12, 12, 8.5), ("l", [(3.5, 12), (20.5, 12)]), ("e", 8.3, 3.5, 15.7, 20.5)],
    "cloud": [("cf", 8, 14.5, 4.5), ("cf", 13, 11, 5.5), ("cf", 17.5, 14.5, 4), ("rf", 8, 13, 9.5, 6, 3)],
    "code": [("l", [(8, 7), (3, 12), (8, 17)]), ("l", [(16, 7), (21, 12), (16, 17)]), ("l", [(13.5, 5), (10.5, 19)])],
    "mic": [("r", 9, 3, 6, 11, 3), ("a", 12, 11, 6.5, 0, 180), ("l", [(12, 17.5), (12, 21)])],
    "video": [("r", 3, 6, 13, 12, 2.5), ("lc", [(16, 10), (21, 7), (21, 17), (16, 14)])],
    "music": [("l", [(9, 18), (9, 5.5), (19, 3.5), (19, 16)]), ("c", 6.6, 18, 2.4), ("c", 16.6, 16, 2.4)],
    "camera": [("r", 3, 7, 18, 13, 3), ("c", 12, 13.5, 3.5), ("l", [(8, 7), (9.5, 4.5), (14.5, 4.5), (16, 7)])],
    "pin": [("pc", "pin"), ("c", 12, 10, 2.4)],
    "eye": [("ec", 2.5, 6, 21.5, 18), ("c", 12, 12, 3)],
    "download": [("l", [(12, 4), (12, 15)]), ("l", [(7, 10.5), (12, 15.5), (17, 10.5)]), ("l", [(4, 20), (20, 20)])],
    "upload": [("l", [(12, 16), (12, 4.5)]), ("l", [(7, 9), (12, 4), (17, 9)]), ("l", [(4, 20), (20, 20)])],
    "refresh": [("a", 12, 12, 7.5, -50, 250), ("l", [(16.8, 2.8), (17.2, 6.4), (13.6, 6.8)])],
    "trash": [("l", [(4, 6.5), (20, 6.5)]), ("lc", [(6, 6.5), (7, 20.5), (17, 20.5), (18, 6.5)]), ("l", [(9.5, 6.5), (10, 3.5), (14, 3.5), (14.5, 6.5)])],
    "edit": [("lc", [(15, 4), (20, 9), (9, 20), (4, 20), (4, 15)]), ("l", [(13, 6), (18, 11)])],
    "bookmark": [("lc", [(6, 3.5), (18, 3.5), (18, 21), (12, 16.5), (6, 21)])],
    "layers": [("lc", [(12, 3), (21, 8), (12, 13), (3, 8)]), ("l", [(3, 12.5), (12, 17.5), (21, 12.5)]), ("l", [(3, 16.5), (12, 21.5), (21, 16.5)])],
    "dollar": [("l", [(12, 3), (12, 21)]), ("l", [(17, 6.5), (9.75, 6.5)]), ("a", 9.75, 9.25, 2.75, 90, 270), ("l", [(9.75, 12), (14.25, 12)]),
               ("a", 14.25, 14.75, 2.75, -90, 90), ("l", [(14.25, 17.5), (6.5, 17.5)])],
    "check_circle": [("c", 12, 12, 9), ("l", [(8, 12.3), (11, 15.3), (16.5, 9.3)])],
    "info": [("c", 12, 12, 9), ("l", [(12, 11), (12, 16.5)]), ("cf", 12, 7.6, 1.3)],
    "shield": [("lc", [(12, 3), (19.5, 6), (19, 13), (12, 21), (5, 13), (4.5, 6)])],
    "rocket": [("lc", [(12, 2.5), (15.5, 7), (15.5, 15), (8.5, 15), (8.5, 7)]), ("c", 12, 9.5, 1.6),
               ("lc", [(8.5, 11.5), (5.5, 15), (5.5, 18), (8.5, 15.5)]), ("lc", [(15.5, 11.5), (18.5, 15), (18.5, 18), (15.5, 15.5)]),
               ("l", [(10.5, 18), (10.5, 20)]), ("l", [(13.5, 18), (13.5, 20)])],
    "wand": [("l", [(4, 20), (15, 9)]), ("pf", "spark4")],
    "loop": [("a", 8.5, 12, 4.5, 30, 330), ("a", 15.5, 12, 4.5, 210, 510)],
    "layout": [("r", 3.5, 4, 17, 16, 3), ("l", [(3.5, 9), (20.5, 9)]), ("l", [(9.5, 9), (9.5, 20)])],
    "zap": [("p", [(13, 2.5), (4.5, 13.5), (11.5, 13.5), (10.5, 21.5), (19.5, 10), (12.5, 10)])],
}
_SHAPES = {"star": lambda: _star_pts(12, 12.5, 9.5, 4.2), "heart": lambda: _heart_pts(12, 12.6, 0.53),
           "spark": lambda: _spark_pts(12, 12, 9), "spark2": lambda: _spark_pts(19.5, 4.5, 3.2), "spark3": lambda: _spark_pts(5, 19, 2.6),
           "spark4": lambda: _spark_pts(17.5, 6.5, 5), "pin": lambda: _pin_pts(12, 10, 7, 21.5)}


def d_icon(cv, name, x, y, size, color="#ffffff", stroke=2.0, fill=False):
    """Icon `name` in a size x size display box at (x, y) (top-left). stroke in 24-unit grid px."""
    ops = ICONS.get(name)
    if ops is None:
        raise ValueError(f"unknown icon {name!r} (see ui.ICONS)")
    s = size / 24.0
    sw = stroke

    def fn(d, tf, sc):
        lw = max(1, int(round(sw * s * sc)))
        hw = sw * s * sc / 2

        def P(px, py):
            return tf(x + px * s, y + py * s)

        def cap(p):
            d.ellipse([p[0] - hw, p[1] - hw, p[0] + hw, p[1] + hw], fill=255)
        for op in ops:
            kind = op[0]
            if kind in ("l", "lc"):
                q = [P(*p) for p in op[1]]
                if fill and kind == "lc":
                    d.polygon(q, fill=255)
                d.line(q + ([q[0]] if kind == "lc" else []), fill=255, width=lw, joint="curve")
                for p in (q if kind == "lc" else (q[0], q[-1])):
                    cap(p)
            elif kind in ("c", "cf"):
                cx, cy = P(op[1], op[2]); rr = op[3] * s * sc
                if kind == "cf" or fill:
                    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=255)
                if kind == "c":
                    d.ellipse([cx - rr - hw, cy - rr - hw, cx + rr + hw, cy + rr + hw], outline=255, width=lw)
            elif kind == "ec":
                (a0, b0), (a1, b1) = P(op[1], op[2]), P(op[3], op[4])
                d.ellipse([a0 - hw, b0 - hw, a1 + hw, b1 + hw], outline=255, width=lw)
            elif kind == "e":
                (a0, b0), (a1, b1) = P(op[1], op[2]), P(op[3], op[4])
                d.ellipse([a0 - hw, b0 - hw, a1 + hw, b1 + hw], outline=255, width=lw)
            elif kind == "a":
                cx, cy = P(op[1], op[2]); rr = op[3] * s * sc
                d.arc([cx - rr - hw, cy - rr - hw, cx + rr + hw, cy + rr + hw], op[4], op[5], fill=255, width=lw)
                for a in (op[4], op[5]):
                    cap((cx + rr * math.cos(math.radians(a)), cy + rr * math.sin(math.radians(a))))
            elif kind in ("r", "rf"):
                (a0, b0), (a1, b1) = P(op[1], op[2]), P(op[1] + op[3], op[2] + op[4])
                rr = op[5] * s * sc
                if kind == "rf" or fill:
                    d.rounded_rectangle([a0, b0, a1, b1], radius=rr, fill=255)
                if kind == "r":
                    d.rounded_rectangle([a0 - hw, b0 - hw, a1 + hw, b1 + hw], radius=rr + hw, outline=255, width=lw)
            elif kind == "p":
                d.polygon([P(*p) for p in op[1]], fill=255)
            elif kind in ("pc", "pf"):
                q = [P(*p) for p in _SHAPES[op[1]]()]
                if kind == "pf" or fill:
                    d.polygon(q, fill=255)
                else:
                    d.line(q + [q[0]], fill=255, width=lw, joint="curve")
            elif kind == "gc":
                q = [P(*p) for p in _gear_pts(op[1], op[2], op[3], op[4], op[5])]
                d.line(q + [q[0]], fill=255, width=lw, joint="curve")
    reg, cov = _ss_mask(cv, (x - 2, y - 2, x + size + 2, y + size + 2), fn)
    if reg is not None:
        _fill(cv, reg, cov, color, (x, y, x + size, y + size))


# ------------------------------------------------------------------ themes and item context
THEMES = {
    "dark": {"surface": "#141416", "surface2": "#1D1D20", "raised": "#26262A", "line": "#FFFFFF14", "track": "#FFFFFF1A",
             "fg": "#FFFFFF", "fg2": "#FFFFFFA6", "fg3": "#FFFFFF5C", "accent": "#0099FF", "accent2": "#146EF5",
             "good": "#34D399", "bad": "#FB7185", "warn": "#FBBF24", "invert": "#FFFFFF", "invert_fg": "#0B0B10",
             "border": "#FFFFFF1F", "chip": "#FFFFFF0F"},
    "light": {"surface": "#FFFFFF", "surface2": "#F4F4F7", "raised": "#FFFFFF", "line": "#0B0B1012", "track": "#0B0B100F",
              "fg": "#0B0B10", "fg2": "#5B5B68", "fg3": "#9A9AA8", "accent": "#0068D6", "accent2": "#0099FF",
              "good": "#16A34A", "bad": "#E11D48", "warn": "#D97706", "invert": "#0B0B10", "invert_fg": "#FFFFFF",
              "border": "#0B0B1014", "chip": "#0B0B100A"},
}
SHADOW_PRESETS["lift-dark"] = [{"y": 2, "blur": 6, "color": "#00000059"}, {"y": 12, "blur": 32, "color": "#00000066"}]


class Ctx:
    def __init__(self, w, h, T, surface):
        self.w, self.h, self.T, self.surface = w, h, T, surface
        self.hook = None   # EXPLODE level (draw_container routes its items through it); sub() contexts never inherit it

    @property
    def dark(self):
        return luma(self.surface) < 0.5

    def tok(self, c, default=None):
        """Colour token: fg fg2 fg3 line track accent accent2 good bad warn surface surface2 raised invert
        invert_fg border chip, "accent-grad" / "accent-grad-v" (paints), or any colour/paint."""
        if c is None:
            c = default
        if isinstance(c, str):
            if c == "accent-grad":
                return {"linear": [self.T["accent"], self.T["accent2"]], "angle": 0}
            if c == "accent-grad-v":
                return {"linear": [mix(self.T["accent"], "#ffffff", 0.25), self.T["accent"]], "angle": 90}
            if c in self.T:
                return self.T[c]
        return c

    def sub(self, w, h, T=None, surface=None):
        return Ctx(w, h, T or self.T, surface or self.surface)


def _L(v, ref, default=0.0):
    if v is None:
        return default
    if isinstance(v, str) and v.strip().endswith("%"):
        return float(v.strip()[:-1]) / 100.0 * ref
    return float(v)


def _theme(spec, parent=None):
    """Theme dict for a container: explicit "theme", else from the fill's luminance, else the parent's."""
    th = spec.get("theme")
    if th:
        T = dict(THEMES[th])
    else:
        f = spec.get("fill")
        if isinstance(f, str) and f in ("accent-grad", "accent-grad-v"):  # paint tokens: theme from the parent, else dark
            f = parent.get("accent") if parent is not None else THEMES["dark"]["accent"]
        if f is not None and not (isinstance(f, str) and f in THEMES["dark"]) and rgba(_first_colour(f))[3] >= 128:
            T = dict(THEMES["light" if luma(_first_colour(f)) > 0.55 else "dark"])
        elif parent is not None:
            T = dict(parent)
        elif f is not None:
            T = dict(THEMES["dark"])
        else:
            T = dict(THEMES["light"])  # legacy default card fill is white
    for key in ("accent", "accent2", "good", "bad", "fg", "fg2", "fg3"):
        if key in spec:
            T[key] = spec[key]
    return T


def _geo(it, ctx, ox, oy):
    x = ox + _L(it.get("x"), ctx.w)
    y = oy + _L(it.get("y"), ctx.h)
    w = _L(it.get("w"), ctx.w) if it.get("w") is not None else None
    h = _L(it.get("h"), ctx.h) if it.get("h") is not None else None
    return x, y, w, h


def _monotone(xs, ys, per=16):
    """Monotone cubic (Fritsch-Carlson) samples through the points."""
    n = len(xs)
    if n < 3:
        return list(zip(xs, ys))
    xs, ys = np.array(xs, float), np.array(ys, float)
    dx = np.diff(xs); dy = np.diff(ys); m = dy / dx
    t = np.zeros(n)
    t[0], t[-1] = m[0], m[-1]
    for i in range(1, n - 1):
        t[i] = 0 if m[i - 1] * m[i] <= 0 else 3 * (dx[i - 1] + dx[i]) / ((2 * dx[i] + dx[i - 1]) / m[i - 1] + (dx[i] + 2 * dx[i - 1]) / m[i])
    pts = []
    for i in range(n - 1):
        for j in range(per):
            u = j / per
            h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
            pts.append((xs[i] + u * dx[i], h00 * ys[i] + h10 * dx[i] * t[i] + h01 * ys[i + 1] + h11 * dx[i] * t[i + 1]))
    pts.append((xs[-1], ys[-1]))
    return pts


# ------------------------------------------------------------------ EXPLODE draw hooks (see explode() below)
def _sub(it, name, box=None, kind=None, xf=None, base=False, text=None, yf=None):
    """Draw hook for EXPLODE. Normal rendering (no it["_only"]): always True, nothing recorded.
    While exploding, every stroke of a registered drawer is gated by its sub-part name: the call records the
    sub-part (geometry box in display px, kind, x_frac, base, text) in it["_subs"] (when given) and returns True
    only when `name` is in it["_only"]. `box` may be a callable; it is evaluated only while recording."""
    only = it.get("_only")
    if only is None:
        return True
    subs = it.get("_subs")
    if subs is not None:
        b = box() if callable(box) else box
        rec = subs.get(name)
        if rec is None:
            subs[name] = {"box": [float(v) for v in b] if b else None, "kind": kind, "x_frac": xf, "base": base, "text": text, "y_frac": yf}
        elif b:
            rb = rec["box"]
            rec["box"] = [float(v) for v in b] if rb is None else [min(rb[0], b[0]), min(rb[1], b[1]), max(rb[2], b[2]), max(rb[3], b[3])]
    return name in only


def _grow(box, mx, my=None):
    my = mx if my is None else my
    return (box[0] - mx, box[1] - my, box[2] + mx, box[3] + my)


def _union(*boxes):
    bs = [b for b in boxes if b]
    if not bs:
        return None
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))


def _fx_margin(fx):
    """Display px an effect (shadow list / glow / opacity dict for with_fx) can reach beyond its element box."""
    shs = shadow_list(fx.get("shadow")) if fx else []
    glow = (fx or {}).get("glow")
    if not shs and not glow:
        return 0.0
    m = max(shadow_pad(shs), (glow.get("blur", 24) * 1.5 if glow else 0)) + 4
    off = max([abs(s.get("x", 0)) + abs(s.get("y", 12)) for s in shs] or [0])
    return m + off + 2


def _blob_box(cx, cy, rx, ry, sigma):
    """Region a d_glow_blob can touch."""
    return (cx - rx - sigma * 3 - 1, cy - ry - sigma * 3 - 1, cx + rx + sigma * 3 + 1, cy + ry + sigma * 3 + 1)


def _plain_text(spec):
    if spec.get("lines"):
        return "\n".join("".join(r if isinstance(r, str) else str(r.get("text", "")) for r in (ln if isinstance(ln, list) else [ln]))
                         for ln in spec["lines"])
    return str(spec.get("text", ""))


def _numeric(text):
    """True for value-like strings: 1,284  92%  $48.9k  +12%  36h  6m 24s  4.62%."""
    import re
    t = str(text).strip()
    return bool(t) and bool(re.fullmatch(r"[+\-\u2212]?[$\u20ac\u00a3\u00a5]?\d[\d,.]*\s*(%|[kKmMbBhx]|pts?|ms|s)?(\s*\d+\s*[a-z]{1,3})?", t))


def _split_mode(it, slot, text, size):
    """Text split mode for a text slot of an exploding item ("words" | "chars" | "lines" | None)."""
    f = it.get("_split")
    return f(slot, text, size) if callable(f) else None


def _rrect_rows(cv, box, r, spec, pbox=None, y_from=None, y_to=None, under=0):
    """d_rrect restricted to PNG rows [y_from, y_to): an exact pixel partition (bar body / cap).
    under > 0 (body parts): the `under` rows above y_from are kept too where the shape and its paint are opaque
    (interior columns), so the part drawn above (the cap) hides the partition: a body that is stretched while the cap
    is translated can not open a 1 px seam (the flat recomposite stays exact: opaque cap over opaque body)."""
    reg, cov = shape_cov(cv, box, r)
    if reg is None:
        return
    Y0, n = reg[1], cov.shape[0]
    cov = cov.copy()
    if y_from is not None:
        k = max(0, min(n, y_from - Y0))
        k2 = max(0, k - int(under))
        if k2 < k:
            sb = pbox or box
            h, w = cov.shape
            sx0, sy0 = cv.px(sb[0], sb[1])
            sx1, sy1 = cv.px(sb[2], sb[3])
            pa = paint(spec, w, h, ox=sx0 - reg[0], oy=sy0 - Y0, bw=max(1e-3, sx1 - sx0), bh=max(1e-3, sy1 - sy0))[k2:k, :, 3]
            band = cov[k2:k]
            cov[k2:k] = np.where((band >= 0.999) & (pa >= 0.999), band, 0.0)
        cov[:k2] = 0
    if y_to is not None:
        cov[max(0, min(n, y_to - Y0)):] = 0
    _fill(cv, reg, cov, spec, pbox or box)


def _text_tokens(text, mode):
    """[(a, b)] character ranges of the words / characters of a run (whitespace has no token)."""
    import unicodedata
    out = []
    if mode == "chars":
        for i, ch in enumerate(text):
            if ch.isspace():
                continue
            if out and unicodedata.combining(ch) and out[-1][1] == i:
                out[-1] = (out[-1][0], i + 1)
            else:
                out.append((i, i + 1))
    elif mode == "words":
        i, n = 0, len(text)
        while i < n:
            if text[i].isspace():
                i += 1
                continue
            j = i
            while j < n and not text[j].isspace():
                j += 1
            out.append((i, j))
            i = j
    else:  # lines: the whole run
        if text.strip():
            out.append((0, len(text)))
    return out


def _token_masks(cv, r, lx, base, toks):
    """Per-token coverage masks on _run_mask's region: each token's own glyphs, drawn at their in-run positions."""
    f, tr, text = r["_f"], r["_tr"], r["text"]
    a, d = f.getmetrics()
    sz = r["size"] * cv.k
    x0, x1 = int(math.floor(lx - sz * 0.3)), int(math.ceil(lx + r["_w"] + sz * 0.3))
    y0, y1 = int(math.floor(base - a - sz * 0.25)), int(math.ceil(base + d + sz * 0.25))
    X0, Y0 = max(0, x0), max(0, y0)
    X1, Y1 = min(cv.w, x1), min(cv.h, y1)
    out = []
    for ta, tb in toks:
        m = Image.new("L", (x1 - x0, y1 - y0), 0)
        dr = ImageDraw.Draw(m)
        if abs(tr) < 1e-6:
            tx = lx - x0 + f.getlength(text[:tb]) - f.getlength(text[ta:tb])   # keeps the pair kerning at the left edge
            dr.text((tx, base - y0), text[ta:tb], font=f, fill=255, anchor="ls")
        else:
            for i in range(ta, tb):
                dr.text((lx - x0 + f.getlength(text[:i]) + tr * i, base - y0), text[i], font=f, fill=255, anchor="ls")
        out.append(np.asarray(m, np.float32)[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0] / 255.0)
    return out


def _draw_text_split(cv, x, y, spec, it, prefix, mode, default_font="Inter Medium", default_paint="#ffffff"):
    """draw_text split into sub-parts prefix + "w{j}" (words), "c{j}" (characters) or "l{j}" (lines).
    The whole-run coverage is partitioned among the tokens whose own glyphs cover each pixel, so the parts add up
    to draw_text's coverage exactly and no token carries ink of another (no residue). Returns the block box."""
    size = spec.get("size")
    fname = font_name(spec, default_font)
    if spec.get("cap") is not None:
        size = size_for_cap(spec["cap"], spec.get("mag", 1.0), spec.get("frame_h"), fname)
    size = size or 16
    spec = _wrap_spec(spec, fname, size, cv.k)
    pnt = spec.get("fill", spec.get("color", default_paint))
    lines = _norm_lines(spec, fname, pnt, size)
    placed, box = text_layout(cv, x, y, lines, spec.get("anchor", "la"), spec.get("align"), spec.get("line_h", 1.2), spec.get("max_w"))
    op = spec.get("opacity", 1.0)
    span = spec.get("fill_span", "run")
    k = cv.k
    letter, kind = {"words": ("w", "word"), "chars": ("c", "char"), "lines": ("l", "text")}[mode]
    bw = max(1e-6, box[2] - box[0])
    runs_line = [li for li, ln in enumerate(lines) for _ in ln]
    j = 0
    for (r, lx, base), li in zip(placed, runs_line):
        text = r["text"]
        toks = _text_tokens(text, "chars" if mode == "chars" else ("words" if mode == "words" else "lines"))
        if not toks:
            continue
        f, tr = r["_f"], r["_tr"]
        a_, d_ = f.getmetrics()
        names, want = [], []
        for ta, tb in toks:
            nm = f"{prefix}{letter}{li if mode == 'lines' else j}"
            if mode != "lines":
                j += 1
            tx0 = lx + (f.getlength(text[:ta]) + tr * ta)
            tx1 = lx + (f.getlength(text[:tb]) + tr * max(0, tb - 1))
            pad = r["size"] * k * 0.12
            gb = ((tx0 - pad) / k + cv.ox, (base - a_ - pad) / k + cv.oy, (tx1 + pad) / k + cv.ox, (base + d_ + pad) / k + cv.oy)
            xf = round(((gb[0] + gb[2]) / 2 - box[0]) / bw, 4)
            names.append(nm)
            want.append(_sub(it, nm, gb, kind, xf, text=text[ta:tb]))
        if not any(want):
            continue
        reg, M = _run_mask(cv, r, lx, base)
        if reg is None:
            continue
        ms = _token_masks(cv, r, lx, base, toks)
        S = np.zeros_like(M)
        for m in ms:
            S += m
        cap = r["size"] * k * 0.727
        pb = box if span == "block" else ((lx) / k + cv.ox, (base - cap) / k + cv.oy, (lx + r["_w"]) / k + cv.ox, base / k + cv.oy)
        cov_s = np.where(S > 1e-6, M / np.maximum(S, 1e-6), 0.0).astype(np.float32)
        left = np.where(S > 1e-6, 0.0, M).astype(np.float32)          # ink no token claims (shaping): nearest token by x
        if left.any():
            cols = (np.arange(M.shape[1], dtype=np.float32) + 0.5)[None, :]
            cxs = []
            for m in ms:
                cs = m.sum(0)
                cxs.append(float((cs * cols[0]).sum() / max(cs.sum(), 1e-6)))
            near = np.argmin(np.abs(cols - np.array(cxs, np.float32)[:, None]), axis=0)
        for ti, (m, w_) in enumerate(zip(ms, want)):
            if not w_:
                continue
            cov = m * cov_s
            if left.any():
                cov = cov + left * (near == ti)[None, :]
            if op != 1.0:
                cov = cov * op
            _fill(cv, reg, cov, r["paint"], pb)
    return box


# ------------------------------------------------------------------ card items
def _it_text(cv, it, ctx, ox, oy):
    x, y, _, _ = _geo(it, ctx, ox, oy)
    sp = dict(it)
    if isinstance(sp.get("size"), str):
        sp["size"] = _L(sp["size"], ctx.h)
    if sp.get("max_w") is not None:
        sp["max_w"] = _L(sp["max_w"], ctx.w)
    sp["fill"] = ctx.tok(it.get("fill", it.get("color")), "fg")
    sp.pop("color", None)
    if sp.get("lines"):  # theme tokens inside runs
        sp["lines"] = [[dict(r, fill=ctx.tok(r.get("fill", r.get("color")))) if isinstance(r, dict) and (r.get("fill") or r.get("color")) else r
                        for r in ln] if isinstance(ln, list) else ln for ln in sp["lines"]]
    if sp.get("key_fill"):
        sp["key_fill"] = ctx.tok(sp["key_fill"])
    fx = {kk: it[kk] for kk in ("shadow", "glow") if kk in it}
    mode = _split_mode(it, "", _plain_text(sp), sp.get("size") or 16) if it.get("_only") is not None else None
    if mode:  # EXPLODE: words / chars / lines as sub-parts; a shadow / glow is one "fx" part under them
        box = measure_text(cv.k, x, y, sp)
        if fx and _sub(it, "fx", lambda: _grow(box, _fx_margin(fx)), "glow"):
            with_fx(cv, box, fx, lambda c: draw_text(c, x, y, sp), content=False)
        return _draw_text_split(cv, x, y, sp, it, "", mode)
    if fx:
        box = measure_text(cv.k, x, y, sp)
        with_fx(cv, box, fx, lambda c: draw_text(c, x, y, sp))
        return box
    return draw_text(cv, x, y, sp)


def _it_rect(cv, it, ctx, ox, oy):
    x, y, w, h = _geo(it, ctx, ox, oy)
    box = (x, y, x + w, y + h)
    r = it.get("r", 0)
    fx = {kk: it[kk] for kk in ("shadow", "glow", "opacity") if kk in it}

    def dr(c):
        d_rrect(c, box, r, ctx.tok(it.get("fill"), "#ffffff"))
        if it.get("sheen"):
            _sheen(c, box, r, it["sheen"], ctx)
        d_border(c, box, r, it.get("border"))
    with_fx(cv, box, fx, dr)


def _it_circle(cv, it, ctx, ox, oy):
    x, y, _, _ = _geo(it, ctx, ox, oy)
    dd = _L(it["d"], ctx.w)
    box = (x, y, x + dd, y + dd)
    if it["t"] == "avatar" and it.get("art") not in (None, False):
        seed = it.get("seed", it["art"] if not isinstance(it["art"], bool) else sum(map(ord, it.get("text", "a"))))
        im = avatar_art_image(dd * cv.k, seed, it.get("bg"))
        px, py = cv.px(x, y)
        cv.put_image(im, int(round(px)), int(round(py)))
        if it.get("border"):
            d_border(cv, box, dd / 2, it["border"])
        return
    d_ellipse(cv, box, ctx.tok(it.get("fill"), "#6b7cff"))
    if it.get("border"):
        d_border(cv, box, dd / 2, it["border"])
    if it["t"] == "avatar" and it.get("text"):
        draw_text(cv, x + dd / 2, y + dd / 2, {"text": it["text"], "font": it.get("font", "Inter SemiBold"),
                                                "size": it.get("size", dd * 0.4), "fill": ctx.tok(it.get("color"), "#ffffff"), "anchor": "mm"})


def _it_bars(cv, it, ctx, ox, oy):
    x, y, w, h = _geo(it, ctx, ox, oy)
    new = it["t"] == "bar_chart"
    vals = it["values"]; n = len(vals)
    gap = _L(it.get("gap", (w / n) * 0.34 if new else 8), w)
    lab = it.get("labels")
    lsz = it.get("label_size", max(10, min(15, h * 0.055)))
    lab_h = lsz * 2.0 if lab else 0
    top = it.get("hlabel_size", max(11, min(16, h * 0.06))) * 2.6 if (new and it.get("hlabel")) else 0
    y = y + top
    h = h - top
    ph = h - lab_h
    bw = (w - gap * (n - 1)) / n
    r = it.get("r", bw * 0.3 if new else 4)
    vmax = it.get("max", max(vals) if new else 1.0) or 1.0
    fill = ctx.tok(it.get("fill"), "track" if (new or not ctx.dark) else "#ffffff33")  # legacy default on dark surfaces
    hfill = ctx.tok(it.get("hfill"), "accent-grad-v" if new else "accent")
    hl = it.get("highlight")
    hls = hl if isinstance(hl, list) else ([hl] if hl is not None else [])
    span = it.get("fill_span", "bar")
    ng = it.get("grid", 0)
    for g in range(ng):
        if _sub(it, "grid", (x - 1, y + ph * g / ng - 2, x + w + 1, y + ph * g / ng + 2), "grid"):
            _it_divider(cv, {"x": 0, "y": 0, "w": w, "dash": [3, 5]}, ctx, x, y + ph * g / ng)
    if it.get("track_bars"):
        for i in range(n):
            x0 = x + i * (bw + gap)
            if _sub(it, "track", (x0 - 1, y - 1, x0 + bw + 1, y + ph + 1), "track"):
                d_rrect(cv, (x0, y, x0 + bw, y + ph), min(r, bw / 2), ctx.tok(it["track_bars"] if isinstance(it["track_bars"], str) else "track"))
    exploding = it.get("_only") is not None
    for i, v in enumerate(vals):
        bh = max(2, ph * v / vmax)
        x0 = x + i * (bw + gap); y1 = y + ph
        col = hfill if i in hls else fill
        pb = (x, y, x + w, y + ph) if span == "chart" else (x0, y1 - bh, x0 + bw, y1)
        rr = min(r, bw / 2, bh / 2) if not it.get("round_top") else [min(r, bw / 2, bh)] * 2 + [0, 0]
        glow = i in hls and it.get("glow", new)
        xf = round(i / max(1, n - 1), 4)
        bb = (x0 - 1, y1 - bh - 1, x0 + bw + 1, y1 + 1)
        gb = _blob_box(x0 + bw / 2, y1 - bh / 2, bw * 0.7, bh * 0.55, bw * 0.6) if glow else None
        rtop = rr[0] if isinstance(rr, list) else rr
        if exploding and rtop >= 6:  # EXPLODE: square body (stretched from the baseline) + rounded cap (translated)
            yc = int(round((y1 - bh + rtop - cv.oy) * cv.k))
            ycd = yc / cv.k + cv.oy
            und = max(1, int(round(cv.k)))      # 1 display px of body under the cap (no seam while the bar grows)
            if _sub(it, f"bar{i}.body", _union((x0 - 1, ycd - 2, x0 + bw + 1, y1 + 1), gb), "bar", xf):
                if glow:
                    d_glow_blob(cv, x0 + bw / 2, y1 - bh / 2, bw * 0.7, bh * 0.55, alpha(_first_colour(col), 0.35), bw * 0.6)
                _rrect_rows(cv, (x0, y1 - bh, x0 + bw, y1), rr, col, pb, y_from=yc, under=und)
            if _sub(it, f"bar{i}.cap", (x0 - 1, y1 - bh - 1, x0 + bw + 1, ycd + 1), "bar", xf):
                _rrect_rows(cv, (x0, y1 - bh, x0 + bw, y1), rr, col, pb, y_to=yc)
        elif _sub(it, f"bar{i}", _union(bb, gb), "bar", xf):
            if glow:
                d_glow_blob(cv, x0 + bw / 2, y1 - bh / 2, bw * 0.7, bh * 0.55, alpha(_first_colour(col), 0.35), bw * 0.6)
            d_rrect(cv, (x0, y1 - bh, x0 + bw, y1), rr, col, pb)
        if lab:
            lsp = {"text": str(lab[i]), "size": lsz, "font": "Inter Medium", "fill": ctx.tok("fg" if i in hls else "fg3"), "anchor": "md"}
            if _sub(it, f"label{i}", lambda: _grow(measure_text(cv.k, x0 + bw / 2, y + h, lsp), lsz * 0.3), "label", xf, text=lsp["text"]):
                draw_text(cv, x0 + bw / 2, y + h, lsp)   # one part per bar label: it is drawn over the previous bar's glow
    if it.get("hlabel") and hls:
        i = hls[0]
        bh = max(2, ph * vals[i] / vmax)
        tcx, tby, tsz = x + i * (bw + gap) + bw / 2, y + ph - bh - 6, it.get("hlabel_size", max(11, min(16, (h + top) * 0.06)))
        if _sub(it, "tooltip", lambda: _tooltip_box(cv, tcx, tby, it["hlabel"], ctx, tsz), "tooltip", text=str(it["hlabel"])):
            _tooltip(cv, tcx, tby, it["hlabel"], ctx, size=tsz)


def _tooltip_box(cv, cx, by, text, ctx, size=13):
    """Geometry (display px, shadow included) of _tooltip."""
    f = font("Inter SemiBold", size * cv.k)
    tw = f.getlength(text) / cv.k
    ph, pw = size * 2.0, tw + size * 1.4
    return _grow((cx - pw / 2, by - ph, cx + pw / 2, by), _fx_margin({"shadow": "lift-dark" if ctx.dark else "lift"}))


def _tooltip(cv, cx, by, text, ctx, size=13):
    """Small inverted pill with a value; (cx, by) = bottom centre of the pill."""
    f = font("Inter SemiBold", size * cv.k)
    tw = f.getlength(text) / cv.k
    ph, pw = size * 2.0, tw + size * 1.4
    box = (cx - pw / 2, by - ph, cx + pw / 2, by)
    with_fx(cv, box, {"shadow": "lift-dark" if ctx.dark else "lift"}, lambda c: d_rrect(c, box, ph / 2, ctx.tok("invert")))
    draw_text(cv, cx, by - ph / 2, {"text": text, "size": size, "font": "Inter SemiBold", "fill": ctx.tok("invert_fg"), "anchor": "mm"})


def _it_line(cv, it, ctx, ox, oy):
    pts = [(ox + _L(p[0], ctx.w), oy + _L(p[1], ctx.h)) for p in it["points"]]
    wdt = it.get("width", 3)
    col = ctx.tok(it.get("color"), "accent")
    if it.get("smooth"):
        pts = _monotone([p[0] for p in pts], [p[1] for p in pts])
    if it.get("fill_below"):
        base = max(p[1] for p in pts) if "base" not in it else oy + _L(it["base"], ctx.h)
        d_poly(cv, pts + [(pts[-1][0], base), (pts[0][0], base)], ctx.tok(it["fill_below"]))
    d_poly(cv, pts, col, closed=False, width=wdt)


def _it_toggle(cv, it, ctx, ox, oy):
    x, y, _, _ = _geo(it, ctx, ox, oy)
    w, h = _L(it.get("w", 44), ctx.w), _L(it.get("h", 24), ctx.h)
    box = (x, y, x + w, y + h)
    if _sub(it, "track", _grow(box, 1), "track", base=True):
        d_rrect(cv, box, h / 2, ctx.tok(it.get("on_fill"), "#34c759") if it.get("on") else ctx.tok(it.get("off_fill"), "#3a3d4a" if ctx.dark else "#E3E3E8"))
    kx = box[2] - h + 2 if it.get("on") else box[0] + 2
    kb = (kx, box[1] + 2, kx + h - 4, box[3] - 2)
    if _sub(it, "knob", _grow(kb, h * 0.25 * 1.5 + h * 0.06 + 3), "knob"):
        if it.get("knob_shadow", True):
            d_shadow(cv, kb, (h - 4) / 2, {"y": h * 0.06, "blur": h * 0.25, "color": "#00000040"}, ellipse=True)
        d_ellipse(cv, kb, it.get("knob", "#ffffff"))


def _it_progress(cv, it, ctx, ox, oy):
    x, y, w, _ = _geo(it, ctx, ox, oy)
    h = _L(it.get("h", 8), ctx.h)
    box = (x, y, x + w, y + h)
    if _sub(it, "track", _grow(box, 1), "track", base=True):
        d_rrect(cv, box, h / 2, ctx.tok(it.get("track"), "#ffffff1f" if ctx.dark else "track"))
    v = it.get("value", 0.5)
    if v > 0:
        fb = (box[0], box[1], box[0] + max(h, w * v), box[3])
        if _sub(it, "fill", _grow(fb, 1), "fill"):
            d_rrect(cv, fb, h / 2, ctx.tok(it.get("fill"), "accent"), fb)


def _it_image(cv, it, ctx, ox, oy):
    x, y, w, h = _geo(it, ctx, ox, oy)
    box = (x, y, x + w, y + h)
    r = it.get("r", 0)
    fx = {kk: it[kk] for kk in ("shadow", "glow", "opacity") if kk in it}

    def dr(c):
        X0, Y0 = c.px(x, y)
        ix0, iy0 = int(round(X0)), int(round(Y0))
        wp, hp = max(1, int(round(w * c.k))), max(1, int(round(h * c.k)))
        im = image_fill(it, wp, hp, c.k)
        reg, cov = shape_cov(c, box, r, grow=1)
        if reg is None:
            return
        RX0, RY0 = reg[0], reg[1]
        src = np.zeros(cov.shape + (4,), np.float32)
        arr = np.asarray(im, np.float32) / 255.0
        sx0, sy0 = max(RX0, ix0), max(RY0, iy0)
        sx1, sy1 = min(RX0 + cov.shape[1], ix0 + wp), min(RY0 + cov.shape[0], iy0 + hp)
        if sx1 > sx0 and sy1 > sy0:
            src[sy0 - RY0:sy1 - RY0, sx0 - RX0:sx1 - RX0] = arr[sy0 - iy0:sy1 - iy0, sx0 - ix0:sx1 - ix0]
        src[..., 3] *= cov
        c.over(RX0, RY0, src)
        if it.get("overlay"):
            d_rrect(c, box, r, ctx.tok(it["overlay"]))
        if it.get("border"):
            d_border(c, box, r, it["border"])
    with_fx(cv, box, fx, dr)


def image_fill(it, wp, hp, k=1.0):
    """PIL RGBA image of wp x hp px from {"src": path | "gen": {art spec}, fit, focus, dim, blur, tint, lut}."""
    if it.get("gen") is not None:
        g = dict(it["gen"]) if isinstance(it["gen"], dict) else {"kind": it["gen"]}
        im = art_image(g, wp, hp, k)
    elif it.get("src"):
        im = Image.open(it["src"]).convert("RGBA")
        fit = it.get("fit", "cover")
        if fit == "cover":
            im = ImageOps.fit(im, (wp, hp), Image.LANCZOS, centering=tuple(it.get("focus", [0.5, 0.5])))
        elif fit == "contain":
            im2 = Image.new("RGBA", (wp, hp), rgba(it.get("bg", "#00000000")))
            c = im.copy(); c.thumbnail((wp, hp), Image.LANCZOS)
            im2.alpha_composite(c, ((wp - c.width) // 2, (hp - c.height) // 2))
            im = im2
        else:
            im = im.resize((wp, hp), Image.LANCZOS)
    else:
        im = Image.new("RGBA", (wp, hp), rgba(it.get("bg", "#808080")))
    if it.get("blur"):
        rad = it["blur"] * k
        padn = int(rad * 3) + 1
        arr = np.asarray(im.convert("RGBA"))
        ext = np.pad(arr, ((padn, padn), (padn, padn), (0, 0)), mode="edge")
        im = Image.fromarray(ext).filter(ImageFilter.GaussianBlur(float(rad))).crop((padn, padn, padn + wp, padn + hp))
    if it.get("dim"):
        a = np.asarray(im).astype(np.float32)
        a[..., :3] *= (1 - it["dim"])
        im = Image.fromarray(a.astype(np.uint8), "RGBA")
    if it.get("tint"):
        t = rgba(it["tint"])
        a = np.asarray(im).astype(np.float32)
        ta = t[3] / 255.0
        a[..., :3] = a[..., :3] * (1 - ta) + np.array(t[:3], np.float32) * ta
        im = Image.fromarray(a.astype(np.uint8), "RGBA")
    if it.get("lut"):  # grade like the AstraCut LUT: "look" name | look dict | [look, strength]
        lk, st = (it["lut"], 1.0) if not isinstance(it["lut"], (list, tuple)) else (it["lut"][0], float(it["lut"][1]))
        look = dict(LUT_LOOKS[lk] if isinstance(lk, str) else lk)
        a = np.asarray(im).astype(np.float32)
        rgb = a[..., :3] / 255.0
        a[..., :3] = (rgb + (lut_apply(rgb, look) - rgb) * st) * 255.0
        im = Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8), "RGBA")
    return im


def _it_icon(cv, it, ctx, ox, oy):
    x, y, _, _ = _geo(it, ctx, ox, oy)
    s = _L(it.get("size", 24), ctx.h)
    bg = it.get("bg")
    if bg:
        bg = {"fill": bg} if not isinstance(bg, dict) else bg
        p = _L(bg.get("pad", s * 0.4), s)
        box = (x - p, y - p, x + s + p, y + s + p)
        d_rrect(cv, box, bg.get("r", (s + 2 * p) * 0.3), ctx.tok(bg.get("fill"), "chip"))
    d_icon(cv, it["name"], x, y, s, ctx.tok(it.get("color", it.get("fill")), "fg"), it.get("stroke", 2.0), it.get("solid", False))


def _it_app_icon(cv, it, ctx, ox, oy):
    x, y, _, _ = _geo(it, ctx, ox, oy)
    s = _L(it.get("size", 64), ctx.h)
    im = app_icon_image(s * cv.k, it.get("glyph", "chat"), it.get("palette"), it.get("style", "glossy"), it.get("text"))
    box = (x, y, x + s, y + s)
    fx = {"shadow": it.get("shadow", [{"y": s * 0.05, "blur": s * 0.16, "color": "#00000047"}])}

    def dr(c):
        px, py = c.px(x, y)
        c.put_image(im, int(round(px)), int(round(py)))
    with_fx(cv, box, fx, dr)


def _it_area_chart(cv, it, ctx, ox, oy):
    x, y, w, h = _geo(it, ctx, ox, oy)
    vals = list(it["values"]); n = len(vals)
    xl, yl = it.get("labels"), it.get("y_labels")
    ls = it.get("label_size", max(10, h * 0.055))
    left = ls * 3.2 if yl else 0
    bottom = ls * 2.0 if xl else 0
    top = it.get("top_pad", ls * 0.6 if (yl or xl) else 0)
    px0, py0, pw, ph = x + left, y + top, w - left, h - bottom - top
    span_ = (max(vals) - min(vals)) or 1.0
    lo, hi = it.get("range", [min(vals) - span_ * 0.18, max(vals) + span_ * 0.12])
    if hi == lo:
        hi = lo + 1
    pts = [(px0 + pw * i / max(1, n - 1), py0 + ph * (1 - (v - lo) / (hi - lo))) for i, v in enumerate(vals)]
    ngrid = it.get("grid", 4)
    for g in range(ngrid + 1 if ngrid else 0):
        gy = py0 + ph * g / ngrid
        if _sub(it, "grid", (px0 - 1, gy - 2, px0 + pw + 1, gy + 2), "grid"):
            _it_divider(cv, {"x": 0, "y": 0, "w": pw, "dash": it.get("grid_dash", [4, 6]), "color": it.get("grid_color", "line")}, ctx, px0, gy)
        if yl:
            v = hi - (hi - lo) * g / ngrid
            lab = yl[g] if isinstance(yl, list) else it.get("y_format", "{:.0f}").format(v)
            lsp = {"text": lab, "size": ls, "fill": ctx.tok("fg3"), "anchor": "lm"}
            if _sub(it, "labels", lambda: _grow(measure_text(cv.k, x, gy, lsp), ls * 0.3), "label"):
                draw_text(cv, x, gy, lsp)
    if xl:
        for i, lab in enumerate(xl):
            xx = px0 + pw * i / max(1, len(xl) - 1)
            lsp = {"text": str(lab), "size": ls, "fill": ctx.tok("fg3"), "anchor": "ld" if i == 0 else ("rd" if i == len(xl) - 1 else "md")}
            if _sub(it, "labels", lambda: _grow(measure_text(cv.k, xx, y + h, lsp), ls * 0.3), "label"):
                draw_text(cv, xx, y + h, lsp)
    curve = _monotone([p[0] for p in pts], [p[1] for p in pts]) if it.get("smooth", True) else pts
    lpaint = ctx.tok(it.get("color"), "accent-grad")
    lw = it.get("width", max(2.0, h * 0.012))
    fill = it.get("fill", True)
    pbox = (px0, py0, px0 + pw, py0 + ph)
    cbox = (min(p[0] for p in curve), min(p[1] for p in curve), max(p[0] for p in curve), max(p[1] for p in curve))
    if fill and _sub(it, "area", (px0 - 4, cbox[1] - 4, px0 + pw + 4, py0 + ph + 4), "area"):
        poly = curve + [(curve[-1][0], py0 + ph), (curve[0][0], py0 + ph)]
        fa = it.get("fill_alpha", 0.42)

        def fn(d, tf, sc):
            d.polygon([tf(*p) for p in poly], fill=255)
        reg, cov = _ss_mask(cv, (px0 - 2, py0 - 2, px0 + pw + 2, py0 + ph + 2), fn)
        if reg is not None:
            ytop = min(p[1] for p in pts)
            _, Y0g = cv.px(0, ytop)
            _, Y1g = cv.px(0, py0 + ph)
            ramp = np.clip(1 - (reg[3] - Y0g) / max(1.0, Y1g - Y0g), 0, 1) ** 1.3 * fa
            _fill(cv, reg, cov * ramp, lpaint if fill is True else ctx.tok(fill), pbox)
    if it.get("glow_line", True):
        if _sub(it, "line", _grow(cbox, lw * 10 + 8), "line"):
            with_fx(cv, (px0 - lw, py0 - lw, px0 + pw + lw, py0 + ph + lw), {"glow": {"color": alpha(_first_colour(lpaint), 0.5), "blur": lw * 6}},
                    lambda c: d_poly(c, curve, lpaint, closed=False, width=lw, pbox=pbox))
    elif _sub(it, "line", _grow(cbox, lw + 4), "line"):
        d_poly(cv, curve, lpaint, closed=False, width=lw, pbox=pbox)
    dots = it.get("dots", "last")
    idx = list(range(n)) if dots == "all" else ([n - 1] if dots == "last" else list(dots or []))
    tip = it.get("tooltip")
    if tip:
        ti = tip.get("i", n - 1)
        gx, gy = pts[ti]
        if _sub(it, "guide", (gx - 2, gy - 2, gx + 2, py0 + ph + 2), "grid"):
            _it_divider(cv, {"x": 0, "y": 0, "h": py0 + ph - gy, "dash": [4, 5], "color": ctx.tok("fg3")}, ctx, gx, gy)
        if ti not in idx:
            idx = idx + [ti]
    dr_ = it.get("dot_r", lw * 2.1)
    end_c = _first_colour(lpaint) if not isinstance(lpaint, dict) else rgba(lpaint.get("linear", lpaint.get("radial", ["#fff"]))[-1])
    for i in idx:
        cx, cy = pts[i]
        cc = end_c if i == n - 1 else _first_colour(lpaint)
        if _sub(it, f"dot{i}", _blob_box(cx, cy, dr_ * 1.6, dr_ * 1.6, dr_ * 1.4), "dot", round(i / max(1, n - 1), 4), text=str(vals[i])):
            d_glow_blob(cv, cx, cy, dr_ * 1.6, dr_ * 1.6, alpha(cc, 0.45), dr_ * 1.4)
            d_ellipse(cv, (cx - dr_, cy - dr_, cx + dr_, cy + dr_), ctx.tok(it.get("dot_fill"), "#ffffff"))
            d_border(cv, (cx - dr_, cy - dr_, cx + dr_, cy + dr_), dr_, [cc, max(1.5, dr_ * 0.45)])
    if tip:
        ti = tip.get("i", n - 1)
        gx, gy = pts[ti]
        ttxt, tsz = tip.get("text", str(vals[ti])), tip.get("size", max(11, h * 0.06))
        if _sub(it, "tooltip", lambda: _tooltip_box(cv, gx, gy - dr_ * 2.2, ttxt, ctx, tsz), "tooltip", round(ti / max(1, n - 1), 4), text=ttxt):
            _tooltip(cv, gx, gy - dr_ * 2.2, ttxt, ctx, size=tsz)


def _it_sparkline(cv, it, ctx, ox, oy):
    x, y, w, h = _geo(it, ctx, ox, oy)
    sub = dict(it, t="area_chart", x=0, y=0, w=w, h=h, grid=0, labels=None, y_labels=None,
               width=it.get("width", max(1.5, h * 0.06)), dots="last" if it.get("dot_last", True) else [],
               fill=it.get("fill", True), glow_line=it.get("glow_line", False), dot_r=it.get("dot_r", max(2.5, h * 0.085)))
    _it_area_chart(cv, sub, ctx.sub(w, h), x, y)


def _it_donut(cv, it, ctx, ox, oy):
    x, y, _, _ = _geo(it, ctx, ox, oy)
    d = _L(it.get("d", 160), ctx.w)
    wdt = _L(it.get("width", d * 0.11), d)
    R = d / 2 - wdt / 2
    cx, cy = x + d / 2, y + d / 2
    start = it.get("start", -90)
    ring = (cx - R - wdt - 1, cy - R - wdt - 1, cx + R + wdt + 1, cy + R + wdt + 1)
    if _sub(it, "track", ring, "track", base=True):
        d_arc(cv, cx, cy, R, wdt, 0, 360, ctx.tok(it.get("track"), "track"))
    segs = it.get("segments")
    if segs:
        gap = it.get("gap", 6)
        tot = sum(s["v"] for s in segs) if it.get("normalize", True) else 1.0
        a = start
        cols = ["accent", "accent2", "good", "warn", "bad"]
        for i, s in enumerate(segs):
            sw = 360 * s["v"] / tot
            if _sub(it, f"seg{i}", ring, "fill", round(i / max(1, len(segs) - 1), 4)):
                d_arc(cv, cx, cy, R, wdt, a + gap / 2, a + sw - gap / 2, ctx.tok(s.get("fill", s.get("color")), cols[i % 5]), cap=it.get("cap", "round"))
            a += sw
    else:
        v = max(0.0, min(1.0, it.get("value", 0.68)))
        fill = it.get("fill")
        if fill is None:  # conic ramp starting half a stroke width before the start cap (no wrap colour on the cap)
            cap = math.degrees(wdt / 2 / max(R, 1e-3))
            fill = {"conic": [ctx.T["accent"], ctx.T["accent2"]], "angle": start - cap, "stops": [0, min(1.0, max(0.05, v + cap / 360))]}
        a1 = math.radians(start + 360 * v)
        gb = _blob_box(cx + R * math.cos(a1), cy + R * math.sin(a1), wdt * 0.8, wdt * 0.8, wdt * 0.8) if it.get("glow", True) and v > 0 else None
        if v > 0 and _sub(it, "fill", _union(ring, gb), "fill"):
            if it.get("glow", True):
                fc = ctx.tok(fill)
                gcol = fc if not isinstance(fc, dict) else next((fc[kk][-1] for kk in ("conic", "linear", "radial") if kk in fc), ctx.T["accent2"])
                gcol = gcol[1] if isinstance(gcol, (list, tuple)) and len(gcol) == 2 and isinstance(gcol[0], (int, float)) and not isinstance(gcol[1], (int, float)) else gcol
                d_glow_blob(cv, cx + R * math.cos(a1), cy + R * math.sin(a1), wdt * 0.8, wdt * 0.8, alpha(gcol, 0.5), wdt * 0.8)
            d_arc(cv, cx, cy, R, wdt, start, start + 360 * v, ctx.tok(fill), cap=it.get("cap", "round"))
    default_lab = None if it["t"] == "progress_ring" else f"{round(it.get('value', 0.68) * 100)}%"
    lab = it.get("label", default_lab)
    if lab:
        lsp = {"text": lab, "size": it.get("label_size", d * 0.2), "font": "Inter SemiBold", "fill": ctx.tok(it.get("label_color"), "fg"),
               "anchor": "mm", "tracking": -1}
        ly = cy - (d * 0.05 if it.get("sub") else 0)
        if _sub(it, "label", lambda: _grow(measure_text(cv.k, cx, ly, lsp), lsp["size"] * 0.2), "value", text=str(lab)):
            draw_text(cv, cx, ly, lsp)
    if it.get("sub"):
        ssp = {"text": it["sub"], "size": it.get("sub_size", d * 0.075), "fill": ctx.tok("fg2"), "anchor": "mm"}
        if _sub(it, "sub", lambda: _grow(measure_text(cv.k, cx, cy + d * 0.12, ssp), ssp["size"] * 0.3), "label", text=str(it["sub"])):
            draw_text(cv, cx, cy + d * 0.12, ssp)


def _badge(cv, x, y, text, ctx, h=26, color="accent", fill=None, text_color=None, dot=False, icon=None, solid=False,
           anchor="la", size=None, draw=True):
    c = ctx.tok(color)
    cc = _first_colour(c)
    size = size or h * 0.48
    f = font("Inter SemiBold", size * cv.k)
    tw = f.getlength(text) / cv.k
    padx = h * 0.42
    extra = (h * 0.28 + h * 0.22) if dot else 0
    extra += (size * 1.05 + h * 0.15) if icon else 0
    bw = tw + 2 * padx + extra
    x0 = x - {"l": 0, "m": bw / 2, "r": bw}[anchor[0]]
    y0 = y - {"a": 0, "t": 0, "m": h / 2, "s": h, "b": h, "d": h}[anchor[1] if len(anchor) > 1 else "a"]
    box = (x0, y0, x0 + bw, y0 + h)
    if not draw:  # geometry only (EXPLODE)
        return box
    bgc = ctx.tok(fill) if fill is not None else (c if solid else alpha(cc, 0.16))
    d_rrect(cv, box, h / 2, bgc)
    tx = x0 + padx
    tcol = ctx.tok(text_color) if text_color else ("#ffffff" if solid else cc)
    if dot:
        dd = h * 0.28
        d_ellipse(cv, (tx, y0 + h / 2 - dd / 2, tx + dd, y0 + h / 2 + dd / 2), tcol)
        tx += dd + h * 0.22
    if icon:
        s = size * 1.05
        d_icon(cv, icon, tx, y0 + h / 2 - s / 2, s, tcol, 2.6)
        tx += s + h * 0.15
    draw_text(cv, tx, y0 + h / 2, {"text": text, "size": size, "font": "Inter SemiBold", "fill": tcol, "anchor": "lm"})
    return box


def _it_badge(cv, it, ctx, ox, oy):
    x, y, _, _ = _geo(it, ctx, ox, oy)
    return _badge(cv, x, y, it.get("text", "New"), ctx, _L(it.get("h", 26), ctx.h), it.get("color", "accent"), it.get("fill"),
                  it.get("text_color"), it.get("dot", False), it.get("icon"), it.get("solid", False), it.get("anchor", "la"), it.get("size"))


def _it_kpi(cv, it, ctx, ox, oy):
    x, y, w, h = _geo(it, ctx, ox, oy)
    w = w or 320; h = h or 180
    box = (x, y, x + w, y + h)
    r = it.get("r", min(24, h * 0.14))
    fill = it.get("fill", "surface2")
    if fill not in (None, "none") and _sub(it, "tile", _grow(box, 2), "frame", base=True):
        d_rrect(cv, box, r, ctx.tok(fill))
        d_border(cv, box, r, it.get("border", [ctx.tok("line"), 1]))
        if ctx.dark and it.get("sheen", True):
            _sheen(cv, box, r, {"stops": ["#FFFFFF0A", "#FFFFFF00"], "h": 0.6, "line": "#FFFFFF14"}, ctx)
    pad = min(w, h) * 0.13
    icon = it.get("icon")
    lab = it.get("label", "")
    if icon:
        dI = h * 0.2
        ib = (x + pad, y + pad, x + pad + dI, y + pad + dI)
        ic = ctx.tok(it.get("icon_color"), "accent")
        if _sub(it, "icon", _grow(ib, 2), "icon"):
            d_rrect(cv, ib, dI * 0.3, alpha(_first_colour(ic), 0.18))
            d_icon(cv, icon, ib[0] + dI * 0.22, ib[1] + dI * 0.22, dI * 0.56, ic, 2.2)
        lsp = {"text": lab, "size": h * 0.08, "fill": ctx.tok("fg2"), "anchor": "lm"}
        lx, ly = ib[2] + h * 0.06, ib[1] + dI / 2
    else:
        lsp = {"text": lab, "size": h * 0.08, "fill": ctx.tok("fg2"), "anchor": "la"}
        lx, ly = x + pad, y + pad
    if _sub(it, "label", lambda: _grow(measure_text(cv.k, lx, ly, lsp), h * 0.03), "label", text=str(lab)):
        draw_text(cv, lx, ly, lsp)
    if it.get("menu"):
        s = h * 0.11
        if _sub(it, "menu", (x + w - pad - s - 2, y + pad - 2, x + w - pad + 2, y + pad + s + 2), "icon"):
            d_icon(cv, "more", x + w - pad - s, y + pad, s, ctx.tok("fg3"))
    wide = w / h >= 2.1
    sp = it.get("spark")
    vb = y + h * (0.64 if (sp and not wide) else 0.72)
    vsize = it.get("value_size", h * 0.21)
    vsp = {"text": str(it.get("value", "")), "size": vsize, "font": "Inter SemiBold", "fill": ctx.tok(it.get("value_color"), "fg"),
           "anchor": "ls", "tracking": -1.5}
    if _sub(it, "value", lambda: _grow(measure_text(cv.k, x + pad, vb, vsp), vsize * 0.15), "value", text=vsp["text"]):
        vbox = draw_text(cv, x + pad, vb, vsp)
    else:
        vbox = measure_text(cv.k, x + pad, vb, vsp)
    dl = it.get("delta")
    right = vbox[2]
    if dl:
        up = it.get("up", not str(dl).strip().startswith(("-", "−")))
        bh = h * 0.13
        bargs = (vbox[2] + h * 0.06, vb - vsize * 0.727 / 2, str(dl), ctx, bh, "good" if up else "bad")
        bkw = dict(icon="arrow_up_right" if up else "arrow_down_right", anchor="lm", size=bh * 0.5)
        if _sub(it, "delta", lambda: _grow(_badge(cv, *bargs, draw=False, **bkw), 2), "badge", text=str(dl)):
            bb = _badge(cv, *bargs, **bkw)
        else:
            bb = _badge(cv, *bargs, draw=False, **bkw)
        right = bb[2]
    if it.get("sub") and not (sp and not wide):
        ssp = {"text": it["sub"], "size": h * 0.068, "fill": ctx.tok("fg3"), "anchor": "ls"}
        if _sub(it, "sub", lambda: _grow(measure_text(cv.k, x + pad, y + h - pad * 0.9, ssp), h * 0.03), "label", text=str(it["sub"])):
            draw_text(cv, x + pad, y + h - pad * 0.9, ssp)
    if sp:
        if wide:
            sx = max(x + w * 0.56, right + h * 0.12)
            sy, sw, sh = y + h * 0.38, x + w - pad - sx, h * 0.62 - pad
        else:
            sx, sy, sw, sh = x + pad, y + h * 0.73, w - 2 * pad, h * 0.27 - pad * 0.7
        lw_ = max(1.5, sh * 0.06)
        if _sub(it, "spark", _grow((sx, sy, sx + sw, sy + sh), max(2.5, sh * 0.085) * 6 + lw_ + 4), "line"):
            _it_sparkline(cv, {"t": "sparkline", "x": 0, "y": 0, "w": sw, "h": sh, "values": sp,
                               "color": it.get("spark_color", "accent-grad")}, ctx.sub(sw, sh), sx, sy)


def _it_checkbox(cv, it, ctx, ox, oy):
    x, y, _, _ = _geo(it, ctx, ox, oy)
    s = _L(it.get("size", 24), ctx.h)
    on = it.get("state", "off") in ("on", True, 1, "checked") or it.get("checked", False)
    r = it.get("r", s * (0.5 if it.get("shape") == "circle" else 0.3))
    box = (x, y, x + s, y + s)
    if on:
        if _sub(it, "box", _union(_grow(box, 2), _blob_box(x + s / 2, y + s / 2, s * 0.5, s * 0.5, s * 0.35) if it.get("glow", True) else None), "icon"):
            if it.get("glow", True):
                d_glow_blob(cv, x + s / 2, y + s / 2, s * 0.5, s * 0.5, alpha(ctx.T["accent"], 0.45), s * 0.35)
            d_rrect(cv, box, r, ctx.tok(it.get("fill"), "accent-grad"))
        if _sub(it, "check", _grow(box, 2), "check"):
            d_poly(cv, [(x + s * 0.27, y + s * 0.52), (x + s * 0.43, y + s * 0.68), (x + s * 0.74, y + s * 0.34)], it.get("check_color", "#ffffff"),
                   closed=False, width=s * 0.115)
    elif _sub(it, "box", _grow(box, 2), "icon"):
        if it.get("off_fill"):
            d_rrect(cv, box, r, ctx.tok(it["off_fill"]))
        d_border(cv, box, r, [ctx.tok(it.get("track"), "fg3"), max(1.5, s * 0.085)])
    lab = it.get("label")
    if lab:
        ts = it.get("label_size", s * 0.72)
        done = it.get("done", "strike")
        lc = ctx.tok(it.get("label_color"), "fg")
        if on and done in ("strike", "dim"):
            lc = ctx.tok("fg3")
        lsp = {"text": lab, "size": ts, "font": it.get("font", "Inter Medium"), "fill": lc, "anchor": "lm"}
        lx = x + s + s * 0.6
        mode = _split_mode(it, "label", str(lab), ts) if it.get("_only") is not None else None
        if mode:
            tb = _draw_text_split(cv, lx, y + s / 2, lsp, it, "label.", mode)
        elif _sub(it, "label", lambda: _grow(measure_text(cv.k, lx, y + s / 2, lsp), ts * 0.15), "text", text=str(lab)):
            tb = draw_text(cv, lx, y + s / 2, lsp)
        else:
            tb = measure_text(cv.k, lx, y + s / 2, lsp)
        if on and done == "strike":
            sy = y + s / 2 + ts * 0.02
            sb = (tb[0] - 2, sy - max(0.9, ts * 0.045), tb[2] + 2, sy + max(0.9, ts * 0.045))
            if _sub(it, "strike", _grow(sb, 2), "line"):
                d_rrect(cv, sb, 1, ctx.tok("fg3"))


def _it_avatar_stack(cv, it, ctx, ox, oy):
    x, y, _, _ = _geo(it, ctx, ox, oy)
    d = _L(it.get("d", 40), ctx.h)
    seeds = it.get("seeds") or list(range(it.get("seed", 1), it.get("seed", 1) + it.get("n", 4)))
    ov = it.get("overlap", 0.32)
    step = d * (1 - ov)
    rw = it.get("ring_w", d * 0.08)
    ring = ctx.tok(it.get("ring"), ctx.surface)
    more = it.get("more")
    nn = len(seeds) + (1 if more else 0)
    for i, sd in enumerate(seeds):  # later avatars overlap earlier ones; the "+N" bubble sits on top

        ax = x + i * step
        if not _sub(it, f"av{i}", (ax - rw - 1, y - rw - 1, ax + d + rw + 1, y + d + rw + 1), "avatar", round(i / max(1, nn - 1), 4)):
            continue
        d_ellipse(cv, (ax - rw, y - rw, ax + d + rw, y + d + rw), ring)
        if it.get("art", True):
            im = avatar_art_image(d * cv.k, sd)
            px, py = cv.px(ax, y)
            cv.put_image(im, int(round(px)), int(round(py)))
        else:
            _it_circle(cv, {"t": "avatar", "x": 0, "y": 0, "d": d, "fill": PASTELS[sd % len(PASTELS)], "text": "ABCDEFGHJKLMNPRS"[sd % 16]}, ctx, ax, y)
    if more:
        mx = x + len(seeds) * step
        mt = more if isinstance(more, str) else f"+{more}"
        if _sub(it, "more", (mx - rw - 1, y - rw - 1, mx + d + rw + 1, y + d + rw + 1), "avatar", 1.0, text=mt):
            d_ellipse(cv, (mx - rw, y - rw, mx + d + rw, y + d + rw), ring)
            d_ellipse(cv, (mx, y, mx + d, y + d), ctx.tok(it.get("more_fill"), "#2A2A3A" if ctx.dark else "#EEEEF3"))
            draw_text(cv, mx + d / 2, y + d / 2, {"text": mt, "size": d * 0.36, "font": "Inter SemiBold", "fill": ctx.tok("fg2"), "anchor": "mm"})
    return x + (len(seeds) + (1 if more else 0)) * step + d * ov


def _it_divider(cv, it, ctx, ox, oy):
    x, y, _, _ = _geo(it, ctx, ox, oy)
    col = ctx.tok(it.get("color"), "line")
    wdt = it.get("width", 1)
    if it.get("h") is not None:
        hh = _L(it["h"], ctx.h)
        box = (x - wdt / 2, y, x + wdt / 2, y + hh)
        L, vert = hh, True
    else:
        ww = _L(it.get("w", "100%"), ctx.w)
        box = (x, y - wdt / 2, x + ww, y + wdt / 2)
        L, vert = ww, False
    dash = it.get("dash")
    if not dash:
        d_rrect(cv, box, 0, col)
        return
    on, off = dash
    p = 0.0
    while p < L:
        e = min(L, p + on)
        b = (x - wdt / 2, y + p, x + wdt / 2, y + e) if vert else (x + p, y - wdt / 2, x + e, y + wdt / 2)
        d_rrect(cv, b, wdt / 2, col)
        p += on + off


def _it_table(cv, it, ctx, ox, oy):
    x, y, w, _ = _geo(it, ctx, ox, oy)
    cols = [{"title": c} if isinstance(c, str) else dict(c) for c in it.get("columns", [])]
    n = len(cols) or (len(it["rows"][0]) if it.get("rows") else 1)
    if not cols:
        cols = [{"title": ""} for _ in range(n)]
    fr = [c.get("w", 1.0 / n) for c in cols]
    tot = sum(f for f in fr if f <= 1) or 1
    fixed = sum(f for f in fr if f > 1)
    widths = [(f / tot * (w - fixed) if f <= 1 else f) for f in fr]
    rh = _L(it.get("row_h", 56), ctx.h)
    ts = it.get("size", rh * 0.27)
    hh = it.get("header_h", rh * 0.72) if it.get("header", True) else 0
    padx = it.get("pad", rh * 0.3)
    xs = [x]
    for wd in widths[:-1]:
        xs.append(xs[-1] + wd)
    caps = it.get("caps", True)
    rowlevel = it.get("_rowlevel")

    def rn(ri, tail):
        return f"row{ri}" if rowlevel else f"row{ri}.{tail}"
    if hh and _sub(it, "head", (x - 2, y - 2, x + w + 2, y + hh + 2), "label"):
        for c, cx, cw in zip(cols, xs, widths):
            al = c.get("align", "left")
            tx = cx + padx if al == "left" else (cx + cw - padx if al == "right" else cx + cw / 2)
            draw_text(cv, tx, y + hh / 2, {"text": c.get("title", "").upper() if caps else c.get("title", ""),
                                           "size": ts * 0.76, "font": "Inter SemiBold", "fill": ctx.tok("fg3"), "tracking": 5 if caps else 0,
                                           "anchor": {"left": "lm", "right": "rm", "center": "mm"}[al]})
        _it_divider(cv, {"x": 0, "y": 0, "w": w}, ctx, x, y + hh)
    rows = it.get("rows", [])
    nr = len(rows)
    for ri, row in enumerate(rows):
        ry = y + hh + ri * rh
        rbox = (x - 2, ry - 2, x + w + 2, ry + rh + 2)
        yf = round(ri / max(1, nr - 1), 4)
        if it.get("highlight") == ri:
            if _sub(it, rn(ri, "bg"), rbox, "row", yf=yf):
                d_rrect(cv, (x, ry + 3, x + w, ry + rh - 3), rh * 0.22, alpha(ctx.T["accent"], 0.13))
        elif it.get("zebra") and ri % 2 == 1:
            if _sub(it, rn(ri, "bg"), rbox, "row", yf=yf):
                d_rrect(cv, (x, ry + 2, x + w, ry + rh - 2), rh * 0.2, ctx.tok(it["zebra"] if isinstance(it["zebra"], str) else "chip"))
        for ci, cell in enumerate(row):
            c = cols[ci] if ci < len(cols) else {}
            gate = None
            if it.get("_only") is not None:
                def gate(nm, kd, cb=(xs[ci] - rh * 0.3, ry - 2, xs[ci] + widths[ci] + rh * 0.3, ry + rh + 2), ri=ri, ci=ci, tx=None):
                    return _sub(it, rn(ri, f"c{ci}" + (f".{nm}" if nm else "")), cb, "row" if rowlevel else kd, text=tx, yf=yf)
            _cell(cv, cell, c, xs[ci], ry, widths[ci], rh, ts, padx, ctx, first=(ci == 0), gate=gate)
        if it.get("divider", True) and ri < len(rows) - 1 and it.get("highlight") not in (ri, ri + 1) and not it.get("zebra"):
            if _sub(it, rn(ri, "rule"), (x - 1, ry + rh - 2, x + w + 1, ry + rh + 2), "grid", yf=yf):
                _it_divider(cv, {"x": 0, "y": 0, "w": w}, ctx, x, ry + rh)


def _cell(cv, cell, col, x, y, w, h, ts, padx, ctx, first=False, gate=None):
    """Table cell. gate(name, kind) -> bool is the EXPLODE hook: media ("avatar" "app" "thumb" "icon" "dot" "check")
    are their own sub-parts, the content (text / badge / progress / spark) is name ""."""
    al = col.get("align", "left")
    cy = y + h / 2
    if not isinstance(cell, dict):
        cell = {"text": str(cell)}
    g = gate or (lambda nm, kd: True)
    tcol = ctx.tok(cell.get("color"), "fg" if first or col.get("strong") else "fg2")
    tx = x + padx
    if "avatar" in cell:
        d = h * 0.52
        if g("avatar", "avatar"):
            im = avatar_art_image(d * cv.k, cell["avatar"])
            px, py = cv.px(tx, cy - d / 2)
            cv.put_image(im, int(round(px)), int(round(py)))
        tx += d + h * 0.2
    if "app" in cell:
        s = h * 0.56
        if g("app", "icon"):
            im = app_icon_image(s * cv.k, cell["app"], cell.get("palette"))
            px, py = cv.px(tx, cy - s / 2)
            cv.put_image(im, int(round(px)), int(round(py)))
        tx += s + h * 0.2
    if "thumb" in cell:
        tw_, th_ = h * 0.9, h * 0.6
        if g("thumb", "image"):
            _it_image(cv, {"t": "image", "x": 0, "y": 0, "w": tw_, "h": th_, "r": h * 0.1, "gen": cell["thumb"]}, ctx, tx, cy - th_ / 2)
        tx += tw_ + h * 0.2
    if "icon" in cell:
        s = ts * 1.2
        if g("icon", "icon"):
            d_icon(cv, cell["icon"], tx, cy - s / 2, s, ctx.tok(cell.get("icon_color"), "fg2"))
        tx += s + h * 0.15
    if "dot" in cell:
        dd = ts * 0.55
        if g("dot", "dot"):
            d_ellipse(cv, (tx, cy - dd / 2, tx + dd, cy + dd / 2), ctx.tok(cell["dot"]))
        tx += dd + ts * 0.5
    if "badge" in cell:
        if g("", "badge"):
            bx = tx if al == "left" else (x + w - padx if al == "right" else x + w / 2)
            _badge(cv, bx, cy, cell["badge"], ctx, h=ts * 1.75, color=cell.get("color", "accent"), dot=cell.get("bdot", True),
                   anchor={"left": "lm", "right": "rm", "center": "mm"}[al], size=ts * 0.82)
        return
    if "progress" in cell:
        if g("", "fill"):
            bw = (w - 2 * padx) * 0.6
            ph = max(4, ts * 0.38)
            _it_progress(cv, {"t": "progress", "x": 0, "y": 0, "w": bw, "h": ph, "value": cell["progress"],
                              "fill": ctx.tok(cell.get("fill"), "accent-grad"), "track": ctx.tok("track")}, ctx, tx, cy - ph / 2)
            draw_text(cv, tx + bw + ts * 0.6, cy, {"text": cell.get("text", f"{round(cell['progress'] * 100)}%"), "size": ts * 0.9, "fill": ctx.tok("fg2"), "anchor": "lm"})
        return
    if "check" in cell:
        if g("check", "check"):
            _it_checkbox(cv, {"t": "checkbox", "x": 0, "y": 0, "size": ts * 1.25, "state": "on" if cell["check"] else "off", "glow": False}, ctx, tx, cy - ts * 0.625)
        tx += ts * 1.25 + ts * 0.7
    if "spark" in cell:
        if g("", "line"):
            sw, sh = (w - 2 * padx) * 0.8, h * 0.42
            _it_sparkline(cv, {"t": "sparkline", "x": 0, "y": 0, "w": sw, "h": sh, "values": cell["spark"], "color": ctx.tok(cell.get("color"), "accent-grad")},
                          ctx.sub(sw, sh), tx, cy - sh / 2)
        return
    if "text" in cell:
        if not g("", "value" if _numeric(cell["text"]) else ("text" if first else "label")):
            return
        anchor = {"left": "lm", "right": "rm", "center": "mm"}[al]
        ax = tx if al == "left" else (x + w - padx if al == "right" else x + w / 2)
        draw_text(cv, ax, cy - (ts * 0.55 if cell.get("sub") else 0), {"text": cell["text"], "size": cell.get("size", ts),
                                                                       "font": font_name(cell, "Inter SemiBold" if first else "Inter Medium"),
                                                                       "fill": tcol, "anchor": anchor, "max_w": max(10, w - padx - (tx - x))})
        if cell.get("sub"):
            draw_text(cv, ax, cy + ts * 0.7, {"text": cell["sub"], "size": ts * 0.8, "fill": ctx.tok("fg3"), "anchor": anchor,
                                              "max_w": max(10, w - padx - (tx - x))})


TAG_COLORS = {"Design": "#F472B6", "Dev": "#60A5FA", "Research": "#34D399", "Bug": "#FB7185", "Marketing": "#FBBF24",
              "Ops": "#8A8F98", "Docs": "#0099FF", "Growth": "#F59E0B"}


def _it_kanban_col(cv, it, ctx, ox, oy):
    x, y, w, h = _geo(it, ctx, ox, oy)
    w = w or 340
    h = h or 900
    s = it.get("ui_scale", 1.0)
    dark = ctx.dark
    outer = cv
    r = it.get("r", 18 * s)
    box = (x, y, x + w, y + h)
    if it.get("fill", True) and _sub(it, "col", _grow(box, 2), "frame", base=True):
        d_rrect(cv, box, r, ctx.tok(it.get("fill") if isinstance(it.get("fill"), str) else ("#FFFFFF08" if dark else "#EFEFF4")))
    pad = 14 * s
    hy = y + 26 * s
    cards = it.get("cards", [])
    if _sub(it, "head", (x - 2, y - 2, x + w + 2, y + 52 * s), "label", text=str(it.get("title", "In progress"))):
        d_ellipse(cv, (x + pad + 4 * s, hy - 5 * s, x + pad + 14 * s, hy + 5 * s), ctx.tok(it.get("accent"), "accent"))
        tb = draw_text(cv, x + pad + 24 * s, hy, {"text": it.get("title", "In progress"), "size": 16 * s, "font": "Inter SemiBold", "fill": ctx.tok("fg"), "anchor": "lm"})
        _badge(cv, tb[2] + 10 * s, hy, str(it.get("count", len(cards))), ctx, 22 * s, "fg2", fill="chip", anchor="lm", size=12 * s)
        d_icon(cv, "plus", x + w - pad - 20 * s, hy - 10 * s, 20 * s, ctx.tok("fg3"))
    cy = y + 52 * s
    cw = w - 2 * pad
    cv = Cv(w, h, outer.k, x, y)  # cards are clipped to the column
    cp = 16 * s
    ts = 15.5 * s
    ci_ = 0
    for c in cards:
        if isinstance(c, str):
            c = {"title": c}
        fnt = font("Inter SemiBold", ts * cv.k)
        tl = wrap_text(c.get("title", ""), fnt, (cw - 2 * cp) * cv.k, 0, 2)
        img_h = (cw - 16 * s) * 0.5 if c.get("image") else 0
        ch = cp + (img_h + 12 * s - cp + 8 * s if img_h else 0) + (22 * s + 12 * s if c.get("tag") else 0) + len(tl) * ts * 1.3 + 12 * s
        ch += (16 * s if c.get("progress") is not None else 0)
        ch += 26 * s + cp * 0.9
        if cy > y + h:
            break
        cb = (x + pad, cy, x + pad + cw, cy + ch)
        card_fill = ctx.tok(it.get("card_fill"), "#1E1E2C" if dark else "#FFFFFF")
        if not _sub(it, f"card{ci_}", _grow(cb, _fx_margin({"shadow": "lift-dark" if dark else "lift"})), "row", text=str(c.get("title", ""))):
            cy += ch + 10 * s
            ci_ += 1
            continue
        ci_ += 1

        def dr(cc, cb=cb, card_fill=card_fill):
            d_rrect(cc, cb, 14 * s, card_fill)
            d_border(cc, cb, 14 * s, ["#FFFFFF12" if dark else "#0B0B100D", 1])
            if dark:
                _sheen(cc, cb, 14 * s, {"stops": ["#FFFFFF0A", "#FFFFFF00"], "h": 0.5, "line": "#FFFFFF1A"}, ctx)
        with_fx(cv, cb, {"shadow": "lift-dark" if dark else "lift"}, dr)
        yy = cy + cp
        if img_h:
            _it_image(cv, {"t": "image", "x": 0, "y": 0, "w": cw - 16 * s, "h": img_h, "r": 10 * s, "gen": c["image"]}, ctx, x + pad + 8 * s, cy + 8 * s)
            yy = cy + 8 * s + img_h + 12 * s
        if c.get("tag"):
            tc = c.get("tag_color", TAG_COLORS.get(c["tag"], ctx.T["accent"]))
            _badge(cv, x + pad + cp, yy, c["tag"], ctx, 22 * s, tc, size=11.5 * s)
            yy += 22 * s + 12 * s
        for i, ln in enumerate(tl):
            draw_text(cv, x + pad + cp, yy + i * ts * 1.3, {"text": ln, "size": ts, "font": "Inter SemiBold",
                                                            "fill": ctx.tok("fg3") if c.get("done") else ctx.tok("fg"), "anchor": "la"})
        yy += len(tl) * ts * 1.3 + 12 * s
        if c.get("progress") is not None:
            _it_progress(cv, {"t": "progress", "x": 0, "y": 0, "w": cw - 2 * cp, "h": 5 * s, "value": c["progress"],
                              "fill": ctx.tok("accent-grad"), "track": ctx.tok("track")}, ctx, x + pad + cp, yy)
            yy += 16 * s
        my = yy + 12 * s
        if c.get("avatars", 2):
            _it_avatar_stack(cv, {"t": "avatar_stack", "x": 0, "y": 0, "d": 24 * s, "n": c.get("avatars", 2),
                                  "seed": c.get("seed", sum(map(ord, c.get("title", ""))) % 40), "ring": card_fill}, ctx, x + pad + cp, my - 12 * s)
        mx = x + pad + cw - cp
        meta = []
        if c.get("comments") is not None:
            meta.append(("chat", str(c["comments"])))
        if c.get("due"):
            meta.append(("calendar", c["due"]))
        for ic, txt in reversed(meta):
            tb2 = draw_text(cv, mx, my, {"text": txt, "size": 12.5 * s, "fill": ctx.tok("fg3"), "anchor": "rm"})
            d_icon(cv, ic, tb2[0] - 19 * s, my - 8 * s, 16 * s, ctx.tok("fg3"), 2.2)
            mx = tb2[0] - 30 * s
        cy += ch + 10 * s
    reg, S = shape_cov(cv, (x, y + 40 * s, x + w, y + h), [0, 0, r, r], grow=0)
    if reg is not None:
        a = cv.a[reg[1]:reg[1] + S.shape[0], reg[0]:reg[0] + S.shape[1]].astype(np.float32)
        a[..., 3] *= S
        cv.a[...] = 0
        cv.a[reg[1]:reg[1] + S.shape[0], reg[0]:reg[0] + S.shape[1]] = a.astype(np.uint8)
    outer.over_cv(cv)


def _it_input(cv, it, ctx, ox, oy):
    x, y, w, h = _geo(it, ctx, ox, oy)
    w = w or 520; h = h or 64
    dark = ctx.dark
    r = it.get("r", h / 2 if it.get("pill", True) else h * 0.28)
    box = (x, y, x + w, y + h)
    fb = _union(_grow(box, 6), _blob_box(x + w / 2, y + h / 2, w / 2, h / 2, h * 0.25) if it.get("focus") else None)
    if _sub(it, "field", fb, "field", base=True):
        if it.get("focus"):
            d_glow_blob(cv, x + w / 2, y + h / 2, w / 2, h / 2, alpha(ctx.T["accent"], 0.22), h * 0.25)
            d_rrect(cv, (x - 4, y - 4, x + w + 4, y + h + 4), r + 4, alpha(ctx.T["accent"], 0.18))
        d_rrect(cv, box, r, ctx.tok(it.get("fill"), "#FFFFFF0D" if dark else "#FFFFFF"))
        d_border(cv, box, r, it.get("border", [ctx.T["accent"] if it.get("focus") else ctx.tok("border"), 1.5 if it.get("focus") else 1]))
    ts = it.get("size", h * 0.32)
    tx = x + h * 0.36
    if it.get("icon"):
        s = ts * 1.25
        if _sub(it, "icon", (tx - 2, y + h / 2 - s / 2 - 2, tx + s + 2, y + h / 2 + s / 2 + 2), "icon"):
            d_icon(cv, it["icon"], tx, y + h / 2 - s / 2, s, ctx.tok(it.get("icon_color"), "fg3"), 2.2)
        tx += s + ts * 0.6
    btn = it.get("button", "send")
    bd = h * 0.72
    right = x + w - (h - bd) / 2
    if btn:
        bb = (right - bd, y + (h - bd) / 2, right, y + (h + bd) / 2)
        bc = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
        if _sub(it, "button", _union(_grow(bb, 2), _blob_box(bc[0], bc[1], bd * 0.45, bd * 0.45, bd * 0.3)), "icon"):
            d_glow_blob(cv, (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2, bd * 0.45, bd * 0.45, alpha(ctx.T["accent"], 0.5), bd * 0.3)
            d_ellipse(cv, bb, ctx.tok(it.get("button_fill"), "accent-grad"))
            ic = "arrow_up" if btn in ("send", True) else btn
            s = bd * 0.5
            d_icon(cv, ic, bb[0] + (bd - s) / 2, bb[1] + (bd - s) / 2, s, "#ffffff", 2.6)
        right = bb[0] - ts * 0.6
    val = it.get("value")
    fname = font_name(it, "Inter Medium")
    maxw = right - tx
    if val:
        vsp = {"text": val, "size": ts, "font": fname, "fill": ctx.tok(it.get("color"), "fg"), "anchor": "lm", "max_w": maxw}
        mode = _split_mode(it, "text", str(val), ts) if it.get("_only") is not None else None
        if mode:
            tb = _draw_text_split(cv, tx, y + h / 2, vsp, it, "text.", mode)
        elif _sub(it, "text", lambda: _grow(measure_text(cv.k, tx, y + h / 2, vsp), ts * 0.15), "text", text=str(val)):
            tb = draw_text(cv, tx, y + h / 2, vsp)
        else:
            tb = measure_text(cv.k, tx, y + h / 2, vsp)
        cx = tb[2] + ts * 0.12
    else:
        psp = {"text": it.get("placeholder", "Ask anything\u2026"), "size": ts, "font": fname, "fill": ctx.tok("fg3"), "anchor": "lm", "max_w": maxw}
        if _sub(it, "text", lambda: _grow(measure_text(cv.k, tx, y + h / 2, psp), ts * 0.15), "label", text=psp["text"]):
            draw_text(cv, tx, y + h / 2, psp)
        cx = tx - ts * 0.08
    if it.get("caret", True):
        cw = max(2, ts * 0.085)
        cb = (cx, y + h / 2 - ts * 0.62, cx + cw, y + h / 2 + ts * 0.62)
        if _sub(it, "caret", _grow(cb, 2), "caret"):
            d_rrect(cv, cb, cw / 2, ctx.tok(it.get("caret_color"), "accent"))


def _it_toast(cv, it, ctx, ox, oy):
    x, y, w, h = _geo(it, ctx, ox, oy)
    w = w or 460; h = h or 96
    r = it.get("r", h * 0.3)
    box = (x, y, x + w, y + h)
    fill = ctx.tok(it.get("fill"), "#14141C" if ctx.dark else "#FFFFFF")
    dark = luma(_first_colour(fill)) < 0.5
    T = dict(THEMES["dark" if dark else "light"], accent=ctx.T["accent"], accent2=ctx.T["accent2"])
    tc = Ctx(w, h, T, _first_colour(fill))

    def dr(c):
        d_rrect(c, box, r, fill)
        d_border(c, box, r, it.get("border", ["#FFFFFF1A" if dark else "#0B0B1010", 1]))
        if dark:
            _sheen(c, box, r, {"stops": ["#FFFFFF10", "#FFFFFF00"], "h": 0.6, "line": "#FFFFFF2E"}, tc)
    sh = it.get("shadow", True)
    if sh is True:
        sh = "float" if not ctx.dark else "lift-dark"
    if _sub(it, "plate", _grow(box, _fx_margin({"shadow": sh} if sh else {}) + 2), "frame", base=True):
        with_fx(cv, box, {"shadow": sh} if sh else {}, dr)
    d = h * 0.5
    ib = (x + h * 0.25, y + (h - d) / 2, x + h * 0.25 + d, y + (h + d) / 2)
    ic = tc.tok(it.get("icon_fill", {"linear": ["#4ADE80", "#10B981"], "angle": 90} if it.get("icon", "check") == "check" else "accent-grad"))
    icx, icy = (ib[0] + ib[2]) / 2, (ib[1] + ib[3]) / 2
    if _sub(it, "icon", _union(_grow(ib, 2), _blob_box(icx, icy, d * 0.45, d * 0.45, d * 0.3)), "icon"):
        d_glow_blob(cv, (ib[0] + ib[2]) / 2, (ib[1] + ib[3]) / 2, d * 0.45, d * 0.45, alpha(_first_colour(ic), 0.5), d * 0.3)
        d_ellipse(cv, ib, ic)
    s = d * 0.56
    gl = it.get("icon", "check")
    if _sub(it, "check" if gl == "check" else "glyph", _grow(ib, 2), "check" if gl == "check" else "icon"):
        d_icon(cv, gl, ib[0] + (d - s) / 2, ib[1] + (d - s) / 2, s, "#ffffff", 3.0)
    tx = ib[2] + h * 0.2
    sub = it.get("sub")
    ty = y + h / 2 - (h * 0.11 if sub else 0)
    tt = it.get("title", "Task completed")
    tsp = {"text": tt, "size": it.get("size", h * 0.2), "font": "Inter SemiBold", "fill": tc.tok("fg"), "anchor": "lm", "max_w": w - (tx - x) - h * 0.9}
    mode = _split_mode(it, "title", str(tt), tsp["size"]) if it.get("_only") is not None else None
    if mode:
        _draw_text_split(cv, tx, ty, tsp, it, "title.", mode)
    elif _sub(it, "title", lambda: _grow(measure_text(cv.k, tx, ty, tsp), tsp["size"] * 0.15), "text", text=str(tt)):
        draw_text(cv, tx, ty, tsp)
    if sub:
        ssp = {"text": sub, "size": h * 0.155, "fill": tc.tok("fg2"), "anchor": "lm", "max_w": w - (tx - x) - h * 0.9}
        smode = _split_mode(it, "sub", str(sub), ssp["size"]) if it.get("_only") is not None else None
        if smode:
            _draw_text_split(cv, tx, y + h / 2 + h * 0.15, ssp, it, "sub.", smode)
        elif _sub(it, "sub", lambda: _grow(measure_text(cv.k, tx, y + h / 2 + h * 0.15, ssp), ssp["size"] * 0.15), "label", text=str(sub)):
            draw_text(cv, tx, y + h / 2 + h * 0.15, ssp)
    if it.get("time", "now"):
        msp = {"text": it.get("time", "now"), "size": h * 0.14, "fill": tc.tok("fg3"), "anchor": "rm"}
        if _sub(it, "time", lambda: _grow(measure_text(cv.k, x + w - h * 0.3, ty, msp), h * 0.03), "label", text=str(msp["text"])):
            draw_text(cv, x + w - h * 0.3, ty, msp)


def _it_tabs(cv, it, ctx, ox, oy):
    x, y, w, h = _geo(it, ctx, ox, oy)
    labels = it.get("items", ["Overview", "Tasks", "Reports"])
    act = it.get("active", 0)
    h = h or 44
    ts = it.get("size", h * 0.36)
    dark = ctx.dark
    style = it.get("style", "segment")
    if w is None:
        f = font("Inter Medium", ts * cv.k)
        w = sum(f.getlength(l) / cv.k + ts * 2.4 for l in labels) + 8
    nl = len(labels)
    if style == "segment":
        if _sub(it, "track", (x - 2, y - 2, x + w + 2, y + h + 2), "track", base=True):
            d_rrect(cv, (x, y, x + w, y + h), h / 2, ctx.tok(it.get("fill"), "#FFFFFF0F" if dark else "#0B0B100D"))
        iw = (w - 8) / len(labels)
        for i, lab in enumerate(labels):
            bx = x + 4 + i * iw
            if i == act:
                ab = (bx, y + 4, bx + iw, y + h - 4)

                def dr(c, ab=ab):
                    d_rrect(c, ab, (h - 8) / 2, ctx.tok(it.get("active_fill"), "#FFFFFF24" if dark else "#FFFFFF"))
                    if dark:
                        d_border(c, ab, (h - 8) / 2, ["#FFFFFF1A", 1])
                if _sub(it, "ind", _grow(ab, _fx_margin({"shadow": [] if dark else "lift"}) + 2), "fill", round(i / max(1, nl - 1), 4)):
                    with_fx(cv, ab, {"shadow": [] if dark else "lift"}, dr)
            if _sub(it, f"tab{i}", (bx - 2, y - 2, bx + iw + 2, y + h + 2), "label", round(i / max(1, nl - 1), 4), text=str(lab)):
                draw_text(cv, bx + iw / 2, y + h / 2, {"text": lab, "size": ts, "font": "Inter SemiBold" if i == act else "Inter Medium",
                                                       "fill": ctx.tok("fg" if i == act else "fg2"), "anchor": "mm"})
    else:
        f = font("Inter Medium", ts * cv.k)
        tx = x
        if _sub(it, "track", (x - 2, y + h - 3, x + w + 2, y + h + 3), "grid", base=True):
            _it_divider(cv, {"x": 0, "y": 0, "w": w}, ctx, x, y + h)
        for i, lab in enumerate(labels):
            tw = f.getlength(lab) / cv.k
            if _sub(it, f"tab{i}", (tx - ts * 0.3, y - 2, tx + tw + ts * 0.3, y + h), "label", round(i / max(1, nl - 1), 4), text=str(lab)):
                draw_text(cv, tx, y + h / 2, {"text": lab, "size": ts, "font": "Inter SemiBold" if i == act else "Inter Medium",
                                              "fill": ctx.tok("fg" if i == act else "fg2"), "anchor": "lm"})
            if i == act and _sub(it, "ind", (tx - 2, y + h - 5, tx + tw + 2, y + h + 3), "fill", round(i / max(1, nl - 1), 4)):
                d_rrect(cv, (tx, y + h - 2.5, tx + tw, y + h + 0.5), 1.5, ctx.tok(it.get("accent"), "accent-grad"))
            tx += tw + ts * 1.8


def _it_glow(cv, it, ctx, ox, oy):
    x, y, w, h = _geo(it, ctx, ox, oy)
    if it.get("d") is not None:
        w = h = _L(it["d"], ctx.w)
    d_glow_blob(cv, x + w / 2, y + h / 2, w / 2, h / 2, ctx.tok(it.get("color"), "accent"), it.get("blur", min(w, h) * 0.3), it.get("opacity", 1.0))


def _it_sparkle(cv, it, ctx, ox, oy):
    x, y, _, _ = _geo(it, ctx, ox, oy)
    s = _L(it.get("size", 24), ctx.h)
    col = ctx.tok(it.get("color"), "#ffffff")
    if it.get("glow", True):
        d_glow_blob(cv, x + s / 2, y + s / 2, s * 0.3, s * 0.3, alpha(_first_colour(ctx.tok(it.get("glow_color"), "accent")), 0.8), s * 0.35)
    d_poly(cv, _spark_pts(x + s / 2, y + s / 2, s / 2, power=it.get("power", 2.6)), col)


def _it_dots(cv, it, ctx, ox, oy):
    x, y, _, _ = _geo(it, ctx, ox, oy)
    d = it.get("d", 12); gap = it.get("gap", 8)
    for i, c in enumerate(it.get("colors", ["#FF5F57", "#FEBC2E", "#28C840"])):
        bx = x + i * (d + gap)
        d_ellipse(cv, (bx, y, bx + d, y + d), ctx.tok(c))


def _it_panel(cv, it, ctx, ox, oy):
    x, y, w, h = _geo(it, ctx, ox, oy)
    sp = dict(it)
    sp.setdefault("radius", it.get("r", 18))
    if "fill" not in sp:
        sp["fill"] = ctx.tok("surface2")
    else:
        sp["fill"] = ctx.tok(sp["fill"])
    T = _theme(sp, ctx.T)
    surf = _first_colour(sp["fill"])
    if rgba(surf)[3] < 128:
        surf = ctx.surface
    pctx = Ctx(w, h, T, surf)
    pctx.hook = it.get("_hook")   # EXPLODE: the panel's children become parts
    draw_container({"shadow": cv, "fill": cv, "rim": cv, "content": cv}, (x, y, x + w, y + h), sp, pctx)


ITEMS = {
    "text": _it_text, "rect": _it_rect, "circle": _it_circle, "avatar": _it_circle, "bars": _it_bars, "bar_chart": _it_bars,
    "line": _it_line, "toggle": _it_toggle, "progress": _it_progress, "image": _it_image, "icon": _it_icon,
    "app_icon": _it_app_icon, "area_chart": _it_area_chart, "sparkline": _it_sparkline, "donut": _it_donut,
    "progress_ring": _it_donut, "kpi": _it_kpi, "checkbox": _it_checkbox, "avatar_stack": _it_avatar_stack,
    "table": _it_table, "rows": _it_table, "kanban_col": _it_kanban_col, "input": _it_input, "toast": _it_toast,
    "badge": _it_badge, "tabs": _it_tabs, "panel": _it_panel, "divider": _it_divider, "glow": _it_glow,
    "sparkle": _it_sparkle, "dots": _it_dots,
}


def draw_items(cv, items, ctx, ox, oy):
    for it in items or []:
        t = it.get("t")
        fn = ITEMS.get(t)
        if fn is None:
            raise ValueError(f"unknown card item type {t!r} (known: {', '.join(sorted(ITEMS))})")
        fn(cv, it, ctx, ox, oy)


def measure_text(k, x, y, spec, default_font="Inter Medium"):
    """Block box (display) that draw_text would cover, without drawing."""
    size = spec.get("size")
    fname = font_name(spec, default_font)
    if spec.get("cap") is not None:
        size = size_for_cap(spec["cap"], spec.get("mag", 1.0), spec.get("frame_h"), fname)
    spec = _wrap_spec(spec, fname, size or 16, k)
    lines = _norm_lines(spec, fname, "#fff", size or 16)
    _, box = text_layout(Cv(1, 1, k), x, y, lines, spec.get("anchor", "la"), spec.get("align"), spec.get("line_h", 1.2), spec.get("max_w"))
    return box


# ------------------------------------------------------------------ container materials
def _sheen(cv, box, r, sh, ctx=None):
    """Sheen overlay clipped to the shape: {"angle":90,"stops":[...],"h":0.5,"line":colour|true,"line_w":1}.
    stops run from the top (angle 90) over the first h of the box."""
    if sh is True:
        sh = {}
    dark = ctx.dark if ctx is not None else True
    stops = sh.get("stops", ["#FFFFFF1F", "#FFFFFF00"] if dark else ["#FFFFFF99", "#FFFFFF00"])
    hf = sh.get("h", 0.5)
    cols = list(stops)
    n = len(cols)
    pos = [hf * i / (n - 1) for i in range(n)] + [1.0]
    cols = cols + [cols[-1]]
    if any(rgba(c)[3] for c in stops):
        d_rrect(cv, box, r, {"linear": cols, "stops": pos, "angle": sh.get("angle", 90)})
    line = sh.get("line", True if dark else False)
    if line:
        lc = "#FFFFFF40" if line is True else line
        _top_line(cv, box, r, lc, sh.get("line_w", 1.0))


def _top_line(cv, box, r, color, width=1.0):
    """Hairline highlight along the top inner edge, fading down the top corners."""
    k = cv.k
    rr = max(r if not isinstance(r, (list, tuple)) else max(r), 4)
    reg = cv.region(box[0], box[1], box[2], min(box[3], box[1] + rr + width + 2), grow=1)
    if reg is None:
        return
    X0, Y0, Xg, Yg = reg
    a0, b0 = cv.px(box[0], box[1]); a1, b1 = cv.px(box[2], box[3])
    d = _rr_sdf(Xg, Yg, a0, b0, a1, b1, r * k if not isinstance(r, (list, tuple)) else [v * k for v in r])
    cov = np.clip(_cov(d) - _cov(d + width * k), 0, 1)
    wnd = np.clip(1 - (Yg - b0) / (rr * k * 0.9), 0, 1) ** 1.5
    _fill(cv, reg, cov * wnd, color, box)


def _noise(cv, box, r, amount, seed=11, size=1.0):
    """Mono grain clipped to the shape (alpha-only specks, +/- luminance)."""
    reg, S = shape_cov(cv, box, r, grow=0)
    if reg is None:
        return
    h, w = S.shape
    rng = np.random.default_rng(seed)
    if size > 1.01:
        sw, shh = max(1, int(w / size)), max(1, int(h / size))
        n = np.asarray(Image.fromarray(rng.normal(0, 1, (shh, sw)).astype(np.float32), "F").resize((w, h), Image.BILINEAR))
    else:
        n = rng.normal(0, 1, (h, w)).astype(np.float32)
    p = np.zeros((h, w, 4), np.float32)
    p[..., :3] = (n > 0)[..., None].astype(np.float32)
    p[..., 3] = np.clip(np.abs(n) * amount, 0, 1) * S
    cv.over(reg[0], reg[1], p)


def _edge_light(cv, box, r, el, ctx=None, s_at=None):
    """Accent light over part of the perimeter + its blurred copy.
    {"side":"top-left"|"top"|...|angle,"color":accent,"width":2,"span":0.3,"blur":10,"glow":1.0,"core":"#FFFFFF","frames":N,"bake":bool}."""
    if el is True:
        el = {}
    col = (ctx.tok(el.get("color"), "accent") if ctx else el.get("color", THEMES["dark"]["accent"]))
    wdt = el.get("width", 2.0)
    span = el.get("span", 0.3)
    sigma = el.get("blur", 10)
    k = cv.k
    s_c, L = _side_param(el.get("side", "top-left"), box, r) if s_at is None else (s_at, None)
    m = sigma * 3 + wdt + 2
    tmp = Cv(box[2] - box[0] + 2 * m, box[3] - box[1] + 2 * m, k, box[0] - m, box[1] - m)
    reg, cov, _, _ = ring_cov(tmp, box, r, wdt, "center")
    if reg is None:
        return
    a0, b0 = tmp.px(box[0], box[1]); a1, b1 = tmp.px(box[2], box[3])
    s, Lp = _rr_param(reg[2], reg[3], a0, b0, a1, b1, r * k)
    sc = s_c * k
    dist = np.abs((s - sc + Lp / 2) % Lp - Lp / 2)
    wnd = np.clip(1 - dist / (span * Lp / 2), 0, 1)
    wnd = wnd * wnd * (3 - 2 * wnd)
    _fill(tmp, reg, cov * wnd, col, box)
    gp = tmp.a.astype(np.float32) / 255.0
    gp[..., :3] *= gp[..., 3:4]
    X0, Y0 = cv.px(tmp.ox, tmp.oy)
    if sigma > 0:  # wide halo + tight bloom (blurred copies of the lit arc)
        # gain normalises the peak of a blurred line (~0.4 * width / sigma) to a target alpha
        for sg, peak in ((sigma, 0.5), (max(1.0, sigma * 0.22), 0.85)):
            gain = 2.5 * peak * el.get("glow", 1.0) * sg / max(wdt, 0.5)
            ga = np.zeros_like(gp)          # float blur: the gain would turn 8-bit steps into visible bands
            for c in range(4):
                ga[..., c] = _gblur_np(gp[..., c], sg * k)
            ga[..., :3] /= np.maximum(ga[..., 3:4], 1e-6)
            ga[..., 3] = np.clip(ga[..., 3] * gain, 0, 1)
            cv.over(int(round(X0)), int(round(Y0)), ga)
    cv.over_cv(tmp)
    core = el.get("core", "#FFFFFF")
    if core:  # white-hot centre of the arc
        c2 = Cv(tmp.w / k, tmp.h / k, k, tmp.ox, tmp.oy)
        _fill(c2, reg, cov * wnd ** 4 * 0.85, core, box)
        cv.over_cv(c2)


def _chrome(cv, box, ch, ctx):
    """macOS-style window title bar: {"h":44,"title":..,"dots":true,"divider":true,"fill":..}."""
    if ch is True:
        ch = {}
    x0, y0, x1, _ = box
    hh = ch.get("h", 44)
    if ch.get("fill"):
        d_rrect(cv, (x0, y0, x1, y0 + hh), [ch.get("r", 0)] * 2 + [0, 0], ctx.tok(ch["fill"]))
    if ch.get("dots", True):
        d = hh * 0.28
        _it_dots(cv, {"x": 0, "y": 0, "d": d, "gap": d * 0.7}, ctx, x0 + hh * 0.45, y0 + hh / 2 - d / 2)
    if ch.get("title"):
        draw_text(cv, (x0 + x1) / 2, y0 + hh / 2, {"text": ch["title"], "size": hh * 0.32, "font": "Inter SemiBold",
                                                   "fill": ctx.tok("fg2"), "anchor": "mm"})
    if ch.get("divider", True):
        _it_divider(cv, {"x": 0, "y": 0, "w": x1 - x0}, ctx, x0, y0 + hh)


def container_pad(spec):
    shs = shadow_list(spec.get("shadow"))
    pad = 0.0
    if shs:
        pad = shadow_pad(shs)
    if spec.get("glow"):
        g = spec["glow"]
        pad = max(pad, g.get("blur", 30) * 1.5 + max(0, g.get("spread", 0)))
    if spec.get("edge_light"):
        el = spec["edge_light"] if isinstance(spec["edge_light"], dict) else {}
        pad = max(pad, el.get("blur", 10) * 3 + 2)
    b = spec.get("border")
    if isinstance(b, dict) and b.get("align") in ("outside", "center"):
        pad = max(pad, b.get("width", 1.5) + 2)
    return pad


def draw_container(stages, box, spec, ctx):
    """Card / panel body. stages: {"shadow","fill","rim","content"} canvases (may be the same object)."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    typ = spec.get("type")
    radius = h / 2 if typ == "pill" else spec.get("radius", spec.get("r", 24))
    glass = spec.get("glass", False)
    fill = ctx.tok(spec.get("fill"), "#FFFFFF1F" if glass else "#ffffff")
    translucent = glass or spec.get("knockout", False)
    for sh in shadow_list(spec.get("shadow")):
        d_shadow(stages["shadow"], box, radius, sh, knock=bool(translucent))
    if spec.get("glow"):
        g = dict(spec["glow"])
        g.setdefault("color", THEMES["dark"]["accent"] + "99")
        g["x"], g["y"] = g.get("x", 0), g.get("y", 0)
        d_shadow(stages["shadow"], box, radius, dict(g, blur=g.get("blur", 30)), knock=bool(translucent))
    fc = stages["fill"]
    d_rrect(fc, box, radius, fill)
    if spec.get("image"):
        im = dict(spec["image"]) if isinstance(spec["image"], dict) else {"gen": spec["image"]}
        _it_image(fc, dict(im, t="image", x=0, y=0, w=w, h=h, r=radius), ctx, x0, y0)
    if spec.get("highlight", True) and typ == "card" and "sheen" not in spec and not isinstance(fill, dict) and 0 < rgba(fill)[3] < 255 and not glass:
        d_rrect(fc, box, radius, {"linear": ["#ffffff12", "#ffffff00", "#ffffff00"], "angle": 90})  # legacy faint top highlight
    if spec.get("noise"):
        _noise(fc, box, radius, spec["noise"], spec.get("seed", 11))
    if spec.get("sheen") or (glass and spec.get("sheen") is None):
        _sheen(fc, box, radius, spec.get("sheen") or {"stops": ["#FFFFFF33", "#FFFFFF00"], "h": 0.55}, ctx)
    for ish in shadow_list(spec.get("inner_shadow")):
        d_inner_shadow(fc, box, radius, ish)
    rc = stages["rim"]
    border = spec.get("border")
    if border is None and glass:
        border = {"stops": ["#FFFFFFB3", "#FFFFFF26", "#FFFFFF0D", "#FFFFFF59"], "angle": 45, "width": 1.5}
    d_border(rc, box, radius, border)
    el = spec.get("edge_light")
    if el and (not isinstance(el, dict) or el.get("bake", not el.get("frames"))):  # frames -> moving light in side files only
        _edge_light(rc, box, radius, el, ctx)
    cc = stages["content"]
    clip = spec.get("clip")
    target = cc
    if clip:
        target = Cv(w + 2, h + 2, cc.k, x0 - 1, y0 - 1)
    if spec.get("chrome"):
        _chrome(target, box, spec["chrome"], ctx)

    def clip_cv(c):
        reg, S = shape_cov(c, box, radius, grow=0)
        if reg is not None:
            a = c.a[reg[1]:reg[1] + S.shape[0], reg[0]:reg[0] + S.shape[1]].astype(np.float32)
            a[..., 3] *= S
            c.a[...] = 0
            c.a[reg[1]:reg[1] + S.shape[0], reg[0]:reg[0] + S.shape[1]] = a.astype(np.uint8)
    hook = getattr(ctx, "hook", None)
    if hook is not None:   # EXPLODE: kept items go to `target` (the plate), every other item becomes a part
        hook.items(target, spec.get("items"), ctx, x0, y0, clip_cv if clip else None, cc)
    else:
        draw_items(target, spec.get("items"), ctx, x0, y0)
    if clip:
        clip_cv(target)
        cc.over_cv(target)
    return radius


# ------------------------------------------------------------------ parts
def _side(path, tag):
    root, ext = os.path.splitext(path)
    return f"{root}.{tag}{ext or '.png'}"


def _save(im, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    im.save(path, compress_level=4)
    return os.path.abspath(path)


def _p_card(spec, k, path, hook=None):
    typ = spec["type"]
    w, h = spec["w"], spec["h"]
    shs = shadow_list(spec.get("shadow"))
    if shs:  # legacy pad formula for one shadow, max over layered shadows
        pad = int(math.ceil(shadow_pad(shs)))
    else:
        pad = spec.get("pad", 2)
    pad = max(pad, int(math.ceil(container_pad(spec))), spec.get("pad", 2))
    W, H = w + 2 * pad, h + 2 * pad
    T = _theme(dict(spec, theme=spec.get("theme") or ("dark" if spec.get("glass") and "fill" not in spec else None)))
    if "fill" not in spec and spec.get("theme"):
        spec = dict(spec, fill=T["surface"])
    fillc = _first_colour(Ctx(w, h, T, "#000").tok(spec.get("fill", "#FFFFFF1F" if spec.get("glass") else "#ffffff")))
    surf = fillc if rgba(fillc)[3] >= 128 else T["surface"]
    ctx = Ctx(w, h, T, surf)
    ctx.hook = hook
    box = (pad, pad, pad + w, pad + h)
    glass = spec.get("glass", False)
    if glass:  # separate stage canvases -> side files for the glass macro
        stg = {n: Cv(W, H, k) for n in ("shadow", "fill", "rim", "content")}
    else:
        one = Cv(W, H, k)
        stg = {n: one for n in ("shadow", "fill", "rim", "content")}
    radius = draw_container(stg, box, spec, ctx)
    if typ == "pill":
        if hook is not None:
            hook.pill(stg["content"], spec, box, ctx)
        else:
            _pill_label(stg["content"], spec, box, ctx)
    if glass:
        main = Cv(W, H, k)
        for n in ("shadow", "fill", "rim", "content"):
            main.over_cv(stg[n])
    else:
        main = one
    info = {"img": main.image(), "display": [W, H], "pad": pad}
    if glass:
        matte = Cv(W, H, k)
        d_rrect(matte, box, radius, "#ffffff")
        extra = {"matte": matte.image(), "rim": stg["rim"].image(), "fill": stg["fill"].image(),
                 "content": stg["content"].image(), "shadow": stg["shadow"].image()}
        info["extra"] = extra
    el = spec.get("edge_light")
    if isinstance(el, dict) and el.get("frames"):
        n = int(el["frames"])
        s0, L = _side_param(el.get("side", "top-left"), box, radius)
        frames = []
        for i in range(n):  # the light travels once around the perimeter over n frames
            c = Cv(W, H, k)
            _edge_light(c, box, radius, el, ctx, s_at=s0 + L * i / n)
            frames.append(c.image())
        info.setdefault("extra", {})
        for i, f in enumerate(frames):
            info["extra"][f"edge{i}"] = f
    return info


# icons that point forward: drawn AFTER the label ("Start free ->") unless the spec says "icon_side": "left"
TRAILING_ICONS = frozenset({"arrow_right", "arrow_up_right", "arrow_down_right", "chevron_right"})
_ICON_INK = {}


def icon_ink(name, stroke=2.4):
    """Horizontal ink extent [a, b] of icon `name` as fractions of its size box (50 % coverage edges; most glyphs
    sit inside the 24-unit grid with a 2-5 unit inset, so the box is not the visible icon). Cached."""
    key = (name, round(float(stroke), 3))
    if key not in _ICON_INK:
        S, m = 96, 24
        c = Cv(S + 2 * m, S + 2 * m, 1.0, -m, -m)
        d_icon(c, name, 0, 0, S, "#ffffff", stroke)
        cols = np.flatnonzero(c.a[..., 3].max(0) >= 128)
        _ICON_INK[key] = ((cols[0] - m) / S, (cols[-1] + 1 - m) / S) if cols.size else (0.0, 1.0)
    return _ICON_INK[key]


def _text_ink(fnt, text, tr):
    """(left, right) ink extent (output px) of a run whose origin is 0 (anchor "ls"), tracking tr px per gap,
    as _run_mask draws it."""
    if not text:
        return 0.0, 0.0
    if abs(tr) < 1e-6:
        b = fnt.getbbox(text, anchor="ls")
        return (float(b[0]), float(b[2])) if b[2] > b[0] else (0.0, 0.0)
    lo = hi = None
    for i, ch in enumerate(text):
        b = fnt.getbbox(ch, anchor="ls")
        if b[2] <= b[0]:
            continue
        x = fnt.getlength(text[:i]) + tr * i
        lo = x + b[0] if lo is None else min(lo, x + b[0])
        hi = x + b[2] if hi is None else max(hi, x + b[2])
    return (lo, hi) if lo is not None else (0.0, 0.0)


def pill_layout(spec, k=2.0):
    """Content layout of a pill label (display px; x from the pill's left edge, every element centred on y = h/2).
    The elements (dot, leading icon, label, trailing icon) are laid out with their usual gaps, then the group is
    placed so its INK is centred in w: the visible padding is the same on both sides (advance boxes would leave
    the icon's grid inset and the text side bearings, and tracking was not measured at all). Without "w" the
    pill hugs its content with pill_w's default padding.
    Returns {"w","h","size","font","side", "icon": {"x","size","cx"} | None, "label": {"x","w","plan_size"} | None,
    "dot": {"cx","r"} | None, "ink": [x0, x1], "pad": [left, right]}. Use it to place an icon or a label that is
    animated as its own layer exactly where the one-piece pill draws it (positions relative to the pill centre:
    x - w / 2; a plan.py text layer for the label takes "size": label["plan_size"], "origin": "left")."""
    h = spec["h"]
    size = spec.get("size", h * 0.42)
    fname = spec.get("font", "Inter SemiBold")
    text = str(spec.get("text") or "")
    icon, dot = spec.get("icon"), spec.get("icon_dot")
    side = spec.get("icon_side", "auto")
    if side not in ("left", "right"):
        side = "right" if icon in TRAILING_ICONS else "left"
    f = font(fname, size * k)
    tr = spec.get("tracking", 0) / 100.0 * size * k
    isz, gap_i, r = size * 1.1, size * 0.45, h * 0.14
    seq = []   # [kind, box width, ink left, ink right] (relative to the element's box)
    if dot:
        seq.append(["dot", 2 * r, 0.0, 2 * r])
    ia, ib = icon_ink(icon, spec.get("icon_stroke", 2.4)) if icon else (0.0, 1.0)
    if icon and side == "left":
        seq.append(["icon", isz, ia * isz, ib * isz])
    if text:
        tl, tr_ = _text_ink(f, text, tr)
        seq.append(["label", _run_width(text, f, tr) / k, tl / k, tr_ / k])
    if icon and side == "right":
        seq.append(["icon", isz, ia * isz, ib * isz])
    x, pos = 0.0, {}
    for j, (kind, bw, il, ir) in enumerate(seq):
        if j:
            x += 12 if seq[j - 1][0] == "dot" else gap_i
        pos[kind] = (x, bw, x + il, x + ir)
        x += bw
    if not pos:
        return {"w": spec.get("w", 0), "h": h, "size": size, "font": fname, "side": side, "icon": None, "label": None, "dot": None,
                "ink": [0.0, 0.0], "pad": [0.0, 0.0]}
    i0, i1 = min(p[2] for p in pos.values()), max(p[3] for p in pos.values())
    w = spec.get("w")
    if w is None:
        w = (i1 - i0) + 2 * h * PILL_PAD
    sh = (w - (i1 - i0)) / 2 - i0
    out = {"w": w, "h": h, "size": size, "font": fname, "side": side, "icon": None, "label": None, "dot": None,
           "ink": [i0 + sh, i1 + sh], "pad": [i0 + sh, w - (i1 + sh)]}
    if "icon" in pos:
        out["icon"] = {"x": pos["icon"][0] + sh, "size": isz, "cx": pos["icon"][0] + sh + isz / 2}
    if "label" in pos:
        a, d = font(fname, 1000).getmetrics()
        # plan.py text "size" is AstraCut font_size = the line box (ascent + descent), not the em: a native label
        # at the pill's "size" is 17 % smaller for Inter ([M] r9 end card chips: "Automations" right pad 48 px)
        out["label"] = {"x": pos["label"][0] + sh, "w": pos["label"][1], "plan_size": round(size * (a + d) / 1000, 2)}
    if "dot" in pos:
        out["dot"] = {"cx": pos["dot"][0] + sh + r, "r": r}
    return out


PILL_PAD = 0.45   # pill_w default: visible padding on each side, x h
PILL_LAYOUT_VERSION = 2   # r10: ink-centred group, trailing forward arrows, dot / tracking / icon-only fixed


def pill_w(spec, pad=None, k=2.0):
    """Width of a pill that hugs its label: ink width of dot / icon / label + `pad` (display px, default
    0.45 x h) on each side. Use it instead of a per-character estimate (a 'len(text) x 18' width leaves long
    labels with twice the padding of short ones)."""
    L = pill_layout({kk: v for kk, v in spec.items() if kk != "w"}, k)
    pad = spec["h"] * PILL_PAD if pad is None else pad
    return round(L["ink"][1] - L["ink"][0] + 2 * pad, 1)


def _pill_label(cv, spec, box, ctx, it=None):
    """Pill text / icon / dot (geometry from pill_layout: the group's ink centred, a forward arrow after the
    label). it = EXPLODE gate dict (sub-parts "icon", "label" or "label.w{j}", "dot")."""
    it = it if it is not None else {}
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if not spec.get("text") and not spec.get("icon"):
        return
    L = pill_layout(dict(spec, w=w, h=h), cv.k)
    size, fname = L["size"], L["font"]
    tcol = ctx.tok(spec.get("text_fill", spec.get("color")), "#ffffff")
    cy = y0 + h / 2
    ic = L["icon"]
    if ic and spec.get("icon_draw", True):   # "icon_draw": false keeps the icon's room (an icon animated as its own layer)
        left, isz = x0 + ic["x"], ic["size"]
        if _sub(it, "icon", (left - 2, cy - isz / 2 - 2, left + isz + 2, cy + isz / 2 + 2), "icon"):
            d_icon(cv, spec["icon"], left, cy - isz / 2, isz, ctx.tok(spec.get("icon_color"), tcol), spec.get("icon_stroke", 2.4))
    if L["label"]:
        left = x0 + L["label"]["x"]
        lsp = {"text": spec["text"], "font": fname, "size": size, "fill": tcol, "anchor": "lm", "tracking": spec.get("tracking", 0)}
        mode = _split_mode(it, "label", str(spec["text"]), size) if it.get("_only") is not None else None
        if mode:
            _draw_text_split(cv, left, cy, lsp, it, "label.", mode)
        elif _sub(it, "label", lambda: _grow(measure_text(cv.k, left, cy, lsp), size * 0.15), "label", text=str(spec["text"])):
            draw_text(cv, left, cy, lsp)
    if L["dot"]:
        dx, r = x0 + L["dot"]["cx"], L["dot"]["r"]
        if _sub(it, "dot", (dx - r - 2, cy - r - 2, dx + r + 2, cy + r + 2), "dot"):
            d_ellipse(cv, (dx - r, cy - r, dx + r, cy + r), spec["icon_dot"])


def _p_cursor(spec, k, path):
    """Arrow (legacy geometry) or pointing hand. outline_w given -> outline drawn OUTSIDE the fill
    (refs use 4-5 px at close-up sizes); shadow:false removes the drop shadow."""
    s = spec.get("size", 34)
    style = spec.get("style", "arrow")
    ow = spec.get("outline_w", 1.6)
    outside = "outline_w" in spec or style == "hand"
    pad = 12 + (int(math.ceil(ow)) if outside else 0)
    W = H = int(s + 2 * pad)
    cv = Cv(W, H, k)
    fillc, outc = spec.get("fill", "#ffffff"), spec.get("outline", "#111318")
    sh = spec.get("shadow", True)
    full = (0, 0, W, H)

    def shadow(draw_fn, sigma, alpha_):
        reg, cov = _ss_mask(cv, full, draw_fn)
        if reg is None:
            return
        im = Image.fromarray((cov * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(float(sigma * k)))
        _fill(cv, reg, np.asarray(im, np.float32) / 255.0 * alpha_, "#000000", full)
    if style == "hand":
        u = s / 24.0
        rects = [(7.0, 0.6, 11.5, 14.0, 2.25), (11.3, 6.2, 15.4, 14.0, 2.05), (15.2, 7.4, 19.1, 14.5, 1.95),
                 (18.9, 8.9, 22.4, 15.0, 1.75), (7.0, 10.5, 22.4, 22.5, 4.8)]
        thumb = [(8.4, 16.8), (3.0, 11.2)]
        web = [(7.2, 12.5), (5.0, 10.4), (2.2, 12.6), (7.4, 20.0)]

        def body(d, tf, sc, g=0.0, dx=0.0, dy=0.0):
            T = lambda x, y: tf(pad + x * u + dx, pad + y * u + dy)
            for x0, y0, x1, y1, r in rects:
                d.rounded_rectangle([T(x0 - g, y0 - g), T(x1 + g, y1 + g)], radius=(r + g) * u * sc, fill=255)
            p0, p1 = T(*thumb[0]), T(*thumb[1])
            wd = (4.3 + 2 * g) * u * sc
            d.line([p0, p1], fill=255, width=max(1, int(round(wd))))
            for p in (p0, p1):
                d.ellipse([p[0] - wd / 2, p[1] - wd / 2, p[0] + wd / 2, p[1] + wd / 2], fill=255)
            q = [T(x, y) for x, y in web]
            d.polygon(q, fill=255)
            if g:
                d.line(q + [q[0]], fill=255, width=max(1, int(round(2 * g * u * sc))), joint="curve")
        g = ow / u
        if sh:
            shadow(lambda d, tf, sc: body(d, tf, sc, g, 1.2, 2.6), 2.6, 0.45)
        reg, cov = _ss_mask(cv, full, lambda d, tf, sc: body(d, tf, sc, g))
        _fill(cv, reg, cov, outc, full)
        reg, cov = _ss_mask(cv, full, lambda d, tf, sc: body(d, tf, sc, 0.0))
        _fill(cv, reg, cov, fillc, full)
        cw = max(0.9, ow * 0.55)
        for x, y0, y1 in ((11.4, 11.2, 13.4), (15.25, 11.8, 13.9), (19.0, 12.6, 14.4)):
            d_poly(cv, [(pad + x * u, pad + y0 * u), (pad + x * u, pad + y1 * u)], outc, closed=False, width=cw)
        return {"img": cv.image(), "display": [W, H], "pad": pad, "tip": [pad + 9.25 * u - W / 2, pad + 0.6 * u - H / 2]}
    P = [(0, 0), (0, 0.78), (0.2, 0.6), (0.34, 0.92), (0.47, 0.86), (0.33, 0.55), (0.6, 0.55)]
    pts = [(pad + x * s * 0.72, pad + y * s) for x, y in P]
    if sh:
        if outside:
            shadow(lambda d, tf, sc: d.line([tf(x + 1.5, y + 3) for x, y in pts + pts[:1]], fill=255, width=max(1, int(2 * ow * sc)), joint="curve")
                   or d.polygon([tf(x + 1.5, y + 3) for x, y in pts], fill=255), 2.6, 0.45)
        else:  # legacy: offset (2, 4), sigma 3, alpha 110/255
            shadow(lambda d, tf, sc: d.polygon([tf(x + 2, y + 4) for x, y in pts], fill=255), 3.0, 110 / 255)
    if outside:
        d_poly(cv, pts, outc, closed=True, width=2 * ow)
        d_poly(cv, pts, outc)
        d_poly(cv, pts, fillc)
    else:
        d_poly(cv, pts, fillc)
        d_poly(cv, pts, outc, closed=True, width=ow)
    return {"img": cv.image(), "display": [W, H], "pad": pad, "tip": [pad - W / 2, pad - H / 2]}


def _p_ring(spec, k, path):
    s, wdt = spec.get("size", 44), spec.get("width", 2.5)
    pad = 4 + (spec.get("glow", {}).get("blur", 0) * 1.5 if isinstance(spec.get("glow"), dict) else 0)
    W = H = int(math.ceil(s + 2 * pad))
    cv = Cv(W, H, k)
    col = spec.get("fill", spec.get("color", "#ffffffcc"))
    cx = cy = W / 2
    if isinstance(spec.get("glow"), dict):
        g = spec["glow"]
        with_fx(cv, (0, 0, W, H), {"glow": g}, lambda c: d_arc(c, cx, cy, s / 2 - wdt / 2, wdt, 0, 360, col))
    d_arc(cv, cx, cy, s / 2 - wdt / 2, wdt, 0, 360, col)
    return {"img": cv.image(), "display": [W, H], "pad": pad}


def _p_glow(spec, k, path):
    r = spec.get("r", 300)
    W = H = int(r * 2)
    S = k
    img = Image.new("RGBA", (int(W * S), int(H * S)), (0, 0, 0, 0))
    c = rgba(spec.get("color", THEMES["dark"]["accent"]))
    sq = spec.get("squash", 1.0)
    cx, cy = W * S / 2, H * S / 2
    rx, ry = W * S * 0.25, H * S * 0.25 * sq
    ImageDraw.Draw(img).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=c)
    img = _blur_rgba(img, r * S * 0.22)
    if spec.get("core"):
        core = Image.new("RGBA", img.size, (0, 0, 0, 0))
        cr = rx * spec.get("core_r", 0.35)
        ImageDraw.Draw(core).ellipse([cx - cr, cy - cr * sq, cx + cr, cy + cr * sq], fill=rgba(spec["core"]))
        img.alpha_composite(_blur_rgba(core, r * S * 0.1))
    return {"img": img, "display": [W, H], "pad": 0}


BG_PRESETS = {
    "black": {"base": "#000000"},
    "dark": {"base": "#050507"},
    "light": {"base": "#F2F2F5"},
    "light-grad": {"gradient": {"linear": ["#F6F6F8", "#E6E6EB"], "angle": 90}},
    "white": {"base": "#FFFFFF"},
    "candy": {"base": "#EBD9F7", "mesh": [[0.12, 0.18, "#C4B9F5", 0.55], [0.85, 0.2, "#FB7ACA", 0.5], [0.62, 0.92, "#F49D8B", 0.55],
                                           [0.05, 0.95, "#FFE3D3", 0.4], [0.45, 0.45, "#E7A6F0", 0.35]], "warp": 1.0, "grain": 0.025},
    "brand": {"gradient": {"linear": ["#052763", "#092C73", "#0A3394", "#083ABF", "#0B50E4", "#02A3FE"], "angle": 90,
                           "stops": [0.1, 0.22, 0.33, 0.44, 0.56, 0.9]}, "grain": 0.02},   # one hue, dark at the top for type
    "sunset": {"base": "#2B0A00", "mesh": [[0.15, 0.15, "#FF7A1A", 0.45], [0.8, 0.3, "#FA4616", 0.5], [0.5, 0.95, "#C4300C", 0.5],
                                           [0.95, 0.9, "#FFB36B", 0.3]], "warp": 1.0, "grain": 0.03},
    "aurora": {"base": "#04140E", "mesh": [[0.2, 0.3, "#0E7E4E", 0.55], [0.75, 0.2, "#5FED83", 0.3], [0.6, 0.85, "#08872B", 0.5]],
               "warp": 1.2, "grain": 0.03},
    "ocean": {"base": "#052763", "mesh": [[0.2, 0.25, "#0B50E4", 0.55], [0.8, 0.3, "#02A3FE", 0.4], [0.5, 0.95, "#0A3394", 0.5]], "warp": 1.0, "grain": 0.03},
    "lime": {"base": "#0A0A0A", "mesh": [[0.85, 0.15, "#D7FF3A", 0.35], [0.1, 0.9, "#3A5200", 0.45]], "grain": 0.03},
    "peach": {"base": "#FFE1D2", "mesh": [[0.15, 0.2, "#FFB199", 0.5], [0.85, 0.3, "#FF9AC7", 0.45], [0.5, 0.95, "#FFD27A", 0.5]], "warp": 0.8, "grain": 0.02},
}


def _grid_layer(img, g, S, rng):
    d = ImageDraw.Draw(img)
    step = g.get("step", 32) * S
    dot = g.get("dot", 1.6) * S
    col = rgba(g.get("color", "#ffffff12"))
    shape = g.get("shape", "dot")
    lw = max(1, int(round(g.get("line", 1.5) * S)))
    shapes = ["ring", "square", "plus", "dot"]
    ht = g.get("halftone")  # {"center":[fx,fy],"r":frac of width,"min":0}: dot size follows a radial falloff
    for yi, y in enumerate(range(int(step / 2), img.size[1], int(step))):
        for xi, x in enumerate(range(int(step / 2), img.size[0], int(step))):
            sh = shape if shape != "mixed" else shapes[int(rng.integers(0, 4))]
            r = dot / 2
            if ht:
                cxh, cyh = ht.get("center", [0.5, 0.5])
                dd = math.hypot(x - cxh * img.size[0], y - cyh * img.size[1]) / (ht.get("r", 0.35) * img.size[0])
                f = max(ht.get("min", 0.0), 1 - dd) ** ht.get("power", 1.2)
                r = dot / 2 * f
                if r < 0.35:
                    continue
            if sh == "dot":
                d.ellipse([x - r, y - r, x + r, y + r], fill=col)
            elif sh == "ring":
                d.ellipse([x - r, y - r, x + r, y + r], outline=col, width=lw)
            elif sh == "square":
                d.rounded_rectangle([x - r, y - r, x + r, y + r], radius=r * 0.3, outline=col, width=lw)
            elif sh == "plus":
                d.line([x - r, y, x + r, y], fill=col, width=lw); d.line([x, y - r, x, y + r], fill=col, width=lw)
            elif sh == "line":
                pass
    if shape == "lines":
        for x in range(0, img.size[0], int(step)):
            d.line([x, 0, x, img.size[1]], fill=col, width=lw)
        for y in range(0, img.size[1], int(step)):
            d.line([0, y, img.size[0], y], fill=col, width=lw)


def _p_bg(spec, k, path):
    spec = dict(spec)
    if spec.get("preset"):
        base = dict(BG_PRESETS[spec["preset"]])
        base.update({kk: v for kk, v in spec.items() if kk != "preset"})
        spec = base
    W, H = spec.get("w", 1920), spec.get("h", 1080)
    S = spec.get("scale", k)
    PW, PH = int(round(W * S)), int(round(H * S))
    img = Image.new("RGBA", (PW, PH), rgba(spec.get("base", "#0b0d14")))
    if spec.get("gradient"):
        img = Image.fromarray((paint(spec["gradient"], PW, PH) * 255 + 0.5).astype(np.uint8), "RGBA")
    if spec.get("mesh"):
        m = paint({"mesh": spec["mesh"], "base": spec.get("base", "#000000"), "warp": spec.get("warp", 0.0), "seed": spec.get("seed", 0)}, PW, PH)
        img.alpha_composite(Image.fromarray((m * 255 + 0.5).astype(np.uint8), "RGBA"))
    for b in spec.get("blobs", []):
        r = b["r"] * S
        bl = Image.new("RGBA", img.size, (0, 0, 0, 0))
        cx, cy = b["xy"][0] * S, b["xy"][1] * S
        ImageDraw.Draw(bl).ellipse([cx - r, cy - r, cx + r, cy + r], fill=rgba(b["color"]))
        img.alpha_composite(_blur_rgba(bl, r * b.get("soft", 0.6)))
    rays = spec.get("rays")
    if rays:
        cxr, cyr = rays.get("center", [0.5, 0.5])
        yy, xx = np.mgrid[0:PH, 0:PW].astype(np.float32)
        ang = np.arctan2(yy - cyr * PH, xx - cxr * PW)
        n = rays.get("n", 18)
        rng = np.random.default_rng(spec.get("seed", 5))
        ph = rng.uniform(0, 6.28, 3)
        v = 0.5 + 0.5 * np.cos(ang * n + ph[0]) * (0.7 + 0.3 * np.cos(ang * 3 + ph[1]))
        v = np.clip((v - (1 - rays.get("width", 0.45))) / max(1e-3, rays.get("width", 0.45)), 0, 1)
        rr = np.hypot((xx - cxr * PW) / PW, (yy - cyr * PH) / PW)
        v *= np.clip(1 - rr / rays.get("length", 0.9), 0, 1) ** 1.5
        col = np.array(rgba(rays.get("color", "#ffffff")), np.float32) / 255.0
        lay = np.zeros((PH, PW, 4), np.float32)
        lay[..., :3] = col[:3]
        lay[..., 3] = v * col[3] * rays.get("opacity", 0.6)
        li = Image.fromarray((lay * 255).astype(np.uint8), "RGBA")
        img.alpha_composite(_blur_rgba(li, rays.get("blur", 6) * S))
    g = spec.get("grid")
    if g:
        rng = np.random.default_rng(spec.get("seed", 7))
        gl = Image.new("RGBA", img.size, (0, 0, 0, 0))
        _grid_layer(gl, g, S, rng)
        if g.get("fade", True):
            yy, xx = np.mgrid[0:PH, 0:PW].astype(np.float32)
            rr = np.sqrt(((xx - PW / 2) / (PW / 2)) ** 2 + ((yy - PH / 2) / (PH / 2)) ** 2)
            a = np.asarray(gl.getchannel("A")).astype(np.float32) * np.clip(1.15 - rr * 0.75, 0, 1)
            gl.putalpha(Image.fromarray(a.astype(np.uint8)))
        img.alpha_composite(gl)
    wm = spec.get("wordmark")
    if wm:
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        f = font(wm.get("font", "Inter SemiBold"), wm.get("size", 28) * S)
        txt = wm.get("text", "Taskloop")
        tw = f.getlength(txt)
        gx, gy = wm.get("gap", [48, 26])
        stepx, stepy = tw + gx * S, wm.get("size", 28) * S + gy * S
        for j, y in enumerate(np.arange(-stepy, PH + stepy, stepy)):
            off = (j % 2) * stepx * wm.get("offset", 0.5)
            for x in np.arange(-stepx + off, PW + stepx, stepx):
                d.text((x, y), txt, font=f, fill=rgba(wm.get("color", "#FFFFFF12")))
        img.alpha_composite(lay)
    v = spec.get("vignette", 0)
    arr = np.asarray(img).astype("float32")
    if v:
        yy, xx = np.mgrid[0:PH, 0:PW].astype("float32")
        rr = np.sqrt(((xx - PW / 2) / (PW / 2)) ** 2 + ((yy - PH / 2) / (PH / 2)) ** 2)
        arr[..., :3] *= np.clip(1 - v * np.clip(rr - 0.45, 0, 1.2), 0, 1)[..., None]
    n = spec.get("noise", 0)
    rng = np.random.default_rng(spec.get("seed", 7))
    if n:
        arr[..., :3] += rng.normal(0, 255 * n, arr[..., :3].shape)
    gr = spec.get("grain", 0)
    if gr:
        arr[..., :3] += rng.normal(0, 255 * gr, arr[..., :1].shape)
    img = Image.fromarray(np.clip(arr, 0, 255).astype("uint8"), "RGBA")
    return {"img": img, "display": [W, H], "pad": 0, "scale": S}


def _p_text(spec, k, path):
    """Standalone text PNG (headline / label). Box = font metrics (consistent baselines across PNGs)."""
    sp = dict(spec)
    fname = font_name(sp, "Inter Bold")
    sp.setdefault("font", fname)
    sp.setdefault("fill", sp.get("color", "#ffffff"))
    size = sp.get("size")
    if sp.get("cap") is not None:
        size = size_for_cap(sp["cap"], sp.get("mag", 1.0), sp.get("frame_h"), fname)
        sp["size"] = size
    size = size or 120
    sp["size"] = size
    sp.pop("cap", None)
    fx = {kk: sp[kk] for kk in ("shadow", "glow") if kk in sp}
    m = max(shadow_pad(shadow_list(fx.get("shadow"))), fx["glow"].get("blur", 40) * 1.5 if fx.get("glow") else 0, size * 0.08)
    m = int(math.ceil(m + sp.get("pad", 0)))
    sp["anchor"] = "la"
    box = measure_text(k, 0, 0, sp, fname)
    W, H = int(math.ceil(box[2] - box[0] + 2 * m)), int(math.ceil(box[3] - box[1] + 2 * m))
    cv = Cv(W, H, k, box[0] - m, box[1] - m)
    with_fx(cv, box, fx, lambda c: draw_text(c, 0, 0, sp, fname))
    fc = font(fname, 1000)
    info = {"img": cv.image(), "display": [W, H], "pad": m, "cap_px": size * cap_ratio(fname),
            "size": size, "baseline": m + fc.getmetrics()[0] * size / 1000.0}
    if spec.get("split") == "words" and len(_norm_lines(sp, fname, "#fff", size)) == 1:
        words = []
        line = _norm_lines(sp, fname, sp["fill"], size)[0]
        placed, _ = text_layout(Cv(1, 1, k), 0, 0, [line], "la", None, 1.2)
        # split each run into words; render each word alone on a canvas of the full line height
        for r, lx, base in placed:
            f = r["_f"]
            pos = 0
            for wd in r["text"].split(" "):
                if wd:
                    x0 = lx + f.getlength(r["text"][:pos]) + r["_tr"] * pos
                    wsp = dict(sp, lines=[[{"text": wd, "font": r["font"], "size": r["size"], "fill": r["paint"], "tracking": r["track"]}]])
                    wsp.pop("key", None)
                    wb = measure_text(k, 0, 0, wsp, fname)
                    c2 = Cv(int(math.ceil(wb[2] - wb[0] + 2 * m)), H, k, wb[0] - m, box[1] - m)
                    with_fx(c2, wb, fx, lambda c, wsp=wsp: draw_text(c, 0, 0, wsp, fname))
                    cxw = (x0 / k + (wb[2] - wb[0]) / 2) - ((box[2] - box[0]) / 2)
                    words.append({"text": wd, "img": c2.image(), "display": [int(math.ceil(wb[2] - wb[0] + 2 * m)), H], "offset": [cxw, 0.0]})
                pos += len(wd) + 1
        info["words"] = words
    return info


# ------------------------------------------------------------------ procedural imagery
PALETTES = {
    "sunset": ["#FF7A1A", "#FA4616", "#FFB36B", "#2B0A00"],
    "candy": ["#C4B9F5", "#FB7ACA", "#F49D8B", "#FFE3D3"],
    "ocean": ["#02A3FE", "#146EF5", "#A3DCFD", "#052763"],
    "aurora": ["#5FED83", "#0E7E4E", "#B5F98D", "#04140E"],
    "ember": ["#FF4D00", "#FF9500", "#FFD000", "#2B0A00"],
    "mint": ["#5EE6C1", "#B8F5E0", "#1FA67A", "#0E3B2E"],
    "noir": ["#E5E5E6", "#8A8F98", "#3A3B40", "#0A0A0C"],
    "lime": ["#D7FF3A", "#9BE000", "#2F4A00", "#0A0A0A"],
    "brand": ["#0099FF", "#146EF5", "#A3DCFD", "#052763"],
    "peach": ["#FFB199", "#FF9AC7", "#FFD27A", "#FFF1E8"],
    "ice": ["#A5D8FF", "#5AA9E6", "#E0F2FF", "#1D3557"],
    "grape": ["#8865CF", "#6B48B9", "#C5B4EE", "#280F61"],
    "forest": ["#2D6A4F", "#95D5B2", "#D8F3DC", "#081C15"],
}
PASTELS = ["#FFD6E0", "#D7E3FF", "#D9F2E6", "#FFF1C9", "#E8DAFF", "#FFE2CC", "#CDEFFB", "#F5D0FE"]
SKINS = ["#F9D9C5", "#F2C4A5", "#E3A982", "#C98B62", "#A26A45", "#6F4630"]
HAIRS = ["#1F1A17", "#3B2A20", "#6B4226", "#A0522D", "#D9A15B", "#E8C98A", "#8E8E99", "#B0413E", "#5B3FD9"]
SHIRTS = ["#0099FF", "#146EF5", "#FF6B8B", "#34D399", "#F59E0B", "#111827", "#F3F4F6", "#60A5FA", "#F472B6"]


def _pal(g, seed=0):
    p = g.get("palette")
    if isinstance(p, list):
        return [rgba(c) for c in p]
    names = list(PALETTES)
    if p is None:
        p = names[seed % len(names)]
    return [rgba(c) for c in PALETTES[p]]


def _f3(c):
    return np.array(rgba(c)[:3], np.float32) / 255.0


def _grid(w, h):
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    return X + 0.5, Y + 0.5


def _fbm1(n, seed, octaves=5, base=4):
    rng = np.random.default_rng(seed)
    x = np.linspace(0, 1, n)
    out = np.zeros(n)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        m = base * 2 ** o + 1
        pts = rng.uniform(-1, 1, m)
        out += amp * np.interp(x, np.linspace(0, 1, m), pts)
        tot += amp
        amp *= 0.5
    return out / tot


def _fbm2(w, h, seed, octaves=4, base=3):
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        m = base * 2 ** o + 1
        small = rng.uniform(0, 1, (m, max(2, int(m * w / max(h, 1)) + 1))).astype(np.float32)
        out += amp * np.asarray(Image.fromarray(small, "F").resize((w, h), Image.BICUBIC))
        tot += amp
        amp *= 0.5
    return out / tot


def _to_img(rgb, a=None):
    h, w = rgb.shape[:2]
    out = np.empty((h, w, 4), np.uint8)
    out[..., :3] = np.clip(rgb * 255 + 0.5, 0, 255).astype(np.uint8)
    out[..., 3] = 255 if a is None else np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def _over(rgb, col, a):
    """rgb (h,w,3) float in place: rgb = rgb*(1-a) + col*a; col (3,) or (h,w,3); a (h,w)."""
    a3 = a[..., None]
    rgb *= (1 - a3)
    rgb += col * a3
    return rgb


def _soft_disc(rgb, X, Y, cx, cy, rx, ry, col, alpha_, soft):
    d = np.sqrt(((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2)
    a = np.clip((1 - d) / max(soft, 1e-3), 0, 1) * alpha_
    _over(rgb, _f3(col), a.astype(np.float32))


def _shade_ball(rgb, X, Y, cx, cy, R, col, mat="glossy", rim=None, bg=None):
    """Lit sphere of radius R px at (cx, cy) composited into rgb."""
    m = 2
    x0, x1 = max(0, int(cx - R - m)), min(rgb.shape[1], int(cx + R + m) + 1)
    y0, y1 = max(0, int(cy - R - m)), min(rgb.shape[0], int(cy + R + m) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    xs, ys = X[y0:y1, x0:x1], Y[y0:y1, x0:x1]
    dx, dy = (xs - cx) / R, (ys - cy) / R
    rr = dx * dx + dy * dy
    cov = np.clip((1 - np.sqrt(rr)) * R + 0.5, 0, 1)
    nz = np.sqrt(np.clip(1 - rr, 0, 1))
    _shade_normals(rgb, y0, y1, x0, x1, dx, dy, nz, cov, col, mat, rim, bg)


def _shade_normals(rgb, y0, y1, x0, x1, nx, ny, nz, cov, col, mat, rim=None, bg=None):
    L = np.array([-0.5, -0.62, 0.6]); L /= np.linalg.norm(L)
    Hh = L + np.array([0, 0, 1.0]); Hh /= np.linalg.norm(Hh)
    diff = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)
    sp = np.clip(nx * Hh[0] + ny * Hh[1] + nz * Hh[2], 0, 1)
    fres = (1 - nz) ** 2.2
    c = _f3(col)
    rc = _f3(rim) if rim is not None else np.clip(c * 0.6 + 0.4, 0, 1)
    if mat == "chrome":
        ry = 2 * nz * ny  # reflected vector y (y down)
        rx = 2 * nz * nx
        t = np.clip(0.5 + ry * 0.5, 0, 1)
        sky = np.array([0.97, 0.97, 1.0]); hor = np.array([0.16, 0.16, 0.2]); gnd = c * 0.85 + 0.08
        keys = [0.0, 0.3, 0.47, 0.53, 0.75, 1.0]
        vals = [sky, sky * 0.85 + hor * 0.15, sky * 0.35 + hor * 0.65, hor, gnd * 0.7 + hor * 0.3, gnd]
        env = np.stack([np.interp(t, keys, [v[ch] for v in vals]) for ch in range(3)], -1).astype(np.float32)
        env = np.clip(env + 0.06 * np.sin(rx * 7)[..., None] * (1 - t[..., None]), 0, 1)
        out = env * 0.92 + (sp ** 90)[..., None] * 1.0 + fres[..., None] * rc * 0.35
    elif mat == "matte":
        out = c * (0.32 + 0.78 * diff)[..., None] + (sp ** 6)[..., None] * 0.05 + fres[..., None] * c * 0.15
    elif mat == "glass":
        base = bg[y0:y1, x0:x1] if bg is not None else c
        if bg is not None:
            sh, sw = bg.shape[:2]
            yy = np.clip((np.arange(y0, y1)[:, None] + ny * (y1 - y0) * 0.18).astype(int), 0, sh - 1)
            xx = np.clip((np.arange(x0, x1)[None, :] + nx * (x1 - x0) * 0.18).astype(int), 0, sw - 1)
            base = bg[yy, xx]
        out = base * 0.55 + c * 0.35 * (0.5 + 0.5 * diff)[..., None] + (sp ** 120)[..., None] * 1.2 + fres[..., None] * 0.55
    elif mat == "iridescent":  # hue from a smooth function of the normal (no swirl where the normal faces the camera)
        hue = 0.62 * (1 - nz) + 0.22 * nx - 0.12 * ny
        irid = 0.5 + 0.5 * np.stack([np.cos(6.283 * (hue + o)) for o in (0.0, 0.33, 0.67)], -1)
        out = (c * 0.45 + irid * 0.45) * (0.35 + 0.75 * diff)[..., None] + (sp ** 70)[..., None] * 0.95 + fres[..., None] * irid * 0.6
    else:  # glossy
        out = c * (0.16 + 0.95 * diff)[..., None] + (sp ** 55)[..., None] * 0.95 + (sp ** 8)[..., None] * 0.08 + fres[..., None] * rc * 0.55
    out = np.clip(out, 0, 1)
    sub = rgb[y0:y1, x0:x1]
    a = cov[..., None]
    rgb[y0:y1, x0:x1] = sub * (1 - a) + out * a


def _bg_mesh(w, h, pal, seed, dark=0.0, warp=1.0):
    rng = np.random.default_rng(seed)
    pts = []
    for i in range(5):
        pts.append([float(rng.uniform(0.0, 1.0)), float(rng.uniform(0.0, 1.0)), pal[i % (len(pal) - 1)], float(rng.uniform(0.28, 0.48))])
    base = pal[-1]
    m = paint({"mesh": pts, "base": base, "warp": warp, "seed": seed}, w, h)[..., :3]
    if dark:
        m = m * (1 - dark)
    return m


def _art_mesh(g, w, h, pal, seed):
    rgb = _bg_mesh(w, h, pal, seed, warp=g.get("warp", 1.4))
    X, Y = _grid(w, h)
    # soft light from a corner
    rng = np.random.default_rng(seed + 1)
    lx, ly = rng.uniform(0.1, 0.9), rng.uniform(0.0, 0.4)
    l = np.exp(-(((X / w - lx) ** 2 + (Y / h - ly) ** 2) / 0.12))
    rgb = np.clip(rgb + l[..., None] * 0.12, 0, 1)
    return rgb


def _art_orbs(g, w, h, pal, seed):
    rng = np.random.default_rng(seed)
    rgb = _bg_mesh(w, h, pal, seed, dark=0.35 if luma(pal[-1]) < 0.5 else 0.0, warp=1.0)
    X, Y = _grid(w, h)
    m = min(w, h)
    n = g.get("n", 3)
    mats = g.get("materials", ["glossy", "chrome", "glass", "iridescent", "matte"])
    balls = []
    for i in range(n):
        R = m * (0.32 if i == 0 else rng.uniform(0.1, 0.2))
        cx = w * (0.5 + rng.uniform(-0.2, 0.2)) if i == 0 else rng.uniform(0.12, 0.88) * w
        cy = h * (0.52 + rng.uniform(-0.1, 0.1)) if i == 0 else rng.uniform(0.15, 0.85) * h
        balls.append((R, cx, cy, pal[i % (len(pal) - 1)], mats[(i + seed) % len(mats)]))
    floor_y = h * 0.92
    bg = rgb.copy()
    for R, cx, cy, col, mat in sorted(balls, key=lambda b: b[0]):
        # contact shadow
        _soft_disc(rgb, X, Y, cx + R * 0.25, cy + R * 0.95, R * 0.9, R * 0.28, "#000000", 0.35, 0.9)
        _shade_ball(rgb, X, Y, cx, cy, R, col, mat, rim=pal[(balls.index((R, cx, cy, col, mat)) + 1) % (len(pal) - 1)], bg=bg)
    return rgb


def _art_torus(g, w, h, pal, seed):
    rgb = _bg_mesh(w, h, pal, seed, dark=0.45 if luma(pal[-1]) < 0.5 else 0.05)
    X, Y = _grid(w, h)
    m = min(w, h)
    cx, cy = w * 0.5, h * 0.5
    Rt, r, t = m * 0.3, m * 0.12, g.get("tilt", 0.62)
    px, py = X - cx, (Y - cy) / t
    q = np.hypot(px, py)
    d = q - Rt
    inside = np.abs(d)
    cov = np.clip((r - inside) * t + 0.5, 0, 1)
    hgt = np.sqrt(np.clip(r * r - d * d, 0, None))
    ux, uy = px / np.maximum(q, 1e-3), py / np.maximum(q, 1e-3)
    nx, ny, nz = ux * d / r, uy * d / r * t, hgt / r
    nn = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    _soft_disc(rgb, X, Y, cx + m * 0.05, cy + m * 0.3, Rt * 1.1, r * 0.8, "#000000", 0.3, 1.0)
    _shade_normals(rgb, 0, h, 0, w, nx / nn, ny / nn, nz / nn, cov, pal[0], g.get("material", "chrome" if seed % 2 else "iridescent"), rim=pal[1])
    if g.get("ball", True):
        _shade_ball(rgb, X, Y, cx + Rt * 0.95, cy - Rt * 0.55, m * 0.08, pal[1], "glossy", rim=pal[2])
    return rgb


def _art_blob(g, w, h, pal, seed):
    rng = np.random.default_rng(seed)
    rgb = _bg_mesh(w, h, pal, seed + 3, dark=0.5 if luma(pal[-1]) < 0.5 else 0.0)
    X, Y = _grid(w, h)
    m = min(w, h)
    # metaballs from gaussian kernels: smooth everywhere (no spikes at the centres -> no rainbow specks)
    f = np.zeros((h, w), np.float32)
    for i in range(g.get("n", 5)):
        cx, cy = w * rng.uniform(0.32, 0.68), h * rng.uniform(0.3, 0.7)
        rr = m * rng.uniform(0.1, 0.16)
        f += np.exp(-((X - cx) ** 2 + (Y - cy) ** 2) / (2 * rr * rr)).astype(np.float32)
    thr = 0.42
    ins = f - thr
    gfy, gfx = np.gradient(f)
    cov = np.clip(ins / (np.sqrt(gfx * gfx + gfy * gfy) + 1e-6) + 0.5, 0, 1)
    hgt = np.sqrt(np.clip(ins, 0, None) / max(1e-6, float(f.max()) - thr)) * m * 0.3
    hgt = _gblur_np(hgt, m * 0.004)
    gy, gx = np.gradient(hgt)
    nx, ny, nz = -gx, -gy, np.ones_like(gx)
    nn = np.sqrt(nx * nx + ny * ny + nz * nz)
    _shade_normals(rgb, 0, h, 0, w, nx / nn, ny / nn, nz / nn, cov, pal[0], g.get("material", "iridescent"), rim=pal[1], bg=rgb.copy())
    return rgb


def _art_landscape(g, w, h, pal, seed):
    mood = g.get("mood", ["dusk", "alpine", "night", "day"][seed % 4])
    skies = {"dusk": ["#2B1B4E", "#8E4E8F", "#F59E7A", "#FFD3A5"], "day": ["#2F6FD0", "#7DB7F5", "#D6EBFF"],
             "night": ["#04050C", "#0E1430", "#26315E"], "alpine": ["#3E86D6", "#8CC0F0", "#E3F1FD"]}
    lands = {"dusk": ["#5A3A6E", "#3B2552", "#24173A", "#140C24"], "day": ["#7FA7C9", "#4F7C9E", "#2F5574", "#183247"],
             "night": ["#1A2246", "#121935", "#0B1026", "#05081A"], "alpine": ["#DCE8F5", "#8FA7BF", "#4E6A85", "#22364A"]}
    sky, land = skies[mood], lands[mood]
    X, Y = _grid(w, h)
    t = Y / h
    c, p = _stops(sky)
    rgb = _ramp(np.clip(t / 0.62, 0, 1), c, p)[..., :3].copy()
    rng = np.random.default_rng(seed)
    if mood == "night":
        n = int(w * h / 900)
        sx, sy = rng.uniform(0, w, n), rng.uniform(0, h * 0.6, n)
        for x_, y_ in zip(sx, sy):
            xi, yi = int(x_), int(y_)
            rgb[yi, xi] = np.clip(rgb[yi, xi] + rng.uniform(0.3, 1.0), 0, 1)
    sun = {"dusk": ("#FFE2B0", 0.66, 0.44, 0.075), "day": ("#FFFFFF", 0.78, 0.18, 0.05), "night": ("#F4F1E1", 0.72, 0.2, 0.045),
           "alpine": ("#FFFFFF", 0.2, 0.16, 0.04)}[mood]
    scx, scy, sr = sun[1] * w, sun[2] * h, sun[3] * w
    glow = np.exp(-(((X - scx) ** 2 + (Y - scy) ** 2) / (sr * 5) ** 2))
    rgb = np.clip(rgb + glow[..., None] * _f3(sun[0]) * 0.45, 0, 1)
    _soft_disc(rgb, X, Y, scx, scy, sr, sr, sun[0], 1.0, 2.0 / sr)
    n_layers = len(land)
    for i in range(n_layers):
        base = h * (0.5 + 0.12 * i)
        amp = h * (0.2 - 0.03 * i) * (1.3 if mood == "alpine" and i == 0 else 1.0)
        ridge = _fbm1(w, seed * 7 + i, octaves=6, base=3 + i)
        if mood == "alpine" and i < 2:
            ridge = np.abs(ridge) * 2 - 0.6  # sharper peaks
        yr = base - amp * ridge
        col = _f3(land[i])
        inside = np.clip(Y - yr[None, :] + 0.5, 0, 1)
        depth = np.clip((Y - yr[None, :]) / (h * 0.25), 0, 1)
        shade = col * (1.0 - 0.25 * depth[..., None])
        if mood == "alpine" and i == 0:
            snow = np.clip(1 - (Y - yr[None, :]) / (h * 0.09), 0, 1)
            slope = np.gradient(yr)[None, :]
            lit = np.clip(0.5 + slope * 0.08, 0.55, 1.0)
            shade = shade * (1 - snow[..., None]) + (np.array([0.96, 0.97, 1.0]) * lit[..., None]) * snow[..., None]
        haze = np.clip(1 - depth * 3, 0, 1)[..., None] * (0.25 if i else 0.15)
        shade = shade * (1 - haze) + rgb * haze
        rgb = rgb * (1 - inside[..., None]) + shade * inside[..., None]
        # mist band at the foot of each layer
        mist = np.exp(-((Y - (base + h * 0.06)) / (h * 0.05)) ** 2) * 0.18
        rgb = np.clip(rgb + mist[..., None] * _f3(sky[-1]) * (1 if i < n_layers - 1 else 0), 0, 1)
    if g.get("clouds", mood in ("alpine", "day")):
        for i in range(5):
            cx_, cy_ = rng.uniform(0, w), rng.uniform(h * 0.15, h * 0.55)
            _soft_disc(rgb, X, Y, cx_, cy_, w * rng.uniform(0.08, 0.2), h * rng.uniform(0.03, 0.06), "#FFFFFF", 0.55, 1.0)
    return rgb


def _art_waves(g, w, h, pal, seed):
    rng = np.random.default_rng(seed)
    X, Y = _grid(w, h)
    top = _f3(pal[-1])
    rgb = np.empty((h, w, 3), np.float32)
    rgb[...] = top * 0.9
    n = g.get("n", 5)
    cols = [pal[i % (len(pal) - 1)] for i in range(n)]
    for i in range(n):
        f1, f2 = rng.uniform(0.6, 1.4), rng.uniform(1.5, 3.0)
        p1, p2 = rng.uniform(0, 6.28, 2)
        yb = h * (0.22 + 0.15 * i) + h * 0.08 * np.sin(2 * np.pi * f1 * X[0] / w + p1) + h * 0.03 * np.sin(2 * np.pi * f2 * X[0] / w + p2)
        inside = np.clip(Y - yb[None, :] + 0.5, 0, 1)
        c0 = _f3(cols[i])
        c1 = _f3(mix(cols[(i + 1) % n], "#000000", 0.25))
        depth = np.clip((Y - yb[None, :]) / (h * 0.35), 0, 1)[..., None]
        band = c0 * (1 - depth) + c1 * depth
        rim = np.exp(-((Y - yb[None, :]) / (h * 0.012)) ** 2)[..., None] * 0.55
        band = np.clip(band + rim, 0, 1)
        shadow = np.clip(1 - (yb[None, :] - Y) / (h * 0.06), 0, 1) * (Y < yb[None, :]) * 0.25
        rgb = rgb * (1 - shadow[..., None])
        rgb = rgb * (1 - inside[..., None]) + band * inside[..., None]
    return rgb


def _art_type(g, w, h, pal, seed):
    rgb = _bg_mesh(w, h, pal, seed, warp=1.3)
    im = _to_img(rgb)
    words = ["FLOW", "NOVA", "AURA", "LOOP", "2026", "BOLD", "ECHO", "PULSE"]
    word = g.get("title", words[seed % len(words)])
    d = ImageDraw.Draw(im)
    f = font("Inter Black", h * 0.62)
    tw = f.getlength(word)
    sz = h * 0.62 * min(1.25, (w * 1.08) / max(tw, 1))
    f = font("Inter Black", sz)
    d.text((-w * 0.03, h * 1.02), word, font=f, fill=(255, 255, 255, 235), anchor="ls")
    lab = g.get("sub", "VOL. %02d" % (seed % 40 + 1))
    f2 = font("Inter SemiBold", max(8, h * 0.07))
    d.text((w * 0.06, h * 0.08), lab, font=f2, fill=(255, 255, 255, 220), anchor="la")
    r = h * 0.06
    d.ellipse([w * 0.94 - 2 * r, h * 0.08, w * 0.94, h * 0.08 + 2 * r], outline=(255, 255, 255, 200), width=max(1, int(h * 0.008)))
    return np.asarray(im.convert("RGB"), np.float32) / 255.0


def _art_device(g, w, h, pal, seed):
    finishes = {"titanium": ("#9A9AA0", "#D6D6DA", "#6E6E74"), "orange": ("#C4561E", "#F08A4B", "#8E3A10"),
                "blue": ("#2C3A55", "#4E6185", "#1A2234"), "black": ("#232327", "#3E3E44", "#121214"), "white": ("#E6E6EA", "#FFFFFF", "#BDBDC4")}
    names = list(finishes)
    fin = finishes[g.get("finish", names[seed % len(names)])]
    dark_bg = g.get("dark", True)
    X, Y = _grid(w, h)
    t = Y / h
    if dark_bg:
        rgb = (np.array([0.11, 0.11, 0.13]) * (1 - t[..., None]) + np.array([0.03, 0.03, 0.04]) * t[..., None]).astype(np.float32)
    else:
        rgb = (np.array([0.95, 0.95, 0.96]) * (1 - t[..., None]) + np.array([0.84, 0.84, 0.87]) * t[..., None]).astype(np.float32)
    S = 3
    pw, ph = min(w * 0.5, h * 0.95 * 0.49), min(h * 0.95, w * 0.5 / 0.49)
    big = Image.new("RGBA", (int(w * S), int(h * S)), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    x0, y0 = (w - pw) / 2 * S, (h - ph) / 2 * S + h * 0.06 * S
    rad = pw * 0.17 * S
    body = [x0, y0, x0 + pw * S, y0 + ph * S]
    # body gradient
    gw, gh = int(pw * S), int(ph * S)
    grad = paint({"linear": [fin[2], fin[1], fin[0], fin[2]], "stops": [0, 0.3, 0.75, 1], "angle": 0}, gw, gh)
    noise = np.random.default_rng(seed).normal(0, 0.012, (gh, 1)).astype(np.float32)
    grad[..., :3] = np.clip(grad[..., :3] + noise[..., None][:, :, 0:1] if False else grad[..., :3] + noise[:, None, :], 0, 1)
    gimg = Image.fromarray((grad * 255).astype(np.uint8), "RGBA")
    mask = Image.new("L", (gw, gh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, gw - 1, gh - 1], radius=rad, fill=255)
    # rim
    d.rounded_rectangle(body, radius=rad, fill=rgba(mix(fin[2], "#000000", 0.3)))
    big.paste(gimg, (int(x0), int(y0)), mask)
    d.rounded_rectangle([b + (o * S * pw * 0.012) for b, o in zip(body, (1, 1, -1, -1))], radius=rad * 0.97, outline=rgba(alpha(fin[1], 0.9)), width=max(1, int(S * pw * 0.008)))
    # camera bump
    bs = pw * 0.46 * S
    bx, by = x0 + pw * S * 0.06, y0 + pw * S * 0.06
    d.rounded_rectangle([bx, by, bx + bs, by + bs], radius=bs * 0.26, fill=rgba(alpha(mix(fin[0], "#ffffff", 0.08), 1.0)),
                        outline=rgba(mix(fin[1], "#ffffff", 0.3)), width=max(1, int(S * pw * 0.006)))
    lr = bs * 0.2
    for (lx, ly) in ((0.28, 0.28), (0.28, 0.72), (0.72, 0.5)):
        cx, cy = bx + bs * lx, by + bs * ly
        d.ellipse([cx - lr * 1.12, cy - lr * 1.12, cx + lr * 1.12, cy + lr * 1.12], fill=rgba(mix(fin[2], "#000000", 0.35)))
        d.ellipse([cx - lr, cy - lr, cx + lr, cy + lr], fill=(196, 198, 204, 255))
        d.ellipse([cx - lr * 0.82, cy - lr * 0.82, cx + lr * 0.82, cy + lr * 0.82], fill=(14, 14, 20, 255))
        d.ellipse([cx - lr * 0.55, cy - lr * 0.55, cx + lr * 0.55, cy + lr * 0.55], fill=(30, 28, 52, 255))
        d.ellipse([cx - lr * 0.3, cy - lr * 0.3, cx + lr * 0.3, cy + lr * 0.3], fill=(52, 60, 110, 255))
        d.ellipse([cx - lr * 0.42, cy - lr * 0.5, cx - lr * 0.12, cy - lr * 0.22], fill=(255, 255, 255, 170))
    fr = lr * 0.35
    d.ellipse([bx + bs * 0.72 - fr, by + bs * 0.18 - fr, bx + bs * 0.72 + fr, by + bs * 0.18 + fr], fill=(250, 240, 215, 255))
    d.ellipse([bx + bs * 0.72 - fr * 0.5, by + bs * 0.82 - fr * 0.5, bx + bs * 0.72 + fr * 0.5, by + bs * 0.82 + fr * 0.5], fill=(20, 20, 24, 255))
    small = big.resize((w, h), Image.LANCZOS)
    ang = g.get("rot", (-14, 10, -6, 12)[seed % 4])
    if ang:
        small = small.rotate(ang, Image.BICUBIC, center=(w / 2, h / 2 + h * 0.06))
    # shadow
    a = np.asarray(small.getchannel("A"), np.float32) / 255.0
    sh = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(min(w, h) * 0.04)), np.float32) / 255.0
    sh = np.roll(sh, int(h * 0.04), axis=0)
    rgb = rgb * (1 - sh[..., None] * (0.55 if dark_bg else 0.3))
    arr = np.asarray(small, np.float32) / 255.0
    rgb = rgb * (1 - arr[..., 3:4]) + arr[..., :3] * arr[..., 3:4]
    return rgb


def _art_city(g, w, h, pal, seed):
    rng = np.random.default_rng(seed)
    X, Y = _grid(w, h)
    t = Y / h
    c, p = _stops(["#070A1E", "#1B1240", "#4A1F5C", "#8A3A4F"])
    rgb = _ramp(t, c, p)[..., :3].copy()
    # skyline
    x = 0
    while x < w:
        bw = rng.uniform(0.04, 0.1) * w
        bh = rng.uniform(0.15, 0.5) * h
        inside = (X >= x) & (X < x + bw) & (Y > h - bh)
        rgb[inside] = rgb[inside] * 0.25 + np.array([0.03, 0.03, 0.07]) * 0.75
        for _ in range(int(bw * bh / 260)):
            wx, wy = rng.uniform(x + 2, x + bw - 2), rng.uniform(h - bh + 3, h - 2)
            if rng.random() < 0.45:
                xi, yi = int(wx), int(wy)
                rgb[yi:yi + 2, xi:xi + 2] = np.array([1.0, 0.85, 0.55]) * rng.uniform(0.5, 1.0)
        x += bw + rng.uniform(0, 0.01) * w
    img = _to_img(rgb).convert("RGBA")
    cols = ["#FFB347", "#FF6B6B", "#FFD166", "#FF8FAB", "#7FDBFF", "#B39DFF"]
    for lvl, (nn, blur) in enumerate(((22, 0.03), (12, 0.012))):
        lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        dd = ImageDraw.Draw(lay)
        for _ in range(nn):
            r = rng.uniform(0.02, 0.07 if lvl == 0 else 0.035) * min(w, h) * 2
            cx, cy = rng.uniform(0, w), rng.uniform(h * 0.2, h * 1.0)
            col = rgba(cols[int(rng.integers(0, len(cols)))])
            a = int(rng.uniform(70, 170))
            dd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col[:3] + (a,), outline=col[:3] + (min(255, a + 60),), width=max(1, int(r * 0.08)))
        img.alpha_composite(_blur_rgba(lay, blur * min(w, h) * 2))
    return np.asarray(img.convert("RGB"), np.float32) / 255.0


def _art_geo(g, w, h, pal, seed):
    rng = np.random.default_rng(seed)
    bgc = pal[-1] if luma(pal[-1]) > 0.5 else mix(pal[0], "#ffffff", 0.75)
    im = Image.new("RGBA", (w * 2, h * 2), rgba(bgc))
    d = ImageDraw.Draw(im)
    W2, H2 = w * 2, h * 2
    m = min(W2, H2)
    shapes = ["circle", "half", "rect", "quarter", "stripes"]
    for i in range(5):
        col = pal[i % (len(pal) - 1)]
        sh = shapes[(seed + i) % len(shapes)]
        cx, cy = rng.uniform(0.15, 0.85) * W2, rng.uniform(0.15, 0.85) * H2
        r = m * rng.uniform(0.15, 0.32)
        if sh == "circle":
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
        elif sh == "half":
            d.pieslice([cx - r, cy - r, cx + r, cy + r], 180, 360, fill=col)
        elif sh == "rect":
            d.rectangle([cx - r * 0.7, cy - r, cx + r * 0.7, cy + r], fill=col)
        elif sh == "quarter":
            d.pieslice([cx - r, cy - r, cx + r, cy + r], 0, 90, fill=col)
        else:
            for j in range(5):
                d.rectangle([cx - r, cy - r + j * r * 0.42, cx + r, cy - r + j * r * 0.42 + r * 0.18], fill=col)
    im = im.resize((w, h), Image.LANCZOS)
    rgb = np.asarray(im.convert("RGB"), np.float32) / 255.0
    X, Y = _grid(w, h)
    rgb = np.clip(rgb * (0.92 + 0.12 * (1 - Y / h))[..., None], 0, 1)
    return rgb


ART_KINDS = {"mesh": _art_mesh, "orbs": _art_orbs, "torus": _art_torus, "blob": _art_blob, "landscape": _art_landscape,
             "waves": _art_waves, "type": _art_type, "device": _art_device, "city": _art_city, "geo": _art_geo}


def art_image(g, wp, hp, k=1.0):
    """Procedural "real content" image (RGBA PIL) of wp x hp px. g = {"kind", "seed", "palette", "title", "sub",
    "label", "grain", "dim", ...}. kinds: mesh orbs torus blob landscape waves type device city geo."""
    kind = g.get("kind", "mesh")
    seed = int(g.get("seed", 0))
    pal = _pal(g, seed)
    fn = ART_KINDS.get(kind)
    if fn is None:
        raise ValueError(f"unknown art kind {kind!r} (known: {', '.join(ART_KINDS)})")
    # draw at a capped working size, then resize (procedural content is smooth)
    wk, hk = int(wp), int(hp)
    sc = min(1.0, 1400.0 / max(wk, hk))
    ww, hh = max(8, int(wk * sc)), max(8, int(hk * sc))
    rgb = fn(g, ww, hh, pal, seed)
    gr = g.get("grain", 0.018)
    if gr:
        rng = np.random.default_rng(seed + 99)
        rgb = np.clip(rgb + rng.normal(0, gr, (hh, ww, 1)).astype(np.float32), 0, 1)
    im = _to_img(rgb)
    if (ww, hh) != (wk, hk):
        im = im.resize((wk, hk), Image.BICUBIC)
    title = g.get("title") if kind != "type" else None
    if title or g.get("label"):
        d = ImageDraw.Draw(im)
        if title:
            ts = g.get("title_size", 0.16) * hk
            fnt = font(g.get("title_font", "Inter Bold"), ts)
            tw = fnt.getlength(title)
            if tw > wk * 0.86:
                fnt = font(g.get("title_font", "Inter Bold"), ts * wk * 0.86 / tw)
            pos = g.get("title_pos", "center")
            if pos == "center":
                d.text((wk / 2, hk / 2), title, font=fnt, fill=(255, 255, 255, 245), anchor="mm")
                if g.get("sub"):
                    d.text((wk / 2, hk / 2 + ts * 0.75), g["sub"].upper(), font=font("Inter SemiBold", ts * 0.18), fill=(255, 255, 255, 200), anchor="mt")
            else:
                d.text((wk * 0.07, hk * 0.9), title, font=fnt, fill=(255, 255, 255, 245), anchor="ls")
                if g.get("sub"):
                    d.text((wk * 0.07, hk * 0.9 - ts * 1.05), g["sub"], font=font("Inter Medium", ts * 0.32), fill=(255, 255, 255, 200), anchor="ls")
        if g.get("label"):
            ls = hk * 0.075
            fnt = font("Inter SemiBold", ls)
            tw = fnt.getlength(g["label"])
            d.rounded_rectangle([wk * 0.05, hk * 0.06, wk * 0.05 + tw + ls * 1.2, hk * 0.06 + ls * 1.9], radius=ls, fill=(0, 0, 0, 110))
            d.text((wk * 0.05 + ls * 0.6, hk * 0.06 + ls * 0.95), g["label"], font=fnt, fill=(255, 255, 255, 240), anchor="lm")
    if g.get("play"):
        d = ImageDraw.Draw(im)
        r = min(wk, hk) * 0.11
        cx, cy = wk / 2, hk / 2
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 70), outline=(255, 255, 255, 200), width=max(1, int(r * 0.06)))
        d.polygon([(cx - r * 0.3, cy - r * 0.42), (cx + r * 0.48, cy), (cx - r * 0.3, cy + r * 0.42)], fill=(255, 255, 255, 240))
    return im


# ------------------------------------------------------------------ app icons and illustrated avatars
APP_PALETTES = {"green": ["#6CF58A", "#17B84A"], "blue": ["#63C9FF", "#0A6CFF"], "indigo": ["#9C8CFF", "#5530F0"],
                "orange": ["#FFC04D", "#FF6A00"], "red": ["#FF7A7A", "#E01E2B"], "pink": ["#FF8AC0", "#F2296E"],
                "teal": ["#62F0D8", "#0A9C8C"], "yellow": ["#FFE36E", "#FFB300"], "purple": ["#D59BFF", "#8A2BE2"],
                "dark": ["#45454C", "#101013"], "white": ["#FFFFFF", "#E4E4EA"], "brand": ["#4DB8FF", "#146EF5"],
                "gray": ["#C9CBD1", "#7E828C"], "black": ["#26262B", "#000000"]}
GLYPH_DEFAULTS = {"chat": ("green", True), "mail": ("blue", False), "music": ("pink", False), "camera": ("gray", False),
                  "play": ("red", True), "video": ("green", False), "folder": ("blue", True), "settings": ("gray", False),
                  "chart": ("indigo", False), "trend": ("teal", False), "bolt": ("yellow", True), "star": ("orange", True),
                  "heart": ("pink", True), "cloud": ("blue", True), "code": ("dark", False), "image": ("white", False),
                  "pin": ("teal", False), "mic": ("red", False), "lock": ("dark", False), "sparkle": ("brand", True),
                  "send": ("blue", False), "bell": ("red", False), "home": ("orange", False), "users": ("indigo", False),
                  "calendar": ("white", False), "photos": ("white", False), "clock": ("black", False), "notes": ("white", False),
                  "weather": ("blue", False), "rocket": ("purple", False), "layers": ("brand", False), "search": ("gray", False)}


def _squircle_cov(n, s, power=5.0):
    """Coverage (n x n) of a superellipse squircle filling size s px (n = s)."""
    X, Y = _grid(n, n)
    a = s / 2.0
    u, v = np.abs(X - a) / a, np.abs(Y - a) / a
    f = u ** power + v ** power
    g = power / a * np.sqrt(u ** (2 * power - 2) + v ** (2 * power - 2)) + 1e-6
    return np.clip((1 - f) / g + 0.5, 0, 1).astype(np.float32)


def app_icon_image(spx, glyph="chat", palette=None, style="glossy", text=None):
    """iOS-style squircle app icon (RGBA PIL, spx px). glyph = ui.ICONS name or calendar/photos/clock/notes/weather;
    text = letters instead of a glyph (e.g. "Ae")."""
    n = max(8, int(round(spx)))
    pal_name, solid = GLYPH_DEFAULTS.get(glyph, ("indigo", False))
    pal = palette or pal_name
    cols = APP_PALETTES[pal] if isinstance(pal, str) else pal
    cv = Cv(n, n, 1.0)
    reg = cv.region(0, 0, n, n, grow=0)
    cov = _squircle_cov(n, n)
    if style == "dark":
        _fill(cv, reg, cov, {"linear": ["#2A2A31", "#0C0C0F"], "angle": 90}, (0, 0, n, n))
    else:
        _fill(cv, reg, cov, {"linear": cols, "angle": 90}, (0, 0, n, n))
    s = n
    white = "#ffffff"
    gcol = white if (luma(cols[-1]) < 0.75 and style != "dark") else ("#1A1A1F" if style != "dark" else cols[0])
    if style == "dark":
        gcol = {"linear": cols, "angle": 45}
    if text:
        draw_text(cv, s / 2, s / 2 + s * 0.02, {"text": text, "size": s * (0.42 if len(text) <= 2 else 0.3), "font": "Inter Bold",
                                                "fill": gcol if style == "dark" else white, "anchor": "mm", "tracking": -2})
    elif glyph == "calendar":
        draw_text(cv, s / 2, s * 0.25, {"text": "WED", "size": s * 0.15, "font": "Inter SemiBold", "fill": "#F2392C", "anchor": "mm", "tracking": 2})
        draw_text(cv, s / 2, s * 0.6, {"text": "10", "size": s * 0.46, "font": "Inter Light", "fill": "#111114", "anchor": "mm", "tracking": -3})
    elif glyph == "photos":
        cols_p = ["#FDB82B", "#F98F1F", "#F2475B", "#C2489F", "#7E5BD8", "#3C8CE7", "#3FC46A", "#B4D335"]
        for i, c in enumerate(cols_p):
            a = math.radians(i * 45 - 90)
            cx, cy = s / 2 + math.cos(a) * s * 0.15, s / 2 + math.sin(a) * s * 0.15
            lay = Cv(n, n, 1.0)
            pts = []
            for j in range(40):
                t = 2 * math.pi * j / 40
                ex, ey = math.cos(t) * s * 0.2, math.sin(t) * s * 0.095
                pts.append((cx + ex * math.cos(a) - ey * math.sin(a), cy + ex * math.sin(a) + ey * math.cos(a)))
            d_poly(lay, pts, alpha(c, 0.82))
            cv.over_cv(lay)
    elif glyph == "clock":
        d_ellipse(cv, (s * 0.16, s * 0.16, s * 0.84, s * 0.84), "#FFFFFF")
        for i in range(12):
            a = math.radians(i * 30)
            d_poly(cv, [(s / 2 + math.cos(a) * s * 0.27, s / 2 + math.sin(a) * s * 0.27), (s / 2 + math.cos(a) * s * 0.3, s / 2 + math.sin(a) * s * 0.3)],
                   "#111114", closed=False, width=s * 0.018)
        d_poly(cv, [(s / 2, s / 2), (s / 2 + s * 0.1, s / 2 - s * 0.12)], "#111114", closed=False, width=s * 0.03)
        d_poly(cv, [(s / 2, s / 2), (s / 2 - s * 0.02, s / 2 + s * 0.22)], "#111114", closed=False, width=s * 0.022)
        d_poly(cv, [(s / 2, s / 2), (s / 2 + s * 0.19, s / 2 + s * 0.1)], "#FF9500", closed=False, width=s * 0.012)
    elif glyph == "notes":
        d_rrect(cv, (0, 0, s, s * 0.28), 0, {"linear": ["#FFE066", "#FFC700"], "angle": 90})
        for i in range(4):
            yy = s * (0.44 + i * 0.13)
            d_rrect(cv, (s * 0.14, yy, s * 0.86, yy + s * 0.012), 0, "#D9D9DE")
        reg2 = cv.region(0, 0, n, n, grow=0)
        cv.a[..., 3] = (cv.a[..., 3].astype(np.float32) * cov).astype(np.uint8)
    elif glyph == "weather":
        d_glow_blob(cv, s * 0.38, s * 0.38, s * 0.2, s * 0.2, "#FFD54F", s * 0.06)
        d_ellipse(cv, (s * 0.22, s * 0.22, s * 0.54, s * 0.54), "#FFD233")
        d_icon(cv, "cloud", s * 0.24, s * 0.28, s * 0.62, "#FFFFFF", fill=True)
    else:
        gs = s * 0.56
        d_icon(cv, glyph, (s - gs) / 2, (s - gs) / 2, gs, gcol, 2.3 if s > 60 else 2.6, fill=solid)
    if style == "glossy":
        lay = Cv(n, n, 1.0)
        _fill(lay, reg, cov, {"linear": ["#FFFFFF38", "#FFFFFF00"], "stops": [0, 0.5], "angle": 90}, (0, 0, n, n))
        cv.over_cv(lay)
    if style in ("glossy", "dark"):
        # inner hairline
        inner = np.clip(cov - _squircle_cov(n, n, 5.0) * 0 - np.pad(_squircle_cov(n - 2, n - 2), 1), 0, 1)
        _fill(cv, reg, inner, "#FFFFFF2E" if style == "dark" else "#FFFFFF40", (0, 0, n, n))
    return cv.image()


def avatar_art_image(dpx, seed, bg=None):
    """Illustrated avatar (no real faces): circle background, shoulders, head, hair style, simple face."""
    rng = random.Random(int(seed) * 7919 + 13)
    S = 4
    D = max(8, int(round(dpx)))
    N = D * S
    im = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    bgc = bg or PASTELS[rng.randrange(len(PASTELS))]
    grad = paint({"linear": [mix(bgc, "#ffffff", 0.25), bgc], "angle": 90}, N, N)
    im = Image.fromarray((grad * 255).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    skin = SKINS[rng.randrange(len(SKINS))]
    hair = HAIRS[rng.randrange(len(HAIRS))]
    shirt = SHIRTS[rng.randrange(len(SHIRTS))]
    style = ["short", "long", "bun", "curly", "buzz", "bob", "fringe", "beanie", "beard"][rng.randrange(9)]
    sk, hr, sh = rgba(skin), rgba(hair), rgba(shirt)
    skd = rgba(mix(skin, "#5a3020", 0.22))
    cx, cy = N * 0.5, N * 0.45
    rx, ry = N * 0.19, N * 0.225
    if style in ("long", "bob"):
        bot = cy + ry * (1.6 if style == "long" else 0.85)
        d.rounded_rectangle([cx - rx * 1.32, cy - ry * 1.05, cx + rx * 1.32, bot], radius=rx * 0.9, fill=hr)
    # shoulders + neck
    d.rounded_rectangle([cx - rx * 0.42, cy + ry * 0.6, cx + rx * 0.42, N * 0.82], radius=rx * 0.2, fill=skd)
    d.ellipse([cx - N * 0.42, N * 0.745, cx + N * 0.42, N * 1.3], fill=sh)
    d.chord([cx - rx * 0.5, N * 0.72, cx + rx * 0.5, N * 0.82], 0, 180, fill=skd)
    if style != "beanie":
        d.ellipse([cx - rx * 1.06, cy - ry * 0.05, cx - rx * 0.8, cy + ry * 0.32], fill=sk)
        d.ellipse([cx + rx * 0.8, cy - ry * 0.05, cx + rx * 1.06, cy + ry * 0.32], fill=sk)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=sk)
    # hair front
    if style in ("short", "long", "bob", "fringe", "bun"):
        d.chord([cx - rx * 1.08, cy - ry * 1.18, cx + rx * 1.08, cy + ry * 0.55], 180, 360, fill=hr)
        if style == "fringe":
            d.polygon([(cx - rx * 0.95, cy - ry * 0.2), (cx + rx * 0.3, cy - ry * 0.55), (cx + rx * 1.0, cy - ry * 0.1), (cx + rx * 1.0, cy - ry * 0.6),
                       (cx - rx * 0.95, cy - ry * 0.65)], fill=hr)
        if style == "short":
            d.polygon([(cx - rx * 1.0, cy - ry * 0.25), (cx - rx * 0.2, cy - ry * 0.62), (cx + rx * 1.0, cy - ry * 0.3), (cx + rx * 1.0, cy - ry * 0.7),
                       (cx - rx * 1.0, cy - ry * 0.7)], fill=hr)
        if style == "bun":
            d.ellipse([cx - rx * 0.45, cy - ry * 1.7, cx + rx * 0.45, cy - ry * 0.95], fill=hr)
    elif style == "curly":
        for i in range(11):
            a = math.radians(180 + i * 18)
            px, py = cx + math.cos(a) * rx * 0.95, cy - ry * 0.25 + math.sin(a) * ry * 0.95
            rr = rx * 0.36
            d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=hr)
    elif style == "buzz":
        d.chord([cx - rx * 1.02, cy - ry * 1.06, cx + rx * 1.02, cy + ry * 0.2], 180, 360, fill=rgba(mix(hair, skin, 0.35)))
    elif style == "beanie":
        bc = rgba(SHIRTS[(rng.randrange(len(SHIRTS)) + 2) % len(SHIRTS)])
        d.chord([cx - rx * 1.12, cy - ry * 1.3, cx + rx * 1.12, cy + ry * 0.2], 180, 360, fill=bc)
        d.rounded_rectangle([cx - rx * 1.14, cy - ry * 0.45, cx + rx * 1.14, cy - ry * 0.12], radius=ry * 0.1, fill=rgba(mix(bc[:3] + (255,), "#000000", 0.15)))
    elif style == "beard":
        d.chord([cx - rx * 1.05, cy - ry * 1.12, cx + rx * 1.05, cy + ry * 0.3], 180, 360, fill=hr)
        d.chord([cx - rx * 0.98, cy - ry * 0.2, cx + rx * 0.98, cy + ry * 1.08], 20, 160, fill=hr)
    # face
    ey = cy + ry * 0.08
    er = rx * 0.085
    ink = (40, 30, 30, 255)
    for sx in (-1, 1):
        ex = cx + sx * rx * 0.38
        d.ellipse([ex - er, ey - er * 1.15, ex + er, ey + er * 1.15], fill=ink)
    if style != "beard":
        d.arc([cx - rx * 0.28, ey + ry * 0.12, cx + rx * 0.28, ey + ry * 0.48], 20, 160, fill=(150, 70, 60, 255), width=max(1, int(rx * 0.07)))
        for sx in (-1, 1):
            bx = cx + sx * rx * 0.62
            d.ellipse([bx - rx * 0.16, ey + ry * 0.16, bx + rx * 0.16, ey + ry * 0.34], fill=(255, 120, 120, 60))
    if rng.random() < 0.22:
        gw = max(1, int(rx * 0.06))
        for sx in (-1, 1):
            ex = cx + sx * rx * 0.38
            d.ellipse([ex - rx * 0.26, ey - rx * 0.24, ex + rx * 0.26, ey + rx * 0.24], outline=(30, 30, 36, 255), width=gw)
        d.line([cx - rx * 0.12, ey, cx + rx * 0.12, ey], fill=(30, 30, 36, 255), width=gw)
    im = im.resize((D, D), Image.LANCZOS)
    cvm = Cv(D, D, 1.0)
    reg = cvm.region(0, 0, D, D, grow=0)
    cov = _cov(np.hypot(reg[2] - D / 2, reg[3] - D / 2) - D / 2)
    a = np.asarray(im).astype(np.float32)
    a[..., 3] = a[..., 3] * cov
    return Image.fromarray(a.astype(np.uint8), "RGBA")


# ------------------------------------------------------------------ light: ribbons, particles, grain, LUTs
def _bezier_path(spec):
    """Display points along a ribbon path: "path" = cubic Bezier control points (4, 7, 10 ...) or
    "points" = smooth curve through points (Catmull-Rom)."""
    out = []
    if spec.get("path"):
        P = [tuple(map(float, p)) for p in spec["path"]]
        for i in range(0, len(P) - 3, 3):
            p0, p1, p2, p3 = P[i:i + 4]
            for j in range(64 + (1 if i + 3 == len(P) - 1 else 0)):
                t = j / 64
                u = 1 - t
                out.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                            u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    else:
        P = [tuple(map(float, p)) for p in spec["points"]]
        P = [P[0]] + P + [P[-1]]
        for i in range(1, len(P) - 2):
            p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
            for j in range(48 + (1 if i == len(P) - 3 else 0)):
                t = j / 48
                t2, t3 = t * t, t * t * t
                out.append(tuple(0.5 * ((2 * p1[c]) + (-p0[c] + p2[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2 +
                                        (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3) for c in (0, 1)))
    return out


def _stroke_layer(W, H, pts, widths, cols, sigma, k):
    """Gradient stroke (per-segment colours, varying width) blurred by sigma display px -> float RGBA (H*k, W*k)."""
    f = max(1.0, min(8.0, sigma * k / 4.0))  # draw + blur at reduced resolution
    s = k / f
    w, h = max(1, int(math.ceil(W * s))), max(1, int(math.ceil(H * s)))
    acc = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(acc)
    for i in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        wd = max(1.0, (widths[i] + widths[i + 1]) / 2 * s)
        c = tuple(int(v) for v in cols[i])
        d.line([(x0 * s, y0 * s), (x1 * s, y1 * s)], fill=c, width=int(round(wd)))
        r = wd / 2
        d.ellipse([x1 * s - r, y1 * s - r, x1 * s + r, y1 * s + r], fill=c)
    if sigma > 0:
        acc = _blur_rgba(acc, sigma * s)
    PW, PH = max(1, int(math.ceil(W * k))), max(1, int(math.ceil(H * k)))
    if (w, h) != (PW, PH):
        acc = acc.convert("RGBa").resize((PW, PH), Image.BILINEAR).convert("RGBA")
    return np.asarray(acc, np.float32) / 255.0


def _p_ribbon(spec, k, path):
    """Light ribbon: wide blurred gradient stroke + bright thin core (display px on a w x h canvas)."""
    W, H = spec.get("w", 1920), spec.get("h", 1080)
    pts = _bezier_path(spec)
    seg = [0.0]
    for i in range(1, len(pts)):
        seg.append(seg[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    L = seg[-1] or 1.0
    t = np.array(seg) / L
    cols, pos = _stops(spec.get("colors", ["#146EF5", "#0099FF", "#A3DCFD"]))
    ramp = _ramp(t, cols, pos)
    taper = spec.get("taper", 0.25)
    prof = np.clip(np.minimum(t, 1 - t) / max(taper, 1e-3), 0, 1) if taper else np.ones_like(t)
    prof = 0.25 + 0.75 * np.sin(prof * math.pi / 2)
    width = spec.get("width", 200)
    op = spec.get("opacity", 1.0)
    base = _stroke_layer(W, H, pts, width * prof, np.clip(ramp * 255, 0, 255), spec.get("blur", 75), k)
    base[..., 3] *= op
    cv = Cv(W, H, k)
    cv.over(0, 0, base)
    core = spec.get("core", {})
    if core is not False:
        core = {} if core is True else core
        cw = core.get("width", 34)
        ccol = core.get("color")
        if ccol:
            cc = np.tile(np.array(rgba(ccol), np.float32), (len(pts), 1))
        else:
            cc = ramp.copy()
            cc[:, :3] = cc[:, :3] + (1 - cc[:, :3]) * core.get("whiten", 0.55)
            cc = cc * 255
        off = core.get("offset", 0.0)
        cpts = pts
        if off:
            cpts = []
            for i, (x, y) in enumerate(pts):
                j0, j1 = max(0, i - 1), min(len(pts) - 1, i + 1)
                dx, dy = pts[j1][0] - pts[j0][0], pts[j1][1] - pts[j0][1]
                n = math.hypot(dx, dy) or 1
                cpts.append((x - dy / n * off, y + dx / n * off))
        lay = _stroke_layer(W, H, cpts, cw * prof, cc, core.get("blur", 15), k)
        lay[..., 3] *= core.get("opacity", 0.9) * op
        cv.over(0, 0, lay)
    return {"img": cv.image(), "display": [W, H], "pad": 0}


def _star_img(spx, color="#ffffff", glow=None, power=2.6, glow_amt=0.9):
    """4-point sparkle (spx px square) with an optional soft glow."""
    n = max(4, int(math.ceil(spx)))
    cv = Cv(n, n, 1.0)
    c = n / 2
    if glow:
        d_glow_blob(cv, c, c, n * 0.12, n * 0.12, alpha(glow, glow_amt), n * 0.12)
    d_poly(cv, _spark_pts(c, c, n * 0.36, power=power), color)
    d_glow_blob(cv, c, c, n * 0.05, n * 0.05, "#ffffff", n * 0.03)
    return cv.image()


def _p_sparkle(spec, k, path):
    s = spec.get("size", 48)
    col, glow = spec.get("color", "#ffffff"), spec.get("glow", "#FFFFFF")
    if spec.get("field"):
        fd = spec["field"]
        W, H = fd.get("w", 1920), fd.get("h", 1080)
        rng = np.random.default_rng(fd.get("seed", 3))
        cv = Cv(W, H, k)
        cols = fd.get("colors", ["#FFFFFF", "#E6E7EA", "#A3DCFD"])
        lo, hi = fd.get("size", [6, 26])
        for i in range(fd.get("n", 40)):
            x, y = rng.uniform(0, W), rng.uniform(0, H)
            sz = lo + (hi - lo) * rng.random() ** 2.2
            c = cols[int(rng.integers(0, len(cols)))]
            if rng.random() < fd.get("stars", 0.45):
                im = _star_img(sz * 2.2 * k, c, glow if sz > (lo + hi) / 2 else None)
                cv.put_image(im, int((x - sz * 1.1) * k), int((y - sz * 1.1) * k), rng.uniform(0.5, 1.0))
            else:
                r = sz * 0.12
                d_glow_blob(cv, x, y, r, r, alpha(c, rng.uniform(0.35, 0.9)), r * rng.choice([0.4, 1.2, 3.0]))
        return {"img": cv.image(), "display": [W, H], "pad": 0}
    W = H = int(math.ceil(s * 2.2))
    star = _star_img(W * k, col, glow, spec.get("power", 2.6))
    info = {"img": star, "display": [W, H], "pad": int((W - s) / 2)}
    b = spec.get("burst")
    if b:
        b = {} if b is True else b
        n, R = b.get("n", 7), b.get("r", 140)
        rng = np.random.default_rng(b.get("seed", 5))
        BW = int(math.ceil(2 * R + W * 1.2))
        cv = Cv(BW, BW, k)
        parts = []
        for i in range(n):
            a = 2 * math.pi * i / n + rng.uniform(-0.3, 0.3)
            rr = R * rng.uniform(0.55, 1.0)
            sc = rng.uniform(0.35, 1.0)
            dx, dy = math.cos(a) * rr, math.sin(a) * rr
            parts.append([round(dx, 1), round(dy, 1), round(sc, 2)])
            im = _star_img(W * sc * k, col, glow)
            cv.put_image(im, int((BW / 2 + dx - W * sc / 2) * k), int((BW / 2 + dy - W * sc / 2) * k))
        info["extra"] = {"burst": cv.image()}
        info["particles"] = parts
    return info


def _p_bokeh(spec, k, path):
    W, H = spec.get("w", 1920), spec.get("h", 1080)
    rng = np.random.default_rng(spec.get("seed", 1))
    levels = spec.get("levels", 3)
    blurs = spec.get("blur", [1.5, 6, 16][:levels] if levels <= 3 else [1.5 * 2.5 ** i for i in range(levels)])
    cols = spec.get("colors", ["#0099FF", "#A3DCFD", "#E6E7EA", "#FFFFFF"])
    lo, hi = spec.get("size", [16, 90])
    n = spec.get("n", 36)
    oa, ob = spec.get("opacity", [0.3, 0.75])
    # r10 ([V] r9 end card: a level-0 pair at sigma 1.5 on r ~40 read as a hard-edged double-ring sprite next to the
    # soft levels): every disc's edge sigma is at least `soft` x its radius; the level's blur still adds depth
    # (the extra blur goes on the disc's tile, so discs already that soft are drawn exactly as before)
    soft = spec.get("soft", 0.14)
    layers, discs = [], []
    for li in range(levels):
        im = Image.new("RGBA", (int(W * k), int(H * k)), (0, 0, 0, 0))
        for i in range(n // levels + (1 if li < n % levels else 0)):
            r = (lo + (hi - lo) * rng.random() ** 1.6) * (0.6 + 0.4 * li / max(1, levels - 1)) * k
            sig = max(blurs[li], soft * r / k)          # this disc's edge sigma (display px)
            extra = math.sqrt(max(0.0, sig * sig - blurs[li] * blurs[li])) * k
            m = r / k + sig * 2.5 if spec.get("inset", True) else 0  # keep discs (and their blur) off the canvas edge
            x, y = rng.uniform(m, max(m + 1, W - m)) * k, rng.uniform(m, max(m + 1, H - m)) * k
            c = rgba(cols[int(rng.integers(0, len(cols)))])
            a = int(255 * rng.uniform(oa, ob))
            # each disc on its own tile, alpha-composited: ImageDraw on an RGBA image replaces pixels, so the
            # highlight used to punch a low-alpha hole into its disc (a dark "donut" centre under Screen) and
            # overlapping discs cut into each other
            bp = int(math.ceil(3 * extra)) if extra > 0.3 else 0
            x0, y0 = int(math.floor(x - r)) - 2 - bp, int(math.floor(y - r)) - 2 - bp
            sz = int(math.ceil(2 * r)) + 5 + 2 * bp
            lx, ly = x - x0, y - y0
            tile = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
            ImageDraw.Draw(tile).ellipse([lx - r, ly - r, lx + r, ly + r], fill=c[:3] + (int(a * 0.6),), outline=c[:3] + (a,),
                                         width=max(1, int(r * spec.get("ring", 0.1))))
            hl = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
            ImageDraw.Draw(hl).ellipse([lx - r * 0.55, ly - r * 0.55, lx + r * 0.15, ly + r * 0.15], fill=(255, 255, 255, int(a * 0.12)))
            tile.alpha_composite(hl)
            if bp:
                tile = _blur_rgba(tile, extra)
            sx, sy = max(0, -x0), max(0, -y0)
            if sx < sz and sy < sz and x0 + sx < im.size[0] and y0 + sy < im.size[1]:
                im.alpha_composite(tile, dest=(x0 + sx, y0 + sy), source=(sx, sy))
            discs.append({"level": li, "x": round(x / k, 1), "y": round(y / k, 1), "r": round(r / k, 1), "sigma": round(sig, 2),
                          "color": "#%02X%02X%02X" % tuple(c[:3]), "alpha": round(a / 255, 3)})
        layers.append(_blur_rgba(im, blurs[li] * k))
    comb = Image.new("RGBA", layers[0].size, (0, 0, 0, 0))
    for l in layers:
        comb.alpha_composite(l)
    return {"img": comb, "display": [W, H], "pad": 0, "extra": {f"b{i}": l for i, l in enumerate(layers)}, "discs": discs}


def _p_noise(spec, k, path):
    """Grain PNG: mode "alpha" (black/white specks with alpha, for normal blending) or "overlay" (grey + noise)."""
    W, H = spec.get("w", 1920), spec.get("h", 1080)
    amt = spec.get("amount", 0.04)
    mode = spec.get("mode", "alpha")
    size = spec.get("size", 1.0)
    PW, PH = int(round(W * k)), int(round(H * k))

    def one(seed):
        rng = np.random.default_rng(seed)
        sw, sh = max(1, int(PW / size)), max(1, int(PH / size))
        if spec.get("mono", True):
            n = rng.normal(0, 1, (sh, sw, 1)).astype(np.float32).repeat(3, 2)
        else:
            n = rng.normal(0, 1, (sh, sw, 3)).astype(np.float32)
        if (sw, sh) != (PW, PH):
            n = np.stack([np.asarray(Image.fromarray(n[..., c], "F").resize((PW, PH), Image.BILINEAR)) for c in range(3)], -1)
        out = np.empty((PH, PW, 4), np.float32)
        if mode == "overlay":
            out[..., :3] = np.clip(0.5 + n * amt, 0, 1)
            out[..., 3] = 1
        else:
            m = n.mean(-1)
            out[..., :3] = (m > 0)[..., None]
            out[..., 3] = np.clip(np.abs(m) * amt * 2.0, 0, 1)
        return Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGBA")
    seed = spec.get("seed", 1)
    info = {"img": one(seed), "display": [W, H], "pad": 0}
    if spec.get("frames"):
        info["extra"] = {f"n{i}": one(seed + 101 * (i + 1)) for i in range(int(spec["frames"]))}
    return info


LUT_LOOKS = {
    "neutral": {},
    "warm-contrast": {"contrast": 0.32, "temp": 0.45, "sat": 1.08, "hi": ["#FFB070", 0.05], "sh": ["#3A1E5A", 0.03]},
    "cool-teal": {"contrast": 0.22, "temp": -0.35, "sat": 1.06, "sh": ["#008C9A", 0.07], "hi": ["#FFC890", 0.035]},
    "punch": {"contrast": 0.4, "sat": 1.2},
    "fade": {"lift": 0.05, "contrast": -0.08, "sat": 0.86},
    "mono": {"sat": 0.0, "contrast": 0.2},
}


def lut_apply(rgb, look):
    """Apply a look dict to float rgb (..., 3) in 0..1."""
    x = rgb.astype(np.float32)
    lift, gamma, gain = look.get("lift", 0.0), look.get("gamma", 1.0), look.get("gain", 1.0)
    x = gain * (x + lift * (1 - x))
    x = np.clip(x, 0, 1) ** (1.0 / gamma)
    tmp = look.get("temp", 0.0)
    if tmp:
        x = x * np.array([1 + 0.08 * tmp, 1 + 0.01 * tmp, 1 - 0.08 * tmp], np.float32)
    tint = look.get("tint", 0.0)
    if tint:
        x = x * np.array([1 + 0.03 * tint, 1 - 0.05 * tint, 1 + 0.03 * tint], np.float32)
    c = look.get("contrast", 0.0)
    if c:
        x = np.clip(x, 0, 1)
        s = x * x * (3 - 2 * x)
        x = x + (s - x) * c * 2.2 if c > 0 else x + (0.5 - x) * (-c)
    L = (0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2])[..., None]
    sat = look.get("sat", 1.0)
    x = L + (x - L) * sat
    for key, wfn in (("sh", lambda l: (1 - l) ** 2), ("hi", lambda l: l ** 2)):
        if look.get(key):
            col, amt = look[key]
            cc = np.array(rgba(col)[:3], np.float32) / 255.0
            x = x + (cc - 0.5) * 2 * amt * wfn(np.clip(L, 0, 1))
    return np.clip(x, 0, 1)


def make_lut(look="neutral", strength=1.0, **over):
    """512x512 RGB PIL image: pixel ((b%8)*64 + r, (b//8)*64 + g) holds the mapped colour of (r, g, b)/63."""
    lk = dict(LUT_LOOKS[look] if isinstance(look, str) else look)
    lk.update(over)
    r = np.arange(64, dtype=np.float32)[None, :] / 63.0
    g = np.arange(64, dtype=np.float32)[:, None] / 63.0
    T = np.zeros((512, 512, 3), np.float32)
    for b in range(64):
        src = np.stack(np.broadcast_arrays(r, g, np.float32(b / 63.0)), -1).astype(np.float32)
        out = lut_apply(src, lk)
        out = src + (out - src) * strength
        T[(b // 8) * 64:(b // 8) * 64 + 64, (b % 8) * 64:(b % 8) * 64 + 64] = out
    return Image.fromarray((np.clip(T, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")


def _p_lut(spec, k, path):
    over = {kk: spec[kk] for kk in ("lift", "gamma", "gain", "sat", "contrast", "temp", "tint", "sh", "hi") if kk in spec}
    im = make_lut(spec.get("look", "neutral"), spec.get("strength", 1.0), **over)
    return {"img": im, "display": [512, 512], "pad": 0, "raw": True}


# ------------------------------------------------------------------ imagery parts
def _p_image(spec, k, path):
    w, h = spec["w"], spec["h"]
    fx = {kk: spec[kk] for kk in ("shadow", "glow") if kk in spec}
    pad = int(math.ceil(max(shadow_pad(shadow_list(fx.get("shadow"))), fx["glow"].get("blur", 24) * 1.5 if fx.get("glow") else 0,
                            spec.get("pad", 0))))
    W, H = w + 2 * pad, h + 2 * pad
    cv = Cv(W, H, k)
    it = dict(spec, t="image", x=0, y=0)
    for kk in ("type", "scale", "mag", "defocus", "chroma", "opacity"):
        it.pop(kk, None)
    _it_image(cv, it, Ctx(w, h, THEMES["dark"], "#000000"), pad, pad)
    return {"img": cv.image(), "display": [W, H], "pad": pad}


def _p_art(spec, k, path):
    g = dict(spec.get("gen") or {})  # {"gen": {...}} or the generator keys at top level
    g.update({kk: v for kk, v in spec.items() if kk not in ("type", "gen", "w", "h", "r", "shadow", "border", "dim", "blur", "scale", "mag", "pad", "overlay")})
    sp = {kk: spec[kk] for kk in ("w", "h", "r", "shadow", "border", "dim", "blur", "pad", "overlay") if kk in spec}
    sp.setdefault("w", 640); sp.setdefault("h", 400)
    sp["gen"] = g
    return _p_image(sp, k, path)


def _p_app_icon(spec, k, path):
    s = spec.get("size", 120)
    sh = spec.get("shadow", True)
    shs = [{"y": s * 0.06, "blur": s * 0.2, "color": "#00000052"}] if sh is True else shadow_list(sh)
    pad = int(math.ceil(max(shadow_pad(shs), 2)))
    W = s + 2 * pad
    cv = Cv(W, W, k)
    im = app_icon_image(s * k, spec.get("glyph", "chat"), spec.get("palette"), spec.get("style", "glossy"), spec.get("text"))
    with_fx(cv, (pad, pad, pad + s, pad + s), {"shadow": shs}, lambda c: c.put_image(im, int(round(pad * k)), int(round(pad * k))))
    return {"img": cv.image(), "display": [W, W], "pad": pad}


def _p_avatar_art(spec, k, path):
    d = spec.get("d", 96)
    ring = spec.get("ring")
    rw = ring[1] if ring else 0
    pad = int(math.ceil(rw + 2 + (shadow_pad(shadow_list(spec.get("shadow"))) if spec.get("shadow") else 0)))
    W = d + 2 * pad
    cv = Cv(W, W, k)

    def dr(c):
        if ring:
            d_ellipse(c, (pad - rw, pad - rw, pad + d + rw, pad + d + rw), ring[0])
        c.put_image(avatar_art_image(d * k, spec.get("seed", 1), spec.get("bg")), int(round(pad * k)), int(round(pad * k)))
    with_fx(cv, (pad - rw, pad - rw, pad + d + rw, pad + d + rw), {"shadow": spec.get("shadow")}, dr)
    return {"img": cv.image(), "display": [W, W], "pad": pad}


def _p_collage(spec, k, path):
    """Wall of tiles (art posters, app icons, avatars) for "real content" backdrops and fans."""
    W, H = spec.get("w", 1920), spec.get("h", 1080)
    cols, rows = spec.get("cols", 6), spec.get("rows", 3)
    gap, r = spec.get("gap", 18), spec.get("r", 22)
    seed = spec.get("seed", 1)
    kinds = spec.get("kinds", ["mesh", "orbs", "landscape", "type", "waves", "torus", "city", "geo", "device", "blob"])
    stagger = spec.get("stagger", 0.0)
    tw = (W - gap * (cols + 1)) / cols
    th = spec.get("tile_h", tw * spec.get("aspect", 1.25))
    cv = Cv(W, H, k)
    rng = random.Random(seed)
    i = 0
    pals = list(PALETTES)
    ctx = Ctx(W, H, THEMES["dark"], "#000")
    for c in range(cols):
        y = gap - (th + gap) * stagger * (c % 2) - rng.uniform(0, th * 0.25 if stagger else 0)
        x = gap + c * (tw + gap)
        while y < H:
            kind = kinds[(i * 7 + seed) % len(kinds)]
            if kind == "app":
                s = tw * 0.62
                bx = (x, y, x + tw, y + th)
                d_rrect(cv, bx, r, "#FFFFFF0D")
                _it_app_icon(cv, {"x": x + (tw - s) / 2, "y": y + (th - s) / 2, "size": s, "glyph": list(GLYPH_DEFAULTS)[(i + seed) % len(GLYPH_DEFAULTS)]}, ctx, 0, 0)
            elif kind == "avatar":
                d_rrect(cv, (x, y, x + tw, y + th), r, PASTELS[i % len(PASTELS)])
                dd = tw * 0.7
                cv.put_image(avatar_art_image(dd * k, seed * 31 + i), int((x + (tw - dd) / 2) * k), int((y + (th - dd) / 2) * k))
            else:
                _it_image(cv, {"x": x, "y": y, "w": tw, "h": th, "r": r, "gen": {"kind": kind, "seed": seed * 13 + i, "palette": pals[(i * 5 + seed) % len(pals)]},
                               "shadow": spec.get("shadow", [{"y": 10, "blur": 30, "color": "#00000059"}])}, ctx, 0, 0)
            y += th + gap
            i += 1
    return {"img": cv.image(), "display": [W, H], "pad": 0}


# ------------------------------------------------------------------ dense screens (real-content density)
def _nav(items, x, y, w, active, T, dark, size=14, gap=40):
    out = []
    for i, (ic, lab) in enumerate(items):
        yy = y + i * gap
        if i == active:
            out.append({"t": "rect", "x": x, "y": yy - gap * 0.38, "w": w, "h": gap * 0.76, "r": 10,
                        "fill": "#FFFFFF14" if dark else "#0B0B100A"})
            out.append({"t": "rect", "x": x - 10, "y": yy - gap * 0.22, "w": 3, "h": gap * 0.44, "r": 2, "fill": "accent-grad-v"})
        out.append({"t": "icon", "name": ic, "x": x + 12, "y": yy - size * 0.6, "size": size * 1.2, "color": "fg" if i == active else "fg2"})
        out.append({"t": "text", "x": x + 12 + size * 2.0, "y": yy, "text": lab, "size": size, "font": "Inter SemiBold" if i == active else "Inter Medium",
                    "fill": "fg" if i == active else "fg2", "anchor": "lm"})
    return out


def screen_spec(preset="analytics", w=1440, h=900, theme="dark", seed=1, title=None):
    """Card spec of a dense app screen (sidebar + header + widgets). Presets: analytics, tasks, calendar."""
    dark = theme == "dark"
    T = THEMES[theme]
    side = 232
    items = []
    fill = "#0E0E15" if dark else "#F7F7FA"
    items.append({"t": "rect", "x": 0, "y": 0, "w": side, "h": h, "fill": "#FFFFFF05" if dark else "#FFFFFF"})
    items.append({"t": "divider", "x": side, "y": 0, "h": h})
    items.append({"t": "app_icon", "x": 24, "y": 26, "size": 34, "glyph": "loop", "palette": "brand", "shadow": []})
    items.append({"t": "text", "x": 70, "y": 43, "text": "Taskloop", "size": 17, "font": "Inter Bold", "anchor": "lm", "tracking": -1})
    items.append({"t": "input", "x": 20, "y": 82, "w": side - 40, "h": 38, "icon": "search", "placeholder": "Search", "button": None, "caret": False,
                  "size": 13, "pill": False, "fill": "#FFFFFF08" if dark else "#F4F4F7"})
    nav = [("home", "Dashboard"), ("chart", "Analytics"), ("check_circle", "Tasks"), ("calendar", "Calendar"), ("users", "Team"),
           ("inbox", "Inbox"), ("settings", "Settings")]
    active = {"analytics": 1, "tasks": 2, "calendar": 3}.get(preset, 0)
    items += _nav(nav, 20, 160, side - 40, active, T, dark)
    items.append({"t": "text", "x": 32, "y": 160 + 7 * 40 + 14, "text": "PROJECTS", "size": 11, "font": "Inter SemiBold", "fill": "fg3", "tracking": 8})
    for i, (c, n) in enumerate([("accent", "Website relaunch"), ("accent2", "Mobile app"), ("#FB7185", "Q3 campaign")]):
        yy = 160 + 7 * 40 + 46 + i * 34
        items.append({"t": "circle", "x": 34, "y": yy - 4, "d": 8, "fill": c})
        items.append({"t": "text", "x": 54, "y": yy, "text": n, "size": 13.5, "fill": "fg2", "anchor": "lm"})
    items.append({"t": "divider", "x": 20, "y": h - 76, "w": side - 40})
    items.append({"t": "avatar", "x": 22, "y": h - 58, "d": 38, "art": True, "seed": seed + 4})
    items.append({"t": "text", "x": 70, "y": h - 46, "text": "Mina Park", "size": 13.5, "font": "Inter SemiBold", "anchor": "lm"})
    items.append({"t": "text", "x": 70, "y": h - 28, "text": "Product lead", "size": 12, "fill": "fg3", "anchor": "lm"})
    X0 = side + 32
    CW = w - X0 - 32
    ttl = title or {"analytics": "Analytics", "tasks": "Sprint board", "calendar": "October 2026"}.get(preset, "Overview")
    items.append({"t": "text", "x": X0, "y": 46, "text": ttl, "size": 26, "font": "Inter Bold", "anchor": "lm", "tracking": -2})
    items.append({"t": "avatar_stack", "x": w - 32 - 300, "y": 28, "d": 34, "n": 4, "seed": seed + 10, "more": 5, "ring": fill})
    items.append({"t": "rect", "x": w - 32 - 116, "y": 26, "w": 116, "h": 40, "r": 12, "fill": "accent-grad"})
    items.append({"t": "icon", "name": "plus", "x": w - 32 - 100, "y": 36, "size": 20, "color": "#FFFFFF", "stroke": 2.4})
    items.append({"t": "text", "x": w - 32 - 72, "y": 46, "text": "New", "size": 15, "font": "Inter SemiBold", "fill": "#FFFFFF", "anchor": "lm"})
    items.append({"t": "icon", "name": "bell", "x": w - 32 - 160, "y": 34, "size": 22, "color": "fg2"})
    items.append({"t": "circle", "x": w - 32 - 143, "y": 32, "d": 8, "fill": "bad"})
    Y0 = 92
    pnl = {"t": "panel", "r": 18, "fill": "#16161F" if dark else "#FFFFFF",
           "border": ["#FFFFFF12" if dark else "#0B0B100F", 1], "shadow": [] if dark else "lift"}
    if preset == "analytics":
        items.append({"t": "tabs", "x": X0, "y": Y0, "h": 38, "items": ["Overview", "Revenue", "Users", "Retention"], "active": 0, "size": 13.5})
        Y1 = Y0 + 58
        kw = (CW - 3 * 20) / 4
        kp = [("Revenue", "$48,920", "+12.4%", "dollar", [3, 4, 3.6, 5, 4.6, 6, 5.8, 7.2]),
              ("Active users", "12,408", "+8.1%", "users", [5, 5.4, 5.1, 6, 6.3, 6.1, 7, 7.4]),
              ("Conversion", "4.62%", "-0.4%", "trend", [6, 5.8, 6.2, 5.6, 5.5, 5.1, 5.3, 5.0]),
              ("Avg. session", "6m 24s", "+3.2%", "clock", [3, 3.3, 3.1, 3.6, 3.8, 3.7, 4.1, 4.3])]
        for i, (lab, val, dl, ic, sp) in enumerate(kp):
            items.append({"t": "kpi", "x": X0 + i * (kw + 20), "y": Y1, "w": kw, "h": 150, "label": lab, "value": val, "delta": dl,
                          "icon": ic, "spark": sp, "fill": pnl["fill"], "border": pnl["border"], "r": 18,
                          "spark_color": "accent-grad" if not dl.startswith("-") else {"linear": ["#FB7185", "#F43F5E"], "angle": 0}})
        Y2 = Y1 + 170
        bw = CW * 0.64
        ch = h - Y2 - 32 - 250
        items.append(dict(pnl, x=X0, y=Y2, w=bw, h=ch, items=[
            {"t": "text", "x": 24, "y": 30, "text": "Revenue over time", "size": 16, "font": "Inter SemiBold", "anchor": "lm"},
            {"t": "text", "x": 24, "y": 54, "text": "Last 12 months", "size": 12.5, "fill": "fg3", "anchor": "lm"},
            {"t": "tabs", "x": bw - 24 - 186, "y": 14, "w": 186, "h": 32, "items": ["1M", "6M", "1Y"], "active": 2, "size": 12},
            {"t": "area_chart", "x": 24, "y": 78, "w": bw - 48, "h": ch - 98, "values": [32, 36, 34, 41, 39, 47, 52, 49, 58, 63, 61, 72],
             "labels": ["Jan", "Mar", "May", "Jul", "Sep", "Nov"], "y_labels": ["$80k", "$60k", "$40k", "$20k", "$0"], "range": [0, 80],
             "label_size": 11.5, "tooltip": {"i": 9, "text": "$63.4k"}}]))
        dx = X0 + bw + 20
        dw = CW - bw - 20
        dd = max(80, min(dw * 0.56, ch - 60 - 4 * 28 - 30))
        items.append(dict(pnl, x=dx, y=Y2, w=dw, h=ch, items=[
            {"t": "text", "x": 24, "y": 30, "text": "Traffic sources", "size": 16, "font": "Inter SemiBold", "anchor": "lm"},
            {"t": "donut", "x": (dw - dd) / 2, "y": 56, "d": dd, "width": max(12, dd * 0.12),
             "segments": [{"v": 46}, {"v": 28}, {"v": 16}, {"v": 10}], "label": "24.8k", "sub": "visits", "gap": 8},
            {"t": "rows", "x": 20, "y": 56 + dd + 10, "w": dw - 40, "row_h": 28, "header": False, "divider": False, "size": 12.5,
             "columns": [{"w": 0.7}, {"w": 0.3, "align": "right"}],
             "rows": [[{"dot": "accent", "text": "Organic"}, "46%"], [{"dot": "accent2", "text": "Direct"}, "28%"],
                      [{"dot": "good", "text": "Referral"}, "16%"], [{"dot": "warn", "text": "Social"}, "10%"]]}]))
        Y3 = Y2 + ch + 20
        th = h - Y3 - 28
        items.append(dict(pnl, x=X0, y=Y3, w=CW, h=th, items=[
            {"t": "text", "x": 24, "y": 28, "text": "Recent deals", "size": 16, "font": "Inter SemiBold", "anchor": "lm"},
            {"t": "badge", "x": CW - 24, "y": 28, "text": "View all", "anchor": "rm", "h": 26, "color": "fg2", "fill": "chip"},
            {"t": "table", "x": 12, "y": 46, "w": CW - 24, "row_h": 44, "size": 13,
             "columns": [{"title": "Customer", "w": 0.3}, {"title": "Status", "w": 0.18}, {"title": "Progress", "w": 0.27},
                         {"title": "Amount", "w": 0.13, "align": "right"}, {"title": "Trend", "w": 0.12}],
             "rows": [[{"avatar": seed + 1, "text": "Northwind Labs", "sub": "Enterprise"}, {"badge": "Won", "color": "good"},
                       {"progress": 1.0}, {"text": "$12,400", "color": "fg"}, {"spark": [2, 3, 2.5, 4, 5, 4.6, 6]}],
                      [{"avatar": seed + 2, "text": "Acme Studio", "sub": "Growth"}, {"badge": "In review", "color": "warn"},
                       {"progress": 0.64}, {"text": "$8,950", "color": "fg"}, {"spark": [3, 2.6, 3.4, 3.1, 4, 4.4, 4.2]}],
                      [{"avatar": seed + 3, "text": "Lumen Health", "sub": "Starter"}, {"badge": "Lost", "color": "bad"},
                       {"progress": 0.22}, {"text": "$2,180", "color": "fg"}, {"spark": [5, 4.2, 4.6, 3.5, 3.2, 2.6, 2.4], "color": "bad"}]]}]))
    elif preset == "tasks":
        items.append({"t": "tabs", "x": X0, "y": Y0, "h": 38, "items": ["Board", "List", "Timeline"], "active": 0, "size": 13.5})
        items.append({"t": "badge", "x": X0 + 300, "y": Y0 + 19, "text": "Sprint 14 · 6 days left", "anchor": "lm", "h": 28, "dot": True, "color": "good"})
        Y1 = Y0 + 58
        ncol = 4 if CW > 1000 else 3
        cw = (CW - (ncol - 1) * 18) / ncol
        cols = [("To do", "#9A9AA8", [{"title": "Draft onboarding emails", "tag": "Marketing", "comments": 3, "due": "Oct 12", "avatars": 2},
                                      {"title": "Audit color tokens for dark mode", "tag": "Design", "comments": 5, "avatars": 1, "image": {"kind": "mesh", "seed": seed + 3, "palette": "candy"}},
                                      {"title": "Set up error tracking", "tag": "Dev", "due": "Oct 15", "avatars": 2},
                                      {"title": "Write release notes for v2.4", "tag": "Docs", "comments": 1, "due": "Oct 18"}]),
                ("In progress", "accent", [{"title": "Redesign pricing page", "tag": "Design", "progress": 0.62, "comments": 8, "avatars": 3,
                                             "image": {"kind": "orbs", "seed": seed + 5, "palette": "brand"}},
                                            {"title": "Sync API for calendar invites", "tag": "Dev", "progress": 0.35, "comments": 2, "due": "Oct 14"},
                                            {"title": "Mobile nav prototype", "tag": "Design", "progress": 0.8, "avatars": 2, "comments": 6}]),
                ("Review", "#FBBF24", [{"title": "Interview 5 power users", "tag": "Research", "comments": 12, "avatars": 2},
                                       {"title": "Fix flaky checkout test", "tag": "Bug", "progress": 0.9, "due": "Today"},
                                       {"title": "Landing page hero video", "tag": "Marketing", "image": {"kind": "landscape", "seed": seed + 1, "mood": "dusk"},
                                        "comments": 7, "avatars": 3}]),
                ("Done", "#34D399", [{"title": "Launch referral program", "tag": "Growth", "comments": 4, "done": True, "avatars": 3},
                                     {"title": "Ship weekly digest email", "tag": "Marketing", "done": True},
                                     {"title": "Migrate billing to Stripe", "tag": "Dev", "done": True, "comments": 9, "avatars": 2},
                                     {"title": "Q3 brand refresh", "tag": "Design", "done": True, "image": {"kind": "geo", "seed": seed + 2, "palette": "peach"}}])][:ncol]
        for i, (tt, ac, cards) in enumerate(cols):
            items.append({"t": "kanban_col", "x": X0 + i * (cw + 18), "y": Y1, "w": cw, "h": h - Y1 - 28, "title": tt, "accent": ac, "cards": cards,
                          "count": len(cards) + (i * 3) % 5})
    else:  # calendar
        days = ["Mon 12", "Tue 13", "Wed 14", "Thu 15", "Fri 16"]
        Y1 = Y0 + 10
        gx = X0 + 56
        gw = CW - 56
        dw = gw / len(days)
        hours = ["9 AM", "10 AM", "11 AM", "12 PM", "1 PM", "2 PM", "3 PM", "4 PM", "5 PM"]
        hh = (h - Y1 - 60 - 28) / len(hours)
        for i, d in enumerate(days):
            items.append({"t": "text", "x": gx + i * dw + dw / 2, "y": Y1 + 22, "text": d, "size": 13.5, "font": "Inter SemiBold" if i == 2 else "Inter Medium",
                          "fill": "accent" if i == 2 else "fg2", "anchor": "mm"})
            items.append({"t": "divider", "x": gx + i * dw, "y": Y1 + 48, "h": h - Y1 - 76})
        for j, hr in enumerate(hours):
            yy = Y1 + 60 + j * hh
            items.append({"t": "text", "x": X0 + 44, "y": yy, "text": hr, "size": 11.5, "fill": "fg3", "anchor": "rm"})
            items.append({"t": "divider", "x": gx, "y": yy, "w": gw, "dash": [3, 5]})
        ev = [(0, 0.3, 1.2, "Design sync", T["accent"]), (0, 3, 1, "1:1 with Jae", T["accent2"]), (1, 1, 2, "Sprint planning", "#FB7185"),
              (1, 5, 1.5, "Customer call", "#34D399"), (2, 0, 1, "Standup", "#FBBF24"), (2, 2.2, 2.6, "Focus: pricing page", T["accent"]),
              (3, 1.5, 1, "Review PRs", T["accent2"]), (3, 4, 2, "Workshop", "#F472B6"), (4, 0.5, 1.5, "Roadmap", "#34D399"), (4, 5.5, 1, "Demo day", "#FB7185"),
              (0, 5, 2, "Write launch brief", "#FBBF24"), (2, 5.5, 1.5, "Hiring panel", T["accent2"]), (3, 6.6, 1.2, "Retro", T["accent"]), (1, 7, 1, "Gym", "#34D399")]
        for (di, st, du, ttl2, c) in ev:
            ex, ey = gx + di * dw + 6, Y1 + 60 + st * hh + 3
            items.append({"t": "rect", "x": ex, "y": ey, "w": dw - 12, "h": du * hh - 6, "r": 10, "fill": alpha(c, 0.22 if dark else 0.14)})
            items.append({"t": "rect", "x": ex, "y": ey, "w": 4, "h": du * hh - 6, "r": [10, 0, 0, 10], "fill": c})
            items.append({"t": "text", "x": ex + 14, "y": ey + 10, "text": ttl2, "size": 13, "font": "Inter SemiBold", "fill": mix(c, "#FFFFFF" if dark else "#000000", 0.45),
                          "max_w": dw - 34})
            if du >= 1:
                items.append({"t": "text", "x": ex + 14, "y": ey + 30, "text": f"{9 + int(st)}:{'30' if st % 1 else '00'}", "size": 11.5, "fill": "fg3"})
            if du >= 1.5:
                items.append({"t": "avatar_stack", "x": ex + 14, "y": ey + du * hh - 38, "d": 22, "n": 3, "seed": di * 3 + int(st), "ring": "surface"})
        ny = Y1 + 60 + 4.4 * hh
        items.append({"t": "rect", "x": gx + 2 * dw - 5, "y": ny - 5, "w": 10, "h": 10, "r": 5, "fill": "bad"})
        items.append({"t": "rect", "x": gx + 2 * dw, "y": ny - 1, "w": dw, "h": 2, "r": 1, "fill": "bad"})
    return {"type": "card", "w": w, "h": h, "radius": 22, "fill": fill, "theme": theme, "clip": True,
            "border": ["#FFFFFF1A" if dark else "#0B0B1014", 1], "shadow": "deep" if dark else "float", "items": items,
            "sheen": False if not dark else {"stops": ["#FFFFFF05", "#FFFFFF00"], "h": 0.3, "line": "#FFFFFF1F"}}


def _screen_card(spec):
    sp = screen_spec(spec.get("preset", "analytics"), spec.get("w", 1440), spec.get("h", 900), spec.get("theme", "dark"),
                     spec.get("seed", 1), spec.get("title"))
    for kk in ("shadow", "radius", "border", "edge_light", "glow", "glass", "noise", "inner_shadow"):
        if kk in spec:
            sp[kk] = spec[kk]
    return sp


def _p_screen(spec, k, path, hook=None):
    return _p_card(_screen_card(spec), k, path, hook)


# ------------------------------------------------------------------ any card item as a standalone part
ITEM_SIZE = {"donut": lambda s: (s.get("d", 160),) * 2, "progress_ring": lambda s: (s.get("d", 160),) * 2,
             "app_icon": lambda s: (s.get("size", 64),) * 2, "icon": lambda s: (s.get("size", 24),) * 2,
             "sparkle": lambda s: (s.get("size", 24),) * 2, "toast": lambda s: (s.get("w", 460), s.get("h", 96)),
             "input": lambda s: (s.get("w", 520), s.get("h", 64)), "kpi": lambda s: (s.get("w", 320), s.get("h", 180)),
             "kanban_col": lambda s: (s.get("w", 340), s.get("h", 900)),
             "checkbox": lambda s: (s.get("size", 24) * 1.6 + (font("Inter Medium", 100).getlength(s["label"]) / 100 * s.get("label_size", s.get("size", 24) * 0.72)
                                                               if s.get("label") else -s.get("size", 24) * 0.6), s.get("size", 24))}


def _item_setup(spec, k):
    """Canvas, item, ctx and draw origin of a standalone item part (shared by _p_item and explode).
    Returns (cv, it, ctx, ox, oy, info) or (None, it, ctx, 0, 0, info) when an auto-sized item draws nothing."""
    t = spec["type"]
    it = dict(spec, t=t, x=0, y=0)
    for kk in ("type", "scale", "mag", "defocus", "chroma", "theme", "pad"):
        it.pop(kk, None)
    T = dict(THEMES[spec.get("theme", "dark")])
    surf = spec.get("surface", T["surface"])
    need = 32
    if t == "checkbox":
        need = max(32, int(spec.get("size", 24) * 1.2))
    elif t in ("donut", "progress_ring"):
        need = max(32, int(spec.get("d", 160) * 0.22))
    elif t == "input" and spec.get("focus"):
        need = max(32, int(spec.get("h", 64) * 0.8))
    elif t == "toast":
        sh = spec.get("shadow", True)
        sh = ("lift-dark" if spec.get("theme", "dark") == "dark" else "float") if sh is True else sh
        need = max(32, int(math.ceil(shadow_pad(shadow_list(sh)))) + 4)
    if spec.get("shadow") and t not in ("toast",):
        need = max(need, int(math.ceil(shadow_pad(shadow_list(spec["shadow"])))) + 4)
    pad = max(spec.get("pad", 0), need)
    if t in ITEM_SIZE or ("w" in spec and "h" in spec):
        w, h = ITEM_SIZE[t](spec) if t in ITEM_SIZE else (spec["w"], spec["h"])
        W, H = int(math.ceil(w + 2 * pad)), int(math.ceil(h + 2 * pad))
        cv = Cv(W, H, k)
        it.setdefault("w", w); it.setdefault("h", h)
        return cv, it, Ctx(w, h, T, surf), pad, pad, {"display": [W, H], "pad": pad}
    # auto size: draw on a large canvas, crop symmetric around the item origin box
    big = Cv(2400, 1400, k, -600, -600)
    ITEMS[t](big, it, Ctx(1200, 800, T, surf), 0, 0)
    a = big.a[..., 3]
    ys, xs = np.nonzero(a > 2)
    if not len(xs):
        return None, it, Ctx(1200, 800, T, surf), 0, 0, {"display": [2 * pad, 2 * pad], "pad": pad}
    x0, x1, y0, y1 = xs.min() / k - 600, (xs.max() + 1) / k - 600, ys.min() / k - 600, (ys.max() + 1) / k - 600
    if spec.get("fixed_box"):  # e.g. checkbox states: crop to a fixed box so on/off PNGs align
        x0, y0, x1, y1 = spec["fixed_box"]
    W, H = int(math.ceil(x1 - x0 + 2 * pad)), int(math.ceil(y1 - y0 + 2 * pad))
    cv = Cv(W, H, k, x0 - pad, y0 - pad)
    return cv, it, Ctx(1200, 800, T, surf), 0, 0, {"display": [W, H], "pad": pad, "origin": [x0 - pad, y0 - pad]}


def _p_item(spec, k, path):
    cv, it, ctx, ox, oy, info = _item_setup(spec, k)
    if cv is None:
        pad = info["pad"]
        return {"img": Image.new("RGBA", (int(2 * pad * k), int(2 * pad * k))), "display": [2 * pad, 2 * pad], "pad": pad}
    ITEMS[spec["type"]](cv, it, ctx, ox, oy)
    return dict(info, img=cv.image())


# ------------------------------------------------------------------ render
PARTS = {"card": _p_card, "pill": _p_card, "cursor": _p_cursor, "ring": _p_ring, "glow": _p_glow, "bg": _p_bg,
         "text": _p_text, "ribbon": _p_ribbon, "image": _p_image, "art": _p_art, "app_icon": _p_app_icon,
         "avatar_art": _p_avatar_art, "sparkle": _p_sparkle, "bokeh": _p_bokeh, "noise": _p_noise, "lut": _p_lut,
         "collage": _p_collage, "screen": _p_screen}
DEFAULT_SCALE = {"bg": 1, "ribbon": 1, "noise": 1, "lut": 1, "bokeh": 1, "collage": 1}


def _post(im, spec, k):
    """defocus / chroma / opacity on a finished part image. Returns (image, extra pad display px)."""
    grow = 0
    dfc = spec.get("defocus", 0)
    if dfc:
        m = int(math.ceil(dfc * 3))
        big = Image.new("RGBA", (im.width + int(2 * m * k), im.height + int(2 * m * k)), (0, 0, 0, 0))
        big.paste(im, (int(m * k), int(m * k)))
        im = _blur_rgba(big, dfc * k)
        grow = m
    ch = spec.get("chroma", 0)
    if ch:
        a = np.asarray(im.convert("RGBa"), np.float32)
        h, w = a.shape[:2]
        half = max(w, h) / 2.0

        def scaled(arr, s):
            img = Image.fromarray(arr.astype(np.float32), "F")
            cx, cy = w / 2, h / 2
            return np.asarray(img.transform((w, h), Image.AFFINE, (1 / s, 0, cx - cx / s, 0, 1 / s, cy - cy / s), Image.BILINEAR))
        sR, sB = 1 + ch * k / half, 1 - ch * k / half
        R, AR = scaled(a[..., 0], sR), scaled(a[..., 3], sR)
        B, AB = scaled(a[..., 2], sB), scaled(a[..., 3], sB)
        A = np.maximum(np.maximum(AR, AB), a[..., 3])
        out = np.stack([R, a[..., 1], B, A], -1)
        im = Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), "RGBa").convert("RGBA")
    op = spec.get("opacity")
    # a number only: bokeh "opacity" is the discs' [min, max] alpha range, not a whole-part opacity (it crashed here)
    if isinstance(op, (int, float)) and op != 1.0 and spec.get("type") not in ("lut",):
        a = np.asarray(im).copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * op).astype(np.uint8)
        im = Image.fromarray(a, "RGBA")
    return im, grow


def render(spec, path, scale=None):
    """Render one part to `path`. Returns {"path", "px":[w,h] PNG pixels, "display":[w,h] display px of the
    whole PNG, "pad": display px of transparent margin, + "tip" (cursor), "<name>": side-file paths for
    glass layers (matte rim fill content shadow), edge-light frames (edge0..), bokeh levels (b0..),
    grain frames (n0..), sparkle burst; "words" for split text; "discs" for bokeh: [{level, x, y, r, sigma,
    color, alpha}] in display px of the canvas}."""
    typ = spec["type"]
    fn = PARTS.get(typ) or (_p_item if typ in ITEMS else None)
    if fn is None:
        raise ValueError(f"unknown part type {typ!r} (parts: {', '.join(sorted(PARTS))}; items: {', '.join(sorted(ITEMS))})")
    k = scale or spec.get("scale") or DEFAULT_SCALE.get(typ, OUT_SCALE)
    if spec.get("mag"):
        k = max(k, math.ceil(spec["mag"] - 1e-6))
    # numeric keys only: bokeh "size" is a [min, max] range (it used to crash this max)
    est = max([v for v in (spec.get("w", 0), spec.get("h", 0), spec.get("size", 0), spec.get("d", 0))
               if isinstance(v, (int, float)) and not isinstance(v, bool)] + [200]) + 300
    k = min(k, MAX_PX / est)
    info = fn(spec, k, path)
    area = info["img"].width * info["img"].height
    if area > MAX_AREA and not info.get("raw") and "scale" not in spec:   # e.g. glow r 1300 at k 2 = 27 MP: draw coarser
        k = k * math.sqrt(MAX_AREA / area) * 0.98
        info = fn(spec, k, path)
    im = info.pop("img")
    if info.pop("raw", False):
        _save(im, path)
        return {"path": os.path.abspath(path), "px": list(im.size), "display": info["display"], "pad": 0}
    im, grow = _post(im, spec, k)
    W, H = info["display"]
    out = {"path": _save(im, path), "px": list(im.size), "display": [W + 2 * grow, H + 2 * grow], "pad": info.get("pad", 0) + grow,
           "scale": k}
    for key in ("tip", "particles", "origin", "discs"):
        if key in info:
            out[key] = info[key]
    if "cap_px" in info:
        out.update({"cap_px": round(info["cap_px"], 2), "size": round(info["size"], 2), "baseline": round(info["baseline"] + grow, 2)})
    for name, ex in (info.get("extra") or {}).items():
        ex2, _ = _post(ex, spec, k) if name != "matte" else (_post(ex, dict(spec, chroma=0, opacity=None), k)[0], 0)
        out[name] = _save(ex2, _side(path, name))
    if info.get("words"):
        ws = []
        for i, wd in enumerate(info["words"]):
            wi, g2 = _post(wd["img"], spec, k)
            p = _save(wi, _side(path, f"w{i}"))
            ws.append({"text": wd["text"], "path": p, "px": list(wi.size), "display": [wd["display"][0] + 2 * g2, wd["display"][1] + 2 * g2],
                       "offset": [round(wd["offset"][0], 2), round(wd["offset"][1], 2)]})
        out["words"] = ws
    return out


def display_size(spec):
    """[w, h] display px of the whole PNG and the cursor tip (or None), for plan checks. Plain cards are computed
    without drawing; other parts are rendered into a temp dir (auto-cropped parts depend on the render scale)."""
    typ = spec["type"]
    if typ == "card" and all(isinstance(spec.get(kk), (int, float)) for kk in ("w", "h")) and not (spec.get("defocus") or spec.get("chroma")):
        shs = shadow_list(spec.get("shadow"))
        pad = int(math.ceil(shadow_pad(shs))) if shs else spec.get("pad", 2)
        pad = max(pad, int(math.ceil(container_pad(spec))), spec.get("pad", 2))
        return [spec["w"] + 2 * pad, spec["h"] + 2 * pad], None
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        info = render(spec, os.path.join(td, "probe.png"))
    return info["display"], info.get("tip")


# ------------------------------------------------------------------ compose: still previews of a frame
def _paste(canvas, im, x, y, opacity=1.0):
    """alpha_composite with clipping (x, y may be negative)."""
    if opacity != 1.0:
        a = np.asarray(im).copy()
        a[..., 3] = (a[..., 3].astype(np.float32) * opacity).astype(np.uint8)
        im = Image.fromarray(a, "RGBA")
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(canvas.width, x + im.width), min(canvas.height, y + im.height)
    if x1 <= x0 or y1 <= y0:
        return
    canvas.alpha_composite(im.crop((x0 - x, y0 - y, x1 - x, y1 - y)), (x0, y0))


def compose(board, out, scale=1.0, workdir=None):
    """Still preview of a frame (display px, default 1920x1080): renders every layer with render() and places it.
    board = {"w", "h", "base": colour, "bg": part spec, "layers": [{"spec": part spec, "at": [cx, cy] centre
    (cursor: the tip) | "xy": [x, y] top-left of the visible part (pad excluded), "name": file stem, "file": side-file key
    to place instead of the main PNG (e.g. "burst", "b1", "edge0"),
    "backdrop": sigma (fake glass: blur what is already on the canvas under the part's matte), "opacity"}]}.
    Part PNGs are kept in workdir (default <out dir>/parts). Returns {name: render info}."""
    W, H = board.get("w", 1920), board.get("h", 1080)
    stem = os.path.splitext(os.path.basename(out))[0]
    wd = workdir or os.path.join(os.path.dirname(os.path.abspath(out)), "parts")
    canvas = Image.new("RGBA", (int(round(W * scale)), int(round(H * scale))), rgba(board.get("base", "#000000")))
    layers = list(board.get("layers", []))
    if board.get("bg"):
        layers.insert(0, {"spec": dict(board["bg"], w=board["bg"].get("w", W), h=board["bg"].get("h", H)), "xy": [0, 0], "name": stem + "_bg"})
    infos = {}
    for i, L in enumerate(layers):
        spec = L["spec"]
        name = L.get("name") or f"{stem}_{i:02d}"
        info = render(spec, os.path.join(wd, name + ".png"))
        infos[name] = info
        im = Image.open(info[L["file"]] if L.get("file") else info["path"]).convert("RGBA")
        dw, dh = info["display"]
        if L.get("file"):  # side files share the main PNG's px-per-display-px
            kx = info["px"][0] / info["display"][0]
            dw, dh = im.width / kx, im.height / kx
        tw, th = max(1, int(round(dw * scale))), max(1, int(round(dh * scale)))
        if (tw, th) != im.size:
            im = im.resize((tw, th), Image.LANCZOS)
        if "at" in L:
            x0, y0 = L["at"][0] - dw / 2, L["at"][1] - dh / 2
            if info.get("tip"):
                x0, y0 = x0 - info["tip"][0], y0 - info["tip"][1]
        else:
            x0, y0 = L["xy"][0] - info["pad"], L["xy"][1] - info["pad"]
        px, py = int(round(x0 * scale)), int(round(y0 * scale))
        if L.get("backdrop") and info.get("matte"):
            m = Image.open(info["matte"]).getchannel("A").resize((tw, th), Image.BILINEAR)
            m2 = Image.new("L", canvas.size, 0)
            m2.paste(m, (px, py))
            blurred = canvas.filter(ImageFilter.GaussianBlur(float(L["backdrop"] * scale)))
            canvas = Image.composite(blurred, canvas, m2)
        _paste(canvas, im, px, py, L.get("opacity", 1.0))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    canvas.convert("RGB").save(out)
    return infos


# ------------------------------------------------------------------ gallery (every part, dark and light)
def _cap(text, x, y, dark=True, size=15, anchor="la"):
    return {"spec": {"type": "text", "text": text, "size": size, "font": "Inter Medium", "fill": "#FFFFFF80" if dark else "#0B0B1080",
                     "pad": 2, "anchor": anchor}, "xy": [x, y], "name": None}


def _widget_board(theme):
    dark = theme == "dark"
    sfx = "d" if dark else "l"
    panel = {"type": "card", "theme": theme, "radius": 24, "fill": "#14141D" if dark else "#FFFFFF",
             "border": {"stops": ["#FFFFFF24", "#FFFFFF08"], "angle": 90, "width": 1} if dark else ["#0B0B100F", 1],
             "shadow": "lift-dark" if dark else "soft"}
    if dark:
        panel["sheen"] = {"stops": ["#FFFFFF08", "#FFFFFF00"], "h": 0.4, "line": "#FFFFFF1C"}
    P = lambda w, h, items, **kw: dict(panel, w=w, h=h, items=items, **kw)
    T = lambda x, y, s, **kw: dict({"t": "text", "x": x, "y": y, "text": s, "size": 15, "font": "Inter SemiBold"}, **kw)
    L = []
    cw = 420
    xs = [84 + i * (cw + 24) for i in range(4)]

    def put(name, spec, x, y):
        L.append({"spec": spec, "xy": [x, y], "name": f"w{sfx}_{name}"})
    # column 1
    put("kpi", {"type": "kpi", "theme": theme, "w": cw, "h": 190, "label": "Monthly revenue", "value": "$48,920", "delta": "+12.4%",
                "icon": "dollar", "spark": [3, 4, 3.6, 5, 4.6, 6, 5.8, 7.2], "fill": panel["fill"], "pad": 24, "menu": True,
                "shadow": None}, xs[0], 60)
    put("area_chart", P(cw, 330, [T(24, 24, "Active users"), T(24, 46, "Last 30 days", size=12.5, font="Inter Medium", fill="fg3"),
                                  {"t": "tabs", "x": cw - 24 - 150, "y": 18, "w": 150, "h": 30, "items": ["7d", "30d", "1y"], "active": 1, "size": 11.5},
                                  {"t": "area_chart", "x": 20, "y": 84, "w": cw - 40, "h": 226, "values": [12, 15, 14, 19, 17, 23, 26, 24, 29, 33, 31, 38],
                                   "labels": ["Sep 1", "Sep 10", "Sep 20", "Sep 30"], "tooltip": {"i": 9, "text": "3,312"}, "grid": 3}]), xs[0], 274)
    put("table", P(cw, 392, [T(24, 24, "Top customers"),
                             {"t": "table", "x": 8, "y": 52, "w": cw - 16, "row_h": 56, "size": 13, "highlight": 1,
                              "columns": [{"title": "Name", "w": 0.58}, {"title": "Status", "w": 0.42, "align": "right"}],
                              "rows": [[{"avatar": 3, "text": "Northwind", "sub": "$12.4k"}, {"badge": "Paid", "color": "good"}],
                                       [{"avatar": 8, "text": "Acme Studio", "sub": "$8.9k"}, {"badge": "Pending", "color": "warn"}],
                                       [{"app": "bolt", "text": "Lumen Health", "sub": "$2.1k"}, {"badge": "Overdue", "color": "bad"}],
                                       [{"avatar": 12, "text": "Polar Labs", "sub": "$6.0k"}, {"badge": "Paid", "color": "good"}],
                                       [{"app": "cloud", "text": "Cirrus", "sub": "$1.2k"}, {"badge": "Trial", "color": "accent"}]]}]), xs[0], 628)
    # column 2
    put("bar_chart", P(cw, 330, [T(24, 24, "Tasks completed"), T(cw - 24, 24, "+18%", fill="good", anchor="ra"),
                                 {"t": "bar_chart", "x": 24, "y": 70, "w": cw - 48, "h": 236, "values": [14, 22, 18, 27, 24, 34, 29],
                                  "labels": ["M", "T", "W", "T", "F", "S", "S"], "highlight": 5, "hlabel": "34", "track_bars": True}]), xs[1], 60)
    put("donut", P(cw, 270, [T(24, 24, "Goals"),
                             {"t": "donut", "x": 24, "y": 64, "d": 176, "value": 0.72, "sub": "of target"},
                             {"t": "progress_ring", "x": 236, "y": 64, "d": 160, "value": 0.45, "width": 14, "label": "45%",
                              "fill": {"conic": ["#FB7185", "#F472B6"], "angle": -100, "stops": [0, 0.47]}},
                             T(316, 240, "Focus time", size=12.5, font="Inter Medium", fill="fg3", anchor="ma")]), xs[1], 414)
    put("checkbox", P(cw, 312, [T(24, 24, "Today"), {"t": "badge", "x": cw - 24, "y": 24, "text": "3 of 5", "anchor": "ra", "h": 24, "size": 12},
                                {"t": "checkbox", "x": 24, "y": 70, "size": 24, "state": "on", "label": "Review Q3 roadmap"},
                                {"t": "checkbox", "x": 24, "y": 116, "size": 24, "state": "on", "label": "Ship onboarding flow"},
                                {"t": "checkbox", "x": 24, "y": 162, "size": 24, "state": "off", "label": "Sync with design"},
                                {"t": "checkbox", "x": 24, "y": 208, "size": 24, "state": "off", "label": "Write release notes"},
                                {"t": "checkbox", "x": 24, "y": 254, "size": 24, "state": "on", "label": "Book user interviews", "done": "dim"}]), xs[1], 708)
    # column 3
    put("kanban_col", {"type": "kanban_col", "theme": theme, "w": cw, "h": 620, "title": "In progress", "accent": "#0099FF", "pad": 24,
                       "fill": "#FFFFFF08" if dark else "#E9E9EF",
                       "cards": [{"title": "Redesign pricing page", "tag": "Design", "progress": 0.62, "comments": 8, "avatars": 3,
                                  "image": {"kind": "orbs", "seed": 5, "palette": "brand"}},
                                 {"title": "Sync API for calendar invites", "tag": "Dev", "progress": 0.35, "comments": 2, "due": "Oct 14"},
                                 {"title": "Interview 5 power users", "tag": "Research", "comments": 12, "avatars": 2}]}, xs[2], 60)
    put("input", {"type": "input", "theme": theme, "w": cw, "h": 64, "value": "Summarize this week's sprint", "focus": True, "icon": "sparkles",
                  "pad": 24}, xs[2], 708)
    put("toast", {"type": "toast", "theme": theme, "w": cw, "h": 88, "title": "Task completed", "sub": "Review Q3 roadmap · just now",
                  "fill": "#1A1A24" if dark else "#FFFFFF", "pad": 40}, xs[2], 800)
    put("badges", P(cw, 104, [{"t": "badge", "x": 20, "y": 20, "text": "Live", "dot": True, "color": "good"},
                              {"t": "badge", "x": 96, "y": 20, "text": "Beta", "color": "accent"},
                              {"t": "badge", "x": 168, "y": 20, "text": "Blocked", "color": "bad", "icon": "x"},
                              {"t": "badge", "x": 270, "y": 20, "text": "Pro", "solid": True, "fill": "accent-grad"},
                              {"t": "tabs", "x": 20, "y": 56, "h": 30, "items": ["Overview", "Activity", "Files"], "active": 0, "style": "underline", "size": 13}]),
        xs[2], 916)
    # column 4
    put("people", P(cw, 200, [T(24, 24, "Team"), {"t": "avatar_stack", "x": 24, "y": 62, "d": 44, "n": 5, "seed": 21, "more": 8},
                              {"t": "tabs", "x": 24, "y": 130, "w": cw - 48, "h": 40, "items": ["Day", "Week", "Month"], "active": 1, "size": 13},
                              {"t": "toggle", "x": cw - 24 - 48, "y": 18, "w": 48, "h": 28, "on": True, "on_fill": "accent-grad"}]), xs[3], 60)
    rows = []
    for i, (n, v, d, sp, ic) in enumerate([("Signups", "2,481", "+9%", [3, 4, 3.5, 5, 6, 5.6, 7], "users"), ("Churn", "1.8%", "-0.3%", [5, 4.6, 4.8, 4, 3.6, 3.7, 3.2], "trend"),
                                           ("MRR", "$92k", "+4%", [4, 4.2, 4.6, 4.5, 5.2, 5.6, 6], "dollar"), ("NPS", "64", "+2", [5, 5.2, 5.1, 5.6, 5.5, 6, 6.2], "star")]):
        y0 = 62 + i * 76
        rows += [{"t": "icon", "name": ic, "x": 24, "y": y0 + 8, "size": 20, "color": "accent", "bg": {"pad": 10, "fill": "chip", "r": 12}},
                 T(78, y0 + 4, n, size=13, font="Inter Medium", fill="fg2"), T(78, y0 + 24, v, size=20),
                 {"t": "sparkline", "x": 230, "y": y0 + 6, "w": 110, "h": 40, "values": sp, "color": "accent-grad" if i != 1 else {"linear": ["#34D399", "#10B981"]}},
                 T(cw - 24, y0 + 18, d, size=13, fill="good", anchor="ra")]
    put("sparklines", P(cw, 380, [T(24, 24, "Metrics")] + rows), xs[3], 284)
    apps = ["chat", "mail", "calendar", "photos", "music", "camera", "weather", "notes", "folder", "settings", "clock", "code"]
    put("apps", P(cw, 332, [T(24, 24, "Integrations"), {"t": "progress", "x": 24, "y": 290, "w": cw - 48, "h": 8, "value": 0.68, "fill": "accent-grad",
                                                         "track": "track"}, T(cw - 24, 270, "68%", size=12, fill="fg3", anchor="rs")] +
        [{"t": "app_icon", "x": 24 + (i % 6) * 64, "y": 66 + (i // 6) * 82, "size": 54, "glyph": g} for i, g in enumerate(apps)]), xs[3], 688)
    return {"bg": {"type": "bg", "base": "#050507" if dark else "#F2F2F5"}, "layers": L}


def gallery(outdir):
    """Render the gallery boards (1920x1080 previews) + every part PNG under outdir/parts."""
    os.makedirs(outdir, exist_ok=True)
    pj = lambda n: os.path.join(outdir, n)
    lime = "#D7FF3A"
    boards = {}
    # 01 materials (dark)
    boards["01_materials_dark"] = {"bg": {"type": "bg", "preset": "black", "grid": {"step": 40, "dot": 1.6, "color": "#FFFFFF12"}}, "layers": [
        {"spec": {"type": "glow", "r": 360, "color": "#0099FF"}, "at": [340, 300], "name": "m_glow1"},
        {"spec": {"type": "glow", "r": 300, "color": "#146EF5", "squash": 0.7}, "at": [620, 420], "name": "m_glow2"},
        {"spec": {"type": "card", "w": 520, "h": 300, "radius": 32, "glass": True, "shadow": [{"y": 30, "blur": 80, "color": "#00000099"}],
                  "edge_light": {"color": lime, "side": "top-left"},
                  "items": [{"t": "icon", "name": "sparkles", "x": 28, "y": 27, "size": 22, "color": lime},
                            {"t": "text", "x": 60, "y": 38, "text": "Ask Taskloop", "size": 18, "font": "Inter SemiBold", "anchor": "lm"},
                            {"t": "text", "x": 28, "y": 78, "text": "Summarize what shipped this sprint and draft the update for #product.",
                             "size": 22, "font": "Inter Medium", "wrap": True, "max_w": 450, "line_h": 1.3},
                            {"t": "input", "x": 22, "y": 214, "w": 476, "h": 62, "placeholder": "Ask anything…", "fill": "#FFFFFF12", "border": ["#FFFFFF26", 1]}]},
         "at": [480, 340], "backdrop": 28, "name": "glass_card"},
        {"spec": {"type": "card", "w": 520, "h": 300, "radius": 28, "fill": "#1D1D2BCC", "border": {"stops": ["#FFFFFF73", "#FFFFFF0D"], "angle": 90, "width": 1.5},
                  "glow": {"color": "#52AEFF4D", "blur": 60}, "sheen": {"stops": ["#FFFFFF12", "#FFFFFF00"], "h": 0.33}, "noise": 0.03,
                  "items": [{"t": "text", "x": 28, "y": 28, "text": "Monthly revenue", "size": 15, "fill": "fg2"},
                            {"t": "text", "x": 28, "y": 92, "text": "$48,920", "size": 44, "font": "Inter SemiBold", "anchor": "ls", "tracking": -1.5},
                            {"t": "badge", "x": 228, "y": 78, "text": "+12.4%", "color": "good", "icon": "arrow_up_right", "anchor": "lm", "h": 26},
                            {"t": "area_chart", "x": 20, "y": 118, "w": 480, "h": 160, "values": [3, 4, 3.6, 5, 4.6, 6, 5.8, 7.2, 6.8, 8.1],
                             "grid": 0, "color": {"linear": ["#52AEFF", "#0099FF"], "angle": 0}}]},
         "at": [1090, 340], "name": "premium_card"},
        {"spec": {"type": "card", "w": 400, "h": 300, "radius": 44, "fill": "#FFFFFF", "border": {"color": "#FFFFFF4D", "width": 5, "align": "outside"},
                  "shadow": "deep",
                  "items": [{"t": "avatar", "x": 30, "y": 30, "d": 52, "art": True, "seed": 7},
                            {"t": "text", "x": 96, "y": 40, "text": "Mina Park", "size": 17, "font": "Inter SemiBold"},
                            {"t": "text", "x": 96, "y": 62, "text": "Shipped 12 tasks today", "size": 13.5, "fill": "fg2"},
                            {"t": "text", "x": 30, "y": 120, "text": "Weekly goal", "size": 14, "fill": "fg2"},
                            {"t": "text", "x": 370, "y": 120, "text": "82%", "size": 14, "font": "Inter SemiBold", "anchor": "ra"},
                            {"t": "progress", "x": 30, "y": 148, "w": 340, "h": 10, "value": 0.82, "fill": "accent-grad", "track": "track"},
                            {"t": "avatar_stack", "x": 30, "y": 214, "d": 40, "n": 4, "seed": 3, "more": 6},
                            {"t": "badge", "x": 370, "y": 234, "text": "On track", "color": "good", "dot": True, "anchor": "rm"}]},
         "at": [1620, 340], "name": "white_hero_card"},
        {"spec": {"type": "card", "w": 360, "h": 230, "radius": 28, "fill": "#FFFFFF05", "border": {"color": "#FFFFFF66", "width": 4, "dash": [28, 18]},
                  "items": [{"t": "icon", "name": "upload", "x": 156, "y": 56, "size": 48, "color": "#FFFFFFCC", "stroke": 1.8},
                            {"t": "text", "x": 180, "y": 140, "text": "Drop files to upload", "size": 18, "font": "Inter SemiBold", "anchor": "ma"},
                            {"t": "text", "x": 180, "y": 170, "text": "PNG, MP4 or PDF up to 2 GB", "size": 13.5, "fill": "fg3", "anchor": "ma"}]},
         "at": [300, 800], "name": "dashed_card"},
        {"spec": {"type": "card", "w": 360, "h": 230, "radius": 28, "fill": "#0E0E15",
                  "border": {"stops": ["#0099FF", "#146EF5", "#A3DCFD"], "angle": 45, "width": 2}, "glow": {"color": "#0099FF40", "blur": 50},
                  "items": [{"t": "icon", "name": "sparkles", "x": 28, "y": 28, "size": 26, "color": "accent-grad"},
                            {"t": "text", "x": 28, "y": 76, "text": "Pro plan", "size": 18, "font": "Inter SemiBold"},
                            {"t": "text", "x": 28, "y": 150, "lines": [[{"text": "$24", "size": 46, "font": "Inter Bold"}, {"text": " /mo", "size": 18, "fill": "fg3"}]],
                             "anchor": "ls", "tracking": -1},
                            {"t": "badge", "x": 332, "y": 32, "text": "Popular", "solid": True, "fill": "accent-grad", "anchor": "ra"},
                            {"t": "text", "x": 28, "y": 186, "text": "Unlimited projects · AI assist", "size": 13.5, "fill": "fg2"}]},
         "at": [720, 800], "name": "gradient_border_card"},
        {"spec": {"type": "card", "w": 360, "h": 230, "radius": 28, "fill": "#0B0B10",
                  "inner_shadow": [{"y": 4, "blur": 14, "color": "#000000CC"}, {"y": -1, "blur": 2, "color": "#FFFFFF12"}],
                  "border": {"stops": ["#FFFFFF08", "#FFFFFF1F"], "angle": 90, "width": 1},
                  "items": [{"t": "text", "x": 28, "y": 30, "text": "Notifications", "size": 16, "font": "Inter SemiBold"},
                            {"t": "text", "x": 28, "y": 86, "text": "Mentions", "size": 15, "fill": "fg2", "anchor": "lm"},
                            {"t": "toggle", "x": 284, "y": 72, "w": 48, "h": 28, "on": True, "on_fill": "accent-grad"},
                            {"t": "divider", "x": 28, "y": 120, "w": 304},
                            {"t": "text", "x": 28, "y": 152, "text": "Weekly digest", "size": 15, "fill": "fg2", "anchor": "lm"},
                            {"t": "toggle", "x": 284, "y": 138, "w": 48, "h": 28, "on": False},
                            {"t": "text", "x": 28, "y": 198, "text": "inner_shadow + rim", "size": 12, "fill": "fg3", "anchor": "lm"}]},
         "at": [1140, 800], "name": "inner_shadow_card"},
        {"spec": {"type": "pill", "w": 250, "h": 60, "fill": {"linear": ["#0099FF", "#146EF5"], "angle": 0}, "text": "Generate", "icon": "sparkles",
                  "glow": {"color": "#0099FF80", "blur": 40}, "border": {"stops": ["#FFFFFF66", "#FFFFFF00"], "angle": 90, "width": 1.5}}, "at": [1610, 690], "name": "pill_gradient"},
        {"spec": {"type": "pill", "w": 250, "h": 60, "glass": True, "text": "Share", "icon": "send", "size": 20, "theme": "dark"}, "at": [1610, 780], "backdrop": 20, "name": "pill_glass"},
        {"spec": {"type": "pill", "w": 250, "h": 60, "fill": "#00000000", "border": {"color": "#FFFFFF59", "width": 1.5}, "text": "Learn more", "icon": "arrow_right",
                  "size": 20}, "at": [1610, 870], "name": "pill_outline"},
        {"spec": {"type": "pill", "w": 250, "h": 60, "fill": "#FFFFFF", "text": "Start free", "text_fill": "#0B0B10", "size": 20, "shadow": "dark"},
         "at": [1610, 960], "name": "pill_white"},
    ]}
    caps = [("glass: true + edge_light (backdrop blur 28)", 220, 505), ("premium dark: #1D1D2BCC + rim + glow + sheen + noise", 830, 505),
            ("white hero: r44, 5 px outside border, deep shadow", 1420, 505), ("dashed 28/18 @ 4 px", 120, 930), ("gradient border 45deg", 540, 930),
            ("inner_shadow", 960, 930), ("pills: gradient / glass / outline / white", 1485, 1010)]
    boards["01_materials_dark"]["layers"] += [_cap(t, x, y) for t, x, y in caps]
    # 02 materials (light)
    boards["02_materials_light"] = {"bg": {"type": "bg", "preset": "light-grad"}, "layers": [
        {"spec": {"type": "glow", "r": 300, "color": "#FB7ACA"}, "at": [900, 320], "name": "ml_glow1"},
        {"spec": {"type": "glow", "r": 280, "color": "#7C9CFF"}, "at": [1080, 430], "name": "ml_glow2"},
        {"spec": {"type": "card", "w": 460, "h": 620, "radius": 44, "fill": "#FFFFFF", "border": {"color": "#0B0B100D", "width": 4.5}, "shadow": "soft",
                  "items": [{"t": "avatar", "x": 28, "y": 26, "d": 44, "art": True, "seed": 11},
                            {"t": "text", "x": 84, "y": 34, "text": "taskloop.studio", "size": 15, "font": "Inter SemiBold"},
                            {"t": "text", "x": 84, "y": 54, "text": "Seoul, Korea", "size": 12.5, "fill": "fg3"},
                            {"t": "icon", "name": "more", "x": 408, "y": 38, "size": 22, "color": "fg2"},
                            {"t": "image", "x": 16, "y": 90, "w": 428, "h": 400, "r": 30, "gen": {"kind": "orbs", "seed": 4, "palette": "candy"}},
                            {"t": "icon", "name": "heart_fill", "x": 28, "y": 508, "size": 26, "color": "#F2295E", "solid": True},
                            {"t": "icon", "name": "chat", "x": 70, "y": 508, "size": 26, "color": "fg"},
                            {"t": "icon", "name": "send", "x": 112, "y": 508, "size": 26, "color": "fg"},
                            {"t": "icon", "name": "bookmark", "x": 406, "y": 508, "size": 26, "color": "fg"},
                            {"t": "text", "x": 28, "y": 562, "lines": [[{"text": "1,204 likes", "font": "Inter SemiBold"}],
                                                                        [{"text": "New 3D pack is live", "fill": "fg2"}]], "size": 14.5, "line_h": 1.45}]},
         "at": [330, 540], "name": "ig_card"},
        {"spec": {"type": "card", "w": 440, "h": 250, "radius": 32, "glass": True, "theme": "light", "fill": "#FFFFFF5C",
                  "border": {"stops": ["#FFFFFFF2", "#FFFFFF59", "#FFFFFF26", "#FFFFFFB3"], "angle": 45, "width": 1.5},
                  "shadow": [{"y": 20, "blur": 60, "color": "#3A1E6E26"}], "sheen": {"stops": ["#FFFFFF80", "#FFFFFF00"], "h": 0.5},
                  "items": [{"t": "text", "x": 28, "y": 30, "text": "Light glass", "size": 18, "font": "Inter SemiBold"},
                            {"t": "text", "x": 28, "y": 60, "text": "fill #FFFFFF5C · white rim · backdrop blur", "size": 13.5, "fill": "fg2"},
                            {"t": "kpi", "x": 20, "y": 96, "w": 400, "h": 134, "label": "Focus hours", "value": "36.5h", "delta": "+8%", "fill": "#FFFFFF99",
                             "border": ["#FFFFFF", 1], "spark": [3, 4, 3.5, 5, 5.5, 6.4]}]},
         "at": [990, 380], "backdrop": 28, "name": "light_glass"},
        {"spec": {"type": "card", "w": 440, "h": 150, "radius": 28, "fill": "#ECECF1", "theme": "light",
                  "inner_shadow": [{"y": 2, "blur": 8, "color": "#0B0B1026"}, {"y": -1, "blur": 1, "color": "#FFFFFFCC"}],
                  "items": [{"t": "tabs", "x": 20, "y": 20, "w": 400, "h": 44, "items": ["Board", "List", "Timeline"], "active": 0, "size": 14, "fill": "#0B0B1008"},
                            {"t": "input", "x": 20, "y": 80, "w": 400, "h": 50, "icon": "search", "placeholder": "Search tasks", "button": None, "caret": False,
                             "size": 15, "pill": False}]},
         "at": [990, 700], "name": "light_inner_shadow"},
        {"spec": {"type": "card", "w": 360, "h": 220, "radius": 28, "fill": "#FFFFFF66", "theme": "light", "border": {"color": "#0B0B1033", "width": 4, "dash": [28, 18]},
                  "items": [{"t": "icon", "name": "plus", "x": 156, "y": 62, "size": 48, "color": "fg3", "stroke": 1.6},
                            {"t": "text", "x": 180, "y": 140, "text": "Add a widget", "size": 17, "font": "Inter SemiBold", "anchor": "ma", "fill": "fg2"}]},
         "at": [1580, 240], "name": "light_dashed"},
        {"spec": {"type": "pill", "w": 240, "h": 58, "fill": "#0B0B10", "text": "Get started", "icon": "arrow_right", "size": 19, "shadow": "float"}, "at": [1460, 470], "name": "pill_black"},
        {"spec": {"type": "pill", "w": 200, "h": 58, "fill": "#FFFFFF", "text": "Watch demo", "icon": "play", "text_fill": "#0B0B10", "size": 19, "shadow": "soft"},
         "at": [1710, 470], "name": "pill_white_light"},
        {"spec": {"type": "pill", "w": 240, "h": 58, "fill": "accent", "text": "Try AI", "icon": "wand", "size": 19,
                  "shadow": [{"y": 12, "blur": 30, "color": "#EB0AF84D"}]}, "at": [1460, 560], "name": "pill_magenta"},
        {"spec": {"type": "pill", "w": 200, "h": 58, "fill": "#FFFFFF00", "border": {"color": "#0B0B1026", "width": 1.5}, "text": "Docs", "text_fill": "#0B0B10", "size": 19},
         "at": [1710, 560], "name": "pill_outline_light"},
        {"spec": {"type": "cursor", "size": 40}, "at": [1400, 700], "name": "cursor_arrow"},
        {"spec": {"type": "cursor", "size": 56, "outline_w": 4}, "at": [1520, 700], "name": "cursor_arrow_thick"},
        {"spec": {"type": "cursor", "style": "hand", "size": 56, "outline_w": 2.5}, "at": [1680, 700], "name": "cursor_hand"},
        {"spec": {"type": "ring", "size": 64, "width": 3, "color": "#0099FF"}, "at": [1820, 732], "name": "ring"},
    ]}
    caps = [("white hero card r44 · 4.5 px rim · soft 2-layer shadow", 110, 860), ("light glass over blobs", 880, 516), ("inner_shadow well", 900, 786),
            ("dashed, light", 1500, 360), ("pills", 1560, 600), ("cursor: arrow / outline_w 4 / hand · ring", 1400, 790)]
    boards["02_materials_light"]["layers"] += [_cap(t, x, y, dark=False) for t, x, y in caps]
    boards["03_widgets_dark"] = _widget_board("dark")
    boards["04_widgets_light"] = _widget_board("light")
    # 05 imagery
    kinds = [("mesh", "candy"), ("orbs", "brand"), ("torus", "grape"), ("blob", "ocean"), ("landscape", "sunset"),
             ("waves", "sunset"), ("type", "ember"), ("device", None), ("city", None), ("geo", "peach")]
    L = []
    for i, (kd, pal) in enumerate(kinds):
        cx, cy = 230 + (i % 5) * 365, 190 + (i // 5) * 285
        g = {"kind": kd, "seed": i + 2}
        if pal:
            g["palette"] = pal
        L.append({"spec": dict({"type": "art", "w": 330, "h": 220, "r": 20, "shadow": [{"y": 14, "blur": 40, "color": "#00000099"}]}, **g), "at": [cx, cy], "name": f"art_{kd}"})
        L.append(_cap(f'art kind "{kd}"', cx - 165, cy + 122))
    glyphs = ["chat", "mail", "calendar", "photos", "music", "camera", "weather", "clock", "notes", "folder", "settings", "sparkle"]
    dock = {"type": "card", "w": 1000, "h": 132, "radius": 40, "glass": True, "theme": "dark", "fill": "#FFFFFF1A",
            "items": [{"t": "app_icon", "x": 24 + i * 81, "y": 26, "size": 72, "glyph": g} for i, g in enumerate(glyphs)]}
    L.append({"spec": {"type": "glow", "r": 420, "color": "#0099FF99", "squash": 0.45}, "at": [960, 770], "name": "dock_glow"})
    L.append({"spec": dock, "at": [960, 760], "backdrop": 24, "name": "app_dock"})
    L.append(_cap("app_icon glyphs on a glass dock", 700, 838))
    for i in range(10):
        L.append({"spec": {"type": "avatar_art", "d": 84, "seed": i + 1, "ring": ["#FFFFFF", 3]}, "at": [330 + i * 140, 960], "name": f"avatar_art_{i + 1}"})
    L.append(_cap("avatar_art seeds 1-10 (illustrated, no real faces)", 270, 1020))
    boards["05_imagery"] = {"bg": {"type": "bg", "preset": "dark"}, "layers": L}
    # 06 light, particles, plates, grain, LUT
    lut_src = os.path.join(outdir, "parts", "lut_src.png")
    os.makedirs(os.path.dirname(lut_src), exist_ok=True)
    base_im = art_image({"kind": "landscape", "seed": 1, "mood": "dusk"}, 600, 360)
    base_im.save(lut_src)
    lut_ims = []
    for look in ("neutral", "warm-contrast", "cool-teal"):
        arr = np.asarray(base_im.convert("RGB"), np.float32) / 255.0
        p = os.path.join(outdir, "parts", f"lut_applied_{look}.png")
        Image.fromarray((lut_apply(arr, LUT_LOOKS[look]) * 255 + 0.5).astype(np.uint8)).save(p)
        make_lut(look).save(os.path.join(outdir, "parts", f"lut_{look}.png"))
        lut_ims.append((look, p))
    L = [{"spec": {"type": "ribbon", "path": [[-150, 760], [420, 160], [1000, 980], [2100, 300]], "width": 230, "blur": 80,
                   "colors": ["#FA4616", "#FF7A1A", "#FFB36B"]}, "xy": [0, 0], "name": "ribbon_warm"},
         {"spec": {"type": "ribbon", "points": [[-100, 120], [600, 300], [1300, 80], [2050, 380]], "width": 160, "blur": 60, "taper": 0.35,
                   "colors": ["#146EF5", "#0099FF"], "core": {"width": 30, "blur": 12}, "opacity": 0.85}, "xy": [0, 0], "name": "ribbon_cool"},
         {"spec": {"type": "sparkle", "field": {"w": 1920, "h": 1080, "n": 60, "seed": 4}}, "xy": [0, 0], "name": "sparkle_field"},
         {"spec": {"type": "glow", "r": 260, "color": "#FA4616", "core": "#FFFFFFB3"}, "at": [1560, 560], "name": "glow_core"},
         {"spec": {"type": "sparkle", "size": 64, "glow": "#FF9AD5", "burst": {"n": 7, "r": 150}}, "at": [1560, 560], "name": "sparkle_burst"},
         {"spec": {"type": "sparkle", "size": 64, "glow": "#FF9AD5", "burst": {"n": 7, "r": 150}}, "at": [1560, 560], "name": "sparkle_burst", "file": "burst"},
         {"spec": {"type": "bokeh", "w": 520, "h": 300, "n": 30, "seed": 3}, "at": [360, 520], "name": "bokeh"}]
    L.append(_cap("ribbons (width 230 / blur 80 + core 34 / blur 15)", 80, 40))
    L.append(_cap("bokeh levels -> name.b0..b2.png", 110, 680))
    L.append(_cap("glow core + sparkle burst (particles list)", 1400, 760))
    for i, pre in enumerate(["candy", "brand", "sunset", "aurora", "light-grad"]):
        x = 60 + i * 240
        L.append({"spec": {"type": "bg", "preset": pre, "w": 220, "h": 124}, "xy": [x, 840], "name": f"bg_{pre}"})
        L.append(_cap(f'bg preset "{pre}"', x, 978))
    for i, (look, p) in enumerate(lut_ims):  # image part with a local src (LUT looks applied to an art render)
        L.append({"spec": {"type": "image", "src": p, "w": 190, "h": 124, "r": 12}, "xy": [1300 + i * 205, 840], "name": f"lut_img_{look}"})
        L.append(_cap(look, 1300 + i * 205, 978))
    L.append({"spec": {"type": "card", "w": 300, "h": 180, "radius": 20, "fill": "#3A3A48"}, "at": [760, 520], "name": "noise_plate"})
    L.append({"spec": {"type": "noise", "w": 300, "h": 180, "amount": 0.05, "scale": 2}, "at": [760, 520], "name": "noise"})
    L.append(_cap("noise amount 0.05 (alpha mode)", 640, 620))
    boards["06_light_fx"] = {"bg": {"type": "bg", "preset": "black"}, "layers": L}
    # 07 type
    L = [{"spec": {"type": "text", "text": "Ship faster.", "cap": 0.143, "font": "Inter Bold", "tracking": -3, "key": "faster",
                   "key_fill": "#0099FF"}, "at": [960, 200], "name": "type_headline"},
         _cap("cap 0.143 (14.3% of H, ref median) · key word in the accent, solid · tracking -3% em", 520, 330),
         {"spec": {"type": "text", "lines": ["Plan less.", "Ship more."], "preset": "pair", "cap": 0.07, "font": "Inter"}, "xy": [120, 400], "name": "type_pair"},
         _cap('preset "pair": heavy line + light 55% line', 120, 668),
         {"spec": {"type": "text", "text": "SPRINT REVIEW · WEEK 42", "size": 22, "font": "Inter SemiBold", "tracking": 14, "fill": "#FFFFFF99"},
          "xy": [820, 420], "name": "type_tracking"},
         _cap("tracking 14% em, caps label", 820, 466),
         {"spec": {"type": "text", "text": "Taskloop", "size": 120, "font": "Inter Black", "tracking": -4,
                   "fill": {"linear": ["#FFFFFF", "#FFFFFF66"], "angle": 90}, "glow": {"color": "#0099FF99", "blur": 60}}, "xy": [820, 500], "name": "type_glow"},
         _cap("gradient fill (top->bottom) + glow", 820, 660),
         {"spec": {"type": "text", "text": "await loop.ship({ notify: true })", "size": 26, "font": "mono", "fill": "#A8E9FF"}, "xy": [120, 720], "name": "type_mono"},
         _cap('font "mono" (Consolas)', 120, 770)]
    weights = ["thin", "extralight", "light", "regular", "medium", "semibold", "bold", "extrabold", "black"]
    for i, wt in enumerate(weights):
        L.append({"spec": {"type": "text", "text": "Aa", "size": 64, "font": "Inter", "weight": wt}, "xy": [120 + i * 190, 850], "name": f"type_w_{wt}"})
        L.append(_cap(wt, 120 + i * 190, 940))
    L.append(_cap("UI close-up text 4-8% of H · readable text >= 3.5% of H (refs) · size_for_cap(cap, mag) converts", 120, 1010))
    boards["07_type"] = {"bg": {"type": "bg", "preset": "dark", "grid": {"step": 48, "dot": 1.4, "color": "#FFFFFF0C"}}, "layers": L}
    # heroes
    boards["10_hero_analytics"] = {"bg": {"type": "bg", "preset": "black"}, "layers": [
        {"spec": {"type": "glow", "r": 700, "color": "#5B3CFF", "squash": 0.5}, "at": [960, 980], "name": "h1_glow"},
        {"spec": {"type": "glow", "r": 420, "color": "#146EF580"}, "at": [1500, 260], "name": "h1_glow2"},
        {"spec": {"type": "screen", "preset": "analytics", "w": 1440, "h": 900, "theme": "dark", "scale": 1.5}, "at": [960, 560], "name": "h1_screen"},
        {"spec": {"type": "toast", "w": 420, "h": 88, "title": "Revenue goal hit", "sub": "$48.9k of $45k · just now", "icon": "check", "pad": 60,
                  "shadow": "deep"}, "at": [1560, 190], "name": "h1_toast"},
        {"spec": {"type": "cursor", "style": "hand", "size": 46, "outline_w": 2}, "at": [1555, 240], "name": "h1_cursor"},
        {"spec": {"type": "sparkle", "size": 44, "glow": "#0099FF"}, "at": [1760, 140], "name": "h1_spark"}]}
    boards["11_hero_tasks_light"] = {"bg": {"type": "bg", "preset": "light-grad"}, "layers": [
        {"spec": {"type": "screen", "preset": "tasks", "w": 1440, "h": 900, "theme": "light", "scale": 1.5}, "at": [1010, 560], "name": "h2_screen"},
        {"spec": {"type": "kpi", "theme": "light", "w": 360, "h": 170, "label": "Sprint velocity", "value": "42 pts", "delta": "+18%", "icon": "zap",
                  "spark": [20, 26, 24, 31, 35, 42], "fill": "#FFFFFF", "pad": 80, "shadow": "float", "r": 24}, "at": [300, 860], "name": "h2_kpi"},
        {"spec": {"type": "cursor", "size": 48, "outline_w": 3.5}, "at": [790, 470], "name": "h2_cursor"}]}
    boards["12_hero_glass_prompt"] = {"bg": {"type": "bg", "preset": "black", "grid": {"step": 18, "dot": 7, "color": "#D7FF3A8C", "fade": False,
                                                                                       "halftone": {"center": [0.5, 0.62], "r": 0.33, "power": 1.4}}},
                                      "layers": [
        {"spec": {"type": "glow", "r": 420, "color": "#9BE00099", "squash": 0.55}, "at": [960, 680], "name": "h3_glow"},
        {"spec": {"type": "glow", "r": 300, "color": "#0099FF66"}, "at": [560, 760], "name": "h3_glow2"},
        {"spec": {"type": "text", "text": "Ask anything.", "cap": 0.12, "font": "Inter Bold", "tracking": -3, "key": "anything.",
                  "key_fill": {"linear": ["#D7FF3A", "#9BE000"], "angle": 0}}, "at": [960, 300], "name": "h3_head"},
        {"spec": {"type": "card", "w": 900, "h": 230, "radius": 40, "glass": True, "theme": "dark", "fill": "#0A0A0A66",
                  "edge_light": {"color": lime, "side": "top-left", "span": 0.34}, "shadow": [{"y": 40, "blur": 100, "color": "#000000B3"}],
                  "items": [{"t": "input", "x": 14, "y": 20, "w": 872, "h": 76, "value": "Plan next sprint from the open bugs and the roadmap", "size": 29,
                             "fill": "#00000000", "border": None, "button": None, "caret_color": lime, "color": "#FFFFFF"},
                            {"t": "badge", "x": 40, "y": 150, "text": "Summarize", "icon": "sparkles", "fill": "#FFFFFF14", "color": "#FFFFFF", "h": 44, "size": 17},
                            {"t": "badge", "x": 222, "y": 150, "text": "Draft email", "icon": "mail", "fill": "#FFFFFF14", "color": "#FFFFFF", "h": 44, "size": 17},
                            {"t": "badge", "x": 408, "y": 150, "text": "Plan sprint", "icon": "calendar", "fill": "#FFFFFF14", "color": "#FFFFFF", "h": 44, "size": 17},
                            {"t": "rect", "x": 800, "y": 140, "w": 64, "h": 64, "r": 32, "fill": lime, "glow": {"color": "#D7FF3A99", "blur": 30}},
                            {"t": "icon", "name": "arrow_up", "x": 816, "y": 156, "size": 32, "color": "#0A0A0A", "stroke": 2.6}]},
         "at": [960, 640], "backdrop": 30, "name": "h3_glass"},
        {"spec": {"type": "sparkle", "size": 56, "glow": lime, "color": "#F6FFD6"}, "at": [1440, 500], "name": "h3_spark"}]}
    boards["13_hero_ig_card"] = {"bg": {"type": "bg", "preset": "light"}, "layers": [
        {"spec": {"type": "card", "w": 560, "h": 860, "radius": 48, "fill": "#FFFFFF", "border": {"color": "#0B0B100A", "width": 5}, "shadow": "soft",
                  "items": [{"t": "avatar", "x": 32, "y": 30, "d": 56, "art": True, "seed": 9, "border": {"stops": ["#FB7ACA", "#FF7A1A"], "width": 3, "align": "outside"}},
                            {"t": "text", "x": 104, "y": 40, "text": "nova.studio", "size": 19, "font": "Inter SemiBold"},
                            {"t": "text", "x": 104, "y": 66, "text": "Sponsored", "size": 15, "fill": "fg3"},
                            {"t": "icon", "name": "more", "x": 496, "y": 46, "size": 28, "color": "fg2"},
                            {"t": "image", "x": 20, "y": 110, "w": 520, "h": 580, "r": 34, "gen": {"kind": "type", "seed": 12, "palette": "candy", "title": "NOVA"}},
                            {"t": "icon", "name": "heart_fill", "x": 34, "y": 714, "size": 34, "color": "#F2295E", "solid": True},
                            {"t": "icon", "name": "chat", "x": 88, "y": 714, "size": 34, "color": "fg"},
                            {"t": "icon", "name": "send", "x": 142, "y": 714, "size": 34, "color": "fg"},
                            {"t": "icon", "name": "bookmark", "x": 492, "y": 714, "size": 34, "color": "fg"},
                            {"t": "text", "x": 34, "y": 778, "lines": [[{"text": "12,408 likes", "font": "Inter SemiBold"}],
                                                                        [{"text": "nova.studio ", "font": "Inter SemiBold"}, {"text": "Volume 13 drops Friday.", "fill": "fg2"}]],
                             "size": 18, "line_h": 1.45}]}, "at": [960, 540], "name": "h4_card"},
        {"spec": {"type": "pill", "w": 260, "h": 64, "fill": "#0B0B10", "text": "+1,204 today", "icon": "heart_fill", "icon_color": "#FF4F7B", "size": 21,
                  "shadow": "float"}, "at": [1390, 300], "name": "h4_pill"},
        {"spec": {"type": "sparkle", "size": 44, "color": "#FF4F7B", "glow": "#FF9AC7", "burst": {"n": 7, "r": 190, "seed": 2}}, "at": [1390, 300], "name": "h4_burst",
         "file": "burst"},
        {"spec": {"type": "cursor", "style": "hand", "size": 52, "outline_w": 2.5}, "at": [740, 760], "name": "h4_cursor"}]}
    bento = []
    bx, by, gw = 124, 110, 24
    cols = [400, 400, 400, 400]
    X = [bx + sum(cols[:i]) + gw * i for i in range(4)]
    tile = {"type": "card", "radius": 34, "fill": "#121218", "theme": "dark", "border": {"stops": ["#FFFFFF1F", "#FFFFFF05"], "angle": 90, "width": 1},
            "sheen": {"stops": ["#FFFFFF08", "#FFFFFF00"], "h": 0.4, "line": "#FFFFFF1A"}}
    bento.append({"spec": dict(tile, w=400, h=860, fill="#0E0E12", image={"gen": {"kind": "device", "seed": 1, "finish": "orange"}},
                               items=[{"t": "text", "x": 32, "y": 40, "text": "Shot on Taskloop", "size": 20, "font": "Inter SemiBold"},
                                      {"t": "text", "x": 32, "y": 70, "text": "48 MP · night mode", "size": 15, "fill": "fg2"}]), "xy": [X[0], by], "name": "b_phone"})
    bento.append({"spec": dict(tile, w=400, h=418, items=[{"t": "text", "x": 32, "y": 36, "text": "Weekly focus", "size": 20, "font": "Inter SemiBold"},
                                                          {"t": "donut", "x": 92, "y": 98, "d": 216, "value": 0.78, "width": 28, "sub": "of goal",
                                                           "fill": {"conic": ["#A3DCFD", "#EB0AF8", "#9716EB"], "angle": -100, "stops": [0, 0.8]}}]),
                  "xy": [X[1], by], "name": "b_donut"})
    bento.append({"spec": dict(tile, w=400, h=418, fill="#FFFFFF", theme="light", sheen=False, border=None,
                               items=[{"t": "text", "x": 32, "y": 34, "text": "WEDNESDAY", "size": 15, "font": "Inter SemiBold", "fill": "#F2392C", "tracking": 6},
                                      {"t": "text", "x": 30, "y": 136, "text": "14", "size": 96, "font": "Inter Light", "anchor": "ls", "tracking": -4},
                                      {"t": "rect", "x": 32, "y": 182, "w": 5, "h": 60, "r": 2.5, "fill": "#0099FF"},
                                      {"t": "text", "x": 50, "y": 186, "text": "Design sync", "size": 18, "font": "Inter SemiBold"},
                                      {"t": "text", "x": 50, "y": 214, "text": "10:00 – 11:00", "size": 15, "fill": "fg3"},
                                      {"t": "rect", "x": 32, "y": 262, "w": 5, "h": 60, "r": 2.5, "fill": "#34D399"},
                                      {"t": "text", "x": 50, "y": 266, "text": "Customer call", "size": 18, "font": "Inter SemiBold"},
                                      {"t": "text", "x": 50, "y": 294, "text": "14:00 – 14:30", "size": 15, "fill": "fg3"},
                                      {"t": "avatar_stack", "x": 32, "y": 350, "d": 36, "n": 3, "seed": 31, "more": 2}]),
                  "xy": [X[2], by], "name": "b_calendar"})
    bento.append({"spec": dict(tile, w=400, h=418, items=[{"t": "text", "x": 32, "y": 36, "text": "Connected apps", "size": 20, "font": "Inter SemiBold"}] +
                               [{"t": "app_icon", "x": 32 + (i % 4) * 88, "y": 96 + (i // 4) * 96, "size": 72, "glyph": g}
                                for i, g in enumerate(["chat", "mail", "calendar", "photos", "music", "weather", "notes", "folder", "camera", "clock", "code", "settings"])]),
                  "xy": [X[3], by], "name": "b_apps"})
    bento.append({"spec": dict(tile, w=824, h=418, items=[{"t": "text", "x": 32, "y": 36, "text": "Revenue", "size": 20, "font": "Inter SemiBold"},
                                                          {"t": "text", "x": 32, "y": 118, "text": "$128,400", "size": 56, "font": "Inter SemiBold", "anchor": "ls", "tracking": -2},
                                                          {"t": "badge", "x": 330, "y": 100, "text": "+24.6%", "color": "good", "icon": "arrow_up_right", "anchor": "lm", "h": 32, "size": 15},
                                                          {"t": "area_chart", "x": 24, "y": 150, "w": 776, "h": 244, "values": [22, 26, 24, 31, 29, 37, 42, 40, 48, 55, 53, 62],
                                                           "labels": ["Jan", "Apr", "Jul", "Oct"], "grid": 3, "tooltip": {"i": 9, "text": "$55.2k"}}]),
                  "xy": [X[1], by + 418 + gw], "name": "b_revenue"})
    bento.append({"spec": dict(tile, w=400, h=418, image={"gen": {"kind": "orbs", "seed": 8, "palette": "brand"},
                                                          "overlay": {"linear": ["#00000000", "#00000000", "#000000B3"], "angle": 90}},
                               items=[{"t": "badge", "x": 28, "y": 28, "text": "New", "solid": True, "fill": "#FFFFFF", "text_color": "#0B0B10", "h": 30, "size": 14},
                                      {"t": "text", "x": 28, "y": 360, "text": "3D asset pack", "size": 24, "font": "Inter Bold", "anchor": "ls"},
                                      {"t": "text", "x": 28, "y": 390, "text": "120 shapes · free", "size": 15, "fill": "fg2", "anchor": "ls"}]),
                  "xy": [X[3], by + 418 + gw], "name": "b_art"})
    boards["14_hero_bento"] = {"bg": {"type": "bg", "preset": "black"}, "layers": bento}
    boards["15_hero_ribbon_headline"] = {"bg": {"type": "bg", "preset": "candy"}, "layers": [
        {"spec": {"type": "ribbon", "path": [[-200, 900], [500, 500], [1100, 1100], [2100, 520]], "width": 260, "blur": 90,
                  "colors": ["#FA4616", "#FF7A1A", "#FFB36B"], "core": {"width": 38, "blur": 16}}, "xy": [0, 0], "name": "h6_ribbon"},
        {"spec": {"type": "text", "lines": [[{"text": "Ship faster."}], [{"text": "Stress less.", "fill": "#FFFFFFF2"}]], "cap": 0.13, "font": "Inter Bold",
                  "tracking": -3, "fill": "#0B0B10", "align": "center", "key": "faster.",
                  "key_fill": "#0099FF"}, "at": [960, 400], "name": "h6_head"},
        {"spec": {"type": "pill", "w": 300, "h": 72, "fill": "#0B0B10", "text": "Start for free", "icon": "arrow_right", "size": 23, "shadow": "float"},
         "at": [960, 700], "name": "h6_pill"},
        {"spec": {"type": "sparkle", "size": 60, "glow": "#FFFFFF"}, "at": [1560, 190], "name": "h6_spark1"},
        {"spec": {"type": "sparkle", "size": 36, "glow": "#FFFFFF"}, "at": [360, 640], "name": "h6_spark2"}]}
    boards["16_hero_collage_wall"] = {"bg": {"type": "collage", "w": 1920, "h": 1080, "cols": 7, "stagger": 0.35, "seed": 3, "defocus": 2}, "layers": [
        {"spec": {"type": "card", "w": 1920, "h": 1080, "radius": 0, "fill": {"radial": ["#000000CC", "#00000066"], "r": 0.7}, "highlight": False}, "at": [960, 540],
         "name": "h7_scrim"},
        {"spec": {"type": "text", "text": "Everything you make, in one loop.", "cap": 0.06, "font": "Inter Bold", "tracking": -2.5}, "at": [960, 470], "name": "h7_head"},
        {"spec": {"type": "pill", "w": 300, "h": 68, "glass": True, "text": "Explore templates", "size": 21, "theme": "dark", "fill": "#FFFFFF26",
                  "edge_light": {"color": "#FFFFFF", "side": "top", "span": 0.18, "glow": 0.6}}, "at": [960, 600], "backdrop": 16, "name": "h7_pill"}]}
    results = {}
    for name, b in boards.items():
        b = dict(b)
        b["layers"] = [dict(l, name=l.get("name") or f"{name}_{i:02d}") for i, l in enumerate(b["layers"])]
        compose(b, pj(name + ".png"))
        results[name] = pj(name + ".png")
        print(results[name])
    for p in _example_boards(outdir):  # defined after gallery() (doc examples section)
        results[os.path.splitext(os.path.basename(p))[0]] = p
        print(p)
    return results


# ------------------------------------------------------------------ doc examples (references/ui-parts.md)
# Every example in the reference doc; `ui.py example NAME` prints one, gallery() renders them all
# (20_items_dark/light: card items inside a 280x168 card, 22_parts_index: one of each part type).
EXAMPLES = json.loads(r"""{
 "items": {
  "text": [{"t": "text", "x": 20, "y": 22, "lines": [[{"text": "Ship "}, {"text": "faster.", "fill": "accent"}], [{"text": "Stress less.", "fill": "fg3"}]], "size": 34, "font": "Inter Bold", "tracking": -2}],
  "rect": [{"t": "rect", "x": 20, "y": 22, "w": 240, "h": 124, "r": 18, "fill": {"linear": ["#0099FF", "#146EF5"], "angle": 45}, "sheen": {"stops": ["#FFFFFF59", "#FFFFFF00"], "h": 0.5}, "border": {"stops": ["#FFFFFFB3", "#FFFFFF1A"], "angle": 90, "width": 1.5}}],
  "circle": [{"t": "circle", "x": 24, "y": 44, "d": 80, "fill": {"radial": ["#FFFFFF", "#0099FF", "#2B1A7A"], "center": [0.35, 0.3], "r": 0.8}}, {"t": "circle", "x": 124, "y": 44, "d": 80, "fill": "accent2", "border": ["#FFFFFF80", 3]}],
  "avatar": [{"t": "avatar", "x": 24, "y": 44, "d": 80, "art": 7}, {"t": "avatar", "x": 120, "y": 44, "d": 80, "text": "MP", "fill": "#0099FF", "size": 28}],
  "bars": [{"t": "bars", "x": 24, "y": 24, "w": 232, "h": 120, "values": [0.35, 0.6, 0.45, 0.8, 0.55, 0.95, 0.7], "highlight": 5}],
  "bar_chart": [{"t": "bar_chart", "x": 20, "y": 14, "w": 240, "h": 142, "values": [14, 22, 18, 27, 24, 34, 29], "labels": ["M", "T", "W", "T", "F", "S", "S"], "highlight": 5, "hlabel": "34", "track_bars": true}],
  "line": [{"t": "line", "points": [[20, 132], [70, 104], [120, 114], [170, 64], [220, 78], [260, 30]], "width": 3, "smooth": true, "color": "accent2", "fill_below": {"linear": ["#146EF555", "#146EF500"], "angle": 90}, "base": 150}],
  "toggle": [{"t": "toggle", "x": 24, "y": 40, "w": 72, "h": 40, "on": true, "on_fill": "accent-grad"}, {"t": "toggle", "x": 24, "y": 96, "w": 72, "h": 40, "on": false}, {"t": "text", "x": 112, "y": 50, "text": "Notifications", "size": 15, "fill": "fg"}, {"t": "text", "x": 112, "y": 106, "text": "Auto-archive", "size": 15, "fill": "fg2"}],
  "progress": [{"t": "text", "x": 24, "y": 30, "text": "Upload  64%", "size": 14, "fill": "fg2"}, {"t": "progress", "x": 24, "y": 58, "w": 232, "h": 10, "value": 0.64, "fill": "accent-grad"}, {"t": "progress", "x": 24, "y": 104, "w": 232, "h": 6, "value": 0.3, "fill": "good"}],
  "image": [{"t": "image", "x": 0, "y": 0, "w": "100%", "h": "100%", "r": 20, "gen": {"kind": "landscape", "seed": 2, "mood": "dusk"}, "overlay": {"linear": ["#00000000", "#00000000", "#000000B3"], "angle": 90}}, {"t": "text", "x": 20, "y": 120, "text": "Golden hour", "size": 18, "font": "Inter SemiBold", "fill": "#FFFFFF"}],
  "icon": [{"t": "icon", "x": 24, "y": 30, "name": "chart", "size": 24, "color": "accent", "bg": {"pad": 12, "fill": "chip", "r": 14}}, {"t": "icon", "x": 96, "y": 30, "name": "bell", "size": 24, "color": "fg"}, {"t": "icon", "x": 150, "y": 30, "name": "sparkles", "size": 24, "color": "accent2"}, {"t": "icon", "x": 204, "y": 30, "name": "heart_fill", "size": 24, "color": "bad", "solid": true}, {"t": "icon", "x": 24, "y": 104, "name": "calendar", "size": 22, "color": "fg2"}, {"t": "icon", "x": 78, "y": 104, "name": "send", "size": 22, "color": "fg2"}, {"t": "icon", "x": 132, "y": 104, "name": "settings", "size": 22, "color": "fg2"}, {"t": "icon", "x": 186, "y": 104, "name": "search", "size": 22, "color": "fg2"}],
  "app_icon": [{"t": "app_icon", "x": 22, "y": 50, "glyph": "calendar", "size": 64}, {"t": "app_icon", "x": 108, "y": 50, "glyph": "chat", "size": 64}, {"t": "app_icon", "x": 194, "y": 50, "glyph": "photos", "size": 64}],
  "area_chart": [{"t": "area_chart", "x": 14, "y": 14, "w": 252, "h": 140, "values": [12, 15, 14, 19, 17, 23, 26, 24, 29, 33], "tooltip": {"i": 7, "text": "2.4k"}, "grid": 3}],
  "sparkline": [{"t": "sparkline", "x": 24, "y": 50, "w": 232, "h": 70, "values": [3, 4, 3.5, 5, 4.6, 6, 5.8, 7.2], "color": "accent-grad"}],
  "donut": [{"t": "donut", "x": 66, "y": 10, "d": 148, "value": 0.72, "sub": "of target"}],
  "progress_ring": [{"t": "progress_ring", "x": 66, "y": 10, "d": 148, "width": 14, "segments": [{"v": 46}, {"v": 28}, {"v": 16}, {"v": 10}], "label": "24.8k", "sub": "visits"}],
  "kpi": [{"t": "kpi", "x": 0, "y": 0, "w": "100%", "h": "100%", "label": "Revenue", "value": "$48.9k", "delta": "+12%", "icon": "dollar", "spark": [3, 4, 3.6, 5, 4.6, 6, 5.8, 7.2]}],
  "checkbox": [{"t": "checkbox", "x": 24, "y": 36, "size": 24, "state": "on", "label": "Ship onboarding"}, {"t": "checkbox", "x": 24, "y": 84, "size": 24, "state": "off", "label": "Sync with design"}, {"t": "checkbox", "x": 24, "y": 132, "size": 22, "state": "on", "label": "Done, dimmed", "done": "dim"}],
  "avatar_stack": [{"t": "avatar_stack", "x": 24, "y": 62, "d": 44, "n": 4, "more": 8, "seed": 21}],
  "table": [{"t": "table", "x": 6, "y": 8, "w": 268, "row_h": 48, "size": 12.5, "header_h": 30, "highlight": 0, "columns": [{"title": "Name", "w": 0.6}, {"title": "Status", "w": 0.4, "align": "right"}], "rows": [[{"avatar": 3, "text": "Northwind", "sub": "$12.4k"}, {"badge": "Paid", "color": "good"}], [{"app": "bolt", "text": "Lumen", "sub": "$2.1k"}, {"badge": "Overdue", "color": "bad"}]]}],
  "kanban_col": [{"t": "kanban_col", "x": 0, "y": 0, "w": "100%", "h": "100%", "ui_scale": 0.8, "title": "To do", "accent": "#0099FF", "cards": [{"title": "Draft onboarding emails", "tag": "Marketing", "comments": 3, "due": "Oct 12", "avatars": 2}, {"title": "Audit color tokens", "tag": "Design", "comments": 5}]}],
  "input": [{"t": "input", "x": 14, "y": 54, "w": 252, "h": 56, "value": "Plan next sprint", "focus": true, "icon": "sparkles"}],
  "toast": [{"t": "toast", "x": 10, "y": 44, "w": 260, "h": 80, "title": "Goal hit", "sub": "$48.9k of $45k", "shadow": false}],
  "badge": [{"t": "badge", "x": 20, "y": 34, "text": "Live", "dot": true, "color": "good"}, {"t": "badge", "x": 96, "y": 34, "text": "Beta", "color": "accent"}, {"t": "badge", "x": 166, "y": 34, "text": "Blocked", "color": "bad", "icon": "x"}, {"t": "badge", "x": 20, "y": 92, "text": "Pro", "solid": true, "fill": "accent-grad"}, {"t": "badge", "x": 86, "y": 92, "text": "+12.4%", "color": "good", "icon": "arrow_up_right"}],
  "tabs": [{"t": "tabs", "x": 20, "y": 30, "w": 240, "h": 40, "items": ["Day", "Week", "Month"], "active": 1, "size": 13}, {"t": "tabs", "x": 20, "y": 104, "h": 30, "items": ["Overview", "Activity", "Files"], "active": 0, "style": "underline", "size": 13}],
  "panel": [{"t": "panel", "x": 20, "y": 20, "w": 240, "h": 128, "r": 16, "fill": "surface2", "border": ["#FFFFFF1A", 1], "sheen": {"stops": ["#FFFFFF14", "#FFFFFF00"], "h": 0.5}, "items": [{"t": "text", "x": 16, "y": 16, "text": "Nested panel", "size": 15, "font": "Inter SemiBold"}, {"t": "progress", "x": 16, "y": 96, "w": 208, "value": 0.5}]}],
  "divider": [{"t": "divider", "x": 20, "y": 50, "w": 240}, {"t": "divider", "x": 20, "y": 90, "w": 240, "dash": [6, 6], "color": "fg3"}, {"t": "divider", "x": 140, "y": 110, "h": 40, "width": 2}],
  "glow": [{"t": "glow", "x": 50, "y": 24, "w": 180, "h": 120, "color": "accent", "blur": 30}],
  "sparkle": [{"t": "sparkle", "x": 40, "y": 40, "size": 64}, {"t": "sparkle", "x": 140, "y": 30, "size": 32, "color": "#FFD27A", "glow_color": "#FF9A3C"}, {"t": "sparkle", "x": 200, "y": 100, "size": 24, "glow": false}],
  "dots": [{"t": "dots", "x": 20, "y": 20}, {"t": "dots", "x": 20, "y": 60, "d": 16, "gap": 10, "colors": ["#0099FF", "#146EF5", "#A3DCFD"]}]
 },
 "parts": {
  "card": {"type": "card", "w": 420, "h": 260, "radius": 32, "fill": "#1D1D2BCC", "border": {"stops": ["#FFFFFF73", "#FFFFFF0D"], "angle": 90, "width": 1.5}, "glow": {"color": "#52AEFF4D", "blur": 60}, "sheen": {"stops": ["#FFFFFF12", "#FFFFFF00"], "h": 0.33}, "noise": 0.04, "theme": "dark", "items": [{"t": "text", "x": 28, "y": 28, "text": "Premium card", "size": 22, "font": "Inter SemiBold"}]},
  "card_glass": {"type": "card", "w": 420, "h": 200, "radius": 28, "glass": true, "shadow": "dark", "edge_light": {"color": "#D7FF3A", "side": "top-left"}, "items": [{"t": "text", "x": 28, "y": 28, "text": "Glass", "size": 22, "font": "Inter SemiBold"}]},
  "pill": {"type": "pill", "w": 220, "h": 56, "text": "Start for free", "icon": "arrow_right", "fill": "#0B0B10", "color": "#FFFFFF", "shadow": "lift"},
  "cursor": {"type": "cursor", "size": 40},
  "cursor_hand": {"type": "cursor", "size": 44, "style": "hand"},
  "ring": {"type": "ring", "size": 56, "width": 3, "color": "#FFFFFFCC", "glow": {"color": "#0099FF", "blur": 12}},
  "glow": {"type": "glow", "r": 220, "color": "#FA4616", "core": "#FFFFFFAA", "squash": 0.6},
  "bg": {"type": "bg", "preset": "candy", "w": 480, "h": 270},
  "text": {"type": "text", "text": "Ship faster.", "cap": 0.143, "font": "Inter Bold", "tracking": -3, "key": "faster.", "key_fill": "#0099FF"},
  "ribbon": {"type": "ribbon", "w": 960, "h": 400, "path": [[-40, 300], [300, 40], [640, 400], [1000, 120]], "width": 200, "blur": 70, "core": {"width": 34, "blur": 15}},
  "image": {"type": "image", "src": "{gallery}/parts/art_landscape.png", "w": 400, "h": 240, "r": 24, "fit": "cover", "dim": 0.15, "shadow": "lift"},
  "art": {"type": "art", "kind": "orbs", "seed": 8, "palette": "brand", "w": 400, "h": 280, "r": 24, "title": "3D pack", "title_pos": "bottom", "sub": "120 shapes"},
  "app_icon": {"type": "app_icon", "glyph": "weather", "size": 120},
  "avatar_art": {"type": "avatar_art", "d": 120, "seed": 4, "ring": [{"linear": ["#F58529", "#DD2A7B", "#8134AF"], "angle": 45}, 4]},
  "sparkle": {"type": "sparkle", "size": 64, "glow": "#FF9AD5", "burst": {"n": 7, "r": 150}},
  "bokeh": {"type": "bokeh", "w": 640, "h": 360, "levels": 3, "n": 30},
  "noise": {"type": "noise", "w": 640, "h": 360, "amount": 0.05, "mode": "overlay"},
  "lut": {"type": "lut", "look": "warm-contrast"},
  "collage": {"type": "collage", "w": 960, "h": 540, "cols": 5, "rows": 2, "seed": 3},
  "screen": {"type": "screen", "preset": "analytics", "w": 1440, "h": 900, "theme": "dark"},
  "kpi": {"type": "kpi", "theme": "light", "w": 360, "h": 170, "label": "Sprint velocity", "value": "42 pts", "delta": "+18%", "icon": "bolt", "spark": [3, 4, 3.6, 5, 6, 7.2], "shadow": "soft"}
 }
}""")


def _example_boards(outdir):
    """20_items_dark/light.png (every card item, dark and light) and 22_parts_index.png (every part type)."""
    out = []
    names = list(EXAMPLES["items"])
    CW, CH, GX, GY = 280, 168, 24, 42
    for theme in ("dark", "light"):
        dark = theme == "dark"
        layers = []
        for i, n in enumerate(names):
            x, y = 42 + (i % 6) * (CW + GX), 34 + (i // 6) * (CH + GY)
            card = {"type": "card", "theme": theme, "w": CW, "h": CH, "radius": 20, "fill": "#16161F" if dark else "#FFFFFF",
                    "border": ["#FFFFFF1A", 1] if dark else ["#0B0B1012", 1], "shadow": None if dark else "lift", "clip": True,
                    "items": EXAMPLES["items"][n]}
            layers.append({"spec": card, "xy": [x, y], "name": f"item_{n}_{theme}"})
            cap = _cap(f'"{n}"', x, y + CH + 10, dark=dark, size=14)
            cap["name"] = f"item_cap{i:02d}_{theme}"
            layers.append(cap)
        p = os.path.join(outdir, f"20_items_{theme}.png")
        compose({"base": "#0A0A0E" if dark else "#F2F2F5", "layers": layers}, p, workdir=os.path.join(outdir, "items"))
        out.append(p)
    tdir = os.path.join(outdir, "thumbs")
    infos = {}
    for n, spec in EXAMPLES["parts"].items():
        spec = json.loads(json.dumps(spec).replace("{gallery}", os.path.abspath(outdir).replace("\\", "/")))
        if spec.get("src") and not os.path.exists(spec["src"]):
            spec = dict(spec, src=None, gen={"kind": "landscape", "seed": 2})
        infos[n] = render(spec, os.path.join(tdir, n + ".png"))
    sheet = Image.new("RGBA", (1920, 1080), (18, 18, 24, 255))
    dr = ImageDraw.Draw(sheet)
    f = font("Inter Medium", 15)
    cw, ch = 300, 216
    light_on = ("card_glass", "ribbon", "bokeh", "glow", "sparkle")
    for i, (n, info) in enumerate(infos.items()):
        x0, y0 = 30 + (i % 6) * (cw + 12), 24 + (i // 6) * (ch + 46)
        dr.rounded_rectangle((x0, y0, x0 + cw, y0 + ch), 14, fill=(70, 40, 110, 255) if n in light_on else (30, 30, 40, 255))
        im = Image.open(info["path"]).convert("RGBA")
        s = min((cw - 16) / im.width, (ch - 16) / im.height)
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
        sheet.alpha_composite(im, (x0 + (cw - im.width) // 2, y0 + (ch - im.height) // 2))
        dr.text((x0 + 4, y0 + ch + 10), f'{n}  ({info["display"][0]:.0f}x{info["display"][1]:.0f})', font=f, fill=(255, 255, 255, 150))
    p = os.path.join(outdir, "22_parts_index.png")
    sheet.convert("RGB").save(p)
    out.append(p)
    return out


# ------------------------------------------------------------------ CLI
# ------------------------------------------------------------------ explode: a card spec -> exact, cropped part PNGs
EXPLODE_VERSION = 2     # r7: bar bodies run 1 display px under their cap (seam)
# part kinds (entrance hints for plan.py assemble). "frame" (sub-container plates: panel body, KPI tile, toast plate
# inside a card, kanban column) is the only addition to the assemble contract list; an input's send button is "icon".
EXPLODE_KINDS = ("plate", "frame", "icon", "label", "text", "word", "char", "value", "chip", "badge", "avatar", "dot", "row",
                 "bar", "line", "area", "grid", "tooltip", "track", "fill", "knob", "check", "field", "caret", "image", "glow")
ITEM_KIND = {"rect": "frame", "circle": "dot", "avatar": "avatar", "bars": "bar", "bar_chart": "bar", "line": "line",
             "toggle": "knob", "progress": "fill", "image": "image", "icon": "icon", "app_icon": "icon", "area_chart": "line",
             "sparkline": "line", "donut": "fill", "progress_ring": "fill", "kpi": "value", "checkbox": "check",
             "avatar_stack": "avatar", "table": "row", "rows": "row", "kanban_col": "row", "input": "field", "toast": "frame",
             "badge": "badge", "tabs": "chip", "panel": "frame", "divider": "grid", "glow": "glow", "sparkle": "icon", "dots": "dot"}
# drawers with draw hooks (it["_only"]); their sub-parts (part name = "<group>.<sub>"; * = base: drawn on NAME.plate.png
# when the item itself is the exploded part type, e.g. {"type": "toast"}):
EXPLODE_SUBS = {
    "text": "w{j} | c{j} | l{j} (split words / chars / lines), fx (shadow / glow, kind glow)",
    "bars": "grid, track, bar{i} | bar{i}.body + bar{i}.cap (top radius >= 6 px), label{i}, tooltip", "bar_chart": "= bars",
    "area_chart": "grid, labels, area, line (glow included), guide, dot{i}, tooltip", "sparkline": "= area_chart (area, line, dot{n-1})",
    "toggle": "track*, knob", "progress": "track*, fill", "donut": "track*, seg{i} | fill, label, sub", "progress_ring": "= donut",
    "kpi": "tile*, icon, label, menu, value, delta, sub, spark",
    "checkbox": "box, check, label | label.w{j} (label_split), strike",
    "avatar_stack": "av{i}, more",
    "table": "head, row{r}.bg, row{r}.c{c}[.avatar|.app|.thumb|.icon|.dot|.check], row{r}.rule; \"explode\": \"rows\" -> row{r}",
    "rows": "= table", "kanban_col": "col*, head, card{j}",
    "input": "field*, icon, button, text | text.w{j} (split), caret",
    "toast": "plate*, icon, check | glyph, title | title.w{j} (title_split, auto at deep), sub | sub.w{j} (sub_split), time",
    "tabs": "track*, ind, tab{i}", "pill": "icon, label | label.w{j} (split), dot"}
DEEP_ITEMS = {"area_chart", "sparkline", "bars", "bar_chart", "avatar_stack", "kpi", "table", "rows", "kanban_col", "tabs",
              "progress", "progress_ring", "donut", "toggle", "checkbox", "input", "toast", "text"}
EXPLODE_DEFAULTS = {"depth": "item", "keep": ["divider"], "frames": "plate", "frame_area": 0.15, "split_min": 36, "split": {},
                    "merge": [], "group": {}, "min_area": 0, "stages": None, "crop_pad": 2}
VERIFY_MEAN, VERIFY_P99 = 0.1, 2.0          # plate + parts vs the one-piece render (premultiplied, 0-255 scale)
RESIDUE_BBOX, RESIDUE_OUT = 1.5, 0.005       # part alpha bbox <= 1.5x its geometry area, <= 0.5 % alpha mass outside it


def _premul(a):
    f = a.astype(np.float32)
    f[..., :3] *= f[..., 3:4] / 255.0
    return f


def _diff_stats(A, B):
    """Premultiplied RGBA difference (0-255 scale) over the pixels where either image has alpha > 8."""
    m = (A[..., 3] > 8) | (B[..., 3] > 8)
    if not m.any():
        return {"mean": 0.0, "p99": 0.0, "max": 0.0, "px": 0}
    d = np.abs(_premul(A) - _premul(B))[m]
    return {"mean": round(float(d.mean()), 4), "p99": round(float(np.percentile(d, 99)), 3), "max": round(float(d.max()), 2),
            "px": int(m.sum())}


def _fsafe(name):
    import re
    return re.sub(r"[^\w.+-]", "_", str(name))


class _XLevel:
    """One container level of an explode run: the card, a panel inside it, or the root of a standalone item."""

    def __init__(self, ex, prefix, off, finish, path, root_item=False):
        self.ex, self.prefix, self.off, self.finish, self.path, self.root_item = ex, prefix, off, finish, path, root_item

    def items(self, target, items, ctx, x0, y0, finish, cc):
        """draw_container's hook: kept items are drawn on `target`, every other item becomes one or more parts."""
        k = target.k
        if target is cc:
            off = self.off
        else:
            off = (self.off[0] + int(round((target.ox - cc.ox) * k)), self.off[1] + int(round((target.oy - cc.oy) * k)))
        fins = [f for f in (finish, self.finish) if f]

        def fin(c):
            for f in fins:
                f(c)
        for i, it in enumerate(items or []):
            self.ex.item(self, target, it, i, ctx, x0, y0, fin if fins else None, off)

    def pill(self, cv, spec, box, ctx):
        self.ex.pill(self, cv, spec, box, ctx)


class _Explode:
    def __init__(self, cfg, k):
        self.cfg, self.k = cfg, k
        self.parts, self.kept, self.warn, self.empty = [], [], [], []
        self.slot = 0
        self.names = set()

    # ---- naming, modes, kinds
    def next_slot(self):
        self.slot += 1
        return self.slot

    def uname(self, nm):
        if nm not in self.names:
            self.names.add(nm)
            return nm
        n = 2
        while f"{nm}.{n}" in self.names:
            n += 1
        self.warn.append(f"duplicate part name {nm!r} -> {nm}.{n} (give the items unique ids)")
        self.names.add(f"{nm}.{n}")
        return f"{nm}.{n}"

    def gid(self, level, it, i):
        if it.get("id"):
            return str(it["id"])
        if level.root_item:          # standalone item / text part: the group is its type
            return str(it.get("t"))
        return f"{level.prefix}.{it.get('t')}{i}" if level.prefix else f"{it.get('t')}{i}"

    def mode(self, it, gid, ctx):
        import fnmatch
        m = it.get("explode")
        if m in ("keep", "plate"):
            return "keep"
        if m in ("item", "deep", "rows"):
            return m
        t = it.get("t")
        for pat in self.cfg.get("keep") or []:
            if fnmatch.fnmatchcase(str(t), pat) or fnmatch.fnmatchcase(gid, pat):
                return "keep"
        if t == "rect" and not it.get("id") and not it.get("role") and it.get("w") is not None and it.get("h") is not None:
            if _L(it["w"], ctx.w) * _L(it["h"], ctx.h) >= self.cfg.get("frame_area", 0.15) * ctx.w * ctx.h:
                return "keep"          # a large background rect never moves relative to the plate
        return self.cfg["depth"]

    def resolver(self, it, gid, mode):
        """Text split policy of one item: explicit "split" / "<slot>_split" key, then the "split" globs of the
        explode config, then (deep only) words for a title of >= 2 words at size >= split_min."""
        import fnmatch
        cfg = self.cfg

        def f(slot, text, size):
            if slot in ("", "text") and it.get("t") in ("text", "input"):
                m = it.get("split")
            elif slot == "label" and it.get("type") == "pill":
                m = it.get("split", it.get("label_split"))
            else:
                m = it.get(f"{slot}_split")
            if m is None:
                key = gid + ("." + slot if slot else "")
                for pat, mm in (cfg.get("split") or {}).items():
                    if fnmatch.fnmatchcase(key, pat):
                        m = mm
                        break
            if m is not None:
                return m if m in ("words", "chars", "lines") else None
            if mode == "deep" and slot in ("", "title") and len(str(text).split()) >= 2 and (size or 0) >= cfg.get("split_min", 36):
                return "words"
            return None
        return f

    def kind_of(self, it, ctx):
        if it.get("role"):
            return str(it["role"])
        t = it.get("t")
        if t == "text":
            if _numeric(_plain_text(it)):
                return "value"
            if self.text_size(it, ctx) < 22 or it.get("fill", it.get("color")) in ("fg2", "fg3"):
                return "label"
            return "text"
        if t == "circle" and it.get("text"):
            return "avatar"
        return ITEM_KIND.get(t, "frame")

    def text_size(self, it, ctx):
        if it.get("cap") is not None:
            return size_for_cap(it["cap"], it.get("mag", 1.0), it.get("frame_h"), font_name(it, "Inter Medium"))
        sz = it.get("size")
        return _L(sz, ctx.h) if sz is not None else 16

    def anchor(self, it, ctx, x0, y0):
        if it.get("points"):
            return [min(x0 + _L(p[0], ctx.w) for p in it["points"]), min(y0 + _L(p[1], ctx.h) for p in it["points"])]
        return [x0 + _L(it.get("x"), ctx.w), y0 + _L(it.get("y"), ctx.h)]

    # ---- geometry
    def probe(self, target, it, t, ctx, x0, y0, split, rowlevel=False):
        """Run a hooked drawer with nothing selected: records every sub-part (name, geometry, kind) in draw order.
        Any ink drawn means an ungated stroke (it would be duplicated in every part)."""
        subs = {}
        S = target.like()
        ITEMS[t](S, dict(it, _only=frozenset(), _subs=subs, _split=split, _rowlevel=rowlevel), ctx, x0, y0)
        return subs, bool(S.a[..., 3].any())

    def item_geom(self, target, it, ctx, x0, y0):
        """Geometry box (display px) of a whole item, effects included; None = unknown (residue check skipped)."""
        t = it.get("t")
        try:
            if t in DEEP_ITEMS:
                subs, _ = self.probe(target, it, t, ctx, x0, y0, (lambda slot, text, size: "lines") if t == "text" else None)
                return _union(*[tuple(r["box"]) for r in subs.values() if r["box"]])
            x, y, w, h = _geo(it, ctx, x0, y0)
            fx = {kk: it[kk] for kk in ("shadow", "glow") if kk in it}
            m = _fx_margin(fx) + 2
            if t in ("rect", "image") and w is not None and h is not None:
                return _grow((x, y, x + w, y + h), m)
            if t in ("circle", "avatar"):
                dd = _L(it["d"], ctx.w)
                return _grow((x, y, x + dd, y + dd), 2)
            if t == "icon":
                s = _L(it.get("size", 24), ctx.h)
                bg = it.get("bg")
                p = _L((bg if isinstance(bg, dict) else {}).get("pad", s * 0.4), s) if bg else 0
                return _grow((x, y, x + s, y + s), p + 2)
            if t == "app_icon":
                s = _L(it.get("size", 64), ctx.h)
                return _grow((x, y, x + s, y + s), _fx_margin({"shadow": it.get("shadow", [{"y": s * 0.05, "blur": s * 0.16}])}) + 2)
            if t == "sparkline":
                return _grow((x, y, x + w, y + h), max(2.5, h * 0.085) * 6 + max(1.5, h * 0.06) + 4)
            if t == "badge":
                return _grow(_badge(Cv(1, 1, self.k), x, y, it.get("text", "New"), ctx, _L(it.get("h", 26), ctx.h), it.get("color", "accent"),
                                    it.get("fill"), it.get("text_color"), it.get("dot", False), it.get("icon"), it.get("solid", False),
                                    it.get("anchor", "la"), it.get("size"), draw=False), 2)
            if t == "line":
                pts = [(x0 + _L(p[0], ctx.w), y0 + _L(p[1], ctx.h)) for p in it["points"]]
                b = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
                if it.get("fill_below"):
                    b = (b[0], b[1], b[2], max(b[3], y0 + _L(it["base"], ctx.h) if "base" in it else b[3]))
                return _grow(b, it.get("width", 3) + 3)
            if t == "divider":
                wd = it.get("width", 1)
                if it.get("h") is not None:
                    return _grow((x, y, x, y + _L(it["h"], ctx.h)), wd + 2)
                return _grow((x, y, x + _L(it.get("w", "100%"), ctx.w), y), wd + 2)
            if t == "glow":
                if it.get("d") is not None:
                    w = h = _L(it["d"], ctx.w)
                return _blob_box(x + w / 2, y + h / 2, w / 2, h / 2, it.get("blur", min(w, h) * 0.3))
            if t == "sparkle":
                s = _L(it.get("size", 24), ctx.h)
                return _union(_grow((x, y, x + s, y + s), 2), _blob_box(x + s / 2, y + s / 2, s * 0.3, s * 0.3, s * 0.35))
            if t == "dots":
                d, gap = it.get("d", 12), it.get("gap", 8)
                n = len(it.get("colors", ["#FF5F57", "#FEBC2E", "#28C840"]))
                return _grow((x, y, x + n * (d + gap), y + d), 2)
            if t == "panel" and w is not None and h is not None:
                return _grow((x, y, x + w, y + h), container_pad(dict(it, radius=it.get("r", 18))) + 2)
        except Exception as e:  # geometry is advisory: never fail the explode on it
            self.warn.append(f"geometry of {t}: {e}")
        return None

    # ---- items
    def item(self, level, target, it, i, ctx, x0, y0, fin, off):
        t = it.get("t")
        gid = self.gid(level, it, i)
        mode = self.mode(it, gid, ctx)
        path = level.path + (i,)
        anc = self.anchor(it, ctx, x0, y0)
        if mode == "keep":
            draw_items(target, [it], ctx, x0, y0)
            self.kept.append(gid)
            return
        if t == "panel" and it.get("explode") != "item":   # panels recurse at every depth; "explode": "item" = one part
            sub = _XLevel(self, gid, off, fin, path)
            pit = dict(it, _hook=sub)
            if self.cfg.get("frames") == "part":    # the panel body is a part ("frame") under its children
                slot = self.next_slot()
                P = target.like()
                ITEMS["panel"](P, pit, ctx, x0, y0)
                if fin:
                    fin(P)
                self.store(P, off, slot, gid, gid, "frame", self.item_geom(target, dict(it, items=[]), ctx, x0, y0), None, anc, path, None, None,
                           level.prefix or None)
            else:                                     # the body goes with the plate ("frames" never move)
                ITEMS["panel"](target, pit, ctx, x0, y0)
                self.kept.append(gid + ".body")
            return
        if mode == "item" and t == "text" and it.get("split") in ("words", "chars", "lines"):
            mode = "deep"            # an explicit text split applies at every depth
        if mode in ("deep", "rows") and t in DEEP_ITEMS:
            split = self.resolver(it, gid, mode)
            if t != "text" or split("", _plain_text(it), self.text_size(it, ctx)):
                subs, ungated = self.probe(target, it, t, ctx, x0, y0, split, mode == "rows")
                if ungated:
                    self.warn.append(f"{gid}: the {t} drawer draws strokes outside its sub-parts; kept whole")
                elif subs:
                    for nm, rec in subs.items():
                        sel = dict(it, _only=frozenset([nm]), _subs=None, _split=split, _rowlevel=mode == "rows")
                        if level.root_item and rec["base"]:      # standalone item: its own plate is NAME.plate.png
                            ITEMS[t](target, sel, ctx, x0, y0)
                            self.kept.append(f"{gid}.{nm}")
                            continue
                        slot = self.next_slot()
                        P = target.like()
                        ITEMS[t](P, sel, ctx, x0, y0)
                        if fin:
                            fin(P)
                        self.store(P, off, slot, f"{gid}.{nm}", gid, rec["kind"] or ITEM_KIND.get(t, "frame"), rec["box"], rec["x_frac"], anc,
                                   path, nm, rec.get("text"), level.prefix or None, rec.get("y_frac"))
                    return
        slot = self.next_slot()
        P = target.like()
        draw_items(P, [it], ctx, x0, y0)
        if fin:
            fin(P)
        txt = _plain_text(it) if t == "text" else (str(it.get("text")) if t == "badge" and it.get("text") is not None else None)
        self.store(P, off, slot, gid, gid, self.kind_of(it, ctx), self.item_geom(target, it, ctx, x0, y0), None, anc, path, None, txt,
                   level.prefix or None)

    def pill(self, level, cv, spec, box, ctx):
        """A pill's label: parts "icon", "label" (or "label.w{j}" / "label.c{j}") and "dot"."""
        sres = self.resolver(dict(spec, type="pill"), "label", self.cfg["depth"])
        subs = {}
        S = cv.like()
        _pill_label(S, spec, box, ctx, it={"_only": frozenset(), "_subs": subs, "_split": sres})
        for nm, rec in subs.items():
            slot = self.next_slot()
            P = cv.like()
            _pill_label(P, spec, box, ctx, it={"_only": frozenset([nm]), "_subs": None, "_split": sres})
            b = rec["box"]
            self.store(P, (0, 0), slot, nm, nm.split(".")[0], rec["kind"] or "label", b, rec["x_frac"],
                       [b[0], b[1]] if b else [box[0], box[1]], (), nm, rec.get("text"))

    # ---- one drawn part: tight alpha bbox in canvas px
    def store(self, P, off, slot, name, group, kind, geom, xf, anchor, path, sub, text, parent=None, yf=None):
        al = P.a[..., 3]
        rows = np.flatnonzero(al.any(1))
        if not len(rows):
            self.empty.append(name)
            return
        cols = np.flatnonzero(al.any(0))
        r0, r1, c0, c1 = int(rows[0]), int(rows[-1]) + 1, int(cols[0]), int(cols[-1]) + 1
        self.parts.append({"slot": slot, "name": self.uname(name), "group": group, "kind": kind, "geom": list(geom) if geom else None,
                           "x_frac": xf, "anchor": anchor, "path_": list(path), "sub": sub, "text": text, "parent": parent, "y_frac": yf,
                           "arr": P.a[r0:r1, c0:c1].copy(), "bb": [c0 + off[0], r0 + off[1], c1 + off[0], r1 + off[1]]})


def _explode_setup(spec, k, root):
    """Draw the plate of `spec` at scale k with every item routed through `root`. Returns (plate RGBA array,
    display [W, H], pad, container origin (drawing display px), glass side images, canvas top-left (drawing display px))."""
    typ = spec["type"]
    if typ in ("card", "pill", "screen"):
        info = (_p_screen if typ == "screen" else _p_card)(spec, k, None, hook=root)
        pad = info["pad"]
        return np.asarray(info["img"]).copy(), info["display"], pad, (pad, pad), info.get("extra") or {}, (0.0, 0.0)
    if typ == "text":   # standalone text part: the canvas of _p_text, the text drawn as a text item
        sp = dict(spec)
        fname = font_name(sp, "Inter Bold")
        sp.setdefault("font", fname)
        sp.setdefault("fill", sp.get("color", "#ffffff"))
        size = sp.get("size")
        if sp.get("cap") is not None:
            size = size_for_cap(sp["cap"], sp.get("mag", 1.0), sp.get("frame_h"), fname)
        size = size or 120
        sp["size"] = size
        sp.pop("cap", None)
        fx = {kk: sp[kk] for kk in ("shadow", "glow") if kk in sp}
        m = max(shadow_pad(shadow_list(fx.get("shadow"))), fx["glow"].get("blur", 40) * 1.5 if fx.get("glow") else 0, size * 0.08)
        m = int(math.ceil(m + sp.get("pad", 0)))
        sp["anchor"] = "la"
        box = measure_text(k, 0, 0, sp, fname)
        W, H = int(math.ceil(box[2] - box[0] + 2 * m)), int(math.ceil(box[3] - box[1] + 2 * m))
        cv = Cv(W, H, k, box[0] - m, box[1] - m)
        it = {kk: v for kk, v in sp.items() if kk not in ("type", "scale", "mag", "defocus", "chroma", "opacity", "pad", "split")}
        it.update(t="text", x=0, y=0)
        if spec.get("split") in ("words", "chars", "lines", "none"):
            it["split"] = spec["split"]
        root.root_item = True
        root.items(cv, [it], Ctx(W, H, THEMES["dark"], "#000000"), 0, 0, None, cv)
        return cv.a.copy(), [W, H], m, (0.0, 0.0), {}, (cv.ox, cv.oy)
    cv, it, ctx, ox, oy, info = _item_setup(spec, k)
    if cv is None:
        raise ValueError(f"explode: the {typ} item draws nothing")
    root.root_item = True
    root.items(cv, [it], ctx, ox, oy, None, cv)
    return cv.a.copy(), info["display"], info["pad"], (ox, oy), {}, (cv.ox, cv.oy)


def _snap_parts(parts, plate, ref):
    """Rest-exact quantisation. A part PNG stores straight 8-bit alpha, so a faint pixel made of several strokes
    (tracks, glows, focus rings) loses up to 0.5/255 of alpha; composited over a contrasting plate that is a 1-level
    error on ~25 % of its pixels (double rounding). For every pixel where the part is the topmost ink at rest, pick
    alpha +-1 / colour so that plate + earlier parts + this part reproduces the one-piece render exactly. Only pixels
    the part already covers change (alpha stays >= 1), so the residue check and the part bboxes are unaffected; the
    look of a part over any other background moves by at most 1/255 alpha."""
    H, W = plate.shape[:2]
    later = np.zeros((H, W), np.int32)
    for p in parts:
        x0, y0, x1, y1 = p["bb"]
        later[y0:y1, x0:x1] += p["arr"][..., 3] > 0
    C = Cv(1, 1, 1)
    C.w, C.h, C.a = W, H, plate.copy()
    for p in parts:
        x0, y0, x1, y1 = p["bb"]
        A = p["arr"]
        ink = A[..., 3] > 0
        later[y0:y1, x0:x1] -= ink
        top = ink & (later[y0:y1, x0:x1] == 0)
        if top.any():
            B = C.a[y0:y1, x0:x1][top].astype(np.float32) * (1.0 / 255)
            R = ref[y0:y1, x0:x1][top].astype(np.float32)
            S = A[top].astype(np.float32)
            Ba = B[:, 3:4]
            best, best_err = S, None
            for da in (None, 0, -1, 1):
                if da is None:       # the stored value as it is
                    cand = S
                else:
                    al = np.clip(S[:, 3:4] + da, 1, 255)
                    a = al * (1.0 / 255)
                    keep = Ba * (1 - a)
                    oa = a + keep
                    c = (R[:, :3] * (1.0 / 255) * oa - B[:, :3] * keep) / a
                    cand = np.concatenate([np.clip(np.round(c * 255), 0, 255), al], 1)
                sa = cand[:, 3:4] * (1.0 / 255)
                keep = Ba * (1 - sa)
                oa = sa + keep
                rgb = (cand[:, :3] * (1.0 / 255) * sa + B[:, :3] * keep) / np.maximum(oa, 1e-6)
                out = np.concatenate([np.clip(rgb * 255 + 0.5, 0, 255).astype(np.uint8), np.clip(oa * 255 + 0.5, 0, 255).astype(np.uint8)], 1)
                err = np.abs(out.astype(np.float32) - R).sum(1) + 1e-3 * np.abs(cand - S).sum(1)
                # never repaint: the premultiplied colour may move by at most 1 level (quantisation, not content)
                moved = np.abs(cand[:, :3] * cand[:, 3:4] - S[:, :3] * S[:, 3:4]).max(1) * (1.0 / 255)
                err = np.where(moved <= 1.0, err, np.inf)
                if best_err is None:
                    best, best_err = cand, err
                else:
                    w = err < best_err
                    best = np.where(w[:, None], cand, best)
                    best_err = np.where(w, err, best_err)
            A = A.copy()
            A[top] = best.astype(np.uint8)
            p["arr"] = A
        C.over(x0, y0, A.astype(np.float32) / 255.0)


def explode(spec, outdir, depth=None, name=None, stages=None, crop_pad=None, scale=None, sheet=False, cache=False, strict=False,
            snap=True):
    """Split a rendered card / dashboard / item spec into exact, cropped part PNGs (EXPLODE).

    Writes OUTDIR/NAME.png (one-piece, = render()), NAME.plate.png (everything that never moves relative to the plate:
    container, rim, sheen, shadow, kept items such as dividers, panel bodies, large background rects; same canvas as
    NAME.png), NAME.<part>.png for every part (cropped to its alpha bbox + crop_pad PNG px), NAME.parts.json and, with
    stages, cumulative composites NAME.stage{k}.png (plate + the groups of stages 1..k, same canvas as NAME.png).
    sheet=True adds NAME.check.png. depth "item" (default): one part per item (panels recurse; their body stays on the
    plate); "deep": registered drawers (DEEP_ITEMS) split into sub-parts through draw hooks (it["_only"]; names in
    EXPLODE_SUBS), titles into words; unregistered drawers stay one part. Item keys: "id" (group name), "role" (part
    kind), "explode": "item" | "deep" | "rows" (tables) | "keep" (plate), "split": "words" | "chars" | "lines" | "none"
    (text, input, pill; "<slot>_split" for toast title / sub and checkbox label).
    Spec key "explode": {depth, keep, frames: "plate"|"part", frame_area, split_min, split: {glob: mode}, merge: [[globs]],
    group: {glob: group}, min_area, stages, crop_pad, name}. stages: True / "groups" (one per group in reading order),
    "rows" (one per reading band) or a list of group-glob lists. snap: rest-exact quantisation (_snap_parts; the raw
    numbers stay in verify["raw"]). cache: reuse NAME.parts.json when its "hash" matches. Returns the parts dict
    (= NAME.parts.json); "ok" is False when the verify (mean < 0.1/255, p99 <= 2) or a residue check failed
    (strict=True raises ValueError instead)."""
    import fnmatch, hashlib
    spec = json.loads(json.dumps(spec))
    cfg = dict(EXPLODE_DEFAULTS)
    cfg.update(spec.pop("explode", None) or {})
    if depth:
        cfg["depth"] = depth
    if cfg["depth"] not in ("item", "deep"):
        raise ValueError(f"explode depth must be item or deep, not {cfg['depth']!r}")
    name = str(name or cfg.get("name") or spec.get("id") or "card")
    stages = cfg.get("stages") if stages is None else stages
    crop_pad = int(cfg.get("crop_pad", 2) if crop_pad is None else crop_pad)
    typ = spec.get("type")
    if typ not in ("card", "pill", "screen", "text") and typ not in ITEMS:
        raise ValueError(f"explode: part type {typ!r} has no parts (card, pill, screen, text or a card item type)")
    warns = []
    for kk in ("defocus", "chroma", "opacity"):
        if spec.get(kk) not in (None, 0, 1.0) or (kk != "opacity" and spec.get(kk)):
            warns.append(f"{kk} dropped: parts cannot carry a whole-card {kk}; set it on the layers")
        spec.pop(kk, None)
    os.makedirs(outdir, exist_ok=True)
    base = os.path.join(os.path.abspath(outdir), _fsafe(name))
    kd = {"v": EXPLODE_VERSION, "spec": spec, "cfg": cfg, "stages": stages, "crop_pad": crop_pad, "scale": scale,
          "sheet": bool(sheet), "snap": bool(snap)}
    if typ == "pill":   # r10: pill labels are laid out by pill_layout (ink-centred, trailing arrow): old pill caches are stale
        kd["pill_layout"] = PILL_LAYOUT_VERSION
    key = json.dumps(kd, sort_keys=True, default=str)
    hsh = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
    jpath = base + ".parts.json"
    if cache and os.path.exists(jpath):
        try:
            with open(jpath, encoding="utf-8") as fh:
                old = json.load(fh)
            if old.get("hash") == hsh and all(os.path.exists(p["path"]) for p in old["parts"]) and \
                    all(os.path.exists(s_["path"]) for s_ in old.get("stages") or []):
                old["cached"] = True
                return old
        except (OSError, ValueError, KeyError):
            pass
    one = render(spec, base + ".png", scale)
    k = one["scale"]
    ref = np.asarray(Image.open(one["path"]).convert("RGBA"))
    ex = _Explode(cfg, k)
    root = _XLevel(ex, "", (0, 0), None, ())
    plate, disp, pad, (rox, roy), extra, (gx0, gy0) = _explode_setup(spec, k, root)
    if plate.shape != ref.shape:
        raise RuntimeError(f"explode: plate {plate.shape} and one-piece {ref.shape} canvases differ")
    MH, MW = plate.shape[:2]
    f = disp[0] / MW                     # display px per PNG px (= 1/k when W*k is whole)
    # coordinates: drawing display px d -> canvas PNG px (d - gx0) / f; canvas px X -> container px X * f + gx0 - rox
    parts = sorted(ex.parts, key=lambda p: p["slot"])
    warns += ex.warn

    # ---- crop to the canvas, merge / regroup / fold tiny parts
    for p in parts:
        x0, y0, x1, y1 = p["bb"]
        X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(MW, x1), min(MH, y1)
        if X1 <= X0 or Y1 <= Y0:
            p["arr"] = None
            continue
        if (X0, Y0, X1, Y1) != (x0, y0, x1, y1):
            p["arr"] = p["arr"][Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
            p["bb"] = [X0, Y0, X1, Y1]
    parts = [p for p in parts if p["arr"] is not None]
    for grp in cfg.get("merge") or []:
        pats = [grp] if isinstance(grp, str) else list(grp)
        sel = [p for p in parts if any(fnmatch.fnmatchcase(p["name"], q) for q in pats)]
        if len(sel) < 2:
            continue
        bx = [min(p["bb"][0] for p in sel), min(p["bb"][1] for p in sel), max(p["bb"][2] for p in sel), max(p["bb"][3] for p in sel)]
        c = Cv(1, 1, k)
        c.w, c.h = bx[2] - bx[0], bx[3] - bx[1]
        c.a = np.zeros((c.h, c.w, 4), np.uint8)
        for p in sel:
            c.over(p["bb"][0] - bx[0], p["bb"][1] - bx[1], p["arr"].astype(np.float32) / 255.0)
        head = sel[0]
        gu = _union(*[tuple(p["geom"]) for p in sel if p["geom"]])
        head.update(arr=c.a, bb=bx, geom=list(gu) if gu else None, merged=[p["name"] for p in sel], text=None)
        parts = [p for p in parts if p is head or all(p is not q for q in sel)]
    for pat, g in (cfg.get("group") or {}).items():
        for p in parts:
            if fnmatch.fnmatchcase(p["name"], pat) or fnmatch.fnmatchcase(p["group"], pat):
                p["group"] = g
    ma = float(cfg.get("min_area") or 0)
    if ma > 0:
        keep = []
        for i, p in enumerate(parts):
            area = (p["bb"][2] - p["bb"][0]) * (p["bb"][3] - p["bb"][1]) * f * f
            hit = any(not (q["bb"][2] <= p["bb"][0] or q["bb"][0] >= p["bb"][2] or q["bb"][3] <= p["bb"][1] or q["bb"][1] >= p["bb"][3])
                      for q in parts[i + 1:])
            if area < ma and not hit:
                c = Cv(1, 1, k)
                c.w, c.h, c.a = MW, MH, plate
                c.over(p["bb"][0], p["bb"][1], p["arr"].astype(np.float32) / 255.0)
                ex.kept.append(p["name"])
            else:
                keep.append(p)
        parts = keep

    # ---- residue check (C9): alpha bbox vs its own geometry, alpha mass outside the geometry
    tol = 2 + k
    errors = []
    for p in parts:
        p["residue"] = None
        if not p["geom"]:
            continue
        g = p["geom"]
        G = [(g[0] - gx0) / f - tol, (g[1] - gy0) / f - tol, (g[2] - gx0) / f + tol, (g[3] - gy0) / f + tol]
        G = [max(0.0, G[0]), max(0.0, G[1]), min(float(MW), G[2]), min(float(MH), G[3])]
        x0, y0, x1, y1 = p["bb"]
        ga = max(1.0, (G[2] - G[0]) * (G[3] - G[1]))
        al = p["arr"][..., 3].astype(np.float64)
        tot = al.sum()
        gx_0, gy_0 = int(math.floor(G[0])) - x0, int(math.floor(G[1])) - y0
        gx_1, gy_1 = int(math.ceil(G[2])) - x0, int(math.ceil(G[3])) - y0
        inside = al[max(0, gy_0):max(0, gy_1), max(0, gx_0):max(0, gx_1)].sum()
        out = float((tot - inside) / max(tot, 1e-9))
        ratio = (x1 - x0) * (y1 - y0) / ga
        p["residue"] = {"bbox": round(ratio, 3), "out": round(out, 5)}
        if ratio > RESIDUE_BBOX or out > RESIDUE_OUT:
            errors.append(f"residue {p['name']}: alpha bbox {ratio:.2f}x its geometry, {out * 100:.2f} % of its alpha outside it")

    # ---- verify: plate + parts (draw order) vs the one-piece render (after the rest-exact quantisation)
    def composite(sel):
        c = Cv(1, 1, k)
        c.w, c.h = MW, MH
        c.a = plate.copy()
        for p in sel:
            c.over(p["bb"][0], p["bb"][1], p["arr"].astype(np.float32) / 255.0)
        return c.a
    raw = None
    if snap and parts:
        raw = _diff_stats(composite(parts), ref)
        _snap_parts(parts, plate, ref)
    full = composite(parts)
    ver = _diff_stats(full, ref)
    if raw is not None:
        ver["raw"] = raw
    if ver["max"] > 8:   # mean / p99 pass but a few pixels are far off: usually a draw-order clash between two parts
        ys_, xs_ = np.nonzero(np.abs(_premul(full) - _premul(ref)).max(-1) > 8)
        warns.append(f"verify max {ver['max']} at {len(xs_)} px around canvas px ({int(xs_.mean())}, {int(ys_.mean())}): "
                     f"a local mismatch (parts that interleave in the drawer's order?)")
    ver["ok"] = ver["mean"] < VERIFY_MEAN and ver["p99"] <= VERIFY_P99
    if not ver["ok"]:
        errors.append(f"verify: plate + parts differ from the one-piece render (mean {ver['mean']}, p99 {ver['p99']}; "
                      f"limits {VERIFY_MEAN} / {VERIFY_P99}): an item kept on the plate sits above a part, or a drawer is not exact")

    # ---- groups in reading order: bands of max(48 px, 8 % of the container height), then left to right
    ch = spec.get("h") if isinstance(spec.get("h"), (int, float)) else (disp[1] - 2 * pad)
    band = max(48.0, 0.08 * ch)
    gfirst = {}
    for p in parts:
        gfirst.setdefault(p["group"], p)
    ganc = {g: [p["anchor"][0] - rox, p["anchor"][1] - roy] for g, p in gfirst.items()}
    bands, cur, top = [], [], None
    for g in sorted(ganc, key=lambda g: (ganc[g][1], ganc[g][0])):
        if cur and ganc[g][1] - top > band:
            bands.append(cur)
            cur = []
        if not cur:
            top = ganc[g][1]
        cur.append(g)
    if cur:
        bands.append(cur)
    bands = [sorted(b, key=lambda g: (ganc[g][0], ganc[g][1])) for b in bands]
    reading = [g for b in bands for g in b]
    rank = {g: i for i, g in enumerate(reading)}
    band_of = {g: bi for bi, b in enumerate(bands) for g in b}

    # ---- write PNGs and the manifest (box / anchor / geom: container px, origin = the container's top-left corner)
    W, H = disp
    rx0, ry0 = rox - gx0, roy - gy0      # container origin, display px from the canvas' top-left corner

    def cbox(b):
        return [round(b[0] * f - rx0, 3), round(b[1] * f - ry0, 3), round(b[2] * f - rx0, 3), round(b[3] * f - ry0, 3)]
    plate_path = _save(Image.fromarray(plate, "RGBA"), base + ".plate.png")
    plate_extra = {}
    for nm, im in extra.items():
        if not nm.startswith("edge"):
            plate_extra[nm] = _save(im, _side(base + ".plate.png", nm))
    out_parts = [{"name": "plate", "uid": f"{_fsafe(name)}.plate", "kind": "plate", "group": "plate", "item": None, "order": 0,
                  "path": plate_path, "w": W, "h": H,
                  "off": [0.0, 0.0], "box": [round(-rx0, 3), round(-ry0, 3), round(W - rx0, 3), round(H - ry0, 3)], "anchor": [0.0, 0.0],
                  "x_frac": None, "px": [MW, MH], "empty": not bool(plate[..., 3].any())}]
    for i, p in enumerate(parts, 1):
        x0, y0, x1, y1 = p["bb"]
        cp = crop_pad
        X0, Y0, X1, Y1 = max(0, x0 - cp), max(0, y0 - cp), min(MW, x1 + cp), min(MH, y1 + cp)
        arr = np.zeros((Y1 - Y0, X1 - X0, 4), np.uint8)
        arr[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] = p["arr"]
        path = _save(Image.fromarray(arr, "RGBA"), f"{base}.{_fsafe(p['name'])}.png")
        cx, cy = (X0 + X1) / 2 * f, (Y0 + Y1) / 2 * f
        g = p["geom"]
        ent = {"name": p["name"], "uid": f"{_fsafe(name)}.{_fsafe(p['name'])}", "kind": p["kind"], "group": p["group"],
               "item": p["path_"][0] if p["path_"] else None, "order": i,
               "path": path, "w": round((X1 - X0) * f, 3), "h": round((Y1 - Y0) * f, 3),
               "off": [round(cx - W / 2, 3), round(cy - H / 2, 3)], "box": cbox([X0, Y0, X1, Y1]),
               "anchor": [round(p["anchor"][0] - rox, 3), round(p["anchor"][1] - roy, 3)],
               "x_frac": p["x_frac"], "px": [X1 - X0, Y1 - Y0], "item_path": p["path_"], "sub": p["sub"], "parent": p["parent"],
               "read": rank.get(p["group"]), "band": band_of.get(p["group"]),
               "geom": [round(g[0] - rox, 2), round(g[1] - roy, 2), round(g[2] - rox, 2), round(g[3] - roy, 2)] if g else None,
               "residue": p["residue"]}
        if p.get("text") is not None:
            ent["text"] = p["text"]
        if p.get("y_frac") is not None:
            ent["y_frac"] = p["y_frac"]
        if p.get("merged"):
            ent["merged"] = p["merged"]
        out_parts.append(ent)

    # ---- stages: cumulative composites for collapse (plate + every part of the groups of stages 1..k, draw order)
    st_out = []
    if stages:
        if stages is True or stages == "groups":
            spec_st = [[g] for g in reading]
        elif stages == "rows":
            spec_st = [list(b) for b in bands]
        else:
            spec_st, used = [], set()
            for st in stages:
                pats = [st] if isinstance(st, str) else list(st)
                gs = [g for g in reading if g not in used and any(fnmatch.fnmatchcase(g, q) for q in pats)]
                if not gs:
                    warns.append(f"stage {pats} matches no new group")
                    continue
                used.update(gs)
                spec_st.append(gs)
            rest = [g for g in reading if g not in used]
            if rest:
                warns.append(f"groups in no stage (never collapsed): {', '.join(rest)}")
        have = set()
        for si, gs in enumerate(spec_st, 1):
            have.update(gs)
            sel = [p for p in parts if p["group"] in have]
            sp_ = _save(Image.fromarray(composite(sel), "RGBA"), f"{base}.stage{si}.png")
            st_out.append({"k": si, "path": sp_, "groups": list(gs), "parts": [p["name"] for p in parts if p["group"] in gs],
                           "cum_groups": [g for g in reading if g in have]})
    groups = [{"group": g, "read": rank[g], "band": band_of[g], "anchor": [round(v, 3) for v in ganc[g]],
               "parts": [p["name"] for p in parts if p["group"] == g]} for g in reading]
    res = {"version": EXPLODE_VERSION, "name": name, "type": typ, "depth": cfg["depth"], "hash": hsh, "display": [W, H],
           "canvas_pad": pad, "origin": [round(rx0, 3), round(ry0, 3)], "scale": k, "px": [MW, MH], "crop_pad": crop_pad,
           "one_piece": one["path"], "plate": plate_path, "plate_extra": plate_extra,
           "verify": ver, "residue": {"checked": sum(1 for p in parts if p["residue"]), "failed": [e for e in errors if e.startswith("residue")],
                                      "limits": {"bbox": RESIDUE_BBOX, "out": RESIDUE_OUT}},
           "ok": not errors, "errors": errors, "warnings": warns, "kept": ex.kept, "empty": ex.empty,
           "parts": out_parts, "groups": groups, "stages": st_out}
    if sheet:
        res["sheet"] = explode_sheet(res, base + ".check.png")
    with open(jpath, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1, ensure_ascii=False)
    if strict and errors:
        raise ValueError("explode failed: " + "; ".join(errors))
    return res


KIND_COLORS = {"plate": "#888888", "frame": "#9CA3AF", "icon": "#F59E0B", "label": "#0099FF", "text": "#52AEFF", "word": "#60A5FA",
               "char": "#818CF8", "value": "#F472B6", "chip": "#FB923C", "badge": "#FB7185", "avatar": "#A3E635", "dot": "#FDE047",
               "row": "#2DD4BF", "bar": "#C084FC", "line": "#F43F5E", "area": "#E879F9", "grid": "#94A3B8", "tooltip": "#FACC15",
               "track": "#64748B", "fill": "#8A8F98", "knob": "#4ADE80", "check": "#34D399", "field": "#93C5FD", "caret": "#FDA4AF",
               "image": "#FCD34D", "glow": "#F0ABFC"}


def explode_sheet(res, out, width=1600):
    """Check sheet: (top) the one-piece render with every part's crop box drawn in its kind colour and named;
    (bottom) every part alone on a dark tile with its alpha boosted (a ** 0.35) so residue (faint ghost strokes outside
    the part) shows, labelled with name, kind, PNG size and the residue numbers."""
    ref = Image.open(res["one_piece"]).convert("RGBA")
    MW, MH = ref.size
    s = min(1.0, width / MW)
    tw, th = int(MW * s), int(MH * s)
    chk = (np.indices((th, tw)).sum(0) // 12) % 2
    bga = np.zeros((th, tw, 4), np.uint8)
    bga[..., 3] = 255
    bga[..., :3] = 40
    bga[chk == 1, :3] = (52, 52, 60)
    bg = Image.fromarray(bga, "RGBA")
    bg.alpha_composite(ref.resize((tw, th), Image.LANCZOS))
    d = ImageDraw.Draw(bg)
    fnt = font("Inter Medium", 11)
    sx = tw / res["display"][0]
    ox, oy = res["origin"]
    for p in res["parts"][1:]:
        b = p["box"]
        x0, y0, x1, y1 = (b[0] + ox) * sx, (b[1] + oy) * sx, (b[2] + ox) * sx, (b[3] + oy) * sx
        col = KIND_COLORS.get(p["kind"], "#FFFFFF")
        d.rectangle([x0, y0, x1, y1], outline=col, width=1)
        d.text((x0 + 2, y0 + 1), p["name"], font=fnt, fill=col)
    T = 200
    tiles = []
    for p in res["parts"][1:]:
        im = Image.open(p["path"]).convert("RGBA")
        a = np.asarray(im).astype(np.float32)
        vis = np.zeros(a.shape[:2] + (4,), np.uint8)
        vis[..., :3] = np.clip(a[..., :3] * 0.6 + 255 * 0.4, 0, 255).astype(np.uint8)
        vis[..., 3] = (((a[..., 3] / 255.0) ** 0.35) * 255).astype(np.uint8)
        sc = min(1.0, (T - 8) / max(1, im.width), (T - 40) / max(1, im.height))
        vim = Image.fromarray(vis, "RGBA").resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.BILINEAR)
        tile = Image.new("RGBA", (T, T), (24, 24, 30, 255))
        tile.alpha_composite(vim, ((T - vim.width) // 2, 34 + (T - 40 - vim.height) // 2))
        td = ImageDraw.Draw(tile)
        td.text((4, 2), p["name"][:32], font=fnt, fill=KIND_COLORS.get(p["kind"], "#FFFFFF"))
        r = p.get("residue")
        td.text((4, 16), f"{p['kind']} {p['px'][0]}x{p['px'][1]}" + (f" bb{r['bbox']:.2f} out{r['out'] * 100:.2f}%" if r else ""),
                font=fnt, fill="#BBBBBB")
        tiles.append(tile)
    cols = max(1, max(tw, 1000) // T)
    rows_ = (len(tiles) + cols - 1) // cols
    head = 30
    sheet = Image.new("RGBA", (max(tw, cols * T), th + head + rows_ * T), (18, 18, 22, 255))
    sheet.alpha_composite(bg, (0, head))
    v = res["verify"]
    ImageDraw.Draw(sheet).text((8, 8), f"{res['name']}  depth {res['depth']}  {len(res['parts']) - 1} parts + plate  verify mean {v['mean']} "
                                       f"p99 {v['p99']}  residue failed {len(res['residue']['failed'])}  {'OK' if res['ok'] else 'FAIL'}",
                               font=font("Inter SemiBold", 14), fill="#FFFFFF" if res["ok"] else "#FB7185")
    for i, t in enumerate(tiles):
        sheet.alpha_composite(t, ((i % cols) * T, th + head + (i // cols) * T))
    return _save(sheet.convert("RGB"), out)


def _explode_cli(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="ui.py explode", description="Split a card / item spec into exact cropped part PNGs + NAME.parts.json")
    ap.add_argument("spec", help="spec JSON file or inline JSON")
    ap.add_argument("outdir")
    ap.add_argument("--depth", choices=["item", "deep"])
    ap.add_argument("--crop-pad", type=int, dest="crop_pad", help="PNG px kept around each part's alpha bbox (default 2)")
    ap.add_argument("--name")
    ap.add_argument("--stages", nargs="?", const=True, default=None,
                    help="cumulative stage composites: no value = one per group in reading order; 'rows' = one per reading band; "
                         "or a JSON list of group-glob lists")
    ap.add_argument("--scale", type=float)
    ap.add_argument("--sheet", action="store_true", help="also write NAME.check.png (part boxes + alpha-boosted parts)")
    ap.add_argument("--cache", action="store_true", help="reuse NAME.parts.json when the spec and options are unchanged")
    a = ap.parse_args(argv)
    if a.spec.lstrip().startswith("{"):
        spec = json.loads(a.spec)
    else:
        with open(a.spec, encoding="utf-8") as fh:
            spec = json.load(fh)
    st = a.stages
    if isinstance(st, str) and st not in ("rows", "groups"):
        st = json.loads(st)
    res = explode(spec, a.outdir, a.depth, a.name, st, a.crop_pad, a.scale, sheet=a.sheet, cache=a.cache)
    v = res["verify"]
    print(f"{res['name']}: {len(res['parts']) - 1} parts + plate, {len(res['stages'])} stages, depth {res['depth']}, scale {res['scale']}; "
          f"verify mean {v['mean']} p99 {v['p99']} max {v['max']}; residue checked {res['residue']['checked']}, "
          f"failed {len(res['residue']['failed'])}")
    for w in res["warnings"]:
        print("WARN", w)
    for e in res["errors"]:
        print("ERROR", e)
    print(os.path.join(os.path.abspath(a.outdir), _fsafe(res["name"]) + ".parts.json"))
    return 0 if res["ok"] else 2


def demo(outdir):
    parts = {
        "card": {"type": "card", "w": 520, "h": 300, "radius": 28, "fill": "#14161fee", "border": ["#ffffff22", 1],
                 "shadow": {"blur": 40, "y": 24, "color": "#00000088"},
                 "items": [{"t": "text", "x": 28, "y": 28, "text": "Revenue", "font": "Inter Medium", "size": 18, "color": "#9aa0b4"},
                           {"t": "text", "x": 28, "y": 54, "text": "$48,920", "font": "Inter SemiBold", "size": 40, "color": "#ffffff"},
                           {"t": "bars", "x": 28, "y": 140, "w": 464, "h": 120, "values": [.3, .45, .4, .6, .55, .8, .7, .95],
                            "fill": "#ffffff22", "highlight": 7, "hfill": "#0099FF", "r": 6}]},
        "pill": {"type": "pill", "w": 220, "h": 56, "fill": "#0099FF", "text": "Get started", "size": 20, "icon_dot": "#ffffff"},
        "cursor": {"type": "cursor", "size": 34},
        "ring": {"type": "ring", "size": 44},
        "glow": {"type": "glow", "r": 300, "color": "#0099FF"},
        "bg": {"type": "bg", "base": "#090a10", "blobs": [{"xy": [400, 300], "r": 380, "color": "#3b2bff55"}, {"xy": [1500, 800], "r": 420, "color": "#ff3bd433"}],
               "grid": {"step": 36, "dot": 2, "color": "#ffffff18"}, "vignette": 0.5, "noise": 0.012},
    }
    for name, s in parts.items():
        print(name, json.dumps(render(s, os.path.join(outdir, name + ".png"))))


def _list():
    print("parts:", " ".join(sorted(PARTS)))
    print("items:", " ".join(sorted(ITEMS)))
    print("icons:", " ".join(sorted(ICONS)))
    print("art kinds:", " ".join(ART_KINDS))
    print("palettes:", " ".join(PALETTES))
    print("app palettes:", " ".join(APP_PALETTES))
    print("bg presets:", " ".join(BG_PRESETS))
    print("shadow presets:", " ".join(SHADOW_PRESETS))
    print("lut looks:", " ".join(LUT_LOOKS))
    print("fonts:", " ".join(sorted(FONT_FILES)))


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "demo":
        demo(a[1])
    elif len(a) >= 2 and a[0] == "gallery":
        gallery(a[1])
    elif len(a) >= 3 and a[0] == "render":
        if a[1].lstrip().startswith("{"):  # inline JSON spec
            spec = json.loads(a[1])
        else:
            with open(a[1], encoding="utf-8") as fh:
                spec = json.load(fh)
        print(json.dumps(render(spec, a[2], float(a[3]) if len(a) > 3 else None)))
    elif len(a) >= 3 and a[0] == "lut":
        os.makedirs(os.path.dirname(os.path.abspath(a[2])), exist_ok=True)
        make_lut(a[1], float(a[3]) if len(a) > 3 else 1.0).save(a[2])
        print(os.path.abspath(a[2]))
    elif len(a) >= 2 and a[0] == "example":
        sec = "items" if a[1] in EXAMPLES["items"] else "parts"
        if a[1] not in EXAMPLES[sec]:
            sys.exit(f"no example {a[1]!r}; items: {' '.join(EXAMPLES['items'])}; parts: {' '.join(EXAMPLES['parts'])}")
        print(json.dumps(EXAMPLES[sec][a[1]], ensure_ascii=False))
    elif len(a) >= 3 and a[0] == "explode":
        sys.exit(_explode_cli(a[1:]))
    elif a and a[0] == "list":
        _list()
    else:
        print(__doc__)
