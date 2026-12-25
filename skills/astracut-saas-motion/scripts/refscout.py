"""Reference scouting: watch, measure and write down reference films before a shot plan (ffmpeg + numpy + Pillow).
Used by the astracut-saas-motion skill, references/scouting.md. Numbers come out in the plan's units: `f` = 60 fps
frames, %W / %H, cubic-bezier. The film itself never goes into a project: only words and numbers do.

python -X utf8 refscout.py env                                       -> which tools are here (ego-browser, yt-dlp, node, ffmpeg)
python -X utf8 refscout.py fetch URL [--section 0-30] [--out DIR] [--allowed "user's words"]
        without --allowed: prints title, maker, length, format, about how big, and stops (exit 3). No cookies, no login.
python -X utf8 refscout.py sheet  VIDEO OUT.png [--from S] [--to S] [--step 6] [--cols 6] [--w 320] [--crop BOX]
        contact sheet, one picture every --step f (60 fps frames). --crop 0.1,0.2,0.6,0.8 or px
python -X utf8 refscout.py still  VIDEO T OUT.png [--crop BOX]       -> one frame, full size
python -X utf8 refscout.py cuts   VIDEO [--from S] [--to S] [--json OUT] [--sheet OUT.png]
        cut list: time, source frame, shot length, speed on both sides, kind of join (speed / still / reverse ...)
python -X utf8 refscout.py curve  VIDEO --from S --to S [--box BOX] MASK [--of w,cy,...] [--strips N|x,x,x]
        follow one thing over frames, fit a bezier, print typed length, half, tail, peak, overshoot, nearest plan ease
        MASK (one of): --not HEX   everything that differs from this colour by --tol (default: the colour at the box edge)
                       --key HEX   everything within --tol of this colour          --bright L / --dark L   by luma 0-255
                       --edge left|right|top|bottom|x|y [--near PX]   one straight edge (strongest step nearest to --near)
                       --cam       the whole picture: zoom and pan of the camera (use on worlds, not on UI that moves by itself)
                       --patch BOX [--patch2 BOX]   follow a textured patch; two patches also give the distance = zoom
        --strips: when does each vertical strip of the box fill? = stagger of letters, words, cards
        --ends auto|rest|cut   cut = the move is cut off at speed, the typed key ends on the last frame (auto decides)
python -X utf8 refscout.py colors VIDEO|IMAGE... [--at 1.2,3.4 | --every 1] [--k 8] [--pick x,y ...] [--line x0,y0,x1,y1 --n 9]
        k-means over untouched pixels, area shares; --pick / --line print the hex at points (glow falloff, gradients)
python -X utf8 refscout.py holds  VIDEO [--from S] [--to S] [--min 24] [--json OUT]
        rests: at most one small thing lives. What lives: nothing / creep / one part, and how fast
python -X utf8 refscout.py board  init|add|measure|check|cite BOARD.json ...
        the reference board (references/scouting.md 6). `check` exits 1 on FAIL, `cite` prints the lines for the plan's director block

Colour rule: pixels are read as raw RGB with the film's own matrix (BT.709 for HD). Never pick a colour from a JPEG frame:
ffmpeg's JPEG of a BT.709 film is off by about 7 levels, up to 19, on saturated colours [M].
Time rule: a source at 24 fps gives +-1.25 f for a start and +-2.5 f for a length, 30 fps +-1 / +-2 f.
"""
import sys, os, json, re, math, argparse, subprocess, shutil, datetime
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "2")      # small matrices: more threads only fight each other
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
LOOKS_DIR = os.path.join(os.path.dirname(HERE), "references", "looks")
STILL_EXT = (".png", ".webp", ".bmp", ".tif", ".tiff", ".jpg", ".jpeg", ".gif")


def die(msg, code=2):
    print("refscout: " + msg, file=sys.stderr)
    sys.exit(code)


# ------------------------------------------------------------------------------------------------ exact frame reader
class Vid:
    """Exact frames of one film. Frame i is the i-th shown picture; t[i] its time in seconds from the file start."""

    def __init__(self, path):
        if not os.path.isfile(path):
            die(f"no such file: {path}")
        self.path = path
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height,avg_frame_rate,color_space,color_transfer:format=start_time,duration:packet=pts_time,flags",
                            "-of", "json", path], capture_output=True, text=True, errors="replace")
        d = json.loads(r.stdout or "{}")
        if not d.get("streams"):
            die(f"no video stream in {path}: {r.stderr.strip()[:200]}")
        s = d["streams"][0]
        self.w, self.h = int(s["width"]), int(s["height"])
        t0 = float(d.get("format", {}).get("start_time") or 0)
        pts = sorted(float(p["pts_time"]) for p in d.get("packets", []) if "pts_time" in p and "D" not in p.get("flags", ""))
        self.t = np.array(pts) - t0
        self.t = self.t[self.t > -1e-3]
        if not len(self.t):
            die(f"no frames in {path}")
        self.n = len(self.t)
        self.dt = float(np.median(np.diff(self.t))) if self.n > 1 else 1 / 60
        mean = float(self.t[-1] - self.t[0]) / max(self.n - 1, 1)           # times rounded to 1 ms: the mean is the true rate
        self.dt = mean if abs(mean / self.dt - 1) < .1 else self.dt
        grid = self.t[0] + np.arange(self.n) * self.dt
        if self.n > 2 and np.abs(self.t - grid).max() < 1.2 * self.dt:      # constant rate: fetched files can hold a doubled time at each segment
            self.t = grid
        self.fps = 1 / self.dt
        self.dur = float(self.t[-1] + self.dt)
        cs, tr = s.get("color_space"), s.get("color_transfer")
        self.matrix = None
        if cs in (None, "unknown", "") and self.h >= 720:
            self.matrix = "bt709"            # untagged HD: swscale would guess BT.601
        if tr in ("smpte2084", "arib-std-b67"):
            print(f"note: {os.path.basename(path)} is HDR ({tr}); hex values will not match an SDR project", file=sys.stderr)

    def index(self, sec):
        """first frame at or after sec"""
        return int(min(np.searchsorted(self.t, sec - self.dt * 0.25), self.n - 1))

    def span(self, a, b):
        i0 = self.index(a or 0.0)
        i1 = self.n - 1 if b is None else max(i0, int(np.searchsorted(self.t, b - self.dt * 0.25)) - 1)
        return i0, min(i1, self.n - 1)

    def frames(self, i0, i1, w=None, h=None, crop=None, gray=False):
        """yield (i, array) for frames i0..i1. crop = px box in source pixels; w/h = area-scaled size."""
        cw, ch = (crop[2] - crop[0], crop[3] - crop[1]) if crop else (self.w, self.h)
        if w and not h:
            h = max(2, int(round(ch * w / cw)))
        w, h = w or cw, h or ch
        vf = [f"crop={cw}:{ch}:{crop[0]}:{crop[1]}:exact=1"] if crop else []
        if self.matrix:
            vf.append(f"setparams=colorspace={self.matrix}")
        vf.append(f"scale={w}:{h}:flags=area+accurate_rnd+full_chroma_int")
        ss = float(self.t[i0]) - self.dt * 0.5
        cmd = ["ffmpeg", "-v", "error"] + (["-ss", f"{ss:.5f}"] if ss > 0 else []) + ["-i", self.path, "-map", "0:v:0",
               "-vf", ",".join(vf), "-frames:v", str(i1 - i0 + 1), "-fps_mode", "passthrough", "-f", "rawvideo",
               "-pix_fmt", "gray" if gray else "rgb24", "-"]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        nb = w * h * (1 if gray else 3); i = i0
        try:
            while i <= i1:
                buf = p.stdout.read(nb)
                if len(buf) < nb:
                    break
                a = np.frombuffer(buf, np.uint8)
                yield i, a.reshape(h, w) if gray else a.reshape(h, w, 3)
                i += 1
        finally:
            p.stdout.close(); p.kill(); p.wait()
        if i <= i1 - 1:
            print(f"note: {i1 - i0 + 1 - (i - i0)} of {i1 - i0 + 1} frames could not be read", file=sys.stderr)

    def frame(self, i):
        for _, f in self.frames(i, i):
            return f
        die(f"frame {i} could not be read")


def f60(sec):
    return sec * 60.0


def parse_box(s, W, H):
    v = [float(x) for x in str(s).split(",")]
    if len(v) != 4:
        die(f"a box is x0,y0,x1,y1, got {s!r}")
    if max(v) <= 1.0:
        v = [v[0] * W, v[1] * H, v[2] * W, v[3] * H]
    x0, y0, x1, y1 = (int(round(x)) for x in v)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 - x0 < 4 or y1 - y0 < 4:
        die(f"the box {s} is empty or smaller than 4 px on {W}x{H}")
    return x0, y0, x1, y1


def rgb_of(s):
    s = s.lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", s):
        die(f"not a hex colour: {s}")
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], float)


def hexof(p):
    return "#%02X%02X%02X" % tuple(int(np.clip(round(float(v)), 0, 255)) for v in p)


def font(size):
    for p in ("C:/Windows/Fonts/consola.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "/System/Library/Fonts/Menlo.ttc"):
        if os.path.isfile(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def luma(a):
    return a.astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722], np.float32)


# ------------------------------------------------------------------------------------------------ bezier fit
def bez(t, x1, y1, x2, y2):
    t = np.asarray(t, float)
    lo, hi = np.zeros_like(t), np.ones_like(t)
    for _ in range(26):
        m = (lo + hi) / 2
        x = 3 * x1 * m * (1 - m) ** 2 + 3 * x2 * m * m * (1 - m) + m ** 3
        lo = np.where(x < t, m, lo); hi = np.where(x < t, hi, m)
    m = (lo + hi) / 2
    return np.where(t <= 0, 0.0, np.where(t >= 1, 1.0, 3 * y1 * m * (1 - m) ** 2 + 3 * y2 * m * m * (1 - m) + m ** 3))


SEEDS = [(.2, .6, .4, 1), (.5, 0, .5, 1), (.8, 0, 1, .4), (.1, 1, .5, 1), (.9, .05, .05, 1), (.2, 0, 0, 1), (.0, .8, .3, .95), (.3, 0, .05, 1)]


def fit_bezier(tt, v, start=None, end=None, over=False, rest=False, seed=0, n_iter=520):
    """v = v0 + dv * bez((t - t0) / D). start / end: fix the key times (a cut), then the values there are the key values.
    rest: the move comes to rest inside the samples, so the curve must end flat (y2 >= 0.9).
    v0 and dv are solved linearly for every handle set. Deterministic. Returns a dict; rms = share of the travel."""
    tt = np.asarray(tt, float); v = np.asarray(v, float)
    S = max(float(np.ptp(v)), 1e-9); L = max(float(tt[-1] - tt[0]), 1e-9)
    rng = np.random.default_rng(seed); vm = float(v.mean())
    ylo, yhi = (-0.4, 1.8) if over else (-0.05, 1.05)
    lo = np.array([0, ylo, 0, .9 if rest and not over else ylo, tt[0] - .3 * L, .3 * L]); hi = np.array([1, yhi, 1, yhi, tt[0] + .5 * L, 1.35 * L])

    def tidy(q):
        q = np.clip(q, lo, hi)
        if start is not None:
            q[4] = start
        if end is not None:
            q[5] = max(end - q[4], 1e-3)
        return q

    def ev(q):
        b = bez((tt - q[4]) / q[5], *q[:4]); m = b.mean(); z = b - m; k = float((z * v).sum() / max((z * z).sum(), 1e-12)); c = (vm - k * m, k)
        return float(np.sqrt(np.mean((c[0] + k * b - v) ** 2))) / S + .012 * max(0.0, q[5] / L - 1), c      # of two equal fits take the shorter key
    best = None
    for st in SEEDS:
        q = tidy(np.array([*st, tt[0], L])); e, c = ev(q); sg = np.array([.25, .25, .25, .25, .10 * L, .16 * L])
        for k in range(n_iter):
            z = tidy(q + rng.normal(size=6) * sg * (rng.random(6) < .6)); e2, c2 = ev(z)
            if e2 < e:
                q, e, c = z, e2, c2
            elif k % 36 == 35:
                sg = sg * .72
        if best is None or e < best[0]:
            best = (e, q, c)
    e, q, c = best
    return dict(bezier=[round(float(x), 2) for x in q[:4]], t0=float(q[4]), dur=float(q[5]), v0=float(c[0]), v1=float(c[0] + c[1]), rms=e - .012 * max(0.0, q[5] / L - 1))


def curve_stats(b, step=None):
    """half / tail / peak on the 2-98 % definition. step = one source frame as a share of the key: the peak is the speed over one shown frame."""
    t = np.linspace(0, 1, 2001); p = bez(t, *b)

    def at(q):
        return float(t[int(np.argmax(p >= q))])
    a, h, n, z = at(.02), at(.5), at(.9), at(.98)
    span = max(z - a, 1e-6); w = int(np.clip(round((step or 0) * 2000), 1, 1000)); sp = (p[w:] - p[:-w]) / (t[w] - t[0]); k = int(np.argmax(sp))
    return dict(half=(h - a) / span, tail=(z - n) / span, peak=float(sp[k]) * span / .96, peak_at=float(t[k] + t[w] / 2), span=span)


# measured curves that recur in the reference films (references/looks/*.md); the plan's own EASE names are added when plan.py loads
REF_CURVES = {"arrive .1,.9,.2,1": (.1, .9, .2, 1), "hero .5,0,0,1": (.5, 0, 0, 1), "pan .3,0,.05,1": (.3, 0, .05, 1), "truck .7,0,.1,1": (.7, 0, .1, 1),
              "exit .8,0,1,.4": (.8, 0, 1, .4), "cell .2,0,0,1": (.2, 0, 0, 1), "quart-out": (.165, .84, .44, 1), "quart-in": (.895, .03, .685, .22), "linear": (0, 0, 1, 1)}


def ease_names():
    names = dict(REF_CURVES)
    try:
        import camlib
        src = open(os.path.join(HERE, "plan.py"), encoding="utf-8").read()     # plan.py itself is heavy: read its table only
        for m in re.finditer(r'^\s+"([a-z-]+)":\s*\[([-\d., ]+)\]', src, re.M):
            v = [float(x) for x in m.group(2).split(",")]
            if len(v) == 4 and 0 <= v[0] <= 1 and 0 <= v[2] <= 1 and not m.group(1).startswith(("overshoot", "anticipate", "back")):
                names[m.group(1)] = tuple(v)
        names.update({n: tuple(e["curve"]) for n, e in camlib.LIB.items() if e.get("curve")})
    except Exception:       # noqa: BLE001  the names are a convenience, the numbers do not need them
        pass
    return names


def nearest_ease(tt, v, start, end, top=2):
    """the named curves that fit the samples best, each with its own best start and length"""
    tt = np.asarray(tt, float); v = np.asarray(v, float); S = max(float(np.ptp(v)), 1e-9); L = tt[-1] - tt[0]
    T0 = np.array([start]) if start is not None else np.linspace(tt[0] - .2 * L, tt[0] + .3 * L, 21); DD = np.linspace(.4 * L, 1.35 * L, 24)
    g = np.array([(t0, end - t0) for t0 in T0] if end is not None else [(t0, D) for t0 in T0 for D in DD]); g[:, 1] = np.maximum(g[:, 1], 1e-3)
    x = (tt[None] - g[:, :1]) / g[:, 1:]; vz = v - v.mean(); out = []
    for name, b in ease_names().items():
        y = bez(x, *b); y = y - y.mean(1, keepdims=True); yy = np.maximum((y * y).sum(1), 1e-12); k = (y @ vz) / yy
        e = np.sqrt(np.maximum((vz * vz).sum() - k * k * yy, 0) / len(v)) / S; j = int(np.argmin(e)); out.append((float(e[j]), name, float(g[j, 1])))
    return sorted(out)[:top]


# ------------------------------------------------------------------------------------------------ env / fetch
def cmd_env(a):
    for name, why in (("ego-browser", "search and watch (first choice)"), ("yt-dlp", "fetch, only when the user allowed it"),
                      ("node", "JavaScript runtime for yt-dlp"), ("ffmpeg", "all measuring"), ("ffprobe", "all measuring")):
        p = shutil.which(name)
        print(f"{name:12s} {'yes' if p else 'NO ':3s} {why}{'  ' + p if p else ''}")
    if not shutil.which("ego-browser"):
        print("-> no ego-browser: use the normal web search tool, watch in the browser that is there")


FMT = "270/96/95/bv*[protocol^=m3u8][height<=1080]/bv*[height<=1080]"     # HLS first: the plain https formats need a token


def cmd_fetch(a):
    exe = shutil.which("yt-dlp") or die("yt-dlp is not installed. Watch the film in the browser instead (scouting.md 4)")
    base = [exe, "--ignore-config", "--no-cookies", "--no-cookies-from-browser", "--no-playlist", "--no-warnings"]
    if shutil.which("node"):
        base += ["--js-runtimes", "node"]
    sec = None
    if a.section:
        m = re.fullmatch(r"\s*([\d.]+)\s*-\s*([\d.]+)\s*", a.section) or die("--section is START-END in seconds, for example 0-30")
        sec = (float(m.group(1)), float(m.group(2)))
    if a.print_cmd:
        info = {"id": "ID"}
    else:
        r = subprocess.run(base + ["-f", a.format, "--print", "%(.{id,title,uploader,duration,webpage_url,format_id,width,height,fps,tbr,filesize,filesize_approx})j", a.url],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode or not r.stdout.strip():
            print(r.stderr.strip()[-600:], file=sys.stderr)
            die("the film cannot be read without a login or is blocked. Do not work around it: watch it in the browser and step frames (scouting.md 4)", 4)
        info = json.loads(r.stdout.strip().splitlines()[0])
        dur = float(info.get("duration") or 0); part = (min(sec[1], dur or sec[1]) - sec[0]) if sec else dur
        size = info.get("filesize") or info.get("filesize_approx")
        mb = (size / 1e6 * (part / dur) if size and dur else (info.get("tbr") or 0) * part / 8000)
        print(f"title  {info.get('title')}\nmaker  {info.get('uploader')}\nlength {dur:.0f} s, wanted {part:.0f} s\n"
              f"format {info.get('format_id')} {info.get('width')}x{info.get('height')} {info.get('fps')} fps, about {mb:.0f} MB\nsource {info.get('webpage_url')}")
    if not a.allowed and not a.print_cmd:
        print("\nnot downloaded. Ask the user first (file name, source, size as above). When the user says yes, run again with\n"
              "  --allowed \"<the user's own words>\"\nWatching in the browser needs no download.")
        sys.exit(3)
    out = os.path.abspath(a.out or "refs"); os.makedirs(out, exist_ok=True)
    name = f"{info['id']}{f'_{sec[0]:g}-{sec[1]:g}' if sec else ''}.mp4"; dst = os.path.join(out, name)
    cmd = base + ["-q", "-f", a.format] + (["--download-sections", f"*{sec[0]:g}-{sec[1]:g}"] if sec else []) + ["-o", dst, a.url]
    if a.print_cmd:
        print(" ".join(f'"{c}"' if re.search(r"[\s*\[<]", c) else c for c in cmd)); return
    if os.path.exists(dst):
        die(f"{dst} exists already")
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode or not os.path.exists(dst):
        print(r.stderr.strip()[-600:], file=sys.stderr); die("download failed", 4)
    v = Vid(dst)
    side = dict(id=info["id"], url=info.get("webpage_url"), title=info.get("title"), maker=info.get("uploader"), section=sec, allowed=a.allowed,
                file=dst, fetched=datetime.date.today().isoformat(), width=v.w, height=v.h, fps=round(v.fps, 3), frames=v.n)
    json.dump(side, open(dst[:-4] + ".ref.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"saved {dst}  {v.w}x{v.h} {v.fps:.2f} fps {v.dur:.2f} s ({os.path.getsize(dst) / 1e6:.1f} MB)")
    if sec and sec[0] > 0:
        print("note: a section starts at the nearest key frame, not at the asked second. Check the offset against the browser before you quote times")


# ------------------------------------------------------------------------------------------------ sheet / still
def _label(d, x, y, s, F):
    d.text((x + 3, y), s, fill=(255, 226, 60), font=F)


def draw_sheet(items, out, cols, w):
    """items = [(label, array)]"""
    if not items:
        die("no frames in this range")
    h = max(int(round(a.shape[0] * w / a.shape[1])) for _, a in items); F = font(13); rows = math.ceil(len(items) / cols)
    im = Image.new("RGB", (cols * (w + 4), rows * (h + 20)), (38, 38, 38)); d = ImageDraw.Draw(im)
    for k, (s, a) in enumerate(items):
        x, y = (k % cols) * (w + 4), (k // cols) * (h + 20)
        p = Image.fromarray(a); p = p if p.width == w else p.resize((w, int(round(a.shape[0] * w / a.shape[1]))), Image.LANCZOS)
        im.paste(p, (x, y + 18)); _label(d, x, y + 1, s, F)
    im.save(out); print(f"{out}  {len(items)} pictures, {im.width}x{im.height}")


def cmd_sheet(a):
    v = Vid(a.video); i0, i1 = v.span(a.start, a.end); crop = parse_box(a.crop, v.w, v.h) if a.crop else None
    want, last = [], None
    t = float(v.t[i0])
    while t <= v.t[i1] + 1e-6:
        i = int(np.argmin(np.abs(v.t - t)))
        if i != last:
            want.append(i); last = i
        t += max(a.step, 0.5) / 60
    if len(want) > a.max:
        die(f"{len(want)} pictures; use a larger --step or a shorter range (limit --max {a.max})")
    S = set(want); T0 = float(v.t[i0])
    items = [(f"{v.t[i]:.3f}s +{f60(v.t[i] - T0):.0f}f", f.copy()) for i, f in v.frames(want[0], want[-1], w=a.w, crop=crop) if i in S]
    draw_sheet(items, a.out, a.cols, a.w)


def cmd_still(a):
    v = Vid(a.video); i = int(np.argmin(np.abs(v.t - a.t))); f = v.frame(i)
    if a.crop:
        x0, y0, x1, y1 = parse_box(a.crop, v.w, v.h); f = f[y0:y1, x0:x1]
    if not a.out.lower().endswith(".png"):
        die("save stills as PNG: JPEG shifts the colours")
    Image.fromarray(f).save(a.out); print(f"{a.out}  frame {i} at {v.t[i]:.3f} s, {f.shape[1]}x{f.shape[0]}")


# ------------------------------------------------------------------------------------------------ cuts
def _hist(a):
    q = (a >> 5).astype(np.int32); k = (q[..., 0] << 6) | (q[..., 1] << 3) | q[..., 2]
    return np.bincount(k.ravel(), minlength=512) / k.size


def _gm(prev, cur):
    import motioncheck as mc
    return mc.gm_estimate(mc._pyramid(prev), mc._pyramid(cur))


def _speed(e, W, dt):
    """similarity between two pictures -> corner speed %W/s, zoom %/s, pan %W/s (x, y)"""
    z = math.log(max(e["s"], 1e-3)); px, py = e["tx"] / W * 100, e["ty"] / W * 100
    return dict(corner=(abs(z) * 57.3 + math.hypot(px, py) + abs(e["rot"]) * 1.0) / dt, zoom=(math.exp(z) - 1) * 100 / dt, px=px / dt, py=py / dt, ncc=e["ncc"])


DEBUG = False


def find_cuts(v, i0, i1, W=320, store=None):
    """-> (cuts, shots). A cut is a frame pair that no zoom, pan or roll explains and that sticks out of its neighbours.
    store: a dict that receives the small grey frames {i: uint8 array}, so that find_holds does not decode again."""
    prev = None; pairs = []; G = store if store is not None else {}
    keep_all = i1 - i0 < 9000                           # 9000 x 320x180 grey = 0.5 GB; longer films are read again around candidates
    for i, f in v.frames(i0, i1, w=W):
        g8 = np.clip(luma(f) + .5, 0, 255).astype(np.uint8)
        if keep_all:
            G[i] = g8
        q = f[:f.shape[0] // 2 * 2, :f.shape[1] // 2 * 2]; q = (q[::2, ::2].astype(np.uint16) + q[1::2, ::2] + q[::2, 1::2] + q[1::2, 1::2]) // 4
        h = _hist(q.astype(np.uint8)); g = q.astype(np.int16)
        L = g.sum(2)[:g.shape[0] // 9 * 9, :g.shape[1] // 10 * 10].reshape(g.shape[0] // 9, 9, -1, 10) / 3; ink = L.max((1, 3)) - L.min((1, 3)) > 14   # blocks that hold something
        if prev is not None:
            df = np.abs(g - prev[0]).mean(2); d = float(df.mean())
            H, w = df.shape; bl = df[:H // 9 * 9, :w // 10 * 10].reshape(H // 9, 9, -1, 10).mean((1, 3)); on = ink | prev[2]
            pairs.append((i, d, float(np.abs(h - prev[1]).sum() / 2), max(float((bl > 10).mean()), float((bl[on] > 5).mean()) if on.sum() > 5 else 0.0), min(int(ink.sum()), int(prev[2].sum()))))
        prev = (g, h, ink)
    if not pairs:
        return [], [(i0, i1)]
    # columns: frame, mean step, histogram step, share of the drawn blocks that changed, drawn blocks on the emptier side
    P = np.array(pairs); d = P[:, 1]; dup = d < 0.25
    live = np.where(~dup)[0]                            # pairs that really change (sources drawn on twos hold pictures)
    cand = []
    for j, k in enumerate(live):
        near6 = [q for q in range(max(0, j - 6), min(len(live), j + 7)) if q != j and abs(P[live[q], 0] - P[k, 0]) <= max(6, .4 * v.fps)]
        nb = np.r_[d[live[near6]], np.zeros(max(0, 6 - len(near6)))]; ref = float(np.percentile(nb, 75))
        near = [d[live[q]] for q in (j - 1, j + 1) if 0 <= q < len(live)]
        if d[k] > 5 and (d[k] > 1.8 * ref or (P[k, 2] > .10 and d[k] > 1.12 * (max(near) if near else 0)) or P[k, 2] > .35) \
                or 2.5 < d[k] <= 5 and d[k] > 8 * max(float(np.median(d[max(0, k - 4):k])) if k else 9, .1) and d[k] > 1.5 * nb.max() and P[k, 3] > .6 and P[k, 4] >= 3:       # one small object on an empty field
            cand.append((j, k, ref))

    def grey(i):
        if i not in G:
            for q, f in v.frames(max(i0, i - 4), min(i1, i + 12), w=W, gray=True):
                G[q] = f
        return G[i].astype(np.float32)
    cuts = []; swaps = []
    for j, k, ref in cand:
        c = int(P[k, 0]); e = _gm(grey(c - 1), grey(c)); H = P[k, 2]; area = P[k, 3]

        def side(js):
            out = []
            for q in js:
                if 0 <= q < len(live) and abs(P[live[q], 0] - c) <= max(6, v.fps / 5):
                    x = int(P[live[q], 0]); out.append(_speed(_gm(grey(x - 1), grey(x)), W, v.dt * max(1, x - _shown_before(P, dup, x, i0))))
            return out or [dict(corner=0.0, zoom=0.0, px=0.0, py=0.0, ncc=1.0)]            # nothing moves on this side
        before = side((j - 2, j - 1)); after = side((j + 1, j + 2))
        kept = _kept(grey(c - 1), grey(c))
        zoom1 = abs(math.log(max(e["s"], 1e-3))); pan1 = math.hypot(e["tx"], e["ty"]) / W
        # one step that a neighbour already makes in the same direction = a fast move, not a cut
        nbs = [s for s in before[-1:] + after[:1] if s["ncc"] > .6]
        step = _speed(e, W, v.dt)
        same = [s for s in nbs if s["px"] * step["px"] + s["py"] * step["py"] > .5 * math.hypot(s["px"], s["py"]) * math.hypot(step["px"], step["py"]) and math.hypot(s["px"], s["py"]) > 25]
        moved = e["ncc"] > .86 and e["rfrac"] < .30
        whip = len(same) == 2 and H < .12
        jump = moved and (zoom1 > .16 or pan1 > .20) and all(s["corner"] < step["corner"] / 4 for s in nbs) and bool(nbs)
        if (moved or whip) and not jump:
            continue
        if DEBUG:
            print(f"  ? {v.t[c]:.3f} d={d[k]:.1f} ref={ref:.1f} hist={H:.2f} area={area:.2f} kept={kept:.2f} ncc={e['ncc']:.2f} jump={jump}")
        if kept > .35 and not jump:                     # a window, a card or one object changed, the rest of the picture stayed
            swaps.append(float(v.t[c])); continue
        strong = d[k] > 2.2 * ref
        if not (strong or jump or (e["ncc"] < .55 and d[k] > 1.12 * ref)) or (area < .40 and H < .35 and not jump):
            continue
        cuts.append(dict(i=c, t=float(v.t[c]), d=round(float(d[k]), 1), hist=round(float(H), 2), area=round(float(area), 2),
                         out=_mean_side(before), into=_mean_side(after), jump=bool(jump)))
    keep = []
    for c in cuts:                                      # one cut per 5 f: the first one, unless a later step is twice as large
        if keep and c["t"] - keep[-1]["t"] < 5 / 60 - 1e-6:
            if c["d"] > 2 * keep[-1]["d"]:
                keep[-1] = c
            continue
        keep.append(c)
    ed = [i0] + [c["i"] for c in keep] + [i1 + 1]
    for c in keep:
        c["join"] = join_kind(c)
    v.swaps = [t for t in swaps if all(abs(t - c["t"]) > .09 for c in keep)]     # a card or one object changed inside a standing picture
    return keep, [(ed[k], ed[k + 1] - 1) for k in range(len(ed) - 1)]


def _kept(a, b):
    """share of the drawn 40x36 px cells that still show the same picture: high = only a window or one object changed"""
    H, W = a.shape[0] // 36 * 36, a.shape[1] // 40 * 40; c = lambda x: x[:H, :W].reshape(H // 36, 36, W // 40, 40).transpose(0, 2, 1, 3).reshape(-1, 1440)
    x, y = c(a), c(b); x = x - x.mean(1, keepdims=True); y = y - y.mean(1, keepdims=True); sx, sy = x.std(1), y.std(1); on = np.maximum(sx, sy) > 4
    if on.sum() < 2:
        return 0.0
    r = (x * y).mean(1) / np.maximum(sx * sy, 1e-3); return float((r[on] > .8).mean())


def _shown_before(P, dup, x, i0):
    """index of the previous different picture before frame x"""
    k = int(x - P[0, 0]) - 1
    while k >= 0 and dup[k]:
        k -= 1
    return int(P[k, 0]) if k >= 0 else i0


def _mean_side(S):
    S = [s for s in S if s["ncc"] > .55]
    if not S:
        return None
    return {k: round(float(np.mean([s[k] for s in S])), 1) for k in ("corner", "zoom", "px", "py")}


def join_kind(c):
    a, b = c["out"], c["into"]
    if not a or not b:
        return "unreadable"
    if a["corner"] < 6 and b["corner"] < 6:
        return "still"
    if a["corner"] < 6:
        return "in only"
    if b["corner"] < 6:
        return "out only"
    za, zb = a["zoom"] * .573, b["zoom"] * .573
    dot = za * zb + a["px"] * b["px"] + a["py"] * b["py"]
    n = math.sqrt((za ** 2 + a["px"] ** 2 + a["py"] ** 2) * (zb ** 2 + b["px"] ** 2 + b["py"] ** 2)) + 1e-9
    return "speed" if dot / n > .5 else "reverse" if dot / n < -.5 else "turn"


def pace(v, shots):
    s = np.array([(v.t[b] - v.t[a]) + v.dt for a, b in shots])
    return dict(shots=len(s), median_s=round(float(np.median(s)), 2), shortest_s=round(float(s.min()), 2), longest_s=round(float(s.max()), 2),
                cv=round(float(s.std() / s.mean()), 2) if len(s) > 1 else None)


def cmd_cuts(a):
    v = Vid(a.video); i0, i1 = v.span(a.start, a.end); cuts, shots = find_cuts(v, i0, i1)
    print(f"{os.path.basename(a.video)}  {v.w}x{v.h} {v.fps:.2f} fps, {v.t[i0]:.2f}-{v.t[i1] + v.dt:.2f} s")
    print("cut s     frame  shot before     out: corner zoom      in: corner zoom      join")

    def side(s):
        return f"{s['corner']:6.0f} {s['zoom']:+6.0f}" if s else "     ?      ?"
    for c, (x, y) in zip(cuts, shots):
        L = v.t[y] - v.t[x] + v.dt
        print(f"{c['t']:7.3f} {c['i']:6d}  {f60(L):5.0f}f ({L:.2f} s)   {side(c['out'])}      {side(c['into'])}      {c['join']}{'  (jump: same picture, new size)' if c['jump'] else ''}")
    L = v.t[shots[-1][1]] - v.t[shots[-1][0]] + v.dt; p = pace(v, shots)
    print(f"  last shot      {f60(L):5.0f}f ({L:.2f} s)\n{p['shots']} shots, median {f60(p['median_s']):.0f}f ({p['median_s']} s), {p['shortest_s']}-{p['longest_s']} s, CV {p['cv']}")
    if getattr(v, "swaps", None):
        print("swapped inside the standing picture (a card, a window, one object), not counted as cuts: " + ", ".join(f"{t:.2f}" for t in v.swaps))
    print("units: corner %W/s, zoom %/s, mean of the two pictures next to the cut. 'still' = under 6 %W/s on both sides.\n"
          "Wipes, dissolves, morphs and cuts that hide in a move (same object, same size, on both sides) do not show up here: read them from `sheet`.")
    if a.json:
        json.dump(dict(file=a.video, fps=v.fps, cuts=cuts, shots=[[float(v.t[x]), float(v.t[y] + v.dt)] for x, y in shots], pace=p), open(a.json, "w", encoding="utf-8"), indent=1); print(a.json)
    if a.sheet:
        want = {}
        for c in cuts[:a.max]:
            for k in (-3, -2, -1, 0, 1, 2):
                want.setdefault(min(max(c["i"] + k, 0), v.n - 1), None)
        items = []
        for c in cuts[:a.max]:
            q0, q1 = max(c["i"] - 3, 0), min(c["i"] + 2, v.n - 1)
            for i, f in v.frames(q0, q1, w=260):
                items.append((f"{v.t[i]:.3f}s {'CUT' if i == c['i'] else ''}", f.copy()))
        if items:
            draw_sheet(items, a.sheet, 6, 260)


# ------------------------------------------------------------------------------------------------ curve
def _patch_match(img, T, cx, cy, S):
    """normalised cross-correlation of template T near (cx, cy) (top left), search +-S px. -> x, y, score (sub-pixel)"""
    h, w = T.shape; xa, ya = max(0, cx - S), max(0, cy - S); xb, yb = min(img.shape[1], cx + w + S), min(img.shape[0], cy + h + S)
    R = img[ya:yb, xa:xb]
    if R.shape[0] < h or R.shape[1] < w:
        return None
    t = T - T.mean(); H, Wd = R.shape
    cc = np.fft.irfft2(np.fft.rfft2(R, (H, Wd)) * np.conj(np.fft.rfft2(t, (H, Wd))), (H, Wd))[:H - h + 1, :Wd - w + 1]
    c1 = np.pad(np.cumsum(np.cumsum(R.astype(np.float64), 0), 1), ((1, 0), (1, 0))); c2 = np.pad(np.cumsum(np.cumsum(R.astype(np.float64) ** 2, 0), 1), ((1, 0), (1, 0)))

    def bs(c):
        return c[h:, w:] - c[:-h, w:] - c[h:, :-w] + c[:-h, :-w]
    var = np.maximum(bs(c2) - bs(c1) ** 2 / (h * w), 1e-3); n = cc / np.sqrt(var * (t ** 2).sum() + 1e-6)
    j, i = np.unravel_index(np.argmax(n), n.shape); dx = dy = 0.0
    if 0 < i < n.shape[1] - 1:
        q = n[j, i - 1] - 2 * n[j, i] + n[j, i + 1]; dx = 0.5 * (n[j, i - 1] - n[j, i + 1]) / (q - 1e-9)
    if 0 < j < n.shape[0] - 1:
        q = n[j - 1, i] - 2 * n[j, i] + n[j + 1, i]; dy = 0.5 * (n[j - 1, i] - n[j + 1, i]) / (q - 1e-9)
    return xa + i + float(np.clip(dx, -.5, .5)), ya + j + float(np.clip(dy, -.5, .5)), float(n[j, i])


def track_patch(gray, box, minc=.55, search=90):
    """gray = list of float frames, template from the first one, refreshed slowly. -> [(cx, cy) or None]"""
    x0, y0, x1, y1 = box; T = gray[0][y0:y1, x0:x1].copy(); cx, cy = float(x0), float(y0); vx = vy = 0.0; out = []
    for g in gray:
        m = _patch_match(g, T, int(round(cx + vx)), int(round(cy + vy)), search)
        if m is None or m[2] < minc:
            out.append(None); vx = vy = 0.0; continue
        vx, vy = m[0] - cx, m[1] - cy; cx, cy = m[0], m[1]; out.append((cx + (x1 - x0) / 2, cy + (y1 - y0) / 2))
        X, Y = int(round(cx)), int(round(cy))
        if m[2] < .93 and 0 <= X and 0 <= Y and X + T.shape[1] <= g.shape[1] and Y + T.shape[0] <= g.shape[0]:
            T = g[Y:Y + T.shape[0], X:X + T.shape[1]].copy()
    return out


def edge_positions(frames, axis, sign, near, box, reach):
    """one straight edge per frame along x or y: strongest luma step (sign +1 dark to light, -1 light to dark, 0 any)"""
    out = []; p = near; vel = 0.0
    for f in frames:
        L = luma(f); prof = L.mean(0) if axis == "x" else L.mean(1); n = len(prof)
        k = np.array([1, 2, 3, 0, -3, -2, -1], float) / 6; g = np.convolve(np.pad(prof, 3, mode="edge"), k, "valid")
        s = np.abs(g) if sign == 0 else np.maximum(sign * g, 0)
        if p is None:
            c = int(np.argmax(s))
        else:
            q = p + vel; r = max(reach, abs(vel) * 1.6); a, b = int(max(0, q - r)), int(min(n, q + r + 1))
            if b - a < 3:
                out.append(None); continue
            c = a + int(np.argmax(s[a:b]))
        if s[c] < 0.35:
            out.append(None); vel = 0.0; continue
        d = 0.0
        if 0 < c < n - 1:
            den = s[c - 1] - 2 * s[c] + s[c + 1]; d = 0.0 if abs(den) < 1e-9 else float(np.clip(.5 * (s[c - 1] - s[c + 1]) / den, -.5, .5))
        q = c + d
        vel = 0.0 if p is None or not out or out[-1] is None else q - p
        p = q; out.append(q + (box[0] if axis == "x" else box[1]))
    return out


def make_mask(a, edge_rgb):
    tol = a.tol
    if a.key:
        c = rgb_of(a.key); return lambda f: np.abs(f.astype(float) - c).max(2) < tol, f"within {tol:g} of {a.key}"
    if a.bright is not None:
        return lambda f: luma(f) > a.bright, f"luma > {a.bright:g}"
    if a.dark is not None:
        return lambda f: luma(f) < a.dark, f"luma < {a.dark:g}"
    c = rgb_of(a.nott) if a.nott else edge_rgb
    return lambda f: np.abs(f.astype(float) - c).max(2) > tol, f"differs from {hexof(c)} by more than {tol:g}"


def mask_box(m, x, y, need):
    rows, cols = np.where(m.sum(1) >= need)[0], np.where(m.sum(0) >= need)[0]
    if not len(rows) or not len(cols):
        return None
    yy, xx = np.nonzero(m)
    x0, x1, y0, y1 = cols[0] + x, cols[-1] + 1 + x, rows[0] + y, rows[-1] + 1 + y
    H, W = m.shape
    return dict(touch="".join(c for c, q in zip("lrtb", (cols[0] == 0, cols[-1] == W - 1, rows[0] == 0, rows[-1] == H - 1)) if q), x0=x0, x1=x1, y0=y0, y1=y1, cx=(x0 + x1) / 2, cy=(y0 + y1) / 2, w=x1 - x0, h=y1 - y0, area=float(m.sum()), mx=float(xx.mean() + x), my=float(yy.mean() + y))


def report_fit(name, tt, val, v, a, unit="px"):
    """fit and print one channel; tt = seconds"""
    val = np.asarray(val, float); tt = np.asarray(tt, float); trav = float(val[-1] - val[0]); S = float(np.ptp(val))
    if len(val) < 5 or S < a.least:
        print(f"{name}: {len(val)} samples, {S:.1f} px of travel: nothing to fit"); return None
    sp = np.abs(np.diff(val) / np.diff(tt)); pk = float(sp.max()) or 1e-9; m = max(1, len(sp) // 12)
    s_hot, e_hot = float(sp[:m].mean()) > .22 * pk, float(sp[-m:].mean()) > .22 * pk
    if a.ends == "rest":
        s_hot = e_hot = False
    elif a.ends == "cut":
        e_hot = True
    over = (np.max(val - val[-1]) if trav > 0 else np.max(val[-1] - val)) / max(abs(trav), 1e-9)
    r = fit_bezier(tt, val, start=float(tt[0]) if s_hot else None, end=float(tt[-1]) if e_hot else None, over=over > .02, rest=not e_hot and float(sp[-m:].mean()) < .08 * pk)
    st = curve_stats(r["bezier"], v.dt / max(r["dur"], 1e-3)); W = v.w if name not in ("y0", "y1", "cy", "my", "h", "edge-y", "pan-y") else v.h; ax = "%W" if W == v.w else "%H"
    unit = "" if name in ("zoom", "area") else unit
    pct = lambda x: "" if unit != "px" else f" ({x / W * 100:.1f} {ax})"
    ratio = f", x{r['v1'] / r['v0']:.3f}" if name in ("w", "h", "dist", "area", "zoom") and abs(r["v0"]) > 1 else ""
    print(f"{name}: {r['v0']:.1f}{pct(r['v0'])} -> {r['v1']:.1f}{pct(r['v1'])}{ratio}")
    print(f"   typed {f60(r['dur']):.0f}f ({r['dur']:.2f} s) from {r['t0']:.3f} s   bezier ({', '.join('%.2f' % x for x in r['bezier'])})   rms {r['rms'] * 100:.1f} % of the travel")
    print(f"   half {st['half']:.2f}  tail {st['tail']:.2f}  peak {st['peak']:.1f}x at {st['peak_at']:.2f}   2-98 % in {f60(r['dur']) * st['span']:.0f}f"
          f"   fastest step {pk / W * 100:.0f} {ax}/s   overshoot {max(over, 0) * 100:.1f} %"
          f"{'   starts at speed (after a cut)' if s_hot else ''}{'   cut off at speed' if e_hot else ''}")
    nm = nearest_ease(tt, val, float(tt[0]) if s_hot else None, float(tt[-1]) if e_hot else None)
    print("   nearest names: " + ", ".join(f"{n} {f60(D):.0f}f rms {e * 100:.1f} %" for e, n, D in nm))
    if r["rms"] > .03:
        print("   note: over 3 % error. Two moves in one range, a spring or a stepped source: shorten the range or key the values")
    return dict(channel=name, start_s=round(r["t0"], 3), dur_f=round(f60(r["dur"]), 1), bezier=r["bezier"], v0=round(r["v0"], 1), v1=round(r["v1"], 1), rms=round(r["rms"], 4),
                half=round(st["half"], 2), tail=round(st["tail"], 2), peak=round(st["peak"], 2), overshoot=round(float(max(over, 0)), 3), starts_hot=s_hot, ends_hot=e_hot, nearest=[n for _, n, _ in nm])


def cmd_curve(a):
    v = Vid(a.video); i0, i1 = v.span(a.start, a.end); box = parse_box(a.box, v.w, v.h) if a.box else (0, 0, v.w, v.h)
    if i1 - i0 < 3:
        die("fewer than 4 frames in this range")
    if (i1 - i0 + 1) > 1200:
        die("more than 1200 frames: measure one move at a time")
    rows = []; src = []; T = []
    if a.cam:
        import motioncheck as mc
        prev = None; Z = 1.0; X = Y = 0.0; bad = 0
        for i, f in v.frames(i0, i1, w=480, gray=True):
            p = mc._pyramid(f.astype(np.float32)); T.append(v.t[i])
            if prev is not None:
                e = mc.gm_estimate(prev, p); bad += e["ncc"] < .6; Z *= e["s"]; X = X * e["s"] + e["tx"] * v.w / 480; Y = Y * e["s"] + e["ty"] * v.w / 480
            prev = p; rows.append({"zoom": Z * 1000, "pan-x": X, "pan-y": Y})
        what = "whole picture (zoom x1000; pan = where the first picture's centre is now, px)"
        if bad:
            print(f"note: {bad} steps do not register well (cut, crossfade or too much of the picture moves on its own)")
    elif a.patch:
        gray = [f.astype(np.float32) for _, f in v.frames(i0, i1, gray=True)]; T = v.t[i0:i0 + len(gray)]
        A = track_patch(gray, parse_box(a.patch, v.w, v.h), search=a.reach); B = track_patch(gray, parse_box(a.patch2, v.w, v.h), search=a.reach) if a.patch2 else None
        for k, p in enumerate(A):
            r = dict(cx=p[0], cy=p[1]) if p else None
            if B is not None:
                r = dict(r, dist=math.hypot(B[k][0] - p[0], B[k][1] - p[1]), cx2=B[k][0], cy2=B[k][1]) if p and B[k] else None
            rows.append(r)
        what = "patch"
    elif a.edge:
        axis = {"left": "x", "right": "x", "x": "x", "top": "y", "bottom": "y", "y": "y"}[a.edge]
        fr = [f for _, f in v.frames(i0, i1, crop=box)]; T = v.t[i0:i0 + len(fr)]; near = None if a.near is None else a.near - (box[0] if axis == "x" else box[1])
        sign = {"+": 1, "-": -1}.get(a.sign, 0); rows = [None if p is None else {f"edge-{axis}": p} for p in edge_positions(fr, axis, sign, near, box, a.reach)]
        what = f"edge along {axis}"
    else:
        strips = None; mask = None; acc = []
        for i, f in v.frames(i0, i1, crop=box):
            if mask is None:
                e = np.concatenate([f[:3].reshape(-1, 3), f[-3:].reshape(-1, 3), f[:, :3].reshape(-1, 3), f[:, -3:].reshape(-1, 3)]).astype(float)
                mask, what = make_mask(a, np.median(e, 0))
            m = mask(f); rows.append(mask_box(m, box[0], box[1], a.need)); T.append(v.t[i])
            if a.strips:
                acc.append(m.sum(0).astype(np.int32))
        T = np.array(T)
        if a.strips:
            strips = np.array(acc)
    T = np.asarray(T, float)
    print(f"{os.path.basename(a.video)}  {T[0]:.3f}-{T[-1]:.3f} s, {len(T)} frames at {v.fps:.2f} fps, box {box}, {what}")
    ok = [k for k, r in enumerate(rows) if r]
    if a.tsv:
        keys = sorted({q for r in rows if r for q in r} - {"touch"}); f = open(a.tsv, "w", encoding="utf-8")
        f.write("frame\tt\tf60\t" + "\t".join(keys) + "\n")
        for k, r in enumerate(rows):
            f.write(f"{i0 + k}\t{T[k]:.4f}\t{f60(T[k] - T[0]):.1f}\t" + "\t".join("" if not r or q not in r else f"{r[q]:.2f}" for q in keys) + "\n")
        f.close(); print(a.tsv)
    if a.strips and not a.patch and not a.edge:
        strip_times(strips, box, T, a); return
    if len(ok) < 4:
        die("the thing was found in fewer than 4 frames. Check the box and the mask with `sheet --crop`")
    if len(ok) < len(rows):
        print(f"note: not found in {len(rows) - len(ok)} frames")
    R = [rows[k] for k in ok]; tt = T[ok]; held = 0
    touch = [r.pop("touch", "") for r in R]; SIDES = dict(x0="l", x1="r", w="lr", cx="lr", y0="t", y1="b", h="tb", cy="tb", area="lrtb", mx="lrtb", my="lrtb")
    chans = [c for c in (a.of.split(",") if a.of else []) if c]
    if not chans:
        tr = {}
        for c in R[0]:
            if c not in ("area", "mx", "my", "cx2", "cy2"):
                z = [r[c] for r, q in zip(R, touch) if not set(SIDES.get(c, "")) & set(q)]; tr[c] = abs(z[-1] - z[0]) if len(z) > 4 else 0.0
        best = max(tr, key=tr.get); chans = [best] + [c for c in ("cx", "cy", "w", "h", "dist") if c in tr and c != best and tr[c] > max(.25 * tr[best], a.least)]
    # sources that hold pictures: keep one sample per different picture, or the fit sees stairs
    c0 = chans[0]
    if c0 not in R[0]:
        die(f"no channel {c0}: there are {', '.join(R[0])}")
    x = np.array([r[c0] for r in R], float); st = np.abs(np.diff(x)); mv = st > .02 * max(np.ptp(x) / max(len(x), 1), 1e-6)
    if len(st) > 8 and .3 < 1 - mv.mean() < .8 and np.abs(np.diff(np.where(mv)[0])).max(initial=0) <= 4 and np.median(np.diff(np.where(mv)[0])) >= 2:
        keep = [0] + [k + 1 for k in np.where(mv)[0]]; held = len(R) - len(keep); R = [R[k] for k in keep]; tt = tt[keep]; touch = [touch[k] for k in keep]
        print(f"note: the source holds pictures; {held} repeated frames left out")
    out = []; first = None
    for c in chans:
        if c not in R[0]:
            die(f"no channel {c}: there are {', '.join(R[0])}")
        in_ = [k for k, q in enumerate(touch) if not set(SIDES.get(c, "")) & set(q)]            # the thing reaches past the box: its size is not known there
        if len(in_) < len(R):
            if len(in_) >= 5:
                print(f"{c}: {len(R) - len(in_)} frames left out, there the thing runs out of the box")
            else:
                print(f"{c}: the thing runs out of the box in almost every frame, the value is the box, not the thing"); in_ = list(range(len(R)))
        val = [R[k][c] for k in in_]; tc = tt[in_]; q = report_fit(c, tc, val, v, a)
        if q:
            first = first or (tc, val); out.append(q)
        if a.values:
            step = max(1, len(val) // 24); print("   values: " + " ".join(f"{f60(tc[k] - tt[0]):.0f}:{val[k]:.0f}" for k in range(0, len(val), step)))
    if a.plot and out:
        plot_fit(a.plot, *first, out[0])
    if a.json:
        json.dump(dict(file=a.video, fits=out), open(a.json, "w", encoding="utf-8"), indent=1); print(a.json)


def strip_times(S, box, T, a):
    """S = [frame, column] ink counts. Time when each strip reaches 10 / 50 / 90 % of its last value."""
    n = S.shape[1]; s = a.strips
    if "," in s:
        xs = [float(x) for x in s.split(",")]; xs = [x * a._W if max(xs) <= 1 else x for x in xs]; ed = [int(round(x - box[0])) for x in xs]
    elif s == "auto":            # gaps in the last frame cut the box into letters or words
        on = S[-3:].max(0) >= a.need; ed = []; k = 0; gap = a.gap
        run = []
        while k < n:
            if on[k]:
                e = k
                while e + 1 < n and (on[e + 1] or on[e + 1:e + 1 + gap].any()):
                    e += 1
                run.append((k, e + 1)); k = e + 1
            else:
                k += 1
        pairs = run
    else:
        ed = [int(round(x)) for x in np.linspace(0, n, int(s) + 1)]
    if s != "auto":
        pairs = [(max(0, p), min(n, q)) for p, q in zip(ed, ed[1:])]
    print(" #   x px          10 %     50 %     90 %     step (50 %)"); prev = None; steps = []
    for k, (p, q) in enumerate(pairs):
        y = S[:, p:q].sum(1).astype(float); full = float(np.median(y[-3:]))
        if full < 10:
            continue

        def at(z):
            j = int(np.argmax(y >= z * full))
            if y[j] < z * full:
                return float("nan")
            if j == 0:
                return T[0]
            return T[j - 1] + (T[j] - T[j - 1]) * (z * full - y[j - 1]) / max(y[j] - y[j - 1], 1e-9)
        t1, t5, t9 = at(.1), at(.5), at(.9); d = None if prev is None else f60(t5 - prev); prev = t5
        if d is not None:
            steps.append(d)
        print(f"{k:2d}   {p + box[0]:4d}-{q + box[0]:<4d}   {t1:7.3f}  {t5:7.3f}  {t9:7.3f}   {'' if d is None else f'{d:+.1f}f'}")
    if steps:
        z = np.array(steps); print(f"step: mean {z.mean():.2f}f, median {np.median(z):.2f}f, {z.min():.1f}..{z.max():.1f}f, from {T[0]:.3f} s")


def plot_fit(path, tt, val, r):
    W, H = 720, 420; im = Image.new("RGB", (W, H), (250, 250, 248)); d = ImageDraw.Draw(im); F = font(13); val = np.array(val, float)
    a, b = min(tt[0], r["start_s"]), max(tt[-1], r["start_s"] + r["dur_f"] / 60); lo, hi = min(val.min(), r["v0"], r["v1"]), max(val.max(), r["v0"], r["v1"])
    X = lambda t: 50 + (t - a) / max(b - a, 1e-9) * (W - 70); Y = lambda y: H - 40 - (y - lo) / max(hi - lo, 1e-9) * (H - 90)
    g = np.linspace(a, b, 300); p = r["v0"] + (r["v1"] - r["v0"]) * bez((g - r["start_s"]) / (r["dur_f"] / 60), *r["bezier"])
    d.line([(X(t), Y(y)) for t, y in zip(g, p)], fill=(210, 80, 40), width=2)
    for t, y in zip(tt, val):
        d.ellipse((X(t) - 3, Y(y) - 3, X(t) + 3, Y(y) + 3), outline=(30, 60, 160))
    d.text((12, 10), f"{r['channel']}  {r['dur_f']:.0f}f  bezier {r['bezier']}  rms {r['rms'] * 100:.1f} %   dots = film, line = fit", fill=(30, 30, 30), font=F)
    d.text((50, H - 28), f"{a:.2f} s", fill=(90, 90, 90), font=F); d.text((W - 90, H - 28), f"{b:.2f} s", fill=(90, 90, 90), font=F)
    im.save(path); print(path)


# ------------------------------------------------------------------------------------------------ colors
def lab(rgb):
    c = np.asarray(rgb, float) / 255; c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    m = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566], [.0883024619, .2817188376, .6299787005]])
    x = np.cbrt(c @ m.T); n = np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099], [.0259040371, .7827717662, -.8086757660]])
    return x @ n.T                                      # OKLab


def kmeans(X, k, seed=0, it=24):
    rng = np.random.default_rng(seed); C = [X[rng.integers(len(X))]]
    for _ in range(k - 1):
        d = np.min([((X - c) ** 2).sum(1) for c in C], 0); s = d.sum()
        if s <= 1e-12:
            break
        C.append(X[rng.choice(len(X), p=d / s)])
    C = np.array(C)
    for _ in range(it):
        A = np.argmin(((X[:, None] - C[None]) ** 2).sum(2), 1); N = np.array([X[A == j].mean(0) if (A == j).any() else C[j] for j in range(len(C))])
        if np.abs(N - C).max() < 1e-4:
            break
        C = N
    return C, A


def okl(h):
    L, a_, b_ = lab(rgb_of(h)[None])[0]; return float(L), float(math.hypot(a_, b_)), float(math.degrees(math.atan2(b_, a_)) % 360)


def swatches(px, k=8, merge=.035):
    """px = [n, 3] untouched pixels -> [(hex, share)]: the most common exact colour of each cluster, not the mean"""
    if len(px) > 60000:
        px = px[np.linspace(0, len(px) - 1, 60000).astype(int)]
    X = lab(px); C, A = kmeans(X, k); out = []
    order = sorted(range(len(C)), key=lambda j: -(A == j).sum()); used = []
    for j in order:                                     # join clusters that the eye cannot tell apart
        for u in used:
            if np.sqrt(((C[j] - C[u[0]]) ** 2).sum()) < merge:
                u.append(j); break
        else:
            used.append([j])
    for u in used:
        m = np.isin(A, u); p = px[m]; q = p.astype(np.int32) // 3; key = (q[:, 0] << 16) | (q[:, 1] << 8) | q[:, 2]
        val, cnt = np.unique(key, return_counts=True); top = p[key == val[np.argmax(cnt)]].astype(float).mean(0)
        out.append((hexof(top), float(m.mean())))
    return sorted(out, key=lambda x: -x[1])


HUES = [(15, "pink-red"), (45, "red-orange"), (75, "orange-amber"), (115, "yellow"), (160, "green"), (195, "teal"), (235, "cyan"), (270, "blue"), (300, "indigo"), (335, "violet"), (360, "magenta")]


def hue_name(h):
    return next(n for e, n in HUES if h <= e)


def color_summary(px):
    X = lab(px); C = np.hypot(X[:, 1], X[:, 2]); H = np.degrees(np.arctan2(X[:, 2], X[:, 1])) % 360; sat = C >= .09
    fam = {}
    for lo in range(0, 360, 30):
        s = float((sat & (H >= lo) & (H < lo + 30)).mean())
        if s >= .003:
            fam[lo] = s
    return dict(dark=float((X[:, 0] < .35).mean()), light=float((X[:, 0] > .85).mean()), saturated=float(sat.mean()), hues={f"{lo}-{lo + 30} {hue_name(lo + 15)}": round(s, 4) for lo, s in sorted(fam.items(), key=lambda x: -x[1])})


def sample_frame(f, step=None):
    step = step or max(1, int(round(math.sqrt(f.shape[0] * f.shape[1] / 60000)))); return f[step // 2::step, step // 2::step].reshape(-1, 3)


def cmd_colors(a):
    items = []
    for p in a.files:
        if p.lower().endswith(STILL_EXT):
            if p.lower().endswith((".jpg", ".jpeg")):
                print(f"note: {p} is a JPEG. A JPEG made by ffmpeg from a BT.709 film has shifted colours (median 7, up to 19 levels)", file=sys.stderr)
            items.append((os.path.basename(p), np.array(Image.open(p).convert("RGB"))))
        else:
            v = Vid(p); i0, i1 = v.span(a.start, a.end)
            ts = [float(x) for x in a.at.split(",")] if a.at else list(np.arange(v.t[i0] + min(a.every, v.dur) / 2, v.t[i1] + v.dt, a.every))
            for t in ts:
                i = int(np.argmin(np.abs(v.t - t))); items.append((f"{os.path.basename(p)} @{v.t[i]:.2f}", v.frame(i)))
    pool = []; res = []
    for name, f in items:
        H, W = f.shape[:2]
        if a.crop:
            x0, y0, x1, y1 = parse_box(a.crop, W, H); f0 = f[y0:y1, x0:x1]
        else:
            f0 = f
        px = sample_frame(f0); pool.append(px)
        if a.pick or a.line:
            print(name)
            for q in a.pick or []:
                z = [float(x) for x in q.split(",")]; x, y = (z[0] * W, z[1] * H) if max(z[:2]) <= 1 else z[:2]; r = int(z[2]) if len(z) > 2 else 2
                x, y = int(round(x)), int(round(y)); print(f"   {x},{y}  {hexof(np.median(f[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1].reshape(-1, 3), 0))}")
            if a.line:
                z = [float(x) for x in a.line.split(",")]; z = [z[0] * W, z[1] * H, z[2] * W, z[3] * H] if max(z) <= 1 else z; L = math.hypot(z[2] - z[0], z[3] - z[1])
                for k in range(a.n):
                    u = k / max(a.n - 1, 1); x, y = int(round(z[0] + (z[2] - z[0]) * u)), int(round(z[1] + (z[3] - z[1]) * u)); x, y = min(max(x, 1), W - 2), min(max(y, 1), H - 2)
                    print(f"   +{L * u:6.1f} px  {x},{y}  {hexof(f[y - 1:y + 2, x - 1:x + 2].reshape(-1, 3).mean(0))}")
            continue
        s = color_summary(px); sw = swatches(px, a.k); res.append(dict(name=name, swatches=sw, **s))
        if a.each or len(items) == 1:
            print(f"{name}   dark {s['dark'] * 100:.0f} %  light {s['light'] * 100:.0f} %  saturated {s['saturated'] * 100:.1f} %"); _print_sw(sw)
    if res and len(items) > 1:
        px = np.concatenate(pool); s = color_summary(px); sw = swatches(px, a.k); sat = np.array([r["saturated"] for r in res])
        print(f"all {len(items)} pictures   dark {s['dark'] * 100:.0f} %  light {s['light'] * 100:.0f} %  saturated {s['saturated'] * 100:.1f} %"); _print_sw(sw)
        print("hue families over 0.3 %: " + (", ".join(f"{k} {x * 100:.1f} %" for k, x in s["hues"].items()) or "none"))
        print(f"saturated area per picture: median {np.median(sat) * 100:.1f} %, highest {sat.max() * 100:.1f} % ({res[int(sat.argmax())]['name']})")
        res = dict(all=dict(swatches=sw, **s), each=res)
    if a.json and res:
        json.dump(res, open(a.json, "w", encoding="utf-8"), indent=1); print(a.json)


def _print_sw(sw):
    for h, s in sw:
        L, C, H = okl(h); print(f"   {h}  {s * 100:5.1f} %   L {L:.2f} C {C:.3f}" + (f"  {hue_name(H)}" if C >= .04 else "  neutral"))


# ------------------------------------------------------------------------------------------------ holds
def find_holds(v, i0, i1, min_f=24, cuts=None, W=320, store=None):
    """A hold: over any 1/12 s at most 3 % of the 32 x 18 blocks change, all of them inside one box of 10 % of the frame. -> list of dicts"""
    k = max(1, int(round(v.fps / 12))); buf = []; H = None; rows = []
    for i, f in (sorted(store.items()) if store and len(store) >= i1 - i0 else v.frames(i0, i1, w=W, gray=True)):
        g = f.astype(np.int16)
        if H is None:
            H = g.shape[0] // 10 * 10
        buf.append(g[:H])
        if len(buf) > k:
            d = np.abs(buf[-1] - buf[0]).astype(np.float32).reshape(H // 10, 10, -1, 10); m = (d.mean((1, 3)) > 1.6) | (d.max((1, 3)) > 26)
            rows.append((i, m)); buf.pop(0)
    out = []; cur = None; cuts = sorted(cuts or [])

    def quiet(m):
        if not m.any():
            return True
        ys, xs = np.nonzero(m); return m.mean() <= .03 and (xs.max() - xs.min() + 1) * (ys.max() - ys.min() + 1) <= .10 * m.size
    for i, m in rows + [(None, None)]:
        if i is not None and quiet(m) and not any(i - k < c <= i for c in cuts):
            cur = cur or [i - k, i, np.zeros(m.shape, int), 0]
            cur[1] = i; cur[2] += m; cur[3] += 1
        elif cur:
            L = f60(v.t[cur[1]] - v.t[cur[0]])
            if L >= min_f:
                out.append(cur)
            cur = None
    res = []
    for a0, b0, acc, n in out:
        G = {}
        for j in (a0, b0):
            G[j] = (store[j] if store and j in store else next(v.frames(j, j, w=W, gray=True))[1]).astype(np.float32)
        s = _speed(_gm(G[a0], G[b0]), W, max(v.t[b0] - v.t[a0], 1e-3)); on = acc >= max(1, .3 * acc.max())
        if s["ncc"] > .8 and (abs(s["zoom"]) > .25 or math.hypot(s["px"], s["py"]) > .25):
            life = f"creep {s['zoom']:+.1f} %/s, pan {math.hypot(s['px'], s['py']):.1f} %W/s"
        elif on.any():
            ys, xs = np.nonzero(on); hh, ww = on.shape; life = f"one part at {(xs.min() + xs.max() + 1) / 2 / ww * 100:.0f} %W, {(ys.min() + ys.max() + 1) / 2 / hh * 100:.0f} %H, {(xs.max() - xs.min() + 1) / ww * 100:.0f} x {(ys.max() - ys.min() + 1) / hh * 100:.0f} %"
        else:
            life = "nothing"
        res.append(dict(t0=round(float(v.t[a0]), 3), t1=round(float(v.t[b0]), 3), f=round(f60(v.t[b0] - v.t[a0])), life=life))
    return res


def cmd_holds(a):
    v = Vid(a.video); i0, i1 = v.span(a.start, a.end); st = {}; cuts, _ = find_cuts(v, i0, i1, store=st); H = find_holds(v, i0, i1, a.min, [c["i"] for c in cuts], store=st)
    T = v.t[i1] - v.t[i0] + v.dt
    print(f"{os.path.basename(a.video)}  {v.t[i0]:.2f}-{v.t[i1]:.2f} s, holds of {a.min}f or more")
    for h in H:
        print(f"  {h['t0']:7.2f}-{h['t1']:<7.2f} {h['f']:4d}f ({h['f'] / 60:.2f} s)  lives: {h['life']}")
    if H:
        L = np.array([h["f"] for h in H]); print(f"{len(H)} holds, longest {L.max()}f ({L.max() / 60:.2f} s), median {np.median(L):.0f}f, {L.sum() / 60 / T * 100:.0f} % of the time, one per {T / len(H):.1f} s")
    else:
        print("no hold: something larger always moves")
    if a.json:
        json.dump(H, open(a.json, "w", encoding="utf-8"), indent=1)


# ------------------------------------------------------------------------------------------------ board
FIELDS = ["id", "kind", "title", "maker", "url", "at", "watched", "why", "look", "joins", "type", "colour", "steal", "leave"]
JOINS = ["shape", "leader", "container", "world", "speed", "place", "plain"]
BOARD = {"schema": "refboard/1", "subject": "", "brief": "", "date": "", "scout": "", "queries": [], "brand": {"site": "", "hex": {}, "type": "", "shape": "", "source": []}, "refs": [],
         "pick": {"look": "", "why": "", "take": [], "refuse": [], "ours": ""}}


def looks():
    return sorted(f[:-3] for f in os.listdir(LOOKS_DIR) if f.endswith(".md")) if os.path.isdir(LOOKS_DIR) else []


def load_board(p):
    if not os.path.isfile(p):
        die(f"no board {p}: run `board init {p} --subject ...`")
    b = json.load(open(p, encoding="utf-8"))
    for r in b.get("refs", []):
        r["joins"] = words(r.get("joins"))
    return b


def words(x):
    """joins as a list: "shape, speed" written by hand counts as two words, not as letters."""
    return [q for q in re.split(r"[,\s]+", x) if q] if isinstance(x, str) else list(x or [])


def save_board(p, b):
    tmp = p + ".tmp"; json.dump(b, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, p)


def check_board(b):
    F, W = [], []; R = b.get("refs", []); ids = [r.get("id") for r in R]
    if not b.get("subject") or not b.get("brief"):
        F.append("subject and brief are empty")
    if not b.get("queries"):
        W.append("no queries written down: the next person cannot repeat the search")
    br = b.get("brand") or {}
    if not br.get("source"):
        F.append("brand.source is empty: open the subject's own site, press kit or store page first (or write \"none: <reason>\")")
    elif not br.get("hex"):
        W.append("brand.hex is empty: take the official hexes or `palette.py extract`")
    if len(set(ids)) != len(ids):
        F.append("two references share an id")
    for k, lo in (("similar", 3), ("distinct", 3)):
        n = sum(r.get("kind") == k for r in R)
        if n < lo:
            F.append(f"{n} {k} references, need {lo}-5")
        elif n > 5:
            W.append(f"{n} {k} references: keep the 5 best")
    LK = looks()
    for r in R:
        miss = [f for f in FIELDS if not r.get(f)]
        if miss:
            F.append(f"{r.get('id')}: missing {', '.join(miss)}")
        if r.get("look") and LK and r["look"] not in LK and not str(r["look"]).startswith("other:"):
            F.append(f"{r.get('id')}: look {r['look']!r} is not in looks/ (use one of {', '.join(LK)}, or other:<three words>)")
        bad = [j for j in r.get("joins") or [] if j not in JOINS]
        if bad:
            F.append(f"{r.get('id')}: joins {bad}; use {', '.join(JOINS)}")
        for f in ("steal", "leave", "why"):
            s = str(r.get(f) or "")
            if len(s) > 160 or s.count(";") > 1:
                W.append(f"{r.get('id')}: {f} is more than one thing")
        m = r.get("marks") or {}
        if not m.get("measured") and not re.search(r"\d", str(m.get("read") or "")):
            W.append(f"{r.get('id')}: no number (a file: `board measure`; only seen in a browser: `board add --id {r.get('id')} --read \"3 cuts in 10 s, longest rest 60f, red 70 %\"`)")
    for key, cap, what in (("maker", 2, "one maker"), ("look", 2, "one look")):
        c = {}
        for r in R:
            c.setdefault(str(r.get(key)).lower(), []).append(r.get("id"))
        for k, v in c.items():
            if len(v) > cap and k not in ("none", ""):
                W.append(f"{len(v)} references of {what} ({k}: {', '.join(map(str, v))}): the board is one film copied")
    p = b.get("pick") or {}
    if not p.get("look"):
        F.append("pick.look is empty")
    elif LK and p["look"] not in LK and not str(p["look"]).startswith("other:"):
        F.append(f"pick.look {p['look']!r} is not in looks/")
    T = p.get("take") or []
    if len(T) < 2:
        F.append("pick.take needs 2-4 lines {ref, what, shot}")
    for t in T:
        if t.get("ref") not in ids:
            F.append(f"pick.take names {t.get('ref')!r}, which is not on the board")
    if len(T) >= 2 and len({t.get("ref") for t in T}) == 1:
        F.append("everything is taken from one reference: that is a copy")
    if not p.get("refuse"):
        F.append("pick.refuse is empty: write at least one thing the references do and this film will not")
    if not p.get("ours"):
        F.append("pick.ours is empty: the one picture nobody else would use for this subject")
    return F, W


def cmd_board(a):
    p = a.board
    if a.action == "init":
        if os.path.exists(p):
            die(f"{p} exists already")
        b = json.loads(json.dumps(BOARD)); b.update(subject=a.subject or "", brief=a.brief or "", date=datetime.date.today().isoformat(), scout="ego-browser" if shutil.which("ego-browser") else "web-search")
        save_board(p, b); print(f"{p}  looks: {', '.join(looks())}, other:<three words>  joins: {', '.join(JOINS)}"); return
    b = load_board(p)
    if a.action == "add":
        r = json.loads(open(a.ref[1:], encoding="utf-8").read() if a.ref and a.ref.startswith("@") else a.ref or "{}")
        for f in FIELDS:
            x = getattr(a, f, None)
            if x:
                r[f] = x
        if r.get("joins"):
            r["joins"] = words(r["joins"])
        if a.read:
            r["marks"] = dict(r.get("marks") or {}, read=a.read)
        if not r.get("id"):
            r["id"] = f"R{len(b['refs']) + 1}"
        old = next((k for k, q in enumerate(b["refs"]) if q.get("id") == r["id"]), None)
        if old is None:
            b["refs"].append(r)
        else:
            r["marks"] = dict(b["refs"][old].get("marks") or {}, **(r.get("marks") or {})); b["refs"][old].update(r)
        save_board(p, b); print(f"{r['id']}: missing {', '.join(f for f in FIELDS if not (b['refs'][old] if old is not None else r).get(f)) or 'nothing'}")
    elif a.action == "measure":
        r = next((q for q in b["refs"] if q.get("id") == a.id), None) or die(f"no reference {a.id} on the board")
        if not a.file:
            die("board measure BOARD --id R1 --file FILM [--from S --to S]")
        v = Vid(a.file); i0, i1 = v.span(a.start, a.end); st = {}; cuts, shots = find_cuts(v, i0, i1, store=st); H = find_holds(v, i0, i1, 24, [c["i"] for c in cuts], store=st)
        n = int(min(24, max(4, (v.t[i1] - v.t[i0])))); px = np.concatenate([sample_frame(v.frame(int(i)), 12) for i in np.linspace(i0, i1, n + 2)[1:-1]])
        s = color_summary(px); m = r.setdefault("marks", {}); m["measured"] = dict(
            seconds=[round(float(v.t[i0]), 2), round(float(v.t[i1] + v.dt), 2)], fps=round(v.fps, 2), pace=pace(v, shots), cuts=[round(c["t"], 2) for c in cuts],
            joins={k: sum(c["join"] == k for c in cuts) for k in sorted({c["join"] for c in cuts})},
            holds=dict(n=len(H), longest_f=max([h["f"] for h in H], default=0), share=round(sum(h["f"] for h in H) / 60 / float(v.t[i1] - v.t[i0]), 2)),
            colour=dict(swatches=[[h, round(q, 3)] for h, q in swatches(px, 7)[:7]], dark=round(s["dark"], 2), light=round(s["light"], 2), saturated=round(s["saturated"], 3), hues=s["hues"]))
        save_board(p, b); q = m["measured"]
        print(f"{a.id}: {q['pace']['shots']} shots, median {q['pace']['median_s']} s, CV {q['pace']['cv']}; joins {q['joins'] or 'none'}; {q['holds']['n']} holds, longest {q['holds']['longest_f']}f; "
              f"saturated {q['colour']['saturated'] * 100:.1f} %; " + " ".join(f"{h} {x * 100:.0f} %" for h, x in q["colour"]["swatches"][:5]))
    elif a.action == "check":
        F, W = check_board(b)
        for x in F:
            print("FAIL", x)
        for x in W:
            print("WARN", x)
        print(f"{p}: {len(b['refs'])} references, {len(F)} FAIL, {len(W)} WARN"); sys.exit(1 if F else 0)
    elif a.action == "cite":
        F, _ = check_board(b); k = b["pick"]
        if F:
            print(f"note: the board has {len(F)} FAIL; run board check", file=sys.stderr)
        print(json.dumps({"refs": {"board": os.path.basename(p), "look": k.get("look"), "take": k.get("take"), "refuse": k.get("refuse"), "ours": k.get("ours")}}, ensure_ascii=False, indent=1)[2:-2])


# ------------------------------------------------------------------------------------------------ cli
def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = ap.add_subparsers(dest="cmd", required=True)

    def rng(p):
        p.add_argument("--from", dest="start", type=float, default=0.0); p.add_argument("--to", dest="end", type=float)
    p = s.add_parser("env"); p.set_defaults(fn=cmd_env)
    p = s.add_parser("fetch"); p.add_argument("url"); p.add_argument("--section"); p.add_argument("--out"); p.add_argument("--allowed", help="the user's own words that allow the download")
    p.add_argument("--format", default=FMT); p.add_argument("--print-cmd", action="store_true", help="only print the yt-dlp command"); p.set_defaults(fn=cmd_fetch)
    p = s.add_parser("sheet"); p.add_argument("video"); p.add_argument("out"); rng(p); p.add_argument("--step", type=float, default=6); p.add_argument("--cols", type=int, default=6); p.add_argument("--w", type=int, default=320)
    p.add_argument("--crop"); p.add_argument("--max", type=int, default=160); p.set_defaults(fn=cmd_sheet)
    p = s.add_parser("still"); p.add_argument("video"); p.add_argument("t", type=float); p.add_argument("out"); p.add_argument("--crop"); p.set_defaults(fn=cmd_still)
    p = s.add_parser("cuts"); p.add_argument("video"); rng(p); p.add_argument("--json"); p.add_argument("--sheet"); p.add_argument("--max", type=int, default=20); p.set_defaults(fn=cmd_cuts)
    p = s.add_parser("curve"); p.add_argument("video"); rng(p); p.add_argument("--box")
    p.add_argument("--not", dest="nott"); p.add_argument("--key"); p.add_argument("--bright", type=float); p.add_argument("--dark", type=float); p.add_argument("--tol", type=float, default=30)
    p.add_argument("--edge", choices=["left", "right", "top", "bottom", "x", "y"]); p.add_argument("--near", type=float, help="px in the source frame"); p.add_argument("--sign", choices=["+", "-"], help="+ dark to light, - light to dark, going right or down")
    p.add_argument("--cam", action="store_true", help="the move of the whole picture"); p.add_argument("--patch"); p.add_argument("--patch2"); p.add_argument("--reach", type=int, default=90, help="search distance in px per frame"); p.add_argument("--of"); p.add_argument("--strips")
    p.add_argument("--need", type=int, default=3, help="pixels a row or column needs to count"); p.add_argument("--gap", type=int, default=3, help="--strips auto: px gap inside one letter"); p.add_argument("--least", type=float, default=3.0)
    p.add_argument("--ends", choices=["auto", "rest", "cut"], default="auto"); p.add_argument("--values", action="store_true"); p.add_argument("--tsv"); p.add_argument("--plot"); p.add_argument("--json"); p.set_defaults(fn=cmd_curve, _W=1920)
    p = s.add_parser("colors"); p.add_argument("files", nargs="+"); rng(p); p.add_argument("--at"); p.add_argument("--every", type=float, default=1.0); p.add_argument("--k", type=int, default=8); p.add_argument("--crop"); p.add_argument("--each", action="store_true")
    p.add_argument("--pick", action="append"); p.add_argument("--line"); p.add_argument("--n", type=int, default=9); p.add_argument("--json"); p.set_defaults(fn=cmd_colors)
    p = s.add_parser("holds"); p.add_argument("video"); rng(p); p.add_argument("--min", type=float, default=24); p.add_argument("--json"); p.set_defaults(fn=cmd_holds)
    p = s.add_parser("board"); p.add_argument("action", choices=["init", "add", "measure", "check", "cite"]); p.add_argument("board"); p.add_argument("--subject"); p.add_argument("--brief"); p.add_argument("--ref", help="JSON text or @file")
    for f in FIELDS:
        p.add_argument("--" + f)
    p.add_argument("--read", help="numbers read by eye in a browser, when there is no file to measure")
    p.add_argument("--file"); rng(p); p.set_defaults(fn=cmd_board)
    return ap


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:       # noqa: BLE001
        pass
    a = build_parser().parse_args(argv)
    if a.cmd == "curve":
        a._W = Vid(a.video).w
    a.fn(a)


if __name__ == "__main__":
    main()
