"""Fast tests for skills/astracut-saas-motion/scripts/plan.py (camera null, presets, framing math, checks).
No AstraCut and no rendering: plans compile in check mode (render=False)."""
import contextlib
import io
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

SKILL = Path(__file__).resolve().parents[1] / "skills" / "astracut-saas-motion"
sys.path.insert(0, str(SKILL / "scripts"))
import plan as P  # noqa: E402

CARD = {"type": "card", "w": 240, "h": 140, "radius": 18, "fill": "#262a40"}


def layer(lid, pos, **kw):
    d = {"id": lid, "pos": pos, "ui": dict(CARD)}
    d.update(kw)
    return d


class PlanCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def compile(self, shots, lens=None, camera=None, canvas=(960, 540, 60), checks=False, **top):
        plan = {"project": "p.starcut.json", "canvas": list(canvas), "shots": shots, **top}
        if lens is not None:
            plan["lens"] = lens
        if camera is not None:
            plan["camera"] = camera
        path = os.path.join(self.tmp.name, "plan.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(plan, f)
        pl = P.Plan(path)
        cmds, rows = P.compile_plan(pl, render=False)
        if checks:
            with contextlib.redirect_stdout(io.StringIO()):
                P.check(pl, rows)
        return pl, cmds

    @staticmethod
    def motion(cmds):
        return next(c for c in cmds if "motion" in c)

    @staticmethod
    def camera_set(cmds):
        return json.loads(next(c["c"][2] for c in cmds if "c" in c and c["c"][:2] == ["set", "/camera"]))

    @staticmethod
    def screen_point(pl, lid, f):
        rec = next(r for r in pl.recs if r.lid == lid)
        _, _, Hm = P.layer_quad(pl, rec, f)
        q = Hm @ np.array([0.0, 0.0, 1.0])
        return q[0] / q[2], q[1] / q[2]


class EaseTests(unittest.TestCase):
    def test_new_camera_eases_and_old_names(self):
        self.assertEqual(P.EASE["land"], [0.15, 0.25, 0, 1])
        self.assertEqual(P.EASE["land-hard"], [0, -0.2, 0.08, 1])
        self.assertEqual(P.EASE["beat"], [0.60, 0.14, 0.12, 0.81])
        self.assertEqual(P.EASE["exit"], [0.85, 0.03, 0.73, 0.31])
        self.assertEqual(P.EASE["exit-soft"], [0.15, 0, 0.65, 0.17])
        # camera v3: the old whip is "whip-legacy", "whip" is the library bell (gap2/spec 1.2)
        self.assertEqual(P.EASE["whip-legacy"], [0.75, 0.1, 0.3, 0.85])
        self.assertEqual(P.EASE["whip"], [0.45, 0, 0.56, 1])
        for old in ("linear", "out", "inout", "in-strong", "snap", "pullback", "overshoot"):
            self.assertIn(old, P.EASE)
        for new in ("hit", "settle", "lead-in", "glide-in", "settle-stop", "lead", "glide", "travel", "travel-long",
                    "brake", "cruise", "launch", "creep", "ramp-out", "ramp-in"):
            self.assertIn(new, P.EASE)

    def test_sub_curve_reproduces_the_first_part(self):
        c = P.EASE["exit"]
        u1 = 23 / 24
        sc = P.sub_curve(c, u1)
        y1 = P.bezier_y(c, u1)
        for x in (0.1, 0.3, 0.5, 0.8, 0.95):
            self.assertAlmostEqual(P.bezier_y(sc, x) * y1, P.bezier_y(c, x * u1), places=4)


class CameraNullTests(PlanCase):
    def test_camera_compiles_to_a_null_pair_and_camera_stays_keyless(self):
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [layer("c", [0, 0])],
                                  "camera": [{"t": 0, "z": 0, "ease": "beat"}, {"t": "60f", "z": 0.2, "x": 0.1}]}])
        m = self.motion(cmds)
        self.assertEqual(m["camera_parent"], P.CAM_DOLLY)
        root, dolly = m["nulls"][P.CAM_ROOT], m["nulls"][P.CAM_DOLLY]
        self.assertEqual(dolly["_parent"], P.CAM_ROOT)
        F = pl.focal
        self.assertAlmostEqual(dolly["pose"]["keys"][-1]["z"], -F * 0.2, places=6)   # null z = -F * push fraction
        self.assertAlmostEqual(root["pose"]["keys"][-1]["x"], 0.1, places=6)
        self.assertEqual(root["pose"]["keys"][0]["curve"], P.EASE["beat"])
        cam = self.camera_set(cmds)
        self.assertNotIn("keys", cam)
        self.assertEqual((cam["zoom"], cam["x"], cam["y"]), (1, 0, 0))
        self.assertEqual(m["motion"]["rig"]["focal_mm"], 50)

    def test_focal_override_and_default(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "30f", "layers": [layer("c", [0, 0])]}])
        self.assertAlmostEqual(pl.focal, 50 / 72)
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "30f", "layers": [layer("c", [0, 0])]}], lens={"focal_mm": 35})
        self.assertAlmostEqual(pl.focal, 35 / 72)
        self.assertEqual(self.motion(cmds)["motion"]["rig"]["focal_mm"], 35)

    def test_screen_layers_parent_to_children_of_the_camera_null(self):
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "camera": [{"t": "10f", "push": {"ratio": 1.4}}],
                                  "layers": [{"id": "bg", "ui": {"type": "bg", "w": 960, "h": 540}, "screen": True},
                                             layer("card", [0, 0]),
                                             {"id": "cap", "kind": "text", "text": "Hi", "pos": [0, 200], "screen": True}]}])
        m = self.motion(cmds)
        self.assertEqual(m["parents"]["a.bg"], P.CAM_BACK)
        self.assertEqual(m["parents"]["a.cap"], P.CAM_FRONT)
        # motion v4 structure: an unrigged world layer hangs on the shot root (an identity null); structure false = none
        self.assertEqual(m["parents"]["a.card"], "shot:a")
        _, c2 = self.compile([{"id": "a", "start": 0, "dur": "60f", "camera": [{"t": "10f", "push": {"ratio": 1.4}}],
                               "layers": [layer("card", [0, 0])]}], structure=False)
        self.assertNotIn("a.card", self.motion(c2)["parents"])
        F = pl.focal
        front, back = m["nulls"][P.CAM_FRONT]["pose"], m["nulls"][P.CAM_BACK]["pose"]
        self.assertAlmostEqual(front["zoom"], (F - front["z"]) / F, places=5)   # size compensation
        self.assertAlmostEqual(back["zoom"], (F - back["z"]) / F, places=5)
        # overlays end up nearer than the pushed content (AstraCut draws by camera depth), plates farther
        p_max = max(pl.cam.value(f)["z"] for f in range(61))
        self.assertGreater(front["z"], F * p_max)
        self.assertLess(back["z"], 0)

    def test_shot_camera_keys_are_shot_relative_and_cut_resets(self):
        pl, _ = self.compile([
            {"id": "a", "start": 0, "dur": "60f", "layers": [layer("c", [0, 0])],
             "camera": [{"t": 0, "z": 0.1}, {"t": "60f", "z": 0.3}]},
            {"id": "b", "start": "60f", "dur": "60f", "layers": [layer("c", [0, 0])],
             "camera": [{"t": 0, "cut": True, "x": 0.2}]}])
        cam = pl.cam
        self.assertAlmostEqual(cam.value(30)["z"], 0.2)
        self.assertAlmostEqual(cam.value(60)["z"], 0.0)        # cut: unspecified values reset
        self.assertAlmostEqual(cam.value(60)["x"], 0.2)
        # keys: old view on frame 59, the new view right after it and on the cut frame
        times = [round(t * 60, 4) for t, _, _ in cam.keys]
        self.assertIn(59.0, times)
        self.assertIn(round((59 / 60 + P.CUT_EPS) * 60, 4), times)
        jump = next(v for t, v, _ in cam.keys if abs(t - (59 / 60 + P.CUT_EPS)) < 1e-9)
        self.assertAlmostEqual(jump["x"], 0.2)

    def test_emitted_keys_reproduce_the_composed_camera(self):
        pl, _ = self.compile([
            {"id": "a", "start": 0, "dur": "120f", "exit": {"type": "whip-left"}, "layers": [layer("c", [100, -50])],
             "camera": [{"t": 0, "arrive": {"from": {"z": 0.25, "rot": -4}}}, {"t": 0, "drift": {}},
                        {"t": "40f", "push": {"to": "c", "ratio": 1.4}}, {"t": "60f", "move": {"x": 0.1, "dur": "40f"}}]},
            {"id": "b", "start": "120f", "dur": "90f", "enter": {"type": "whip-left"}, "layers": [layer("c", [0, 0])]}])
        cam = pl.cam
        for f in range(0, 211):
            a, b = cam.value(f, left=(f == 210)), cam.emitted(f)
            for ch in P.CAM_CH:
                self.assertAlmostEqual(a[ch], b[ch], places=6, msg=f"f{f} {ch}")


class PresetTests(PlanCase):
    def test_arrive_macro_and_whip_offsets(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "120f", "layers": [layer("c", [0, 0])],
                               "enter": {"type": "push"},
                               "camera": [{"t": "60f", "whip": {"dx": 0.5}}]}])
        cam = pl.cam
        # camera v3 (changed on purpose): "auto" picks the enter curve from the library and the duration from its
        # range (camlib.pick_dur), so the landing frame is the group's end, not a fixed 42f; the whip is the new bell
        en = next(g for g in cam.groups if g["preset"] == "enter")
        self.assertEqual((en["role"], en["family"]), ("enter", "DECAY"))     # settle / hit start at speed
        self.assertAlmostEqual(cam.value(0)["z"], -0.20)       # enter push starts 0.20 back ...
        self.assertAlmostEqual(cam.value(en["f1e"])["z"], 0.0)  # ... and lands at the end of its group
        self.assertGreater(cam.value(3)["z"] - cam.value(0)["z"], 0.2 * 0.15)   # fast start
        wh = next(g for g in cam.groups if g["preset"] == "whip")
        self.assertEqual(wh["name"], "whip")
        lo, hi = P.camlib.LIB["whip"]["pick"]
        self.assertTrue(lo <= wh["dur"] <= hi, wh["dur"])
        self.assertAlmostEqual(cam.value(wh["f1"])["x"], 0.5)
        mid = (wh["f0"] + wh["f1"]) / 2
        self.assertAlmostEqual(cam.value(mid)["x"], 0.5 * P.bezier_y(P.EASE["whip"], 0.5))

    def test_exit_macro_defaults(self):
        # camera v3 (changed on purpose): the exit macro is "auto" = launch over 20-30f, capped at 180 %W/s over the
        # last 6 frames (the v2 "exit" curve reached 6.5-7.5 %W/f = 390-450 %W/s on the last frame)
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "100f", "layers": [layer("c", [0, 0])],
                               "exit": {"type": "whip-right"}}])
        cam = pl.cam
        ex = next(g for g in cam.groups if g["preset"] == "exit")
        self.assertEqual((ex["name"], ex["role"]), ("launch", "exit"))
        self.assertTrue(20 <= ex["dur"] <= 30, ex["dur"])
        self.assertEqual(ex["f1"], 100)
        self.assertAlmostEqual(cam.value(ex["f0"])["x"], 0.0)
        self.assertLess(cam.value(100, left=True)["x"], -0.05)       # moves right (content left) into the cut ...
        self.assertLess(ex["capped"], 1.0)                             # ... with the amplitude scaled by the cap
        self.assertTrue(any("exit capped" in s for s in pl.info))
        sp = P.cam_corner_speed(pl)
        self.assertTrue(np.isnan(sp[0]))
        last6 = np.nanmax(sp[94:100])
        self.assertTrue(170 <= last6 <= 180.5, last6)

    def test_overlapping_moves_add(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "100f", "layers": [layer("c", [0, 0])],
                               "camera": [{"t": 0, "z": 0}, {"t": "100f", "z": 0.1},
                                          {"t": "20f", "move": {"x": 0.2, "dur": "40f", "ease": "linear"}},
                                          {"t": "40f", "move": {"x": 0.1, "dur": "40f", "ease": "linear"}}]}])
        v = pl.cam.value(50)
        self.assertAlmostEqual(v["x"], 0.2 * 30 / 40 + 0.1 * 10 / 40)
        self.assertAlmostEqual(v["z"], 0.05)

    def test_push_to_layer_lands_on_the_frame_point(self):
        for frame in ([0.5, 0.5], [0.35, 0.6]):
            pl, _ = self.compile([{"id": "a", "start": 0, "dur": "90f", "layers": [layer("bg", [0, 0]), layer("t", [220, -90])],
                                   "camera": [{"t": "10f", "push": {"to": "t", "ratio": 1.5, "frame": frame, "dur": "30f"}}]}])
            # camera v3 (changed on purpose): desync "auto" lets the zoom end 6f after the pan, so the push lands on the
            # frame point at the end of its last channel (the group's f1e), not at t + dur
            end = next(g for g in pl.cam.groups if g["preset"] == "push")["f1e"]
            self.assertEqual(end, 46)
            x, y = self.screen_point(pl, "a.t", end)
            self.assertAlmostEqual(x, (frame[0] - 0.5) * 960, places=3)
            self.assertAlmostEqual(y, (frame[1] - 0.5) * 540, places=3)
            rec = next(r for r in pl.recs if r.lid == "a.t")
            s0, s1 = (P.screen_scale(P.layer_quad(pl, rec, f)[2]) for f in (10, end))
            self.assertAlmostEqual(s1 / s0, 1.5, places=4)

    def test_push_to_layer_on_a_tilted_rotated_camera_and_nested_rig(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "90f",
                               "rigs": {"grp": {"pos": [100, 50], "keys": [{"t": 0, "dur": "30f", "to": {"dx": 40, "pitch": 10}}]}},
                               "layers": [layer("t", [180, 20], rig="grp", z=0.5)],
                               "camera": [{"t": 0, "yaw": 6, "rot": 3}, {"t": "40f", "push": {"to": "t", "z": 0.3, "dur": "30f"}}]}])
        end = next(g for g in pl.cam.groups if g["preset"] == "push")["f1e"]    # v3: desynced end (zoom / pan)
        x, y = self.screen_point(pl, "a.t", end)
        self.assertLess(math.hypot(x, y), 1e-3)
        self.assertAlmostEqual(pl.cam.value(end)["z"], 0.3)

    def test_push_to_px_point_and_fill(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "90f", "layers": [layer("t", [-150, 60])],
                               "camera": [{"t": 0, "push": {"to": "t", "fill": 0.5, "dur": "30f"}}]}])
        rec = next(r for r in pl.recs if r.lid == "a.t")
        end = next(g for g in pl.cam.groups if g["preset"] == "push")["f1e"]    # v3: desynced end (zoom / pan)
        pts, _, _ = P.layer_quad(pl, rec, end)
        width = max(p[0] for p in pts) - min(p[0] for p in pts)
        self.assertAlmostEqual(width / 960, 0.5, places=3)
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "90f", "layers": [layer("t", [0, 0])],
                               "camera": [{"t": 0, "push": {"to": [200, 100], "ratio": 1.3, "dur": "30f"}}]}])
        v = pl.cam.value(next(g for g in pl.cam.groups if g["preset"] == "push")["f1e"])
        s, _ = pl.cam.screen(np.array([200.0, 100.0, 0.0]), v)
        self.assertLess(math.hypot(*s), 1e-3)

    def test_orbit_dolly_zoom_and_lock(self):
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "120f", "layers": [layer("t", [0, 0], z=-1)],
                                  "camera": [{"t": 0, "orbit": {"yaw": [-8, 8], "dur": "60f"}},
                                             {"t": "60f", "dolly_zoom": {"z": 0.3, "keep": "t", "dur": "40f"}},
                                             {"t": "100f", "lock": {"reason": "read", "dur": "20f"}}]}])
        cam = pl.cam
        self.assertAlmostEqual(cam.value(0)["yaw"], -8)
        self.assertAlmostEqual(cam.value(60)["yaw"], 8)
        x0 = P.screen_scale(P.layer_quad(pl, pl.recs[0], 60)[2])
        x1 = P.screen_scale(P.layer_quad(pl, pl.recs[0], 100)[2])
        self.assertAlmostEqual(x1 / x0, 1.0, places=2)           # kept layer keeps its size (perspective aside)
        p0, p1 = self.screen_point(pl, "a.t", 60), self.screen_point(pl, "a.t", 100)
        self.assertLess(math.hypot(p1[0] - p0[0], p1[1] - p0[1]), 1e-6)   # and its centre stays put
        self.assertTrue(cam.zoom_used)
        self.assertIn("keys", self.camera_set(cmds))              # the 2D zoom goes to /camera
        self.assertEqual(cam.shots[0]["locks"], [(100, 120, "read")])

    def test_follow_keeps_the_layer_on_screen(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "120f",
                               "layers": [layer("chip", [-200, 40], keys=[{"t": "20f", "dur": "80f", "to": {"dx": 360, "dy": -60}}])],
                               "camera": [{"t": "10f", "follow": {"layer": "chip", "until": "110f", "lag": "0f"}}]}])
        start = self.screen_point(pl, "a.chip", 10)
        for f in (30, 60, 90, 110):
            p = self.screen_point(pl, "a.chip", f)
            self.assertLess(math.hypot(p[0] - start[0], p[1] - start[1]), 0.05)

    def test_drift_fills_gaps_but_not_locks(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "120f", "layers": [layer("t", [0, 0])],
                               "camera": [{"t": 0, "drift": {"rate": "0.12%/f"}}, {"t": "40f", "lock": {"reason": "click", "dur": "30f"}}]}])
        cam = pl.cam
        self.assertGreater(cam.value(40)["z"], cam.value(0)["z"])
        self.assertEqual(cam.value(45)["z"], cam.value(65)["z"])     # locked
        self.assertGreater(cam.value(119)["z"], cam.value(70)["z"])
        # camera v3 (changed on purpose): "drift" is the floor alias: the rate is the average of a creep-shaped
        # (decelerating) floor, ramped to 0 over 18f before the lock and back over 12f after it (no linear box)
        rate = lambda f: (1 / (1 - cam.value(f + 1)["z"])) / (1 / (1 - cam.value(f)["z"])) - 1   # noqa: E731
        w = (P.camlib.bez(P.EASE["creep"], np.array([20 / 120])) - P.camlib.bez(P.EASE["creep"], np.array([19 / 120]))) * 120
        self.assertAlmostEqual(rate(19), 1.0012 ** float(w[0]) - 1, places=7)
        self.assertGreater(rate(10), rate(100))                        # decelerates
        self.assertLess(rate(38), 0.3 * rate(20))                      # ramp-out into the lock at f40
        self.assertLess(rate(71), 0.3 * rate(85))                      # ramp-in after it
        self.assertTrue(any(m.src == "floor" for m in cam.shots[0]["moves"]))

    def test_presets_at_plan_level_go_to_the_shot_that_contains_them(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [layer("t", [0, 0])]},
                              {"id": "b", "start": "60f", "dur": "60f", "layers": [layer("t", [0, 0])]}],
                             camera={"keys": [{"t": "70f", "move": {"x": 0.3, "dur": "20f"}}], "drift": {"rate": "6%/s"}})
        self.assertAlmostEqual(pl.cam.value(90)["x"], 0.3)
        self.assertEqual(len([m for m in pl.cam.shots[0]["moves"] if m.src == "move"]), 0)
        self.assertTrue(any(m.src == "floor" for m in pl.cam.shots[0]["moves"]))    # v3: drift = floor alias

    def test_macro_on_rig_keeps_the_legacy_shot_rig(self):
        _, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [layer("t", [0, 0])],
                                 "enter": {"type": "push", "on": "rig"}}])
        m = self.motion(cmds)
        self.assertIn("shot:a", m["nulls"])
        self.assertEqual(m["nulls"]["shot:a"]["pose"]["keys"][0]["zoom"], 0.82)

    def test_rig_parent_naming_a_macro_shot_rig_still_compiles(self):
        # older plans parent a plan rig to "shot:<id>", which only existed for the rig macros
        _, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "enter": {"type": "push"},
                                 "layers": [layer("t", [0, 0], rig="grp")]}], rigs={"grp": {"parent": "shot:a"}})
        m = self.motion(cmds)
        self.assertEqual(m["nulls"]["grp"]["_parent"], "shot:a")
        self.assertNotIn("keys", m["nulls"]["shot:a"]["pose"])

    def test_cursor_is_screen_tracked(self):
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "90f",
                                  "layers": [layer("t", [100, 0]),
                                             {"id": "cur", "pos": [110, 10], "ui": {"type": "cursor", "size": 34},
                                              "keys": [{"t": "50f", "dur": "8f", "to": {"scale": 0.85}}]}],
                                  "camera": [{"t": "10f", "push": {"to": "t", "ratio": 1.6, "dur": "30f"}}]}])
        self.assertEqual(self.motion(cmds)["parents"]["a.cur"], P.CAM_FRONT)
        cur = next(r for r in pl.recs if r.lid == "a.cur")
        F = pl.F
        for f in (0, 25, 40, 70):
            t = f / F
            # the world point under the tip ("pos") seen through the camera ...
            world = pl.cam.screen(np.array([110.0, 10.0, 0.0]), pl.cam.emitted(f))[0]
            # ... is where the screen cursor's rest tip sits (centre + tip offset; size stays constant on screen)
            tip = (cur.val("position_x", t) * 480 + cur.hot[0], cur.val("position_y", t) * 270 + cur.hot[1])
            self.assertLess(math.hypot(world[0] - tip[0], world[1] - tip[1]), 0.3, msg=f"f{f}")
        # with a still camera the screen keys equal the plain 2D keys
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [layer("t", [100, 0]),
                               {"id": "cur", "pos": [110, 10], "ui": {"type": "cursor", "size": 34}, "screen": False}]}])
        x2d = next(r for r in pl.recs if r.lid == "a.cur").val("position_x", 0.5)
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [layer("t", [100, 0]),
                               {"id": "cur", "pos": [110, 10], "ui": {"type": "cursor", "size": 34}}]},
                              ], camera=[{"t": 0, "x": 0.0}, {"t": "60f", "x": 0.0}])
        self.assertAlmostEqual(next(r for r in pl.recs if r.lid == "a.cur").val("position_x", 0.5), x2d, places=6)


class CheckTests(PlanCase):
    def warns(self, pl, text):
        return [w for w in pl.warn if text in w]

    def test_static_camera_fires_budget_and_hold_warnings(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "120f", "layers": [layer("t", [0, 0])]}], checks=True)
        self.assertEqual(pl.budget["total"]["clear"], 0)
        self.assertEqual(pl.budget["total"]["locked"], 1)
        self.assertTrue(self.warns(pl, "CLEAR motion"))
        self.assertTrue(self.warns(pl, "LOCKED"))
        self.assertTrue(self.warns(pl, "camera hold"))

    def test_drift_and_endcard_lock_clear_the_budget(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "120f", "layers": [layer("t", [0, 0])],
                               "camera": [{"t": 0, "drift": {}}]},
                              {"id": "end", "start": "120f", "dur": "90f", "layers": [layer("t", [0, 0], endcard=True)],
                               "camera": [{"t": 0, "lock": {"reason": "endcard"}}]}], checks=True)
        s = {x["id"]: x for x in pl.budget["shots"]}
        self.assertGreater(s["a"]["clear"], 0.95)
        self.assertEqual(s["end"]["holds"][0][2], True)              # tagged hold
        self.assertFalse(self.warns(pl, "a: camera hold"))
        self.assertFalse(self.warns(pl, "end: camera moves"))
        # an "endcard" layer alone also exempts its shot from the per-shot CLEAR rule (the hold still needs a lock)
        pl, _ = self.compile([{"id": "end", "start": 0, "dur": "90f", "layers": [layer("t", [0, 0], endcard=True)]}], checks=True)
        self.assertFalse(self.warns(pl, "end: camera moves"))
        self.assertTrue(self.warns(pl, "end: camera hold"))

    def test_inout_move_into_a_hold_and_thin_lock(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "150f", "layers": [layer("t", [0, 0])],
                               "camera": [{"t": 0, "z": 0, "ease": "inout"}, {"t": "40f", "z": 0.2},
                                          {"t": "100f", "lock": {"reason": "click", "dur": "30f"}}]}], checks=True)
        self.assertTrue(self.warns(pl, "eases out to a stop"))
        self.assertTrue(self.warns(pl, "animating layer"))

    def test_dead_frames_at_a_cut(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [layer("t", [0, 0])]},
                              {"id": "b", "start": "60f", "dur": "60f",
                               "layers": [layer("t", [0, 0], **{"in": {"p": "fade", "dur": "12f"}})]}], checks=True)
        w = self.warns(pl, "dead frame")
        self.assertTrue(w and "f60" in w[0])

    def test_vanish_coverage_margin_and_cap(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "90f",
                               "layers": [{"id": "bg", "ui": {"type": "bg", "w": 960, "h": 540}, "scale": 1.0},
                                          layer("near", [0, 0], z=2.6),
                                          {"id": "t", "kind": "text", "text": "Edge", "size": 14, "pos": [455, 0], "read": True}],
                               "camera": [{"t": 0, "push": {"z": 0.5, "dur": "60f"}}, {"t": "60f", "whip": {"dx": 0.8, "dur": "20f"}}]}],
                             checks=True)
        self.assertTrue(self.warns(pl, "vanishes"))
        self.assertTrue(self.warns(pl, "does not cover"))
        self.assertTrue(self.warns(pl, "safe margin"))
        self.assertTrue(self.warns(pl, "cap height"))

    def test_world_background_gets_an_auto_scale(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "90f", "exit": {"type": "whip-left"},
                               "layers": [{"id": "bg", "ui": {"type": "bg", "w": 960, "h": 540}, "z": -2}, layer("t", [0, 0])],
                               "camera": [{"t": 0, "arrive": {"from": {"z": -0.2, "rot": 5}}}]}], checks=True)
        bg = next(r for r in pl.recs if r.lid == "a.bg")
        self.assertGreater(bg.scale_mul, 1.02)
        self.assertFalse(self.warns(pl, "does not cover"))
        self.assertLessEqual(max(P.cover_factor(pl, bg, f) for f in range(90)) / bg.scale_mul, 1.0)

    def test_text_line_that_astracut_would_wrap(self):
        def text(s):
            return {"id": "t", "kind": "text", "text": s, "font": "Inter Medium", "size": 120, "pos": [0, 0]}
        # prompt-box v1: this line wrapped as "regi" / "on" in the render (0.9*W - 2*ceil(0.3*size) = 1656 px)
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [text("Summarize churn by plan and region")]}],
                             canvas=(1920, 1080, 60), checks=True)
        self.assertTrue(self.warns(pl, "wraps"))
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [text("Summarize churn by region")]}],
                             canvas=(1920, 1080, 60), checks=True)
        self.assertFalse(self.warns(pl, "wraps"))

    def test_draw_order_across_rigs(self):
        # AstraCut sorts world layers by the eye depth of each layer's origin (rig chain + own z, not its own x/y):
        # "b" sits in a child rig whose origin is up the tilted plate (nearer), so it is drawn over "hdr" although
        # "hdr" is the nearer plane where they overlap (chat-bubbles v5 header)
        def shot(hdr_z):
            return [{"id": "a", "start": 0, "dur": "60f", "camera": [{"t": 0, "drift": {}}],
                     "rigs": {"p": {"tilt": [30, 0]}, "s": {"parent": "p", "pos": [0, -150]}},
                     "layers": [layer("hdr", [0, -150], rig="p", z=hdr_z), layer("b", [0, -150], rig="s", z=0.03)]}]
        pl, _ = self.compile(shot(0.05), checks=True)
        self.assertTrue(self.warns(pl, "should cover"))
        self.assertTrue(any("hdr" in w and "b" in w for w in self.warns(pl, "should cover")))
        pl, _ = self.compile(shot(0.5), checks=True)
        self.assertFalse(self.warns(pl, "should cover"))
        # same rig: z order is the draw order, no warning
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "60f", "rigs": {"p": {"tilt": [30, 0]}},
                               "layers": [layer("hdr", [0, -150], rig="p", z=0.05), layer("b", [0, -150], rig="p", z=0.03)]}],
                             checks=True)
        self.assertFalse(self.warns(pl, "should cover"))

    def test_flat_plate_is_ignored_by_the_motion_budget(self):
        # a screen-locked flat plate has no texture: gm.py does not see it, so the predictor must not count it as still
        lay = [{"id": "plate", "ui": {"type": "bg", "w": 960, "h": 540, "preset": "light"}, "screen": True},
               layer("t", [0, 0], ui={"type": "card", "w": 600, "h": 360, "fill": "#ffffff"})]
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "120f", "layers": lay,
                               "camera": [{"t": 0, "drift": {}}]}], checks=True)
        self.assertGreater(pl.budget["shots"][0]["clear"], 0.9)
        rec = next(r for r in pl.recs if r.lid == "a.plate")
        self.assertTrue(rec.flat)
        self.assertEqual(P.texture_weight(rec), 0.0)

    def test_endcard_only_plan_skips_the_video_budget(self):
        pl, _ = self.compile([{"id": "end", "start": 0, "dur": "120f", "layers": [layer("t", [0, 0], endcard=True)],
                               "camera": [{"t": 0, "lock": {"reason": "endcard"}}]}], checks=True)
        self.assertFalse(self.warns(pl, "CLEAR motion"))
        self.assertFalse(self.warns(pl, "LOCKED"))

    def test_margin_uses_the_ui_box_not_the_shadow_pad(self):
        # a card with a big shadow: its PNG is wider than the card, the visible box is w x h
        card = {"type": "card", "w": 760, "h": 200, "radius": 30, "fill": "#ffffff",
                "shadow": {"y": 40, "blur": 120, "color": "#00000066"}}
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "90f", "camera": [{"t": 0, "drift": {}}],
                               "layers": [{"id": "c", "pos": [0, 0], "ui": card, "read": True}]}], checks=True)
        self.assertFalse(self.warns(pl, "safe margin"))
        rec = next(r for r in pl.recs if r.lid == "a.c")
        self.assertGreater(rec.padf[0], 0.05)

    def test_string_shadow_preset_on_a_card(self):
        card = {"type": "card", "w": 400, "h": 200, "fill": "#ffffff", "shadow": "deep"}
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [{"id": "c", "pos": [0, 0], "ui": card}]}],
                             checks=True)
        self.assertTrue(any(r.lid == "a.c" for r in pl.recs))

    def test_grain_default_is_soft_safe(self):
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [layer("t", [0, 0])]}], look={"grain": True})
        fx = self.motion(cmds)["effects"]
        self.assertEqual(fx[-1]["values"]["amount"], [0.012])        # "grain": true = defaults (bool is not a number)
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [layer("t", [0, 0])],
                                  "camera": [{"t": "20f", "whip": {"dx": 0.8, "dur": "18f"}}]}],
                                look={"ca": True, "glow": True, "vignette": True, "edge_blur": True})
        fx = {f["source"].get("Custom", {}).get("name") or f["source"].get("Builtin"): f for f in self.motion(cmds)["effects"]}
        self.assertEqual(fx["chromatic aberration"]["values"]["amount"], [round(3 / 1920, 6)])
        self.assertEqual(fx["Glow"]["values"]["exposure"], [0.3])
        self.assertEqual(fx["Vignette"]["strength"], 0.45)
        self.assertFalse([w for w in pl.warn if "exposure" in w])

    def test_old_z_warning_is_gone(self):
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [layer("t", [0, 0])],
                               "camera": [{"t": 0, "z": 0.6}]}], checks=True)
        self.assertFalse([w for w in pl.warn if "|z|" in w or "too close" in w])


SHAPE = {"width": 200, "height": 80, "path": [{"at": [0, 0]}, {"at": [1, 0]}, {"at": [1, 1]}, {"at": [0, 1]}], "closed": True,
         "fill": [255, 190, 90, 255], "stroke": [0, 0, 0, 0], "stroke_width": 0}
BG = {"id": "bg", "bg": True, "rig": "none", "scale": 1.05, "ui": {"type": "bg", "w": 960, "h": 540}}


class FakeBackend:
    """Minimal stand-in for the headless/MCP backend: allocates ids like AstraCut (one counter for everything)."""

    def __init__(self):
        self.nid, self.tracks, self.overlays, self.sets = 3, [], [], {}

    def alloc(self):
        self.nid += 1
        return self.nid

    def batch(self, cmds):
        out = []
        for c in cmds:
            if c[0] == "import":
                out.append({"assets": [self.alloc()]})
            elif c[0] == "add-clip":
                cid = self.alloc()
                tr = next((t for t in self.tracks if str(t["id"]) == c[2]), None)
                if tr is None:
                    tr = {"id": self.alloc() if c[2] == "new" else int(c[2]), "clips": []}
                    self.tracks.insert(0, tr)
                tr["clips"].append({"id": cid})
                out.append({"clip": cid})
            elif c[0] == "add-text":
                tid = self.alloc()
                self.overlays.append({"id": tid})
                out.append({"text": tid})
            elif c[0] == "add-track":
                tr = {"id": self.alloc(), "clips": []}
                self.tracks.append(tr)
                out.append({"track": tr["id"]})
            elif c[0] == "set":
                self.sets[c[1]] = c[2]
                if c[1] == "/next_id":
                    self.nid = int(c[2])
                out.append({})
            else:
                out.append({})
        return out

    def get(self, ptr):
        return {"/tracks": self.tracks, "/overlays": self.overlays, "/next_id": self.nid + 1, "/effects": []}[ptr]


class GroupBackend(FakeBackend):
    """FakeBackend plus AstraCut's "group" command (create_group: asset + group clip ids, members leave the timeline,
    the group's own timeline gets enter_group's copy of the parent /motion) and the gets run_groups reads."""
    clip_dur = 2.0
    bottom = False      # True: the group clip lands on a new BOTTOM track (AstraCut: the first free track, "Video 1")

    def __init__(self):
        super().__init__()
        self.compounds, self.assets, self.where = [], [], {}

    def batch(self, cmds):
        out = []
        for c in cmds:
            for sub in ("parents", "nulls"):                                # a JSON-pointer set into /motion
                if c[0] == "set" and c[1].startswith(f"/motion/{sub}/"):
                    motion = json.loads(self.sets["/motion"])
                    motion.setdefault(sub, {})[c[1].rsplit("/", 1)[1]] = json.loads(c[2])
                    self.sets["/motion"] = json.dumps(motion)
            if c[0] == "set" and c[1] == "/tracks":
                self.tracks = json.loads(c[2])
            if c[0] != "group":
                out += super().batch([c])
                continue
            sel = [int(x) for x in c[1:]]
            for t in self.tracks:
                t["clips"] = [x for x in t["clips"] if x["id"] not in sel]
            self.overlays = [o for o in self.overlays if o["id"] not in sel]
            aid, gid = self.alloc(), self.alloc()
            motion = json.loads(self.sets.get("/motion", "{}"))
            self.compounds.append({"asset_id": aid, "contents": {
                "motion": P.groups.enter_group(motion, [str(x) for x in sel], 0.0), "next_id": self.nid + 1,
                "tracks": [{"id": 1, "kind": "Video", "clips": [{"id": x, "asset_id": 0} for x in sel]},
                           {"id": 2, "kind": "Video", "clips": []}], "assets": [{"id": 0}, {"id": 99}]}})
            self.assets.append({"id": aid, "name": "Group", "duration": self.clip_dur + 1e-15})
            self.tracks.insert(len(self.tracks) if self.bottom else 0,
                               {"id": self.alloc(), "clips": [{"id": gid, "asset_id": aid, "start": 0.0,
                                                               "duration": self.clip_dur}]})
            self.where[gid] = (len(self.compounds) - 1, len(self.assets) - 1)
            out.append({"group": gid})
        return out

    def get(self, ptr):
        if ptr == "/compounds":
            return self.compounds
        if ptr == "/assets":
            return self.assets
        if ptr == "/timeline_names":
            return {}
        if ptr.startswith("/compounds/"):
            node = self.compounds
            for part in ptr.split("/")[2:]:
                node = node[int(part)] if isinstance(node, list) else node[part]
            return node
        return super().get(ptr)


class LookTests(PlanCase):
    @staticmethod
    def sets(cmds, suffix):
        """{bind: parsed value} of the `set @ptr:<bind>/<suffix>` commands."""
        out = {}
        for c in cmds:
            if "c" in c and c["c"][0] == "set" and c["c"][1].startswith("@ptr:") and c["c"][1].endswith("/" + suffix):
                out[c["c"][1][5:-len(suffix) - 1]] = json.loads(c["c"][2])
        return out

    def warns(self, pl, text):
        return [w for w in pl.warn if text in w]

    def test_blur_is_scaled_to_the_canvas_and_keyable(self):
        _, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [
            layer("s", [0, 0], blur=0.5), layer("k", [200, 0], blur=[[0, 0], ["30f", 0.6]])]}])
        vfx = self.sets(cmds, "vfx")
        self.assertEqual(vfx["a.s"]["hold"][0]["source"], {"Builtin": "Blur"})
        self.assertAlmostEqual(vfx["a.s"]["hold"][0]["strength"], 0.25)          # 0.5 at 1920 -> 0.25 at 960
        ks = vfx["a.k"]["hold"][0]["keyframes"]["strength"]
        self.assertEqual([k["time"] for k in ks], [0.0, 0.5])
        self.assertAlmostEqual(ks[1]["value"], 0.3)
        self.assertFalse(any(c["c"][1].endswith("/effect") for c in cmds if "c" in c and c["c"][0] == "set"))

    def test_focus_blurs_by_depth_and_racks(self):
        txt = {"id": "t", "kind": "text", "text": "Hi", "pos": [0, 200], "z": -1.2}
        _, cmds = self.compile([{"id": "a", "start": 0, "dur": "120f", "focus": {"z": 0, "rack": [{"t": "60f", "z": -1.2, "dur": "30f"}]},
                                 "layers": [layer("far", [-200, 0], z=-1.2), layer("mid", [0, 0]), layer("near", [200, 0], z=0.9), txt]}])
        vfx = self.sets(cmds, "vfx")
        self.assertNotIn("a.t", vfx)                       # text vfx Blur is a no-op in AstraCut
        far = vfx["a.far"]["hold"][0]["keyframes"]["strength"]
        mid = vfx["a.mid"]["hold"][0]["keyframes"]["strength"]
        self.assertGreater(far[0]["value"], 0.1)           # far card blurred while the focus is at 0
        self.assertLess(far[-1]["value"], 0.01)             # ... sharp after the rack to -1.2
        self.assertLess(mid[0]["value"], 0.01)
        self.assertGreater(mid[-1]["value"], 0.1)
        self.assertEqual([k["time"] for k in far], [0.0, 1.0, 1.5, 2.0])
        near = vfx["a.near"]["hold"][0]["keyframes"]["strength"]
        self.assertGreater(near[0]["value"], far[0]["value"])

    def test_dof_reference_strengths(self):
        pl = P.Plan.__new__(P.Plan)
        pl.focal = 50 / 72
        fo = dict(P.FOCUS_DEFAULT)
        self.assertAlmostEqual(P.dof_strength(pl, fo, -1.2, 0), 0.28, delta=0.01)
        self.assertAlmostEqual(P.dof_strength(pl, fo, 0.8, 0), 0.37, delta=0.01)
        self.assertAlmostEqual(P.dof_strength(pl, fo, 1.0, 0), 0.56, delta=0.01)
        self.assertEqual(P.dof_strength(pl, fo, 0.2, 0), 0.0)

    def test_sweep_builtin_and_glsl(self):
        _, cmds = self.compile([{"id": "a", "start": 0, "dur": "90f", "layers": [
            {"id": "s", "kind": "shape", "pos": [0, 0], "w": 200, "shape": SHAPE, "sweep": {"t": "20f", "dur": "40f"}},
            layer("u", [0, 150], sweep={"t": "30f", "angle": -15}, **{"from": "10f"})]}])
        vfx = self.sets(cmds, "vfx")
        b = vfx["a.s"]["hold"][0]
        self.assertEqual(b["source"], {"Builtin": "LightSweep"})
        ks = b["keyframes"]["center_x"]
        self.assertAlmostEqual(ks[0]["time"], 20 / 60, places=5)
        self.assertLess(ks[0]["value"], 0)
        self.assertGreater(ks[1]["value"], 100)
        self.assertAlmostEqual(b["values"]["width"][0], 24.0, places=1)          # 12 % of a 200 px wide layer
        g = vfx["a.u"]["hold"][0]
        self.assertIn("Custom", g["source"])
        self.assertAlmostEqual(g["values"]["delay"][0], 20 / 60, places=3)       # clip-local (the clip starts at 10f)
        self.assertLess(g["values"]["ny"][0], 0)
        self.assertLess(g["values"]["x0"][0], 480 - 120)
        self.assertGreater(g["values"]["x1"][0], 480 + 120)

    def test_glass_matte_macro(self):
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [
            BG, layer("card", [0, 0], glass={"blur": 12}, sweep={"t": "10f"})]}])
        binds = [c["bind"] for c in cmds if c.get("bind") and c["c"][0] == "add-clip"]
        self.assertEqual(binds.index("a.bg-frost-card"), binds.index("a.bg") + 1)   # frosted copy right above the bg
        tm = self.sets(cmds, "track_matte")
        self.assertEqual(tm["a.bg-frost-card"], {"source": "@clip:a.card-matte", "kind": "alpha"})
        self.assertNotIn("a.card-matte", [r.lid for r in pl.recs])                 # hidden helpers stay out of checks
        recs = {r.lid: r for r in pl.cam.recs} | {r.lid: r for r in pl.recs}
        self.assertIn("a.card", recs)
        vfx = self.sets(cmds, "vfx")
        self.assertIn("Custom", vfx["a.bg-frost-card"]["hold"][0]["source"])     # the sweep lights the frosted copy
        sc = self.sets(cmds, "scale")
        self.assertAlmostEqual(sc["a.bg-frost-card"], sc["a.bg"])

    def test_glass_backdrop_and_3d_warning(self):
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [BG, layer("card", [0, 0], glass={"mode": "backdrop"})],
                                  "camera": [{"t": 0, "orbit": {"yaw": [-10, 10], "dur": "60f"}}]}])
        fx = self.motion(cmds)["effects"]
        self.assertEqual(len(fx), 1)
        self.assertEqual(fx[0]["above"], "@track:a.bg")
        self.assertEqual(fx[0]["pen_clip"], "@clip:a.card")
        self.assertEqual(len(fx[0]["pen_mask"]["keys"][0]["path"]["points"]), 8)
        self.assertTrue(self.warns(pl, "drifts off the card"))
        pl, _ = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [BG, layer("card", [0, 0], glass=True)],
                               "camera": [{"t": 0, "push": {"z": 0.1, "dur": "60f"}}]}])
        self.assertTrue(self.warns(pl, "glass in a shot with camera z"))

    def test_look_block_effects(self):
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [layer("c", [0, 0])]}],
                                look={"grain": {"amount": 0.05}, "vignette": 0.4, "edge_blur": 0.4, "glow": {"exposure": 0.8},
                                      "lut": "x.png", "ca": {"px": 2, "on": "always"}})
        fx = self.motion(cmds)["effects"]
        names = [f["source"].get("Builtin") or f["source"]["Custom"]["name"] for f in fx]
        self.assertEqual(names, ["Blur", "chromatic aberration", "Glow", "lut", "Vignette", "grain"])
        self.assertEqual(fx[0]["mask"]["invert"], True)
        self.assertAlmostEqual(fx[0]["strength"], 0.2)
        self.assertEqual(fx[2]["values"]["exposure"], [0.4])
        self.assertTrue(self.warns(pl, "exposure 0.8"))
        self.assertTrue(fx[3]["pictures"]["lut"].endswith("x.png"))
        self.assertEqual(fx[5]["values"]["rate"], [8])
        self.assertAlmostEqual(fx[1]["values"]["amount"][0], 2 / 1920, places=6)

    def test_whip_blur_and_ca_follow_the_whip(self):
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "exit": {"type": "whip-left", "dur": "18f"}, "layers": [layer("c", [0, 0])]},
                                 {"id": "b", "start": "60f", "dur": "60f", "enter": {"type": "whip-left"}, "layers": [layer("d", [0, 0])]}],
                                look={"whip_blur": True, "ca": {"px": 3}})
        fx = self.motion(cmds)["effects"]
        wb = [f for f in fx if f["source"].get("Custom", {}).get("name") == "whip blur"]
        ca = [f for f in fx if f["source"].get("Custom", {}).get("name") == "chromatic aberration"]
        self.assertEqual(len(wb), 1)
        self.assertEqual(len(ca), 1)
        a, b = round(wb[0]["start"] * 60 + 0.5), round((wb[0]["start"] + wb[0]["duration"]) * 60 + 0.5)
        self.assertTrue(a < 60 < b)                     # the window spans the momentum cut
        self.assertTrue(6 <= b - a <= 20)
        self.assertLess(wb[0]["values"]["dx"][0], 0)    # content moves left
        self.assertEqual(max(k["value"] for k in wb[0]["keyframes"]["strength"]), 1.0)
        ghost = P.GHOST_TEXT_PX * 960 / 1920
        flow = P.cam_flow(pl)
        for f in range(40, 80):
            if flow[f][0] >= ghost:
                self.assertTrue(a <= f < b, f"ghost-speed frame f{f} outside the whip blur window")

    def test_text_anim_sources(self):
        _, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [
            {"id": "r", "kind": "text", "text": "Range", "anim": {"in": {"range": {"by": "word"}, "dur": "40f", "blur": True}}},
            {"id": "m", "kind": "text", "text": "Mod", "pos": [0, 100], "anim": {"in": {"mod": "in-09"}, "out": {"name": "fade"}}}]}])
        an = self.sets(cmds, "animations")
        src = an["a.r"]["in"]["source"]["mod"]
        self.assertEqual((src["feature"], src["params"]["by"], src["params"]["offset_y"]), ("text-range-animator", "word", 40.0))
        self.assertEqual(src["package_hash"], P.MOD_HASH)
        self.assertAlmostEqual(an["a.r"]["in"]["duration"], 40 / 60)
        self.assertEqual(an["a.m"]["in"]["source"]["mod"]["name"], "블러 리빌")
        self.assertEqual(an["a.m"]["out"]["source"], {"builtin": "fade"})
        vfx = self.sets(cmds, "vfx")
        self.assertEqual(vfx["a.r"]["in"][0]["source"]["Mod"]["feature"], "legacy-blur")

    def test_rise_blur_words(self):
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "90f", "layers": [
            {"id": "h", "kind": "text", "text": "Ship it faster now", "size": 48, "anim": "rise-blur", "in": {"t": "10f"}}]}])
        words = sorted((r for r in pl.recs if r.lid.startswith("a.h.")), key=lambda r: r.c0)
        self.assertEqual(len(words), 4)
        gaps = [round((b.c0 - a.c0) * 60) for a, b in zip(words, words[1:])]
        self.assertEqual(gaps, [5, 7, 6])                   # irregular steps
        self.assertEqual(round(words[0].c0 * 60), 10)       # each word's clip starts with its rise
        tm = self.sets(cmds, "track_matte")
        self.assertEqual(tm["a.h.0"], {"source": "@clip:a.h-mask", "kind": "alpha"})
        self.assertIn("a.h-mask", self.sets(cmds, "shape"))
        vfx = self.sets(cmds, "vfx")
        self.assertEqual(vfx["a.h.2"]["in"][0]["source"]["Mod"]["feature"], "legacy-blur")
        kf = self.sets(cmds, "keyframes")["a.h.1"]
        self.assertAlmostEqual(kf[0]["position_y"] - kf[-1]["position_y"], 36 * 0.5 / 270, places=4)

    def test_counter_parts(self):
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "120f", "layers": [
            {"id": "n", "kind": "text", "text": "0", "size": 60, "pos": [200, 0], "origin": "right",
             "counter": {"from": 0, "to": 12480, "dur": "72f", "t": "10f", "prefix": "$"}, "in": {"p": "rise", "dur": "20f"}}]}], checks=True)
        parts = sorted((r for r in pl.recs if r.lid.startswith("a.n-n")), key=lambda r: r.c0)
        texts = [r.L["text"] for r in parts]
        self.assertEqual((texts[0], texts[-1]), ("$0", "$12,480"))
        vals = [int(t[1:].replace(",", "")) for t in texts]
        self.assertEqual(vals, sorted(vals))
        for a, b in zip(parts, parts[1:]):
            self.assertAlmostEqual(a.c1, b.c0)              # contiguous, no gap or overlap
        steps = [b - a for a, b in zip(vals, vals[1:])]
        self.assertLess(steps[-1], max(steps) / 5)          # ease-out: the last steps are the slowest
        self.assertFalse(self.warns(pl, "outside the clip"))
        for r in parts:                                     # origin right: the right edge stays put
            right = r.val("position_x", r.c0) * 480 + P.text_adv(r.L, r.L["text"]) / 2
            self.assertAlmostEqual(right, 200, delta=0.5)
        kf = self.sets(cmds, "keyframes")
        self.assertIn("a.n-n0", kf)
        self.assertLess(kf["a.n-n0"][0]["opacity"], 0.01)

    def test_reveal_pen_mask(self):
        _, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [
            {"id": "s", "kind": "shape", "pos": [0, 0], "w": 200, "shape": SHAPE, "reveal": {"t": "6f", "dur": "24f", "dir": "left"}}]}])
        pm = self.sets(cmds, "pen_mask")["a.s"]
        k0, k1 = pm["keys"]
        self.assertAlmostEqual(k0["time"], 0.1)
        self.assertAlmostEqual(k1["time"], 0.5)
        self.assertLess(k0["path"]["points"][1]["at"][0], 0)       # collapsed at the left edge
        self.assertGreater(k1["path"]["points"][1]["at"][0], 1)
        self.assertEqual(k0["curve"], P.EASE["out"])

    def test_blur_motion_moves_keys_onto_a_null(self):
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [
            layer("f", [0, 0], blur_motion=True, **{"in": {"p": "left", "dur": "10f", "amount": 3}})]}], checks=True)
        m = self.motion(cmds)
        self.assertIn("a.f/motion", m["nulls"])
        self.assertEqual(m["parents"]["a.f"], "a.f/motion")
        keys = m["nulls"]["a.f/motion"]["pose"]["keys"]
        self.assertEqual(len(keys), 61)
        self.assertAlmostEqual(keys[0]["x"], 240 / 480, places=4)       # "left": comes in from +dx, moving left
        self.assertAlmostEqual(keys[-1]["x"], 0)
        kf = self.sets(cmds, "keyframes")["a.f"]
        self.assertFalse(any(k["channels"] & (P.CH_BITS["position_x"] | P.CH_BITS["position_y"]) for k in kf))
        self.assertTrue(self.warns(pl, "needs lens \"shutter\""))
        self.assertTrue(self.warns(pl, "striped copies"))

    def test_execute_resolves_refs_and_effect_ids(self):
        pl, cmds = self.compile([{"id": "a", "start": 0, "dur": "60f", "layers": [
            BG, layer("g", [0, 0], glass={"mode": "backdrop"}), layer("m", [200, 0], glass={"blur": 10})]}],
            look={"vignette": 0.4})
        be = FakeBackend()
        with contextlib.redirect_stdout(io.StringIO()):
            ids = P.execute(pl, cmds, be, log=lambda *a: None)
        fx = json.loads(be.sets["/effects"])
        bd = next(f for f in fx if "pen_clip" in f)
        self.assertEqual(bd["pen_clip"], int(ids["a.g"]))
        bg_track = next(t["id"] for t in be.tracks if any(str(c["id"]) == ids["a.bg"] for c in t["clips"]))
        self.assertEqual(bd["above"], bg_track)
        tm = next(json.loads(v) for k, v in be.sets.items() if k.endswith("/track_matte"))
        self.assertEqual(tm["source"], int(ids["a.m-matte"]))
        motion = json.loads(be.sets["/motion"])
        used = [int(k) for k in motion.get("nulls", {})] + [f["id"] for f in fx]
        self.assertEqual(len(set(used)), len(used))
        self.assertGreater(min(f["id"] for f in fx), int(max(ids.values(), key=int)))
        self.assertGreater(int(be.sets["/next_id"]), max(used))


class UIPartTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_accent_gradient_token_as_a_part_fill(self):
        info = P.ui.render({"type": "pill", "w": 300, "h": 80, "fill": "accent-grad", "text": "Upgrade"},
                           os.path.join(self.tmp.name, "pill.png"))
        self.assertEqual(info["display"][0] >= 300, True)

    def test_big_parts_stay_under_the_astracut_raster_cap(self):
        # glow r 1300 at the default scale 2 was 5200^2 = 27 MP; AstraCut refuses > 64 MiB RGBA (export fails at frame 0)
        info = P.ui.render({"type": "glow", "r": 1300, "color": "#FF2D95", "squash": 0.4}, os.path.join(self.tmp.name, "g.png"))
        self.assertLessEqual(info["px"][0] * info["px"][1], P.ui.MAX_AREA)
        self.assertAlmostEqual(info["display"][0], 2600, delta=2)


class ExampleTests(unittest.TestCase):
    def test_all_examples_compile_and_check(self):
        files = [SKILL / "examples" / "demo-chain.json"] + sorted((SKILL / "examples" / "templates").glob("*.json"))
        self.assertGreater(len(files), 3)
        for f in files:
            with self.subTest(example=f.name):
                pl = P.Plan(str(f), out_dir=tempfile.gettempdir())
                cmds, rows = P.compile_plan(pl, render=False)
                with contextlib.redirect_stdout(io.StringIO()):
                    P.check(pl, rows)
                self.assertTrue(any("motion" in c for c in cmds))
                self.assertIsNotNone(pl.budget)
                self.assertTrue(pl.v4)                       # templates compile under the motion v4 defaults ...
                self.assertEqual(pl.fails, [], pl.fails)     # ... with 0 FAIL
        self.assertIn("component-card.json", [f.name for f in files])


class MCPBusyRetryTests(unittest.TestCase):
    """A batch the GUI refuses as busy (nothing applied) is re-sent with a fresh revision; other errors raise at once."""

    def fake(self, outcomes):
        m = P.MCP.__new__(P.MCP)          # no process: call/read are stubbed
        m.project, m.revision, m.sent, m.reads = "p.starcut.json", "r0", [], 0
        it = iter(outcomes)

        def call(args):
            m.sent.append(dict(args))
            o = next(it)
            if isinstance(o, Exception):
                raise o
            return {"results": o}

        def read():
            m.reads += 1
            m.revision = f"r{m.reads}"
        m.call, m.read = call, read
        return m

    def test_busy_then_ok(self):
        busy = RuntimeError(P.MCP.BUSY + ", then read the project revision again")
        m = self.fake([busy, busy, ["ok"]])
        waits = []
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(m.batch([["info"]], sleep=waits.append), ["ok"])
        self.assertEqual(len(m.sent), 3)
        self.assertEqual([a["revision"] for a in m.sent], ["r0", "r1", "r2"])
        self.assertEqual(m.reads, 2)
        self.assertEqual(len(waits), 2)

    def test_other_error_raises(self):
        m = self.fake([RuntimeError("The project changed. Call editor_timeline again before applying edits")])
        with self.assertRaises(RuntimeError):
            m.batch([["info"]], sleep=lambda s: None)
        self.assertEqual(len(m.sent), 1)

    def test_gives_up_after_wait(self):
        busy = RuntimeError(P.MCP.BUSY)
        m = self.fake([busy] * 1000)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(RuntimeError):
            m.batch([["info"]], sleep=lambda s: None)
        self.assertGreater(len(m.sent), 2)
        self.assertLess(len(m.sent), 200)


# ---------------------------------------------------------------- motion v4 (design.md T1-T21)
CHIP = {"type": "pill", "w": 120, "h": 48, "fill": "#334"}
sys.path.insert(0, str(Path(__file__).resolve().parent / "golden"))
import golden_util  # noqa: E402
import camlib  # noqa: E402


class V4Case(PlanCase):
    def v4(self, shots, **top):
        top.setdefault("canvas", (1920, 1080, 60))
        canvas = top.pop("canvas")
        return self.compile(shots, canvas=canvas, **top)

    @staticmethod
    def rec(pl, lid):
        return next(r for r in pl.recs if r.lid == lid)

    @staticmethod
    def kf(cmds, bind):
        return json.loads(golden_util.keyframes(cmds)[bind])

    @staticmethod
    def frames(lst, F=60):
        return [round(k[0] * F, 3) for k in lst]

    def one(self, layers, dur="120f", **top):
        return self.v4([{"id": "a", "start": 0, "dur": dur, "layers": layers}], **top)


class V4EaseTests(unittest.TestCase):
    def test_ease_names_kept(self):
        """T1: old names / values unchanged; the curve_library names with their exact beziers."""
        old = {"linear": None, "out": [0.16, 1, 0.3, 1], "out-soft": [0.2, 0.8, 0.2, 1], "out-std": [0, 0, 0.58, 1],
               "inout": [0.65, 0, 0.35, 1], "inout-soft": [0.42, 0, 0.58, 1], "in": [0.42, 0, 1, 1],
               "in-strong": [0.7, 0, 0.84, 0], "overshoot": [0.3, 1.4, 0.5, 1], "overshoot-soft": [0.25, 1.3, 0.4, 1],
               "overshoot-big": [0.34, 1.56, 0.64, 1], "anticipate": [0.5, -0.35, 0.3, 1],
               "back-inout": [0.68, -0.55, 0.27, 1.55], "snap": [0.5, 0, 0, 1], "pullback": [0.5, 0.1, 0, 0.9],
               "beat": [0.60, 0.14, 0.12, 0.81], "land": [0.15, 0.25, 0, 1]}
        for k, v in old.items():
            self.assertEqual(P.EASE[k], v, k)
        new = {"enter": [0.25, 0.4, 0.25, 1], "enter-quick": [0.20, 0.60, 0.30, 1], "enter-long": [0.30, 0.15, 0.25, 1],
               "move": [0.35, 0, 0.20, 1], "move-long": [0.40, 0, 0.20, 1], "wind": [0.30, 0, 0.50, 1],
               "release": [0.22, 0, 0.25, 1], "leave": [0.40, 0, 0.80, 0.50], "spring-leg.3": [0.299, 0, 0.548, 1],
               "spring-leg.4": [0.279, 0, 0.509, 1], "spring-leg.5": [0.262, 0, 0.462, 1],
               "spring-leg.6": [0.245, 0, 0.402, 1], "spring-leg.7": [0.231, 0, 0.321, 1]}
        for k, v in new.items():
            self.assertEqual(P.EASE[k], v, k)
        self.assertEqual(P.EASE["spring-leg"], P.spring_leg(0.45))
        for k in new:      # no new name shadows a camera library curve
            self.assertNotIn(k, camlib.LIB)
        self.assertEqual(P.EASE_V4, {
            "enter": [0.25, 0, 0.10, 1], "enter-quick": [0.30, 0.30, 0.12, 1], "enter-long": [0.33, 0, 0.18, 1],
            "move": [0.45, 0, 0.15, 1], "move-long": [0.55, 0, 0.10, 1], "release": [0.20, 0, 0.10, 1], "leave": [0.50, 0, 0.80, 0.40]})

    def setUp(self):
        P.EASE.update(P.EASE_V5)      # another test may have loaded an older plan

    def test_an_older_plan_leaves_later_ones_their_curves(self):
        with tempfile.TemporaryDirectory() as d:
            def plan(version):
                f = Path(d) / f"v{version}.json"
                f.write_text(json.dumps({"project": "a.starcut.json", "motion_version": version, "fps": 60, "shots": [{"id": "a", "start": 0, "dur": "60f", "layers": []}]}))
                return P.Plan(str(f), out_dir=d)
            old, new = plan(4), plan(5)
        self.assertEqual(P.EASE["enter"], P.EASE_V5["enter"])
        old.use_eases()
        self.assertEqual(P.EASE["enter"], P.EASE_V4["enter"])
        new.use_eases()
        self.assertEqual(P.EASE["move"], P.EASE_V5["move"])

    def test_curve_stats_v4(self):
        """T2: camlib.stats of the curves match the library table (v0, peak, t50 +-0.02); the old enter f1 at 12 f < 8 %."""
        table = {"enter": (1.61, 2.40, 0.23), "enter-quick": (3.0, 3.02, 0.18), "move": (0.01, 2.64, 0.33),
                 "wind": (0.01, 1.70, 0.43), "release": (0.01, 2.29, 0.30), "leave": (0.0, 2.50, 0.73)}
        old = {"enter": (0.01, 3.08, 0.26), "enter-quick": (1.01, 2.95, 0.24), "move": (0.0, 3.14, 0.35),
               "release": (0.02, 3.08, 0.24), "leave": (0.0, 3.00, 0.78)}
        rows = [(P.EASE, k, v) for k, v in table.items()] + [(P.EASE_V4, k, v) for k, v in old.items()]
        for eases, k, (v0, pk, t50) in rows:
            s = camlib.stats(eases[k])
            self.assertAlmostEqual(s["v0"], v0, delta=0.02, msg=k)
            self.assertAlmostEqual(s["pk"], pk, delta=0.02, msg=k)
            self.assertAlmostEqual(s["t50"], t50, delta=0.02, msg=k)
        self.assertLess(float(camlib.bez(P.EASE_V4["enter"], [1 / 12])[0]), 0.08)

    def test_split_curve_matches_bez(self):
        """T7 (unit): split_curve halves reproduce camlib.bez sampling (max error < 1e-4), overshoot-big included."""
        xs = np.linspace(0, 1, 101)
        for name in ("enter", "move", "leave", "out", "overshoot-big"):
            c = P.EASE[name]
            for u in (0.2, 0.37, 0.6):
                left, right = P.split_curve(c, u)
                yu = float(camlib.bez(c, [u])[0])
                ref_l = camlib.bez(c, xs * u) / yu
                ref_r = (camlib.bez(c, u + xs * (1 - u)) - yu) / (1 - yu)
                self.assertLess(float(np.max(np.abs(camlib.bez(left, xs) - ref_l))), 1e-4, (name, u))
                self.assertLess(float(np.max(np.abs(camlib.bez(right, xs) - ref_r))), 1e-4, (name, u))

    def test_stagger_shapes(self):
        """T21: jitter CV >= 0.2 over 6 units and deterministic per id; decel steps decrease and stay >= 2 f."""
        class Pl:
            F = 60

            @staticmethod
            def t(v):
                return int(v[:-1]) / 60 if isinstance(v, str) else float(v)
        for step in ("3f", "4f", "6f", "10f"):
            for sid in ("a.title", "b.row", "x"):
                off = P.stagger_offsets(Pl, step, 6, "jitter", sid)
                self.assertEqual(off, P.stagger_offsets(Pl, step, 6, "jitter", sid))
                st = np.diff(np.round(np.array(off) * 60))
                self.assertGreaterEqual(float(np.std(st) / np.mean(st)), 0.2, (step, sid, st))
        dec = np.diff(np.round(np.array(P.stagger_offsets(Pl, "8f", 8, "decel", "x")) * 60))
        self.assertTrue(all(b <= a for a, b in zip(dec, dec[1:])), dec)
        self.assertLess(dec[-1], dec[0])
        self.assertGreaterEqual(min(dec), 2)
        acc = np.diff(np.round(np.array(P.stagger_offsets(Pl, "8f", 8, "accel", "x")) * 60))
        self.assertEqual(list(acc), list(dec[::-1]))
        self.assertEqual(P.stagger_offsets(Pl, "4f", 4, "even", "x"), [0, 4 / 60, 8 / 60, 12 / 60])
        np.testing.assert_allclose(P.stagger_offsets(Pl, ["4f", "6f"], 4, "jitter", "x"), [0, 4 / 60, 10 / 60, 14 / 60])


class V4KeyTests(V4Case):
    def test_subframe_curve_slot(self):
        """T3: a rise and its fade on one frame -> two key objects 2 ms apart, each with its own curve, no +1f WARN."""
        pl, cmds = self.one([layer("x", [0, 0], **{"in": {"p": "rise", "t": "10f"}})])
        kf = self.kf(cmds, "a.x")
        a, b = kf[0], kf[1]
        self.assertAlmostEqual(b["time"] - a["time"], 0.002, places=6)
        self.assertEqual(a["curve"], P.EASE["enter"])
        self.assertEqual(a["channels"], P.CH_BITS["position_y"])
        self.assertEqual(b["channels"], P.CH_BITS["opacity"])
        self.assertNotIn("curve", b)                        # the fade is linear
        self.assertFalse([w for w in pl.warn if "curve conflict" in w])
        ts = [k["time"] for k in kf]
        self.assertTrue(all(q - p >= 0.001 for p, q in zip(ts, ts[1:])), ts)
        # "curve_slots": "frame" keeps the old whole-frame shift
        pl, cmds = self.one([layer("x", [0, 0], **{"in": {"p": "rise", "t": "10f"}, "keys": [
            {"t": "40f", "to": {"rot": 5}, "ease": "out"}, {"t": "40f", "to": {"dx": 40}, "ease": "move"}]})],
            curve_slots="frame")
        self.assertTrue([w for w in pl.warn if "+1.00f (curve conflict)" in w])

    def test_v4_fade_linear(self):
        """T4: the in fade is linear, clamp(0.5 dur, 4, 10) f long, opacity < 0.3 at frame 1 for dur 12."""
        for dur, fl in (("12f", 6), ("6f", 4), ("30f", 10)):
            pl, _ = self.one([layer("x", [0, 0], **{"in": {"p": "rise", "t": "10f", "dur": dur}})])
            op = self.rec(pl, "a.x").chk["opacity"]
            self.assertEqual([k[2] for k in op], [None, None])
            self.assertAlmostEqual(op[1][0] * 60, 10 + fl, places=6)
            self.assertAlmostEqual(op[0][0], 10 / 60 + P.CURVE_EPS, places=6)
            if dur == "12f":
                self.assertLess(self.rec(pl, "a.x").val("opacity", 11 / 60), 0.3)

    def test_auto_dur(self):
        """T6: chip 11 f, card 14 f, 1540 px window 13 f, 96 px text 19 f (ghost floor); > 40 f -> WARN."""
        pl, _ = self.one([layer("x", [0, 0])])
        e = P.EASE["enter"]
        self.assertEqual(P.auto_frames(pl, 24, 120, e, P.GHOST_PX), 11)
        self.assertEqual(P.auto_frames(pl, 58, 520, e, P.GHOST_PX), 14)
        self.assertEqual(P.auto_frames(pl, 31, 1540, e, P.GHOST_PX), 13)
        self.assertEqual(P.auto_frames(pl, 96, 96, e, P.GHOST_TEXT_PX), 19)
        self.assertEqual(P.auto_frames(pl, 96, 96, e, None), 14)          # on a rig / blur_motion: no ghost floor
        n = len(pl.warn)
        self.assertEqual(P.auto_frames(pl, 900, 96, e, P.GHOST_TEXT_PX, where="a.t"), 40)
        self.assertIn("move it on a rig", pl.warn[n])
        # wired: a 96 px text rise without "dur" gets the ghost floor
        pl, _ = self.one([{"id": "t", "kind": "text", "text": "A", "size": 96, "pos": [0, 0],
                           "in": {"p": "rise", "from": {"dy": 96}}}])
        py = self.rec(pl, "a.t").chk["position_y"]
        self.assertEqual(round((py[-1][0] - py[0][0]) * 60), 19)

    def test_overlap_from_sampled(self):
        """T7: a key starting inside the running segment starts from its sampled value; the left part is split_curve."""
        pl0, _ = self.one([layer("x", [0, 0], keys=[{"t": "10f", "to": {"dx": 300}, "dur": "20f", "arc": 0}])])
        pl, _ = self.one([layer("x", [0, 0], keys=[{"t": "10f", "to": {"dx": 300}, "dur": "20f", "arc": 0},
                                                   {"t": "18f", "to": {"dx": -100}, "dur": "20f", "arc": 0}])])
        r0, r = self.rec(pl0, "a.x"), self.rec(pl, "a.x")
        px = r.chk["position_x"]
        self.assertEqual(self.frames(px), [10, 18, 38])
        self.assertAlmostEqual(px[1][1], r0.val("position_x", 18 / 60), places=9)
        self.assertEqual(px[0][2], P.split_curve(P.EASE["move"], 8 / 20)[0])
        for f in np.linspace(10, 18, 17):       # the shortened first segment follows the original path
            self.assertAlmostEqual(r.val("position_x", f / 60), r0.val("position_x", f / 60), places=4)

    def test_spring_keys(self):
        """T8: pop 0.6 -> 1, over .12, zeta .45, h 11 f: keys 0/11/22/33/44 f, 1.12 / ~.976 / ~1.005 / 1."""
        pl, _ = self.one([{"id": "x", "pos": [0, 0], "ui": dict(CHIP),
                           "in": {"p": "pop", "t": "10f", "from": {"scale": 0.6},
                                  "spring": {"over": 0.12, "zeta": 0.45, "h": "11f"}}}])
        r = self.rec(pl, "a.x")
        sc = r.chk["scale"]
        rs = r.rest["scale"]
        self.assertEqual(self.frames(sc), [10, 21, 32, 43, 54])
        v = [k[1] / rs for k in sc]
        self.assertAlmostEqual(v[0], 0.6, places=6)
        self.assertAlmostEqual(v[1], 1.12, places=6)
        self.assertAlmostEqual(v[2], 0.976, delta=0.003)
        self.assertAlmostEqual(v[3], 1.005, delta=0.002)
        self.assertAlmostEqual(v[4], 1.0, places=9)
        leg = P.spring_leg(0.45)
        self.assertEqual([k[2] for k in sc[:-1]], [leg] * 4)
        self.assertLess(sc[-1][0] * 60 - 10, 60)
        self.assertEqual([m["kind"] for m in r.macros], ["spring"])

    def test_antic(self):
        """T9: dx 200 with antic .15 -> -30 px over 6 f on wind before t, main on release; antic on "in" -> INFO."""
        pl, _ = self.one([layer("x", [0, 0], keys=[{"t": "30f", "to": {"dx": 200}, "antic": 0.15, "arc": 0}]),
                          layer("y", [0, 200], **{"in": {"p": "rise", "t": "10f", "antic": 0.15}})])
        r = self.rec(pl, "a.x")
        px = r.chk["position_x"]
        k = 960 * r.comp
        self.assertEqual(self.frames(px)[:2], [24, 30])
        self.assertAlmostEqual(px[1][1] * k, -30, places=6)
        self.assertEqual(px[0][2], P.EASE["wind"])
        self.assertEqual(px[1][2], P.EASE["release"])
        self.assertAlmostEqual(px[-1][1] * k, 200, places=6)
        ry = self.rec(pl, "a.y")
        self.assertEqual(self.frames(ry.chk["position_y"])[0], 10)          # no keys before the entrance
        self.assertTrue([i for i in pl.info if "a.y: antic on \"in\" ignored" in i])
        self.assertFalse([m for m in ry.macros if m["kind"] == "antic"])

    def test_press(self):
        """T10: press -> scale 1 -> .94 over 5 f (wind), then a spring; the ring starts at the peak + 3 f."""
        pl, _ = self.one([{"id": "b", "pos": [0, 0], "ui": dict(CHIP), "press": {"t": "30f", "ring": "ring"}},
                          {"id": "ring", "pos": [0, 0], "ui": dict(CHIP), "in": {"p": "fade"}}])
        r = self.rec(pl, "a.b")
        sc, rs = r.chk["scale"], r.rest["scale"]
        self.assertEqual(self.frames(sc)[:3], [30, 35, 45])
        self.assertAlmostEqual(sc[1][1] / rs, 0.94, places=6)
        self.assertEqual(sc[0][2], P.EASE["wind"])
        self.assertGreater(sc[2][1] / rs, 1.05)
        self.assertAlmostEqual(sc[-1][1] / rs, 1.0, places=9)
        peak = next(m for m in r.macros if m["kind"] == "press")["params"]["peak"]
        self.assertAlmostEqual(peak * 60, 45, places=6)
        op = self.rec(pl, "a.ring").chk["opacity"]
        self.assertAlmostEqual(op[0][0] * 60, 48, places=6)

    def sagitta(self, r, a, b):
        ts = np.linspace(a, b, 401)
        pts = np.array([[r.val("position_x", t) * 960 * r.comp, r.val("position_y", t) * 540 * r.comp] for t in ts])
        ch = pts[-1] - pts[0]
        L = float(np.linalg.norm(ch))
        d = (pts - pts[0]) @ (np.array([-ch[1], ch[0]]) / L)
        i = int(np.argmax(np.abs(d)))
        return abs(float(d[i])) / L, float((pts[i] - pts[0]) @ ch / L / L)

    def test_arc_sagitta(self):
        """T11: 800 px horizontal and 300 px diagonal moves with arc .12: sagitta/chord .096-.15, apex at .35-.65 of
        the path; "arc": 0 adds no keys."""
        for to in ({"dx": 800}, {"dx": 212, "dy": 212}):
            pl, _ = self.one([layer("x", [-400, 0], keys=[{"t": "10f", "to": to, "arc": 0.12}])])
            r = self.rec(pl, "a.x")
            end = max(k[0] for lst in r.chk.values() for k in lst)
            s, at = self.sagitta(r, 10 / 60, end)
            self.assertTrue(0.096 <= s <= 0.15, (to, s))
            self.assertTrue(0.35 <= at <= 0.65, (to, at))
            self.assertTrue([m for m in r.macros if m["kind"] == "arc"])
        pl, _ = self.one([layer("x", [-400, 0], keys=[{"t": "10f", "to": {"dx": 800}, "arc": 0}])])
        r = self.rec(pl, "a.x")
        self.assertNotIn("position_y", r.chk)
        self.assertEqual(len(r.chk["position_x"]), 2)

    def test_squash_volume_pivot(self):
        """T12: squash .12 landing of a 120 px chip, pivot bottom: sx*sy = 1 +-.004 at the keys, +-.04 between, the
        bottom edge stays within 0.5 px; text clamps to .03 with a WARN."""
        pl, _ = self.one([{"id": "x", "pos": [0, -200], "pivot": "bottom", "ui": dict(CHIP),
                           "keys": [{"t": "10f", "to": {"dy": 300}, "squash": 0.12, "arc": 0}]},
                          {"id": "t", "kind": "text", "text": "Hi", "size": 40, "pos": [300, -200],
                           "keys": [{"t": "10f", "to": {"dy": 300}, "squash": 0.12}]}])
        r = self.rec(pl, "a.x")
        sq = next(m for m in r.macros if m["kind"] == "squash")
        for k in r.chk["stretch_x"]:
            self.assertAlmostEqual(r.val("stretch_x", k[0]) * r.val("stretch_y", k[0]), 1.0, delta=0.004)
        ts = np.linspace(sq["t"], sq["t"] + sq["dur"], 300)
        vol = [r.val("stretch_x", t) * r.val("stretch_y", t) for t in ts]
        self.assertLess(max(abs(v - 1) for v in vol), 0.04)
        self.assertAlmostEqual(min(r.val("stretch_y", t) for t in ts), 0.88, places=4)
        h = r.wsize[1]
        tl = sq["params"]["t_land"]
        edge = [r.val("position_y", t) * 540 * r.comp + 0.5 * h * r.val("stretch_y", t) for t in np.linspace(tl, sq["t"] + sq["dur"], 200)]
        self.assertLessEqual(max(edge) - min(edge), 0.5)
        self.assertTrue([w for w in pl.warn if "a.t: squash 0.12 on text clamped to 0.03" in w])
        rt = self.rec(pl, "a.t")
        self.assertAlmostEqual(min(k[1] for k in rt.chk["stretch_y"]), 0.97, places=6)

    def test_sx_sy_keys(self):
        """T13: user keys sx / sy -> stretch_x / stretch_y (CH_BITS 512 / 1024)."""
        self.assertEqual((P.CH_BITS["stretch_x"], P.CH_BITS["stretch_y"]), (512, 1024))
        pl, cmds = self.one([{"id": "x", "pos": [0, 0], "ui": dict(CHIP), "keys": [{"t": "10f", "to": {"sx": 1.2, "sy": 0.9}}]}])
        kf = self.kf(cmds, "a.x")
        self.assertEqual(kf[0]["channels"], 512 | 1024)
        self.assertEqual((kf[-1]["stretch_x"], kf[-1]["stretch_y"]), (1.2, 0.9))
        self.assertEqual(kf[0]["curve"], P.EASE["move"])

    def test_spin_continuity(self):
        """T14: spin ramps join the linear body within 2 % of its speed; the layer is mech."""
        pl, _ = self.one([{"id": "x", "pos": [0, 0], "ui": dict(CHIP),
                           "keys": [{"t": "10f", "spin": {"dur": "80f", "deg_per_s": 240, "ramp": "12f"}}]}])
        r = self.rec(pl, "a.x")
        self.assertTrue(r.mech)
        rot = r.chk["rotation"]
        self.assertEqual(self.frames(rot), [10, 22, 78, 90])
        e = 1e-4
        body = 240.0
        for tj in (22 / 60, 78 / 60):
            left = (r.val("rotation", tj) - r.val("rotation", tj - e)) / e
            right = (r.val("rotation", tj + e) - r.val("rotation", tj)) / e
            self.assertLess(abs(left - body) / body, 0.02)
            self.assertLess(abs(right - body) / body, 0.02)
        self.assertEqual(next(m for m in r.macros if m["kind"] == "spin")["params"]["deg_per_s"], 240.0)


class V4RigTests(V4Case):
    def test_rig_by_chain(self):
        """T15: overlapping "by" keys -> "<rig>·2" under the rig, members on the deepest level, world = the sum;
        overlapping "to" keys still raise the one-move error, now naming "by"."""
        shots = [{"id": "a", "start": 0, "dur": "120f",
                  "rigs": {"r": {"pos": [0, 0], "keys": [{"t": "10f", "by": {"dx": 100}, "dur": "30f", "arc": 0},
                                                         {"t": "20f", "by": {"dy": 50}, "dur": "30f", "arc": 0}]}},
                  "layers": [{"id": "x", "rig": "r", "pos": [0, 0], "ui": dict(CHIP)}]}]
        pl, cmds = self.v4(shots)
        m = self.motion(cmds)
        self.assertEqual(m["nulls"]["a/r·2"]["_parent"], "a/r")
        self.assertEqual(m["parents"]["a.x"], "a/r·2")
        r = self.rec(pl, "a.x")
        q = P.layer_quad(pl, r, 60)[2] @ np.array([0.0, 0.0, 1.0])
        self.assertAlmostEqual(q[0] / q[2], 100, places=3)
        self.assertAlmostEqual(q[1] / q[2], 50, places=3)
        shots[0]["rigs"]["r"]["keys"] = [{"t": "10f", "to": {"dx": 100}, "dur": "30f"}, {"t": "20f", "to": {"dy": 50}, "dur": "30f"}]
        with self.assertRaisesRegex(ValueError, "One move per rig: use \"by\" keys"):
            self.v4(shots)

    def test_rig_default_ease(self):
        """T16: rig keys without an ease use move (v4) / beat (v3)."""
        shots = [{"id": "a", "start": 0, "dur": "120f", "rigs": {"r": {"pos": [0, 0], "keys": [{"t": "10f", "to": {"dx": 100}}]}},
                  "layers": [{"id": "x", "rig": "r", "pos": [0, 0], "ui": dict(CHIP)}]}]
        for mv, ease, dur in ((4, "move", None), (3, "beat", 0.5)):
            pl, cmds = self.v4(shots, motion_version=mv)
            ks = self.motion(cmds)["nulls"]["a/r"]["pose"]["keys"]
            self.assertEqual(ks[0]["curve"], P.EASE[ease])
            if dur:
                self.assertAlmostEqual(ks[1]["time"] - ks[0]["time"], dur, places=5)

    def test_shot_root_always(self):
        """T17: every shot gets an identity root "shot:<id>" named "S{n} · label"; unrigged world layers hang on it,
        screen layers stay on the camera children."""
        shots = [{"id": "a", "start": 0, "dur": "60f", "label": "Intro",
                  "layers": [{"id": "bg", "screen": True, "ui": {"type": "bg", "preset": "dark"}}, layer("c", [0, 0]),
                             {"id": "cap", "kind": "text", "text": "Hi", "pos": [0, 200], "screen": True}]},
                 {"id": "b", "start": "60f", "dur": "60f", "layers": [layer("d", [0, 0])]}]
        pl, cmds = self.v4(shots)
        m = self.motion(cmds)
        self.assertEqual(m["nulls"]["shot:a"]["name"], "S1 · Intro")
        self.assertEqual(m["nulls"]["shot:b"]["name"], "S2 · b")
        for s in ("shot:a", "shot:b"):
            self.assertEqual(m["nulls"][s]["pose"], {"zoom": 1, "x": 0.0, "y": 0.0, "rotation": 0})
        self.assertEqual(m["parents"]["a.c"], "shot:a")
        self.assertEqual(m["parents"]["b.d"], "shot:b")
        self.assertEqual(m["parents"]["a.bg"], P.CAM_BACK)
        self.assertEqual(m["parents"]["a.cap"], P.CAM_FRONT)
        _, c2 = self.v4(shots, structure=False)
        self.assertFalse([n for n in self.motion(c2)["nulls"] if n.startswith("shot:")])

    def group_shots(self):
        return [{"id": "a", "start": 0, "dur": "120f", "label": "Intro",
                 "rigs": {"r": {"pos": [0, 0], "label": "카드", "keys": [{"t": "20f", "by": {"dx": 60}, "dur": "20f"}]},
                          "row": {"pos": [0, 160], "label": "칩 줄", "parent": "r"},
                          "hud": {"pos": [700, -420], "label": "HUD", "parent": "@camera.front"}},
                 "layers": [{"id": "bg", "screen": True, "ui": {"type": "bg", "preset": "dark"}},
                            {"id": "c", "rig": "r", "pos": [0, 0], "ui": dict(CHIP)},
                            {"id": "t1", "rig": "r", "kind": "text", "text": "Hello", "size": 40, "pos": [0, 60]},
                            {"id": "t2", "rig": "r", "kind": "text", "text": "World", "size": 40, "pos": [0, 110], "z": 0.05},
                            {"id": "k1", "rig": "row", "pos": [-80, 160], "ui": dict(CHIP)},
                            {"id": "k2", "rig": "row", "pos": [80, 160], "ui": dict(CHIP)},
                            {"id": "h1", "rig": "hud", "kind": "text", "text": "REC", "size": 32, "pos": [680, -420]},
                            {"id": "h2", "rig": "hud", "kind": "text", "text": "00:01", "size": 32, "pos": [780, -420]},
                            {"id": "solo", "kind": "text", "text": "One", "size": 40, "pos": [0, 300]},
                            {"id": "h", "kind": "text", "text": "Ship it fast", "size": 60, "pos": [0, -200],
                             "split": "words", "in": {"p": "rise"}}]}]

    def test_components_become_astracut_groups(self):
        """T18: structure "groups" (default): every component becomes an AstraCut group (compound clip) through the
        "group" command, created LAST and inner first (the outer group takes the inner group clip); no legacy flat
        `group` field is set; each group clip hangs on its component's tip null, its own timeline keeps only the nulls
        inside the boundary (no camera / shot root), its asset duration and its three names are set; every clip/text
        keeps its "S · comp · layer" label; the picture is unchanged (simulate <= 1e-6 px). "nulls" = no groups."""
        pl, cmds = self.v4(self.group_shots(), look={"vignette": 0.4})
        m = self.motion(cmds)
        specs = m["groups"]
        names = [g["name"] for g in specs]
        self.assertEqual(names[0], "S1 · 칩 줄")                       # inner first
        self.assertIn("S1 · 카드", names)
        self.assertIn("S1 · HUD", names)
        self.assertIn("S1 · h · 단어 3", names)
        card = specs[names.index("S1 · 카드")]
        self.assertEqual(card["inner"], [0])
        self.assertEqual(card["parent"], "a/r")                       # the rig (its tip chain level) carries every move
        self.assertEqual(card["keep"], {"a/row": None})               # inner rig kept inside, cut at the boundary
        self.assertEqual(card["member_parent"]["a.t2"], "#0")         # z member on a depth null
        self.assertEqual(specs[names.index("S1 · HUD")]["parent"], "a/hud")
        self.assertEqual(m["nulls"]["a/hud"]["_parent"], P.CAM_FRONT)
        be = GroupBackend()
        sent = []
        orig = be.batch
        be.batch = lambda cs: (sent.extend(cs), orig(cs))[1]
        with contextlib.redirect_stdout(io.StringIO()):
            ids = P.execute(pl, cmds, be)
        gcmds = [c for c in sent if c and c[0] == "group"]
        self.assertEqual(len(gcmds), len(specs))
        self.assertGreater(sent.index(gcmds[0]), max(i for i, c in enumerate(sent) if c[:2] == ["set", "/motion"]))
        gid = {g["name"]: int(ids["group:" + g["key"]]) for g in specs}
        self.assertIn(str(gid["S1 · 칩 줄"]), gcmds[names.index("S1 · 카드")])     # outer group takes the inner clip
        self.assertFalse([k for k in be.sets if k.endswith("/group")])           # no legacy flat groups
        motion = json.loads(be.sets["/motion"])
        nid = {v["name"]: int(k) for k, v in motion["nulls"].items()}
        self.assertEqual(int(be.sets[f"/motion/parents/{gid['S1 · 카드']}"]), nid["S1 · 카드"])
        self.assertEqual(int(be.sets[f"/motion/parents/{gid['S1 · HUD']}"]), nid["S1 · HUD"])
        for g in specs:
            n, ai = be.where[gid[g["name"]]]
            self.assertEqual(json.loads(be.sets[f"/timeline_names/{gid[g['name']]}"]), g["name"])
            self.assertEqual(json.loads(be.sets[f"/assets/{ai}/name"]), g["name"])
            self.assertEqual(json.loads(be.sets[f"/compounds/{n}/contents/name"]), g["name"])
            self.assertEqual(json.loads(be.sets[f"/assets/{ai}/duration"]), be.clip_dur)
            cm = json.loads(be.sets[f"/compounds/{n}/contents/motion"])
            self.assertIs(cm["layer_camera"], False)
            kept = {v.get("name") for v in cm.get("nulls", {}).values()}
            self.assertFalse(kept & {"Camera", "Camera dolly", "S1 · Intro", "Screen overlays"}, g["name"])
        n, _ = be.where[gid["S1 · 카드"]]
        cm = json.loads(be.sets[f"/compounds/{n}/contents/motion"])
        row = next(v for v in cm["nulls"].values() if v["name"] == "S1 · 칩 줄")
        self.assertNotIn("parent", row)
        self.assertEqual(cm["parents"][str(gid["S1 · 칩 줄"])], nid["S1 · 칩 줄"])
        self.assertTrue(any(v["name"].startswith("S1 · 카드 · 깊이") for v in cm["nulls"].values()))
        tn = json.loads(be.sets["/timeline_names"])
        self.assertEqual(tn[str(ids["a.c"])], "S1 · 카드 · c")
        self.assertEqual(tn[str(ids["a.h.1"])], "S1 · h · 단어 2/3")      # split words -> 단어 (chars -> 글자)
        worst, per, flips = P.groups.simulate(pl, m)
        self.assertLessEqual(worst, 1e-6)
        self.assertEqual(flips, [])
        self.assertTrue({"a.c", "a.t1", "a.t2", "a.k1", "a.h1", "a.h.0"} <= set(per))
        # structure "nulls": the same labels, no AstraCut groups; false: no labels either
        for st in ("nulls", False):
            pl, cmds = self.v4(self.group_shots(), structure=st)
            self.assertNotIn("groups", self.motion(cmds))
            be = GroupBackend()
            sent = []
            orig = be.batch
            be.batch = lambda cs: (sent.extend(cs), orig(cs))[1]
            with contextlib.redirect_stdout(io.StringIO()):
                P.execute(pl, cmds, be)
            self.assertFalse([c for c in sent if c and c[0] == "group"])
            self.assertFalse([k for k in be.sets if k.endswith("/group")])
            self.assertEqual("/timeline_names" in be.sets, st == "nulls")

    def test_group_identity_nesting_hud_depth(self):
        """T18b: the picture is identical with structure "groups" and "nulls" (member corners <= 1e-6 px on every frame)
        for nesting (outer card on a tilted, z-pushed rig + inner chip row), a HUD rig with its own move, members with a
        static z and with z keys (depth nulls), a split title, under a camera push; the inside draw order never flips."""
        shots = [{"id": "a", "start": 0, "dur": "150f", "label": "Intro",
                  "rigs": {"card": {"pos": [-300, 0], "label": "카드", "tilt": [8, -12], "z": 0.2,
                                    "in": {"p": "rise", "t": "5f", "from": {"dy": 80}},
                                    "keys": [{"t": "60f", "by": {"dx": 120}, "dur": "30f"}]},
                           "row": {"pos": [-300, 80], "label": "칩 줄", "parent": "card",
                                   "keys": [{"t": "40f", "to": {"dx": 40, "rot": 5}, "dur": "20f"}]},
                           "hud": {"pos": [700, -420], "label": "HUD", "parent": "@camera.front",
                                   "keys": [{"t": "20f", "to": {"dy": 20}, "dur": "20f"}]}},
                  "layers": [{"id": "bg", "screen": True, "ui": {"type": "bg", "preset": "dark"}},
                             {"id": "panel", "rig": "card", "pos": [-300, 0], "ui": dict(CARD, w=420, h=260)},
                             {"id": "title", "rig": "card", "kind": "text", "text": "Card title", "size": 40,
                              "pos": [-300, -80], "z": 0.05},
                             {"id": "val", "rig": "card", "kind": "text", "text": "42", "size": 40, "pos": [-200, -20],
                              "keys": [{"t": "30f", "to": {"z": 0.1}, "dur": "20f"}]},
                             {"id": "c1", "rig": "row", "pos": [-360, 80], "ui": dict(CHIP)},
                             {"id": "c2", "rig": "row", "pos": [-230, 80], "ui": dict(CHIP)},
                             {"id": "h1", "rig": "hud", "kind": "text", "text": "REC", "size": 32, "pos": [680, -420]},
                             {"id": "h2", "rig": "hud", "kind": "text", "text": "00:01", "size": 32, "pos": [780, -420]},
                             {"id": "loose", "pos": [400, 200], "ui": dict(CHIP)},
                             {"id": "head", "kind": "text", "text": "Ship it fast", "size": 60, "pos": [300, -200],
                              "split": "words", "in": {"p": "rise"}}]}]
        cam = [{"t": 0, "push": {"to": [0, 0], "ratio": 1.15, "dur": "60f"}}]
        pl, cmds = self.v4(shots, camera=cam, lens={"focal_mm": 50})
        m = self.motion(cmds)
        specs = {g["name"]: g for g in m["groups"]}
        self.assertEqual(set(specs), {"S1 · 칩 줄", "S1 · 카드", "S1 · HUD", "S1 · head · 단어 3"})
        card = specs["S1 · 카드"]
        self.assertEqual(len(card["depth"]), 2)                       # z 0.05 (static) and val (z keys)
        self.assertEqual(sorted(card["members"]), ["a.panel", "a.title", "a.val"])
        worst, per, flips = P.groups.simulate(pl, m)
        self.assertLessEqual(worst, 1e-6, per)
        self.assertEqual(flips, [])
        self.assertEqual(set(per), {"a.panel", "a.title", "a.val", "a.c1", "a.c2", "a.h1", "a.h2", "a.head.0", "a.head.1", "a.head.2"})
        _, c2 = self.v4(shots, camera=cam, lens={"focal_mm": 50}, structure="nulls")
        self.assertNotIn("groups", self.motion(c2))
        for k in ("nulls", "parents"):
            self.assertEqual(self.motion(c2)[k], m[k])               # "groups" changes nothing before the group step

    def test_group_sort_depth_and_track_order(self):
        """T18c: a group draws as ONE layer at its clip's depth. A counter at z 0.015 over its card plate (z 0, same
        rig) hangs on a "· 정렬" sort null at the counter's z (at z 0 it would sort under the plate); a split title at z 0
        ties with the plate, so its group clip is moved to a track above the plate even when AstraCut drops it on the
        bottom track; the picture and the inside order stay identical; a loose text under the title at the same depth
        (texts draw after clips) is a WARN."""
        shots = [{"id": "a", "start": 0, "dur": "90f",
                  "rigs": {"card": {"pos": [0, 0], "in": {"p": "rise", "t": "5f", "from": {"dy": 60}}}},
                  "layers": [{"id": "bg", "screen": True, "ui": {"type": "bg", "preset": "dark"}},
                             {"id": "under", "kind": "text", "text": "UNDER", "size": 90, "pos": [0, -60]},
                             {"id": "plate", "rig": "card", "pos": [0, 0], "ui": dict(CARD, w=620, h=360)},
                             {"id": "ttl", "rig": "card", "kind": "text", "text": "Weekly report", "size": 48,
                              "pos": [0, -60], "split": "words", "in": {"p": "rise", "t": "10f"}},
                             {"id": "num", "rig": "card", "kind": "text", "text": "0", "size": 60, "pos": [-150, 40],
                              "z": 0.015, "counter": {"from": 0, "to": 12, "dur": "24f", "t": "20f"}}]}]
        cam = [{"t": 0, "push": {"to": [0, 0], "ratio": 1.1, "dur": "60f"}}]
        pl, cmds = self.v4(shots, camera=cam, lens={"focal_mm": 50, "shutter": 180})
        m = self.motion(cmds)
        specs = {g["name"].split(" · ")[1]: g for g in m["groups"]}
        num, ttl = specs["num"], specs["ttl"]
        self.assertTrue(num["sort"])
        self.assertTrue(all(abs(z - 0.015) < 1e-9 for _, z in num["sort"]))
        self.assertIsNone(ttl["sort"])
        self.assertIn(["above", {"lid": "a.plate"}], ttl["order"])
        self.assertTrue([w for w in pl.warn if w.startswith("group ") and "a.under now draws above" in w])
        worst, per, flips = P.groups.simulate(pl, m)
        self.assertLessEqual(worst, 1e-6, per)
        self.assertEqual(flips, [])
        be = GroupBackend()
        be.bottom = True
        with contextlib.redirect_stdout(io.StringIO()):
            ids = P.execute(pl, cmds, be)
        motion = json.loads(be.sets["/motion"])
        gnum, gttl = int(ids["group:" + num["key"]]), int(ids["group:" + ttl["key"]])
        sn = motion["nulls"][str(motion["parents"][str(gnum)])]
        self.assertTrue(sn["name"].endswith("· 정렬"))
        card = next(int(k) for k, v in motion["nulls"].items() if v["name"].endswith("card"))
        self.assertEqual(sn["parent"], card)
        self.assertAlmostEqual(sn["pose"]["z"], 0.015 / 4.5)
        self.assertAlmostEqual(sn["pose"]["zoom"], 1 - 0.015 / 4.5)
        where = {c["id"]: i for i, t in enumerate(be.tracks) for c in t["clips"]}
        self.assertLess(where[gttl], where[int(ids["a.plate"])])          # tracks[0] draws last: above the plate

    def test_shutter_keeps_moving_inner_rig_top_level(self):
        """T18d: a lens shutter blurs only motion in a layer_camera timeline (a group's own timeline has none): a moving
        child rig is not nested into its card group but stays a top-level group on its own null (INFO); a still
        child rig is nested as before."""
        def shots(move):
            row = {"pos": [0, 160], "label": "칩 줄", "parent": "r"}
            if move:
                row["keys"] = [{"t": "40f", "to": {"dx": 120}, "dur": "20f"}]
            return [{"id": "a", "start": 0, "dur": "120f",
                     "rigs": {"r": {"pos": [0, 0], "label": "카드"}, "row": row},
                     "layers": [{"id": "c", "rig": "r", "pos": [0, 0], "ui": dict(CARD, w=600, h=420)},
                                {"id": "t1", "rig": "r", "kind": "text", "text": "Hello", "size": 40, "pos": [0, -100]},
                                {"id": "k1", "rig": "row", "pos": [-80, 160], "ui": dict(CHIP)},
                                {"id": "k2", "rig": "row", "pos": [80, 160], "ui": dict(CHIP)}]}]
        for move, nested in ((True, False), (False, True)):
            pl, cmds = self.v4(shots(move), lens={"focal_mm": 50, "shutter": 180})
            specs = {g["name"]: g for g in self.motion(cmds)["groups"]}
            card, row = specs["S1 · 카드"], specs["S1 · 칩 줄"]
            self.assertEqual(bool(card["inner"]), nested)
            self.assertEqual(row["parent"], "a/row")
            self.assertEqual(bool([i for i in pl.info if "칩 줄: stays a top-level group (its null moves" in i]), move)
            worst, _, flips = P.groups.simulate(pl, self.motion(cmds))
            self.assertLessEqual(worst, 1e-6)
            self.assertEqual(flips, [])
        pl, cmds = self.v4(shots(True), lens={"focal_mm": 50})           # no shutter: nested even when it moves
        self.assertTrue({g["name"]: g for g in self.motion(cmds)["groups"]}["S1 · 카드"]["inner"])

    def rig_shot(self, follow=True, extra=None):
        r = {"pos": [0, 0], "in": {"p": "rise", "t": "10f", "from": {"dy": 60}, "dur": "20f"}}
        if follow:
            r["follow"] = {"lag": "2f", "step": "1f", "drag": 0.08, "settle": 0.05}
        layers = [{"id": "m0", "rig": "r", "pos": [0, 0], "ui": dict(CHIP)},
                  {"id": "m1", "rig": "r", "kind": "text", "text": "Hello", "size": 40, "pos": [0, 60]},
                  {"id": "m2", "rig": "r", "pos": [0, 120], "ui": dict(CHIP)}] + (extra or [])
        return [{"id": "a", "start": 0, "dur": "120f", "rigs": {"r": r}, "layers": layers}]

    def test_follow_keys(self):
        """T19: rig rise 60 px, follow lag 2 f + 1 f per member: settle key at t1 + 2 + i f; text has none; a member
        with its own overlapping dy is skipped with an INFO."""
        pl, _ = self.v4(self.rig_shot(extra=[{"id": "m3", "rig": "r", "pos": [0, 180], "ui": dict(CHIP),
                                              "keys": [{"t": "20f", "to": {"dy": 20}, "dur": "20f"}]}]))
        t1 = 30
        for i, lid in ((0, "a.m0"), (2, "a.m2")):
            r = self.rec(pl, lid)
            py = r.chk["position_y"]
            base = py[0][1]
            settle = [k for k in py if k[1] * 540 * r.comp < base * 540 * r.comp - 0.5]   # settle pushes up (-dy)
            self.assertEqual(self.frames(py)[2], t1 + 2 + i, lid)
            self.assertTrue(settle)
            self.assertAlmostEqual(py[-1][1], base, places=9)
            self.assertTrue([m for m in r.macros if m["kind"] == "follow"])
        rt = self.rec(pl, "a.m1")
        self.assertEqual(self.frames(rt.chk["position_y"]), [10, 17, t1 + 2 + 1])
        self.assertTrue([i for i in pl.info if "a.m3: follow on position_y skipped" in i])
        self.assertEqual(self.frames(self.rec(pl, "a.m3").chk["position_y"]), [20, 40])

    def test_fade_members_stagger(self):
        """T20: members without an own "in" fade in at rig.in.t + i * 2 f (linear, 6 f); "none" turns it off."""
        pl, _ = self.v4(self.rig_shot(follow=False))
        for i, lid in enumerate(("a.m0", "a.m1", "a.m2")):
            op = self.rec(pl, lid).chk["opacity"]
            self.assertAlmostEqual(op[0][0] * 60, 10 + 2 * i, delta=0.2)
            self.assertAlmostEqual((op[1][0] - op[0][0]) * 60, 6, delta=0.2)
            self.assertEqual([k[2] for k in op], [None, None])
        shots = self.rig_shot(follow=False)
        shots[0]["rigs"]["r"]["fade_members"] = "none"
        pl, _ = self.v4(shots)
        self.assertNotIn("opacity", self.rec(pl, "a.m0").chk)


class V4ReviewFixTests(V4Case):
    """Review fixes: over_px only on position, plan-level rig parents on chain tips, pivot with scale * stretch,
    smooth diagonal arcs, key objects >= 1 ms apart, inexact split halves bake."""

    def test_over_px_is_position_only(self):
        """spring.over_px overshoots the travel by over_px (along the chord); scale / rotation do not overshoot."""
        pl, _ = self.one([layer("c", [-300, 200], keys=[{"t": "10f", "to": {"dx": 300, "dy": -300, "scale": 1.1, "rot": 10},
                                                           "spring": {"over_px": 20, "zeta": 0.45}, "arc": 0}])])
        r = self.rec(pl, "a.c")
        rs = r.chk["scale"][0][1]
        self.assertLessEqual(max(k[1] for k in r.chk["scale"]), rs * 1.1 + 1e-9)
        self.assertLessEqual(max(k[1] for k in r.chk["rotation"]), 10 + 1e-9)
        x, y = r.chk["position_x"], r.chk["position_y"]
        ox = (x[1][1] - x[-1][1]) * pl.W / 2
        oy = (y[1][1] - y[-1][1]) * pl.H / 2
        self.assertAlmostEqual(math.hypot(ox, oy), 20, delta=0.5)
        self.assertAlmostEqual(abs(ox), abs(oy), delta=0.5)          # along the 45 deg chord
        # rig: by (300, -200) -> 20 px along the chord; to zoom 1.1 with over_px -> zoom never past 1.1
        shots = [{"id": "s", "start": 0, "dur": "180f",
                  "rigs": {"r": {"pos": [-300, 200], "keys": [
                      {"t": "10f", "by": {"dx": 300, "dy": -200}, "spring": {"over_px": 20, "zeta": 0.45}, "arc": 0},
                      {"t": "90f", "to": {"dx": 200, "zoom": 1.1}, "spring": {"over_px": 15, "zeta": 0.45}}]}},
                  "layers": [{"id": "m", "rig": "r", "pos": [-300, 200], "ui": dict(CARD)}]}]
        pl, cmds = self.v4(shots)
        ks = self.motion(cmds)["nulls"]["s/r"]["pose"]["keys"]
        self.assertLessEqual(max(k.get("zoom", 1.0) for k in ks), 1.1 + 1e-9)
        first = ks[1]
        self.assertAlmostEqual(math.hypot(first["x"] * pl.W / 2, first["y"] * pl.H / 2), 20, delta=0.5)

    def test_plan_rig_parent_hangs_on_the_chain_tip(self):
        """A plan-level rig's "parent" resolves to the parent's deepest chain level (as shot-local rigs do)."""
        shots = [{"id": "s", "start": 0, "dur": "120f", "rigs": {"c": {"pos": [-300, 0], "parent": "a"}},
                  "layers": [{"id": "on_a", "rig": "a", "pos": [-300, 0], "ui": dict(CARD)},
                             {"id": "on_b", "rig": "b", "pos": [-300, 0], "ui": dict(CARD)},
                             {"id": "on_c", "rig": "c", "pos": [-300, 0], "ui": dict(CARD)}]}]
        pl, cmds = self.v4(shots, rigs={"a": {"pos": [-300, 0], "keys": [{"t": "20f", "by": {"dx": 600}}]},
                                        "b": {"pos": [-300, 0], "parent": "a"}})
        nulls = self.motion(cmds)["nulls"]
        self.assertEqual(nulls["b"]["_parent"], "a·2")
        self.assertEqual(nulls["s/c"]["_parent"], "a·2")
        pts = [self.screen_point(pl, f"s.{n}", 30) for n in ("on_a", "on_b", "on_c")]
        for p in pts[1:]:
            self.assertAlmostEqual(p[0], pts[0][0], delta=0.01)
            self.assertAlmostEqual(p[1], pts[0][1], delta=0.01)

    def test_pivot_uses_scale_times_stretch(self):
        """pivot bottom with scale 1.3 then sy 0.8: the centre offset is (1 - S sy) o, so the bottom edge stays put."""
        pl, _ = self.one([layer("piv", [-700, -300], pivot="bottom", ui=dict(CARD, w=200, h=200),
                                keys=[{"t": "30f", "to": {"scale": 1.3}, "dur": "20f"}, {"t": "40f", "to": {"sy": 0.8}, "dur": "20f"}])])
        r = self.rec(pl, "a.piv")
        rs, p0 = r.base_vals["scale"], r.base_vals["position_y"]
        o = None
        for f in (60, 58, 56, 52, 48, 46, 44, 42, 40):      # 60 first: the rest gives o; the old sum drifts 6 px
            t = f / 60
            S = r.val("scale", t) / rs
            sy = r.val("stretch_y", t) if "stretch_y" in r.chk else 1.0
            dpy = (r.val("position_y", t) - p0) * pl.H / 2
            if o is None:
                o = dpy / (1 - S * sy)
                self.assertTrue(90 < o < 110, o)          # about half the 200 px card
            self.assertAlmostEqual(dpy, (1 - S * sy) * o, delta=0.5, msg=f)

    def test_diagonal_arc_is_smooth(self):
        """The diagonal arc has a continuous tangent (no V at the apex), sagitta/chord ~ 0.12, apex mid-path."""
        pl, _ = self.one([layer("d", [-400, 200], keys=[{"t": "10f", "to": {"dx": 600, "dy": -400}, "dur": "23f"}])])
        r = self.rec(pl, "a.d")
        arc = next(m for m in r.macros if m["kind"] == "arc")
        N = 2000
        pts = [(r.val("position_x", arc["t"] + arc["dur"] * i / N) * pl.W / 2,
                r.val("position_y", arc["t"] + arc["dur"] * i / N) * pl.H / 2) for i in range(N + 1)]
        A, B = pts[0], pts[-1]
        ch = math.hypot(B[0] - A[0], B[1] - A[1])
        nx, ny = -(B[1] - A[1]) / ch, (B[0] - A[0]) / ch
        sag = max(abs((p[0] - A[0]) * nx + (p[1] - A[1]) * ny) for p in pts)
        self.assertTrue(0.096 <= sag / ch <= 0.15, sag / ch)
        worst = 0.0
        for i in range(1, N):
            a = (pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
            b = (pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
            if math.hypot(*a) * N / arc["dur"] / 60 < 5:      # px per frame: ignore the near-rest ends
                continue
            worst = max(worst, abs(math.degrees(math.atan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1]))))
        self.assertLess(worst, 3.0)

    def test_key_objects_at_least_1ms_apart(self):
        """Generated sub-frame times (arc apex, curve slots) never land within AstraCut's 1 ms key epsilon."""
        pl, cmds = self.one([layer("d", [-400, 200], keys=[{"t": "10f", "to": {"dx": 600, "dy": -400}, "dur": "23f"},
                                                            {"t": "18f", "to": {"scale": 1.1}, "dur": "10f"}]),
                             layer("p", [300, 0], keys=[{"t": "20f", "to": {"dx": 300}, "spring": {"over": 0.12}, "squash": 0.1}])])
        for bind, js in golden_util.keyframes(cmds).items():
            ts = [k["time"] for k in json.loads(js)]
            for a, b in zip(ts, ts[1:]):
                self.assertGreaterEqual(b - a, 0.001 - 1e-9, (bind, a, b))

    def test_split_curve_inexact_half_bakes(self):
        """A right half with a control x outside [0, 1] (snap) is False, not clamped; bake_part reproduces it."""
        c = P.EASE["snap"]
        left, right = P.split_curve(c, 0.11)
        self.assertIsNot(left, False)
        self.assertIs(right, False)
        self.assertIs(P.curve_slice(c, 0.11, 1.0), False)
        keys = P.bake_part(0.0, 0.0, 1.0, 100.0, c, 0.25, 0.75, 60)
        self.assertAlmostEqual(keys[0][0], 0.25)
        self.assertAlmostEqual(keys[-1][0], 0.75)
        for t, v, cv in keys:
            self.assertIsNone(cv)
            self.assertAlmostEqual(v, 100 * P.bezier_y(c, t), places=6)
        for name, cc in P.EASE.items():         # the v4 library curves still split exactly everywhere
            if cc and name in ("enter", "move", "release", "move-long", "enter-long", "spring-leg", "wind"):
                for k in range(1, 100):
                    self.assertNotIn(False, P.split_curve(cc, k / 100), (name, k))


class V3GoldenTests(unittest.TestCase):
    def test_v3_byte_compat(self):
        """T5: "motion_version": 3 reproduces the pre-v4 command list (tests/golden/v3-golden.json, captured from the
        pre-change plan.py): with "structure": false byte for byte; with the default structure the keyframes, the
        static values and the rig null poses are the same (only the shot root / names are added)."""
        with open(golden_util.GOLDEN, encoding="utf-8") as f:
            gold = json.load(f)
        cmds, pl = golden_util.compile_template(P, structure=False)
        self.assertEqual(len(cmds), len(gold))
        for i, (a, b) in enumerate(zip(cmds, gold)):
            self.assertEqual(a, b, f"command {i}")
        self.assertTrue([w for w in pl.warn if "a.card: rotation segment at f40 moved +1f (curve conflict)" in w])
        cmds, pl = golden_util.compile_template(P)
        self.assertEqual(golden_util.keyframes(cmds), golden_util.keyframes(gold))
        st = lambda cs: [c["c"] for c in cs if "c" in c and c["c"][0] == "set" and not c["c"][1].endswith("/keyframes")]  # noqa: E731
        self.assertEqual(st(cmds), st(gold))
        mg, mc = gold[-1], cmds[-1]
        for n, nd in mg["nulls"].items():
            self.assertEqual(mc["nulls"][n]["pose"], nd["pose"], n)
        for lid, par in mg["parents"].items():
            self.assertEqual(mc["parents"][lid], par, lid)


if __name__ == "__main__":
    unittest.main()
