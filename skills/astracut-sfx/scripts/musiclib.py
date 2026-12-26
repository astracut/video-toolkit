"""Real music for a film: finds it by mood, instrument and tempo, brings the file, and measures where it grows. Never makes music.

  python -X utf8 musiclib.py find uplifting piano 120 bpm      pieces of incompetech.com (its maker publishes the list for programs; CC BY 4.0, credit needed)
  python -X utf8 musiclib.py get URL [--to FOLDER]             saves it (default SFXDIR/local/music) with its credit in a .txt, then measures it
  python -X utf8 musiclib.py measure FILE...                   beat, first sound, loudness every 5 s, quiet and full places

find words, "no" before what must not be in it (no drums, no vocals): moods (bright relaxed calming driving grooving uplifting epic somber humorous mystical suspenseful dark), kinds (electronica
jazz funk rock pop classical soundtrack), instruments, "120 bpm". get takes any https address of a sound file; you check the licence on its page."""
import json, os, re, subprocess, sys, time, urllib.parse, urllib.request
import numpy as np
import soundlib
LIST = "https://incompetech.com/music/royalty-free/pieces.json"
GENRE = {2: "African", 3: "Blues", 4: "Classical", 5: "Contemporary", 6: "Disco", 7: "Electronica", 8: "Funk", 9: "Holiday", 10: "Horror", 11: "Jazz", 12: "Latin", 13: "Modern", 14: "Musical",
         15: "Polka", 16: "Pop", 18: "Reggae", 19: "Rock", 20: "Silent Film Score", 21: "Ska", 22: "Soundtrack", 23: "Stings", 24: "Unclassifiable", 25: "World", 26: "Urban"}
ALIKE = {"film": "soundtrack", "movie": "soundtrack", "score": "soundtrack", "cinematic": "soundtrack", "tech": "electronica", "electronic": "electronica", "calm": "calming", "upbeat": "bright", "happy": "bright", "sad": "somber", "energetic": "driving", "vocals": "voice"}
class Https(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, url):
        if not url.lower().startswith("https://"): raise SystemExit("that leads to an address that is not https")
        return super().redirect_request(req, fp, code, msg, headers, url)
def web(url):
    if not url.startswith("https://"): raise SystemExit("only https addresses")
    return urllib.request.build_opener(Https).open(urllib.request.Request(url, headers={"User-Agent": "music-finder/1.0"}), timeout=60)
def pieces():
    d = os.path.join(soundlib.folder(), "local", "music"); p = os.path.join(d, "list.json")
    try: kept = json.load(open(p, encoding="utf8")); old = time.time() - os.path.getmtime(p) > 14 * 86400
    except (OSError, ValueError): kept, old = None, True
    if old:
        try:
            b = web(LIST).read(); new = json.loads(b); os.makedirs(d, exist_ok=True)
            open(p + ".part", "wb").write(b); os.replace(p + ".part", p); kept = new
        except (OSError, ValueError) as e:  # an old list is better than none
            if kept is None: raise SystemExit(f"the list of pieces could not be read: {e}")
    return kept
def find(words):
    ask = " ".join(words).lower(); without = [w.rstrip("s") for w in re.findall(r"\b(?:no|without)\s+([\w-]+)", ask)]; ask = re.sub(r"\b(?:no|without)\s+[\w-]+", " ", ask)
    ask = [w for w in re.split(r"[\s,]+", ask) if w and w not in ("bpm", "music", "video", "a", "and", "with", "for", "the")]; tempo = next((float(w.replace("bpm", "")) for w in ask if re.fullmatch(r"\d+(bpm)?", w)), None); out = []
    ask = [w for w in ask if not re.fullmatch(r"\d+(bpm)?", w)]; split = lambda t: re.split(r"[^\w-]+", (t or "").lower()); L = pieces()
    without += ["voice", "choir", "singer"] * ("vocal" in without) + ["percussion"] * ("drum" in without)
    def worth(e, w):
        kind = GENRE.get(int(e.get("genre") or 0), "").replace("Silent Film Score", "Silent")
        return max([v for t, v in [(e.get("feel"), 3), (kind, 3), (e.get("instruments"), 2.5), (e.get("title"), 1.5), (e.get("description"), 1)] for x in (w, ALIKE.get(w)) if x and x in split(t)] or [0])
    unknown = [w for w in ask if not any(worth(e, w) for e in L)]
    if unknown: print("the list does not know: " + ", ".join(unknown) + " (English words only)")
    if ask and len(unknown) == len(ask): return print("nothing fits: use the words listed in --help")
    for e in L:
        if any(x.rstrip("s") in without for x in split(e.get("instruments"))): continue
        s = sum(worth(e, w) for w in ask); bpm = float(e.get("bpm") or 0)
        if tempo and bpm: s += max(0, 3 - min(abs(bpm * k - tempo) + (0 if k == 1 else 3) for k in (.5, 1, 2)) / 4)
        if s: out.append((s + max(0, int((e.get("uploaded") or "2005")[:4]) - 2005) * .04, e))
    for _, e in sorted(out, key=lambda x: -x[0])[:12]:
        print(f"{e['title']} | {(e.get('length') or '?').removeprefix('00:')} | {e.get('bpm') or '?'} bpm | {e.get('feel')} | {GENRE.get(int(e.get('genre') or 0), '')}, {e.get('instruments')}\n    {' '.join((e.get('description') or '').split())[:150]}\n    {e['url']}")
    if not out: print("nothing fits: use the words listed in --help")
def measure(path, name=None):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "11025", "-f", "f32le", "-"], capture_output=True)
    x = np.frombuffer(r.stdout, "<f4")
    name = name or os.path.basename(path)
    if not len(x): raise SystemExit(f"{name}: no sound ({r.stderr.decode(errors='replace')[:200]})")
    if len(x) < 3 * 11025: return print(f"{name}: {len(x)/11025:.1f} s, too short to measure")
    n = 5 * 11025; a = np.array([np.sqrt((x[i:i + n] ** 2).mean()) for i in range(0, len(x), n)]); db = 20 * np.log10(a + 1e-9); on = np.argmax(np.abs(x) > .01) / 11025
    h = 110; e = np.array([np.abs(np.fft.rfft(x[i:i + 512] * np.hanning(512))) for i in range(0, min(len(x), 11025 * 90) - 512, h)]); f = np.maximum(np.diff(np.log1p(10 * e), axis=0), 0).sum(1); f = f - np.convolve(f, np.ones(50) / 50, "same")
    c = np.correlate(f, f, "full")[len(f) - 1:]; lag = np.arange(1, len(c)); t = 60 / (lag * h / 11025); k = (t > 70) & (t < 180); b = t[k][np.argmax(c[1:][k])]
    print(f"{name}: {len(x)/11025:.1f} s, first sound {on:.2f} s, beat about {b:.0f} bpm ({60/b:.3f} s; half or double is possible)")
    up = np.diff(db); most = [i for i in np.argsort(-up)[:3] if up[i] > 1]
    print("  dB every 5 s: " + " ".join(f"{v:.0f}" for v in db)); print("  grows most at " + ", ".join(f"{(i + 1) * 5} s ({up[i]:+.0f} dB)" for i in most) if most else "  does not grow anywhere")
def get(url, to=None):
    try: e = next((e for e in pieces() if e["url"] == url), None)
    except SystemExit: e = None  # only its credit line is missing
    d = to or os.path.join(soundlib.folder(), "local", "music"); os.makedirs(d, exist_ok=True)
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", urllib.parse.unquote(urllib.parse.urlparse(url).path.rsplit("/", 1)[-1])).strip(" .") or "music"
    if not re.search(r"\.(mp3|wav|ogg|flac|m4a)$", name, re.I): name += ".mp3"
    s, x = os.path.splitext(name); n = 1; c = e["credit"] if e else "licence and credit: see the page this came from"
    while True:  # the credit beside a file says where it came from; another file of the same name gets a number
        p = os.path.join(d, s + (f" {n}" if n > 1 else "") + x); about = os.path.splitext(p)[0] + ".txt"; n += 1
        if not os.path.exists(about) and not os.path.exists(p): break
        if os.path.exists(about) and url in open(about, encoding="utf8").read().split("\n") and os.path.exists(p): break
    if not os.path.exists(p):
        r = web(url); kind = r.headers.get("Content-Type", ""); size = r.headers.get("Content-Length")
        if kind.startswith(("text/", "image/")) or "json" in kind: raise SystemExit("that is a page, not a sound file")
        b = r.read((80 << 20) + 1)
        if len(b) > 80 << 20 or size and len(b) != int(size): raise SystemExit("it did not arrive whole, or is larger than 80 MB")
        open(p + ".part", "wb").write(b)
        try: measure(p + ".part", os.path.basename(p))
        except SystemExit: os.remove(p + ".part"); raise
        open(about, "w", encoding="utf8").write(c + "\n" + url + "\n"); os.replace(p + ".part", p)
    else: measure(p)
    print(p); print("credit for the description of the video:\n" + c)
if __name__ == "__main__":
    a = sys.argv[1:]; to = None
    if "--to" in a: i = a.index("--to"); to = a[i + 1]; del a[i:i + 2]
    if len(a) > 1 and a[0] == "find": find(a[1:])
    elif len(a) == 2 and a[0] == "get": get(a[1], to)
    elif len(a) > 1 and a[0] == "measure": [measure(p) for p in a[1:]]
    else: sys.exit(__doc__)
