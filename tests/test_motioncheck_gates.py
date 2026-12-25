"""Fast checks of motioncheck.py camera/look gates on tiny synthetic clips (Pillow frames -> ffmpeg x264).

Run: cd video-toolkit && python -X utf8 -m unittest tests.test_motioncheck_gates
"""
import io
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "astracut-saas-motion" / "scripts"))
import motioncheck as mc  # noqa: E402

HAVE_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def encode(path, frames, fps):
    """frames: list of HxWx3 uint8 arrays -> H.264 mp4 (like an AstraCut export)."""
    h, w = frames[0].shape[:2]
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                          "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p",
                          "-g", str(fps), str(path)], stdin=subprocess.PIPE)
    p.stdin.write(b"".join(np.ascontiguousarray(f).tobytes() for f in frames))
    p.stdin.close()
    assert p.wait() == 0, "ffmpeg failed"


def ui_texture(seed, w=640, h=360):
    """deterministic busy 'UI' still (cards, bars, dots) that registers everywhere, centre and border."""
    rng = np.random.default_rng(seed)
    im = Image.new("RGB", (w, h), tuple(int(v) for v in rng.integers(10, 40, 3)))
    d = ImageDraw.Draw(im)
    for _ in range(90):
        x0, y0 = int(rng.integers(-40, w)), int(rng.integers(-40, h))
        x1, y1 = x0 + int(rng.integers(20, 160)), y0 + int(rng.integers(10, 90))
        col = tuple(int(v) for v in rng.integers(40, 255, 3))
        if rng.random() < 0.5:
            d.rounded_rectangle((x0, y0, x1, y1), radius=6, fill=col)
        else:
            d.rectangle((x0, y0, x1, y1), outline=col, width=2)
    for _ in range(140):
        x, y = int(rng.integers(0, w)), int(rng.integers(0, h))
        d.rectangle((x, y, x + int(rng.integers(8, 60)), y + 3), fill=tuple(int(v) for v in rng.integers(120, 255, 3)))
    return im


def render(src, n, zoom=1.0, pan_w=0.0, w=320, h=180):
    """n frames of the central w x h window of src (2x size); every frame pair has the same similarity transform:
    x' - c = zoom * (x - c) + t, t = pan_w %W to the right (content moves right)."""
    cs = np.array([(src.width - 1) / 2, (src.height - 1) / 2]); co = np.array([(w - 1) / 2, (h - 1) / 2])
    t = pan_w / 100 * w
    out = []
    for k in range(n):
        sk = zoom ** k
        a = np.eye(2) / sk
        tk = t * (sk - 1) / (zoom - 1) if zoom != 1.0 else t * k
        off = cs - a @ (co + np.array([tk, 0.0]))
        fr = src.transform((w, h), Image.AFFINE, data=(a[0, 0], a[0, 1], off[0], a[1, 0], a[1, 1], off[1]),
                           resample=Image.BICUBIC)
        out.append(np.asarray(fr))
    return out


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg/ffprobe not on PATH")
class CameraGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="mc_cam_"))
        # one moving shot: push 0.8 %/f + pan 0.3 %W/f at 24 fps (= 19 %/s, 7.2 %W/s)
        cls.moving = cls.tmp / "moving.mp4"
        encode(cls.moving, render(ui_texture(1), 36, zoom=1.008, pan_w=0.3), 24)
        # a panning shot, a hard cut, then a locked end card on another still
        cls.cut = cls.tmp / "cut_endcard.mp4"
        encode(cls.cut, render(ui_texture(2), 24, pan_w=0.4) + render(ui_texture(3), 24), 24)
        cls.m_moving = mc.camera_measure(str(cls.moving), workers=1)
        cls.m_cut = mc.camera_measure(str(cls.cut), workers=1, roi=False)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_estimator_reads_known_push_and_pan(self):
        rows = [r for r in self.m_moving["_frames"] if np.isfinite(r[2])]
        zoom = np.median([r[2] for r in rows[3:-3]]); panx = np.median([r[3] for r in rows[3:-3]])
        self.assertAlmostEqual(zoom, math.log(1.008) * 100 * 24, delta=0.12 * 19.1)   # %/s
        self.assertAlmostEqual(panx, 0.3 * 24, delta=0.12 * 7.2)                       # content moves right, %W/s

    def test_whole_frame_move_reads_rigid_border_and_centre(self):
        moves = self.m_moving["moves"]
        self.assertEqual(len(moves), 1)
        roi = moves[0]["roi"]
        self.assertEqual((roi["layout"], roi["texture"]), ("rigid", "textured"))
        self.assertAlmostEqual(roi["b_over_c"], 1.0, delta=0.15)

    def test_raw_envelopes_are_reported(self):
        for m in (self.m_moving, self.m_cut):
            self.assertIsInstance(m["envelopes"], list)
            e = m["envelope"]
            self.assertEqual(set(e), {"n", "n_short", "counts", "rows", "warns", "status"})
            self.assertEqual([r[0] for r in e["rows"]], ["C-18", "C-18"])
        for mv in self.m_moving["moves"]:
            self.assertIn("ease_raw", mv)

    def test_moving_single_shot_passes(self):
        res = mc.camera_gates(self.m_moving, "single-shot")
        m = res["metrics"]
        self.assertEqual(m["n_shots"], 1)
        self.assertGreater(m["clear_share"], 0.9)
        self.assertLess(m["locked_share"], 0.05)
        self.assertGreater(m["corner_med"], 8)
        self.assertEqual(res["verdict"], "PASS", [g for g in res["gates"] if g["status"] == "FAIL"])

    def test_cut_is_detected_and_locked_shot_measured(self):
        shots = self.m_cut["shots"]
        self.assertEqual(len(shots), 2)
        self.assertAlmostEqual(shots[1]["t0"], 1.0, delta=1 / 24 + 1e-6)
        self.assertGreater(shots[0]["frac_clear"], 0.85)
        self.assertGreater(shots[1]["frac_locked"], 0.9)
        self.assertEqual(shots[1]["frac_clear"], 0.0)

    def test_end_card_is_exempt_only_from_the_per_shot_gate(self):
        # 1 s pan + 1 s locked end card: CLEAR 0.50, LOCKED 0.50, holds 0.48 pass the calibrated teaser gate
        self.assertEqual(mc.camera_gates(self.m_cut, "teaser")["verdict"], "PASS")
        strict = ["locked_max=0.2", "holds_max=0.3", "shot_moving_min=0.7"]   # the pre-calibration thresholds
        g = {x["name"]: x for x in mc.camera_gates(self.m_cut, "teaser", strict)["gates"]}
        self.assertEqual(g["shot_moving_min"]["status"], "PASS")       # the locked last shot is the end card
        self.assertEqual(g["locked_max"]["status"], "WARN")            # but it still counts in the whole-video shares
        self.assertEqual(g["holds_max"]["status"], "FAIL")
        self.assertEqual(g["shot_moving_each"]["status"], "PASS")
        g = {x["name"]: x for x in mc.camera_gates(self.m_cut, "teaser", strict, endcard="none")["gates"]}
        self.assertEqual(g["shot_moving_min"]["status"], "FAIL")     # median of 2 shots ~0.5
        self.assertEqual(g["shot_moving_each"]["status"], "WARN")    # strict per-shot rule warns by default
        self.assertIn("#1", g["shot_moving_each"]["note"])
        g = {x["name"]: x for x in mc.camera_gates(self.m_cut, "teaser", ["shot_moving_each=fail"], endcard=1.0)["gates"]}
        self.assertEqual(g["shot_moving_each"]["status"], "PASS")    # --endcard-from 1.0 exempts shot #1 again
        g = {x["name"]: x for x in mc.camera_gates(self.m_cut, "single-shot", strict)["gates"]}
        self.assertEqual(g["shot_moving_min"]["status"], "FAIL")       # single-shot: whole clip, no end card

    def test_gate_overrides(self):
        res = mc.camera_gates(self.m_cut, "teaser", ["clear_min=0.3", "locked_max=off", "holds_max=warn", "holds_min=0.5"])
        g = {x["name"]: x for x in res["gates"]}
        self.assertEqual(g["clear_min"]["threshold"], 0.3)
        self.assertEqual(g["clear_min"]["status"], "PASS")
        self.assertEqual(g["locked_max"]["status"], "OFF")
        self.assertEqual(g["holds_max"]["level"], "warn")
        self.assertEqual(g["holds_max"]["status"], "PASS")           # holds 0.48 <= 0.70
        self.assertEqual(g["holds_min"]["threshold"], 0.5)
        self.assertEqual(g["holds_min"]["status"], "WARN")           # 0.48 < 0.5, warn level
        g = {x["name"]: x for x in mc.camera_gates(self.m_cut, "teaser", {"holds_max": "0.3"})["gates"]}
        self.assertEqual(g["holds_max"]["status"], "FAIL")
        with self.assertRaises(SystemExit):
            mc.camera_gates(self.m_cut, "teaser", {"no_such_gate": "1"})


TFPS = 60


def bell(t, at, peak, fwhm):
    return peak * np.exp(-0.5 * ((t - at) / (fwhm / 2.3548)) ** 2)


def synth_res(shot_traces, fps=TFPS):
    """a camera_measure()-shaped result from per-shot corner-speed traces (%W/s, already 0.2 s means): CLEAR = corner
    >= 3 %W/s (a pan), LOCKED = corner < 0.3. camera_gates() adds the tempo metrics from _frames."""
    import camlib
    shots, frames, ser, t0 = [], [], [], 0.0
    for k, c in enumerate(shot_traces):
        c = np.asarray(c, float)
        t = t0 + np.arange(len(c)) / fps
        frames += [[k, float(t[i]), 0.0, float(c[i]), 0.0, 0.0, float(c[i]), bool(c[i] >= 3.0)] for i in range(len(c))]
        shots.append(dict(k=k, t0=t0, t1=t0 + len(c) / fps, dur=len(c) / fps, frac_clear=float((c >= 3.0).mean()),
                          frac_locked=float((c < 0.3).mean())))
        ser.append(dict(t0=t0, t1=t0 + len(c) / fps, t=t, corner=c, clear=c >= 3.0))
        t0 += len(c) / fps
    tm = camlib.tempo_metrics(ser, fps)
    c_all = np.concatenate([np.asarray(c, float) for c in shot_traces])
    metrics = dict(n_frames=len(frames), clear_share=tm["clear_share"], locked_share=float((c_all < 0.3).mean()),
                   corner_med=float(np.median(c_all)), corner_p90=float(np.percentile(c_all, 90)),
                   hold_share=tm["hold_share"], move_dur_med=tm["move_dur_med"], n_moves=tm["n_moves"])
    return dict(shots=shots, metrics=metrics, _frames=frames, fps=fps)


def uniform_bumps(n_shots=5, dur=3.0, base=6.0, peak=60.0, fwhm=0.4):
    """demo v3-r8 in miniature: every shot two same-height bumps on a 6 %W/s creep that never stops."""
    t = np.arange(int(dur * TFPS)) / TFPS
    return [base + bell(t, 0.5, peak, fwhm) + bell(t, dur - 0.5, peak, fwhm) for _ in range(n_shots)]


def ref_contrast(dur=2.4):
    """reference-like: a 1 %W/s hold, one accent per shot at 25-190 %W/s (one snap), a 4 %W/s glide in some shots."""
    t = np.arange(int(dur * TFPS)) / TFPS
    out = []
    for peak, fw, glide in ((25, 0.45, 4.0), (40, 0.35, 0.0), (190, 0.22, 4.0), (30, 0.5, 0.0), (70, 0.3, 4.0)):
        c = 1.0 + bell(t, 1.15, peak, fw)
        out.append(np.where(t >= 1.6, np.maximum(c, glide), c) if glide else c)
    return out


class TempoGateTests(unittest.TestCase):
    """camera tempo contrast gates (calibrate REPORT section 4) on synthetic corner-speed traces (no video)."""

    def gates(self, traces, gate="teaser"):
        res = mc.camera_gates(synth_res(traces), gate)
        return res, {g["name"]: g for g in res["gates"]}

    def test_uniform_bumps_fail_the_tempo_gates(self):
        res, g = self.gates(uniform_bumps())
        m = res["metrics"]
        self.assertGreater(m["one_tempo"], 0.9)              # 10 same-height pulses x mid-shot CLEAR 1.0
        self.assertEqual(m["n_pulses"], 10)
        self.assertEqual(res["verdict"], "FAIL")
        for name in ("clear_max", "one_tempo_max", "creep_run_max"):
            self.assertEqual(g[name]["status"], "FAIL", g[name])
        for name in ("pulse_spread_min", "move_dur_med_max", "holds_min"):
            self.assertEqual(g[name]["status"], "WARN", g[name])
        for name in ("clear_min", "holds_max", "shot_moving_min", "midshot_clear_min"):   # the old gate passed it
            self.assertEqual(g[name]["status"], "PASS", g[name])
        self.assertIn("same-height share 1.00", g["one_tempo_max"]["note"])
        self.assertIn("~6 %W/s", g["creep_run_max"]["note"])

    def test_ref_like_contrast_passes(self):
        res, g = self.gates(ref_contrast())
        m = res["metrics"]
        self.assertEqual(res["verdict"], "PASS", [x for x in res["gates"] if x["status"] == "FAIL"])
        self.assertEqual([n for n, x in g.items() if x["status"] == "WARN"], [])
        self.assertLess(m["one_tempo"], 0.2)
        self.assertGreaterEqual(m["pulse_spread"], 2.0)
        self.assertEqual(m["snaps"], 1)
        self.assertGreater(m["hold_share"], 0.3)
        self.assertEqual(m["creep_ge1_share"], 0.0)

    def test_single_shot_tempo_gates_only_warn(self):
        res, g = self.gates([np.concatenate(uniform_bumps())], "single-shot")
        self.assertEqual(res["verdict"], "PASS", [x for x in res["gates"] if x["status"] == "FAIL"])
        for name in ("clear_max", "one_tempo_max", "creep_run_max"):
            self.assertEqual(g[name]["status"], "WARN", g[name])

    def test_too_few_pulses_is_not_judged(self):
        res, g = self.gates(ref_contrast()[:3])
        self.assertEqual(res["metrics"]["n_pulses"], 3)
        self.assertEqual(g["one_tempo_max"]["status"], "N/A")
        self.assertEqual(g["pulse_spread_min"]["status"], "N/A")

    def test_tempo_report_prints(self):
        res = mc.camera_gates(synth_res(uniform_bumps()), "teaser")
        res.update(video="synthetic", start=0.0, end=15.0, analysis_size=(320, 180), reference=mc.CAM_REF,
                   demo_v1=mc.CAM_DEMO_V1, moves=[])
        for s in res["shots"]:
            s.update(holds=[], moves=[], any_share=None, frac_any=0.0, corner_med=None, corner_p90=None,
                     zoom_range=0.0, pan_path=0.0)
        buf = io.StringIO()
        with redirect_stdout(buf):
            mc.print_tempo(res)
        out = buf.getvalue()
        self.assertIn("camera tempo", out)
        self.assertIn("accent peaks", out)

def solid_frames(n, draw_fn, w=640, h=360):
    out = []
    for k in range(n):
        im = Image.new("RGB", (w, h), (0, 0, 0))
        draw_fn(im, k)
        out.append(np.asarray(im))
    return out


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg/ffprobe not on PATH")
class LookGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="mc_look_"))

        def plain(im, k):           # lifted navy, small centred dim cards, a dim chip drifting (never frozen)
            d = ImageDraw.Draw(im)
            d.rectangle((0, 0, 640, 360), fill=(9, 11, 20))
            d.rounded_rectangle((200, 120, 440, 240), radius=12, fill=(22, 25, 38), outline=(40, 44, 60))
            d.rectangle((230, 150, 330, 156), fill=(70, 74, 90))
            d.rectangle((230, 170, 300, 175), fill=(52, 56, 70))
            d.rounded_rectangle((250 + 2 * k, 200, 290 + 2 * k, 214), radius=6, fill=(48, 40, 90))

        glow = Image.new("RGB", (640, 360), (0, 0, 0))
        dg = ImageDraw.Draw(glow)
        dg.ellipse((60, 40, 330, 320), fill=(255, 40, 190))
        glow = glow.filter(ImageFilter.GaussianBlur(28))
        chip = Image.new("RGB", (640, 360), (0, 0, 0))
        ImageDraw.Draw(chip).rounded_rectangle((20, 200, 260, 300), radius=30, fill=(170, 235, 255))
        chip = chip.filter(ImageFilter.GaussianBlur(7))   # out-of-focus near chip (DOF)
        glow = Image.fromarray(np.maximum(np.asarray(glow), np.asarray(chip)))

        def premium(im, k):         # black base, saturated glow, defocused chip, white card bleeding off the right edge
            im.paste(glow, (0, 0))
            d = ImageDraw.Draw(im)
            d.rounded_rectangle((330 + k, 70, 700, 330), radius=24, fill=(255, 255, 255))
            for i in range(5):
                d.rectangle((360 + k, 100 + 40 * i, 560 + k, 116 + 40 * i), fill=(20, 20, 30))
            d.rectangle((0, 0, 640, 8), fill=(124, 92, 255))

        cls.plain = cls.tmp / "plain.mp4"
        encode(cls.plain, solid_frames(60, plain), 30)
        cls.premium = cls.tmp / "premium.mp4"
        encode(cls.premium, solid_frames(60, premium), 30)
        # 0.5 s moving, 2.0 s frozen, 0.5 s moving, then a 1.0 s frozen end card
        mov = lambda im, k: ImageDraw.Draw(im).rectangle((20 + 4 * k, 100, 140 + 4 * k, 200), fill=(200, 200, 220))
        still = lambda im, k: ImageDraw.Draw(im).rectangle((80, 100, 200, 200), fill=(200, 200, 220))
        cls.frozen = cls.tmp / "frozen.mp4"
        encode(cls.frozen, solid_frames(15, mov) + solid_frames(60, still) + solid_frames(15, mov) +
               solid_frames(30, lambda im, k: ImageDraw.Draw(im).ellipse((300, 100, 400, 200), fill=(255, 255, 255))), 30)
        cls.r_plain = mc.look_check(str(cls.plain))
        cls.r_premium = mc.look_check(str(cls.premium))
        cls.r_frozen = mc.look_check(str(cls.frozen))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def gates(self, res):
        return {g["name"]: g["status"] for g in res["gates"]}

    def test_plain_dark_low_contrast_fails_tone_and_composition(self):
        g = self.gates(self.r_plain); m = self.r_plain["metrics"]
        self.assertEqual(self.r_plain["verdict"], "FAIL")
        self.assertLess(m["dark_p95"], 140)
        for k in ("dark_p95_min", "ystd_min", "bleed_share_min", "soft_share_min", "colourful_share_min"):
            self.assertEqual(g[k], "FAIL", k)
        self.assertEqual(g["frozen_max_s"], "PASS")
        self.assertEqual(g["light_flips_min"], "WARN")

    def test_premium_frame_passes_tone_bleed_soft_colour(self):
        g = self.gates(self.r_premium); m = self.r_premium["metrics"]
        for k in ("dark_p95_min", "ystd_min", "bleed_share_min", "soft_share_min", "colourful_share_min", "frozen_max_s"):
            self.assertEqual(g[k], "PASS", (k, m))
        self.assertEqual(self.r_premium["verdict"], "PASS")
        self.assertGreater(m["soft_share"], 0.5)

    def test_frozen_runs_and_end_card(self):
        runs = [r for r in self.r_frozen["frozen"] if r["dur"] > 0.5]
        self.assertEqual(len(runs), 2, runs)
        mid, end = runs
        self.assertAlmostEqual(mid["t0"], 0.5, delta=0.05)
        self.assertAlmostEqual(mid["dur"], 2.0, delta=0.05)
        self.assertFalse(mid["endcard"])
        self.assertTrue(end["endcard"])
        g = self.gates(self.r_frozen)
        self.assertEqual(g["frozen_max_s"], "FAIL")
        self.assertEqual(g["endcard_frozen_max_s"], "PASS")       # 1.0 s end card <= 1.5 s

    def test_single_shot_gate_keeps_tone_fails_only(self):
        res = mc.look_check(str(self.plain), gate="single-shot")
        g = self.gates(res)
        self.assertEqual(g["dark_p95_min"], "FAIL")
        self.assertEqual(g["bleed_share_min"], "WARN")
        self.assertEqual(g["light_flips_min"], "OFF")

    def test_cap_height_of_a_known_bar(self):
        path = self.tmp / "cap.mp4"
        encode(path, solid_frames(10, lambda im, k: ImageDraw.Draw(im).rectangle((100, 150, 400, 209), fill=(255, 255, 255))), 30)
        r = mc.cap_height(str(path), 0.1, (0.1, 0.3, 0.8, 0.7))
        self.assertAlmostEqual(r["cap_pct_h"], 60 / 360 * 100, delta=0.6)
        self.assertEqual(r["polarity"], "light")


class EnvelopeSummaryTests(unittest.TestCase):
    """render-side C-18 (r10): short raw accents, family-only rules; a symmetric pair is not warned on a render."""

    @staticmethod
    def env(peak, fam, t, short=True, mid=True):
        asym = {"front": 0.2, "sym": 0.5, "back": 0.9}[fam]
        return dict(shot=1, t=t, peak=peak, attack=3, decay=10, attack_s=0.05, decay_s=0.17, asym=asym, family=fam,
                    dur=0.22, short=short, mid=mid, cut_in=not mid, cut_out=False, where=f"#1 {t:.2f}s")

    def test_front_pair_warns_symmetric_pair_does_not(self):
        s = mc.cam_envelope_summary([self.env(264, "front", 8.4), self.env(200, "front", 4.5), self.env(20, "sym", 6.0)])
        self.assertEqual(s["status"]["hero"], "WARN")
        self.assertEqual((s["n"], s["n_short"], s["counts"]["front"]), (3, 3, 2))
        self.assertIn("cam hero accents one envelope", s["warns"][0])
        s = mc.cam_envelope_summary([self.env(549, "sym", 0.3), self.env(422, "sym", 1.4)])
        self.assertEqual((s["status"]["hero"], s["warns"]), ("ok", []))
        s = mc.cam_envelope_summary([self.env(264, "front", 8.4), self.env(200, "front", 4.5, short=False)])
        self.assertEqual(s["status"]["hero"], "n/a")                           # only short accents (< 0.6 s) count

    def test_front_loaded_share(self):
        env = [self.env(p, "front", i) for i, p in enumerate((90, 80, 70))] + [self.env(60, "sym", 5)]
        self.assertEqual(mc.cam_envelope_summary(env)["status"]["front"], "WARN")   # 3 of 4 >= 0.70
        env[0] = self.env(90, "back", 0)
        self.assertEqual(mc.cam_envelope_summary(env)["status"]["front"], "ok")

    def test_moves_get_the_raw_envelope(self):
        runs = [dict(t0=4.3, t1=4.8), dict(t0=6.0, t1=6.5)]
        mc._tag_moves(runs, [self.env(134, "front", 4.48), self.env(30, "sym", 4.6)])
        self.assertEqual(runs[0]["ease_raw"]["family"], "front")
        self.assertIsNone(runs[1]["ease_raw"])


class ShotSplitTests(unittest.TestCase):
    """per-shot thin split (motioncheck split, r10): dead runs > 0.6 s that do not touch a cut, or concurrency < 0.9."""

    @staticmethod
    def res(fps=30):
        n = 12 * fps
        conc = np.full(n, 2)
        conc[45:72] = 0                       # shot a (0-3 s): a 0.9 s dead run mid-shot
        conc[150:180] = 0                     # shot b (3-6 s): a 1.0 s dead run that ends on the cut
        valid = np.ones(n, bool)
        shots = [dict(id="a", f0=0, f1=90, t0=0.0, t1=3.0, conc_mean=1.5, core_pass=4),
                 dict(id="b", f0=90, f1=180, t0=3.0, t1=6.0, conc_mean=1.4, core_pass=4),
                 dict(id="c", f0=180, f1=225, t0=6.0, t1=7.5, conc_mean=0.2, core_pass=0),      # < 2 s: not judged
                 dict(id="d", f0=225, f1=360, t0=7.5, t1=12.0, conc_mean=0.8, core_pass=2)]
        return dict(fps=float(fps), start=0.0, shots=shots, frames=dict(conc=conc.tolist(), valid=valid.tolist()))

    def test_rows(self):
        r = self.res()
        rows = {x["id"]: x for x in mc.split_shot_warns(r)}
        self.assertEqual(set(rows), {"a", "b", "d"})
        self.assertTrue(rows["a"]["warn"])
        self.assertIn("dead run 1.50-2.40s", rows["a"]["why"][0])
        self.assertFalse(rows["b"]["warn"])                                    # a hold into the cut is listed only
        self.assertTrue(rows["b"]["runs"] and rows["b"]["runs"][0]["edge"])
        self.assertTrue(rows["d"]["warn"])
        self.assertIn("concurrency 0.80 < 0.9", rows["d"]["why"][-1])
        self.assertIs(r["shot_warns"][0], rows["a"])

    def test_lock_labels_the_run_and_the_report_prints(self):
        r = self.res()
        r["proxy"] = {"locks": [["a", 1.4, 2.6, "read"]]}
        rows = {x["id"]: x for x in mc.split_shot_warns(r)}
        self.assertIn("under the read lock 1.40-2.60s", rows["a"]["why"][0])
        buf = io.StringIO()
        with redirect_stdout(buf):
            mc.print_shot_warns(r)
        self.assertIn("2 of 3 shots thin", buf.getvalue())
        self.assertIn("micro-lanes", buf.getvalue())


class CliTests(unittest.TestCase):
    def test_parser_keeps_old_subcommands_and_adds_gates(self):
        p = mc.build_parser()
        for argv in (["info", "v.mp4"], ["scenes", "v.mp4"], ["sheet", "v.mp4", "0", "1", "o.png"],
                     ["frames", "v.mp4", "0", "1", "d"], ["motion", "v.mp4", "0", "1"],
                     ["track", "v.mp4", "0", "1", ".1", ".1", ".9", ".9"], ["holds", "v.mp4"], ["srt", "s.srt", "0", "9"]):
            self.assertTrue(callable(p.parse_args(argv).fn), argv)
        a = p.parse_args(["camera", "v.mp4", "--gate", "single-shot", "--set", "clear_min=0.5", "--json"])
        self.assertEqual((a.gate, a.set, a.json), ("single-shot", ["clear_min=0.5"], True))
        a = p.parse_args(["look", "v.mp4", "--cap", "1.5:.1,.2,.9,.4", "--endcard-from", "10"])
        self.assertEqual(mc._parse_cap(a.cap[0])["box"], (0.1, 0.2, 0.9, 0.4))
        self.assertEqual(a.endcard_from, 10.0)

    @unittest.skipUnless(HAVE_FFMPEG, "ffmpeg/ffprobe not on PATH")
    def test_cli_exit_code_and_json(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "still.mp4"
            encode(path, render(ui_texture(5), 12), 24)
            buf = io.StringIO()
            with redirect_stdout(buf), self.assertRaises(SystemExit) as cm:
                mc.main(["camera", str(path), "--json", "--workers", "1", "--gate", "single-shot"])
            self.assertEqual(cm.exception.code, 1)
            import json
            res = json.loads(buf.getvalue())
            self.assertEqual(res["verdict"], "FAIL")
            self.assertNotIn("_frames", res)


if __name__ == "__main__":
    unittest.main()
