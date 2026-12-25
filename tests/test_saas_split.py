"""Tests for the split gate (motioncheck.py split) and the planned split proxy (splitproxy.py, plan.py check hook).
Spec: gap2/spec REPORT §2.3, §4.5, §4.9 tests 9, 10 and 12.

Fast tests compile plans in check mode (no AstraCut, no rendering). The video tests (test 9 and one reference
segment) need the recorded renders / reference clips and take about a minute; they skip when a file is missing or
when SAAS_SPLIT_SKIP_VIDEO=1."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

SKILL = Path(__file__).resolve().parents[1] / "skills" / "astracut-saas-motion"
sys.path.insert(0, str(SKILL / "scripts"))
import motioncheck as MC  # noqa: E402
import plan as P  # noqa: E402
import splitproxy as SP  # noqa: E402

SCRATCH = Path(os.environ.get("SAAS_SPLIT_DATA", Path.home() / "AppData/Local/Temp/claude/s/182219105483/scratchpad"))
V2_PLAN = SCRATCH / "v2" / "demo" / "taskloop-v2.plan.json"
V2_VIDEO = Path(os.environ.get("SAAS_SPLIT_V2", Path.home() / "Movies/AstraCut/saas-demo/taskloop-teaser-v2.mp4"))
COSTA_PLAN = SCRATCH / "gap2" / "tools" / "proto" / "cost_A.plan.json"
COSTA_VIDEO = SCRATCH / "gap2" / "tools" / "proto" / "cost_A.mp4"
REF_VIDEO = SCRATCH / "yt" / "video" / "ref-08.mp4"      # NJ_5j4_bento 80.3-83.1 s (split REPORT §6: passes)
SKIP_VIDEO = os.environ.get("SAAS_SPLIT_SKIP_VIDEO") == "1"
CARD = {"type": "card", "w": 200, "h": 120, "radius": 16, "fill": "#262a40"}


def near(tc, got, want, rel=0.05, what=""):
    tc.assertLessEqual(abs(got - want), rel * abs(want), f"{what}: {got:.4f} vs {want} (+-{rel * 100:.0f} %)")


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


class PlanCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def compile(self, shots, canvas=(960, 540, 60), check=True, **top):
        t = 0
        for s in shots:                       # consecutive shots
            s.setdefault("start", f"{t}f")
            t = int(str(s["start"]).rstrip("f")) + int(str(s["dur"]).rstrip("f"))
        plan = {"project": "p.starcut.json", "canvas": list(canvas), "shots": shots, **top}
        path = os.path.join(self.tmp.name, "plan.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(plan, f)
        pl = P.Plan(path)
        _, rows = P.compile_plan(pl, render=False)
        if check:
            quiet(P.check, pl, rows)
        return pl

    @staticmethod
    def warns(pl, text):
        return [w for w in pl.warn if text in w]


# ---------------------------------------------------------------- gate logic (no video)
class SplitGateTests(unittest.TestCase):
    def res(self, **m):
        base = dict(conc_ge3=0.30, conc_mean=1.9, onsets_per_s=6.6, pps10=2.2, activity=0.06, dead_run_share=0.10,
                    dead=0.30, longest_dead_s=0.8)
        base.update(m)
        return {"metrics": base, "shots": [dict(base, id="a")]}

    def test_reference_like_passes_and_v2_fails(self):
        r = MC.split_gates(self.res())
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual(r["shots"][0]["core_pass"], 5)
        v2 = MC.split_gates(self.res(**MC.SPLIT_V2))
        self.assertEqual(v2["verdict"], "FAIL")
        self.assertEqual(next(g for g in v2["gates"] if g["name"] == "core")["value"], 0)

    def test_pass_rule_core_four_of_five_and_dead_runs(self):
        # one core gate may fail
        self.assertEqual(MC.split_gates(self.res(onsets_per_s=4.0))["verdict"], "PASS")
        # two core gates fail -> FAIL
        self.assertEqual(MC.split_gates(self.res(onsets_per_s=4.0, conc_mean=0.9))["verdict"], "FAIL")
        # G6 and longest dead run are hard gates
        self.assertEqual(MC.split_gates(self.res(dead_run_share=0.30))["verdict"], "FAIL")
        self.assertEqual(MC.split_gates(self.res(longest_dead_s=1.4))["verdict"], "FAIL")
        # G7 only warns
        r = MC.split_gates(self.res(dead=0.60))
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual(next(g for g in r["gates"] if g["name"] == "G7")["status"], "WARN")
        # --set overrides
        self.assertEqual(MC.split_gates(self.res(onsets_per_s=4.0, conc_mean=0.9), sets=["core_min=3"])["verdict"], "PASS")

    def test_dead_runs_skip_invalid_frames_and_break_at_shots(self):
        conc = np.array([0, 0, 1, 0, 0, 0, 0, 0, 0, 2])
        valid = np.array([0, 1, 1, 1, 0, 1, 1, 1, 1, 1], bool)
        shot = np.array([0, 0, 0, 0, 0, 0, 1, 1, -1, 1])
        runs = MC.split_dead_runs(conc, valid, shot, 30.0)
        # f1 (f0 invalid), f3-f5 across the invalid f4 (3 valid frames), f6-f7 (shot 1; f8 out of shots ends it)
        self.assertEqual(runs, [(0, 1, 1, 1), (0, 3, 5, 2), (1, 6, 7, 2)])

    def test_parser_has_split(self):
        a = MC.build_parser().parse_args(["split", "x.mp4", "--plan", "p.json", "--start", "1", "--end", "3",
                                          "--gate", "teaser", "--json", "o.json"])
        self.assertEqual((a.video, a.plan, a.start, a.end, a.gate, a.json), ("x.mp4", "p.json", 1.0, 3.0, "teaser", "o.json"))


# ---------------------------------------------------------------- test 9: the metric on recorded renders
@unittest.skipIf(SKIP_VIDEO, "SAAS_SPLIT_SKIP_VIDEO=1")
class SplitVideoTests(unittest.TestCase):
    def test_9_v2_reproduces_split_report(self):
        if not V2_VIDEO.exists():
            self.skipTest(f"missing {V2_VIDEO}")
        plan = str(V2_PLAN) if V2_PLAN.exists() else None
        r = quiet(MC.split_measure, str(V2_VIDEO), plan=plan)
        MC.split_gates(r)
        m = r["metrics"]
        near(self, m["onsets_per_s"], 3.68, what="onsets/s")
        near(self, m["conc_mean"], 0.73, what="concurrency")
        near(self, m["conc_ge3"], 0.085, what="share >= 3")
        near(self, m["dead"], 0.61, what="no-motion")
        near(self, m["dead_run_share"], 0.36, what="dead-run share")
        near(self, m["longest_dead_s"], 2.37, what="longest dead run")
        self.assertEqual(r["verdict"], "FAIL")
        if plan:
            self.assertEqual([s["id"] for s in r["shots"]], ["s1", "s2", "s3", "s4", "s5"])
            px = r.get("proxy")
            self.assertTrue(px and px["video"]["proxy"], r.get("proxy_error"))
            self.assertGreater(px["video"]["ratio"]["onsets_per_s"], 0)

    def test_9_cost_a_reproduces_c6(self):
        if not COSTA_VIDEO.exists():
            self.skipTest(f"missing {COSTA_VIDEO}")
        r = quiet(MC.split_measure, str(COSTA_VIDEO))
        MC.split_gates(r)
        m = r["metrics"]
        near(self, m["onsets_per_s"], 3.67, what="onsets/s")
        near(self, m["conc_mean"], 0.76, what="concurrency")
        near(self, m["conc_ge3"], 0.061, what="share >= 3")
        self.assertEqual(r["verdict"], "FAIL")

    def test_reference_segment_passes(self):
        if not REF_VIDEO.exists():
            self.skipTest(f"missing {REF_VIDEO}")
        r = quiet(MC.split_measure, str(REF_VIDEO), start=80.3, end=83.1)
        MC.split_gates(r)
        self.assertEqual(r["verdict"], "PASS", [(g["name"], g["value"]) for g in r["gates"]])
        near(self, r["metrics"]["onsets_per_s"], 9.26, rel=0.10, what="bento onsets/s")


# ---------------------------------------------------------------- test 10: the planned proxy
def proxycal_group(lid):
    """the grouping spec/py/proxycal.py used on cost_A (one group per KPI / chart / bar set / avatar row)."""
    g = lid.split("_")[0] if lid[:1] in "kbt" or lid.startswith("chart") else lid
    if lid.startswith("bars"):
        g = "bars"
    if lid.startswith("team"):
        g = "team"
    if lid.startswith("chart_dot"):
        g = lid
    return g


class ProxyTests(PlanCase):
    def test_10_cost_a_proxy_matches_calibration(self):
        if not COSTA_PLAN.exists():
            self.skipTest(f"missing {COSTA_PLAN}")
        pl = P.Plan(str(COSTA_PLAN))
        pl.p["motion_version"] = 3                     # calibration plan: v3 keys (v4 auto durations move the proxy)
        pl.mv, pl.v4, pl.curve_slots, pl.sub_slots = 3, False, "frame", False
        for L in pl.p["shots"][0]["layers"]:
            L["group"] = proxycal_group(L["id"])
        _, rows = P.compile_plan(pl, render=False)
        tl = SP.timeline(pl)
        v = tl["video"]
        self.assertAlmostEqual(v["onsets_per_s"], 9.6, places=2)
        self.assertAlmostEqual(v["conc_mean"], 2.36, places=2)
        self.assertAlmostEqual(v["conc_ge3"], 0.50, places=2)
        quiet(P.check, pl, rows)
        self.assertTrue(self.warns(pl, "split proxy s:"))
        self.assertTrue(self.warns(pl, "layers video mean 30.0"))
        est = SP.layer_load(pl)["est"][:150].mean()
        near(self, est, 1.27, rel=0.30, what="est s/f vs cost_A rerun")          # test 12 (estimate side)
        near(self, est, 1.46, rel=0.30, what="est s/f vs cost_A")

    def test_onset_rule_and_concurrency(self):
        # a: entrances 2f apart in one group = 1 onset; b: 2 starts 6f apart = 2 onsets; c alone
        lay = [{"id": "a1", "group": "a", "pos": [-300, 0], "ui": dict(CARD), "in": {"p": "rise", "t": "0f", "dur": "20f"}},
               {"id": "a2", "group": "a", "pos": [-300, 150], "ui": dict(CARD), "in": {"p": "rise", "t": "2f", "dur": "20f"}},
               {"id": "b1", "group": "b", "pos": [0, 0], "ui": dict(CARD), "in": {"p": "pop", "t": "10f", "dur": "10f"}},
               {"id": "b2", "group": "b", "pos": [0, 150], "ui": dict(CARD), "in": {"p": "pop", "t": "16f", "dur": "10f"}},
               {"id": "c", "pos": [300, 0], "ui": dict(CARD), "in": {"p": "fade", "t": "40f", "dur": "12f"}}]
        pl = self.compile([{"id": "s", "dur": "60f", "layers": lay}], check=False)
        tl = SP.timeline(pl)
        self.assertEqual(tl["onsets"], [0, 10, 16, 40])
        self.assertEqual(int(tl["conc"][12]), 2)           # a and b move, a2 + a1 are one group
        self.assertEqual(int(tl["conc"][55]), 0)
        self.assertEqual(tl["shots"][0]["groups"], 3)

    def test_slow_drift_is_not_a_piece(self):
        # d: 40 px over 120 f (0.7 px/f at 1920: the metric's slack absorbs it); m: 300 px over 20 f
        lay = [{"id": "d", "pos": [0, 0], "ui": dict(CARD), "keys": [{"t": 0, "dur": "120f", "to": {"dx": 40}, "ease": "linear"}]},
               {"id": "m", "pos": [0, 150], "ui": dict(CARD), "keys": [{"t": 0, "dur": "20f", "to": {"dx": 300}}]}]
        pl = self.compile([{"id": "s", "dur": "120f", "layers": lay}], check=False)
        kinds = {(p["group"], p["kind"]) for p in SP.pieces(pl)}
        self.assertIn(("d", "drift"), kinds)
        self.assertIn(("m", "key"), kinds)
        self.assertEqual(SP.timeline(pl)["onsets"], [0])

    def test_same_timing_warn_and_fail(self):
        lay = [{"id": f"c{i}", "pos": [-400 + 160 * i, 0], "ui": dict(CARD), "in": {"p": "rise", "t": f"{6 * i}f", "dur": "20f"}}
               for i in range(6)]
        pl = self.compile([{"id": "s", "dur": "90f", "layers": lay}])
        w = self.warns(pl, "same timing s")
        self.assertTrue(w and w[0].startswith("FAIL"), pl.warn)
        for i, L in enumerate(lay):
            L["in"]["dur"] = f"{8 + 5 * i}f"
            L["in"]["p"] = ("rise", "pop", "fade")[i % 3]
        pl = self.compile([{"id": "s", "dur": "90f", "layers": lay}])
        self.assertFalse(self.warns(pl, "same timing"))

    def test_same_timing_message_v4(self):
        # the old advice "pops 6-10f" contradicts v4 (springs, auto durations): the message points at v4 instead
        lay = [{"id": f"c{i}", "pos": [-400 + 160 * i, 0], "ui": dict(CARD), "in": {"p": "rise", "t": f"{6 * i}f", "dur": "20f"}}
               for i in range(6)]
        pl = self.compile([{"id": "s", "dur": "90f", "layers": lay}])
        w = self.warns(pl, "same timing s")
        self.assertTrue(w)
        self.assertNotIn("pops 6-10f", w[0])
        self.assertIn("spring", w[0])
        self.assertIn("auto", w[0])

    def test_spring_entrance_is_its_own_timing_unit(self):
        if "enter" not in P.EASE:
            self.skipTest("plan.py without the v4 curves")
        lay = [{"id": f"p{i}", "pos": [-420 + 160 * i, 0], "w": 120, "ui": dict(CARD, w=120, h=120),
                "in": {"p": "pop", "t": f"{5 * i}f"}} for i in range(6)]
        pl = self.compile([{"id": "s", "dur": "120f", "layers": lay}], check=False)
        ps = SP.pieces(pl)
        for i in range(4):
            rec = next(r for r in pl.recs if r.id == f"p{i}")
            mine = [q for q in ps if q["lid"] == rec.lid]
            starts = [q for q in mine if q.get("start")]
            self.assertEqual(len(starts), 1, mine)                       # the spring legs are not extra pieces
            ez = lambda q: json.loads(q["ease"]) if isinstance(q.get("ease"), str) and q["ease"].startswith("[") else q.get("ease")
            sp = [q for q in mine if isinstance(ez(q), list) and ez(q) and ez(q)[0] == "spring"]
            self.assertTrue(sp, mine)
            m = next(m for m in rec.macros if m["kind"] == "spring")
            self.assertAlmostEqual(ez(sp[0])[1], m["params"]["zeta"], places=2)      # the unit is ("spring", zeta, h)
            self.assertEqual(sp[0]["dur"], int(round(float(m["params"]["h"]))))     # dur = first leg h (frames)
        # four equal springs on one ease + leg are still "same timing"; the unit is ("spring", zeta, h)
        quiet(P.check, pl, P.compile_plan(pl, render=False)[1])
        self.assertTrue(self.warns(pl, "same timing s"))

    def test_camera_speed_rules_use_cam_corner_speed(self):
        lay = [{"id": f"c{i}", "pos": [-400 + 160 * i, 0], "ui": dict(CARD), "in": {"p": ("rise", "pop", "fade")[i % 3],
                "t": f"{2 * i}f", "dur": f"{10 + 4 * i}f"}} for i in range(5)]
        n = 60

        def fast(plan):
            return np.full(n, 40.0)

        with mock.patch.object(P, "cam_corner_speed", fast, create=True):
            pl = self.compile([{"id": "s", "dur": f"{n}f", "layers": lay}])
        self.assertTrue([w for w in pl.warn if w.startswith("FAIL cam over build s")], pl.warn)
        self.assertTrue(self.warns(pl, "stagger hidden s"))

        def slow(plan):
            return {"s": [10.0] * n}

        with mock.patch.object(P, "cam_corner_speed", slow, create=True):
            pl = self.compile([{"id": "s", "dur": f"{n}f", "layers": lay}])
        self.assertFalse(self.warns(pl, "cam over build"))
        self.assertFalse(self.warns(pl, "stagger hidden"))

        def broken(plan):
            raise RuntimeError("half-written")

        with mock.patch.object(P, "cam_corner_speed", broken, create=True):
            pl = self.compile([{"id": "s", "dur": f"{n}f", "layers": lay}])      # never raises
        self.assertFalse(self.warns(pl, "stagger hidden"))

    def test_glued_hero_and_assemble_exemption(self):
        items = [{"t": "text", "text": f"Label {i}", "x": 10, "y": 10 + 14 * i, "size": 10} for i in range(4)] + \
                [{"t": "kpi", "x": 100, "y": 10, "label": "MRR", "value": "$12k"}]
        hero = {"id": "dash", "pos": [0, 0], "ui": {"type": "card", "w": 520, "h": 320, "items": items},
                "in": {"p": "rise", "dur": "20f"}}
        pl = self.compile([{"id": "s", "dur": "120f", "layers": [hero]}])
        self.assertTrue(self.warns(pl, "glued hero s.dash"), pl.warn)
        hero["hero"] = False
        pl = self.compile([{"id": "s", "dur": "120f", "layers": [hero]}])
        self.assertFalse(self.warns(pl, "glued hero"))

    def test_no_onset_and_dead_end_card(self):
        lay = [{"id": "logo", "pos": [0, 0], "ui": dict(CARD), "in": {"p": "pop", "dur": "12f"}}]
        pl = self.compile([{"id": "end", "dur": "120f", "layers": lay,
                            "camera": [{"t": "10f", "lock": {"reason": "endcard"}}]}])
        self.assertTrue(self.warns(pl, "no onset end f"), pl.warn)
        self.assertTrue(self.warns(pl, "dead end card end"), pl.warn)

    def test_part_padding(self):
        from PIL import Image
        im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
        im.paste((255, 255, 255, 255), (80, 80, 120, 120))
        im.save(os.path.join(self.tmp.name, "pad.png"))
        lay = [{"id": "p", "pos": [0, 0], "src": "pad.png", "in": {"p": "pop", "dur": "10f"}}]
        pl = self.compile([{"id": "s", "dur": "60f", "layers": lay}])
        self.assertTrue(self.warns(pl, "part padding pad.png: alpha bbox is 4 %"), pl.warn)

    def test_counter_roll_is_one_live_piece(self):
        lay = [{"id": "n", "kind": "text", "text": "0", "pos": [0, 0], "counter": {"from": 0, "to": 500, "dur": "40f", "t": "10f"},
                "in": {"p": "fade", "dur": "8f"}}]
        pl = self.compile([{"id": "s", "dur": "90f", "layers": lay}], check=False)
        pcs = SP.pieces(pl)
        roll = [p for p in pcs if p["kind"] == "counter"]
        win = [p for p in pcs if p["kind"] == "counter-window"]
        self.assertTrue(roll and all(p["live"] and p["visible"] and p["group"] == "n" for p in roll))
        self.assertEqual(len(win), 1)
        self.assertGreaterEqual(win[0]["f1"] - win[0]["f0"], 30)
        self.assertFalse([p for p in pcs if p["kind"] in ("cut-in", "cut-out")])     # part swaps are not pieces
        self.assertLessEqual(len([f for f in SP.timeline(pl)["onsets"] if f > 12]), len(roll))

    def test_life_loop_is_live(self):
        lay = [{"id": "dot", "pos": [0, 0], "ui": dict(CARD), "in": {"p": "pop", "dur": "10f"}, "life": ["pulse"]},
               {"id": "end", "pos": [0, 200], "ui": dict(CARD), "in": {"p": "pop", "dur": "10f"}}]
        pl = self.compile([{"id": "s", "dur": "150f", "layers": lay,
                            "camera": [{"t": "20f", "lock": {"reason": "endcard"}}]}])
        pcs = SP.pieces(pl)
        life = [p for p in pcs if p["group"] == "dot" and p["kind"] == "life"]
        win = [p for p in pcs if p["group"] == "dot" and p["kind"] == "life-window"]
        self.assertTrue(life and all(p["live"] and p["visible"] for p in life), pcs)
        self.assertEqual(len(win), 1)
        self.assertGreaterEqual(win[0]["f1"], 140)
        self.assertFalse(self.warns(pl, "no onset s f"))          # the loop keeps the shot alive
        self.assertTrue(self.warns(pl, "dead end card s"))        # but one loop is not enough for an end card

    def test_hook_never_raises(self):
        pl = self.compile([{"id": "s", "dur": "30f", "layers": [{"id": "a", "pos": [0, 0], "ui": dict(CARD)}]}], check=False)
        pl.recs = 5         # broken state: the hook reports and returns
        out = quiet(SP.check_hook, pl)
        self.assertEqual(out, [])
        self.assertTrue([i for i in pl.info if "split proxy skipped" in i])


class ThinLanesBigPopTests(PlanCase):
    """r10 plan-side rules: "thin lanes" (hold != dead) and "big pop" (big panels enter with scale / slide)."""
    BG = {"id": "bg", "screen": True, "ui": {"type": "bg", "preset": "black"}}

    def test_thin_lanes_under_a_read_lock(self):
        pl = self.compile([{"id": "s", "dur": "180f", "layers": [dict(self.BG), {"id": "a", "pos": [0, 0], "ui": dict(CARD),
                                                                                  "in": {"t": 0, "dur": "12f"}}],
                            "camera": [{"t": "60f", "lock": {"reason": "read", "dur": "90f"}}]}])
        w = self.warns(pl, "thin lanes s f0-f179")
        self.assertTrue(w, pl.warn)
        self.assertIn("under the read lock f60-f150", w[0])                  # a lock labels, it does not exempt
        self.assertIn("micro-lanes", w[0])

    def test_frames_the_camera_carries_are_not_thin(self):
        pl = self.compile([{"id": "s", "dur": "180f", "layers": [dict(self.BG), {"id": "a", "pos": [0, 0], "ui": dict(CARD),
                                                                                  "in": {"t": 0, "dur": "12f"}}],
                            "camera": [{"t": "4f", "move": {"x": 1.6, "dur": "172f", "ease": "travel-long"}}]}])
        w = self.warns(pl, "thin lanes s")
        self.assertFalse([x for x in w if x.startswith("thin lanes s f0-")], w)   # the fast middle is carried
        short = self.compile([{"id": "s", "dur": "100f", "layers": [dict(self.BG), {"id": "a", "pos": [0, 0], "ui": dict(CARD)}]}])
        self.assertFalse(self.warns(short, "thin lanes"))                     # shots < 2 s are not judged

    def pop(self, fill, inn, t="40f"):
        inn = dict(inn, t=t)
        pl = self.compile([{"id": "s", "dur": "120f", "layers": [
            dict(self.BG), {"id": "big", "pos": [0, 0], "shape": {"type": "rect", "w": 700, "h": 360, "fill": fill}, "in": inn}]}])
        return self.warns(pl, "big pop s.big")

    def test_big_pop(self):
        w = self.pop("#6B7085", {"p": "fade", "dur": "3f"})
        self.assertTrue(w and w[0].startswith("big pop s.big f40:"), w)
        self.assertIn("no scale / slide", w[0])
        self.assertIn("8-12 f", w[0])
        slide = {"dur": "12f", "from": {"scale": 0.95, "dy": 40, "opacity": 0}, "fade": "4f"}
        self.assertFalse(self.pop("#6B7085", slide))                          # scale + slide: fine
        w = self.pop("#FFFFFF", slide)                                        # white on black: a contrast jump
        self.assertTrue(w and "contrast jump" in w[0], w)
        self.assertFalse(self.pop("#6B7085", {"p": "fade", "dur": "3f"}, t=0))   # on the cut frame: the cut is the change
        self.assertFalse(self.pop("#6B708510", {"p": "fade", "dur": "3f"}))      # a faint tint
        small = self.compile([{"id": "s", "dur": "120f", "layers": [dict(self.BG), {"id": "chip", "pos": [0, 0],
                               "shape": {"type": "rect", "w": 120, "h": 60, "fill": "#FFFFFF"}, "in": {"p": "fade", "t": "40f", "dur": "3f"}}]}])
        self.assertFalse(self.warns(small, "big pop"))                        # < 8 % of the frame


class HookCompatTests(unittest.TestCase):
    """plan.py check on every template, the demo chain and the v2 plan prints the proxy section without errors."""

    def test_templates_v2_and_chain(self):
        plans = sorted((SKILL / "examples" / "templates").glob("*.json")) + [SKILL / "examples" / "demo-chain.json"]
        if V2_PLAN.exists():
            plans.append(V2_PLAN)
        done = {}
        for path in plans:
            with self.subTest(plan=path.name):
                pl = P.Plan(str(path))
                _, rows = P.compile_plan(pl, render=False)
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    P.check(pl, rows)
                self.assertIn("== split proxy", buf.getvalue())
                self.assertFalse([i for i in pl.info if "split proxy skipped" in i], pl.info)
                self.assertTrue(isinstance(getattr(pl, "split", None), dict))
                done[path] = pl
        if V2_PLAN in done:
            pl = done[V2_PLAN]
            self.assertTrue([w for w in pl.warn if "glued hero s3.dash" in w])
            self.assertTrue([w for w in pl.warn if "dead end card s5" in w])
            self.assertTrue([w for w in pl.warn if "split proxy s5" in w])


if __name__ == "__main__":
    unittest.main()
