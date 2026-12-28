"""Small builder for AstraCut projects made of nested groups. Units: pixels from the middle of the canvas, frames.

  from film import *                       ../references/film-builder.md: when to use it instead of plan.py, API, hand-overs
  python -X utf8 myfilm.py --root WORK     ../examples/astracut-promo/ is a finished film

ROOT  the work folder: --root DIR (taken out of sys.argv here), else FILM_ROOT, else the current folder.
      It gets assets/ (pictures), cfg/ (settings of the editor, apart from the user's) and out/ (projects, films).
EXE   ASTRACUT_EXE, else ROOT/bin/starcut.exe, else the newest installed %LOCALAPPDATA%/AstraCut/MCP/bin/live-*.
      It is isolated from the user's editor only when TEMP/TMP and STARCUT_CACHE_DIR point into the work folder too (SKILL.md section 5).
MODS  FILM_MODS, else ROOT/mods, else the folder the editor reads (STARCUT_MODS_DIR, STARCUT_CONFIG_DIR/Mods,
      %APPDATA%/AstraCut/Mods). `plan.py mods --install --dir ROOT/mods` puts the shipped packs there.
"""
import copy, glob, json, math, os, subprocess, sys, hashlib, tempfile, zipfile
FPS = 60
DRAFT = float(os.environ.get("DRAFT", "1"))      # 0.5 = everything at half size, same layout
def _root():
    if "--root" in sys.argv:
        i = sys.argv.index("--root")
        if i + 1 >= len(sys.argv): raise SystemExit("--root needs a folder")
        r = sys.argv[i + 1]; del sys.argv[i:i + 2]; return r
    return os.environ.get("FILM_ROOT") or os.getcwd()
ROOT = os.path.abspath(_root())
def _exe():
    own = os.path.join(ROOT, "bin", "starcut.exe")
    if os.environ.get("ASTRACUT_EXE") or os.path.exists(own): return os.environ.get("ASTRACUT_EXE") or own
    c = glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "AstraCut", "MCP", "bin", "live-*", "starcut.exe"))
    if not c: raise SystemExit("starcut.exe not found: set ASTRACUT_EXE")
    return max(c, key=os.path.getmtime)
def _mods():
    e, own = os.environ, os.path.join(ROOT, "mods")
    if e.get("FILM_MODS") or os.path.isdir(own): return e.get("FILM_MODS") or own
    if e.get("STARCUT_MODS_DIR") or e.get("STARCUT_CONFIG_DIR"): return e.get("STARCUT_MODS_DIR") or os.path.join(e["STARCUT_CONFIG_DIR"], "Mods")
    return os.path.join(e.get("APPDATA", ""), "AstraCut", "Mods")
EXE = _exe()
ENV = dict(os.environ, STARCUT_MODS_DIR=_mods(), STARCUT_CONFIG_DIR=os.path.join(ROOT, "cfg"))
BACK = os.path.join(tempfile.gettempdir(), "astracut-compounds")
for _d in ("assets", "cfg", "out"): os.makedirs(os.path.join(ROOT, _d), exist_ok=True)
def _font_dirs():
    """Where the editor looks: fonts/ beside its program, then the installed fonts."""
    e = os.environ
    return (os.path.join(os.path.dirname(EXE), "fonts"), os.path.join(e.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"), os.path.join(e.get("WINDIR", "C:/Windows"), "Fonts"))
def font_file(name):
    """A font file by file name (Inter-ExtraBold.ttf), to measure text: ROOT/bin/fonts, where the editor looks, ASTRACUT_FONTS (else
    the folder named in fonts.path beside SKILL.md, optional)."""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts.path")
    own = os.environ.get("ASTRACUT_FONTS") or (os.path.expandvars(open(p, encoding="utf-8-sig").read().strip()) if os.path.isfile(p) else "")
    for d in (os.path.join(ROOT, "bin", "fonts"), *_font_dirs(), own or os.devnull):
        if os.path.exists(os.path.join(d, name)): return os.path.join(d, name)
    raise SystemExit(f"font {name} not found: put it into {os.path.join(ROOT, 'bin', 'fonts')} or install it (the editor needs it too, or it draws Arial)")
def face(font, bold=False):
    """The editor's names: 'Inter Bold' is the family Inter with bold on, 'Inter SemiBold' and 'Inter ExtraBold' are families of their own."""
    return (font[:-5], True) if font.lower().endswith(" bold") else (font, bold)
_faces = {}
def face_font(font, bold=False):
    """The font the editor will draw with, at 1000 px. Stops when the editor would not find it: it draws Arial without a word."""
    from PIL import ImageFont
    font, bold = face(font, bold); key = (font.lower(), bold)
    if key in _faces: return _faces[key]
    fam, _, st = font.rpartition(" "); known = {"thin", "extralight", "light", "regular", "medium", "semibold", "extrabold", "black"}
    fam, st = (fam, st) if fam and st.lower() in known else (font, "Regular")
    if bold: st = "Bold"
    want = (fam.lower(), st.lower()); base = fam.replace(" ", "")
    first = [os.path.join(d, base + x) for d in _font_dirs() for x in (f"-{st}.ttf", f"-{st}.otf", ".ttf")]
    def rest(): return (f for d in _font_dirs() for f in glob.glob(os.path.join(d, "*.[to]tf")))
    for it in (first, rest()):
        for f in it:
            if not os.path.isfile(f): continue
            try: t = ImageFont.truetype(f, 1000); n = t.getname()
            except OSError: continue
            if ((n[0] or "").lower(), (n[1] or "").lower().replace(" ", "")) in (want, (font.lower(), st.lower())): _faces[key] = t; return t
    raise SystemExit(f"font {font!r}{' bold' if bold else ''} is not where the editor looks ({', '.join(_font_dirs())}): it would draw Arial")
def broken(line, wide, room):
    """line with a break before each word that would go past room. The editor itself breaks only where a break was typed."""
    lines = [""]
    for word in line.split(" "):
        longer = f"{lines[-1]} {word}" if lines[-1] else word
        if lines[-1] and wide(longer) > room: lines.append(word)
        else: lines[-1] = longer
    return "\n".join(lines)
def text_w(t, size, font="Inter ExtraBold", spacing=0.0, bold=False):
    """Width in px of one line as the editor sets it (font_size is the line height, not the em)."""
    f = face_font(font, bold); a, d = f.getmetrics()
    return f.getlength(t) * size / (a + d) + max(0, len(t) - 1) * spacing * size
def row(words, size, font="Inter ExtraBold", spacing=0.0, bold=False):
    """One sentence cut into words that move alone: [(word, x of its middle, width)] around x = 0, with the font's own even gaps."""
    f = lambda t: text_w(t, size, font, spacing, bold); full = " ".join(words); out = []; n = 0
    for w in words:
        a = f(full[:n + len(w)]) - f(w); out.append((w, a + f(w)/2 - f(full)/2, f(w))); n += len(w) + 1
    return out
def soundlib():
    """The sound library of the sibling skill astracut-sfx: recorded files by role, their levels."""
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "astracut-sfx", "scripts")
    if d not in sys.path: sys.path.append(d)
    try: import soundlib as m
    except ImportError: raise SystemExit("the skill astracut-sfx is not beside this one: sounds need its scripts/soundlib.py")
    return m
_told = set()
def sfx(name):
    """(path, gain) of a sound: a role (whoosh), a number of the library (2632), a file name or a path. Says so when only a synthetic stand-in is there."""
    p, g, note = soundlib().find(name)
    if note and note not in _told: _told.add(note); print("WARN", note)
    return p, g

# ---- easing -------------------------------------------------------------
OUT   = [0.25, 0.4, 0.25, 1.0]    # arrives already moving, long tail (18-36 f)
HERO  = [0.35, 0.0, 0.2, 1.0]     # the main object from place to place (36-64 f)
TRUCK = [0.42, 0.0, 0.2, 1.0]    # camera, far to the side (55-90 f)
PAN   = [0.36, 0.0, 0.22, 1.0]     # camera (45-80 f)
EXIT  = [0.8, 0.0, 1.0, 0.4]      # opacity and blinks only: a move made with it jumps in its last frame
LEAVE = [0.6, 0.0, 0.9, 0.7]      # leaves the picture
DROP  = [1/3, 0.0, 2/3, 1/3]      # falls (t squared): keys after the landing make the weight, see drop()
SOFT  = [0.4, 0.0, 0.3, 1.0]
IO    = [0.45, 0.0, 0.55, 1.0]
LIN   = [0.0, 0.0, 1.0, 1.0]
def bez(c, t):
    if t <= 0: return 0.0
    if t >= 1: return 1.0
    x1, y1, x2, y2 = c; lo, hi = 0.0, 1.0
    for _ in range(40):
        m = (lo + hi) / 2
        x = 3*(1-m)**2*m*x1 + 3*(1-m)*m*m*x2 + m**3
        if x < t: lo = m
        else: hi = m
    m = (lo + hi) / 2
    return 3*(1-m)**2*m*y1 + 3*(1-m)*m*m*y2 + m**3
class Track:
    """keys: (frame, value, curve to the next key). Same numbers feed AstraCut keys and baked mod keys."""
    def __init__(s, *keys): s.k = [(f, float(v), (c[0] if c else LIN)) for f, v, *c in keys]
    def at(s, f):
        k = s.k
        if f <= k[0][0]: return k[0][1]
        for a, b in zip(k, k[1:]):
            if f <= b[0]: return a[1] + (b[1]-a[1]) * bez(a[2], (f-a[0])/(b[0]-a[0]))
        return k[-1][1]
    def moving(s, f): return any(a[0] <= f < b[0] and a[1] != b[1] for a, b in zip(s.k, s.k[1:]))
def drop(at, fall, height, weight=1.0):
    """Keys of a height above the floor for a thing that lands on frame at: DROP for fall frames, then a rebound that gets smaller.
    weight 1 = a parcel, 2 = heavy (lower and slower to rest), .5 = light. Tilt it a few frames later than it lands, each thing by its own angle."""
    h = height * .02 / weight; a = round(5 + 1.5*weight); b = round(a*.6)
    return Track((at - fall, height, DROP), (at, 0, [.2, .6, .5, 1]), (at + a, h, [.5, 0, .8, .4]), (at + 2*a, 0, [.2, .6, .5, 1]), (at + 2*a + b, h*.22, [.5, 0, .8, .4]), (at + 2*a + 2*b, 0))
def _jumps(ks):
    """moves whose last frame is more than 5 times as fast as their mean: they seem to skip a frame"""
    for a, b in zip(ks, ks[1:]):
        n = b[0] - a[0]; c = a[2] if len(a) > 2 and a[2] else LIN
        if n >= 6 and a[1] != b[1] and (1 - bez(c, 1 - 1/n)) * n > 5: yield a[0], b[0]
class Fn(Track):
    """A track baked from a function, one key a frame between a and b."""
    def __init__(s, fn, a, b): s.fn = fn; super().__init__(*[(f, fn(f)) for f in range(a, b + 1)])
def T(f): return f / FPS      # never rounded: 946/60 rounded up starts one frame late and leaves an empty frame
def span(a, b):
    """Seconds from frame a to b, never a hair past b: clips that touch must not overlap."""
    import math; d = T(b) - T(a)
    while T(a) + d > T(b): d = math.nextafter(d, 0)
    return d

# ---- one real camera in one world ---------------------------------------
# World: px from the middle of the canvas, x right, y down, z INTO the picture. What stands at z 0 at show 1 has its own size.
# Things stand still in the world and the camera moves: all of it is in the camera's own keys on the top timeline.
def axes(yaw, pitch, roll):
    import math
    sx, cx, sy, cy, sz, cz = [g(math.radians(a)) for a in (pitch, yaw, roll) for g in (math.sin, math.cos)]
    return (cy*cz + sy*sx*sz, cx*sz, -sy*cz + cy*sx*sz), (-cy*sz + sy*sx*cz, cx*cz, sy*sz + cy*sx*cz), (sy*cx, -sx, cy*cx)
dot3 = lambda a, b: sum(p*q for p, q in zip(a, b))
class Cam:
    """The camera of the whole film: few keys, one curve a move, no null and no zoom. It travels (dolly, truck) and turns."""
    def __init__(s, w=1920, h=1080, focal=50.0): s.w, s.h, s.focal, s.F, s.k = w, h, focal, focal/72*2*max(w, h), []
    def key(s, f, at, show=1.0, yaw=0.0, pitch=0.0, roll=0.0, ease=LIN):
        """On frame f it looks at the world point at (x, y, z), so near that one world px there is show px on the screen."""
        d = s.F/show; ax = axes(yaw, pitch, roll)[2]; eye = [p - a*d for p, a in zip(at, ax)]; t = -eye[2]/ax[2]
        assert t > 0, f"key {f}: the eye stands behind the plane z 0. Put z 0 behind every place the eye reaches (things may stand behind z 0)"
        s.k.append((f, dict(x=(eye[0] + ax[0]*t)/(s.w/2), y=(eye[1] + ax[1]*t)/(s.h/2), z=1 - t/s.F, pitch=pitch, yaw=yaw, rotation=roll, d=d), list(ease))); return s
    def pass_(s, f, eye, d, yaw=0.0, pitch=0.0, roll=0.0, ease=LIN):
        """The same, but named by where the eye is: for a flight through an opening. d = px to what it looks at."""
        a = axes(yaw, pitch, roll)[2]; return s.key(f, [p + q*d for p, q in zip(eye, a)], s.F/d, yaw, pitch, roll, ease)
    def pose(s, f):
        k = s.k
        if f <= k[0][0]: return k[0][1]
        for (a, p, c), (b, q, _) in zip(k, k[1:]):
            if f <= b: e = bez(c, (f - a)/(b - a)) if c != LIN else (f - a)/(b - a); return {n: p[n] + (q[n] - p[n])*e for n in p}
        return k[-1][1]
    def eye(s, f):
        p = s.pose(f); ax = axes(p["yaw"], p["pitch"], p["rotation"]); t = (1 - p["z"])*s.F
        return [p["x"]*s.w/2 - ax[2][0]*t, p["y"]*s.h/2 - ax[2][1]*t, -ax[2][2]*t], ax, p["d"]
    def see(s, f, P):
        """(x, y, show) of a world point on the screen, px from its middle. show 0 = behind the eye."""
        e, (r, d, w), _ = s.eye(f); v = [p - q for p, q in zip(P, e)]; z = dot3(v, w)
        return (0, 0, 0) if z <= 1 else (dot3(v, r)*s.F/z, dot3(v, d)*s.F/z, s.F/z)
    def aim(s, f): e, ax, d = s.eye(f); return [p + a*d for p, a in zip(e, ax[2])]
    def flow(s, f, open_=.5):
        """(px a frame sideways, down, growth a frame) of the picture at the point the camera is on."""
        import math; P = s.aim(f); a, b = s.see(f - .5, P), s.see(f + .5, P)
        return (0, 0, 0) if not a[2] or not b[2] else (b[0] - a[0], b[1] - a[1], math.log(b[2]/a[2]))
    def json(s):
        ks = [dict(time=T(f), zoom=1.0, **{n: round(v, 7) for n, v in p.items() if n != "d"}, **({} if c == LIN else {"curve": c})) for f, p, c in s.k]
        return dict({n: v for n, v in ks[0].items() if n not in ("time", "curve")}, keys=ks)
class Stage:
    """A place in the world: its own px (scale m), its middle at the world point at, its own frame 0. Same calls as a Comp: image, group, keys.
    lift = px of the world a layer stands in front of the place. rest = (x, y, show) of the view in which lifted layers still line up with it."""
    def __init__(s, r, at, m=1.0, t0=0, rest=None, dur=None): s.r, s.at, s.m, s.t0, s.rest, s.dur, s.i = r, at, m, t0, rest, dur, {}; s.w, s.h = r.w, r.h
    def world(s, x, y, lift=0.0): return (s.at[0] + s.m*x, s.at[1] + s.m*y, s.at[2] - lift)
    def _put(s, x, y, lift):
        k = 1.0
        if s.rest and lift: d = s.r.cam.F*s.m/s.rest[2]; k = (d - lift)/d; x, y = s.rest[0] + (x - s.rest[0])*k, s.rest[1] + (y - s.rest[1])*k
        return s.world(x, y, lift), k
    def _z(s, lift): return round(-(s.at[2] - lift)*4.5/(2*max(s.r.w, s.r.h)), 5)
    def image(s, name, path, x=0, y=0, w=None, start=0, end=None, lift=0.0, **f):
        (X, Y, _), k = s._put(x, y, lift); l = s.r.image(name, path, x=X, y=Y, w=w*s.m*k, start=start + s.t0, end=(s.r.dur if s.dur is None else s.dur + s.t0) if end is None else end + s.t0, z=s._z(lift), **f); s.i[l["id"]] = (k, x, y); return l
    def group(s, comp, x=0, y=0, scale=1.0, start=0, end=None, lift=0.0, in_f=0, **f):
        (X, Y, _), k = s._put(x, y, lift); end = start + comp.dur - in_f if end is None else end
        l = s.r.group(comp, x=X, y=Y, scale=scale*s.m*k, start=start + s.t0, end=end + s.t0, z=s._z(lift), in_f=in_f, **f); s.i[l["id"]] = (k, x, y); return l
    def home(s, layer): return s.i[layer["id"]][1:]
    def keys(s, layer, /, **ch):
        k = s.i[layer["id"]][0]; q = s.rest or (0, 0); out = {}
        for c, ks in ch.items():
            fn = dict(x=lambda v: s.at[0] + s.m*(q[0] + (v - q[0])*k), y=lambda v: s.at[1] + s.m*(q[1] + (v - q[1])*k), lift=s._z).get(c, lambda v: v)
            out["z" if c == "lift" else c] = [(f + s.t0, fn(v), *cv) for f, v, *cv in ks]
        s.r.keys(layer, **out)

# ---- templates from the app --------------------------------------------
_tpl = None
def cli(p, *w):
    r = subprocess.run([EXE, "cli", p, *map(str, w)], capture_output=True, text=True, encoding="utf-8", env=ENV)
    if r.returncode: raise SystemExit(f"cli {w}: {r.stderr or r.stdout}")
    try: return json.loads(r.stdout)
    except ValueError: return r.stdout
def templates():
    global _tpl
    if _tpl: return _tpl
    p = os.path.join(ROOT, "cfg", "tpl.starcut.json")
    if os.path.exists(p): os.remove(p)
    cli(p, "new", 1920, 1080, FPS); base = json.load(open(p, encoding="utf8"))
    from PIL import Image
    im = os.path.join(ROOT, "cfg", "dot.png"); Image.new("RGBA", (64, 64)).save(im)
    a = cli(p, "import", im)["assets"][0]; cli(p, "add-clip", a); cli(p, "add-text", "x", 0, 1)
    j = json.load(open(p, encoding="utf8"))
    _tpl = dict(base=base, clip=j["tracks"][0]["clips"][0], text=j["overlays"][0], asset=j["assets"][0], track=j["tracks"][0], audio=j["tracks"][1])
    return _tpl

class Comp:
    def __init__(s, name, dur, w=1920, h=1080, focal=50.0, shutter=0.0, camera=None):
        s.name, s.dur, s.w, s.h = name, dur, w, h
        s.nid = 1; s.assets, s.vids, s.auds, s.texts, s.effects, s.comps, s.names = [], [], [], [], [], [], {}
        s.nulls, s.parents, s.markers = {}, {}, []; s.paths = {}
        s.focal, s.shutter, s.camera = focal, shutter, camera
        s.root_tracks = {}; s.shared = {}; s.camera_parent = None; s.cam = None; s.reads = []
    sealed = None
    def _open(s): assert s.sealed is None, f"{s.name!r} is already placed in {s.sealed!r}: what is added or keyed now would be lost. Finish a group before .group(it)"
    def id(s): s._open(); s.nid += 1; return s.nid - 1
    # -- assets
    def asset(s, path, kind="Image", dur=5.0, wh=None, audio=False):
        if path in s.paths: return s.paths[path]
        if wh is None and kind == "Image":
            from PIL import Image; wh = Image.open(path).size
        i = s.id(); wh = wh or (0, 0)
        s.assets.append(dict(id=i, path=path, name=os.path.basename(path), kind=kind, duration=dur, width=wh[0], height=wh[1], has_audio=audio)); s.paths[path] = i
        return i
    # -- placing
    def track(s, name, key=None):
        if key and key in s.root_tracks: return s.root_tracks[key]
        t = dict(copy.deepcopy(templates()["track"]), id=s.id(), name=name, clips=[]); s.vids.insert(0, t)
        if key: s.root_tracks[key] = t
        return t
    def _fit(s, w, h): return min(s.w / w, s.h / h)
    def _clip(s, asset, start, end, track, **f):
        c = dict(copy.deepcopy(templates()["clip"]), id=s.id(), asset_id=asset, start=T(start), duration=span(start, end), in_point=0.0, keyframes=[])
        c.update(f); track["clips"].append(c); track["clips"].sort(key=lambda c: c["start"]); return c
    def image(s, name, path, x=0, y=0, w=None, start=0, end=None, z=0.0, r=0.0, op=1.0, track=None, px=None, **f):
        """w = width on screen in px at z 0 (default: the picture's own width / px)."""
        from PIL import Image; W, H = Image.open(path).size
        w = w or W / (px or 1); end = s.dur if end is None else end
        c = s._clip(s.asset(path), start, end, s.track(name, track), scale=round(w / (W * s._fit(W, H)), 6), position_x=x/(s.w/2), position_y=y/(s.h/2), rotation=r, opacity=op, **f)
        if z: c["position_z"] = z
        return c
    def shape(s, name, kind="rect", x=0, y=0, w=100, h=100, radius=0, fill="#FFFFFF", stroke=None, stroke_width=0, graphic=None, start=0, end=None, z=0.0, r=0.0, op=1.0, track=None, **f):
        """A shape of the editor, w x h px on screen at z 0: "rect" (radius = round corners), "ellipse", "line" (level, stroke_width thick). No picture file.
        graphic = fields of the shape JSON that replace these (path, gradient, trim_keys ...)."""
        if kind == "line": stroke, stroke_width, fill, h = stroke or fill, stroke_width or 4, "#00000000", max(h if h != 100 else 0, 2 * (stroke_width or 4))
        k = min(1.0, 2048 / max(w, h)); W, H = max(1, round(w*k)), max(1, round(h*k)); e = stroke_width*k/2; q = .5522847498
        p = lambda a, b, i=(0, 0), o=(0, 0): dict(at=[a/W, b/H], in_handle=[i[0]/W, i[1]/H], out_handle=[o[0]/W, o[1]/H])
        R = min(radius*k, min(W, H)/2 - e); l, t, rr, b = e, e, W - e, H - e
        if kind == "line": path = [p(e, H/2), p(W - e, H/2)]
        elif kind == "ellipse":
            cx, cy = W/2, H/2; dx, dy = (cx - e)*q, (cy - e)*q
            path = [p(cx, t, (-dx, 0), (dx, 0)), p(rr, cy, (0, -dy), (0, dy)), p(cx, b, (dx, 0), (-dx, 0)), p(l, cy, (0, dy), (0, -dy))]
        elif kind != "rect": raise SystemExit(f"shape {kind!r}: rect, ellipse or line; anything else through graphic=dict(path=...)")
        elif R <= 0: path = [p(l, t), p(rr, t), p(rr, b), p(l, b)]
        else:
            c = R*q; path = [p(l + R, t, (-c, 0)), p(rr - R, t, o=(c, 0)), p(rr, t + R, (0, -c)), p(rr, b - R, o=(0, c)), p(rr - R, b, (c, 0)), p(l + R, b, o=(-c, 0)), p(l, b - R, (0, c)), p(l, t + R, o=(0, -c))]
        g = dict(width=W, height=H, path=path, closed=kind != "line", fill=rgba(fill), stroke=rgba(stroke or "#00000000"), stroke_width=stroke_width*k)
        g.update(graphic or {}); new = "shape://none" not in s.paths; a = s.asset("shape://none", wh=(16, 16))
        if new: s.assets[-1]["name"] = "Shape"
        c = s._clip(a, start, s.dur if end is None else end, s.track(name, track), scale=round(w / (W * s._fit(W, H)), 6), position_x=x/(s.w/2), position_y=y/(s.h/2), rotation=r, opacity=op, shape=g, **f); s.names[c["id"]] = name
        if z: c["position_z"] = z
        return c
    def group(s, comp, x=0, y=0, scale=1.0, start=0, end=None, z=0.0, r=0.0, op=1.0, track=None, name=None, in_f=0, **f):
        """A nested group. scale 1 = the child's own pixels."""
        end = start + comp.dur - in_f if end is None else end
        if end - start + in_f > comp.dur + 1e-6: raise SystemExit(f"{comp.name} has {comp.dur} frames, {s.name} shows it for {end - start + in_f:.0f}: the editor would not open the project")
        i = next((i for k, i in s.shared.values() if k is comp), None) or s._compound(comp)
        c = s._clip(i, start, end, s.track(name or comp.name, track), scale=round(scale / s._fit(comp.w, comp.h), 6), position_x=x/(s.w/2), position_y=y/(s.h/2), rotation=r, opacity=op, **f)
        c["in_point"] = T(in_f); s.names[c["id"]] = name or comp.name
        if z: c["position_z"] = z
        return c
    def _compound(s, comp):
        comp.sealed = None; j = comp.build(); comp.sealed = s.name; i = s.id(); s.shared[i] = (comp, i); path = os.path.join(BACK, "compound-" + hashlib.sha1((s.name + "/" + comp.name + str(i)).encode()).hexdigest()[:10] + ".mov")
        s.assets.append(dict(id=i, path=path, name=comp.name, kind="Video", duration=T(comp.dur), width=comp.w, height=comp.h, has_audio=False))
        s.comps.append(dict(asset_id=i, contents=j)); return i
    def text(s, t, x=0, y=0, size=100, color="#FFFFFF", font="Inter ExtraBold", start=0, end=None, spacing=0.0, align="Center", z=0.0, op=1.0, wrap=False, **f):
        """x is the middle of the block. spacing in em. wrap=True breaks a line that is too wide between its words."""
        assert abs(x) <= s.w/2 and abs(y) <= s.h/2, f"a text stays inside its picture: {t!r} at {x}, {y}. Put it in a group to move it out"
        font, f["bold"] = face(font, f.get("bold", False)); side = 2 * math.ceil(.3 * size); room = .9 * s.w - side; wide = lambda q: text_w(q, size, font, spacing, f["bold"])
        if wrap: t = "\n".join(broken(line, wide, room) for line in t.split("\n"))
        w = max(wide(q) for q in t.split("\n"))
        if w > room: raise SystemExit(f"{s.name}: {t!r} does not fit into the picture: the line is {w:.0f} px, a canvas of {s.w} px holds {.9*s.w - side:.0f}. Give the group w = {math.ceil((w + side + 2) / .9)} or more")
        end = s.dur if end is None else end
        o = dict(copy.deepcopy(templates()["text"]), id=s.id(), text=t, start=T(start), duration=span(start, end), font=font, font_size=size, color=rgba(color), background=[0,0,0,0],
                 position_x=x/(s.w/2), position_y=y/(s.h/2), letter_spacing=round(spacing*20, 3), align=align, opacity=op, keyframes=[])
        o.update(f)
        if z: o["position_z"] = z
        s.texts.append(o); return o
    # -- motion
    def sound(s, name, at, vol=.5, peak=None, cut=0.0, dur=None, track="Sound"):
        """A sound (role, library number, file name or path) whose loudest moment falls on frame at. vol: 1 = -12 dBFS for a sound of the library, .5 = -18.
        peak: seconds, "onset" (first hit of a sound that strikes several times) or None = measured. cut = silence dropped at its head."""
        path, g = sfx(name); return s._sound(path, at, vol*g, 1.0, cut, dur, 0.0, 0.0, peak, track)
    def cue(s, name, at, db=-24.0, speed=1.0, cut=0.0, dur=None, fin=0.0, fout=.04, peak=None, track="Sound"):
        """The same by the level one hears: db = its loudest tenth of a second in the film (dBFS), whatever the file's own level is.
        speed also moves the pitch (1.12 = a tone higher). cut, dur: the part of the file that is used. fin, fout: fades. All in seconds."""
        path, _ = sfx(name); return s._sound(path, at, 10**((db - soundlib().level(path)[2])/20), speed, cut, dur, fin, fout, peak, track)
    def _sound(s, path, at, vol, speed, cut, dur, fin, fout, peak, track):
        on, pk, _, L = soundlib().level(path); p = on if peak == "onset" else pk if peak is None else peak; st = at / FPS - (p - cut)/speed
        if st < 0: cut -= st*speed; st = 0.0
        D = min(dur or 9e9, (L - cut)/speed - .002); t = next((t for t in s.auds if t["name"] == track and all(st >= c["start"] + c["duration"] or st + D <= c["start"] for c in t["clips"])), None)
        if t is None: t = dict(copy.deepcopy(templates()["audio"]), id=s.id(), name=track, clips=[]); s.auds.append(t)
        c = s._clip(s.asset(path, "Audio", round(L, 4), audio=True), 0, 1, t); c.update(start=round(st, 4), duration=round(D, 4), in_point=round(cut, 4), volume=round(vol, 4), speed=speed, keep_pitch=speed == 1, fade_in=min(fin, D/2), fade_out=min(fout, D/2)); t["clips"].sort(key=lambda c: c["start"]); return c
    def read(s, line, at, x, y, w, h, kind="line"):
        """A line the viewer must read: it is whole and still from frame at on, in the box w x h around (x, y) px from the middle of the film.
        kind: line, number, labels (names and times beside a line: two count as one word), last (the closing line). Drawn by a mod: declare it too.
        save() writes them to NAME.reads.json for motioncheck.py bar --reads."""
        s.reads.append(dict(text=line, at=at, box=[x, y, w, h], kind=kind, canvas=[s.w, s.h])); return s.reads[-1]
    def null(s, name, parent=None, /, **ch):
        """channels: x y (px) zoom rotation z pitch yaw, each a number or list of (frame, value, curve)."""
        i = s.id(); s.nulls[str(i)] = dict(name=name, pose=s._pose(ch)); 
        if parent: s.nulls[str(i)]["parent"] = parent
        return i
    def _pose(s, ch):
        U = dict(x=s.w/2, y=s.h/2); tr = {}
        base = dict(zoom=1.0, x=0.0, y=0.0, rotation=0.0)
        for k, v in ch.items():
            if isinstance(v, (int, float)): base[k] = v / U.get(k, 1)
            else: tr[k] = v if isinstance(v, Track) else Track(*v)
        if not tr: return base
        marks = sorted({f for t in tr.values() for f, *_ in t.k})
        # one curve per key for every channel: split where the channels disagree
        same = all([(f, c) for f, _, c in t.k] == [(f, c) for f, _, c in next(iter(tr.values())).k] for t in tr.values())
        keys = []
        if same:
            for n, f in enumerate(marks):
                k = dict(base, time=T(f)); 
                for c, t in tr.items(): k[c] = round(t.k[n][1] / U.get(c, 1), 7)
                if next(iter(tr.values())).k[n][2] != LIN: k["curve"] = next(iter(tr.values())).k[n][2]
                keys.append(k)
        else:
            fs = set(marks)
            for a, b in zip(marks, marks[1:]):
                if any(t.moving(f) for t in tr.values() for f in (a, (a+b)//2)): fs.update(range(a, b))
            for f in sorted(fs): keys.append(dict(base, time=T(f), **{c: round(t.at(f) / U.get(c, 1), 7) for c, t in tr.items()}))
        return dict(base, **{k: keys[0][k] for k in tr}, keys=keys)
    def attach(s, null, *layers):
        for l in layers: s.parents[str(l["id"])] = null
    def keys(s, layer, /, **ch):
        """Keys on the clip or text itself (frames of this comp)."""
        s._open()
        N = dict(x=("position_x", 4, s.w/2), y=("position_y", 8, s.h/2), s=("scale", 1, 1), r=("rotation", 2, 1), op=("opacity", 16, 1), z=("position_z", 2048, 1), p=("pitch", 32, 1), yw=("yaw", 64, 1), sx=("stretch_x", 512, 1), sy=("stretch_y", 1024, 1), ax=("anchor_x",128,1), ay=("anchor_y",256,1))
        st = layer["start"] * FPS; rows = {}
        base0 = layer["scale"] if "scale" in layer else 1.0
        for c, ks in ch.items():
            fld, bit, u = N[c]
            if c in "xys": [print(f"note: {layer.get('name') or layer.get('text') or 'a layer of ' + s.name} {c} f{a}-{b}: jumps in its last frame, use LEAVE or DROP") for a, b in _jumps(ks)]
            for f, v, *cv in ks:
                f = f0 = max(0, f - st); cv = tuple(cv[0]) if cv else None
                while (round(f, 3)) in rows and rows[round(f, 3)]["cv"] not in (cv, None) and cv is not None: f += 1
                assert f - f0 < 4, f"{layer.get('name') or layer.get('text') or 'a layer of ' + s.name}: {c} has another curve than the other channels at frame {f0 + st:.0f}. One key holds one curve: key every channel on every frame (LIN), or on the same frames with the same curve"
                row = rows.setdefault(round(f, 3), dict(cv=cv, ch=0, v={})); row["ch"] |= bit
                row["cv"] = row["cv"] or cv
                row["v"][fld] = v / u * (base0 if c == "s" else 1)
        out = []; D = layer.get("duration", 1e9)
        for f in sorted(rows):
            assert T(f) < D + 1e-4, f"{layer.get('name') or layer.get('text')}: key at frame {f} after the end ({D*FPS:.0f})"
            k = dict(time=min(T(f), D), scale=base0, rotation=layer.get("rotation", 0.0), position_x=layer["position_x"], position_y=layer["position_y"], opacity=layer.get("opacity", 1.0), channels=rows[f]["ch"], **({"position_z": layer["position_z"]} if layer.get("position_z") else {})); k.update(rows[f]["v"])
            if rows[f]["cv"]: k["curve"] = list(rows[f]["cv"])
            out.append(k)
        layer["keyframes"] = out
    # -- mods
    def mod(s, use, name, start=0, end=None, above=None, params=None, keys=None):
        """above = a layer (it goes right over that layer's track) or 'bottom'. keys: param -> Track or function of the frame."""
        end = s.dur if end is None else end
        e = dict(id=s.id(), start=T(start), duration=span(start, end), source=dict(Mod=modsource(use, params, s.h)), strength=1.0, enabled=True)
        assert "strength" not in (keys or {}), "strength is ignored on a timeline block: key a parameter of the mod"
        for k, v in (keys or {}).items():
            if type(v) is Track: [print(f"note: {name} {k} f{a}-{b}: jumps in its last frame, use LEAVE or DROP") for a, b in _jumps(v.k)]
        if keys: e["keyframes"] = {k: bake(v, start, end) for k, v in keys.items()}
        e["_above"] = above; e["_name"] = name; s.effects.append(e); return e
    def build(s):
        t = copy.deepcopy(templates()["base"]); tracks = s.vids[:]
        if not tracks: tracks = [dict(copy.deepcopy(templates()["track"]), id=s.id(), name="Layers", clips=[])]
        fx = []; low = len(tracks)
        for e in s.effects:
            e = dict(e); a = e.pop("_above")
            if a == "bottom":
                b = dict(copy.deepcopy(templates()["track"]), id=s.id(), name=e["_name"], clips=[]); tracks.insert(low, b); e["above"] = b["id"]
            elif isinstance(a, dict): e["above"] = next(x["id"] for x in tracks if any(c["id"] == a["id"] for c in x["clips"]))
            e.pop("_name"); fx.append(e)
        if DRAFT != 1: s = copy.copy(s); s.texts = [dict(o, font_size=o["font_size"]*DRAFT) for o in s.texts]; s.assets = [dict(a, width=round(a["width"]*DRAFT), height=round(a["height"]*DRAFT)) if a["kind"] == "Video" else a for a in s.assets]
        t.update(name=s.name, width=round(s.w*DRAFT), height=round(s.h*DRAFT), fps=FPS, assets=s.assets, tracks=tracks + (s.auds or [dict(copy.deepcopy(templates()["audio"]), id=s.id())]), overlays=s.texts, effects=fx)
        if s.comps: t["compounds"] = s.comps
        if s.markers: t["markers"] = s.markers
        if s.names: t["timeline_names"] = {str(k): v for k, v in s.names.items()}
        m = {}
        if s.cam:
            t["camera"] = s.cam.json(); m["layer_camera"] = True; m["rig"] = dict(one_node=False, focal_mm=s.cam.focal, wiggle=0.0, frequency=1.0, shutter=s.shutter, offset=0.0)
        elif s.camera is not None:
            pose = s._pose(s.camera); t["camera"] = pose
            m["layer_camera"] = True; m["rig"] = dict(one_node=False, focal_mm=s.focal, wiggle=0.0, frequency=1.0, shutter=s.shutter, offset=0.0)
        if s.camera_parent: m["camera_parent"] = s.camera_parent
        if s.nulls: m["nulls"] = s.nulls; m["parents"] = s.parents
        if m: t["motion"] = m
        t["next_id"] = s.nid + 10
        return t
def bake(v, start, end):
    """mod keys ease between keys by themselves, so moving parts get one key per frame and still parts none."""
    at = v.at if isinstance(v, Track) else v; vals = [round(float(at(f)), 5) for f in range(start, end + 1)]; out = []
    for i, x in enumerate(vals):
        if 0 < i < len(vals) - 1 and vals[i-1] == x == vals[i+1]: continue
        out.append(dict(time=T(i), value=x))
    return out
_man = {}
def _package(mod):
    """{file: bytes} of an installed mod: its folder, else the newest mod-VERSION.acmod."""
    d = os.path.join(ENV["STARCUT_MODS_DIR"], mod)
    if os.path.exists(os.path.join(d, "manifest.json")): return {x: open(os.path.join(d, x), "rb").read() for x in os.listdir(d) if os.path.isfile(os.path.join(d, x))}
    c = sorted(glob.glob(d + "-*.acmod"), key=lambda p: [int(x) for x in os.path.basename(p)[len(mod) + 1:-6].split(".") if x.isdigit()])
    if not c: raise SystemExit(f"mod {mod} is not in {ENV['STARCUT_MODS_DIR']}: plan.py mods --install {mod} --dir ROOT/mods")
    with zipfile.ZipFile(c[-1]) as z: return {i.filename: z.read(i) for i in z.infolist() if not i.is_dir()}
def modsource(use, params, h=1080):
    mod, feat = use.split("/")
    if mod not in _man:
        files = _package(mod); _man[mod] = json.loads(files["manifest.json"].decode("utf-8"))
        # The group cache is keyed by the project text, so a changed mod must change that text.
        _man[mod]["_hash"] = hashlib.sha256(b"".join(files[x] for x in sorted(files))).hexdigest()
    m = _man[mod]; f = next((x for x in m["features"] if x["id"] == feat), None)
    if f is None: raise SystemExit(f"{use}: no such feature. {mod} has " + ", ".join(x["id"] for x in m["features"]))
    full = {p["id"]: p["default"] for p in f["params"] if "default" in p}
    if "canvas" in full: full["canvas"] = float(h)
    for k, v in (params or {}).items():
        if k not in full: raise SystemExit(f"{use}: no parameter {k}")
        full[k] = rgbf(v) if isinstance(v, str) and v.startswith("#") else v
    return dict(mod=mod, feature=feat, name=f["name"], mod_name=m["name"], version=m["version"], package_hash=m["_hash"], params=full)
def rgba(c, a=255): c = c.lstrip("#"); c = "".join(x*2 for x in c) if len(c) == 3 else c; return [int(c[i:i+2], 16) for i in (0, 2, 4)] + [int(c[6:8], 16) if len(c) == 8 else a]
def rgbf(c): return [round(v/255, 5) for v in rgba(c)]
def _uses(j):
    """ids of the mods a project and its groups use."""
    u = {e["source"]["Mod"]["mod"] for e in j.get("effects") or [] if isinstance(e.get("source"), dict) and "Mod" in e["source"]}
    for c in j.get("compounds") or []: u |= _uses(c["contents"])
    return u
def mods_ok(mods):
    """Every mod compiles in this editor (its own validator, once per version of the mod). A mod that does not compile is left out of the
    picture and the export still says it went well, so this stops."""
    import importlib.util
    p = os.path.join(ROOT, "cfg", "mods-ok.json"); ok = json.load(open(p)) if os.path.exists(p) else {}; todo = {}; tag = f"{EXE} {os.path.getmtime(EXE)}"; box = os.path.join(ROOT, "cfg", "modcheck")
    for m in sorted(mods):
        files = _package(m); h = hashlib.sha256(tag.encode() + b"".join(files[x] for x in sorted(files))).hexdigest()
        if ok.get(m) == h: continue
        d = os.path.join(box, m); os.makedirs(d, exist_ok=True); todo[m] = h
        for x, data in files.items():
            os.makedirs(os.path.dirname(os.path.join(d, x)), exist_ok=True); open(os.path.join(d, x), "wb").write(data)
    if not todo: return
    sp = importlib.util.spec_from_file_location("modbuild", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "mods", "build.py")); mb = importlib.util.module_from_spec(sp); sp.loader.exec_module(mb)
    if not mb.check(list(todo), EXE, box, ENV): raise SystemExit("a mod does not compile: the film would be exported without it")
    ok.update(todo); json.dump(ok, open(p, "w"))
def camera_note(comp):
    """Says what moves on the top timeline: the camera, or objects in its place (references/film-builder.md 3.1)."""
    out = []; layers = [c for t in comp.vids for c in t["clips"]] + comp.texts
    bits = dict(position_x=4, position_y=8, scale=1, rotation=2, position_z=2048)
    def moves(c):
        k = c.get("keyframes") or []
        return any(len({round(q[n], 5) for q in k if q.get("channels", 0) & b and q.get(n) is not None}) > 1 for n, b in bits.items())
    mv = [c for c in layers if moves(c)]; keys = comp.cam.k if comp.cam else (comp._pose(comp.camera).get("keys", []) if comp.camera is not None else [])
    print(f"camera: {len(keys)} keys on the top timeline; {len(layers) - len(mv)} of {len(layers)} layers stand still")
    if comp.dur < 5*FPS: return
    if not keys: out.append("the top timeline has no moving camera. Cameras inside groups and moved objects look like objects that move")
    elif not comp.cam and not any(len({round(k.get(n, 0), 4) for k in keys}) > 1 for n in ("x", "y", "z", "yaw", "pitch")): out.append("the camera only zooms: every depth grows by the same part. Let it travel (z)")
    for i, n in comp.nulls.items():
        kids = sum(1 for p in comp.parents.values() if str(p) == i)
        if kids >= 3 and len(n["pose"].get("keys", [])) > 1: out.append(f"the null {n['name']!r} carries {kids} layers: a camera move made with objects")
    if comp.cam:
        zs = {round(c.get("position_z") or 0.0, 2) for c in layers}
        if len(zs) < 3: out.append("everything stands in one or two planes: nothing slides against anything else when the camera goes")
    for t in out: print("note: camera:", t)
def save(comp, path):
    """Writes the project (and NAME.reads.json when lines are declared), then looks for what would stop it from loading or lose a layer."""
    import timecheck
    j = comp.build(); json.dump(j, open(path, "w", encoding="utf8"), ensure_ascii=False, indent=1); base = path[:-13] if path.endswith(".starcut.json") else path
    if comp.reads: json.dump(comp.reads, open(base + ".reads.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
    elif comp.dur >= 300 and comp.name != "Stills": print("note: no lines declared with film.read(...), so motioncheck.py bar cannot check their rest")
    bad = timecheck.check(j)
    for k, t in bad: print("FAIL", k, t)
    if any(k != "start" for k, _ in bad): raise SystemExit("the editor would not open or would misplace the project above")
    if comp.name != "Stills": camera_note(comp)
    mods_ok(_uses(j)); return path
def stills(shots, out, width=960, cols=3):
    """Pictures of single frames, without a finished film: shots = [(comp, frame), ...] or (comp, [frames]). Writes out (a sheet), out with -188
    (the same pictures 188 px wide) and out with -1, -2 ... (full size). A group is drawn whole the first time and then kept, so make stills
    from groups of 2 frames that hold only the resting layout."""
    from PIL import Image, ImageDraw
    if isinstance(shots, tuple): shots = [(shots[0], f) for f in shots[1]]
    w, h = shots[0][0].w, shots[0][0].h; k = Comp("Stills", 2*len(shots), w, h)
    for i, (c, f) in enumerate(shots): k.group(c, start=2*i, end=2*i + 2, in_f=f, scale=min(w/c.w, h/c.h), track="S")
    base = os.path.splitext(out)[0]; p = save(k, os.path.join(ROOT, "out", "stills.starcut.json")); v = os.path.join(ROOT, "out", "stills.mp4")
    if not export(p, v): raise SystemExit("stills were not exported")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", v, "-vf", "select=not(mod(n\\,2))", "-fps_mode", "passthrough", base + "-%d.png"], check=True)
    ims = [Image.open(f"{base}-{i + 1}.png").convert("RGB") for i in range(len(shots))]
    for tw, name, n in ((width, out, cols), (188, base + "-188.png", 8)):
        th = round(tw * h / w); n = min(n, len(ims)); S = Image.new("RGB", (n*(tw + 6), math.ceil(len(ims)/n)*(th + 20)), (44, 44, 44)); d = ImageDraw.Draw(S)
        for i, im in enumerate(ims): x, y = i % n * (tw + 6), i // n * (th + 20); S.paste(im.resize((tw, th), Image.LANCZOS), (x + 3, y + 17)); d.text((x + 5, y + 3), f"{shots[i][0].name} f{shots[i][1]}", fill=(255, 226, 90))
        S.save(name)
    print("stills", out, base + "-188.png"); return ims
def export(p, out, *extra):
    if os.path.exists(out): os.remove(out)
    import time; t = time.time(); os.makedirs(BACK, exist_ok=True); had = set(os.listdir(BACK))
    r = subprocess.run([EXE, "--project", p, "--export", out, *extra], capture_output=True, text=True, encoding="utf-8", env=ENV)
    open(os.path.join(ROOT, "out", "cache-files.txt"), "a").write("".join(x + "\n" for x in os.listdir(BACK) if x not in had))
    log = (r.stdout + r.stderr).replace("\r", "\n").splitlines(); bad = [l for l in log if "rror" in l or "[mod" in l or "annot" in l]
    print(f"export rc={r.returncode} {time.time()-t:.1f}s", *(bad[:6] or log[-1:]), sep="\n  "); return r.returncode == 0
