"""Frame-level motion and look checks for reference videos and AstraCut exports (ffmpeg + numpy + Pillow).
Used by the astracut-saas-motion skill: measure a reference, then measure your own export the same way.

python -X utf8 motioncheck.py info VIDEO
python -X utf8 motioncheck.py scenes VIDEO [--start S] [--end S] [--thresh 0.25]      -> cut list (sec, frame, score)
python -X utf8 motioncheck.py sheet VIDEO START END OUT.png [--fps 2] [--cols 6] [--w 320]  -> contact sheet w/ timestamps
python -X utf8 motioncheck.py frames VIDEO START END OUTDIR [--fps native|N] [--w 960]     -> numbered PNGs (t in name)
python -X utf8 motioncheck.py motion VIDEO START END [--step 1]                              -> per-frame mean abs diff (activity curve)
python -X utf8 motioncheck.py track VIDEO START END x0 y0 x1 y1 [--mode bright|dark|color --rgb R,G,B --tol 60]
        -> per-frame bbox/centroid of matching pixels inside ROI (ROI in 0..1 fractions); prints CSV + bezier fit
python -X utf8 motioncheck.py srt SRTFILE START END                                          -> transcript slice
python -X utf8 motioncheck.py holds VIDEO [--start S] [--end E] [--still 0.6] [--min 6]      -> still segments (holds) and moving segments, in frames
python -X utf8 motioncheck.py camera VIDEO [--start S] [--end E] [--gate teaser|single-shot] [--set K=V ...]
        [--endcard-from S | --no-endcard] [--json] [--tsv OUT.tsv] [--workers N] [--no-roi]
        -> camera-motion metrics; a camera that never rests warns
python -X utf8 motioncheck.py look VIDEO [--start S] [--end E] [--gate teaser|single-shot] [--set K=V ...] [--acts]
        [--endcard-from S] [--step 0.5] [--cap T:x0,y0,x1,y1 ...] [--sheet OUT.png] [--json] -> look metrics; upper bounds warn
python -X utf8 motioncheck.py bar VIDEO [--plan PLAN.json] [--reads NAME.reads.json] [--acts] [--quiet] [--fast] [--full] [--ref] [--json OUT.json]
        -> film-level checks of the senior bar V2-V11, V1 with --full (exit 1 on FAIL)
python -X utf8 motioncheck.py review VIDEO OUTDIR [--plan PLAN.json]   -> kit for a blind review: posters, cut sheets, lists, rubric

How to use the checks
=====================
On every export, before anyone reviews it:
    python -X utf8 motioncheck.py bar OUT.mp4 --plan PLAN.json     # faults and habits (V2-V11); --fast leaves out the camera (V8, V10)
    python -X utf8 motioncheck.py review OUT.mp4 OUTDIR            # then a person or another agent fills in OUTDIR/rubric.md
camera, look and split are for a closer look at a number. Exit code 1 = FAIL. --json prints or writes the metrics.
What a number can say: too much, broken, or always the same. It cannot say that a film is good, and "more" is never the
cure: the lower bounds the older gates had failed 14 of 15 (split) and 5 of 5 (look) professional films. They are printed
as "info" (level "report") with their old threshold, to compare a film with a reference.
--set K=V changes a threshold (--set clear_max=0.8), --set K=off drops a line, --set K=report|warn|fail changes its level.
Reference numbers are measured [M] on reference showcase segments (camera: per-clip medians of 18 SaaS/UI clips; the
older pooled 134 shots are kept as CAM_REF_POOLED; look: 408 graphic frames).

BAR (V1-V11, film level)
  V1 calm shots: share of the film in shots with concurrency < .9 (from split); < .25 is a full film. --full   INFO
  V2 dark/light changes of the median luma (< 85 / > 150, per 0.25 s): > 2 per 15 s; off with --acts        WARN
  V2h hue families (chroma >= .25, >= 3 % of the pixels, >= 20 % of the frames): > 2                        INFO
  V3 metronome: spread (CV) of the gaps between energy peaks < .35, films >= 12 s, first 40 s only          WARN
  V4 last picture that is not empty rests < 1.0 s (< 0.6 s when 1 s of empty frames follows). Moving grain or
     dither in a glow counts as motion here                                                                  WARN
  V5 hard cuts with the motion on both sides, dark/light cuts. A flood of light or colour that crosses the screen
     in 3-8 frames is listed as a flood, not as a cut (V2 reads brightness only and may miss it)             INFO
  V6 holds >= 0.5 s                                                                                         INFO
  V7a empty frames inside the film: > 0.3 s WARN, > 0.5 s FAIL.  V7b repeated frame inside motion (own 50-60 fps
     exports) FAIL.  V7c more than 3 flashes in a second (opposite changes >= .10 relative luminance over a third
     x a third of the screen) FAIL.  --ref: a reference film, V7b is off and faults warn.
  V8 constant pan (>= 10 %W/s, spread <= 12 %, runs >= 0.5 s) >= 3 s in all, or > 5 s above 15 %W/s without a rest  WARN
  V9 a straight strip along a frame edge, up to 1 % wide, that comes and goes within 0.25 s: the side of a panel, phone or
     layer that has already left slips back. 0 of 9 professional films [M]                                   WARN
  V10 the way of the picture: %W in 10 s (corner speed x time; 17 professional films: 73-1012, middle 282) and the
     pictures it stops on (12 %W or more apart). < 90 %W, off with --quiet or "energy_profile": "quiet"          WARN
  V11 lines to be read (--reads NAME.reads.json, written by film.py): in the box of each line the picture is whole, nothing
     crosses it and it moves <= 1 px/f, long enough: 12f (0.2 s) a word, at least 30f, a number 45f, the closing line 84f;
     lines that stand up together add up, two labels = one word. Box outside the frame or never at rest FAIL, too short                      WARN
  V8 and V10 measure the camera (about 3 s per second of film at 60 fps); --fast leaves them out.
  Professional films that are flagged [M]: V1 2 of 17, V2 3 of 27, V7a 1 of 19 (0.75 s), V7c 2 of 23, V8 0 of 10.

CAMERA (port of gap/cam gm.py + shots.py + analyze.py; no manual shot labels)
  Per decoded frame pair (every frame, luma 320 px wide): similarity transform (zoom, roll, pan) + gain/bias.
  Coarse phase correlation over 11 scales 0.80-1.25, then robust Lucas-Kanade on a 3-level pyramid.
  Rates are smoothed over 0.2 s inside a shot: zoom %/s (log), pan %W/s, roll deg/s.
  corner = speed of the fastest frame corner in %W/s (zoom + pan + roll in one number).
  CLEAR  = zoom >= 4.5 %/s or pan >= 3 %W/s or roll >= 3 deg/s.  LOCKED = zoom < 0.5, pan < 0.3, roll < 0.3.
  move = >= 3 consecutive CLEAR pairs.  hold = >= 0.7 s without CLEAR inside one shot.
  cuts = NCC / histogram / residual rules + whip exemption + jump cut + flash merge; cut frames are not measured.
  border/centre = per move, border-ROI path / centre-ROI path: ~1 rigid, 0.15-0.85 layered (depth),
  < 0.15 only a foreground layer moves (bg locked). Needs texture in both ROIs, else "untextured".
  TEMPO (camlib.tempo_metrics, shared with plan.py check C-17). bands = time shares of the corner speed
  <4.5 (still) / 4.5-15 (creep) / 15-30 / 30-60 / 60-120 / >=120 %W/s. creep run = continuous 4.5-15 %W/s inside a
  shot; >= 1 s is a drift plateau. pulse (camera accent) = local max of the per-shot corner trace >= 10 %W/s with
  prominence >= max(0.4 x peak, 5) (a cut is a 0 base). same-height share = pulses within x1.3 of the median pulse
  peak; one-tempo index = same-height share x CLEAR share of frames >= 0.4 s from both cuts (needs >= 4 pulses).
  accent shapes: snap (>= 100 %W/s, FWHM <= 0.5 s), glide (FWHM >= 0.6 s), decay-entry, accel-exit, travel.
  levels (--gate teaser, default)        threshold  level   reference per clip [M]
    clear_max         CLEAR share          <= 0.88   WARN    max 0.82
    one_tempo_max     one-tempo index      <= 0.45   WARN    median 0.10, max 0.33
    creep_run_max     time in creep runs   <= 0.15   WARN    16 clips 0, max 0.12
                      >= 1 s
    holds_min         time in holds        >= 0.10   WARN    only one clip (0.00) below
    clear_min 0.28, locked_max 0.55, corner_med_min 2.5, corner_p90_min 25, holds_max 0.70, shot_moving_min 0.30,
    shot_moving_each 0.10, midshot_clear_min 0.10, pulse_spread_min 1.5, move_dur_med_max 1.10 s: report. A locked
    camera is a choice; long moves (55-80f) are the present default.
  ACCENT ENVELOPES (camlib.envelope_accents / envelope_rows, plan.py check C-18; report only + WARN lines, no gate):
  raw per-pair corner speed (3-pair median, no 0.2 s mean), per shot; accent = prominent peak; attack / decay =
  frames from 10 % of the peak to the peak / back to 10 %; asymmetry attack / (attack + decay): < 0.30
  front-loaded, 0.30-0.70 symmetric, > 0.70 back-loaded. Short accents (< 0.6 s) are listed, and each move line
  shows "raw <family> attack/decay f" (the smoothed label calls a 4/13 f snap "ease-in-out"). WARN: the two
  highest mid-shot accents >= 30 %W/s are both front- or both back-loaded; >= 70 % of >= 4 accents above 30 %W/s
  are front-loaded. Calibrated [M] on the 18 calibrate clips: 1 of 18 warns (SM_Z11_f, front-loaded share); r9
  warns twice (S3 push 4/13 f and S4 punch 2/7 f, both front-loaded; 6 of 8 front-loaded). A symmetric pair is not
  warned on a render (3 references pair two symmetric 5-17 f whip flicks); plan.py also needs the same ease name.
  End card: by default the last shot is the end card when there are >= 2 shots. --endcard-from S marks every shot
  that starts at or after S; --no-endcard exempts nothing. --gate single-shot: no end card, the whole clip is one shot.
  The tempo metrics cover every shot, end card included (as calibrated).
  border/centre uses every 2nd pair of moves >= 8 pairs; --no-roi skips it (report only, no gate).
  Limits [M, gap/cam section 2]: rigid 2D moves read within -9..+1 %; content animation that covers most of the
  frame (logo scale-up, full-frame card slides, morphs) counts as camera motion; a move on a layer over a static
  background is under-read globally (centre ROI recovers it).

LOOK (port of gap/look runall.py, fillseg.py, blurtest.py, dark.py, compo.py, fgbg.py, textsize.py)
  Samples every --step s (default 0.5, phase step/2), box-scaled to 360 px high. Per sample:
  Y (Rec.709) p50/p95/p99 and std; colourfulness (Hasler-Suesstrunk); fill = share of 8x8 blocks with crisp or soft
  edges after close + hole fill; bleed = share of frame-border blocks that are content; soft = share of 16x16 blocks
  with luma range > 30 but mean |Laplacian| < 0.05 x range (DOF, defocus, motion blur, glow streaks);
  separation = |content mean - background mean|; struct = share of 16x16 blocks with range > 30 (density proxy);
  glow = share of bright, saturated, smooth 16x16 blocks. light sample = Ymean > 128; flip = light<->dark change.
  frozen run = frames (full rate, 160x90 luma) whose pixels stay within 3 levels of the run's first frame for
  >= 99.9 % of pixels: grain and codec noise stay frozen, any real move or a moving cursor breaks the run.
  levels                                      threshold   level   reference [M]
    flips_max      dark<->light changes / 15 s   <= 2        WARN    professional films 0-1.7, off with --acts
    hues_max       hue families over the film    <= 2        WARN    off with --acts
    dark_p95_min 140, ystd_min 40, bleed_share_min 0.30, soft_share_min 0.15, colourful_share_min 0.20, fill_share_min 0.30,
    sep_min 30, struct_min 0.10, frozen_max_s 1.5, endcard_frozen_max_s 1.5: report (reference 153, 48.8, 0.46, 0.25, 0.32,
    0.32, 47.3, 0.223). A quiet picture and a still end card are allowed.
  End card: the chain of back-to-back frozen runs that reaches the last frame (a layer that ends early splits the
  hold but it is still the end card), or any run that starts after --endcard-from S.
  --cap T:x0,y0,x1,y1 (box in frame fractions, repeatable): cap height of the text in the box at time T in % of H
  (Otsu threshold, ink = minority class, first ink row to the baseline). Guide: the message >= 3.5 % H, a headline
  as large as its job asks (reference median 14.3), UI text in close-ups 4-8 % H. Report only; draw a tight box around one line.
  Not measured: imagery (photos, thumbnails, 3D; ref 54 % [V]) and tilted planes (ref 28 % [V]). Look at --sheet.

SPLIT (port of gap2/split split.py + coverage.py; are objects animated in separate pieces, or glued together?)
python -X utf8 motioncheck.py split VIDEO [--start S] [--end E] [--plan PLAN.json] [--gate teaser|single-shot]
        [--montage] [--set K=V ...] [--json OUT.json | --json -] [--workers N]      -> split metrics (a report)
  Per frame pair (320x180 grey): camera similarity fit (global + border ROI, identity as a candidate), composed over
  round(fps/30) frames, per-cell residual (10 px cells) after the camera warp with camera-proportional slack and
  one LK step, noise-scaled thresholds + texture floor, hysteresis components tracked as labels, propagation test
  (a sliding patch is one event), same-wave merge; events kept when >= 0.1 s or >= 8 cells. Duplicate frames
  (mad < 0.3) carry the previous live set for <= 0.05 s; whips (> 6 %W per 1/30 s) are masked.
  Shots: the plan's shots (--plan; video frame = (shot start - --start) x fps) or the cut detector of "camera".
  onsets/s      kept events started per second of valid in-shot time (split pieces start often)
  concurrency   live kept events per frame: mean, share >= 1, share >= 3 (pieces in parallel lanes)
  pps10         pooled onsets/s / (10 x content share): onsets per second per 10 % of the frame holding content
  activity      share of content cells inside a live event per frame; content = cells with gradient > 3 in >= 30 %
  dead          share of valid frames with no live event; dead run = valid in-shot frames with none (invalid frames
                are skipped, a shot change ends it); G6 = time inside dead runs > 0.5 s
  montage numbers                          threshold   reference median [M]   demo v2 [M]
    G1 share >= 3 live      >= 0.10  core     0.32                   0.085
    G2 concurrency, mean    >= 1.0   core     1.92                   0.73
    G3 onsets/s             >= 4.5   core     6.63                   3.68
    G4 pps10 (pooled)       >= 1.2   core     2.23                   0.79
    G5 activity             >= 0.03  core     0.064                  0.022
    G6 dead-run share       <= 0.25  FAIL     0.13                   0.36
    G7 dead share           <= 0.55  WARN     0.34                   0.61
    longest dead run, s     <= 1.3   FAIL     0.83                   2.37
  These numbers judge a declared montage only (--montage, or shots with "kind": "montage" in --plan): PASS = core >= 4 of
  G1-G5 (--set core_min=N) AND G6 AND longest dead run. Every other film gets VERDICT: REPORT; 14 of 15 professional films
  are below these thresholds [M]. --plan also prints the planned numbers (splitproxy.py) per shot.
  per-shot list (SPLIT_SHOT): a shot >= 2 s is "quiet" with a still run > 0.6 s away from its cuts or a mean concurrency
  < 0.9. That is information, not a fault. The quiet-shot share (V1) is printed at the end.
  Cost: a 13 s 1080p60 clip takes ~40 s (decode + pair fits on N workers, then one analysis pass).
  Limits: a counter / typing area that changes every frame is one long event (live, one onset); full-frame wipes
  read as camera; content share comes from gradients, so flat colour blocks are not content.
"""
import sys, os, json, subprocess, re, math, argparse
import numpy as np
from PIL import Image, ImageDraw, ImageFont

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import camlib   # noqa: E402  camera tempo metrics shared with plan.py check C-17 (numpy only)

def ffprobe(v):
    out = subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries",
        "stream=width,height,r_frame_rate,avg_frame_rate,nb_frames,duration:format=duration","-of","json",v],
        capture_output=True, text=True).stdout
    d = json.loads(out); s = d["streams"][0]
    num, den = s["r_frame_rate"].split("/"); fps = float(num)/float(den)
    dur = float(s.get("duration") or d["format"]["duration"])
    return {"width": s["width"], "height": s["height"], "fps": fps, "duration": dur}

def read_frames(v, start, end, fps=None, width=None):
    """yield (t, ndarray RGB) for frames in [start,end)."""
    info = ffprobe(v); fps = fps or info["fps"]
    w = width or info["width"]; h = int(round(info["height"] * w / info["width"]))
    vf = f"fps={fps},scale={w}:{h}"
    cmd = ["ffmpeg","-v","error","-ss",f"{start:.3f}","-to",f"{end:.3f}","-i",v,"-vf",vf,"-f","rawvideo","-pix_fmt","rgb24","-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = w*h*3; i = 0
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n: break
        yield start + i/fps, np.frombuffer(buf, np.uint8).reshape(h, w, 3)
        i += 1
    p.wait()

def cmd_info(a):
    print(json.dumps(ffprobe(a.video)))

def cmd_scenes(a):
    info = ffprobe(a.video); end = a.end or info["duration"]
    vf = f"select='gt(scene,{a.thresh})',showinfo"
    cmd = ["ffmpeg","-v","info","-ss",str(a.start),"-to",str(end),"-i",a.video,"-vf",vf,"-f","null","-"]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    print("sec\tframe\tscore")
    for m in re.finditer(r"pts_time:([\d.]+).*?scene_score=([\d.]+)|pts_time:([\d.]+)", r.stderr):
        t = m.group(1) or m.group(3)
        if not t: continue
        tt = float(t) + a.start
        sc = m.group(2) or ""
        print(f"{tt:.3f}\t{int(round(tt*info['fps']))}\t{sc}")

def cmd_sheet(a):
    frames = list(read_frames(a.video, a.start, a.end, a.fps, a.w))
    if not frames: print("no frames"); return
    h, w = frames[0][1].shape[:2]; cols = a.cols; rows = math.ceil(len(frames)/cols)
    sheet = Image.new("RGB", (cols*w, rows*(h+18)), "black"); d = ImageDraw.Draw(sheet)
    for i,(t,f) in enumerate(frames):
        x = (i%cols)*w; y = (i//cols)*(h+18)
        sheet.paste(Image.fromarray(f), (x, y+18)); d.text((x+4, y+2), f"{t:7.3f}s  #{i}", fill="yellow")
    sheet.save(a.out); print(a.out, len(frames), "frames", f"{w}x{h}")

def cmd_frames(a):
    os.makedirs(a.outdir, exist_ok=True)
    fps = None if a.fps == "native" else float(a.fps); n = 0
    for t,f in read_frames(a.video, a.start, a.end, fps, a.w):
        Image.fromarray(f).save(os.path.join(a.outdir, f"f{n:04d}_{t:08.3f}.png")); n += 1
    print(a.outdir, n, "frames")

def cmd_motion(a):
    prev = None; print("t\tmeanabsdiff")
    for t,f in read_frames(a.video, a.start, a.end, None, 320):
        g = f.astype(np.int16).mean(axis=2)
        if prev is not None: print(f"{t:.3f}\t{np.abs(g-prev).mean():.2f}")
        prev = g

def fit_bezier(prog):
    """prog: array of progress 0..1 sampled uniformly in time. returns best (x1,y1,x2,y2) by coarse grid."""
    n = len(prog); xs = np.linspace(0,1,n)
    def bez(t,a,b): return 3*(1-t)**2*t*a + 3*(1-t)*t**2*b + t**3
    best=None
    grid = np.linspace(0,1,11)
    for x1 in grid:
        for x2 in grid:
            for y1 in np.linspace(0,1.3,14):
                for y2 in np.linspace(0,1.3,14):
                    ts = np.linspace(0,1,101); bx = bez(ts,x1,x2); by = bez(ts,y1,y2)
                    yfit = np.interp(xs, bx, by); err = np.mean((yfit-prog)**2)
                    if best is None or err < best[0]: best=(err,x1,y1,x2,y2)
    return best

def cmd_track(a):
    info = ffprobe(a.video); W,H = info["width"], info["height"]
    rows=[]
    rgb = np.array([int(v) for v in a.rgb.split(",")]) if a.rgb else None
    for t,f in read_frames(a.video, a.start, a.end, None, None):
        x0,x1 = int(a.x0*W), int(a.x1*W); y0,y1 = int(a.y0*H), int(a.y1*H)
        roi = f[y0:y1, x0:x1].astype(np.int16)
        if a.mode == "bright": m = roi.mean(axis=2) > a.tol
        elif a.mode == "dark": m = roi.mean(axis=2) < a.tol
        else: m = np.abs(roi - rgb).sum(axis=2) < a.tol
        ys,xs = np.nonzero(m)
        if len(xs) < 5: rows.append((t,None)); continue
        rows.append((t,(xs.min()+x0, ys.min()+y0, xs.max()+x0, ys.max()+y0, xs.mean()+x0, ys.mean()+y0, len(xs))))
    print("t\tbx0\tby0\tbx1\tby1\tcx\tcy\tarea")
    for t,r in rows:
        print(f"{t:.3f}\t" + ("\t".join(f"{v:.1f}" for v in r) if r else "-"))
    good=[r for _,r in rows if r]
    if len(good) >= 6:
        cx = np.array([r[4] for r in good]); cy = np.array([r[5] for r in good]); ar = np.array([r[6] for r in good])
        for name,arr in (("cx",cx),("cy",cy),("area",ar)):
            if abs(arr[-1]-arr[0]) < 1e-6: continue
            prog = (arr-arr[0])/(arr[-1]-arr[0])
            e,x1,y1,x2,y2 = fit_bezier(prog)
            print(f"bezier[{name}] ~ [{x1:.2f},{y1:.2f},{x2:.2f},{y2:.2f}] rmse={math.sqrt(e):.3f}  frames={len(good)} ({len(good)/info['fps']:.3f}s)")

def cmd_holds(a):
    """Split the clip into HOLD (mean abs diff < --still) and MOVE segments; print them with frame counts."""
    info = ffprobe(a.video); fps = info["fps"]; end = a.end or info["duration"]
    prev = None; rows = []
    for t, f in read_frames(a.video, a.start, end, None, 320):
        g = f.astype(np.int16).mean(axis=2)
        if prev is not None: rows.append((t, float(np.abs(g - prev).mean())))
        prev = g
    if not rows: print("no frames"); return
    segs = []; cur = None
    for t, d in rows:
        kind = "HOLD" if d < a.still else "MOVE"
        if cur and cur[0] == kind: cur[2] = t; cur[3] = max(cur[3], d)
        else:
            if cur: segs.append(cur)
            cur = [kind, t, t, d]
    segs.append(cur)
    print(f"fps={fps:.3f}  still<{a.still}  (frames counted at source fps)")
    print("kind\tstart_s\tend_s\tframes\tpeak_diff")
    for k, s0, s1, pk in segs:
        n = int(round((s1 - s0) * fps)) + 1
        if k == "HOLD" and n < a.min: k = "hold"
        print(f"{k}\t{s0:.3f}\t{s1:.3f}\t{n}\t{pk:.2f}")

def cmd_srt(a):
    txt = open(a.srt, encoding="utf-8", errors="replace").read()
    def ts(s):
        h,m,rest = s.split(":"); sec,ms = rest.split(",")
        return int(h)*3600+int(m)*60+int(sec)+int(ms)/1000
    last=None
    for block in re.split(r"\n\s*\n", txt):
        m = re.search(r"(\d\d:\d\d:\d\d,\d\d\d) --> (\d\d:\d\d:\d\d,\d\d\d)", block)
        if not m: continue
        s = ts(m.group(1))
        if s < a.start or s > a.end: continue
        lines = [l.strip() for l in block.splitlines()[2:] if l.strip() and "-->" not in l]
        line = " ".join(lines)
        line = re.sub(r"<[^>]+>", "", line)
        if line and line != last: print(f"[{s:7.1f}] {line}"); last=line


# =====================================================================================================
# Global camera-motion estimator (port of gap/cam/gm.py; numerics unchanged).
# Per frame pair (prev -> cur): cur(W(x)) ~= g * prev(x) + o, W(x) = [[a,-b],[b,a]] x + t (x centred, px).
# s = hypot(a,b) (>1 = push-in), roll = atan2(b,a) deg (+ = clockwise on screen), t = motion of the frame
# centre in px (+ = content moves right/down).
# =====================================================================================================
_K5 = np.array([1, 4, 6, 4, 1], np.float32) / 16
_GRID = {}
_HANN = {}
_SCALES = np.exp(np.linspace(np.log(0.8), np.log(1.25), 11))


def _blur(img):
    p = np.pad(img, 2, mode='edge')
    h = sum(_K5[i] * p[:, i:i + img.shape[1]] for i in range(5))
    return sum(_K5[i] * h[i:i + img.shape[0], :] for i in range(5)).astype(np.float32)


def _down(img):
    h, w = img.shape
    h2, w2 = h // 2, w // 2
    return img[:h2 * 2, :w2 * 2].reshape(h2, 2, w2, 2).mean(axis=(1, 3)).astype(np.float32)


def _pyramid(img, n=3):
    # level 0 is prefiltered too: removes a ~20 % bilinear bias on sub-pixel steps of sharp UI edges
    L = [_blur(img.astype(np.float32))]
    for _ in range(n - 1):
        L.append(_down(_blur(L[-1])))
    return L


def _sample(img, X, Y):
    h, w = img.shape
    x0 = np.floor(X).astype(np.int32); y0 = np.floor(Y).astype(np.int32)
    fx = (X - x0).astype(np.float32); fy = (Y - y0).astype(np.float32)
    valid = (x0 >= 0) & (y0 >= 0) & (x0 < w - 1) & (y0 < h - 1)
    x0 = np.clip(x0, 0, w - 2); y0 = np.clip(y0, 0, h - 2)
    a = img[y0, x0]; b = img[y0, x0 + 1]; c = img[y0 + 1, x0]; d = img[y0 + 1, x0 + 1]
    return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy, valid


def _grid(h, w):
    if (h, w) not in _GRID:
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        _GRID[(h, w)] = (x - (w - 1) / 2, y - (h - 1) / 2)
    return _GRID[(h, w)]


def _hann(h, w):
    if (h, w) not in _HANN:
        _HANN[(h, w)] = np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)
    return _HANN[(h, w)]


def _phasecorr(a, b):
    """shift d (px) such that a(x) ~= b(x - d); returns dx, dy, peak (sub-pixel by parabola)."""
    h, w = a.shape
    win = _hann(h, w)
    A = np.fft.rfft2((a - a.mean()) * win); B = np.fft.rfft2((b - b.mean()) * win)
    R = A * np.conj(B); R /= np.abs(R) + 1e-6
    r = np.fft.irfft2(R, s=(h, w))
    iy, ix = np.unravel_index(np.argmax(r), r.shape)
    pk = float(r[iy, ix])

    def sub(m, c, p):
        d = m - 2 * c + p
        return 0.0 if abs(d) < 1e-9 else 0.5 * (m - p) / d
    ox = sub(r[iy, (ix - 1) % w], r[iy, ix], r[iy, (ix + 1) % w])
    oy = sub(r[(iy - 1) % h, ix], r[iy, ix], r[(iy + 1) % h, ix])
    dx = ix + ox; dy = iy + oy
    if dx > w / 2: dx -= w
    if dy > h / 2: dy -= h
    return dx, dy, pk


def _warp_sim(img, a, b, tx, ty):
    """output(x) = img(Winv(x)), i.e. the content of img moved by W."""
    h, w = img.shape
    X, Y = _grid(h, w)
    det = a * a + b * b
    xs, ys = X - tx, Y - ty
    Xi = (a * xs + b * ys) / det; Yi = (-b * xs + a * ys) / det
    v, ok = _sample(img, Xi + (w - 1) / 2, Yi + (h - 1) / 2)
    v[~ok] = img.mean()
    return v


def _coarse(prev, cur):
    best = None
    for s in _SCALES:
        pw = _warp_sim(prev, s, 0.0, 0.0, 0.0)
        dx, dy, pk = _phasecorr(cur, pw)
        if best is None or pk > best[3]:
            best = (s, dx, dy, pk)
    return best


def _gn(prev, cur, p, mask=None, iters=10, sig_floor=1.0, cauchy=2.385):
    """robust Gauss-Newton; p = [a, b, tx, ty, g, o] at this pyramid level."""
    h, w = prev.shape
    X, Y = _grid(h, w)
    gy, gx = np.gradient(cur)
    pv = prev
    sig = None
    for _ in range(iters):
        a, b, tx, ty, g, o = p
        Wx = a * X - b * Y + tx + (w - 1) / 2
        Wy = b * X + a * Y + ty + (h - 1) / 2
        cw, ok = _sample(cur, Wx, Wy)
        if mask is not None:
            ok &= mask
        if ok.sum() < 0.08 * h * w:
            return p, None
        gxs, _ = _sample(gx, Wx, Wy); gys, _ = _sample(gy, Wx, Wy)
        r = cw - (g * pv + o)
        rv = r[ok]
        sig = max(1.4826 * np.median(np.abs(rv - np.median(rv))), sig_floor)
        wt = 1.0 / (1.0 + (rv / (cauchy * sig)) ** 2)
        x = X[ok]; y = Y[ok]; gxx = gxs[ok]; gyy = gys[ok]
        J = np.stack([gxx * x + gyy * y, -gxx * y + gyy * x, gxx, gyy, -pv[ok], -np.ones_like(x)], 1)
        Jw = J * wt[:, None]
        Hm = J.T @ Jw
        Hm[np.diag_indices(6)] += 1e-9 + 1e-6 * np.diag(Hm)
        dp = -np.linalg.solve(Hm, Jw.T @ rv)
        p = p + dp
        if abs(dp[0]) < 1e-5 and abs(dp[1]) < 1e-5 and abs(dp[2]) < 1e-3 and abs(dp[3]) < 1e-3:
            break
    return p, sig


def _residual_stats(prev, cur, p, mask=None):
    h, w = prev.shape
    X, Y = _grid(h, w)
    a, b, tx, ty, g, o = p
    cw, ok = _sample(cur, a * X - b * Y + tx + (w - 1) / 2, b * X + a * Y + ty + (h - 1) / 2)
    if mask is not None:
        ok &= mask
    if ok.sum() < 50:
        return 0.0, 1.0, 0.0
    u = prev[ok]; v = cw[ok]
    uu = u - u.mean(); vv = v - v.mean()
    ncc = float((uu * vv).sum() / (np.sqrt((uu * uu).sum() * (vv * vv).sum()) + 1e-6))
    r = np.abs(v - (g * u + o))
    return ncc, float((r > 12).mean()), float(ok.mean())


def _ncc_plain(a, b):
    aa = a - a.mean(); bb = b - b.mean()
    return float((aa * bb).sum() / (np.sqrt((aa * aa).sum() * (bb * bb).sum()) + 1e-6))


def gm_estimate(prevP, curP, init=None, masks=None):
    """prevP/curP: pyramids (level 0 = full). Returns a dict in level-0 px (see block comment above)."""
    nl = len(prevP)
    if init is None:
        s, dx, dy, pk = _coarse(prevP[1], curP[1])
        p = np.array([s, 0.0, dx / 2, dy / 2, 1.0, 0.0])
        start = nl - 1
    else:
        p = np.array(init, float); start = nl - 1
        p[2] /= 2 ** start; p[3] /= 2 ** start; p[5] = init[5]
        pk = np.nan
    for L in range(start, -1, -1):
        m = None if masks is None else masks[L]
        p, sig = _gn(prevP[L], curP[L], p, mask=m, iters=(14 if L == start else 8))
        if sig is None:
            break
        if L > 0:
            p[2] *= 2; p[3] *= 2
    ncc, rfrac, cover = _residual_stats(prevP[0], curP[0], p, None if masks is None else masks[0])
    a, b, tx, ty, g, o = p
    return dict(s=float(np.hypot(a, b)), rot=float(np.degrees(np.arctan2(b, a))), tx=float(tx), ty=float(ty),
                g=float(g), o=float(o), ncc=ncc, rfrac=rfrac, cover=cover, pk=float(pk), p=[float(v) for v in p])


def _lhist(img):
    h, _ = np.histogram(img, bins=32, range=(0, 256))
    return h / max(h.sum(), 1)


def read_gray(v, start=0.0, end=None, width=320):
    """every decoded frame in [start, end) as luma float32 [n, H, W] (area-scaled to `width`)."""
    info = ffprobe(v)
    W = int(width); H = max(2, int(round(info["height"] * W / info["width"] / 2)) * 2)
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.4f}"]
    if end is not None:     # input option: stop reading at `end`
        cmd += ["-t", f"{max(end - start, 0.001):.4f}"]
    cmd += ["-i", v, "-vf", f"scale={W}:{H}:flags=area", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    out = subprocess.run(cmd, capture_output=True).stdout
    n = len(out) // (W * H * 3)
    rgb = np.frombuffer(out[:n * W * H * 3], np.uint8).reshape(n, H, W, 3)
    gray = (rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114).astype(np.float32)
    return gray, info


def _pairs_chunk(chunk):
    """global estimate for every consecutive pair of a chunk of frames (worker)."""
    pyr = [_pyramid(g) for g in chunk]
    hs = [_lhist(g) for g in chunk]
    out = []
    for i in range(1, len(chunk)):
        a, b = chunk[i - 1], chunk[i]
        d = gm_estimate(pyr[i - 1], pyr[i])
        d['mad'] = float(np.abs(a - b).mean()); d['hist'] = float(np.abs(hs[i] - hs[i - 1]).sum())
        d['ncc0'] = _ncc_plain(a, b)
        out.append(d)
    return out


def _roi_masks(H, W):
    X, Y = _grid(H, W)
    cen = (np.abs(X) < 0.25 * W) & (np.abs(Y) < 0.25 * H)
    bor = ~((np.abs(X) < 0.32 * W) & (np.abs(Y) < 0.32 * H))

    def pm(m):
        ms = [m]
        for _ in range(2):
            mm = ms[-1]; h2, w2 = mm.shape[0] // 2, mm.shape[1] // 2
            ms.append(mm[:h2 * 2, :w2 * 2].reshape(h2, 2, w2, 2).all(axis=(1, 3)))
        return ms
    return pm(cen), pm(bor)


def _roi_chunk(job):
    """centre / border ROI re-estimates, initialised from the global estimate (worker). job = (frames, [(j, p)])."""
    frames, items = job
    H, W = frames.shape[1:]
    cenP, borP = _roi_masks(H, W)
    cache = {}

    def pyr(j):
        if j not in cache:
            cache[j] = _pyramid(frames[j])
        return cache[j]
    out = []
    for j, p in items:
        r = {}
        for nm, mP in (('c', cenP), ('b', borP)):
            e = gm_estimate(pyr(j - 1), pyr(j), init=np.array(p, float), masks=mP)
            r[nm + 's'] = e['s']; r[nm + 'tx'] = e['tx']; r[nm + 'ty'] = e['ty']; r[nm + 'ncc'] = e['ncc']
        out.append(r)
    return out


def _pmap(fn, jobs, workers):
    if workers <= 1 or len(jobs) <= 1:
        return [fn(j) for j in jobs]
    from concurrent.futures import ProcessPoolExecutor
    # one BLAS/OpenMP thread per worker process (spawned children read these at numpy import); otherwise
    # 8 workers x N BLAS threads oversubscribe the CPU and the pass runs ~2x slower
    saved = {k: os.environ.get(k) for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS')}
    for k in saved:
        os.environ[k] = '1'
    try:
        with ProcessPoolExecutor(max_workers=min(workers, len(jobs))) as ex:
            return list(ex.map(fn, jobs))
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def default_workers():
    return max(1, min(8, (os.cpu_count() or 2) - 1))


# =====================================================================================================
# Camera analysis (port of gap/cam shots.py + analyze.py + aggregate.py + holds.py)
# =====================================================================================================
CAM_CLEAR = dict(zoom=4.5, pan=3.0, rot=3.0)     # = 0.15 %/f, 0.1 %W/f, 0.1 deg/f at 30 fps
CAM_ANY = dict(zoom=1.5, pan=1.0, rot=1.0)
CAM_LOCK = dict(zoom=0.5, pan=0.3, rot=0.3)
_DEG_TO_W = 0.573 * np.pi / 180 * 100            # corner (0.5W, 0.28W) displacement per deg of roll, in %W
_LOG_TO_W = 0.573 * 100                          # corner displacement per unit log-zoom, in %W
HOLD_MIN_S = 0.7

# reference column: per-clip medians of 18 reference SaaS/UI clips (6-19 s, 4 channels; v3/polish/calibrate) [M].
# CAM_REF_POOLED: the earlier gap/cam pooled values (300 s, faster set) that the first gates were tuned to.
CAM_REF = dict(clear_share=0.59, locked_share=0.15, any_share=0.76, corner_med=8.0, corner_p90=50.0, hold_share=0.33,
               shot_moving_median=0.70, moves_per_10s=8.2, move_dur_med=0.59, shot_dur_med=1.71, border_moves_share=1.0,
               midshot_clear=0.50, still_longest_s=2.07, creep_ge1_share=0.0, creep_longest_s=0.48, pulses_per_10s=8.2,
               pulse_peak_q=[33.0, 64.0, 132.0], pulse_spread=3.0, same_height_share=0.25, one_tempo=0.10, snaps=2,
               bands=[0.38, 0.17, 0.14, 0.09, 0.05, 0.02])
CAM_REF_POOLED = dict(clear_share=0.63, locked_share=0.14, any_share=0.77, corner_med=10.9, corner_p90=114.0, hold_share=0.29,
                      shot_moving_median=0.81, moves_per_10s=6.5, move_dur_med=0.63, shot_dur_med=1.77, border_moves_share=0.92)
CAM_DEMO_V1 = dict(clear_share=0.23, locked_share=0.41, any_share=0.44, corner_med=0.76, corner_p90=20.0, hold_share=0.77,
                   shot_moving_median=0.22, moves_per_10s=7.1, move_dur_med=0.28, shot_dur_med=3.11,
                   midshot_clear=0.07, still_longest_s=2.70, creep_ge1_share=0.0, creep_longest_s=0.32, pulses_per_10s=5.5,
                   pulse_peak_q=[68.0, 93.0, 142.0], pulse_spread=2.10, same_height_share=0.14, one_tempo=0.01, snaps=3,
                   bands=[0.78, 0.10, 0.03, 0.05, 0.03, 0.01])
_TG = camlib.TEMPO_GATES
CAM_GATES = {
    # a still camera is a choice: everything that asks for more motion is a report line; a camera that never rests warns
    "teaser": dict(clear_min=(0.28, "report"), locked_max=(0.55, "report"), corner_med_min=(2.5, "report"),
                   holds_max=(0.70, "report"), shot_moving_min=(0.30, "report"), shot_moving_each=(0.10, "report"),
                   corner_p90_min=(25.0, "report"), midshot_clear_min=(0.10, "report"),
                   clear_max=(_TG["clear_max"], "warn"), one_tempo_max=(_TG["one_tempo_max"], "warn"),
                   creep_run_max=(_TG["creep_run_max"], "warn"), pulse_spread_min=(_TG["pulse_spread_min"], "report"),
                   move_dur_med_max=(_TG["move_dur_med_max"], "report"), holds_min=(_TG["holds_min"], "warn")),
}
CAM_GATES["single-shot"] = dict(CAM_GATES["teaser"])
CAM_MIN_SHOT_S = 0.5


def cam_pairs(gray, workers=1, chunk=40):
    """global motion for every consecutive frame pair -> dict of arrays (index k = pair (k, k+1), 'i' = k+1)."""
    n = len(gray)
    if n < 2:
        raise ValueError("need at least 2 frames")
    jobs = [gray[k:min(k + chunk + 1, n)] for k in range(0, n - 1, chunk)]
    res = []
    for r in _pmap(_pairs_chunk, jobs, workers):
        res.extend(r)
    keys = ['s', 'rot', 'tx', 'ty', 'g', 'o', 'ncc', 'rfrac', 'cover', 'mad', 'hist', 'ncc0']
    P = {k: np.array([d[k] for d in res], float) for k in keys}
    P['p'] = np.array([d['p'] for d in res], float)
    P['i'] = np.arange(1, n)
    return P


def cam_breaks(P, W):
    """cut/flash candidates per pair (shots.py rules). Returns (bool array, set of jump-cut pair ids)."""
    n = len(P['s']); jumps = set()
    ncc, hist, rf = P['ncc'], P['hist'], P['rfrac']
    pan = np.hypot(P['tx'], P['ty']) / W * 100
    b = (ncc < 0.3) | ((ncc < 0.8) & (hist > 0.2) & (rf > 0.1)) | ((hist > 0.6) & (rf > 0.3))
    for i in np.where(b & (ncc < 0.3) & (hist < 0.08))[0]:        # whip: blurred frame between fast pans
        if 0 < i < n - 1 and pan[i - 1] > 2 and pan[i + 1] > 2:
            v0 = np.array([P['tx'][i - 1], P['ty'][i - 1]]); v1 = np.array([P['tx'][i + 1], P['ty'][i + 1]])
            if np.dot(v0, v1) > 0.5 * np.linalg.norm(v0) * np.linalg.norm(v1):
                b[i] = False
    z = np.abs(np.log(np.clip(P['s'], 1e-3, None)))
    for i in range(n):                                              # jump cut: one-frame punch with calm neighbours
        if (z[i] > np.log(1.25) or pan[i] > 25) and ncc[i] >= 0.3:
            nb = [j for j in (i - 1, i + 1) if 0 <= j < n]
            if nb and all(z[j] < z[i] / 4 and pan[j] < max(pan[i] / 4, 2) for j in nb):
                b[i] = True; jumps.add(int(P['i'][i]))
    return b, jumps


def cam_flashes(P, b, jumps, gray):
    """1-3 break pairs whose neighbours still register (ncc >= 0.75) are flashes, not cuts."""
    idx = P['i']; n = len(b); runs = []; i = 0
    while i < n:
        if b[i]:
            j = i
            while j + 1 < n and b[j + 1]:
                j += 1
            if j - i <= 2 and not any(int(idx[k]) in jumps for k in range(i, j + 1)):
                runs.append((i, j))
            i = j + 1
        else:
            i += 1
    keep = set()
    for ri, rj in runs:
        a, e = int(idx[ri]), int(idx[rj])
        after = e + 1 if ri == rj else e
        if after >= len(gray) or a - 1 < 0:
            continue
        r = gm_estimate(_pyramid(gray[a - 1]), _pyramid(gray[after]))
        if r['ncc'] >= 0.75:
            keep.update(range(a, e + 1))
    return keep


def cam_shots(P, b, flash, fps, t0):
    n = len(P['s']) + 1
    idx = P['i']
    brk = set(idx[b].tolist()) - flash
    shots = []; trans = []; k = 1; cur = 0
    while k < n:
        if k in brk:
            run = [k]
            while k + 1 in brk:
                k += 1; run.append(k)
            shots.append((cur, run[0] - 1)); trans.append((run[0], run[-1])); cur = run[-1]
        k += 1
    shots.append((cur, n - 1))
    out = [dict(f0=a, f1=e, t0=t0 + a / fps, t1=t0 + (e + 1) / fps, dur=(e - a + 1) / fps) for a, e in shots]
    return out, set(idx[b].tolist())


def _smooth(x, w):
    if w <= 1:
        return x.copy()
    out = np.full_like(x, np.nan)
    h = w // 2
    for i in range(len(x)):
        seg = x[max(0, i - h):i + h + 1]
        if np.isfinite(seg).any():
            out[i] = np.nanmean(seg)
    return out


def _texture(gray):
    H, W = gray.shape[1:]
    X, Y = _grid(H, W)
    cen = (np.abs(X) < 0.25 * W) & (np.abs(Y) < 0.25 * H)
    bor = ~((np.abs(X) < 0.32 * W) & (np.abs(Y) < 0.32 * H))
    out = []
    for g in gray:
        gy, gx = np.gradient(_blur(g))
        m = np.hypot(gx, gy)
        out.append(((m[cen] > 4).mean(), (m[bor] > 4).mean()))
    return np.array(out)


def _classify_run(r):
    zc = abs(r['dlogz']) * _LOG_TO_W; pc = r['pan_net']; rc = abs(r['drot']) * _DEG_TO_W
    comps = {'zoom': zc, 'pan': pc, 'roll': rc}
    dom = max(comps, key=comps.get)
    if dom == 'pan':
        if r['pan_peak'] >= 60 and r['dur'] <= 0.6:
            name = 'whip'
        else:
            name = 'truck/pan' if abs(r['pan_x']) >= abs(r['pan_y']) else 'pedestal/tilt'
        name += ('-L' if r['pan_x'] < 0 else '-R') if abs(r['pan_x']) >= abs(r['pan_y']) else ('-U' if r['pan_y'] < 0 else '-D')
    elif dom == 'zoom':
        name = 'push-in' if r['dlogz'] > 0 else 'pull-out'
    else:
        name = 'roll'
    extra = [k for k in comps if k != dom and comps[k] >= 0.4 * comps[dom] and comps[k] > 1.5]
    if extra:
        name += '+' + '+'.join(extra)
    return name


def _ease_label(pos, touches0, touches1):
    if touches1 and pos > 0.8:
        return 'accelerates into cut'
    if touches0 and pos < 0.2:
        return 'enters at speed, decays'
    if pos < 0.35:
        return 'fast attack / long settle'
    if pos <= 0.65:
        return 'ease-in-out'
    return 'ease-in (accelerating)'


def _wq(x, w, q):
    """weighted quantile (aggregate.py)."""
    if len(x) == 0:
        return float('nan')
    o = np.argsort(x); x = x[o]; w = w[o]; c = np.cumsum(w) / w.sum()
    return float(x[min(np.searchsorted(c, q), len(x) - 1)])


def _corner_disp(P, W, H):
    """per pair: displacement of the fastest frame corner under the fitted similarity, %W per pair (x fps = %W/s)."""
    rot = P['rot']
    a = P['s'] * np.cos(np.radians(rot)); b = P['s'] * np.sin(np.radians(rot))
    cmax = np.zeros(len(P['s']))
    for cx, cy in ((W / 2, H / 2), (-W / 2, H / 2), (W / 2, -H / 2), (-W / 2, -H / 2)):
        dx = (a - 1) * cx - b * cy + P['tx']; dy = b * cx + (a - 1) * cy + P['ty']
        cmax = np.maximum(cmax, np.hypot(dx, dy) / W * 100)
    return cmax


def cam_analyze(P, shots, bad, gray, fps, t0, workers=1, roi=True):
    """per-shot stats, moves, holds and the per-frame table. Returns (shots_out, frames, runs)."""
    H, W = gray.shape[1:]
    n = len(P['s'])
    idx = P['i']
    valid = ~np.isin(idx, list(bad)) & (P['ncc'] >= 0.5)
    zf = np.log(np.clip(P['s'], 1e-3, None)); px = P['tx'] / W * 100; py = P['ty'] / W * 100
    rot = P['rot'].copy()
    cmax = _corner_disp(P, W, H)
    for arr in (zf, px, py, rot, cmax):
        arr[~valid] = np.nan
    tpair = t0 + idx / fps
    w = max(3, int(round(0.2 * fps)))
    out = []; frames = []; runs_all = []
    for k, s in enumerate(shots):
        pr = np.where((idx > s['f0']) & (idx <= s['f1']))[0]
        if len(pr) == 0:
            continue
        zr = _smooth(zf[pr] * fps * 100, w)
        pxr = _smooth(px[pr] * fps, w); pyr = _smooth(py[pr] * fps, w)
        pr_ = np.hypot(pxr, pyr)
        rr = _smooth(rot[pr] * fps, w)
        cr = _smooth(cmax[pr] * fps, w)
        okv = np.isfinite(zr) & np.isfinite(pr_) & np.isfinite(rr)
        with np.errstate(invalid='ignore'):
            clear = okv & ((np.abs(zr) >= CAM_CLEAR['zoom']) | (pr_ >= CAM_CLEAR['pan']) | (np.abs(rr) >= CAM_CLEAR['rot']))
            anym = okv & ((np.abs(zr) >= CAM_ANY['zoom']) | (pr_ >= CAM_ANY['pan']) | (np.abs(rr) >= CAM_ANY['rot']))
            locked = okv & (np.abs(zr) < CAM_LOCK['zoom']) & (pr_ < CAM_LOCK['pan']) & (np.abs(rr) < CAM_LOCK['rot'])
        nv = max(okv.sum(), 1)
        cz = np.concatenate([[0], np.nancumsum(zf[pr])])
        runs = []
        i = 0
        while i < len(pr):
            if clear[i]:
                j = i
                while j + 1 < len(pr) and clear[j + 1]:
                    j += 1
                if j - i + 1 >= 3:
                    sl = slice(i, j + 1); rp = pr[sl]
                    pk = int(np.nanargmax(cr[sl]))
                    r = dict(shot=len(out), t0=float(tpair[rp[0]] - 1 / fps), t1=float(tpair[rp[-1]]), dur=(j - i + 1) / fps,
                             dlogz=float(np.nansum(zf[rp])), pan_x=float(np.nansum(px[rp])), pan_y=float(np.nansum(py[rp])),
                             drot=float(np.nansum(rot[rp])), pan_peak=float(np.nanmax(pr_[sl])),
                             zoom_peak=float(np.nanmax(np.abs(zr[sl]))), corner_peak=float(np.nanmax(cr[sl])),
                             peak_pos=pk / max(j - i, 1), touches0=bool(i <= 1), touches1=bool(j >= len(pr) - 2))
                    r['pan_net'] = float(np.hypot(r['pan_x'], r['pan_y']))
                    r['type'] = _classify_run(r)
                    r['ease'] = _ease_label(r['peak_pos'], r['touches0'], r['touches1'])
                    r['_rp'] = rp
                    runs.append(r)
                i = j + 1
            else:
                i += 1
        # holds: >= 0.7 s stretches without CLEAR inside this shot (holds.py)
        holds = []
        i = 0
        while i < len(pr):
            if not clear[i]:
                j = i
                while j + 1 < len(pr) and not clear[j + 1]:
                    j += 1
                dur = (j - i + 1) / fps
                if dur >= HOLD_MIN_S:
                    sl = slice(i, j + 1)
                    holds.append(dict(shot=len(out), t0=float(tpair[pr[i]]), t1=float(tpair[pr[j]]), dur=dur,
                                      locked=float(np.mean(locked[sl])),
                                      zoom_med=float(np.nanmedian(np.abs(zr[sl]))) if np.isfinite(zr[sl]).any() else None,
                                      pan_med=float(np.nanmedian(pr_[sl])) if np.isfinite(pr_[sl]).any() else None))
                i = j + 1
            else:
                i += 1
        sh = dict(k=len(out), t0=s['t0'], t1=s['t1'], dur=s['dur'], f0=s['f0'], f1=s['f1'], n_valid=int(okv.sum()),
                  frac_clear=float(clear.sum() / nv), frac_any=float(anym.sum() / nv), frac_locked=float(locked.sum() / nv),
                  zoom_range=float(np.exp(np.nanmax(cz) - np.nanmin(cz))), zoom_net=float(np.exp(cz[-1])),
                  pan_path=float(np.nansum(np.hypot(px[pr], py[pr]))), rot_path=float(np.nansum(np.abs(rot[pr]))),
                  corner_med=float(np.nanmedian(cr)) if okv.any() else float('nan'),
                  corner_p90=float(np.nanpercentile(cr, 90)) if okv.any() else float('nan'),
                  moves=[r['type'] for r in runs], holds=holds)
        out.append(sh)
        runs_all += runs
        for q, p in enumerate(pr):
            frames.append((sh['k'], float(tpair[p]), zr[q], pxr[q], pyr[q], rr[q], cr[q], bool(clear[q]), bool(anym[q]), bool(locked[q])))
    # parallax: centre vs border ROI, only on the pairs inside moves
    if roi and runs_all:
        for r in runs_all:      # every 2nd pair of a long move is enough for a path ratio
            r['_roi'] = r['_rp'][::2] if len(r['_rp']) >= 8 else r['_rp']
        need = sorted(set(int(k) for r in runs_all for k in r['_roi']))
        R = {nm: np.full(n, np.nan) for nm in ('cs', 'ctx', 'cty', 'cncc', 'bs', 'btx', 'bty', 'bncc')}
        CH = 40
        blocks = {}
        for k in need:
            blocks.setdefault(k // CH, []).append(k)
        jobs = []; keys = []
        for bk, ks in sorted(blocks.items()):
            f0 = bk * CH; f1 = min(bk * CH + CH + 1, len(gray))
            jobs.append((gray[f0:f1], [(k + 1 - f0, P['p'][k].tolist()) for k in ks])); keys.append(ks)
        for ks, res in zip(keys, _pmap(_roi_chunk, jobs, workers)):
            for k, r in zip(ks, res):
                for nm in R:
                    R[nm][k] = r[nm]
        step = max(1, int(fps // 6))
        tex = _texture(gray[::step])
        tex_full = np.repeat(tex, step, axis=0)[:len(gray)]
        with np.errstate(invalid='ignore', divide='ignore'):
            roi_ok = valid & (R['cncc'] >= 0.6) & (R['bncc'] >= 0.6) & \
                (np.abs(np.log(np.clip(R['cs'], 1e-3, None))) < 0.3) & (np.abs(np.log(np.clip(R['bs'], 1e-3, None))) < 0.3)
        for r in runs_all:
            rp = r['_roi']
            fi = np.clip(idx[rp], 0, len(tex_full) - 1)
            textured = (tex_full[fi, 0] > 0.03) & (tex_full[fi, 1] > 0.03)
            okr = roi_ok[rp]
            r['roi'] = None
            for use, tag in ((okr & textured, 'textured'), (okr, 'untextured')):
                if use.sum() >= 3:
                    q = rp[use]
                    cv = np.stack([np.log(R['cs'][q]) * _LOG_TO_W, R['ctx'][q] / W * 100, R['cty'][q] / W * 100], 1)
                    bv = np.stack([np.log(R['bs'][q]) * _LOG_TO_W, R['btx'][q] / W * 100, R['bty'][q] / W * 100], 1)
                    cm_ = np.linalg.norm(cv, axis=1).sum(); bm_ = np.linalg.norm(bv, axis=1).sum()
                    dif = np.linalg.norm(cv - bv, axis=1).sum() / max(cm_, bm_, 1e-6)
                    bc = bm_ / max(cm_, 1e-6)
                    if dif < 0.3: lay = 'rigid'
                    elif bc < 0.15: lay = 'bg-locked'
                    elif bc > 1.3: lay = 'border-faster'
                    elif bc < 0.85: lay = 'layered'
                    else: lay = 'non-rigid'
                    r['roi'] = dict(n=int(use.sum()), dif=float(dif), b_over_c=float(bc), layout=lay, texture=tag)
                    break
    for r in runs_all:
        r.pop('_rp', None); r.pop('_roi', None)
        r.setdefault('roi', None)
    return out, frames, runs_all


def cam_summary(shots, frames, runs, fps):
    T = sum(s['dur'] for s in shots)
    rows = [f for f in frames if np.isfinite(f[2]) and np.isfinite(f[6])]
    if not rows:
        return dict(time_s=T, n_shots=len(shots))
    c = np.array([f[6] for f in rows]); wts = np.full(len(rows), 1.0 / fps)
    cl = np.array([f[7] for f in rows]); an = np.array([f[8] for f in rows]); lk = np.array([f[9] for f in rows])
    holds = [h for s in shots for h in s['holds']]
    big = [s for s in shots if s['dur'] >= CAM_MIN_SHOT_S]
    tex = [r for r in runs if r['roi'] and r['roi']['texture'] == 'textured']
    bc = [r['roi']['b_over_c'] for r in tex]
    bc_all = [r['roi']['b_over_c'] for r in runs if r['roi']]
    return dict(
        time_s=T, n_shots=len(shots), n_frames=len(rows),
        clear_share=float(cl.mean()), any_share=float(an.mean()), locked_share=float(lk.mean()),
        corner_med=_wq(c, wts, 0.5), corner_p90=_wq(c, wts, 0.9),
        corner_med_moving=_wq(c[cl], wts[cl], 0.5) if cl.any() else 0.0,
        hold_time_s=float(sum(h['dur'] for h in holds)), hold_share=float(sum(h['dur'] for h in holds) / max(T, 1e-9)),
        n_holds=len(holds), n_moves=len(runs), moves_per_10s=10 * len(runs) / max(T, 1e-9),
        move_dur_med=float(np.median([r['t1'] - r['t0'] for r in runs])) if runs else 0.0,
        shot_moving_median=float(np.median([s['frac_clear'] for s in big])) if big else None,
        shot_dur_med=float(np.median([s['dur'] for s in shots])) if shots else None,
        moves_textured=len(tex),
        border_moves_share=(float(np.mean([r['roi']['layout'] != 'bg-locked' for r in tex])) if tex else None),
        border_over_centre_med=(float(np.median(bc)) if bc else None),
        border_over_centre_med_all=(float(np.median(bc_all)) if bc_all else None))


TEMPO_KEYS = ('bands', 'still_share', 'still_longest_s', 'creep_ge1_share', 'creep_longest_s', 'creep_runs', 'midshot_clear',
              'n_pulses', 'pulses_per_10s', 'pulse_peak_q', 'pulse_spread', 'same_height_share', 'one_tempo', 'snaps',
              'accent_ratio', 'shape_shares', 'max_shape', 'max_shape_share')


def cam_tempo(shots, frames, fps):
    """camera tempo (camlib.tempo_metrics) from the per-pair rows: per shot the 0.2 s mean corner speed and the CLEAR
    flag. Bands, still and creep runs, mid-shot CLEAR, pulses (camera accents), one-tempo index, pulse shapes."""
    by = {}
    for fr in frames:
        by.setdefault(fr[0], []).append(fr)
    ser = []
    for s in shots:
        rows = by.get(s['k'], [])
        ser.append(dict(t0=s['t0'], t1=s['t1'], t=np.array([r[1] for r in rows], float),
                        corner=np.array([r[6] for r in rows], float), clear=np.array([bool(r[7]) for r in rows], bool)))
    return camlib.tempo_metrics(ser, fps)


def _add_tempo(res):
    """put the tempo metrics into res['metrics'] (flat keys TEMPO_KEYS) and the pulse list into res['pulses']."""
    tm = cam_tempo(res['shots'], res['_frames'], res['fps'])
    for k in TEMPO_KEYS:
        res['metrics'][k] = tm.get(k)
    res['pulses'] = tm['pulses']
    return res


def cam_envelopes(P, shots, bad, W, H, fps, t0):
    """raw accent envelopes (camlib.envelope_accents, plan.py check C-18 on the render): per shot the per-pair corner
    speed WITHOUT the 0.2 s mean (a 3-pair median against single-pair estimator noise; bad / low-NCC pairs
    interpolated). The 0.2 s mean turns an 18 f snap into a bell ('ease-in-out'); the raw trace keeps its 2-4 f attack.
    Returns JSON-able dicts: shot, t (peak), t_a / t_b (10 % of the peak), peak, attack / decay (pairs = frames),
    attack_s / decay_s, asym, family, dur, short (dur < ENV_SHORT_S), mid, cut_in, cut_out, where."""
    idx = P['i']
    valid = ~np.isin(idx, list(bad)) & (P['ncc'] >= 0.5)
    c = _corner_disp(P, W, H) * fps
    c[~valid] = np.nan
    out = []
    for s in shots:
        pr = np.where((idx > s['f0']) & (idx <= s['f1']))[0]
        if len(pr) < 3 or not np.isfinite(c[pr]).any():
            continue
        for e in camlib.envelope_accents(c[pr], fps, median3=True):
            t = float(t0 + idx[pr[e['k']]] / fps)
            d = dict(shot=int(s['k']), t=round(t, 4), t_a=round(float(t0 + idx[pr[e['a']]] / fps), 4),
                     t_b=round(float(t0 + idx[pr[e['b']]] / fps), 4), peak=round(e['peak'], 1), attack=e['attack'],
                     decay=e['decay'], attack_s=round(e['attack'] / fps, 3), decay_s=round(e['decay'] / fps, 3),
                     asym=round(e['asym'], 3), family=e['family'], dur=round(e['dur'], 3),
                     short=bool(e['dur'] < camlib.ENV_SHORT_S), mid=e['mid'], cut_in=e['cut_in'], cut_out=e['cut_out'],
                     where=f"#{s['k']} {t:.2f}s")
            out.append(d)
    return out


def cam_envelope_summary(env):
    """the C-18 rules on the short raw accents of a render (envelope family only: a render has no ease names) ->
    dict(n, n_short, counts {front, sym, back}, rows, warns, status)."""
    short = [e for e in env if e['short']]
    rows, warns, st = camlib.envelope_rows(short, ease_names=False)
    cnt = {k: sum(1 for e in short if e['family'] == k) for k in ('front', 'sym', 'back')}
    return dict(n=len(env), n_short=len(short), counts=cnt, rows=[list(r) for r in rows], warns=warns, status=st)


def _tag_moves(runs, env):
    """each move (CLEAR run) gets the raw envelope of the strongest raw accent whose peak lies inside it."""
    for r in runs:
        inside = [e for e in env if r['t0'] - 1e-6 <= e['t'] <= r['t1'] + 1e-6]
        if inside:
            e = max(inside, key=lambda x: x['peak'])
            r['ease_raw'] = dict(family=e['family'], attack=e['attack'], decay=e['decay'], asym=e['asym'], peak=e['peak'])
        else:
            r['ease_raw'] = None


def _parse_sets(sets):
    out = {}
    for s in sets or []:
        if '=' not in s:
            raise SystemExit(f"--set needs KEY=VALUE, got {s!r}")
        k, v = s.split('=', 1)
        out[k.strip()] = v.strip()
    return out


def _apply_sets(gates, sets):
    g = {k: list(v) for k, v in gates.items()}
    for k, v in sets.items():
        if k not in g:
            raise SystemExit(f"unknown gate {k!r}; known: {', '.join(sorted(g))}")
        if v in ('off', 'none'):
            g[k][1] = 'off'
        elif v in ('warn', 'fail', 'report'):
            g[k][1] = v
        else:
            g[k][0] = float(v)
    return g


def _gate(name, value, op, thr, level, label, note=''):
    if level == 'off':
        st = 'OFF'
    elif value is None or (isinstance(value, float) and not np.isfinite(value)):
        st = 'N/A'
    else:
        ok = value >= thr if op == '>=' else value <= thr
        st = 'info' if level == 'report' else 'PASS' if ok else ('FAIL' if level == 'fail' else 'WARN')
    return dict(name=name, label=label, value=value, op=op, threshold=thr, level=level, status=st, note=note)


def _verdict(gates):
    if any(g['status'] == 'FAIL' for g in gates):
        return 'FAIL'
    return 'PASS'


def camera_measure(video, start=0.0, end=None, workers=None, width=320, roi=True):
    """camera measurement only (no gates). Returns a dict; '_frames' holds the per-pair rows
    (shot, t, zoom %/s, pan x %W/s, pan y %W/s, roll deg/s, corner %W/s, clear, any, locked)."""
    workers = default_workers() if workers is None else workers
    gray, info = read_gray(video, start, end, width)
    fps = info['fps']
    if len(gray) < 3:
        raise SystemExit(f"{video}: fewer than 3 frames decoded in [{start}, {end})")
    H, W = gray.shape[1:]
    P = cam_pairs(gray, workers)
    b, jumps = cam_breaks(P, W)
    flash = cam_flashes(P, b, jumps, gray)
    shots_in, bad = cam_shots(P, b, flash, fps, start)
    shots, frames, runs = cam_analyze(P, shots_in, bad, gray, fps, start, workers, roi)
    summ = cam_summary(shots, frames, runs, fps)
    env = cam_envelopes(P, shots, bad, W, H, fps, start)
    _tag_moves(runs, env)
    res = dict(kind='camera', video=video, start=start, end=end if end is not None else start + len(gray) / fps,
               fps=fps, analysis_size=[W, H], metrics=summ, reference=CAM_REF, reference_pooled=CAM_REF_POOLED,
               demo_v1=CAM_DEMO_V1, shots=shots, moves=runs, _frames=frames, envelopes=env,
               envelope=cam_envelope_summary(env))
    return _add_tempo(res) if summ.get('n_frames') else res


def camera_check(video, start=0.0, end=None, gate='teaser', sets=None, endcard='auto', workers=None, width=320, roi=True):
    """camera measurement + gates (see camera_gates). Returns a JSON-able dict (plus '_frames')."""
    if gate not in CAM_GATES:
        raise SystemExit(f"unknown --gate {gate!r}; use one of {', '.join(CAM_GATES)}")
    return camera_gates(camera_measure(video, start, end, workers, width, roi), gate, sets, endcard)


def camera_gates(res, gate='teaser', sets=None, endcard='auto'):
    """(re)evaluate the gates on a camera_measure() result, in place. endcard: 'auto' (the last shot when there
    are >= 2 shots), 'none', or a time in s (video time; shots starting at/after it are the end card).
    sets: {'clear_min': 0.5, 'locked_max': 'off', ...} or a list of 'KEY=VALUE' strings."""
    if gate not in CAM_GATES:
        raise SystemExit(f"unknown --gate {gate!r}; use one of {', '.join(CAM_GATES)}")
    shots = res['shots']; summ = res['metrics']
    if 'one_tempo' not in summ and res.get('_frames') and summ.get('n_frames'):
        _add_tempo(res)          # a result measured before the tempo metrics existed
    if gate == 'single-shot':
        endcard = 'none'
    for s in shots:
        s['endcard'] = False
    if shots:
        if endcard == 'auto':
            if len(shots) >= 2:
                shots[-1]['endcard'] = True
        elif endcard not in (None, 'none'):
            for s in shots:
                if s['t0'] >= float(endcard) - 1e-6:
                    s['endcard'] = True
    G = _apply_sets(CAM_GATES[gate], _parse_sets(sets) if isinstance(sets, list) else (sets or {}))
    gates = []
    gates.append(_gate('clear_min', summ.get('clear_share'), '>=', *G['clear_min'], 'CLEAR share'))
    gates.append(_gate('locked_max', summ.get('locked_share'), '<=', *G['locked_max'], 'LOCKED share'))
    gates.append(_gate('corner_med_min', summ.get('corner_med'), '>=', *G['corner_med_min'], 'corner speed, median frame (%W/s)'))
    gates.append(_gate('holds_max', summ.get('hold_share'), '<=', *G['holds_max'], 'time in holds >= 0.7 s'))
    if gate == 'single-shot':
        med = low_v = summ.get('clear_share'); note = note_e = 'whole clip = one shot'
    else:
        judged = [s for s in shots if s['dur'] >= CAM_MIN_SHOT_S and not s['endcard']]
        low = [s for s in judged if s['frac_clear'] < G['shot_moving_each'][0]]
        med = float(np.median([s['frac_clear'] for s in judged])) if judged else None
        low_v = min((s['frac_clear'] for s in judged), default=None)
        note = f"{len(judged)} shots judged (>= {CAM_MIN_SHOT_S} s, end card excluded)"
        note_e = 'below: ' + (', '.join(f"#{s['k']} {s['t0']:.2f}-{s['t1']:.2f}s {s['frac_clear']:.2f}" for s in low) or 'none')
    gates.append(_gate('shot_moving_min', med, '>=', *G['shot_moving_min'], 'CLEAR share per shot, median', note))
    gates.append(_gate('shot_moving_each', low_v, '>=', *G['shot_moving_each'], 'CLEAR share per shot, lowest shot', note_e))
    gates.append(_gate('corner_p90_min', summ.get('corner_p90'), '>=', *G['corner_p90_min'], 'corner speed, p90 frame (%W/s)'))
    # camera tempo contrast (calibrate REPORT §4): the camera must rest, and its accents must differ in height
    gates.append(_gate('midshot_clear_min', summ.get('midshot_clear'), '>=', *G['midshot_clear_min'],
                       'CLEAR share >= 0.4 s from both cuts (shots >= 1 s)', 'all motion sits in cut macros' if
                       (summ.get('midshot_clear') is not None and summ['midshot_clear'] < G['midshot_clear_min'][0]) else ''))
    gates.append(_gate('clear_max', summ.get('clear_share'), '<=', *G['clear_max'], 'CLEAR share, upper bound: the camera rests'))
    q = summ.get('pulse_peak_q')
    pq = (f"{summ.get('n_pulses', 0)} pulses, peaks p25/p50/p75 " + '/'.join(f"{v:.0f}" for v in q) + ' %W/s') if q else \
        f"{summ.get('n_pulses', 0)} pulses (N/A below {camlib.TEMPO_MIN_PULSES})"
    gates.append(_gate('one_tempo_max', summ.get('one_tempo'), '<=', *G['one_tempo_max'],
                       'one-tempo index: same-height pulse share x mid-shot CLEAR',
                       f"same-height share {_fmt(summ.get('same_height_share'))} x mid-shot CLEAR {_fmt(summ.get('midshot_clear'))}; {pq}"))
    gates.append(_gate('creep_run_max', summ.get('creep_ge1_share'), '<=', *G['creep_run_max'],
                       'time in 4.5-15 %W/s creep runs >= 1 s', f"longest creep run {_fmt(summ.get('creep_longest_s'))} s" +
                       ''.join(f"; {p['t0']:.2f}-{p['t1']:.2f}s ~{p['speed_med']:.0f} %W/s" for p in (summ.get('creep_runs') or [])[:4])))
    gates.append(_gate('pulse_spread_min', summ.get('pulse_spread'), '>=', *G['pulse_spread_min'],
                       'camera accent heights: pulse peak p75/p25', pq))
    gates.append(_gate('move_dur_med_max', summ.get('move_dur_med') if summ.get('n_moves') else None, '<=',
                       *G['move_dur_med_max'], 'median move (CLEAR run) duration s'))
    gates.append(_gate('holds_min', summ.get('hold_share'), '>=', *G['holds_min'], 'time in holds >= 0.7 s, lower bound'))
    res['gate'] = gate; res['gates'] = gates; res['verdict'] = _verdict(gates)
    return res


def _fmt(v, nd=2):
    if v is None:
        return '-'
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, float) and not np.isfinite(v):
        return 'nan'
    return f"{v:.{nd}f}"


def _print_gates(res):
    print(f"\ngates ({res['gate']}):")
    for g in res['gates']:
        thr = '' if g['level'] == 'off' else f"{g['op']} {_fmt(g['threshold'])}"
        print(f"  {g['status']:4s}  {g['name']:20s} {_fmt(g['value']):>8s}  {thr:10s} [{g['level']}]  {g['label']}" +
              (f"\n        {g['note']}" if g['note'] else ''))
    nw = sum(g['status'] == 'WARN' for g in res['gates'])
    print(f"VERDICT: {res['verdict']}" + (f" ({nw} warning{'s' if nw != 1 else ''})" if nw else ''))


def print_camera(res):
    m = res['metrics']; R = res['reference']; D = res['demo_v1']
    print(f"camera  {res['video']}  {res['start']:.2f}-{res['end']:.2f}s  {res['fps']:.3f} fps  analysis {res['analysis_size'][0]}x{res['analysis_size'][1]}")
    print(f"{'metric':34s} {'this':>8s} {'ref[M]':>8s} {'demo v1':>8s}")
    for key, lab in (('clear_share', 'CLEAR share'), ('any_share', 'ANY share (incl. drift)'), ('locked_share', 'LOCKED share'),
                     ('corner_med', 'corner speed median %W/s'), ('corner_p90', 'corner speed p90 %W/s'),
                     ('hold_share', 'time in holds >= 0.7 s'), ('shot_moving_median', 'per-shot moving share, median'),
                     ('moves_per_10s', 'moves per 10 s'), ('move_dur_med', 'median move duration s'),
                     ('shot_dur_med', 'median shot length s'), ('border_moves_share', 'textured moves with border moving')):
        print(f"{lab:34s} {_fmt(m.get(key)):>8s} {_fmt(R.get(key)):>8s} {_fmt(D.get(key)):>8s}")
    print(f"{'border/centre ratio, median':34s} {_fmt(m.get('border_over_centre_med')):>8s}   textured moves only "
          f"(all moves {_fmt(m.get('border_over_centre_med_all'))}); 1 rigid, 0.15-0.85 layered, <0.15 bg locked")
    print_tempo(res)
    print(f"\nshots ({len(res['shots'])}):")
    print("  #  t0-t1 s        dur   clear  any  locked  corner med/p90  zoom range  pan path %W  moves")
    for s in res['shots']:
        print(f"  {s['k']:<2d} {s['t0']:6.2f}-{s['t1']:6.2f} {s['dur']:5.2f}  {s['frac_clear']:5.2f} {s['frac_any']:5.2f} {s['frac_locked']:5.2f}"
              f"  {_fmt(s['corner_med'],1):>6s}/{_fmt(s['corner_p90'],0):<5s}  {s['zoom_range']:8.2f}  {s['pan_path']:10.1f}   "
              f"{' > '.join(s['moves']) or '-'}{'  [end card]' if s.get('endcard') else ''}")
    if res['moves']:
        print("\nmoves:")
        for r in res['moves']:
            roi = r['roi']
            rs = f"border/centre {roi['b_over_c']:.2f} {roi['layout']}" + (' (untextured)' if roi['texture'] != 'textured' else '') if roi else 'border/centre n/a'
            er = r.get('ease_raw')
            ez = (f"{r['ease']} | raw {camlib.ENV_LABEL[er['family']]} {er['attack']}/{er['decay']} f" if er else r['ease'])
            print(f"  {r['t0']:6.2f}-{r['t1']:6.2f}s {r['dur']:4.2f}s  {r['type']:24s} peak {r['corner_peak']:6.1f} %W/s  {ez:48s} {rs}")
    holds = [h for s in res['shots'] for h in s['holds']]
    if holds:
        print("\nholds >= 0.7 s:")
        for h in holds:
            print(f"  {h['t0']:6.2f}-{h['t1']:6.2f}s {h['dur']:4.2f}s  locked {h['locked']:.2f}  zoom med {_fmt(h['zoom_med'])} %/s  pan med {_fmt(h['pan_med'])} %W/s")
    _print_gates(res)


def print_tempo(res):
    """camera tempo block of the camera report (refs = per-clip medians of 18 reference UI clips [M])."""
    m = res['metrics']; R = res.get('reference', CAM_REF); D = res.get('demo_v1', CAM_DEMO_V1)
    if 'bands' not in m:
        return
    sl = lambda xs, nd=2: '/'.join(_fmt(float(x), nd) for x in xs) if xs else '-'   # noqa: E731
    print(f"\ncamera tempo (one tempo = every accent at one height on a camera that never rests; refs = per-clip median)")
    print(f"corner time share <4.5/4.5-15/15-30/30-60/60-120/>=120 %W/s: this {sl(m['bands'])}  ref {sl(R.get('bands'))}  "
          f"demo v1 {sl(D.get('bands'))}")
    for key, lab, nd in (('midshot_clear', 'CLEAR >= 0.4 s from both cuts', 2), ('still_longest_s', 'longest still run (< 4.5 %W/s) s', 2),
                         ('creep_ge1_share', 'creep runs >= 1 s (4.5-15 %W/s)', 2), ('creep_longest_s', 'longest creep run s', 2),
                         ('pulses_per_10s', 'camera accents (pulses) per 10 s', 1), ('pulse_spread', 'accent peak spread p75/p25', 2),
                         ('same_height_share', 'accents within x1.3 of the median', 2), ('one_tempo', 'one-tempo index (x mid CLEAR)', 2),
                         ('snaps', 'snaps (>= 100 %W/s, FWHM <= 0.5 s)', 0)):
        print(f"{lab:34s} {_fmt(m.get(key), nd):>8s} {_fmt(R.get(key), nd):>8s} {_fmt(D.get(key), nd):>8s}")
    print(f"{'accent peaks p25/p50/p75 %W/s':34s} {sl(m.get('pulse_peak_q'), 0):>8s} {sl(R.get('pulse_peak_q'), 0):>9s} {sl(D.get('pulse_peak_q'), 0):>9s}")
    sh = m.get('shape_shares') or {}
    print(f"{'accent shapes':34s} " + '  '.join(f"{k} {sh.get(k, 0.0):.2f}" for k in camlib.SHAPES)
          + (f"   (largest {_fmt(m.get('max_shape_share'))})" if m.get('max_shape_share') is not None else ''))
    P = res.get('pulses') or []
    if P:
        print("accents (t s, peak %W/s / FWHM s, shape): " + ', '.join(f"{p['t']:.2f} {p['peak']:.0f}/{p['fwhm']:.2f} {p['shape']}" for p in P))
    print_envelopes(res)


def print_envelopes(res):
    """raw accent envelopes (plan.py check C-18 on the render; report only, no gate)."""
    env = res.get('envelopes')
    if env is None:
        return
    S = res.get('envelope') or cam_envelope_summary(env)
    c = S['counts']
    print(f"\naccent envelopes (C-18 on the render: raw per-pair corner speed, 3-pair median, no 0.2 s mean; attack / decay = "
          f"{camlib.ENV_LEVEL * 100:.0f} % of the peak to the peak; short = attack + decay < {camlib.ENV_SHORT_S} s; report only)")
    print(f"short accents {S['n_short']} of {S['n']}: front-loaded {c['front']}, symmetric {c['sym']}, back-loaded {c['back']}"
          f"   (asymmetry attack / (attack + decay): < {camlib.ENV_FRONT:.2f} front, > {camlib.ENV_BACK:.2f} back)")
    for e in env:
        if not e['short']:
            continue
        tag = 'cut-in' if e['cut_in'] else ('cut-out' if e['cut_out'] else 'mid')
        print(f"  #{e['shot']:<2d} {e['t']:6.2f}s peak {e['peak']:6.0f} %W/s  attack {e['attack']:2d} f / decay {e['decay']:2d} f "
              f"({e['attack_s']:.2f} / {e['decay_s']:.2f} s)  {e['asym']:.2f} {camlib.ENV_LABEL[e['family']]:12s} {tag}")
    for code, what, val, tgt, st in S['rows']:
        print(f"  {code:<5} {what:<36} {val:<28} {tgt:<26} {st}")
    for w in S['warns']:
        print("WARN " + w)


def cmd_camera(a):
    endcard = 'none' if a.no_endcard else (a.endcard_from if a.endcard_from is not None else 'auto')
    res = camera_check(a.video, a.start, a.end, a.gate, a.set, endcard, a.workers, roi=not a.no_roi)
    frames = res.pop('_frames')
    if a.tsv:
        with open(a.tsv, 'w', encoding='utf8') as f:
            f.write('shot\tt\tzoom_pct_s\tpanx_pctW_s\tpany_pctW_s\troll_deg_s\tcorner_pctW_s\tclear\tany\tlocked\n')
            for fr in frames:
                f.write('\t'.join(f'{v:.4g}' if isinstance(v, float) else str(int(v)) for v in fr) + '\n')
    if a.json:
        print(json.dumps(res, indent=1, default=_json_default))
    else:
        print_camera(res)
    sys.exit(1 if res['verdict'] == 'FAIL' else 0)


def _json_default(o):
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


# =====================================================================================================
# Look analysis (port of gap/look/py runall.py, fillseg.py, blurtest.py, dark.py, compo.py, fgbg.py)
# =====================================================================================================
LOOK_REF = dict(dark_p50=17.0, dark_p95=153.0, dark_p99=237.0, dark_ystd=48.8, ystd=43.7, sep=47.3, fill_med=0.30,
                fill_share=0.32, bleed_share=0.46, soft_share=0.25, light_share=0.49, flips_per_10s=1.3,
                colourful_share=0.32, colourful_med=28.4, glow_share_dark=0.36, struct_med=0.223, detail_med=0.053,
                offset_share=0.31, change_norm=0.40, iou_change_share=0.68)
LOOK_DEMO_V1 = dict(dark_p50=17.4, dark_p95=36.0, dark_p99=109.0, dark_ystd=18.1, ystd=18.1, sep=17.5, fill_med=0.19,
                    fill_share=0.04, bleed_share=0.0, soft_share=0.0, light_share=0.0, flips_per_10s=0.0,
                    colourful_share=0.0, colourful_med=22.4, glow_share_dark=0.04, struct_med=0.058, detail_med=0.021,
                    offset_share=0.08, change_norm=0.09, iou_change_share=0.29)
LOOK_GATES = {
    # upper bounds only; the lower bounds (5 of 5 professional films failed them) are report lines
    "teaser": dict(flips_max=(2.0, "warn"), hues_max=(2.0, "warn"),
                   dark_p95_min=(140.0, "report"), ystd_min=(40.0, "report"), bleed_share_min=(0.30, "report"),
                   soft_share_min=(0.15, "report"), colourful_share_min=(0.20, "report"), frozen_max_s=(1.5, "report"),
                   fill_share_min=(0.30, "report"), sep_min=(30.0, "report"), struct_min=(0.10, "report"),
                   endcard_frozen_max_s=(1.5, "report")),
}
LOOK_GATES["single-shot"] = dict(LOOK_GATES["teaser"])
HUE_SHARE, HUE_TIME = 0.03, 0.20     # a hue counts in a frame above 3 % of the pixels, in a film above 20 % of its frames
WORLD_DARK, WORLD_LIGHT = 85.0, 150.0        # median luma of a dark / light picture; between them neither


def hue_bins(rgb):
    """12 bools (30 deg steps): hues with chroma >= .25 on >= HUE_SHARE of the pixels of one uint8 RGB frame."""
    f = rgb.reshape(-1, 3).astype(np.float32) / 255
    mx = f.max(1); c = mx - f.min(1); m = c >= .25
    if m.sum() < HUE_SHARE * len(f):
        return np.zeros(12, bool)
    r, g, b = f[m].T; cc = c[m]; x = mx[m]
    h = np.where(x == r, ((g - b) / cc) % 6, np.where(x == g, (b - r) / cc + 2, (r - g) / cc + 4)) * 60
    return np.histogram(h, bins=12, range=(0, 360))[0] >= HUE_SHARE * len(f)


def hue_families(bins):
    """bins: list of hue_bins() -> list of (first deg, last deg, share of frames); neighbours up to 60 deg wide are one."""
    sh = np.mean(bins, 0) if len(bins) else np.zeros(12)
    on = [i for i in range(12) if sh[i] >= HUE_TIME]
    if not on:
        return []
    k0 = next((i for i in on if (i - 1) % 12 not in on), on[0]); fam = []
    for i in sorted(on, key=lambda v: (v - k0) % 12):
        if fam and len(fam[-1]) < 2 and (i - fam[-1][-1]) % 12 == 1:
            fam[-1].append(i)
        else:
            fam.append([i])
    return [(30 * f[0], 30 * f[-1] + 30, float(max(sh[i] for i in f))) for f in fam]


def world_flips(med):
    """list of median lumas in time order -> [index of each dark <-> light change]."""
    out, last = [], None
    for i, m in enumerate(med):
        z = 'dark' if m < WORLD_DARK else 'light' if m > WORLD_LIGHT else None
        if z and last and z != last:
            out.append(i)
        last = z or last
    return out


FROZEN_PIX_TOL = 3.0       # levels (0-255) at 160x90
FROZEN_PIX_SHARE = 0.001   # share of pixels allowed to exceed the tolerance


def _edge_map(a, T=12.0):
    dx = np.zeros(a.shape[:2]); dy = np.zeros(a.shape[:2])
    dx[:, :-1] = np.abs(a[:, 1:] - a[:, :-1]).max(2)
    dy[:-1, :] = np.abs(a[1:, :] - a[:-1, :]).max(2)
    return np.maximum(dx, dy) > T


def _dil(m, r=1):
    o = m.copy(); H, W = m.shape
    p = np.pad(m, r)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            o |= p[r + dy:r + dy + H, r + dx:r + dx + W]
    return o


def _ero(m, r=1):
    return ~_dil(~m, r)


def _holes_filled(c):
    bg = np.zeros_like(c)
    bg[0, :] = ~c[0, :]; bg[-1, :] = ~c[-1, :]; bg[:, 0] |= ~c[:, 0]; bg[:, -1] |= ~c[:, -1]
    free = ~c
    while True:
        g = bg.copy()
        g[1:, :] |= bg[:-1, :]; g[:-1, :] |= bg[1:, :]; g[:, 1:] |= bg[:, :-1]; g[:, :-1] |= bg[:, 1:]
        g &= free
        if np.array_equal(g, bg):
            break
        bg = g
    return ~bg


def _blocks_sum(E, B):
    H, W = E.shape; nby, nbx = H // B, W // B
    return E[:nby * B, :nbx * B].reshape(nby, B, nbx, B).sum((1, 3))


def look_frame(rgb):
    """metrics of one RGB uint8 frame that is already 360 px high (width a multiple of 8). Returns (dict, fill mask)."""
    a = rgb.astype(np.float32)
    h, w = a.shape[:2]
    Y = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    R, G, Bc = a[..., 0], a[..., 1], a[..., 2]
    rg = R - G; yb = 0.5 * (R + G) - Bc
    colourful = float(np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2))
    mx = a.max(2); mn = a.min(2)
    S = np.where(mx > 25, (mx - mn) / np.maximum(mx, 1), 0)
    accent = float(((S > 0.5) & (mx > 100)).mean())
    # fill: crisp edges at 360p (8x8 blocks with >= 3 edge px) or coarse edges at 90p (>= 1 per 2x2), close, fill holes
    B = 8
    Ec = _edge_map(a, 12.0)
    crisp = _blocks_sum(Ec, B) >= 3
    a90 = a[:(h // 4) * 4, :(w // 4) * 4].reshape(h // 4, 4, w // 4, 4, 3).mean((1, 3))
    coarse = _blocks_sum(_edge_map(a90, 12.0), 2) >= 1
    coarse = coarse[:crisp.shape[0], :crisp.shape[1]]
    crisp = crisp[:coarse.shape[0], :coarse.shape[1]]
    fill_a = _holes_filled(_ero(_dil(crisp | coarse, 1), 1))
    border = np.concatenate([fill_a[0, :], fill_a[-1, :], fill_a[:, 0], fill_a[:, -1]])
    # soft / struct on 16x16 blocks of the PIL-style L image
    u = rgb.astype(np.uint32)
    L = ((u[..., 0] * 19595 + u[..., 1] * 38470 + u[..., 2] * 7471 + 0x8000) >> 16).astype(np.float32)
    lap = np.zeros_like(L)
    lap[1:-1, 1:-1] = np.abs(4 * L[1:-1, 1:-1] - L[:-2, 1:-1] - L[2:, 1:-1] - L[1:-1, :-2] - L[1:-1, 2:])
    Bs = 16; nby, nbx = h // Bs, w // Bs
    Ab = L[:nby * Bs, :nbx * Bs].reshape(nby, Bs, nbx, Bs); Lb = lap[:nby * Bs, :nbx * Bs].reshape(nby, Bs, nbx, Bs)
    lm = Lb.mean((1, 3)); rng = Ab.max((1, 3)) - Ab.min((1, 3))
    st = rng > 30
    soft = float((st & (lm < 0.05 * rng)).sum() / rng.size)
    struct = float(st.sum() / rng.size)
    # glow (dark.py): smooth, bright, saturated 16x16 blocks
    Yb = Y[:nby * Bs, :nbx * Bs].reshape(nby, Bs, nbx, Bs); rngY = Yb.max((1, 3)) - Yb.min((1, 3))
    Vb = mx[:nby * Bs, :nbx * Bs].reshape(nby, Bs, nbx, Bs).mean((1, 3))
    Sb = S[:nby * Bs, :nbx * Bs].reshape(nby, Bs, nbx, Bs).mean((1, 3))
    glow = float(((Vb > 110) & (Sb > 0.35) & (rngY < 45)).mean())
    # content / background separation (fgbg.py) and composition (compo.py)
    M = np.kron(fill_a, np.ones((B, B), bool)); Yc = Y[:M.shape[0], :M.shape[1]]
    sep = float(abs(Yc[M].mean() - Yc[~M].mean())) if 0.02 < M.mean() < 0.98 else None
    if fill_a.any():
        ys, xs = np.nonzero(fill_a); Hm, Wm = fill_a.shape
        off = float(np.hypot(xs.mean() / Wm - 0.5, ys.mean() / Hm - 0.5))
        bbw = (xs.max() - xs.min() + 1) / Wm; bbh = (ys.max() - ys.min() + 1) / Hm
    else:
        off = 0.0; bbw = bbh = 0.0
    p5, p50, p95, p99 = (float(v) for v in np.percentile(Y, [5, 50, 95, 99]))
    return dict(Ymean=float(Y.mean()), Ystd=float(Y.std()), p5=p5, p50=p50, p95=p95, p99=p99, colourful=colourful,
                accent=accent, fill=float(fill_a.mean()), bleed=float(border.mean()), soft=soft, struct=struct,
                detail=float(Ec.mean()), glow=glow, sep=sep, offset=off, bbox_w=float(bbw), bbox_h=float(bbh)), fill_a


def read_look_frames(v, start, end, step):
    """samples at start + step/2 + k*step (the frame at or after each time, like ffmpeg -ss T -frames:v 1),
    box-scaled to 360 px high. Returns (times, [rgb uint8], info)."""
    info = ffprobe(v); fps = info['fps']
    end = info['duration'] if end is None else min(end, info['duration'])
    w = int(round(360 * info['width'] / info['height'])); w -= w % 8
    first = start + step / 2 if (end - start) > step else start + (end - start) / 2
    times = []; t = first
    while t < end - 0.02 or not times:
        times.append(round(t, 3)); t += step
    got, frames = [], []
    for c in range(0, len(times), 80):             # ffmpeg's select takes about 100 terms
        part = times[c:c + 80]; t0 = part[0]; t1 = times[c + 80] if c + 80 < len(times) else end
        idxs = sorted(set(int(round((t - t0) * fps)) for t in part))
        sel = '+'.join(f'eq(n,{i})' for i in idxs)
        # -t must be an input option here: select drops frames, so an output -t never triggers and ffmpeg decodes to EOF
        cmd = ["ffmpeg", "-v", "error", "-ss", f"{t0:.4f}", "-t", f"{max(t1 - t0, 0.001):.4f}", "-i", v,
               "-vf", f"select='{sel}',scale={w}:360:flags=area", "-fps_mode", "passthrough",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        out = subprocess.run(cmd, capture_output=True).stdout
        n = min(len(out) // (w * 360 * 3), len(part))
        frames += list(np.frombuffer(out[:n * w * 360 * 3], np.uint8).reshape(n, 360, w, 3)); got += part[:n]
    return got, frames, info


def frozen_runs(v, start=0.0, end=None, min_s=0.0):
    """runs of frames (all decoded frames, 160x90 luma) that stay within FROZEN_PIX_TOL of the run's first frame for
    >= (1 - FROZEN_PIX_SHARE) of the pixels. Returns (runs [dict t0, t1, dur, frames, to_end], fps, n_frames)."""
    info = ffprobe(v); fps = info['fps']
    Wf, Hf = 160, max(2, int(round(info['height'] * 160 / info['width'] / 2)) * 2)
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.4f}"]
    if end is not None:
        cmd += ["-t", f"{max(end - start, 0.001):.4f}"]
    cmd += ["-i", v, "-vf", f"scale={Wf}:{Hf}:flags=area", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    out = subprocess.run(cmd, capture_output=True).stdout
    n = len(out) // (Wf * Hf)
    g = np.frombuffer(out[:n * Wf * Hf], np.uint8).reshape(n, Hf, Wf).astype(np.int16)
    runs = []
    anchor = 0
    for k in range(1, n + 1):
        brk = k == n or (np.abs(g[k] - g[anchor]) > FROZEN_PIX_TOL).mean() > FROZEN_PIX_SHARE
        if brk:
            nf = k - anchor
            if nf >= 2 and nf / fps >= min_s:
                runs.append(dict(t0=start + anchor / fps, t1=start + k / fps, dur=nf / fps, frames=nf, to_end=(k == n)))
            anchor = k
    return runs, fps, n


def otsu(v):
    h, _ = np.histogram(v, 256, (0, 256)); p = h / max(h.sum(), 1); w = np.cumsum(p); mu = np.cumsum(p * np.arange(256)); mt = mu[-1]
    s = (mt * w - mu) ** 2 / (w * (1 - w) + 1e-9)
    return int(np.argmax(s))


def cap_height(v, t, box, polarity=None):
    """cap height of the text inside box (x0,y0,x1,y1 fractions) of the frame at time t (textsize.py)."""
    info = ffprobe(v); W, H = info['width'], info['height']
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{t:.4f}", "-i", v, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    out = subprocess.run(cmd, capture_output=True).stdout
    if len(out) < W * H * 3:
        return None
    u = np.frombuffer(out[:W * H * 3], np.uint8).reshape(H, W, 3).astype(np.uint32)
    Lm = ((u[..., 0] * 19595 + u[..., 1] * 38470 + u[..., 2] * 7471 + 0x8000) >> 16).astype(float)
    x0, y0, x1, y1 = box
    c = Lm[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)]
    if c.size == 0:
        return None
    th = otsu(c)
    if polarity is None:
        polarity = 'light' if (c > th).mean() < 0.5 else 'dark'
    ink = c > th if polarity == 'light' else c < th
    rows = ink.mean(1); mxr = rows.max()
    if mxr <= 0:
        return None
    dense = np.nonzero(rows > 0.30 * mxr)[0]; anyr = np.nonzero(rows > 0.03 * mxr)[0]
    top = anyr[0]; bot = anyr[-1]; base = dense[-1]
    return dict(t=t, box=list(box), polarity=polarity, cap_pct_h=100 * (base - top + 1) / H, ink_pct_h=100 * (bot - top + 1) / H)


def look_check(video, start=0.0, end=None, gate='teaser', sets=None, endcard=None, step=0.5, caps=None, sheet=None, acts=False):
    if gate not in LOOK_GATES:
        raise SystemExit(f"unknown --gate {gate!r}; use one of {', '.join(LOOK_GATES)}")
    times, frames, info = read_look_frames(video, start, end, step)
    if not frames:
        raise SystemExit(f"{video}: no frames sampled in [{start}, {end})")
    end_t = info['duration'] if end is None else min(end, info['duration'])
    rows = []; masks = []
    for t, f in zip(times, frames):
        m, fm = look_frame(f)
        m['t'] = t
        rows.append(m); masks.append(fm)
    # change between consecutive samples (compo.py), normalised by Ystd
    for i in range(1, len(rows)):
        pa = frames[i - 1].astype(np.float32); ca = frames[i].astype(np.float32)
        rows[i]['pixdiff'] = float(np.abs(ca - pa).mean())
        rows[i]['change_norm'] = rows[i]['pixdiff'] / max(rows[i - 1]['Ystd'], 1.0)
        inter = (masks[i - 1] & masks[i]).sum(); uni = (masks[i - 1] | masks[i]).sum()
        rows[i]['iou_change'] = float(1 - inter / uni) if uni else 0.0
    n = len(rows); dur = max(end_t - start, 1e-9)
    light = [r['Ymean'] > 128 for r in rows]
    fl = world_flips([r['p50'] for r in rows]); flips = len(fl)
    fam = hue_families([hue_bins(f) for f in frames])
    dark = [r for r in rows if r['Ymean'] <= 128]

    def med(rs, k):
        v = [r[k] for r in rs if r.get(k) is not None]
        return float(np.median(v)) if v else None

    def share(rs, fn):
        return float(np.mean([bool(fn(r)) for r in rs])) if rs else None
    runs, ffps, nfr = frozen_runs(video, start, end, 0.0)
    # end card = the chain of contiguous frozen runs that reaches the last frame (a hard jump inside a held end
    # card, e.g. a layer that ends early, splits the run but is still the end card), or runs after --endcard-from
    ec_t = None if endcard in (None, 'auto') else float(endcard)
    tail = True
    for r in reversed(runs):
        nxt_t0 = None if r is runs[-1] else runs[runs.index(r) + 1]['t0']
        tail = tail and (r['to_end'] or (nxt_t0 is not None and abs(r['t1'] - nxt_t0) < 0.5 / ffps))
        r['endcard'] = bool(tail or (ec_t is not None and r['t0'] >= ec_t - 1e-6))
    inner = [r for r in runs if not r['endcard']]
    ends = [r for r in runs if r['endcard']]
    chg = [r for r in rows if 'change_norm' in r]
    summ = dict(n_samples=n, step_s=step, duration_s=dur, n_dark=len(dark),
                dark_p50=med(dark, 'p50'), dark_p95=med(dark, 'p95'), dark_p99=med(dark, 'p99'), dark_ystd=med(dark, 'Ystd'),
                ystd=med(rows, 'Ystd'), ymean=med(rows, 'Ymean'), sep=med(rows, 'sep'),
                fill_med=med(rows, 'fill'), fill_share=share(rows, lambda r: r['fill'] >= 0.40),
                bleed_med=med(rows, 'bleed'), bleed_share=share(rows, lambda r: r['bleed'] >= 0.10),
                soft_share=share(rows, lambda r: r['soft'] >= 0.05),
                light_share=float(np.mean(light)), flips=flips, flips_per_10s=10 * flips / dur,
                flips_per_15s=15 * flips / max(dur, 15.0), hue_families=fam, n_hues=len(fam),
                colourful_med=med(rows, 'colourful'), colourful_share=share(rows, lambda r: r['colourful'] >= 40),
                glow_share_dark=share(dark, lambda r: r['glow'] >= 0.02),
                struct_med=med(rows, 'struct'), detail_med=med(rows, 'detail'),
                offset_share=share(rows, lambda r: r['offset'] > 0.10), bbox_w_med=med(rows, 'bbox_w'), bbox_h_med=med(rows, 'bbox_h'),
                change_norm=med(chg, 'change_norm') if step == 0.5 else None,
                iou_change_share=share(chg, lambda r: r['iou_change'] > 0.3) if step == 0.5 else None,
                frozen_max_s=max((r['dur'] for r in inner), default=0.0),
                endcard_frozen_s=max((r['dur'] for r in ends), default=0.0),
                frozen_total_s=float(sum(r['dur'] for r in runs if r['dur'] > 1.5)))
    G = _apply_sets(LOOK_GATES[gate], _parse_sets(sets) if isinstance(sets, list) else (sets or {}))
    long_inner = [r for r in inner if r['dur'] > G['frozen_max_s'][0]]
    if acts:
        G['flips_max'][1] = G['hues_max'][1] = 'off'
    gates = [
        _gate('flips_max', summ['flips_per_15s'], '<=', *G['flips_max'], 'dark<->light changes per 15 s (one is an event)',
              ', '.join(f"{rows[i]['t']:.1f}s" for i in fl)),
        _gate('hues_max', float(len(fam)), '<=', *G['hues_max'], 'hue families over the film',
              ', '.join(f"{a}-{b} deg in {s * 100:.0f} % of the frames" for a, b, s in fam)),
        _gate('dark_p95_min', summ['dark_p95'], '>=', *G['dark_p95_min'], 'luma p95, dark samples (median)',
              '' if dark else 'no dark samples'),
        _gate('ystd_min', summ['dark_ystd'], '>=', *G['ystd_min'], 'luma std, dark samples (median)',
              '' if dark else 'no dark samples'),
        _gate('bleed_share_min', summ['bleed_share'], '>=', *G['bleed_share_min'], 'share of samples with bleed >= 0.10'),
        _gate('soft_share_min', summ['soft_share'], '>=', *G['soft_share_min'], 'share of samples with soft >= 0.05 (DOF/blur)'),
        _gate('colourful_share_min', summ['colourful_share'], '>=', *G['colourful_share_min'], 'share of samples with colourfulness >= 40'),
        _gate('frozen_max_s', summ['frozen_max_s'], '<=', *G['frozen_max_s'], 'longest frozen run outside the end card (s)',
              ', '.join(f"{r['t0']:.2f}-{r['t1']:.2f}s ({r['dur']:.2f} s)" for r in long_inner)),
        _gate('fill_share_min', summ['fill_share'], '>=', *G['fill_share_min'], 'share of samples with fill >= 0.40'),
        _gate('sep_min', summ['sep'], '>=', *G['sep_min'], 'content/background luma separation (median)'),
        _gate('struct_min', summ['struct_med'], '>=', *G['struct_min'], 'struct (density proxy, median)'),
        _gate('endcard_frozen_max_s', summ['endcard_frozen_s'], '<=', *G['endcard_frozen_max_s'], 'frozen end card (s)',
              ', '.join(f"{r['t0']:.2f}-{r['t1']:.2f}s" for r in ends)),
    ]
    capres = []
    for c in caps or []:
        r = cap_height(video, c['t'], c['box'], c.get('polarity'))
        if r:
            capres.append(r)
    if sheet:
        _look_sheet(sheet, times, frames, rows)
    return dict(kind='look', video=video, start=start, end=end_t, gate=gate, metrics=summ, reference=LOOK_REF,
                demo_v1=LOOK_DEMO_V1, samples=rows, frozen=runs, caps=capres, gates=gates, verdict=_verdict(gates))


def _look_sheet(path, times, frames, rows, cols=6, tw=320):
    th = int(round(tw * frames[0].shape[0] / frames[0].shape[1]))
    nr = math.ceil(len(frames) / cols)
    S = Image.new("RGB", (cols * tw, nr * (th + 30)), "black"); d = ImageDraw.Draw(S)
    for i, (t, f, r) in enumerate(zip(times, frames, rows)):
        x = (i % cols) * tw; y = (i // cols) * (th + 30)
        S.paste(Image.fromarray(f).resize((tw, th), Image.BILINEAR), (x, y + 30))
        d.text((x + 4, y + 2), f"{t:7.2f}s {'LIGHT' if r['Ymean'] > 128 else 'dark'} p95 {r['p95']:.0f} std {r['Ystd']:.0f}", fill="yellow")
        d.text((x + 4, y + 15), f"fill {r['fill']:.2f} bleed {r['bleed']:.2f} soft {r['soft']:.2f} col {r['colourful']:.0f}", fill="white")
    S.save(path)


def print_look(res):
    m = res['metrics']; R = res['reference']; D = res['demo_v1']
    print(f"look  {res['video']}  {res['start']:.2f}-{res['end']:.2f}s  {m['n_samples']} samples every {m['step_s']} s ({m['n_dark']} dark)")
    print(f"{'metric':36s} {'this':>8s} {'ref[M]':>8s} {'demo v1':>8s}")
    for key, lab in (('dark_p50', 'luma p50, dark samples'), ('dark_p95', 'luma p95, dark samples'), ('dark_p99', 'luma p99, dark samples'),
                     ('dark_ystd', 'luma std, dark samples'), ('ystd', 'luma std, all samples'), ('sep', 'content/bg separation'),
                     ('fill_med', 'fill, median'), ('fill_share', 'share fill >= 0.40'), ('bleed_share', 'share bleed >= 0.10'),
                     ('soft_share', 'share soft >= 0.05 (DOF/blur)'), ('light_share', 'share light samples'),
                     ('flips_per_10s', 'light/dark flips per 10 s'), ('colourful_med', 'colourfulness, median'),
                     ('colourful_share', 'share colourfulness >= 40'), ('glow_share_dark', 'dark samples with glow >= 2 %'),
                     ('struct_med', 'struct (density), median'), ('detail_med', 'detail (edge px), median'),
                     ('offset_share', 'share centroid offset > 0.10'), ('change_norm', 'change per 0.5 s / Ystd'),
                     ('iou_change_share', 'share layout change > 0.3 per 0.5 s')):
        print(f"{lab:36s} {_fmt(m.get(key)):>8s} {_fmt(R.get(key)):>8s} {_fmt(D.get(key)):>8s}")
    fr = [r for r in res['frozen'] if r['dur'] >= 0.5]
    print(f"\nfrozen runs >= 0.5 s: " + ('none' if not fr else ''))
    for r in fr:
        print(f"  {r['t0']:6.2f}-{r['t1']:6.2f}s {r['dur']:4.2f}s ({r['frames']} f){'  [end card]' if r['endcard'] else ''}")
    for c in res['caps']:
        print(f"\ncap @{c['t']:.2f}s box {c['box']}: cap {c['cap_pct_h']:.1f} % H, ink {c['ink_pct_h']:.1f} % H ({c['polarity']} text)"
              f"  [message >= 3.5 % H; UI close-up 4-8 % H]")
    _print_gates(res)


def _parse_cap(s):
    m = re.match(r"^\s*([\d.]+)\s*[:@]\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?::\s*(light|dark))?\s*$", s)
    if not m:
        raise SystemExit(f"--cap needs T:x0,y0,x1,y1[:light|dark], got {s!r}")
    return dict(t=float(m.group(1)), box=tuple(float(m.group(k)) for k in range(2, 6)), polarity=m.group(6))


def cmd_look(a):
    caps = [_parse_cap(c) for c in (a.cap or [])]
    res = look_check(a.video, a.start, a.end, a.gate, a.set, a.endcard_from, a.step, caps, a.sheet, a.acts)
    if a.json:
        print(json.dumps(res, indent=1, default=_json_default))
    else:
        print_look(res)
    sys.exit(1 if res['verdict'] == 'FAIL' else 0)


# =====================================================================================================
# SPLIT: how finely local animation is split, independent of the camera (port of gap2/split split.py,
# coverage.py and the gate tables; numerics unchanged).  Spec: gap2/spec REPORT §2.1-§2.3, §4.5.
#  1. camera removal: per-pair similarity + gain/bias (gm fit above) and the border-ROI fit; residual over a
#     ~1/30 s step (k = round(fps/30) frames, pairs composed); the best of gm / border / identity (/0.7) per step.
#  2. residual per 10 px cell (32x18 at 320x180) after a per-cell best shift (slack follows the camera) + 1 LK step.
#  3. thresholds: max(2, 3 x median cell residual) x (1 + 0.5 x camera px), texture floor 3 x beta_t x G_cell.
#  4. hysteresis regions, tracked; an onset = a strong region after >= 0.10 s calm (or a jump) that is not the
#     leading edge of something already moving; same-wave pieces (<= 1 step, <= 4 cells) merge.
#  5. masks: cuts (plan shots or the cut detector), bad pairs (ncc < 0.5 or cut pairs), whips (> 6 %W per 1/30 s).
#  6. events kept when they live >= 0.10 s or reach >= 8 cells.
# =====================================================================================================
SPLIT_PAR = dict(cell=10, slack=1, thr_abs=2.0, thr_k=3.0, tcalm=0.10, jump=2.5, prop_ratio=0.6, whip=6.0,
                 search=40, hi=2.0, min_dur=0.1, min_cells=8, gamma=1.0, smax=8, lam=0.5, kappa=3.0, preblur=2, touch=2,
                 dup_carry=0.05, burst_gap=0.30, big=0.10)
SPLIT_GMIN = 3.0           # content cell: blurred gradient > 3 in >= 30 % of a shot's valid frames (coverage.py)
SPLIT_DEAD_RUN_S = 0.5     # G6: in-shot time inside runs without a live local animation longer than this
# reference medians (28 segments, 4 channels) and v2 (taskloop-teaser-v2.mp4) [M split §5, spec §0.1, §2.2]
SPLIT_REF = dict(onsets_per_s=6.63, conc_mean=1.92, conc_ge1=0.66, conc_ge3=0.32, pps10=2.23, activity=0.064,
                 content=0.32, dead=0.34, dead_run_share=0.13, longest_dead_s=0.83)
SPLIT_V2 = dict(onsets_per_s=3.68, conc_mean=0.73, conc_ge1=0.39, conc_ge3=0.085, pps10=0.79, activity=0.022,
                content=0.46, dead=0.61, dead_run_share=0.36, longest_dead_s=2.37)
# gate -> (threshold, level). level "core" = one of G1-G5 (pass >= core_min of them), "fail" = must pass,
# "warn" = reported only. Reference pass counts of 28: G1 26, G2 25, G3 23, G4 24, G5 24, core 23, G6 25, G7 25.
SPLIT_GATES = {"teaser": dict(G1=(0.10, "core"), G2=(1.0, "core"), G3=(4.5, "core"), G4=(1.2, "core"), G5=(0.03, "core"),
                              G6=(0.25, "fail"), G7=(0.55, "warn"), longest_dead=(1.3, "fail"), core_min=(4, "n"))}
# The verdict counts only for a declared montage (--montage, or shots with "kind": "montage" in --plan). Everywhere else the
# numbers are a report: 14 of 15 professional films fail these gates, a calm film is supposed to.
SPLIT_GATES["single-shot"] = dict(SPLIT_GATES["teaser"])
SPLIT_GATE_DEF = [("G1", "conc_ge3", ">=", "share of time with >= 3 live local animations"),
                  ("G2", "conc_mean", ">=", "mean concurrent local animations"),
                  ("G3", "onsets_per_s", ">=", "onsets/s"),
                  ("G4", "pps10", ">=", "pps10 = onsets/s / (10 x content share), pooled"),
                  ("G5", "activity", ">=", "content activity per frame"),
                  ("G6", "dead_run_share", "<=", f"in-shot time inside dead runs > {SPLIT_DEAD_RUN_S} s"),
                  ("G7", "dead", "<=", "time with no local animation"),
                  ("longest_dead", "longest_dead_s", "<=", "longest dead run, s (aim <= 0.8, ref median 0.83)")]


def _sp_compose(p1, p2):
    """p = (a, b, tx, ty, g, o) for frame0->frame1 then frame1->frame2 ; returns frame0->frame2."""
    a1, b1, x1, y1, g1, o1 = p1; a2, b2, x2, y2, g2, o2 = p2
    a = a2 * a1 - b2 * b1; b = a2 * b1 + b2 * a1
    tx = a2 * x1 - b2 * y1 + x2; ty = b2 * x1 + a2 * y1 + y2
    return (a, b, tx, ty, g2 * g1, g2 * o1 + o2)


def _sp_corner_disp(p, W, H):
    a, b, tx, ty = p[:4]
    m = 0.0
    for cx, cy in ((W / 2, H / 2), (-W / 2, H / 2), (W / 2, -H / 2), (-W / 2, -H / 2)):
        dx = (a - 1) * cx - b * cy + tx; dy = b * cx + (a - 1) * cy + ty
        m = max(m, float(np.hypot(dx, dy)))
    return m / W * 100


def _sp_warp_prev(prev, p):
    """prev content moved into cur's frame: out(y) = g*prev(W^-1 y) + o ; returns out, valid."""
    h, w = prev.shape
    a, b, tx, ty, g, o = p
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    X = x - (w - 1) / 2 - tx; Y = y - (h - 1) / 2 - ty
    det = a * a + b * b
    Xi = (a * X + b * Y) / det; Yi = (-b * X + a * Y) / det
    v, ok = _sample(prev, Xi + (w - 1) / 2, Yi + (h - 1) / 2)
    return g * v + o, ok


def _sp_cell_mean(img, c):
    h, w = img.shape
    return img[:h // c * c, :w // c * c].reshape(h // c, c, w // c, c).mean(axis=(1, 3))


def _sp_residual_cells(prev_b, cur_b, p, cell=10, slack=1, lk=True):
    """(r [gh,gw], cell_valid, pw); best integer shift per cell within its slack, then one LK step (|u| <= 1 px)."""
    pw, ok = _sp_warp_prev(prev_b, p)
    h, w = cur_b.shape
    gh, gw = h // cell, w // cell
    hh, ww = gh * cell, gw * cell
    S = np.broadcast_to(np.asarray(slack, int), (gh, gw))
    smax = int(S.max())
    curp = np.pad(cur_b, smax, mode='edge')
    best = np.full((gh, gw), np.inf, np.float32); bdx = np.zeros((gh, gw), int); bdy = np.zeros((gh, gw), int)
    for dy in range(-smax, smax + 1):
        for dx in range(-smax, smax + 1):
            rr = max(abs(dx), abs(dy))
            sh = curp[smax + dy:smax + dy + h, smax + dx:smax + dx + w]
            r = _sp_cell_mean(np.abs(sh - pw), cell)
            m = (r < best) & (S >= rr)
            best[m] = r[m]; bdx[m] = dx; bdy[m] = dy
    if lk:
        ones = np.ones((cell, cell), int)
        Y, X = np.mgrid[0:hh, 0:ww]
        sh = curp[Y + smax + np.kron(bdy, ones), X + smax + np.kron(bdx, ones)]
        pwc = pw[:hh, :ww]
        gy, gx = np.gradient(pwc)
        e = sh - pwc
        Gxx = _sp_cell_mean(gx * gx, cell); Gxy = _sp_cell_mean(gx * gy, cell); Gyy = _sp_cell_mean(gy * gy, cell)
        bx = _sp_cell_mean(gx * e, cell); by = _sp_cell_mean(gy * e, cell)
        dd = Gxx * Gyy - Gxy * Gxy + 1e-3 + 0.05 * (Gxx + Gyy) ** 2
        ux = np.clip((Gyy * bx - Gxy * by) / dd, -1, 1); uy = np.clip((Gxx * by - Gxy * bx) / dd, -1, 1)
        onesf = np.ones((cell, cell), np.float32)
        ec = e - gx * np.kron(ux, onesf) - gy * np.kron(uy, onesf)
        best = np.minimum(best, _sp_cell_mean(np.abs(ec), cell))
    cv = _sp_cell_mean(ok.astype(np.float32), cell) > 0.95
    return best, cv, pw


def _sp_cell_disp(p, H, W, cell):
    """per-cell displacement (px) of the global transform at cell centres."""
    a, b, tx, ty = p[:4]
    gh, gw = H // cell, W // cell
    yc = (np.arange(gh) + 0.5) * cell - H / 2; xc = (np.arange(gw) + 0.5) * cell - W / 2
    X, Y = np.meshgrid(xc, yc)
    dx = (a - 1) * X - b * Y + tx; dy = b * X + (a - 1) * Y + ty
    return np.hypot(dx, dy)


_NB8 = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def _sp_components(mask):
    gh, gw = mask.shape
    lab = np.zeros(mask.shape, np.int32)
    comps = []
    for i0, j0 in zip(*np.nonzero(mask)):
        if lab[i0, j0]:
            continue
        n = len(comps) + 1
        st = [(i0, j0)]; lab[i0, j0] = n; cells = []
        while st:
            i, j = st.pop(); cells.append((i, j))
            for di, dj in _NB8:
                a, b = i + di, j + dj
                if 0 <= a < gh and 0 <= b < gw and mask[a, b] and not lab[a, b]:
                    lab[a, b] = n; st.append((a, b))
        comps.append(cells)
    return comps, lab


def _sp_dilate(m, it=1):
    out = m.copy()
    for _ in range(it):
        p = np.pad(out, 1)
        o2 = np.zeros_like(out)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                o2 |= p[1 + di:1 + di + out.shape[0], 1 + dj:1 + dj + out.shape[1]]
        out = o2
    return out


def _sp_cells_to_px(cells_mask, c, shape):
    out = np.zeros(shape, bool)
    kk = np.kron(cells_mask.astype(np.uint8), np.ones((c, c), np.uint8)).astype(bool)
    h, w = min(shape[0], kk.shape[0]), min(shape[1], kk.shape[1])
    out[:h, :w] = kk[:h, :w]
    return out


def _sp_sad_shift(cur, pw, mask, dx, dy):
    """mean |cur(x) - pw(x - d)| over mask pixels whose source is inside the frame."""
    h, w = cur.shape
    ys, xs = np.nonzero(mask)
    sy = ys - dy; sx = xs - dx
    ok = (sy >= 0) & (sy < h) & (sx >= 0) & (sx < w)
    if ok.sum() < 0.3 * len(ys):
        return np.inf
    return float(np.abs(cur[ys[ok], xs[ok]] - pw[sy[ok], sx[ok]]).mean())


def _sp_sad_shift_src(cur, pw, mask, src, dx, dy, minsrc=0.5):
    """like _sp_sad_shift but the source pixels (x - d) must lie mostly inside src (bool px mask)."""
    h, w = cur.shape
    ys, xs = np.nonzero(mask)
    sy = ys - dy; sx = xs - dx
    ok = (sy >= 0) & (sy < h) & (sx >= 0) & (sx < w)
    if ok.sum() < 0.3 * len(ys):
        return np.inf
    if src[sy[ok], sx[ok]].mean() < minsrc:
        return np.inf
    return float(np.abs(cur[ys[ok], xs[ok]] - pw[sy[ok], sx[ok]]).mean())


def _sp_prop_search(cur, pw, mask, src, R):
    """translation v (|v| <= R px) that best explains the comp content (mask) as content moved from src -> (dx, dy, sad)."""
    def dn(img, f):
        h, w = img.shape
        return img[:h // f * f, :w // f * f].reshape(h // f, f, w // f, f).mean(axis=(1, 3))
    f = 4
    cd = dn(cur, f); pd = dn(pw, f); md = dn(mask.astype(np.float32), f) > 0.5; sd = dn(src.astype(np.float32), f) > 0.25
    cands = [(0, 0)]
    if md.sum() >= 2:
        r = int(np.ceil(R / f)); scores = []
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                scores.append((_sp_sad_shift_src(cd, pd, md, sd, dx, dy), dx * f, dy * f))
        scores.sort()
        cands = [(x, y) for sc, x, y in scores[:3] if np.isfinite(sc)] or [(0, 0)]
    best = (0, 0, np.inf)
    for cx, cy in cands:
        rr = f if md.sum() >= 2 else min(R, 6)
        for dy in range(cy - rr, cy + rr + 1):
            for dx in range(cx - rr, cx + rr + 1):
                s_ = _sp_sad_shift_src(cur, pw, mask, src, dx, dy)
                if s_ < best[2]:
                    best = (dx, dy, s_)
    return best


def split_analyze(gray, fps, P, dup, pair_ok, shot_of, par=None, keep_maps=True, cam_moving=None, Palt=None):
    """gray [n,H,W] float32; P [n,6] per-pair (s, rot_deg, tx, ty, g, o) for pair (i-1, i) (row 0 unused);
    Palt: extra candidate per-pair tracks (border-ROI fit); identity is always a candidate.
    dup [n] bool; pair_ok [n] bool; shot_of [n] int (-1 = excluded frame). Returns per-frame arrays and events."""
    q = dict(SPLIT_PAR); q.update(par or {})
    n, H, W = gray.shape
    c = q['cell']; gh, gw = H // c, W // c
    k = max(1, int(round(fps / 30.0)))
    dt = 1.0 / fps
    gb = [_blur(g) for g in gray]
    for _ in range(int(q['preblur']) - 1):
        gb = [_blur(g) for g in gb]
    GC = np.zeros((n, gh, gw), np.float32)
    for t in range(n):
        gy_, gx_ = np.gradient(gb[t]); GC[t] = _sp_cell_mean(np.hypot(gx_, gy_), c)
    R = np.full((n, gh, gw), np.nan, np.float32)
    CV = np.zeros((n, gh, gw), bool)
    valid = np.zeros(n, bool)
    cdisp = np.full(n, np.nan)
    choice = np.full(n, -1, np.int8)
    DSP = np.zeros((n, gh, gw), np.float32)
    pws = {}
    duprun = 0
    tracks = [P] + list(Palt or [])
    for t in range(k, n):
        duprun = duprun + 1 if dup[t] else 0
        if shot_of[t] < 0 or shot_of[t - k] != shot_of[t] or not all(pair_ok[t - k + 1:t + 1]):
            continue
        if dup[t] and duprun * dt <= q['dup_carry'] + 1e-6 and valid[t - 1]:
            R[t] = R[t - 1]; CV[t] = CV[t - 1]; DSP[t] = DSP[t - 1]; valid[t] = True; cdisp[t] = cdisp[t - 1]; choice[t] = choice[t - 1]
            if t - 1 in pws:
                pws[t] = pws[t - 1]
            continue
        cands = []
        for T in tracks:
            p = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0)
            for i in range(t - k + 1, t + 1):
                s, rot, tx, ty, g, o = T[i]
                if not np.isfinite(s):
                    p = None; break
                p = _sp_compose(p, (s * np.cos(np.radians(rot)), s * np.sin(np.radians(rot)), tx, ty, g, o))
            if p is not None:
                cands.append(p)
        best = None
        for ci, p in enumerate(cands + [(1.0, 0.0, 0.0, 0.0, 1.0, 0.0)]):
            r, cv, pw = _sp_residual_cells(gb[t - k], gb[t], p, c, q['slack'])
            vv = r[cv]
            sc = float(np.percentile(vv, 60)) if len(vv) > 20 else np.inf
            if ci == len(cands):          # identity: only if clearly better (camera fit pulled by local animation)
                sc = sc / 0.7
            if best is None or sc < best[0]:
                best = (sc, ci, p, r, cv, pw)
        sc, ci, p, r, cv, pw = best
        cdisp[t] = _sp_corner_disp(p, W, H) * (30.0 * k / fps)   # %W per 1/30 s
        if cdisp[t] > q['whip']:
            continue
        if q['gamma'] > 0:     # camera-proportional slack: local deviations < gamma x camera displacement are model error
            S = np.clip(1 + np.ceil(q['gamma'] * _sp_cell_disp(p, H, W, c)), 1, q['smax']).astype(int)
            if S.max() > q['slack']:
                r, cv, pw = _sp_residual_cells(gb[t - k], gb[t], p, c, np.maximum(S, q['slack']))
        R[t] = r; CV[t] = cv; valid[t] = True; choice[t] = ci
        DSP[t] = _sp_cell_disp(p, H, W, c)
        pws[t] = (t - k, t, p)
    vals = R[valid][CV[valid]]
    noise = float(np.median(vals)) if len(vals) else 0.0
    thr = max(q['thr_abs'], q['thr_k'] * noise)
    thr_hi = q['hi'] * thr
    # ---------------- tracking ----------------
    ncalm = q['tcalm']
    calm = np.zeros((gh, gw))
    rhist = []
    label = np.zeros((gh, gw), np.int32)
    act_prev = np.zeros((gh, gw), bool)
    events = []
    LAB = np.zeros((n, gh, gw), np.int32) if keep_maps else None
    conc = np.zeros(n, np.int32); nreg = np.zeros(n, np.int32); actfrac = np.zeros(n)
    nlab = 0
    ev_f = {}
    last_shot = None; gap = 0
    for t in range(n):
        if not valid[t]:
            gap += 1
            continue
        if shot_of[t] != last_shot:
            # new shot: everything starts calm -> pieces animating from the first frames of a shot count as onsets
            calm[:] = ncalm; rhist = []; act_prev[:] = False; label[:] = 0
        elif gap * dt >= ncalm - 1e-6:
            # long in-shot mask (whip / bad fit): state unknown, nothing is onset-eligible until observed calm
            calm[:] = 0; rhist = []; act_prev[:] = False; label[:] = 0
        last_shot = shot_of[t]; gap = 0
        r = R[t]; cv = CV[t]
        scale = 1 + q['lam'] * DSP[t]
        G = GC[t]
        tex = cv & (G > max(np.median(G[cv]) if cv.any() else 0, 1.0))
        beta = float(np.median(r[tex] / G[tex])) if tex.sum() >= 20 else 0.0
        floor = q['kappa'] * beta * G
        weak = (r > np.maximum(thr * scale, floor)) & cv
        strong = (r > np.maximum(thr_hi * scale, floor)) & cv
        act = np.zeros_like(weak)
        wc, wl = _sp_components(weak)
        for qi, cells in enumerate(wc):
            m = wl == qi + 1
            if (m & strong).any() or (m & act_prev).any():
                act |= m
        rmax = np.max(np.stack(rhist), 0) if rhist else np.full((gh, gw), np.inf)
        el_calm = act & (calm >= ncalm - 1e-6)
        el_jump = act & act_prev & (r > q['jump'] * rmax) & (r > 2 * thr)
        elig = el_calm | el_jump
        running = act & act_prev & ~elig
        comps, _ = _sp_components(elig)
        comps.sort(key=len, reverse=True)
        pend = []
        newlab = label.copy()
        newlab[~act & (calm + dt >= ncalm)] = 0
        for cells in comps:
            cm = np.zeros((gh, gw), bool)
            for (i, j) in cells:
                cm[i, j] = True
            touch = _sp_dilate(cm, int(q['touch'])) & running
            is_new = True
            ratio = None
            if not strong[cm].any():
                # weak onset (halo / blur tail / glow edge): never a new event; joins the region it is connected to
                _, al = _sp_components(act)
                ids = np.unique(al[cm]); ids = ids[ids > 0]
                ls = label[np.isin(al, ids) & ~cm]; ls = ls[ls > 0]
                lab_in = int(np.bincount(ls).argmax()) if len(ls) else 0
                for (i, j) in cells:
                    newlab[i, j] = lab_in
                continue
            near = _sp_dilate(cm, int(np.ceil(q['search'] / c))) & act_prev
            if touch.any():
                ls = label[touch]; ls = ls[ls > 0]
                young = [l for l in set(ls.tolist()) if t - ev_f.get(l, -10 ** 9) <= k]
                if young:          # same onset wave (within 1/30 s of a touching event's onset)
                    lab_in = max(young, key=lambda l: (ls == l).sum())
                    is_new = False; ratio = -1.0
                if not is_new:
                    for (i, j) in cells:
                        newlab[i, j] = lab_in
            if is_new and near.any() and t in pws:
                # leading edge of something already moving? (content of the comp = content moved from prev-active cells)
                fa, fb, pp = pws[t]
                cur = gb[fb]; pw = _sp_warp_prev(gb[fa], pp)[0]
                mpx_c = _sp_cells_to_px(cm, c, cur.shape)
                src = _sp_cells_to_px(_sp_dilate(act_prev), c, cur.shape)
                dx, dy, s1 = _sp_prop_search(cur, pw, mpx_c, src, q['search'])
                s0 = _sp_sad_shift(cur, pw, mpx_c, 0, 0)
                ratio = s1 / max(s0, 1e-6)
                if ratio <= q['prop_ratio']:
                    is_new = False
                    sh_i = int(np.round(dy / c)); sh_j = int(np.round(dx / c))
                    ls = []
                    for (i, j) in cells:
                        a_, b_ = i - sh_i, j - sh_j
                        for di in (-1, 0, 1):
                            for dj in (-1, 0, 1):
                                if 0 <= a_ + di < gh and 0 <= b_ + dj < gw and label[a_ + di, b_ + dj] > 0:
                                    ls.append(label[a_ + di, b_ + dj])
                    lab_in = int(np.bincount(ls).argmax()) if ls else 0
                    for (i, j) in cells:
                        newlab[i, j] = lab_in
            if is_new:
                pend.append(dict(cm=cm.copy(), cells=cells, touch=bool(touch.any()), ratio=ratio))
        # simultaneous new pieces closer than `touch` cells (transitively) are one piece; a new piece within
        # search/cell cells of an event born less than one step ago joins it (same onset wave)
        if pend:
            npd = len(pend)
            par_ = list(range(npd))

            def fnd(x):
                while par_[x] != x:
                    par_[x] = par_[par_[x]]; x = par_[x]
                return x
            dms = [_sp_dilate(p_['cm'], int(q['touch'])) for p_ in pend]
            for i1 in range(npd):
                for i2 in range(i1 + 1, npd):
                    if (dms[i1] & pend[i2]['cm']).any():
                        par_[fnd(i1)] = fnd(i2)
            groups = {}
            for i1 in range(npd):
                groups.setdefault(fnd(i1), []).append(pend[i1])
            for g in groups.values():
                cmg = np.zeros((gh, gw), bool)
                for p_ in g:
                    cmg |= p_['cm']
                dmy = _sp_dilate(cmg, int(np.ceil(q['search'] / c)))
                yl = np.unique(label[dmy & (label > 0)])
                yl = [l for l in yl.tolist() if t - ev_f.get(l, -10 ** 9) <= k]
                if yl:
                    newlab[cmg] = yl[0]
                    continue
                nlab += 1
                ev_f[nlab] = t
                newlab[cmg] = nlab
                ii, jj = np.nonzero(cmg)
                events.append(dict(id=nlab, f=t, shot=int(shot_of[t]), cells=int(cmg.sum()), area=float(cmg.sum()) / (gh * gw),
                                   bbox=[int(jj.min()), int(ii.min()), int(jj.max()), int(ii.max())],
                                   kind='jump' if el_jump[ii, jj].all() else 'calm', touch=any(p_['touch'] for p_ in g),
                                   rmax=float(r[ii, jj].max()), ratio=g[0]['ratio'], parts=len(g),
                                   cam=bool(cam_moving[t]) if cam_moving is not None else None))
        label = newlab
        label[~act & (calm + dt >= ncalm)] = 0
        live = np.unique(label[act]); live = live[live > 0]
        conc[t] = len(live)
        cmp_all, _ = _sp_components(act)
        nreg[t] = len(cmp_all)
        actfrac[t] = act.mean()
        if keep_maps:
            LAB[t] = np.where(act, label, 0)
        calm[act] = 0
        calm[~act] += dt
        rhist.append(r)
        if len(rhist) > max(1, int(round(ncalm * fps))):
            rhist.pop(0)
        act_prev = act
    return dict(choice=choice, fps=fps, k=k, noise=noise, thr=thr, thr_hi=thr_hi, valid=valid, LAB=LAB, conc=conc, nreg=nreg,
                actfrac=actfrac, events=events, cdisp=cdisp, grid=(gh, gw), GC=GC)


# per-shot thin split (WARN, report only; the video-level gate passed demo r9 while its s4 read 1/5 and s5 0/5 core):
# a shot >= min_s with a dead run > dead_s that does not touch the shot's cuts (edge_s), or a mean concurrency < conc.
# Calibrated on the 18 calibrate clips (cut-detector shots; v3/polish/r10-tool/shotwarn_calib.py): 11 of 18 clips have
# no such shot and 30 of 37 shots >= 2 s pass (dead runs at the cuts warned too: 7 of 18 clips, 25 of 37 shots); r9 s4
# (concurrency 0.82, core 1/5) and s5 (0.62, a 0.92 s mid-shot dead run) warn, s3 passes. The 0.6 s / 0.9 bar sits a
# little above the reference median on purpose (finer splits read better); dead_s 0.7-0.8 would clear 12 of 18. A dead
# run that touches a cut (a hold into / out of the cut, an end-card hold) is listed, not warned. With --plan the camera
# lock windows label the runs. A quiet shot is information, not a fault.
SPLIT_SHOT = dict(min_s=2.0, dead_s=0.6, conc=0.9, edge_s=0.1)


def split_shot_warns(res, q=None):
    """per-shot thin-split rows of a split_measure() result (needs res['frames']) -> list of dicts (id, t0, t1, dur,
    conc, core, runs [{t0, t1, dur, edge, lock}], warn, why); also res['shot_warns']. Shots shorter than min_s are
    not judged."""
    q = dict(SPLIT_SHOT, **(q or {}))
    fr = res.get('frames')
    if not fr:
        res['shot_warns'] = []
        return []
    fps = res['fps']; st = res.get('start', 0.0)
    conc = np.asarray(fr['conc']); valid = np.asarray(fr['valid'], bool)
    locks = [L for L in ((res.get('proxy') or {}).get('locks') or [])]
    out = []
    for s in res['shots']:
        dur = s['t1'] - s['t0']
        if dur < q['min_s'] - 1e-9:
            continue
        runs, cur = [], None
        for i in range(s['f0'], min(s['f1'], len(conc))):
            if not valid[i]:
                continue
            if conc[i] == 0:
                if cur is None:
                    cur = [i, i, 0]
                cur[1] = i; cur[2] += 1
            elif cur:
                runs.append(cur); cur = None
        if cur:
            runs.append(cur)
        long = []
        for a, b, nfr in runs:
            d = nfr / fps
            if d <= q['dead_s'] + 1e-9:
                continue
            t0, t1 = st + a / fps, st + (b + 1) / fps
            edge = (t0 - s['t0'] <= q['edge_s'] + 1e-9) or (s['t1'] - t1 <= q['edge_s'] + 1e-9)
            lk = [L for L in locks if min(t1, L[2]) - max(t0, L[1]) >= 0.5 * (t1 - t0)]
            long.append(dict(t0=round(t0, 3), t1=round(t1, 3), dur=round(d, 3), edge=bool(edge),
                             lock=(f"{lk[0][3]} lock {lk[0][1]:.2f}-{lk[0][2]:.2f}s" if lk else None)))
        why = []
        for r in long:
            if not r['edge']:
                why.append(f"dead run {r['t0']:.2f}-{r['t1']:.2f}s ({r['dur']:.2f} s > {q['dead_s']})"
                           + (f" under the {r['lock']}: a lock is camera-still, not UI-dead" if r['lock'] else ""))
        c = s.get('conc_mean')
        if c is not None and np.isfinite(c) and c < q['conc']:
            why.append(f"concurrency {c:.2f} < {q['conc']}")
        out.append(dict(id=s['id'], t0=s['t0'], t1=s['t1'], dur=round(dur, 3), conc=c, core=s.get('core_pass'),
                        runs=long, warn=bool(why), why=why))
    res['shot_warns'] = out
    return out


def split_event_extents(res, win=0.2):
    """adds peak_area (first `win` s) and dur (s) to every event (needs the label maps)."""
    LAB = res['LAB']; fps = res['fps']; gh, gw = res['grid']
    n = LAB.shape[0]
    for e in res['events']:
        f0 = e['f']; f1 = min(n, f0 + int(round(win * fps)) + 1)
        a = (LAB[f0:f1] == e['id']).reshape(f1 - f0, -1).sum(1)
        e['peak_area'] = float(a.max() / (gh * gw))
        g = f0
        while g < n and (LAB[g] == e['id']).any():
            g += 1
        e['dur'] = (g - f0) / fps
    return res


def _sp_cam_moving(P, fps, W, valid_pair, shot_of, win=0.2):
    """CLEAR camera motion per frame (zoom >= 4.5 %/s or pan >= 3 %W/s or roll >= 3 deg/s, 0.2 s mean)."""
    n = len(P)
    z = np.log(np.clip(P[:, 0], 1e-3, None)) * fps * 100
    pan = np.hypot(P[:, 2], P[:, 3]) / W * 100 * fps
    rot = P[:, 1] * fps
    z[~valid_pair] = np.nan; pan[~valid_pair] = np.nan; rot[~valid_pair] = np.nan
    h = max(1, int(round(win * fps))) // 2
    out = np.zeros(n, bool)
    for i in range(n):
        lo, hi = max(0, i - h), min(n, i + h + 1)
        idx = [j for j in range(lo, hi) if shot_of[j] == shot_of[i]]
        zz = np.nanmean(z[idx]) if np.isfinite(z[idx]).any() else 0
        pp = np.nanmean(pan[idx]) if np.isfinite(pan[idx]).any() else 0
        rr = np.nanmean(rot[idx]) if np.isfinite(rot[idx]).any() else 0
        out[i] = abs(zz) >= 4.5 or pp >= 3.0 or abs(rr) >= 3.0
    return out


def split_keep_event(e, q=None):
    """drop flicker: events that live < min_dur s AND never exceed min_cells cells."""
    q = q or SPLIT_PAR
    return e.get('dur', 1.0) >= q['min_dur'] or e.get('peak_area', 1.0) * 576 >= q['min_cells']


def split_summarize(res, shot_of, q=None):
    """video-level onset / concurrency / burst statistics over the valid in-shot frames (split.summarize)."""
    q = dict(SPLIT_PAR, **(q or {}))
    big = q['big']; burst_gap = q['burst_gap']
    fps = res['fps']; valid = res['valid']; k = res['k']
    vt = valid.sum() / fps
    ev = [e for e in res['events'] if split_keep_event(e, q)]
    keep_ids = np.array(sorted(e['id'] for e in ev)) if ev else np.zeros(0, int)
    LAB = res['LAB']
    conc_all = np.array([len(np.intersect1d(np.unique(LAB[t][LAB[t] > 0]), keep_ids)) for t in range(len(LAB))])
    conc = conc_all[valid]
    res['conc_f'] = conc_all
    out = dict(valid_s=float(vt), n_events=len(ev), n_raw=len(res['events']), onsets_per_s=len(ev) / vt if vt > 0 else float('nan'),
               conc_med=float(np.median(conc)) if len(conc) else float('nan'),
               conc_mean=float(np.mean(conc)) if len(conc) else float('nan'),
               conc_p90=float(np.percentile(conc, 90)) if len(conc) else float('nan'),
               conc_ge1=float((conc >= 1).mean()) if len(conc) else float('nan'),
               conc_ge3=float((conc >= 3).mean()) if len(conc) else float('nan'),
               conc_ge6=float((conc >= 6).mean()) if len(conc) else float('nan'),
               noise=res['noise'], thr=res['thr'])
    if ev:
        pa = np.array([e['peak_area'] for e in ev]) * 100
        out['area_onset_med'] = float(np.median(np.array([e['area'] for e in ev]) * 100))
        out['area_peak_med'] = float(np.median(pa))
        out['big_share'] = float((pa >= big * 100).mean())
        cam = [e['cam'] for e in ev if e['cam'] is not None]
        out['onsets_cam_moving'] = float(np.mean(cam)) if cam else float('nan')
    by = {}
    for e in ev:
        by.setdefault(e['shot'], []).append((e['f'] / fps, e))
    bursts = []; beats_all = []
    for sh, lst in by.items():
        lst.sort(key=lambda x: x[0])
        beats = []
        for t, e in lst:
            if beats and t - beats[-1]['t1'] <= k / fps + 1e-6:
                beats[-1]['ev'].append(e); beats[-1]['t1'] = t
            else:
                beats.append(dict(t0=t, t1=t, ev=[e], shot=sh))
        beats_all += beats
        cur = [beats[0]]
        for b in beats[1:]:
            if b['t0'] - cur[-1]['t1'] <= burst_gap + 1e-9:
                cur.append(b)
            else:
                bursts.append(cur); cur = [b]
        bursts.append(cur)
    out['beats_per_s'] = len(beats_all) / vt if vt > 0 else float('nan')
    iois = []
    for b in bursts:
        iois += list(np.diff([x['t0'] for x in b]) * 60)
    nb = [sum(len(x['ev']) for x in b) for b in bursts]
    out['n_bursts'] = len(bursts)
    out['onsets_per_burst_med'] = float(np.median(nb)) if nb else float('nan')
    out['ioi60_med'] = float(np.median(iois)) if iois else float('nan')
    return out


def split_coverage(res, shot_of, keep_ids):
    """per shot: content share, coverage, activity and pieces per 10 % content (coverage.py; content = blurred
    gradient > SPLIT_GMIN in >= 30 % of the shot's valid frames)."""
    L = res['LAB']; valid = res['valid']; fps = res['fps']; G = res['GC']
    n = len(L); gh, gw = L.shape[1:]
    ks = set(int(x) for x in keep_ids)
    out = []
    for s in sorted(set(shot_of[:n].tolist()) - {-1}):
        fr_ = np.where((shot_of[:n] == s) & valid[:n])[0]
        if len(fr_) < 6:
            continue
        content = ((G[fr_] > SPLIT_GMIN).mean(0) >= 0.3)
        live = np.isin(L[fr_], keep_ids) if len(keep_ids) else np.zeros((len(fr_), gh, gw), bool)
        ever = live.any(0)
        nc = content.sum()
        cov = float((ever & content).sum() / nc) if nc else float('nan')
        act = float((live & content[None]).sum(axis=(1, 2)).mean() / nc) if nc else float('nan')
        nev = sum(1 for e in res['events'] if e['id'] in ks and e['shot'] == s)
        dur = len(fr_) / fps
        out.append(dict(shot=int(s), dur=dur, content=float(nc / (gh * gw)), coverage=cov, activity=act, events=nev,
                        pieces_per_10pct=nev / max(nc / (gh * gw) * 10, 1e-6)))
    return out


def split_dead_runs(conc, valid, shot_of, fps):
    """runs of valid in-shot frames with no live kept event (invalid frames are skipped, a shot change ends a run).
    Returns [(shot, f_first, f_last, frames)]."""
    runs = []; cur = None; last = None
    for i in range(len(conc)):
        if shot_of[i] < 0:
            if cur:
                runs.append(tuple(cur)); cur = None
            continue
        if shot_of[i] != last and cur:
            runs.append(tuple(cur)); cur = None
        last = shot_of[i]
        if not valid[i]:
            continue
        if conc[i] == 0:
            if cur is None:
                cur = [int(shot_of[i]), i, i, 0]
            cur[2] = i; cur[3] += 1
        elif cur:
            runs.append(tuple(cur)); cur = None
    if cur:
        runs.append(tuple(cur))
    return runs


def _split_pairs_chunk(chunk):
    """global estimate + border-ROI re-estimate for every consecutive pair of a chunk (worker; gm.run_pairs roi)."""
    H, W = chunk.shape[1:]
    _, borP = _roi_masks(H, W)
    pyr = [_pyramid(g) for g in chunk]
    hs = [_lhist(g) for g in chunk]
    out = []
    for i in range(1, len(chunk)):
        a, b = chunk[i - 1], chunk[i]
        d = gm_estimate(pyr[i - 1], pyr[i])
        d['mad'] = float(np.abs(a - b).mean()); d['hist'] = float(np.abs(hs[i] - hs[i - 1]).sum())
        d['ncc0'] = _ncc_plain(a, b)
        e = gm_estimate(pyr[i - 1], pyr[i], init=np.array(d['p'], float), masks=borP)
        d['bs'], d['btx'], d['bty'], d['bncc'] = e['s'], e['tx'], e['ty'], e['ncc']
        out.append(d)
    return out


def split_pairs(gray, workers=1, chunk=40):
    """cam_pairs() plus the border-ROI fit of every pair (bs, btx, bty, bncc)."""
    n = len(gray)
    if n < 2:
        raise ValueError("need at least 2 frames")
    jobs = [gray[k:min(k + chunk + 1, n)] for k in range(0, n - 1, chunk)]
    res = []
    for r in _pmap(_split_pairs_chunk, jobs, workers):
        res.extend(r)
    keys = ['s', 'rot', 'tx', 'ty', 'g', 'o', 'ncc', 'rfrac', 'cover', 'mad', 'hist', 'ncc0', 'bs', 'btx', 'bty', 'bncc']
    P = {k: np.array([d[k] for d in res], float) for k in keys}
    P['p'] = np.array([d['p'] for d in res], float)
    P['i'] = np.arange(1, n)
    return P


def _plan_t(v, F):
    if v is None:
        return 0.0
    if isinstance(v, str) and v.strip().endswith("f"):
        return float(v.strip()[:-1]) / F
    return float(v)


def split_plan_shots(plan_path):
    """[(id, t0, t1)] in plan seconds from a plan JSON (shot "start" + "dur", seconds or "Nf")."""
    with open(plan_path, encoding="utf-8") as f:
        P = json.load(f)
    F = (P.get("canvas") or [1920, 1080, 60])[2]
    out = []
    for s in P.get("shots", []):
        t0 = _plan_t(s.get("start", 0), F)
        out.append((str(s.get("id", len(out))), t0, t0 + _plan_t(s.get("dur", 0), F)))
    return out, F


def _sp_stats(conc, nev, fps):
    """onsets/s and concurrency of one frame set (conc = live kept events on its valid frames)."""
    vt = len(conc) / fps
    if not len(conc):
        return dict(valid_s=0.0, n_events=nev, onsets_per_s=float('nan'), conc_mean=float('nan'), conc_ge1=float('nan'),
                    conc_ge3=float('nan'), dead=float('nan'))
    return dict(valid_s=vt, n_events=nev, onsets_per_s=nev / vt, conc_mean=float(conc.mean()), conc_ge1=float((conc >= 1).mean()),
                conc_ge3=float((conc >= 3).mean()), dead=float((conc == 0).mean()))


def split_measure(video, start=0.0, end=None, plan=None, workers=None, width=320, par=None, gate='teaser'):
    """split metric of a render (no gates). plan: plan JSON path -> shot frames from the plan (else the cut
    detector; --gate single-shot without a plan = the whole clip is one shot) and the planned proxy (splitproxy.py)."""
    import time as _time
    t_start = _time.time()
    workers = default_workers() if workers is None else workers
    gray, info = read_gray(video, start, end, width)
    fps = info['fps']; n = len(gray)
    if n < 8:
        raise SystemExit(f"{video}: fewer than 8 frames decoded in [{start}, {end})")
    H, W = gray.shape[1:]
    P = split_pairs(gray, workers)
    b, jumps = cam_breaks(P, W)
    idx = P['i']
    Pa = np.zeros((n, 6)); Pb = np.full((n, 6), np.nan); dup = np.zeros(n, bool); pair_ok = np.ones(n, bool)
    Pa[idx] = np.stack([P['s'], P['rot'], P['tx'], P['ty'], P['g'], P['o']], 1)
    with np.errstate(divide='ignore', invalid='ignore'):
        okb = (P['bncc'] >= 0.6) & (np.abs(np.log(np.clip(P['bs'], 1e-3, None))) < 0.3)
    Pb[idx[okb]] = np.stack([P['bs'], P['rot'], P['btx'], P['bty'], P['g'], P['o']], 1)[okb]
    dup[idx] = P['mad'] < 0.3
    pair_ok[idx] = ~b & (P['ncc'] >= 0.5)
    pair_ok[0] = False
    shots = []
    if plan:
        pshots, _ = split_plan_shots(plan)
        for sid, t0, t1 in pshots:
            f0 = max(0, int(round((t0 - start) * fps))); f1 = min(n, int(round((t1 - start) * fps)))
            if f1 > f0:
                shots.append(dict(id=sid, f0=f0, f1=f1, t0=start + f0 / fps, t1=start + f1 / fps))
        src = f"plan ({len(shots)} shots)"
    elif gate == 'single-shot':
        shots = [dict(id="#0", f0=0, f1=n, t0=start, t1=start + n / fps)]
        src = "whole clip (single-shot)"
    else:
        flash = cam_flashes(P, b, jumps, gray)
        cs, _ = cam_shots(P, b, flash, fps, start)
        cs = [s for s in cs if s['f1'] - s['f0'] + 1 >= 3]       # 1-2 frame "shots" are transition frames: excluded
        shots = [dict(id=f"#{k}", f0=s['f0'], f1=s['f1'] + 1, t0=start + s['f0'] / fps, t1=start + (s['f1'] + 1) / fps)
                 for k, s in enumerate(cs)]
        src = f"cut detector ({len(shots)} shots)"
    shot_of = np.full(n, -1)
    for k, s in enumerate(shots):
        shot_of[s['f0']:s['f1']] = k
    camm = _sp_cam_moving(Pa, fps, W, pair_ok, shot_of)
    res = split_analyze(gray, fps, Pa, dup, pair_ok, shot_of, par=par, keep_maps=True, cam_moving=camm, Palt=[Pb])
    split_event_extents(res)
    summ = split_summarize(res, shot_of, q=par)
    q = dict(SPLIT_PAR, **(par or {}))
    kept = [e for e in res['events'] if split_keep_event(e, q)]
    keep_ids = np.array(sorted(e['id'] for e in kept), int)
    cov = split_coverage(res, shot_of, keep_ids)
    conc = res['conc_f']; valid = res['valid']
    runs = split_dead_runs(conc, valid, shot_of, fps)
    vf = max(int(valid.sum()), 1)
    long_runs = [r for r in runs if r[3] / fps > SPLIT_DEAD_RUN_S]
    longest = max(runs, key=lambda r: r[3]) if runs else None
    w = np.array([o['dur'] for o in cov]) if cov else np.zeros(0)

    def wm(key, rows=cov, ww=w):
        v = np.array([o[key] for o in rows], float); m = np.isfinite(v)
        return float((v[m] * ww[m]).sum() / ww[m].sum()) if m.any() else float('nan')
    content = wm('content')
    metrics = dict(summ)
    metrics.update(content=content, coverage=wm('coverage'), activity=wm('activity'),
                   pps10=(sum(o['events'] for o in cov) / w.sum() / max(content * 10, 1e-6)) if len(w) and w.sum() > 0 else float('nan'),
                   dead=1 - summ['conc_ge1'] if np.isfinite(summ['conc_ge1']) else float('nan'),
                   dead_run_share=sum(r[3] for r in long_runs) / vf,
                   longest_dead_s=(longest[3] / fps) if longest else 0.0,
                   longest_dead_at=([start + longest[1] / fps, start + (longest[2] + 1) / fps] if longest else None))
    shots_out = []
    for k, s in enumerate(shots):
        m = (shot_of == k) & valid
        nev = sum(1 for e in kept if e['shot'] == k)
        st = _sp_stats(conc[m], nev, fps)
        cv = next((o for o in cov if o['shot'] == k), None)
        srun = [r for r in runs if r[0] == k]
        st.update(id=s['id'], f0=s['f0'], f1=s['f1'], t0=s['t0'], t1=s['t1'], frames=s['f1'] - s['f0'],
                  content=cv['content'] if cv else float('nan'), coverage=cv['coverage'] if cv else float('nan'),
                  activity=cv['activity'] if cv else float('nan'),
                  pps10=(st['onsets_per_s'] / max(cv['content'] * 10, 1e-6)) if cv and st['valid_s'] > 0 else float('nan'),
                  dead_run_share=(sum(r[3] for r in srun if r[3] / fps > SPLIT_DEAD_RUN_S) / max(int(m.sum()), 1)) if m.any() else float('nan'),
                  longest_dead_s=max((r[3] for r in srun), default=0) / fps)
        shots_out.append(st)
    ev_out = [dict(f=e['f'], t=round(start + e['f'] / fps, 4), shot=shots[e['shot']]['id'] if 0 <= e['shot'] < len(shots) else None,
                   cells=e['cells'], area=round(e['area'], 4), peak_area=round(e['peak_area'], 4), dur=round(e['dur'], 3),
                   kind=e['kind'], cam_moving=e['cam'], keep=bool(split_keep_event(e, q))) for e in res['events']]
    out = dict(kind='split', video=video, start=start, end=end if end is not None else start + n / fps, fps=fps,
               analysis_size=[W, H], shots_from=src, plan=plan, metrics=metrics, reference=SPLIT_REF, v2=SPLIT_V2,
               shots=shots_out, events=ev_out,
               dead_runs=[dict(shot=shots[r[0]]['id'], t0=round(start + r[1] / fps, 3), t1=round(start + (r[2] + 1) / fps, 3),
                               dur=round(r[3] / fps, 3)) for r in long_runs],
               frames=dict(t=[round(start + i / fps, 4) for i in range(n)], shot=shot_of.tolist(), valid=valid.astype(int).tolist(),
                           conc=[int(x) for x in conc]))
    if plan:
        try:
            out['proxy'] = split_proxy_compare(plan, out, start, fps, n)
        except Exception as ex:      # the plan proxy needs plan.py; the render gate does not
            out['proxy'] = None; out['proxy_error'] = f"{type(ex).__name__}: {ex}"
    out['elapsed_s'] = round(_time.time() - t_start, 1)
    return out


def split_proxy_compare(plan_path, res, start, fps, n):
    """planned proxy (splitproxy.py) over the measured frames and the measured / proxy ratios (spec §2.3:
    calibration on cost_A 0.38 onsets, 0.32 concurrency, 0.12 share >= 3)."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import splitproxy
    tl = splitproxy.plan_timeline(plan_path)
    F = tl['F']
    conc_p = tl['conc']; onsets_p = tl['onsets']
    rows = []

    def prox(f_lo, f_hi):          # video frames [f_lo, f_hi) -> plan frames
        a = int(round((start + f_lo / fps) * F)); b = int(round((start + f_hi / fps) * F))
        a = max(0, a); b = min(len(conc_p), b)
        if b <= a:
            return None
        c = conc_p[a:b]
        no = sum(1 for f in onsets_p if a <= f < b)
        return dict(onsets_per_s=no / ((b - a) / F), conc_mean=float(c.mean()), conc_ge3=float((c >= 3).mean()),
                    no_motion=float((c == 0).mean()))

    def ratio(m, p):
        out = {}
        for k in ('onsets_per_s', 'conc_mean', 'conc_ge3'):
            mv, pv = m.get(k), (p or {}).get(k)
            out[k] = (mv / pv) if (p and pv and np.isfinite(mv) and pv > 0) else None
        return out
    for s in res['shots']:
        p = prox(s['f0'], s['f1'])
        rows.append(dict(id=s['id'], proxy=p, ratio=ratio(s, p)))
    pv = prox(0, n)
    return dict(shots=rows, video=dict(proxy=pv, ratio=ratio(res['metrics'], pv)),
                calibration=dict(onsets_per_s=0.38, conc_mean=0.32, conc_ge3=0.12, source='cost_A [M spec C7]'),
                locks=[list(L) for L in tl.get('locks', [])])


def split_gates(res, gate='teaser', sets=None, montage=False):
    """evaluate G1-G7 + longest dead run on a split_measure() result, in place. montage: True = the whole clip is a
    declared montage and is judged; else only the plan's montage shots are, the rest is a report (verdict REPORT).
    Pass rule: core (G1-G5) >= core_min AND every 'fail' gate (G6, longest_dead).
    sets: {'G3': 4.0, 'G7': 'fail', 'core_min': 3} or 'KEY=VALUE' strings."""
    if gate not in SPLIT_GATES:
        raise SystemExit(f"unknown --gate {gate!r}; use one of {', '.join(SPLIT_GATES)}")
    G = _apply_sets(SPLIT_GATES[gate], _parse_sets(sets) if isinstance(sets, list) else (sets or {}))
    gates = _split_gate_list(res['metrics'], G)
    res['gate'] = gate; res['gates'] = gates
    bad = lambda gs: any(g['status'] == 'FAIL' and g['level'] in ('fail', 'composite') for g in gs)   # noqa: E731
    ids = _montage_shots(res.get('plan')); judged = []
    res['verdict'] = ('FAIL' if bad(gates) else 'PASS') if montage else 'REPORT'
    if not montage:
        for g in gates:
            g['status'] = 'info' if g['status'] in ('PASS', 'FAIL', 'WARN') else g['status']
    for s in res['shots']:
        sg = _split_gate_list(s, G)
        if s['id'] in ids:
            s['montage'] = 'FAIL' if bad(sg) else 'PASS'; judged.append(s['montage'])
        s['marks'] = ''.join('P' if g['status'] == 'PASS' else ('-' if g['status'] in ('OFF', 'N/A') else '.')
                             for g in sg if g['name'] != 'core')
        s['core_pass'] = next(g['value'] for g in sg if g['name'] == 'core')
    if judged and not montage:
        res['verdict'] = 'FAIL' if 'FAIL' in judged else 'PASS'
    split_shot_warns(res)
    return res


def _montage_shots(plan):
    if not plan:
        return set()
    with open(plan, encoding='utf-8') as f:
        return {s.get('id') for s in json.load(f).get('shots', []) if s.get('kind') == 'montage'}


def _split_gate_list(m, G):
    gates = []
    for name, key, op, label in SPLIT_GATE_DEF:
        thr, level = G[name]
        g = _gate(name, m.get(key), op, thr, 'fail' if level == 'core' else level, label)
        g['level'] = level
        gates.append(g)
    core = [g for g in gates if g['level'] == 'core']
    npass = sum(g['status'] == 'PASS' for g in core)
    need = min(int(G['core_min'][0]), len(core))
    gates.insert(5, dict(name='core', label=f"core composite: >= {need} of G1-G5 ({len(core)} active)", value=npass, op='>=',
                         threshold=need, level='composite', status='PASS' if npass >= need else 'FAIL', note=''))
    return gates


def print_split(res):
    m = res['metrics']; R = res['reference']; V = res['v2']
    print(f"split  {res['video']}  {res['start']:.2f}-{res['end']:.2f}s  {res['fps']:.3f} fps  analysis "
          f"{res['analysis_size'][0]}x{res['analysis_size'][1]}  shots: {res['shots_from']}  ({res.get('elapsed_s', 0):.0f} s)")
    print(f"{'metric':40s} {'this':>8s} {'ref med':>8s} {'v2':>8s}")
    for key, lab in (('onsets_per_s', 'onsets/s'), ('conc_mean', 'concurrency, mean'), ('conc_ge1', 'concurrency, share >= 1'),
                     ('conc_ge3', 'concurrency, share >= 3'), ('pps10', 'pps10 (pooled)'), ('content', 'content share'),
                     ('activity', 'activity (content animating / frame)'), ('dead', 'dead share (no local animation)'),
                     ('dead_run_share', f'dead-run share (runs > {SPLIT_DEAD_RUN_S} s)'), ('longest_dead_s', 'longest dead run s')):
        print(f"{lab:40s} {_fmt(m.get(key), 3):>8s} {_fmt(R.get(key), 3):>8s} {_fmt(V.get(key), 3):>8s}")
    if m.get('longest_dead_at'):
        a, b = m['longest_dead_at']
        print(f"  longest dead run at {a:.2f}-{b:.2f}s; onsets/burst {_fmt(m.get('onsets_per_burst_med'), 1)}, "
              f"IOI {_fmt(m.get('ioi60_med'), 1)} f60, onsets while the camera moves {_fmt(m.get('onsets_cam_moving'))}")
    px = res.get('proxy') or {}
    pxs = {r['id']: r for r in px.get('shots', [])}
    print(f"\nshots ({len(res['shots'])}); marks = G1..G7,longest (P pass, . fail):")
    print("  id          t0-t1 s        valid  ons  ons/s  conc  >=1   >=3   pps10 activ  dead  drun  longest  marks     core"
          + ("   | proxy ons/s conc  >=3  | measured/proxy ons conc >=3" if px else ""))
    for s in res['shots']:
        line = (f"  {s['id'][:10]:10s} {s['t0']:6.2f}-{s['t1']:6.2f}  {s['valid_s']:5.2f} {s['n_events']:4d} {_fmt(s['onsets_per_s'], 2):>6s} "
                f"{_fmt(s['conc_mean'], 2):>5s} {_fmt(s['conc_ge1'], 2):>5s} {_fmt(s['conc_ge3'], 3):>5s} {_fmt(s['pps10'], 2):>5s} "
                f"{_fmt(s['activity'], 3):>5s} {_fmt(s['dead'], 2):>5s} {_fmt(s['dead_run_share'], 2):>5s} {s['longest_dead_s']:6.2f}s  "
                f"{s.get('marks', ''):9s} {s.get('core_pass', '-')}/5")
        r = pxs.get(s['id'])
        if r and r['proxy']:
            p, q = r['proxy'], r['ratio']
            line += (f"  | {p['onsets_per_s']:9.2f} {p['conc_mean']:5.2f} {p['conc_ge3']:4.2f}  | "
                     f"{_fmt(q['onsets_per_s'])} {_fmt(q['conc_mean'])} {_fmt(q['conc_ge3'])}")
        print(line + (f"  montage: {s['montage']}" if s.get('montage') else ''))
    if px:
        vp, vr = px['video']['proxy'], px['video']['ratio']
        if vp:
            print(f"  video proxy: onsets/s {vp['onsets_per_s']:.2f}, concurrency {vp['conc_mean']:.2f}, share >= 3 {vp['conc_ge3']:.2f}, "
                  f"no-motion {vp['no_motion']:.2f} -> measured/proxy {_fmt(vr['onsets_per_s'])} / {_fmt(vr['conc_mean'])} / "
                  f"{_fmt(vr['conc_ge3'])} (cost_A calibration 0.38 / 0.32 / 0.12)")
    elif res.get('proxy_error'):
        print(f"  plan proxy unavailable: {res['proxy_error']}")
    if res['dead_runs']:
        print(f"\ndead runs > {SPLIT_DEAD_RUN_S} s: " + ", ".join(f"{d['shot']} {d['t0']:.2f}-{d['t1']:.2f}s ({d['dur']:.2f}s)" for d in res['dead_runs']))
    print_shot_warns(res)
    print(f"\nmontage numbers ({res['gate']}; judged for a declared montage only); pass rule: core >= {next(g['threshold'] for g in res['gates'] if g['name'] == 'core')} of G1-G5 "
          f"AND G6 AND longest dead run:")
    for g in res['gates']:
        thr = '' if g['level'] == 'off' else f"{g['op']} {_fmt(g['threshold'])}"
        print(f"  {g['status']:4s}  {g['name']:13s} {_fmt(g['value'], 3):>8s}  {thr:10s} [{g['level']}]  {g['label']}")
    T = sum(s['t1'] - s['t0'] for s in res['shots']) or 1.0
    print(f"quiet-shot share (V1) {sum(s['t1'] - s['t0'] for s in res['shots'] if _quiet(s)) / T:.2f}  (>= {BAR['quiet']}: the film has calm shots)")
    print(f"VERDICT: {res['verdict']}" + ("  (no declared montage: nothing here is a fault)" if res['verdict'] == 'REPORT' else ''))


def _quiet(s):
    c = s.get('conc_mean')
    return c is None or not np.isfinite(c) or c < SPLIT_SHOT['conc']


def print_shot_warns(res):
    sw = res.get('shot_warns')
    if sw is None:
        sw = split_shot_warns(res)
    q = SPLIT_SHOT
    print(f"\nper-shot split (shots >= {q['min_s']:.0f} s; quiet: a still run > {q['dead_s']} s that does not touch a cut, or "
          f"concurrency < {q['conc']}): " + ("no shot measured" if not sw else
                                             f"{sum(1 for r in sw if r['warn'])} of {len(sw)} shots quiet"))
    for r in sw:
        edge = [x for x in r['runs'] if x['edge']]
        print(f"  {'quiet' if r['warn'] else 'full '} {r['id'][:10]:10s} {r['t0']:6.2f}-{r['t1']:6.2f}s  concurrency {_fmt(r['conc'])}  "
              f"core {r['core'] if r['core'] is not None else '-'}/5" + (f"  {'; '.join(r['why'])}" if r['why'] else "")
              + (f"  (hold at a cut: " + ", ".join(f"{x['t0']:.2f}-{x['t1']:.2f}s" for x in edge) + ")" if edge else ""))


def cmd_split(a):
    res = split_measure(a.video, a.start, a.end, a.plan, a.workers, gate=a.gate)
    split_gates(res, a.gate, a.set, a.montage)
    if a.json:
        txt = json.dumps(res, indent=1, default=_json_default)
        if a.json == '-':
            print(txt)
        else:
            with open(a.json, 'w', encoding='utf8') as f:
                f.write(txt)
    if a.json != '-':
        print_split(res)
    sys.exit(1 if res['verdict'] == 'FAIL' else 0)


# =====================================================================================================
# BAR: film-level checks of the senior bar on an mp4 (V1-V11), and the kit for a blind review.
# Limits measured on 10-27 professional films per check, AI films and beginner clips. A script sees faults and habits, not quality.
# =====================================================================================================
BAR = dict(quiet=0.25, flips_15s=2.0, hues=2, gapcv=0.35, gap_film_s=12.0, gap_read_s=40.0, rest_s=1.0, rest_black_s=0.6, black_s=1.0,
           empty_warn_s=0.3, empty_fail_s=0.5, flash_s=3, pan_sum_s=3.0, fast_run_s=5.0, hold_s=0.5, way=90.0)
REST_EN = 0.3          # mean change per 1/30 s (0-255) of a picture that rests; a ticking end card has 0.4-1.4
_LUT = np.where(np.arange(256) / 255 <= .04045, np.arange(256) / 255 / 12.92, ((np.arange(256) / 255 + .055) / 1.055) ** 2.4)


def _runs(m):
    out, s = [], None
    for i, x in enumerate(list(m) + [False]):
        if x and s is None:
            s = i
        if not x and s is not None:
            out.append((s, i)); s = None
    return out


def _strip(a, share=.85, T=6):
    """a: rows along one frame edge, columns inwards. Place (px from the edge) of a straight line along the edge, 0 = none."""
    d = a[:, 2:] - a[:, :-2]; s = np.maximum((d > T).mean(0), (d < -T).mean(0)); i = int(s.argmax())
    return i + 1 if s[i] >= share else 0


def film_read(v, start=0.0, end=None):
    """one pass over every decoded frame at 320 px: per-frame arrays used by the film checks."""
    info = ffprobe(v); F = info['fps']; W = 320; H = int(round(info['height'] * W / info['width'] / 2)) * 2
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.4f}"] + (["-t", f"{end - start:.4f}"] if end is not None else []) + \
          ["-i", v, "-vf", f"scale={W}:{H}:flags=area", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    k = {x: [] for x in ('d1', 'd2', 'act', 'gd', 'med', 'content', 'dark', 'hist', 'blk', 'strip')}; hues = []; prev = [None, None]; pg = None; i = 0
    ch, cw = H // 9, W // 16
    while True:
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3:
            break
        a = np.frombuffer(b, np.uint8).reshape(H, W, 3); s = a.astype(np.int16)
        Y = (a @ np.array([.2126, .7152, .0722], np.float32)).astype(np.float32)
        g = np.round(Y).astype(np.int16)
        for key, q in (('d1', prev[1]), ('d2', prev[0])):
            d = np.abs(s - q).max(2) if q is not None else None
            k[key].append(float(d.mean()) if d is not None else 0.0)
            if key == 'd1':
                k['act'].append(float((d > 25).mean()) if d is not None else 0.0)
        k['gd'].append(float(np.abs(g - pg).mean()) if pg is not None else 0.0)
        # content = pixels away from the median of their own cell: a plain or softly graded ground is empty
        c = g[:9 * ch, :16 * cw]; cm = np.median(c.reshape(9, ch, 16, cw).transpose(0, 2, 1, 3).reshape(9, 16, -1), 2)
        k['content'].append(float((np.abs(c - np.kron(cm, np.ones((ch, cw)))) > 10).mean()))
        k['strip'].append([_strip(e) for e in (g[:, :36], g[:, ::-1][:, :36], g.T[:, :36], g.T[:, ::-1][:, :36])])
        k['med'].append(float(np.median(Y))); k['dark'].append(float(Y.mean()) < 12)
        k['hist'].append(np.bincount((a // 43 @ np.array([36, 6, 1])).ravel(), minlength=216) / (W * H))
        L = _LUT[a[::2, ::2]] @ np.array([.2126, .7152, .0722]); h, w = L.shape
        k['blk'].append([L[y:y + h // 3, x:x + w // 3].mean() for y in range(0, h - h // 3 + 1, h // 6) for x in range(0, w - w // 3 + 1, w // 6)])
        if i % max(1, int(round(F / 2))) == 0:
            hues.append(hue_bins(a))
        prev = [prev[1], s]; pg = g; i += 1
    p.wait()
    out = {x: np.array(y) for x, y in k.items()}
    out.update(n=i, F=F, start=start, info=info, hues=hues)
    if i < 8:
        raise SystemExit(f"{v}: fewer than 8 frames decoded")
    return out


def film_facts(r):
    """cuts, holds, rest at the end, empty runs, flashes, gap CV of a film_read() result (times in s of the video)."""
    F, n, t0 = r['F'], r['n'], r['start']; st = 2 if F > 45 else 1; f = F / st
    en = r['d2'][::2].copy() if st == 2 else r['d1'].copy(); m = len(en)          # energy at 24-30 fps, as calibrated
    hd = np.r_[0, np.abs(np.diff(r['hist'][::st], axis=0)).sum(1) / 2]
    cut = [i for i in range(3, m - 4) if en[i] > 6 and hd[i] > .12
           and en[i] > 2.5 * max(np.median(np.r_[en[i - 3:i], en[i + 1:i + 4]]), .3)]
    cut = [c for j, c in enumerate(cut) if j == 0 or c - cut[j - 1] > 2]
    ec = en.copy()
    for c in cut:
        ec[c] = min(ec[c - 1], ec[c + 1])
    w = max(1, int(round(.12 * f))); sm = np.convolve(ec, np.ones(w) / w, 'same'); ref = max(np.percentile(sm, 95), 1e-6)
    empty = r['content'] < .0004; e2 = empty[::st][:m]; still = sm < max(.12 * ref, .8)       # .8: a slow floor camera
    cuts = []
    for c in cut:
        k = c * st
        k = k - 1 + int(np.argmax(r['d1'][k - 1:k + 1])) if st == 2 else k
        a, b = r['med'][k - 1], r['med'][k]
        z = 'dark>light' if a < WORLD_DARK and b > WORLD_LIGHT else 'light>dark' if a > WORLD_LIGHT and b < WORLD_DARK else ''
        ac = r['act']; near = (ac[max(k - 1, 0)], ac[min(k + 1, n - 1)])
        flood = min(near) > .15 and ac[k] < 1.6 * max(near)            # the change crosses the screen over several frames
        cuts.append(dict(t=t0 + k / F, f=int(k), before=float(ec[c - 3:c].max()), after=float(ec[c + 1:c + 4].max()), light=z, flood=bool(flood)))
    floods = [c for c in cuts if c['flood']]; cuts = [c for c in cuts if not c['flood']]
    bounds = sorted({0, m} | set(cut)); holds = []
    for a, b in _runs(still & ~e2):
        for x, y in zip(bounds, bounds[1:]):            # a cut inside a still stretch makes two pictures
            p, q = max(a, x), min(b, y)
            if (q - p) / f >= BAR['hold_s']:
                holds.append(dict(t0=t0 + p / f, t1=t0 + q / f, dur=(q - p) / f, mid=t0 + (p + q) / 2 / f))
    # the rest at the end: the last still picture that is not empty, before a black tail if there is one
    tail = m
    while tail > 0 and e2[tail - 1]:
        tail -= 1
    black = (m - tail) / f
    b = tail; lim = tail - int((1.0 if black > .2 else .12) * f)        # a fade to black may follow the rest
    while b > lim and b > 0 and en[b - 1] > REST_EN:
        b -= 1
    a = b
    while a > 0 and en[a - 1] <= REST_EN and not e2[a - 1]:
        a -= 1
    rest = (b - a) / f
    blank = [(t0 + a / F, (b - a) / F) for a, b in _runs(empty) if (b - a) / F > .1 and a > .3 * F and b < n - .3 * F]
    med = [float(np.median(r['med'][i:i + int(.25 * F)])) for i in range(0, n - int(.25 * F) + 1, max(1, int(.25 * F)))]
    flips = [t0 + i * int(.25 * F) / F for i in world_flips(med)]
    # flashes: pairs of opposite changes >= .10 of relative luminance, the darker side below .80, in a third x third of the screen
    best = (0, 0.0)
    for s in r['blk'].T:
        ex, sg, ev = s[0], 0, []
        for i in range(1, n):
            d = s[i] - ex
            if abs(d) >= .1 and min(s[i], ex) < .8 and sg != np.sign(d):
                ev.append(i); sg = np.sign(d); ex = s[i]
            elif sg:
                ex = max(ex, s[i]) if sg > 0 else min(ex, s[i])
        for j, i in enumerate(ev):
            k = sum(1 for z in ev[j:] if z - i <= F) // 2
            if k > best[0]:
                best = (k, t0 + i / F)
    gd = r['gd']; rep = [t0 + i / F for i in range(3, n - 2) if gd[i] < .02 and min(gd[i - 1], gd[i + 1]) > .6]
    slips = []
    for q, side in enumerate(('left', 'right', 'top', 'bottom')):
        e = r['strip'][:, q]
        slips += [(t0 + a / F, (b - a) / F, side) for a, b in _runs(e > 0) if b - a >= 3 and (b - a) / F <= .25 and e[a:b].max() <= 3 and a > 0 and b < n]
    return dict(slips=sorted(slips), floods=floods, T=n / F, fps=F, cuts=cuts, holds=holds, rest_s=rest, black_s=black, blank=blank, flips=flips, flash=best,
                repeats=rep, hues=hue_families(r['hues']), gapcv=_gap_cv(r))


def _gap_cv(r):
    """spread of the gaps between energy peaks (the metronome test; first 40 s, the detector the limit was measured with)."""
    F = r['F']; k = min(r['n'], int(BAR['gap_read_s'] * F)); g = r['d1'][1:k]; st = 1
    if len(g) > 40:
        rep = g < .05
        if np.mean(rep[:-1] != rep[1:]) > .28 and rep.mean() > .3:
            st = 2                                   # drawn on twos
    if F > 45:
        st = 2
    if st == 2:
        g = r['d2'][2:k:2]; F /= 2
    w = max(1, int(round(.12 * F))); gs = np.convolve(g, np.ones(w) / w, 'same'); q = int(.25 * F); ref = np.percentile(gs, 95)
    pk = [i for i in range(2, len(gs) - 2) if gs[i] == gs[max(0, i - q):i + q + 1].max() and gs[i] > .3 * ref]
    gp = np.diff(pk)
    return float(np.std(gp) / np.mean(gp)) if len(gp) > 2 else None


def _cam_speed(video, start, end, workers):
    """V8: seconds of constant pan (>= 10 %W/s, spread <= 12 %, runs >= 0.5 s), the longest run above 15 %W/s and its start;
    V10: the way of the picture in %W per 10 s, and the framings (rests of 0.3 s that lie 12 %W or more of travel apart)."""
    fr = camera_measure(video, start, end, workers, roi=False).get('_frames') or []
    if len(fr) < 20:
        return 0.0, 0.0, 0.0, 0.0, 0
    a = np.array([[float(x) for x in q[:7]] for q in fr]); sh, t, c = a[:, 0], a[:, 1], a[:, 6]; v = np.hypot(a[:, 3], a[:, 4])
    dt = float(np.median(np.diff(t))); tot, i, best = 0.0, 0, (0.0, 0.0)
    while i < len(t):
        j = i
        while j + 1 < len(t) and sh[j + 1] == sh[i] and v[i:j + 2].min() >= 10 and np.ptp(v[i:j + 2]) <= .12 * v[i:j + 2].mean():
            j += 1
        L = t[j] - t[i] + dt
        if L >= .5 and v[i] >= 10:
            tot += L; i = j
        i += 1
    for x, y in _runs(c > 15):
        for s in np.unique(sh[x:y]):
            z = np.nonzero(sh[x:y] == s)[0] + x; best = max(best, (float(t[z[-1]] - t[z[0]] + dt), float(t[z[0]])))
    d = np.minimum(np.diff(t, append=t[-1] + dt), .1); way = float(np.nan_to_num(c) @ d); acc, run, seen = 99.0, 0.0, 0
    for ci, di in zip(np.nan_to_num(c), d):
        if ci < 8:
            run += di
            if run >= .3 and acc >= 12:
                seen += 1; acc = 0.0
        else:
            run = 0.0; acc += ci * di
    return float(tot), best[0], best[1], way / float(d.sum()) * 10, seen


def read_need(L):
    """frames (60 fps) each line rests: 12 a word (0.2 s, as B21), at least 30. Lines that are whole within 12f of each other are read
    together: their words add up; two labels count as one word."""
    words = [len(str(e.get('text', '')).split()) / (2 if e.get('kind') == 'labels' else 1) for e in L]
    low = {'number': 45, 'last': 84}
    return [int(round(max(low.get(e.get('kind'), 30), 12 * sum(w for w, o in zip(words, L) if abs(o['at'] - e['at']) <= 12)))) for e in L]


def read_check(video, path):
    """V11. rows (level, text, what) for the lines of a NAME.reads.json: [{text, at, box: [[x, y, w, h] ...], kind, canvas}], x and y from
    the middle of the film, at = the frame on which the line is whole."""
    with open(path, encoding='utf-8-sig') as f:
        L = json.load(f)
    info = ffprobe(video); F = info['fps']; W = 960; H = int(round(info['height'] * W / info['width'] / 2)) * 2; rows = []
    for e, nd in zip(L, read_need(L)):
        bx = e['box'] if isinstance(e['box'][0], (list, tuple)) else [e['box']]; cw, chh = e.get('canvas') or (1920, 1080); k = W / cw; at = float(e['at'])
        cut = [b for b in bx if abs(b[0]) + b[2] / 2 > cw / 2 + 1 or abs(b[1]) + b[3] / 2 > chh / 2 + 1]
        if cut:
            rows.append(('FAIL', e['text'], f"f{at:.0f}: its box leaves the frame, the line is cropped", nd, 0)); continue
        q = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, (at - 6 - .5) / 60):.4f}", "-t", "6", "-i", video, "-vf", f"scale={W}:{H}:flags=area,format=gray",
                            "-fps_mode", "passthrough", "-f", "rawvideo", "-"], capture_output=True).stdout
        a = np.frombuffer(q[:len(q) // (W * H) * W * H], np.uint8).reshape(-1, H, W); f0 = max(0.0, at - 6); st = max(1, int(round(F / 30))); ok = np.ones(max(len(a) - st, 0), bool)
        for x, y, w, h in bx:
            x0, x1, y0, y1 = (int(round(z)) for z in ((x - w / 2 + cw / 2) * k, (x + w / 2 + cw / 2) * k, (y - h / 2 + chh / 2) * k, (y + h / 2 + chh / 2) * k))
            c = a[:, max(y0, 0):y1, max(x0, 0):x1].astype(np.float32); c = (c + np.roll(c, 1, 1) + np.roll(c, 1, 2) + np.roll(c, (1, 1), (1, 2))) / 4
            for i in range(len(ok)):
                p, r = c[i, 1:, 1:], c[i + st, 1:, 1:]; gy, gx = np.gradient((p + r) / 2); d = r - p
                M = np.array([[(gx * gx).sum() + 1, (gx * gy).sum()], [(gx * gy).sum(), (gy * gy).sum() + 1]]); u = np.linalg.solve(M, [-(gx * d).sum(), -(gy * d).sum()])
                z = np.abs(d + gx * u[0] + gy * u[1]); m, n = z.shape[0] // 8 * 8, z.shape[1] // 8 * 8
                b = z[:m, :n].reshape(m // 8, 8, n // 8, 8).mean((1, 3)) if m and n else z
                ok[i] &= np.hypot(*u) / k / st * F / 60 <= 1.0 and (b > 10).mean() <= .10
        lone = np.convolve(ok, [1, 1, 1], 'same') >= 2; g = 60 / F                     # one odd pair is a codec step
        runs = [(p, q) for p, q in _runs(lone & (ok | np.roll(ok, 1))) if p * g <= 51]
        if not runs:
            rows.append(('FAIL', e['text'], f"f{at:.0f}: never at rest after it is whole (it moves, is crossed or changes)", nd, 0)); continue
        p, q = max(runs, key=lambda z: z[1] - z[0]); s0 = max(p * g + f0, at); s1 = (q + st - 1) * g + f0; rest = int(round(s1 - s0))
        rows.append(('ok' if rest >= nd - 2 else 'WARN' if rest >= 12 else 'FAIL', e['text'], f"rests f{s0:.0f}-f{s1:.0f} = {rest}f, needs {nd}f", nd, rest))
    return rows


def bar_check(video, start=0.0, end=None, acts=False, fast=False, ref=False, workers=None, full=False, quiet=False, reads=None):
    """rows of (level, id, what, value, what to change) + the facts behind them."""
    k = film_facts(film_read(video, start, end)); B = BAR; T = k['T']; rows = []
    fault = 'WARN' if ref else 'FAIL'
    ts = lambda xs, n=8: ', '.join(f"{x:.1f}s" for x in xs[:n]) + (f" +{len(xs) - n}" if len(xs) > n else '')     # noqa: E731

    def add(bad, vid, what, fix, level='WARN'):
        rows.append((level if bad else 'INFO' if level == 'INFO' else 'ok', vid, what, fix if bad else ''))
    if full:
        s = split_measure(video, start, end, None, workers); tot = sum(x['t1'] - x['t0'] for x in s['shots']) or 1.0
        k['quiet_share'] = sum(x['t1'] - x['t0'] for x in s['shots'] if _quiet(x)) / tot
        add(k['quiet_share'] < B['quiet'], 'V1', f"calm shots {k['quiet_share']:.2f} of the film (professional median .65, lowest .06)",
            'a full film from end to end: give the message shots less company', 'INFO')
    f15 = 15 * len(k['flips']) / max(T, 15.0)
    add(f15 > B['flips_15s'] and not acts, 'V2', f"{len(k['flips'])} dark/light changes, {f15:.1f} per 15 s" + (f" ({ts(k['flips'])})" if k['flips'] else ''),
        'stay in one world; keep the one change that marks the result, or declare "world": "acts"')
    add(len(k['hues']) > B['hues'] and not acts, 'V2h', f"{len(k['hues'])} hue families" + (': ' + ', '.join(f"{a}-{b} deg" for a, b, _ in k['hues']) if k['hues'] else ''),
        'one leading hue and one helper; take the others out of the ground and the large shapes', 'INFO')
    if T >= B['gap_film_s'] and k['gapcv'] is not None:
        add(k['gapcv'] < B['gapcv'], 'V3', f"spread of the gaps between accents {k['gapcv']:.2f} (limit {B['gapcv']:.2f}; professional films .41 and up)",
            'every beat has the same length: join two short beats, let one rest twice as long')
    eps = 1.1 / min(k['fps'], 30.0)
    ok = k['rest_s'] >= B['rest_s'] - eps or k['rest_s'] >= B['rest_black_s'] - eps and k['black_s'] >= B['black_s'] - eps
    add(not ok and T >= 6, 'V4', f"last picture rests {k['rest_s']:.2f} s" + (f", then {k['black_s']:.1f} s empty" if k['black_s'] > .2 else ''),
        'finish the end card by 60f and leave it alone for 84f (1.4 s) or more. If it does stand still, the grain or dither of a glow is moving: hold it (grain_rate 0) while it rests')
    c = k['cuts']; n_sp = sum(1 for x in c if max(x['before'], x['after']) > 3)
    add(False, 'V5', f"{len(c)} hard cuts, {n_sp} next to motion" + (f"; dark/light at {ts([x['t'] for x in c if x['light']])}" if any(x['light'] for x in c) else '')
        + (f"; floods of light or colour, not cuts: {ts([x['t'] for x in k['floods']])}" if k['floods'] else ''), '', 'INFO')
    h = k['holds']
    add(False, 'V6', f"{len(h)} holds >= {B['hold_s']} s, {sum(x['dur'] for x in h) / T:.2f} of the film (signature film .25-.55), longest {max([x['dur'] for x in h] or [0]):.1f} s "
        f"(look at them: motioncheck.py review)", '', 'INFO')
    lng = max([d for _, d in k['blank']] or [0.0])
    add(lng > B['empty_warn_s'] + .5 / k['fps'], 'V7a', 'no empty frame inside the film' if not k['blank'] else "empty: " + ', '.join(f"{a:.2f}s for {d:.2f} s" for a, d in k['blank'][:6]),
        'let the next thing start before the last one is gone, or carry something through', fault if lng > B['empty_fail_s'] + .5 / k['fps'] else 'WARN')
    if not ref and k['fps'] > 45:
        add(bool(k['repeats']), 'V7b', f"{len(k['repeats'])} repeated frames inside motion" + (f" ({ts(k['repeats'])})" if k['repeats'] else ''),
            'render fault: export again, then look at the layer that moves there', 'FAIL')
    add(k['flash'][0] > B['flash_s'], 'V7c', f"at most {k['flash'][0]} flashes in one second" + (f" (@{k['flash'][1]:.1f}s)" if k['flash'][0] else ''),
        'more than 3 flashes a second over a ninth of the screen can hurt people: slow the change or lower its contrast', fault)
    add(bool(k['slips']), 'V9', 'no strip slips back at the frame edge' if not k['slips'] else 'a strip at the frame edge: ' + ', '.join(f"{side} {a:.2f}s for {d:.2f} s" for a, d, side in k['slips'][:6]),
        'the side of something that has left comes back: end its way further out, or end the layer')
    if reads:
        k['reads'] = read_check(video, reads); w = [x for x in k['reads'] if x[0] != 'ok']
        for lv, tx, what, _, _ in k['reads']:
            rows.append((lv, 'V11', f"{tx!r} {what}", '' if lv == 'ok' else 'let it stand whole, still and uncovered: fewer words, an earlier landing, a later leave, or take away what crosses it'))
    if not fast:
        tot, run, at, way, seen = _cam_speed(video, start, end, workers); k.update(const_pan_s=tot, fast_run_s=run, way_10s=way, framings=seen)
        add(way < B['way'] and not quiet and not ref, 'V10', f"the picture travels {way:.0f} %W in 10 s and stops on {seen} pictures (signature film 150-400 %W, 2-4 in 10 s; professional middle 282)",
            'the camera hardly goes anywhere: give each point a place to go, or carry a body into the next ground')
        add(tot >= B['pan_sum_s'] or run > B['fast_run_s'], 'V8', f"constant pan {tot:.1f} s, longest stretch above 15 %W/s {run:.1f} s" + (f" (@{at:.1f}s)" if run else ''),
            'the picture never settles: end the move with a long tail and rest on the subject')
    k['rows'] = rows; k['verdict'] = 'FAIL' if any(r[0] == 'FAIL' for r in rows) else 'PASS'
    return k


def cmd_bar(a):
    acts, quiet = a.acts, a.quiet
    if a.plan:
        with open(a.plan, encoding='utf-8') as f:
            p = json.load(f)
        acts = acts or 'acts' in (p.get('world'), (p.get('director') or {}).get('world')); quiet = quiet or (p.get('director') or {}).get('energy_profile') == 'quiet'
    k = bar_check(a.video, a.start, a.end, acts, a.fast, a.ref, a.workers, a.full, quiet, a.reads)
    print(f"bar  {a.video}  {k['T']:.1f} s  {k['fps']:.2f} fps" + ('  (acts)' if acts else '') + ('  (reference film)' if a.ref else ''))
    order = {'FAIL': 0, 'WARN': 1, 'INFO': 2, 'ok': 3}
    for lv, vid, what, fix in sorted(k['rows'], key=lambda r: order[r[0]]):
        print(f"  {lv:4s} {vid:4s} {what}" + (f"\n             -> {fix}" if fix else ''))
    if k['cuts']:
        print("  cuts (s, motion before / after): " + ', '.join(f"{c['t']:.2f} {c['before']:.0f}/{c['after']:.0f}" for c in k['cuts'][:24])
              + (f" +{len(k['cuts']) - 24}" if len(k['cuts']) > 24 else ''))
    w = sum(r[0] == 'WARN' for r in k['rows'])
    print(f"VERDICT: {k['verdict']}" + (f" ({w} warning{'s' if w != 1 else ''})" if w else '') + "; faults and habits only: the level is judged by a person (review)")
    if a.json:
        with open(a.json, 'w', encoding='utf-8') as f:
            json.dump(k, f, indent=1, default=_json_default)
    sys.exit(1 if k['verdict'] == 'FAIL' else 0)


RUBRIC = [      # name, block, text for 0 / 2 / 4 (1 and 3 lie between)
    ("Focus and idea", "D", "several things compete, or you cannot say what the film is about", "one subject at a time, but told, not shown; the logo could be swapped", "one thing at a time, and the motion acts out the message"),
    ("Reading and rest", "D", "a message line is cropped, scrambled or gone before it is whole; something always ticks", "all can be read, but holds are only waiting time, or one result is cut short", "every line is read without hurry; the important one rests longest"),
    ("Weight", "C", "constant speed, dead stops, or rubber bounce", "eased, but one preset feel for everything, or rushed", "fast where it should be, long soft landings, exits only accelerate; different objects move differently"),
    ("Joins", "D", "things leave, the frame is empty, new things arrive; or a loud effect on each cut", "scenes are linked, but always in the same way, or only some are", "the carried shape, direction or place becomes the next subject, in more than one way"),
    ("Camera or stage", "D", "drifts without rest, or crops what you must read", "moves have a reason but restart in bumps, or move while you read; or things only enter and leave a locked frame, or the camera only drifts", "one path that leads from point to point and ends on a composed frame; or the frame stands while one object turns into the next and carries the stage"),
    ("Build and cause", "C", "whole screens pop in, or parts arrive in no order", "in order, but too many groups, or reactions come late", "a few clear waves in reading order; every reaction has a visible cause and answers at once"),
    ("Frame and finish", "C", "crowded, misaligned or default-looking holds; text cut by the edge", "one clean kit, but generic, or one weak still in three", "any hold could be a poster: one boss, sure spacing, depth from light; the UI is believable"),
    ("One world", "D", "looks like several films", "one palette, but flat; the motif has one job; or an AI look that is not the brand", "one light, one leading hue or a colour rule you can name, one motif with several jobs"),
    ("Type", "C", "message contrast under 3:1, random letters, or too small to read", "readable, plain; one line too small, or an effect in the way", "contrast 4.5:1 or more, size fits the job, reading order kept, sure setting"),
    ("Rhythm and ending", "D", "every beat the same length; or the ending is crowded, still building or cut off", "some contrast, the peak is not clear", "calm and dense parts differ, one peak, an ending of 1-3 parts that is complete and rests 1 s or more"),
]


def review_kit(video, outdir, start=0.0, end=None, plan=None):
    """posters (the finished frame of each hold: settled), cut sheets (6 frames each side of each join), hold and join list, rubric."""
    r = film_read(video, start, end); k = film_facts(r); F = r['F']; os.makedirs(outdir, exist_ok=True)
    font = ImageFont.load_default()

    def grab(t, cnt, w):
        info = r['info']; h = int(round(info['height'] * w / info['width'] / 2)) * 2
        out = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t - .5 / F):.4f}", "-i", video, "-frames:v", str(cnt), "-vf", f"scale={w}:{h}:flags=area",
                              "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        n = len(out) // (w * h * 3)
        return [Image.fromarray(x) for x in np.frombuffer(out[:n * w * h * 3], np.uint8).reshape(n, h, w, 3)]

    def sheet(path, tiles, cols):
        w, h = tiles[0][1].size; rows = math.ceil(len(tiles) / cols); I = Image.new("RGB", (cols * (w + 4), rows * (h + 18)), (40, 40, 40)); d = ImageDraw.Draw(I)
        for i, (lab, im) in enumerate(tiles):
            x, y = (i % cols) * (w + 4), (i // cols) * (h + 18); I.paste(im, (x + 2, y + 16)); d.text((x + 4, y + 2), lab, fill=(255, 226, 90), font=font)
        I.save(path); files.append(os.path.basename(path))

    def settled(x):
        """the moment of a hold when the picture is finished: everything that fades in is there (a pale card counts), and of
        those moments the calmest."""
        st = max(1, int(round(F / 15))); w = 320; h = int(round(r['info']['height'] * w / r['info']['width'] / 2)) * 2; n = int((x['t1'] - x['t0']) * F)
        a = [np.asarray(q).astype(np.float32).mean(2) for q in grab(x['t0'], n, w)[::st]]; ch, cw = h // 9, w // 16
        if len(a) < 4:
            return x['mid']
        c = np.stack(a)[:, :9 * ch, :16 * cw].reshape(len(a), 9, ch, 16, cw)
        full = np.minimum(np.abs(c - np.median(c, (2, 4), keepdims=True)), 40).mean((1, 2, 3, 4))      # what stands off its ground
        move = np.abs(np.diff(c, axis=0)).mean((2, 4)).max((1, 2)); move = np.maximum(np.r_[move[0], move], np.r_[move, move[-1]])
        ok = full >= full.max() - max(.04 * full.max(), .02); low = move[ok].min()
        p, q = max(_runs(ok & (move <= max(1.4 * low, low + .25))), key=lambda z: (z[1] - z[0], z[0]))                # .25 levels: codec noise
        return x['t0'] + (p + q - 1) / 2 * st / F
    files, holds, tiles = [], k['holds'], []
    for i, x in enumerate(holds):
        x['mid'] = settled(x)
        im = grab(x['mid'], 1, 960)
        if im:
            g = np.asarray(im[0]).astype(np.float32); e = np.concatenate([g[:6].reshape(-1, 3), g[-6:].reshape(-1, 3), g[:, :6].reshape(-1, 3), g[:, -6:].reshape(-1, 3)])
            m = np.abs(g - np.median(e, 0)).max(2) > 28; ys, xs = np.nonzero(m)
            x.update(fill=float(m.mean()), cx=float(xs.mean() / m.shape[1]) if len(xs) else .5, cy=float(ys.mean() / m.shape[0]) if len(ys) else .5)
            tiles.append((f"H{i + 1} {x['mid']:.2f}s", im[0]))
    if tiles:
        sheet(os.path.join(outdir, "posters_188.png"), [(a, b.resize((188, round(188 * b.height / b.width)), Image.LANCZOS)) for a, b in tiles], 8)
        for p in range(0, len(tiles), 6):
            sheet(os.path.join(outdir, f"posters_{p // 6 + 1}.png"), [(a, b.resize((800, round(800 * b.height / b.width)), Image.LANCZOS)) for a, b in tiles[p:p + 6]], 2)
    joins = [(c['t'], 'cut') for c in k['cuts']]
    if plan:
        for sid, a, _ in split_plan_shots(plan)[0][1:]:
            if start < a < start + k['T'] and all(abs(a - t) > 1.5 / F for t, _ in joins):
                joins.append((a, 'join'))
    joins.sort(); rows = []
    for i, (t, kind) in enumerate(joins):
        for j, im in enumerate(grab(max(start, t - 6 / F), 12, 156)):
            rows.append((f"{'J%d ' % (i + 1) if j == 0 else ''}{t + (j - 6) / F:.2f}" + ('  <' + kind if j == 6 else ''), im))
    for p in range(0, len(rows), 144):
        sheet(os.path.join(outdir, f"joins_{p // 144 + 1}.png"), rows[p:p + 144], 12)
    L = [f"# Review of {os.path.basename(video)}", "", f"{k['T']:.1f} s, {F:.2f} fps, {len(joins)} joins, {len(holds)} holds of {BAR['hold_s']} s or more. Files: {', '.join(files) or 'none'}.",
         "", "You get the film and these sheets only: no plan, no check output, no history.",
         "1. Watch once at normal speed without sound. Write what the film says in one sentence, and where you got lost.",
         "2. Watch once with sound (no sound: say so, and leave it out).", "3. Go through every join and every hold in the sheets, also at 188 px.",
         "4. Score 0-4 below. Every score under 4 needs a time code and one sentence on what is seen. 1 and 3 are for cases between the texts.",
         "5. A criterion the film does not have (no words: 9) is left out: total = sum / (4 x number scored) x 40.",
         "6. Judge it in a blind set with one professional film of the same type and one weak film. If the weak one wins, the review does not count.", "",
         "What the film says: ", "Where I got lost: ", "", "| # | Criterion | 0 | 2 | 4 | Score | Time code: what is seen |", "|---|---|---|---|---|---|---|"]
    L += [f"| {i + 1} | {n} ({b}) | {x} | {y} | {z} |  |  |" for i, (n, b, x, y, z) in enumerate(RUBRIC)]
    L += ["", "Decided: a gradient in the brand's own colours is not an AI look. Black at the end is a cut to black, not a rest. A camera that stands is not a fault while objects turn into the next object; cards that only enter and leave a locked frame score 2 at most on criterion 5. A film that would fit another product after a change of logo scores 2 at most on criterion 1. Motion blur and fps are not scored.", "",
          "**Pass:** total 32 of 40 or more, criteria 3, 6, 7 and 9 each 3 or more, none below 2.",
          "**Out whatever the total:** a render fault (tear, flicker, missing layer, open edge); an empty frame of more than 0.5 s inside the film; a spelling mistake or numbers that disagree; "
          "the main message cannot be read; more than 3 flashes in a second.",
          "", "Total:      Craft (3+6+7+9, of 16):      Pass / out:      First thing to change: ", "", "## Holds", "", "| # | from-to s | length s | fill | centre x, y | could it be a poster? |", "|---|---|---|---|---|---|"]
    L += [f"| H{i + 1} | {x['t0']:.2f}-{x['t1']:.2f} | {x['dur']:.2f} | {x.get('fill', 0):.2f} | {x.get('cx', .5):.2f}, {x.get('cy', .5):.2f} |  |" for i, x in enumerate(holds)]
    L += ["", "## Joins", "", "| # | s | what is carried over? |", "|---|---|---|"] + [f"| J{i + 1} | {t:.2f} |  |" for i, (t, _) in enumerate(joins)]
    with open(os.path.join(outdir, "rubric.md"), "w", encoding="utf-8") as f:
        f.write('\n'.join(L) + '\n')
    return dict(files=files + ["rubric.md"], holds=len(holds), joins=len(joins))


def cmd_review(a):
    k = review_kit(a.video, a.outdir, a.start, a.end, a.plan)
    print(f"review kit in {a.outdir}: {', '.join(k['files'])}  ({k['holds']} holds, {k['joins']} joins)")


def build_parser():
    p = argparse.ArgumentParser(description="motion and look checks (see module docstring)"); sp = p.add_subparsers(dest="cmd", required=True)
    q = sp.add_parser("info"); q.add_argument("video"); q.set_defaults(fn=cmd_info)
    q = sp.add_parser("scenes"); q.add_argument("video"); q.add_argument("--start", type=float, default=0); q.add_argument("--end", type=float); q.add_argument("--thresh", type=float, default=0.25); q.set_defaults(fn=cmd_scenes)
    q = sp.add_parser("sheet"); q.add_argument("video"); q.add_argument("start", type=float); q.add_argument("end", type=float); q.add_argument("out"); q.add_argument("--fps", type=float, default=2); q.add_argument("--cols", type=int, default=6); q.add_argument("--w", type=int, default=320); q.set_defaults(fn=cmd_sheet)
    q = sp.add_parser("frames"); q.add_argument("video"); q.add_argument("start", type=float); q.add_argument("end", type=float); q.add_argument("outdir"); q.add_argument("--fps", default="native"); q.add_argument("--w", type=int, default=960); q.set_defaults(fn=cmd_frames)
    q = sp.add_parser("motion"); q.add_argument("video"); q.add_argument("start", type=float); q.add_argument("end", type=float); q.set_defaults(fn=cmd_motion)
    q = sp.add_parser("track"); q.add_argument("video"); q.add_argument("start", type=float); q.add_argument("end", type=float)
    for k in ("x0","y0","x1","y1"): q.add_argument(k, type=float)
    q.add_argument("--mode", default="bright"); q.add_argument("--rgb"); q.add_argument("--tol", type=float, default=60); q.set_defaults(fn=cmd_track)
    q = sp.add_parser("holds"); q.add_argument("video"); q.add_argument("--start", type=float, default=0); q.add_argument("--end", type=float); q.add_argument("--still", type=float, default=0.6); q.add_argument("--min", type=int, default=6); q.set_defaults(fn=cmd_holds)
    q = sp.add_parser("srt"); q.add_argument("srt"); q.add_argument("start", type=float); q.add_argument("end", type=float); q.set_defaults(fn=cmd_srt)
    q = sp.add_parser("camera", help="camera-motion metrics")
    q.add_argument("video"); q.add_argument("--start", type=float, default=0.0); q.add_argument("--end", type=float)
    q.add_argument("--gate", default="teaser", choices=sorted(CAM_GATES)); q.add_argument("--set", action="append", metavar="KEY=VALUE")
    q.add_argument("--endcard-from", type=float, metavar="S"); q.add_argument("--no-endcard", action="store_true")
    q.add_argument("--json", action="store_true"); q.add_argument("--tsv", metavar="OUT.tsv"); q.add_argument("--workers", type=int)
    q.add_argument("--no-roi", action="store_true", help="skip the border/centre pass (about 1/3 faster)")
    q.set_defaults(fn=cmd_camera)
    q = sp.add_parser("look", help="look metrics, upper bounds")
    q.add_argument("video"); q.add_argument("--start", type=float, default=0.0); q.add_argument("--end", type=float)
    q.add_argument("--gate", default="teaser", choices=sorted(LOOK_GATES)); q.add_argument("--set", action="append", metavar="KEY=VALUE")
    q.add_argument("--endcard-from", type=float, metavar="S"); q.add_argument("--step", type=float, default=0.5)
    q.add_argument("--cap", action="append", metavar="T:x0,y0,x1,y1"); q.add_argument("--sheet", metavar="OUT.png")
    q.add_argument("--acts", action="store_true", help="the film has declared acts (plan \"world\": \"acts\"): no upper bound on changes and hues")
    q.add_argument("--json", action="store_true")
    q.set_defaults(fn=cmd_look)
    q = sp.add_parser("split", help="local-animation split metric (a report; judges a montage)")
    q.add_argument("video"); q.add_argument("--start", type=float, default=0.0); q.add_argument("--end", type=float)
    q.add_argument("--plan", metavar="PLAN.json", help="shot frames from the plan + planned proxy and measured/proxy ratios")
    q.add_argument("--gate", default="teaser", choices=sorted(SPLIT_GATES)); q.add_argument("--set", action="append", metavar="KEY=VALUE")
    q.add_argument("--montage", action="store_true", help="the whole clip is a declared montage: judge it")
    q.add_argument("--json", metavar="OUT.json", help="write the full result as JSON ('-' = stdout only)")
    q.add_argument("--workers", type=int)
    q.set_defaults(fn=cmd_split)
    q = sp.add_parser("bar", help="film-level checks of the senior bar (V1-V11)")
    q.add_argument("video"); q.add_argument("--start", type=float, default=0.0); q.add_argument("--end", type=float)
    q.add_argument("--plan", metavar="PLAN.json", help="takes \"world\": \"acts\" and \"energy_profile\": \"quiet\" from the plan")
    q.add_argument("--acts", action="store_true"); q.add_argument("--fast", action="store_true", help="without V8 and V10 (the camera)"); q.add_argument("--full", action="store_true", help="with V1 (split, minutes)")
    q.add_argument("--quiet", action="store_true", help="a quiet film: no V10"); q.add_argument("--reads", metavar="NAME.reads.json", help="V11: the lines to be read, from film.py")
    q.add_argument("--ref", action="store_true", help="a reference film, not an own export: no V7b, faults only warn")
    q.add_argument("--json", metavar="OUT.json"); q.add_argument("--workers", type=int); q.set_defaults(fn=cmd_bar)
    q = sp.add_parser("review", help="reviewer kit: posters, cut sheets, hold list, rubric")
    q.add_argument("video"); q.add_argument("outdir"); q.add_argument("--start", type=float, default=0.0); q.add_argument("--end", type=float)
    q.add_argument("--plan", metavar="PLAN.json", help="adds the shot starts of the plan to the joins"); q.set_defaults(fn=cmd_review)
    return p


def main(argv=None):
    a = build_parser().parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
