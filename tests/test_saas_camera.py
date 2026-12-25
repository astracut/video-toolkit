"""Camera v3 tests for skills/astracut-saas-motion (scripts/camlib.py + the camera composition in scripts/plan.py).
Spec: gap2/spec REPORT section 1 (library, floor, roles, desync, exit cap) and section 4.9 tests 1-6 and 11.
Fast tests compile plans in check mode (render=False). The headless key test (11) runs only when SAAS_CAM_KEYTEST
names an output folder and starcut.exe is found; it exports with "starcut.exe --project P --export OUT" (no GUI)."""
import contextlib
import glob
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

SKILL = Path(__file__).resolve().parents[1] / "skills" / "astracut-saas-motion"
sys.path.insert(0, str(SKILL / "scripts"))
import camlib  # noqa: E402
import plan as P  # noqa: E402

CARD = {"type": "card", "w": 240, "h": 140, "radius": 18, "fill": "#262a40"}
V2_PLAN = Path(os.environ.get("SAAS_V2_PLAN", Path.home() / "AppData/Local/Temp/claude/s/182219105483/scratchpad/v2/demo/taskloop-v2.plan.json"))

# spec section 1.2: v0, v1, peak/avg, peak position (speeds in units of the move's average)
SPEC_12 = {
    "hit": (2.27, 0.0, 2.70, 0.05), "settle": (3.83, 0.0, 3.83, 0.00), "lead-in": (0.72, 0.0, 2.22, 0.25),
    "glide-in": (0.39, 0.0, 2.15, 0.23), "settle-stop": (2.60, 0.01, 2.60, 0.00), "lead": (0.0, 0.0, 2.37, 0.19),
    "glide": (0.0, 0.0, 2.21, 0.20), "travel": (0.0, 0.0, 2.15, 0.42), "travel-long": (0.0, 0.0, 2.46, 0.43),
    "brake": (0.0, 0.0, 2.24, 0.60), "cruise": (0.0, 0.02, 1.92, 0.80), "whip": (0.0, 0.0, 1.80, 0.51),
    "launch": (0.0, 3.26, 3.88, 0.97), "creep": (1.28, 0.65, 1.30, 0.16),
}


def card(lid, pos):
    return {"id": lid, "pos": pos, "ui": dict(CARD)}


def camdemo_plan(grid_src="assets/grid.png", grid_w=3200):
    """The 5 camera chains of spec section 5 on one textured plate (no UI), 1920x1080 at 60 fps, 810 f. Amplitudes are
    adapted so that C-6 holds (the spec's own S2 / S4 launch-to-hit ratios are 2.8x / 3.6x): S2 exit 0.3 instead of
    a 20 %W pan at 170 %W/s, S4 exit x1.18."""
    grid = {"id": "grid", "src": grid_src, "w": grid_w, "pos": [0, 0]}
    bg = {"id": "bg", "bg": True, "screen": True, "ui": {"type": "bg", "w": 1920, "h": 1080}}

    def shot(sid, start, dur, cam, intent, exit=None):
        s = {"id": sid, "start": start, "dur": dur, "intent": intent, "layers": [dict(bg), dict(grid)], "camera": cam}
        if int(dur[:-1]) > 180:
            s["long"] = "camera-only test shot (spec section 5 timing)"
        if exit:
            s["exit"] = exit
        return s

    shots = [
        shot("s1", 0, "78f", [
            {"t": 0, "floor": {"rate": "5%W/s", "dir": "auto"}},
            {"t": 0, "arrive": {"from": {"z": 0.2, "rot": 4, "x": 0.08}, "dur": "66f", "ease": "glide-in",
                                "desync": {"rot": -6, "x": 8}}}],
             "S1 opening: glide-in zoom 1.25 -> 1.00, roll ends 6f early, pan 8f late; floor creep out"),
        shot("s2", "78f", "90f", [
            {"t": 0, "floor": {"rate": "5%W/s", "dir": "in"}},
            {"t": 0, "arrive": {"from": {"x": -0.2}, "dur": "16f", "ease": "hit"}},
            {"t": "12f", "push": {"to": [60, 20], "ratio": 1.12, "dur": "30f", "ease": "travel"}}],
             "S2: hit pan from the right, travel push x1.12 (pan late), launch whip into the cut",
             exit={"type": "whip-left", "amount": 0.3, "ease": "launch", "dur": "26f", "cap": "180%W/s"}),
        shot("s3", "168f", "204f", [
            {"t": 0, "floor": {"rate": "3%W/s", "dir": "in"}},
            {"t": 0, "arrive": {"from": {"x": -0.48, "rot": 3, "z": -0.05}, "dur": "40f", "ease": "settle"}},
            {"t": "40f", "move": {"z": 0.07, "x": 0.04, "dur": "84f", "ease": "glide", "desync": False, "stage": {"x": "+30f"}}},
            {"t": "130f", "push": {"to": [70, -30], "ratio": 1.25, "dur": "34f", "ease": "brake"}}],
             "S3: settle pan 24 %W, glide push (pan staged +30f), brake push to the KPI; cut on the creep"),
        shot("s4", "372f", "228f", [
            {"t": 0, "floor": {"rate": "3%W/s", "dir": [0, 1]}},
            {"t": "146f", "floor": {"rate": "3%W/s", "dir": "in"}},
            {"t": 0, "arrive": {"from": {"y": -0.5, "pitch": 6, "z": -0.03}, "dur": "28f", "ease": "lead-in"}},
            {"t": "50f", "push": {"to": [-90, 40], "ratio": 1.3, "dur": "50f", "ease": "travel-long"}},
            {"t": "100f", "lock": {"reason": "click", "dur": "46f", "ramp": "18f"}},
            {"t": "146f", "push": {"ratio": 1.1, "rot": -4, "dur": "30f", "ease": "lead"}}],
             "S4: lead-in tilt, travel-long push, click lock with floor ramps, lead push, launch push into the cut",
             exit={"type": "push", "ratio": 1.18, "ease": "launch", "dur": "24f", "cap": "180%W/s"}),
        shot("s5", "600f", "210f", [
            {"t": 0, "floor": {"rate": "5%W/s", "dir": "auto"}},
            {"t": 0, "arrive": {"from": {"z": 0.444, "rot": 2}, "dur": "46f", "ease": "settle"}}],
             "S5: settle pull-back from 1.8x, floor creep out, no lock"),
    ]
    return {"_about": "camera-only test plan (camera v3): spec section 5 chains on a textured grid, 1920x1080 60 fps, 810 f",
            "project": "build/camdemo.starcut.json", "assets": "build/assets", "canvas": [1920, 1080, 60],
            "lens": {"layer_camera": True, "focal_mm": 50}, "look": {"whip_blur": True}, "shots": shots}


def write_grid(path, size=(640, 360)):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", size, (22, 26, 40))
    d = ImageDraw.Draw(im)
    for x in range(0, size[0] + 1, 16):
        d.line([(x, 0), (x, size[1])], fill=(120, 135, 180))
    for y in range(0, size[1] + 1, 16):
        d.line([(0, y), (size[0], y)], fill=(120, 135, 180))
    rnd = np.random.default_rng(7)
    for x, y in rnd.integers(0, min(size), (300, 2)):
        d.ellipse([x * size[0] // min(size) - 2, y - 2, x * size[0] // min(size) + 2, y + 2], fill=(255, 170, 60))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.save(path)


class CamCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def compile_dict(self, plan, name="plan.json", checks=True):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(plan, f)
        pl = P.Plan(path)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cmds, rows = P.compile_plan(pl, render=False)
            if checks:
                P.check(pl, rows)
        return pl, buf.getvalue()

    def compile(self, shots, canvas=(960, 540, 60), checks=True, **top):
        return self.compile_dict({"project": "p.starcut.json", "canvas": list(canvas), "shots": shots, **top}, checks=checks)

    @staticmethod
    def group(pl, preset):
        return next(g for g in pl.cam.groups if g["preset"] == preset)


class EaseLibTests(CamCase):
    def test_easelib(self):
        """4.9-1: every library curve matches section 1.2 within +-0.05; role constraints; FWHM x min dur >= 3 f."""
        for name, (v0, v1, pk, pos) in SPEC_12.items():
            st = camlib.stats(camlib.LIB[name]["curve"])
            for k, want in (("v0", v0), ("v1", v1), ("pk", pk), ("pos", pos)):
                self.assertAlmostEqual(st[k], want, delta=0.05, msg=f"{name} {k} {st[k]:.3f} vs {want}")
            self.assertEqual(P.EASE[name], camlib.LIB[name]["curve"])
        for name, e in camlib.LIB.items():
            st = camlib.stats(e["curve"])
            if e["role"] == "enter":
                self.assertLessEqual(st["v1"], 0.02, name)
            elif e["role"] == "mid":
                self.assertLessEqual(round(max(st["v0"], st["v1"]), 2), 0.02, name)     # cruise v1 0.023 (table: 0.02)
            elif e["role"] == "exit":
                self.assertLessEqual(st["v0"], 0.02, name)
            if e["role"] in ("enter", "mid", "exit") or name == "settle-stop":
                self.assertGreaterEqual(st["fwhm"] * e["dur"][0], 3.0, name)
                self.assertGreaterEqual(st["fwhm"] * e["pick"][0], 3.0, name)
        self.assertEqual(P.EASE["whip"], [0.45, 0, 0.56, 1])
        self.assertEqual(P.EASE["whip-legacy"], [0.75, 0.1, 0.3, 0.85])
        for old in ("land", "land-hard", "beat", "exit", "snap", "in-strong"):
            self.assertIn(old, P.EASE)        # retired camera defaults stay available as opt-ins

    def test_floor_sum(self):
        """4.9-2: floor b*u + (1 - b) * bell reproduces the absolute reference group curve (RMSE <= 0.012)."""
        u = np.linspace(0, 1, 2001)
        n = 0
        for name, e in camlib.LIB.items():
            if e["abs"] is None or e["b"] is None or e["role"] == "floor":
                continue
            fit = e["b"] * u + (1 - e["b"]) * camlib.bez(e["curve"], u)
            rmse = float(np.sqrt(np.mean((fit - camlib.bez(e["abs"], u)) ** 2)))
            self.assertLessEqual(rmse, 0.012, f"{name} rmse {rmse:.4f}")
            n += 1
        self.assertGreaterEqual(n, 12)

    def test_retired_names_warn_on_more_than_one_move(self):
        def shots(k):      # 'land' starts at speed: at the shot start (enter role) it is kept, mid-shot it would be swapped
            return [{"id": f"s{i}", "start": f"{90 * i}f", "dur": "90f", "layers": [card("c", [0, 0])],
                     "camera": [{"t": 0, "arrive": {"from": {"x": 0.1}, "dur": "30f", "ease": "land"}}]} for i in range(k)]
        for k, warned in ((1, False), (2, True)):
            pl, _ = self.compile(shots(k))
            self.assertEqual(any("legacy ease 'land'" in w for w in pl.warn), warned, k)
        pl, _ = self.compile(shots(2), camera_legacy="auto")        # retired names read as "auto"
        self.assertNotIn("land", [g["name"] for g in pl.cam.groups])

    def test_auto_variety_and_hashed_durations(self):
        """Auto eases scan the role menu (no two consecutive equal) and hashed durations differ consecutively."""
        cam = [{"t": f"{6 + 46 * i}f", "push": {"ratio": 1.05 + 0.02 * i}} for i in range(5)]
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "260f", "layers": [card("c", [0, 0])], "camera": cam}])
        gs = [g for g in pl.cam.groups if g["preset"] == "push"]
        self.assertEqual(len(gs), 5)
        for a, b in zip(gs, gs[1:]):
            self.assertNotEqual(a["name"], b["name"])
            self.assertNotEqual(a["dur"], b["dur"])
        self.assertTrue(all(g["ease_auto"] and g["dur_auto"] for g in gs))

    def test_enter_curve_mid_shot_is_swapped(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "120f", "layers": [card("c", [0, 0])],
                               "camera": [{"t": "30f", "move": {"x": 0.2, "dur": "30f", "ease": "settle"}},
                                          {"t": "70f", "move": {"x": 0.1, "dur": "24f", "ease": "launch"}}]}])
        names = [g["name"] for g in pl.cam.groups if g["preset"] == "move"]
        self.assertEqual(names, ["lead", "brake"])
        self.assertTrue(any("enter-curve mid-shot" in w for w in pl.warn))
        self.assertTrue(any("exit-curve not at cut" in w for w in pl.warn))


class FollowTests(CamCase):
    def test_follow_of_a_fast_start_cursor_has_no_jump(self):
        """verify: an out-std cursor key starts at speed; the lag smoothing alone gave C-1 'cam jump' at the follow start
        (lag 4f and 8f). The ramp-in must remove it and the follow must still arrive (travel kept by the sine bell)."""
        for lag in ("4f", "8f"):
            shots = [{"id": "s", "start": 0, "dur": "120f", "layers": [
                {"id": "bg", "screen": True, "ui": {"type": "bg", "preset": "dark"}},
                {"id": "card", "ui": {"type": "card", "w": 1300, "h": 760}, "pos": [0, 0]},
                {"id": "cur", "ui": {"type": "cursor", "size": 50}, "size": 2, "pos": [300, 200],
                 "keys": [{"t": "30f", "dur": "40f", "to": {"x": -200, "y": -60}, "ease": "out-std"}]}],
                "camera": [{"t": 0, "floor": {"rate": "3%W/s"}}, {"t": 0, "arrive": {"from": {"x": 0.3}, "ease": "hit"}},
                           {"t": "30f", "follow": {"layer": "cur", "until": "70f", "lag": lag, "push": 1.2,
                                                   "frame": [0.42, 0.55]}}]}]
            pl, _ = self.compile(shots, canvas=(1920, 1080, 60))
            self.assertEqual(camlib.jumps_exact(pl), [], lag)
            self.assertFalse([w for w in pl.warn if "cam jump" in w], lag)
            g = self.group(pl, "follow")
            self.assertEqual((g["f0"], g["f1"]), (30, 70))

    def test_auto_enter_after_a_hot_cut_is_decay(self):
        """verify: after a whip-left exit capped at 180 %W/s the auto enter picked lead-in (51 %W/s in, C-7 WARN).
        After a cut >= camlib.HOT_CUT the auto enter must be a DECAY curve and the cut must keep in >= 0.8 x out."""
        bg = {"id": "bg", "screen": True, "ui": {"type": "bg", "preset": "dark"}}
        shots = [{"id": "s1", "start": 0, "dur": "96f", "exit": {"type": "whip-left"}, "layers": [dict(bg), card("c1", [0, 0])],
                  "camera": [{"t": 0, "floor": {"rate": "4%W/s"}}, {"t": 0, "arrive": {"from": {"z": 0.25, "rot": -5}}}]},
                 {"id": "s2", "start": "96f", "dur": "120f", "enter": {"type": "whip-left"}, "layers": [dict(bg), card("c2", [0, 0])],
                  "camera": [{"t": 0, "floor": {"rate": "3%W/s"}}]}]
        pl, _ = self.compile(shots, canvas=(1920, 1080, 60))
        ent = [g for g in pl.cam.groups if g["role"] == "enter" and g["f0"] == 96]
        self.assertTrue(ent)
        self.assertEqual(ent[0]["family"], "DECAY", ent[0]["name"])
        self.assertFalse([w for w in pl.warn if "cam cut drop" in w])


class FloorTests(CamCase):
    def test_floor_rate_and_lock_ramps(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "180f", "layers": [card("c", [0, 0])],
                               "camera": [{"t": 0, "floor": {"rate": "3%W/s", "dir": "in"}},
                                          {"t": "100f", "lock": {"reason": "click", "dur": "40f"}}]}])
        sp = P.cam_corner_speed(pl)
        self.assertTrue(np.all(sp[102:140] < 1e-6))                     # locked
        self.assertGreater(sp[60], 1.0)
        self.assertLess(sp[99], sp[70])                                 # ramp-out into the lock
        ramp_out = int(np.argmax(sp[:100] < 0.5 * sp[60]))
        self.assertLessEqual(ramp_out, 100 - 9)                         # >= 18 f linear ramp: half speed >= 9 f early
        self.assertGreater(sp[160], 0.5)                                # ramp-in after the lock
        self.assertLess(sp[142], sp[160])
        # without a lock the creep averages the written rate (corner %W/s)
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "120f", "layers": [card("c", [0, 0])],
                               "camera": [{"t": 0, "floor": {"rate": "3%W/s", "dir": "in"}}]}])
        sp = P.cam_corner_speed(pl)
        self.assertAlmostEqual(float(np.nanmean(sp[1:120])), 3.0, delta=0.15)
        self.assertGreater(sp[5], sp[110])                              # creep decelerates


class DesyncTests(CamCase):
    def test_desync(self):
        """4.9-5: orient ends DS_rot earlier and dolly ends DS_z later than pan, inside the shot (even shot index);
        odd shots make pan the late group."""
        mv = {"x": 0.1, "z": 0.2, "rot": 5, "dur": "40f", "ease": "travel"}
        lay = [card("c", [0, 0])]
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "100f", "layers": lay, "camera": [{"t": "20f", "move": dict(mv)}]},
                              {"id": "b", "start": "100f", "dur": "100f", "layers": lay, "camera": [{"t": "20f", "move": dict(mv)}]}])
        ga, gb = [g for g in pl.cam.groups if g["preset"] == "move"]
        ds_rot = camlib.clampi(round(0.12 * 40), 4, 8)
        ds_z = camlib.clampi(round(0.15 * 40), 6, 12)
        end = {ch: v[1] for ch, v in ga["chans"].items()}
        self.assertEqual(end["x"] - end["rot"], ds_rot)
        self.assertEqual(end["lm"] - end["x"], ds_z)
        self.assertEqual(ga["chans"]["lm"][0] - ga["chans"]["x"][0], 2)     # the late group also starts 2 f later
        self.assertLessEqual(max(end.values()), 100)
        lag = camlib._t50(ga)
        self.assertGreaterEqual(abs(lag["zoom"] - lag["pan"]), 3)            # C-9 half-way lag
        end = {ch: v[1] for ch, v in gb["chans"].items()}
        self.assertEqual(end["x"] - end["lm"], ds_z)                         # odd shot: pan is late
        # late ends stay inside the shot and before the next move
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "64f", "layers": lay, "camera": [{"t": "20f", "move": dict(mv)}]}])
        g = self.group(pl, "move")
        self.assertLessEqual(max(v[1] for v in g["chans"].values()), 64)
        # desync false keeps every channel in sync
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "100f", "layers": lay, "camera": [{"t": "20f", "move": dict(mv, desync=False)}]}])
        g = self.group(pl, "move")
        self.assertEqual({(v[0], v[1]) for v in g["chans"].values()}, {(20, 60)})

    def test_per_channel_ease_and_stage(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "160f", "layers": [card("c", [0, 0])],
                               "camera": [{"t": "10f", "move": {"x": 0.1, "z": 0.1, "dur": "90f", "desync": False,
                                                                "ease": {"x": "brake", "z": "glide"}, "stage": {"x": "+30f"}}}]}])
        g = self.group(pl, "move")
        self.assertEqual(g["chans"]["x"][2], "brake")
        self.assertEqual(g["chans"]["lm"][2], "glide")
        self.assertEqual(g["chans"]["x"][0], 40)
        self.assertEqual(g["chans"]["lm"][0], 10)


class ExitCapTests(CamCase):
    def test_exit_cap(self):
        """4.9-6: a synthetic launch of 40 %W over 20 f (peak 3.88 x 120 = 466 %W/s) is scaled to a peak of 180."""
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "100f", "layers": [card("c", [0, 0])],
                               "camera": [{"t": "80f", "move": {"x": 0.8, "dur": "20f", "ease": "launch"}}]}])
        g = self.group(pl, "move")
        self.assertEqual((g["role"], g["name"]), ("exit", "launch"))
        line = next(s for s in pl.info if "exit capped" in s)
        p0 = float(line.split("exit capped ")[1].split(" ->")[0])       # per-frame peak before the cap
        self.assertTrue(380 <= p0 <= 3.88 * 120.0, line)                 # frame averages sit below the continuous peak
        self.assertAlmostEqual(g["capped"], 180.0 / p0, delta=0.01)
        sp = P.cam_corner_speed(pl)
        self.assertAlmostEqual(float(np.nanmax(sp[80:100])), 180.0, delta=0.5)
        self.assertAlmostEqual(float(np.nanmax(sp[94:100])), 180.0, delta=0.5)
        self.assertTrue(any("exit capped" in s and "-> 180" in s for s in pl.info))

    def test_whip_cut_cap_needs_whip_blur_and_is_used_once(self):
        def shots():
            ex = {"type": "whip-left", "amount": 1.0, "ease": "launch", "dur": "24f", "cap": "400%W/s"}
            return [{"id": s, "start": f"{100 * i}f", "dur": "100f", "layers": [card("c", [0, 0])], "exit": dict(ex)}
                    for i, s in enumerate(("a", "b"))]
        pl, _ = self.compile(shots(), look={"whip_blur": True})
        sp = P.cam_corner_speed(pl)
        self.assertGreater(float(np.nanmax(sp[94:100])), 300)          # the first whip cut may reach 400
        self.assertLessEqual(float(np.nanmax(sp[94:100])), 400.5)
        self.assertLessEqual(float(np.nanmax(sp[194:200])), 180.5)     # the second one is clamped to 180
        self.assertTrue(any("cam exit cap b" in w for w in pl.warn))
        pl, _ = self.compile(shots())
        sp = P.cam_corner_speed(pl)
        self.assertLessEqual(float(np.nanmax(sp[94:100])), 180.5)      # no whip_blur: 180
        self.assertTrue(any("cam exit cap a" in w for w in pl.warn))

    def test_null_exit_cuts_on_the_creep_and_carry_holds_speed(self):
        lay = [card("c", [0, 0])]
        cam = [{"t": 0, "floor": {"rate": "4%W/s", "dir": "in"}}, {"t": "10f", "move": {"x": 0.2, "dur": "30f", "ease": "travel"}}]
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "90f", "layers": lay, "camera": [dict(c) for c in cam]}])
        sp_null = P.cam_corner_speed(pl)
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "90f", "layers": lay, "camera": [dict(c) for c in cam],
                               "exit": {"type": "carry"}}])
        sp_carry = P.cam_corner_speed(pl)
        self.assertLess(float(sp_null[89]), 6.0)                       # null exit: the creep is still slow at the cut
        self.assertGreater(float(sp_carry[89]), 2 * float(sp_null[89]))


class PlanLevelTests(CamCase):
    def test_cam_v3_plan(self):
        """4.9-4: the section 5 camera chains meet every camera target (C-1..C-13, C-16); values near section 5.7."""
        write_grid(os.path.join(self.tmp.name, "assets", "grid.png"))
        pl, out = self.compile_dict(camdemo_plan(), name="camdemo.plan.json")
        rows = {r[0]: r for r in pl.cam_summary["rows"]}
        for code in [f"C-{i}" for i in range(1, 14)] + ["C-16"]:
            self.assertIn(code, rows)
            self.assertEqual(rows[code][4], "ok", rows[code])
        s = pl.cam_summary
        self.assertEqual(len(s["jumps"]), 0)
        self.assertEqual(s["stops"], [])
        self.assertLessEqual(max(s["ends"].values()), 180.5)
        names, fams = s["names"], s["families"]
        self.assertGreaterEqual(len(set(names)), 10)
        self.assertEqual(len(set(fams)), 5)
        self.assertLessEqual(max(names.count(n) for n in names) / len(names), 0.2)
        bands = s["bands"]
        self.assertTrue(0.25 <= bands[0] <= 0.45, bands)               # spec 5.7: 0.37 / 0.33 / 0.13 / 0.11 / 0.03 / 0.02
        self.assertTrue(0.25 <= bands[1] <= 0.42, bands)
        self.assertLessEqual(bands[4] + bands[5], 0.10)
        long_moves = [g for g in pl.cam.groups if g["preset"] != "floor" and g["dur"] >= 60]
        self.assertEqual(len(long_moves), 2)
        cuts = {c: (o, i) for c, o, i in s["cuts"]}
        self.assertEqual(sorted(cuts), [78, 168, 372, 600])
        self.assertLess(cuts[78][0], 10)                                  # S1 lands on its creep
        self.assertLess(cuts[372][0], 10)                                 # S3 cuts on the creep (null exit)
        self.assertGreaterEqual(cuts[168][1], 0.8 * cuts[168][0])
        self.assertGreaterEqual(cuts[600][1], 0.8 * cuts[600][0])
        lagged, multi = s["lag"]
        self.assertGreaterEqual(lagged / max(multi, 1), 0.4)
        self.assertIn("cam summary:", out)
        self.assertNotEqual(s["tempo"]["status"]["one_tempo"], "FAIL")    # C-17: index ~0.29, refs <= 0.33
        self.assertIn("cam tempo:", out)



def tempo_one_tempo_shots():
    """the v3-r8 pattern: 5 shots, each on a 6 %W/s floor with one arrive and one push of the same size and length."""
    out, t = [], 0
    for i, n in enumerate((120, 150, 180, 150, 210)):
        out.append({"id": f"s{i}", "start": f"{t}f", "dur": f"{n}f", "layers": [card("c", [0, 0])],
                    "camera": [{"t": 0, "floor": {"rate": "6%W/s", "dir": "in"}},
                               {"t": 0, "arrive": {"from": {"z": 0.12}, "dur": "40f", "ease": "settle"}},
                               {"t": f"{n // 2}f", "push": {"to": [40, 0], "ratio": 1.12, "dur": "40f", "ease": "travel"}}]})
        t += n
    return out


def tempo_contrast_shots():
    """reference-like contrast: floors 1.5 %W/s (still), holds under the reads, accents of different heights and shapes
    (hit / settle entries, a 0.9 W snap, two glides, short travels), a settle end card."""
    L = [card("c", [0, 0]), card("d", [300, 120])]
    fl = {"t": 0, "floor": {"rate": "1.5%W/s", "dir": "in"}}
    return [
        {"id": "a", "start": "0f", "dur": "90f", "layers": [dict(x) for x in L],
         "camera": [dict(fl), {"t": 0, "arrive": {"from": {"z": 0.12}, "dur": "40f", "ease": "settle"}}]},
        {"id": "b", "start": "90f", "dur": "120f", "layers": [dict(x) for x in L],
         "camera": [dict(fl), {"t": 0, "arrive": {"from": {"x": -0.12}, "dur": "16f", "ease": "hit"}},
                    {"t": "62f", "move": {"x": 0.2, "dur": "26f", "ease": "travel"}}]},
        {"id": "c", "start": "210f", "dur": "200f", "layers": [dict(x) for x in L],
         "camera": [dict(fl), {"t": 0, "arrive": {"from": {"x": -0.3}, "dur": "16f", "ease": "hit"}},
                    {"t": "20f", "move": {"z": 0.06, "dur": "60f", "ease": "glide"}},
                    {"t": "120f", "move": {"x": 0.9, "dur": "16f", "ease": "travel"}}]},
        {"id": "d", "start": "410f", "dur": "210f", "layers": [dict(x) for x in L],
         "camera": [dict(fl), {"t": 0, "arrive": {"from": {"z": 0.05}, "dur": "30f", "ease": "lead-in"}},
                    {"t": "40f", "move": {"z": 0.10, "dur": "84f", "ease": "glide"}},
                    {"t": "150f", "move": {"x": -0.15, "dur": "28f", "ease": "travel"}}]},
        {"id": "e", "start": "620f", "dur": "150f", "layers": [dict(x) for x in L],
         "camera": [{"t": 0, "arrive": {"from": {"z": 0.08}, "dur": "34f", "ease": "settle"}},
                    {"t": "50f", "move": {"z": 0.03, "dur": "50f", "ease": "travel-long"}}]},
    ]


def tempo_m(**kw):
    """a tempo_metrics()-shaped dict for tempo_rows (defaults: a reference-like 10 s teaser)."""
    m = {"time_s": 10.0, "bands": [0.38, 0.17, 0.14, 0.09, 0.05, 0.02], "still_share": 0.38, "still_longest_s": 2.0,
         "creep_longest_s": 0.4, "creep_ge1_share": 0.0, "creep_runs": [], "clear_share": 0.59, "midshot_clear": 0.5,
         "hold_share": 0.33, "n_holds": 3, "n_moves": 8, "move_dur_med": 0.6, "n_pulses": 8, "pulses_per_10s": 8.0,
         "pulses": [], "snaps": 2, "shape_shares": {}, "pulse_peak_q": [33.0, 64.0, 132.0], "accent_ratio": 4.0,
         "pulse_spread": 3.0, "same_height_share": 0.25, "one_tempo": 0.12, "max_shape": "travel", "max_shape_share": 0.4}
    m.update(kw)
    return m


class TempoTests(CamCase):
    """C-17 camera tempo contrast (camlib.tempo_series / tempo_metrics / tempo_rows); calibrate REPORT section 4."""

    def test_smooth_mean_matches_the_motioncheck_window(self):
        rng = np.random.default_rng(3)
        x = rng.normal(10, 5, 97)
        x[[0, 5, 6, 40, 96]] = np.nan
        for w in (3, 12, 13):
            h = w // 2
            ref = []
            for i in range(len(x)):
                seg = x[max(0, i - h):i + h + 1]
                seg = seg[np.isfinite(seg)]
                ref.append(seg.mean() if len(seg) else np.nan)
            np.testing.assert_allclose(camlib.smooth_mean(x, w), ref, rtol=1e-12, atol=1e-12)

    def test_floor_of_3_is_still_and_2_is_a_hold(self):
        """a 3 %W/s floor sits in the < 4.5 band (still) but reads CLEAR (pan >= 3); <= 2 %W/s is a measured hold."""
        t = np.arange(180) / 60
        for rate, clear, hold in ((3.2, 1.0, 0.0), (2.0, 0.0, 1.0)):
            c = np.full(180, rate)
            m = camlib.tempo_metrics([{"t0": 0.0, "t1": 3.0, "t": t, "corner": c, "clear": c >= 3.0}], 60)
            self.assertEqual(m["still_share"], 1.0)
            self.assertEqual(m["creep_ge1_share"], 0.0)
            self.assertAlmostEqual(m["clear_share"], clear)
            self.assertAlmostEqual(m["hold_share"], hold)

    def test_pulse_shapes(self):
        """decaying entry at the cut, snap (>= 100 %W/s, FWHM <= 0.5 s), glide (FWHM >= 0.6 s), travel."""
        t = np.arange(240) / 60
        bell = lambda at, pk, fw: pk * np.exp(-0.5 * ((t - at) / (fw / 2.3548)) ** 2)   # noqa: E731
        c = 1.0 + bell(1.0, 200, 0.2) + bell(2.0, 30, 0.3) + bell(3.2, 25, 0.9)
        c[:12] = np.maximum(c[:12], 60 * np.exp(-np.arange(12) / 4))
        m = camlib.tempo_metrics([{"t0": 0.0, "t1": 4.0, "t": t, "corner": c, "clear": c >= 3.0}], 60)
        self.assertEqual([p["shape"] for p in m["pulses"]], ["decay-entry", "snap", "travel", "glide"])
        self.assertEqual(m["snaps"], 1)

    def test_tempo_rows_fail_only_for_one_tempo_without_holds(self):
        rows, warns, fails, st = camlib.tempo_rows(tempo_m(), 5)
        self.assertEqual((warns, fails), ([], []))
        self.assertTrue(all(r[0] == "C-17" for r in rows))
        self.assertEqual(set(st.values()), {"ok"})
        one = dict(one_tempo=0.6, same_height_share=0.65, midshot_clear=0.92, pulse_peak_q=[50.0, 60.0, 66.0], pulse_spread=1.3)
        rows, warns, fails, st = camlib.tempo_rows(tempo_m(**one, hold_share=0.0, clear_share=0.93), 5)
        self.assertEqual(len(fails), 1)
        self.assertIn("cam one tempo", fails[0])
        self.assertEqual(st["one_tempo"], "FAIL")
        self.assertTrue(any(w.startswith("cam never rests") for w in warns))
        self.assertTrue(any(w.startswith("cam accents one height") for w in warns))
        rows, warns, fails, st = camlib.tempo_rows(tempo_m(**one, hold_share=0.2), 5)   # it rests: WARN only
        self.assertEqual(fails, [])
        self.assertEqual(st["one_tempo"], "WARN")
        rows, warns, fails, st = camlib.tempo_rows(tempo_m(**one, hold_share=0.0, time_s=2.5), 1)   # a template
        self.assertEqual(fails, [])
        self.assertEqual(st["one_tempo"], "n/a")
        crawl = dict(creep_ge1_share=0.5, creep_runs=[{"shot": "a", "t0": 0.2, "t1": 1.5, "dur": 1.3, "speed_med": 8.0}])
        rows, warns, fails, st = camlib.tempo_rows(tempo_m(**crawl, time_s=2.5), 1)       # creep is judged at any length
        self.assertEqual(st["creep"], "WARN")
        self.assertIn("a f12-f90", warns[0])

    def test_one_tempo_plan_fails_c17(self):
        """uniform pushes on a 6 %W/s floor in every shot (the v3-r8 pattern) -> C-17 FAIL plus the rest / move WARNs."""
        pl, out = self.compile(tempo_one_tempo_shots())
        tm, st = pl.cam_summary["tempo"]["metrics"], pl.cam_summary["tempo"]["status"]
        self.assertGreater(tm["one_tempo"], 0.45)
        self.assertLess(tm["hold_share"], 0.10)
        self.assertGreater(tm["clear_share"], 0.88)
        self.assertEqual(st["one_tempo"], "FAIL")
        self.assertEqual(st["rest"], "WARN")
        self.assertEqual(st["moves"], "WARN")
        self.assertTrue(any(f.startswith("cam one tempo") and "C-17" in f for f in pl.fails), pl.fails)
        self.assertIn("C-17", out)

    def test_contrast_plan_passes_c17(self):
        pl, out = self.compile(tempo_contrast_shots())
        tm, st = pl.cam_summary["tempo"]["metrics"], pl.cam_summary["tempo"]["status"]
        self.assertEqual(set(st.values()), {"ok"}, pl.cam_summary["tempo"]["rows"])
        self.assertLess(tm["one_tempo"], 0.33)
        self.assertGreaterEqual(tm["pulse_spread"], 1.5)
        self.assertGreaterEqual(tm["hold_share"], 0.10)
        self.assertGreaterEqual(tm["snaps"], 1)
        self.assertFalse([f for f in pl.fails if "C-17" in f])
        self.assertFalse([w for w in pl.warn if "C-17" in w])

class EnvelopeTests(CamCase):
    """C-18 accent envelopes (camlib.envelope_accents / plan_envelopes / envelope_rows), r10: the r9 complaint "the
    same ease keeps being used" = two hero accents with one front-loaded envelope."""

    @staticmethod
    def acc(peak, fam, ease, f=0, mid=True, attack=3, decay=12):
        asym = {"front": 0.2, "sym": 0.5, "back": 0.9}[fam]
        return dict(peak=peak, family=fam, ease=ease, preset="push", shot="s", f=f, mid=mid, attack=attack, decay=decay,
                    asym=asym)

    def test_lib_curve_families(self):
        fam = {k: camlib.env_family(v) for k, v in camlib.LIB_ASYM.items()}
        for k in ("hit", "settle", "lead", "glide", "creep"):
            self.assertEqual(fam[k], "front", k)
        for k in ("travel", "travel-long", "brake", "whip"):
            self.assertEqual(fam[k], "sym", k)
        for k in ("cruise", "launch"):
            self.assertEqual(fam[k], "back", k)
        self.assertAlmostEqual(camlib.LIB_ASYM["brake"], 0.59, delta=0.02)

    def test_envelope_accents_on_a_raw_trace(self):
        c = np.full(200, 1.0)
        c[0] = np.nan
        c[40:44] = [30, 70, 120, 160]                  # front-loaded: 4 f up, 12 f down
        c[44:56] = 160 * np.exp(-np.arange(1, 13) / 3.5)
        c[100:112] = np.linspace(10, 150, 12)          # back-loaded: 12 f up, 2 f down
        c[112:114] = [60, 5]
        acc = camlib.envelope_accents(c, 60)
        self.assertEqual(len(acc), 2, acc)
        a, b = acc
        self.assertEqual((a["family"], b["family"]), ("front", "back"))
        self.assertLessEqual(a["attack"], 4)
        self.assertGreaterEqual(a["decay"], 8)
        self.assertGreaterEqual(b["attack"], 10)
        self.assertTrue(a["mid"] and b["mid"])

    def test_rules(self):
        rows, warns, st = camlib.envelope_rows([self.acc(285, "front", "lead", 505), self.acc(208, "front", "lead", 269)])
        self.assertEqual(st["hero"], "WARN")
        self.assertIn("cam hero accents one envelope", warns[0])
        self.assertIn("'brake'", warns[0])
        rows, warns, st = camlib.envelope_rows([self.acc(285, "front", "lead"), self.acc(208, "sym", "brake")])
        self.assertEqual((st["hero"], warns), ("ok", []))
        rows, warns, st = camlib.envelope_rows([self.acc(285, "front", "lead"), self.acc(208, "front", "glide")])
        self.assertEqual(st["hero"], "ok")                                     # the plan rule needs the same ease too
        whip = dict(self.acc(400, "sym", "whip"), preset="whip")
        rows, warns, st = camlib.envelope_rows([whip, self.acc(208, "front", "lead"), self.acc(90, "front", "lead")])
        self.assertEqual(st["hero"], "WARN")                                   # the whip is not a hero accent
        self.assertNotIn("whip", warns[0].split("(C-18)")[0])
        cut = self.acc(300, "front", "lead", mid=False)
        rows, warns, st = camlib.envelope_rows([cut, self.acc(208, "front", "lead")])
        self.assertEqual(st["hero"], "n/a")                                    # a cut entry is not mid-shot
        # render (no ease names): a front / back pair warns, a symmetric pair does not
        r = camlib.envelope_rows([self.acc(264, "front", None), self.acc(200, "front", None)], ease_names=False)
        self.assertEqual(r[2]["hero"], "WARN")
        r = camlib.envelope_rows([self.acc(549, "sym", None), self.acc(422, "sym", None)], ease_names=False)
        self.assertEqual(r[2]["hero"], "ok")
        self.assertNotIn("drive", r[2])
        # one ease drives >= 3 accents above 60; >= 70 % front-loaded
        many = [self.acc(p, "front", "lead", f=i) for i, p in enumerate((150, 120, 90, 40))]
        rows, warns, st = camlib.envelope_rows(many)
        self.assertEqual((st["drive"], st["front"]), ("WARN", "WARN"))
        rows, warns, st = camlib.envelope_rows(many[:3])
        self.assertEqual(st["front"], "n/a")                                   # fewer than 4 accents above 30

    def envelope_plan(self, e1, e2):
        lay = [{"id": "c1", "pos": [-200, 0], "ui": dict(CARD)}, {"id": "c2", "pos": [220, 60], "ui": dict(CARD)}]
        return [{"id": "a", "start": 0, "dur": "240f", "layers": lay,
                 "camera": [{"t": 0, "cut": True}, {"t": 0, "floor": {"rate": "2%W/s", "dir": "auto"}},
                            {"t": "60f", "push": {"to": "c1", "ratio": 1.3, "dur": "22f", "ease": e1}},
                            {"t": "150f", "push": {"to": "c2", "ratio": 1.25, "dur": "20f", "ease": e2}}]}]

    def test_plan_c18_two_lead_pushes_warn_and_a_brake_clears_it(self):
        pl, out = self.compile(self.envelope_plan("lead", "lead"))
        env = pl.cam_summary["envelope"]
        self.assertEqual(env["status"]["hero"], "WARN")
        self.assertEqual([a["ease"] for a in env["accents"] if a["mid"]], ["lead", "lead"])
        self.assertTrue(all(a["family"] == "front" for a in env["accents"] if a["mid"]))
        self.assertTrue([w for w in pl.warn if w.startswith("cam hero accents one envelope") and "a push f" in w], pl.warn)
        self.assertIn("cam envelopes (C-18", out)
        self.assertFalse([f for f in pl.fails if "C-18" in f])                 # WARN only
        pl, out = self.compile(self.envelope_plan("brake", "lead"))
        env = pl.cam_summary["envelope"]
        self.assertEqual(env["status"]["hero"], "ok")
        self.assertEqual([a["family"] for a in env["accents"] if a["mid"]], ["sym", "front"])
        self.assertFalse([w for w in pl.warn if "C-18" in w])

    def test_examples_have_no_tempo_or_envelope_warnings(self):
        """r10: the shipped examples obey C-17 / C-18 (floors <= 3 %W/s, varied accents, distinct hero envelopes)."""
        files = [SKILL / "examples" / "demo-chain.json"] + sorted((SKILL / "examples" / "templates").glob("*.json"))
        for f in files:
            with self.subTest(example=f.name):
                pl = P.Plan(str(f), out_dir=self.tmp.name)
                with contextlib.redirect_stdout(io.StringIO()):
                    _, rows = P.compile_plan(pl, render=False)
                    P.check(pl, rows)
                self.assertEqual(pl.fails, [], pl.fails)
                self.assertFalse([w for w in pl.warn if "C-17" in w or "C-18" in w], [w for w in pl.warn if "C-1" in w])


class AnticExemptionTests(CamCase):
    def c8(self, rev, keep=True):
        """arrive (zoom out, kept), an 8 f zoom-in reversal of `rev`, then a larger zoom-out 1 f later."""
        bg = {"id": "bg", "screen": True, "ui": {"type": "bg", "preset": "dark"}}
        zr = 1 - 1 / (1 + rev)
        arr = {"from": {"z": 0.2}, "dur": "40f", "ease": "settle"}
        if keep:
            arr["keep_dir"] = True
        shots = [{"id": "a", "start": 0, "dur": "200f", "layers": [dict(bg), card("c", [0, 0])],
                  "camera": [{"t": 0, "floor": {"rate": "3%W/s", "dir": "in"}},
                             {"t": 0, "arrive": arr},
                             {"t": "60f", "move": {"z": zr, "dur": "8f", "ease": "travel", "desync": False}},
                             {"t": "69f", "move": {"z": -0.15, "dur": "34f", "ease": "travel", "desync": False}}]}]
        pl, _ = self.compile(shots, canvas=(1920, 1080, 60))
        return pl, next(g for g in pl.cam.groups if g["f0"] == 60)

    def test_small_reversal_before_a_push_is_an_antic(self):
        """spec 3: a zoom reversal <= 4 % over <= 10 f ending <= 2 f before a larger opposite move is tagged antic and
        is exempt from C-8; a 6 % reversal is not."""
        pl, g = self.c8(0.03)
        self.assertLessEqual(camlib._zpct(g), 0.04)
        self.assertTrue(g.get("antic"))
        self.assertEqual(pl.cam_summary["yoyo"], [])
        self.assertTrue([i for i in pl.info if "antic (C-8 exempt)" in i])
        pl, g = self.c8(0.06)
        self.assertGreater(camlib._zpct(g), 0.04)
        self.assertFalse(g.get("antic"))
        self.assertEqual(pl.cam_summary["yoyo"], ["a"])

    def test_antic_does_not_flip_the_enter(self):
        """compose's yo-yo auto-fix reads the main move after a small zoom antic: no flip without keep_dir (3 %);
        a 6 % reversal is a real move and still flips the enter."""
        pl, g = self.c8(0.03, keep=False)
        self.assertFalse([w for w in pl.warn if w.startswith("cam yo-yo fixed")], pl.warn)
        self.assertTrue(g.get("antic"))
        pl, g = self.c8(0.06, keep=False)
        self.assertTrue([w for w in pl.warn if w.startswith("cam yo-yo fixed")], pl.warn)

    def test_v4_curves_have_families(self):
        for nm in ("enter", "enter-quick", "enter-long", "move", "move-long", "wind", "release", "leave", "spring-leg"):
            self.assertIn(nm, camlib.OTHER_FAMILY)
        self.assertEqual(camlib.OTHER_FAMILY["enter"], "FRONT")
        self.assertEqual(camlib.OTHER_FAMILY["leave"], "ACCEL")


@unittest.skipUnless(V2_PLAN.exists(), f"v2 demo plan not found: {V2_PLAN}")
class V2RecompileTests(CamCase):
    def test_cam_v2_recompiled(self):
        """4.9-3: the v2 plan with the v3 defaults ("camera_legacy": "auto" reads its retired ease names as auto)."""
        pl = P.Plan(str(V2_PLAN))
        pl.p["camera_legacy"] = "auto"
        with contextlib.redirect_stdout(io.StringIO()):
            cmds, rows = P.compile_plan(pl, render=False)
            P.check(pl, rows)
        s = pl.cam_summary
        secs = (pl.cam.shots[-1]["f1"]) / pl.F
        self.assertLessEqual(len(s["jumps"]) / secs * 10, 1.0)
        self.assertEqual(s["stops"], [])
        self.assertGreaterEqual(len(set(s["names"])), 8)
        self.assertLessEqual(max(s["ends"].values()), 180.5)
        self.assertLessEqual(len(s["yoyo"]), 1)
        # the v2 plan as written (explicit retired names kept) still compiles
        pl = P.Plan(str(V2_PLAN))
        with contextlib.redirect_stdout(io.StringIO()):
            cmds, rows = P.compile_plan(pl, render=False)
            P.check(pl, rows)
        self.assertGreater(len(cmds), 0)


def _exe():
    e = os.environ.get("ASTRACUT_EXE")
    if e and os.path.exists(e):
        return e
    c = sorted(glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "AstraCut", "MCP", "bin", "live-*", "starcut.exe")))
    return c[-1] if c else None


KEYTEST_DIR = os.environ.get("SAAS_CAM_KEYTEST")


@unittest.skipUnless(KEYTEST_DIR and _exe(), "slow headless key test: set SAAS_CAM_KEYTEST to an output folder")
class HeadlessKeyTest(unittest.TestCase):
    """4.9-11 (tools section 7.4): per-channel curves on keys 1 f apart (x on an out curve, stretch_y + position_y
    linear), and a baseline bar grow: stretch_y 0.2 -> 1 with position_y compensation on the same keys keeps the bottom
    edge within 1 px. Exports headless into a new folder under SAAS_CAM_KEYTEST (never overwrites)."""

    def test_keytest(self):
        from PIL import Image
        W, H, F = 1280, 720, 60
        out = os.path.join(KEYTEST_DIR, time.strftime("kt-%Y%m%d-%H%M%S"))
        os.makedirs(os.path.join(out, "f"))
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        im.paste((255, 255, 255, 255), (590, 310, 690, 410))
        png = os.path.join(out, "white.png")
        im.save(png)
        base = {"scale": 1.0, "rotation": 0.0, "position_x": 0.0, "position_y": 0.0, "opacity": 1.0}
        comp = lambda s: 50.0 * (1 - s) / (H / 2)            # y down, unit H/2: keeps the bottom edge at y 410
        keys = [dict(base, time=0.0, position_x=-0.5, channels=4, curve=[0.16, 1, 0.3, 1]),
                dict(base, time=1 / F, stretch_y=0.2, position_y=comp(0.2), channels=1024 | 8),
                dict(base, time=1.0, position_x=0.5, channels=4),
                dict(base, time=61 / F, stretch_y=1.0, position_y=0.0, channels=1024 | 8)]
        clip = {"id": 5, "asset_id": 3, "enabled": True, "start": 0.0, "in_point": 0.0, "duration": 1.5, "speed": 1.0,
                "volume": 1.0, "opacity": 1.0, "scale": 1.0, "rotation": 0.0, "brightness": 0.0, "contrast": 1.0,
                "saturation": 1.0, "fade_in": 0.0, "fade_out": 0.0, "position_x": 0.0, "position_y": 0.0,
                "crop_left": 0.0, "crop_right": 0.0, "crop_top": 0.0, "crop_bottom": 0.0, "flip_horizontal": False,
                "flip_vertical": False, "keyframes": keys, "blend": "Normal", "keep_pitch": True, "reduce_noise": False,
                "normalize_loudness": False, "blend_enabled": True, "canvas": {"kind": "none"}, "reversed": False,
                "speed_curve": "None", "voice": "None", "vocals": "Keep"}
        proj = {"version": 1, "name": "keytest", "width": W, "height": H, "fps": F,
                "assets": [{"id": 3, "path": png, "name": "white.png", "kind": "Image", "duration": 5.0, "width": W,
                            "height": H, "has_audio": False}],
                "tracks": [{"id": 4, "name": "Video 2", "kind": "Video", "muted": False, "hidden": False, "locked": False, "clips": [clip]},
                           {"id": 1, "name": "Video 1", "kind": "Video", "muted": False, "hidden": False, "locked": False, "clips": []},
                           {"id": 2, "name": "Audio 1", "kind": "Audio", "muted": False, "hidden": False, "locked": False, "clips": []}],
                "overlays": [], "markers": [], "effects": [], "cover": None, "next_id": 6}
        pj = os.path.join(out, "kt.starcut.json")
        with open(pj, "w", encoding="utf-8") as f:
            json.dump(proj, f)
        mp4 = os.path.join(out, "kt.mp4")
        r = subprocess.run([_exe(), "--project", pj, "--export", mp4], capture_output=True, text=True, encoding="utf-8", timeout=600)
        self.assertTrue(os.path.exists(mp4), r.stdout[-2000:] + r.stderr[-2000:])
        subprocess.run(["ffmpeg", "-loglevel", "error", "-i", mp4, "-fps_mode", "passthrough", os.path.join(out, "f", "%03d.png")], check=True)
        curve = [0.16, 1, 0.3, 1]
        for f in (1, 15, 30, 45, 61):
            a = np.asarray(Image.open(os.path.join(out, "f", f"{f + 1:03d}.png")).convert("L")) >= 128
            ys, xs = np.nonzero(a)
            xc = (xs.min() + xs.max() + 1) / 2
            top, bot = ys.min(), ys.max() + 1
            p = float(camlib.bez(curve, np.array([f / F]))[0])
            self.assertAlmostEqual(xc, 320 + 640 * p, delta=1.0, msg=f"f{f} x")
            s = 0.2 + 0.8 * (f - 1) / 60
            self.assertAlmostEqual(bot - top, 100 * s, delta=1.0, msg=f"f{f} height")
            self.assertAlmostEqual(bot, 410, delta=1.0, msg=f"f{f} bottom edge")


if __name__ == "__main__":
    unittest.main()
