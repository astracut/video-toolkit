"""The sounds of an edit: recorded files that were downloaded, found by role, at a level you name. Never makes a sound.

  python -X utf8 soundlib.py check                        which sounds of library.json are on this computer; page and title of the missing ones
  python -X utf8 soundlib.py fetch                        downloads the missing ones that are public domain (CC0) and have a fixed address, and checks each hash
  python -X utf8 soundlib.py measure FILE...              attack, length, tone, level, notes: to choose without ears and to catch a bad file
  python -X utf8 soundlib.py sheet OUT.png FILE...        the same as pictures (spectrograms), to compare candidates side by side
  python -X utf8 soundlib.py add FILE ROLE[,ROLE] --title T --page URL --license L [--source S] [--url DIRECT]     copy a downloaded file into the library;
                                                          --url only for CC0 files with an address that never changes: fetch uses it
  python -X utf8 soundlib.py film FILM [PROJECT.starcut.json] [--png OUT.png]          what one hears when: events, levels, peaks, rests

Files live in SFXDIR/local/<source>/ (outside Git: many free licences forbid passing the files on). library.json holds only names, pages,
hashes and measurements. SFXDIR: ASTRACUT_SFXDIR, else sfxdir.path beside this skill. measure, sheet and film need ffmpeg."""
import glob, hashlib, json, os, re, shutil, struct, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); LIB = os.path.join(HERE, "..", "library.json")
REF = -12.0            # volume 1 of a library sound = its loudest tenth of a second at this level (dBFS): .5 = -18, .25 = -24
def folder():
    p = os.path.join(HERE, "..", "sfxdir.path"); d = os.environ.get("ASTRACUT_SFXDIR") or (open(p, encoding="utf-8-sig").read().strip() if os.path.exists(p) else "")
    if not os.path.isdir(d): raise SystemExit("sound folder not found: set ASTRACUT_SFXDIR or fill astracut-sfx/sfxdir.path")
    return d
def library():
    return json.load(open(LIB, encoding="utf8")) if os.path.exists(LIB) else []
def samples(path):
    """(samples x channels as floats, rate) of a WAV file: 8 to 32 bit, float, and the "extensible" header many downloads have (Python's wave module refuses it)."""
    d = open(path, "rb").read(); i = 12; fmt = None
    if d[:4] != b"RIFF" or d[8:12] != b"WAVE": raise SystemExit(f"{path} is not a WAV file: ffmpeg -i in.mp3 out.wav")
    while i + 8 <= len(d):
        n = struct.unpack("<I", d[i+4:i+8])[0]; body = d[i+8:i+8+n]
        if d[i:i+4] == b"fmt ": tag, ch, sr, _, _, bits = struct.unpack("<HHIIHH", body[:16]); fmt = struct.unpack("<H", body[24:26])[0] if tag == 0xFFFE else tag
        if d[i:i+4] == b"data" and fmt:
            b = bits//8; body = body[:len(body)//(b*ch)*b*ch]
            if fmt == 3: x = np.frombuffer(body, "<f%d" % b).astype(float)
            elif b == 1: x = np.frombuffer(body, np.uint8)/128. - 1
            else: a = np.frombuffer(body, np.uint8).reshape(-1, b); x = sum(a[:, k].astype(np.int64) << (8*k) for k in range(b)); x = (x - ((x >> (bits - 1)) << bits))/2.**(bits - 1)
            return x.reshape(-1, ch), sr
        i += 8 + n + (n & 1)
    raise SystemExit(f"{path}: no sound in the file")
_seen = {}
def level(path):
    """(first hit, loudest moment, level of the loudest tenth of a second in dBFS, length); times in seconds."""
    if path not in _seen:
        x, sr = samples(path); x = x.mean(1); n = len(x); k = max(1, sr//100); m = max(1, -(-n//k)); e = (np.pad(x, (0, m*k - n)).reshape(m, k)**2).mean(1) + 1e-12
        _seen[path] = (float(np.argmax(e > e.max()*.1))*.01, float(e.argmax())*.01, float(10*np.log10(np.convolve(e, np.ones(10)/10).max())), n/sr)
    return _seen[path]
def find(name):
    """(path, volume that brings it to REF, note). name: a role (whoosh), a number of the library (2632), a file name in the sound folder, or a path.
    A recorded sound always wins; the synthetic Skylight set only stands in, and note says so."""
    if os.path.isfile(name): return name.replace("\\", "/"), 1.0, ""
    d = folder(); want = [e for e in library() if name in e["roles"] or name == e["id"]]; miss = ""
    for e in want:
        for p in sorted(glob.glob(os.path.join(d, "local", "**", e["file"]), recursive=True)): return p.replace("\\", "/"), 10**((REF - level(p)[2])/20), ""
        miss = miss or f"download \"{e['title']}\" from {e['page']} to {d}/local/{e['source']}/{e['file']}"
    c = [p for x in ("", ".wav") for p in (os.path.join(d, name + x), os.path.join(d, "local", name + x)) if os.path.isfile(p)] or sorted(glob.glob(os.path.join(d, "local", "**", os.path.basename(name) + ".wav"), recursive=True))
    if c: return c[0].replace("\\", "/"), 1.0, ""
    s = os.path.join(d, "skylight", os.path.basename(name) + ".wav")
    if os.path.isfile(s): return s.replace("\\", "/"), 10**((REF - level(s)[2])/20), f"sound {name!r} is a synthetic stand-in: " + (miss or "choose and download a recorded one (astracut-sfx section 2)")
    c = sorted(glob.glob(os.path.join(d, "**", os.path.basename(name) + ".wav"), recursive=True))
    if c: return c[0].replace("\\", "/"), 1.0, ""
    raise SystemExit(f"no sound {name!r}" + (f": {miss}" if miss else ". Roles: " + ", ".join(sorted(r for e in library() for r in e["roles"]))))

def place(e): return os.path.join(folder(), "local", e["source"], e["file"])
def same(e, p):
    """The file is the one that was chosen. One that was converted here from OGG may differ in its last bits, so its length counts."""
    if hashlib.sha256(open(p, "rb").read()).hexdigest() == e["sha256"]: return True
    return "url" in e and not e["url"].lower().endswith(".wav") and abs(level(p)[3] - e["length"]) < .02
def store(src, p):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if src.lower().endswith(".wav"): shutil.copyfile(src, p)
    else: subprocess.run(["ffmpeg", "-v", "error", "-n", "-i", src, "-c:a", "pcm_s24le", p], check=True)
def fetch():
    import tempfile, urllib.request
    bad = 0
    for e in library():
        p = place(e)
        if os.path.isfile(p): continue
        if "url" not in e: print(f"by hand  {e['id']}: {e['title']}, {e['page']}\n         save as {p}"); continue
        d = urllib.request.urlopen(e["url"], timeout=60).read()
        if hashlib.sha256(d).hexdigest() != e["url_sha256"]: bad += 1; print(f"REFUSED  {e['id']}: the file at its address has changed"); continue
        with tempfile.TemporaryDirectory() as t:
            q = os.path.join(t, "s" + os.path.splitext(e["url"])[1]); open(q, "wb").write(d); store(q, p)
        print("fetched ", e["id"])
    return bad

# ---- looking at sounds
SR = 48000; NOTES = "C C# D D# E F F# G G# A A# B".split()
def load(p):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True)
    if not r.stdout: raise SystemExit(f"ffmpeg cannot read {p}: {r.stderr.decode(errors='replace')[:200]}")
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2)
def facts(p):
    x = load(p); m = x.mean(1); w = SR//100; m = np.pad(m, (0, max(0, 3*w - len(m)))); n = len(m)//w; e = np.sqrt((m[:n*w].reshape(n, w)**2).mean(1)) + 1e-9; db = 20*np.log10(e/e.max())
    f = np.fft.rfftfreq(8192, 1/SR); S = sum(np.abs(np.fft.rfft(m[i:i+2048]*np.hanning(len(m[i:i+2048])), 8192))**2 for i in range(0, max(1, len(m) - 2048), 1024)); hear = (f > 40) & (f < 16000)
    hits, low = 0, True
    for v in db:
        if low and v > -8: hits += 1; low = False
        elif v < -16: low = True
    P = np.abs(np.fft.rfft(m*np.hanning(len(m)), max(len(m), SR*4))); g = np.fft.rfftfreq(max(len(m), SR*4), 1/SR); P = P*((g > 60) & (g < 5000)); top = P.max(); tones = []
    for _ in range(4):
        k = int(P.argmax())
        if P[k] < .25*top: break
        near = (g > g[k]*.965) & (g < g[k]*1.035); q = 12*np.log2(g[k]/440) + 69; sharp = (P[(g > g[k]*.994) & (g < g[k]*1.006)]**2).sum() > .8*(P[near]**2).sum(); P = np.where(near, 0, P)
        if sharp: tones.append(f"{NOTES[int(round(q)) % 12]}{int(round(q))//12 - 1}{100*(q - round(q)):+.0f}c")
    loud = np.sqrt(np.convolve(e**2, np.ones(10)/10).max())
    return dict(length=round(len(x)/SR, 2), onset=round(int(np.argmax(db > -20))*.01, 2), peak=round(int(e.argmax())*.01, 2), end=round(int(np.nonzero(db > -20)[0][-1])*.01, 2), hits=hits,
        centre=int((S*f)[hear].sum()/S[hear].sum()), below150=round(float(S[(f > 20) & (f < 150)].sum()/S.sum()), 2), above6k=round(float(S[f > 6000].sum()/S.sum()), 2), loud=round(float(20*np.log10(loud)), 1), top=round(float(20*np.log10(np.abs(x).max() + 1e-9)), 1), tones=" ".join(tones))
def sheet(out, files):
    from PIL import Image, ImageDraw, ImageFont
    import tempfile
    W, H, cols = 300, 170, 8; im = Image.new("RGB", (min(cols, len(files))*W, -(-len(files)//cols)*(H + 36)), "#181818"); d = ImageDraw.Draw(im); F = ImageFont.load_default()
    with tempfile.TemporaryDirectory() as t:
        for k, p in enumerate(files):
            q = os.path.join(t, "s.png"); subprocess.run(["ffmpeg", "-v", "error", "-y", "-t", "2", "-i", p, "-lavfi", f"aformat=channel_layouts=mono,apad=whole_dur=2,showspectrumpic=s={W-4}x{H}:legend=0:scale=log:fscale=log:start=50:stop=16000:drange=70", q], check=True)
            x, y = (k % cols)*W, (k//cols)*(H + 36); im.paste(Image.open(q).convert("RGB").resize((W - 4, H)), (x, y + 34)); m = facts(p)
            d.text((x + 3, y + 3), os.path.basename(p)[:46], fill="white", font=F); d.text((x + 3, y + 17), f"peak {m['peak']}s end {m['end']}s centre {m['centre']}Hz {m['tones']}"[:48], fill="#ffcf7d", font=F)
    im.save(out); print(out, im.size)
def film(path, project=None, png=None):
    x = load(path); m = x.mean(1); w = SR//100; n = len(m)//w; e = (m[:n*w].reshape(n, w)**2).mean(1) + 1e-12; env = np.convolve(e, np.ones(10)/10, "same"); db = lambda a: 10*np.log10(a + 1e-12); ev = []
    if project:
        P = json.load(open(project, encoding="utf8")); A = {a["id"]: a for a in (P["assets"] if isinstance(P["assets"], list) else P["assets"].values())}; fps = P.get("fps") or 60
        for t in P["tracks"]:
            for c in t["clips"]:
                a = A.get(c.get("asset_id", c.get("asset"))) or {}
                if str(a.get("path", "")).lower().endswith((".wav", ".mp3", ".ogg", ".flac", ".m4a", ".aac")): ev.append((c["start"], c["duration"], c["volume"], c.get("speed", 1), os.path.basename(a["path"].replace("\\", "/")).rsplit(".", 1)[0]))
        ev.sort(); print(f"{len(ev)} sounds, {len(ev)/(len(m)/SR):.2f} a second")
        for s, d, v, sp, nm in ev:
            i, j = int(s*100), min(n, int((s + d)*100) + 1); k = i + int(e[i:j].argmax()) if j > i else i
            print(f"  {s:6.2f}-{s+d:6.2f}  loudest at {k*.01:6.2f} s (frame {k*.01*fps:6.1f})  {db(env[max(0, i-5):j+5].max()):6.1f} dBFS  volume {v:5.2f} x{sp:<5} {nm}")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, encoding="utf8", errors="replace").stderr
    print(" ".join(l.strip() for l in r[r.rindex("Summary"):].splitlines() if "I:" in l or "Peak:" in l), f"| below -60 dBFS: {100*(env < 1e-6).mean():.0f} % of the film")
    a = np.abs(x).max(1); b = a[:len(a)//2400*2400].reshape(-1, 2400).max(1); print("sharpest peaks:", ", ".join(f"{i*.05:.2f} s {20*np.log10(b[i] + 1e-9):.1f} dBFS" for i in np.argsort(-b)[:5]))
    if png:
        from PIL import Image, ImageDraw
        W = 2400; im = Image.new("RGB", (W, 540), "#141414"); d = ImageDraw.Draw(im); X = lambda t: int(t/(n*.01)*W); d.line([(X(i*.01), 20 + int(min(65, -v)*3)) for i, v in enumerate(db(env))], fill="#ffcf7d")
        for g in range(-60, -5, 10): d.line((0, 20 - 3*g, W, 20 - 3*g), fill="#333"); d.text((2, 8 - 3*g), str(g), fill="#777")
        for t in range(int(n*.01) + 1): d.text((X(t), 4), str(t), fill="#aaa")
        for k, (s, _, _, _, nm) in enumerate(ev): d.line((X(s), 230, X(s), 240 + (k % 19)*15), fill="#555"); d.text((X(s) + 2, 234 + (k % 19)*15), nm[:22], fill="#99ccff")
        im.save(png); print(png)
def main():
    a = sys.argv[1:]; opt = {}
    while any(v.startswith("--") for v in a):
        i = next(i for i, v in enumerate(a) if v.startswith("--"))
        if i + 1 >= len(a): sys.exit(f"{a[i]} needs a value")
        opt[a[i][2:]] = a[i + 1]; del a[i:i + 2]
    if not a: sys.exit(__doc__)
    if a[0] == "check":
        gone = 0
        for e in library():
            p = place(e); ok = os.path.isfile(p); gone += not ok
            print(("ok       " if ok and same(e, p) else "CHANGED  " if ok else "MISSING  ") + f"{e['id']:>6} {','.join(e['roles']):<22} {e['title']}" + ("" if ok else "\n           run: soundlib.py fetch" if "url" in e else f"\n           page {e['page']}\n           save as {p}"))
        print(f"{gone} missing: fetch gets the CC0 ones, the others one by one with the download button of the page" if gone else "all there"); sys.exit(1 if gone else 0)
    if a[0] == "fetch": sys.exit(1 if fetch() else 0)
    if a[0] == "measure" and len(a) > 1:
        for p in a[1:]: print(os.path.basename(p), "  ".join(f"{k} {v}" for k, v in facts(p).items()))
    elif a[0] == "sheet" and len(a) > 2: sheet(a[1], a[2:])
    elif a[0] == "film" and len(a) > 1: film(a[1], a[2] if len(a) > 2 else None, opt.get("png"))
    elif a[0] == "add" and len(a) == 3 and all(k in opt for k in ("title", "page", "license")):
        src = opt.get("source") or re.sub(r"^www\.", "", opt["page"].split("/")[2]).split(".")[0]; n = opt.get("id") or re.sub(r"[^a-z0-9]+", "-", opt["title"].lower()).strip("-"); m = facts(a[1]); L = library()
        if any(e["id"] == n for e in L): sys.exit(f"{n} is in the library")
        f = (n if not opt.get("id") else n + "-" + re.sub(r"[^a-z0-9]+", "-", opt["title"].lower()).strip("-")) + ".wav"; p = os.path.join(folder(), "local", src, f)
        if os.path.exists(p): sys.exit(f"{p} exists")
        store(a[1], p); roles = a[2].split(","); more = dict(url=opt["url"], url_sha256=hashlib.sha256(open(a[1], "rb").read()).hexdigest()) if "url" in opt else {}
        for e in L: e["roles"] = [r for r in e["roles"] if r not in roles]                    # a role points at one sound: the newest
        L.append(dict(id=n, roles=roles, title=opt["title"], source=src, page=opt["page"], license=opt["license"], file=f, sha256=hashlib.sha256(open(p, "rb").read()).hexdigest(), **more, **{k: m[k] for k in ("length", "onset", "peak", "end", "centre", "loud", "tones")}))
        json.dump(L, open(LIB, "w", encoding="utf8", newline="\n"), ensure_ascii=False, indent=1); print("added", p)
    else: sys.exit(__doc__)
if __name__ == "__main__": main()
