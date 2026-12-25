"""Tests for the Disney-12 principle checks (scripts/principles.py, P-*). Spec: v4 motion + structure, tests T22-T30.

Plans are compiled in check mode (no AstraCut, no rendering) and the checks read the compiled records, sampled per
frame through plan.chan_at / RigPoser.world."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

SKILL = Path(__file__).resolve().parents[1] / "skills" / "astracut-saas-motion"
sys.path.insert(0, str(SKILL / "scripts"))
import plan as P  # noqa: E402
import principles as PR  # noqa: E402

CARD = {"type": "card", "w": 200, "h": 120, "radius": 16, "fill": "#262a40"}
CHIP = {"type": "card", "w": 120, "h": 120, "radius": 60, "fill": "#7c5cff"}
V4 = "enter" in P.EASE


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def compile(self, shots, canvas=(1920, 1080, 60), **top):
        t = 0
        for s in shots:
            s.setdefault("start", f"{t}f")
            t = int(str(s["start"]).rstrip("f")) + int(str(s["dur"]).rstrip("f"))
        plan = {"project": "p.starcut.json", "canvas": list(canvas), "shots": shots, **top}
        path = os.path.join(self.tmp.name, "plan.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(plan, f)
        pl = P.Plan(path)
        quiet(P.compile_plan, pl, render=False)
        return pl

    def run_p(self, shots, **top):
        pl = self.compile(shots, **top)
        res = PR.run(pl)
        self.assertFalse([r for r in res if r[1] == "P-ERR"], [r for r in res if r[1] == "P-ERR"])
        return pl, res

    @staticmethod
    def hits(res, code, level=None, who=None):
        return [r for r in res if r[1] == code and (level is None or r[0] == level) and (who is None or who in r[3])]


# ---------------------------------------------------------------- sampling
class SamplingTests(Case):
    def test_chan_series_equals_chan_at(self):
        lst = [[0.0, 0.0, P.EASE["out-soft"]], [0.25, 100.0, None], [0.40, 100.0, P.EASE["inout"]], [0.9, -40.0, None]]
        ts = np.linspace(-0.1, 1.0, 67)
        got = PR.chan_series(lst, ts, 7.0)
        want = [P.chan_at(lst, float(t), 7.0) for t in ts]
        np.testing.assert_allclose(got, want, atol=1e-6)
        np.testing.assert_allclose(PR.chan_series([], ts, 3.0), 3.0)

    def test_check_hook_never_raises_and_emits(self):
        lay = [{"id": "t", "kind": "text", "text": "Hello", "size": 96, "pos": [0, 0],
                "in": {"p": "rise", "from": {"dy": 96}, "dur": "14f", "ease": "out-soft", "fade": "4f"}}]
        pl = self.compile([{"id": "s", "dur": "60f", "layers": lay}])
        res = quiet(PR.check_hook, pl, table=True)
        self.assertTrue(res)
        self.assertIs(pl.principles, res)
        self.assertTrue([w for w in pl.warn if "P-TELE" in w])

        class Broken:
            p = {"shots": [{"id": "x"}]}
            recs = None
            info, warn = [], []
        self.assertEqual(PR.check_hook(Broken()), [])          # no exception, at most an INFO line

    def test_dump_keys_and_spacing_chart(self):
        lay = [{"id": "c", "pos": [-400, 0], "ui": dict(CARD), "keys": [{"t": "10f", "dur": "24f", "to": {"dx": 600}}]}]
        pl = self.compile([{"id": "s", "dur": "60f", "layers": lay}])
        out = []
        PR.dump_keys(pl, "c", out=out.append)
        txt = "\n".join(map(str, out))
        self.assertIn("px/f", txt)
        self.assertGreater(len(out), 30)
        png = os.path.join(self.tmp.name, "sp.png")
        PR.spacing_chart(pl, "c", png)
        self.assertTrue(os.path.getsize(png) > 1000)


# ---------------------------------------------------------------- T22 telegraphing (slow in)
class TeleTests(Case):
    def test_t22_out_soft_entrance_telegraphs(self):
        lay = [{"id": "hero", "kind": "text", "text": "Every task.", "size": 96, "pos": [0, 0],
                "in": {"p": "rise", "from": {"dy": 96}, "dur": "14f", "ease": "out-soft", "fade": "4f"}}]
        _, res = self.run_p([{"id": "s", "dur": "60f", "layers": lay}])
        self.assertTrue(self.hits(res, "P-TELE"), res)
        self.assertTrue(self.hits(res, "P-TELE", "FAIL") or self.hits(res, "P-TELE", "WARN"))

    @unittest.skipUnless(V4, "plan.py without the v4 curves")
    def test_t22_enter_at_the_ghost_floor_is_silent(self):
        lay = [{"id": "hero", "kind": "text", "text": "Every task.", "size": 96, "pos": [0, 0],
                "in": {"p": "rise", "from": {"dy": 96}, "dur": "19f", "ease": "enter"}}]
        _, res = self.run_p([{"id": "s", "dur": "60f", "layers": lay}])
        self.assertFalse(self.hits(res, "P-TELE"), self.hits(res, "P-TELE"))


# ---------------------------------------------------------------- T23 exaggeration
class ExagTests(Case):
    def test_t23_invisible_overshoot_warns(self):
        lay = [{"id": "chip", "pos": [0, 0], "ui": dict(CHIP), "w": 120,
                "in": {"p": "pop", "from": {"scale": 0.6}, "dur": "10f", "ease": "overshoot-soft"}}]
        _, res = self.run_p([{"id": "s", "dur": "90f", "layers": lay}])
        self.assertTrue(self.hits(res, "P-EXAG", "WARN", "invisible"), res)

    @unittest.skipUnless(V4, "plan.py without the v4 curves")
    def test_t23_spring_012_is_silent_and_025_fails(self):
        lay = [{"id": "chip", "pos": [0, 0], "ui": dict(CHIP), "w": 120,
                "in": {"p": "pop", "from": {"scale": 0.6}, "spring": {"over": 0.12, "zeta": 0.45}}}]
        _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay}])
        self.assertFalse(self.hits(res, "P-EXAG"), self.hits(res, "P-EXAG"))
        lay[0]["in"]["spring"] = {"over": 0.25, "zeta": 0.45}
        _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay}])
        self.assertTrue(self.hits(res, "P-EXAG", "FAIL"), res)


# ---------------------------------------------------------------- T24 anticipation
class AnticTests(Case):
    def shot(self, antic):
        k = {"t": "20f", "dur": "24f", "to": {"dx": 300}}
        if antic:
            k["antic"] = {"amount": 0.15}
        lay = [{"id": "card", "pos": [-300, 0], "ui": dict(CARD), "keys": [k]}]
        return [{"id": "s", "dur": "90f", "layers": lay}]

    def test_t24_hero_move_without_antic_warns(self):
        _, res = self.run_p(self.shot(False))
        self.assertTrue(self.hits(res, "P-ANTIC", "WARN"), res)

    @unittest.skipUnless(V4, "plan.py without the v4 macros")
    def test_t24_antic_macro_silences(self):
        _, res = self.run_p(self.shot(True))
        self.assertFalse(self.hits(res, "P-ANTIC", "WARN"), self.hits(res, "P-ANTIC"))


# ---------------------------------------------------------------- T25 arcs
class ArcTests(Case):
    def test_t25_straight_diagonal_and_long_rail_warn(self):
        # v3: no arc macro, so both paths are straight lines
        lay = [{"id": "dia", "pos": [-300, -200], "ui": dict(CARD), "keys": [{"t": "10f", "dur": "30f", "to": {"dx": 160, "dy": 160},
                                                                               "ease": "out-std"}]},
               {"id": "rail", "pos": [-500, 250], "ui": dict(CARD), "keys": [{"t": "10f", "dur": "40f", "to": {"dx": 800},
                                                                               "ease": "out-std"}]}]
        _, res = self.run_p([{"id": "s", "dur": "90f", "layers": lay}], motion_version=3)
        self.assertTrue(self.hits(res, "P-ARC", "WARN", "dia"), res)
        self.assertTrue(self.hits(res, "P-ARC", "WARN", "rail"), res)

    def test_t25_opt_out_and_arc_are_silent(self):
        lay = [{"id": "rail", "pos": [-500, 250], "ui": dict(CARD), "keys": [{"t": "10f", "dur": "40f", "to": {"dx": 800},
                                                                               "ease": "out-std", "arc": 0}]}]
        _, res = self.run_p([{"id": "s", "dur": "90f", "layers": lay}], motion_version=3)
        self.assertFalse(self.hits(res, "P-ARC"), self.hits(res, "P-ARC"))
        if V4:
            lay[0]["keys"][0]["arc"] = 0.12
            _, res = self.run_p([{"id": "s", "dur": "90f", "layers": lay}])
            self.assertFalse(self.hits(res, "P-ARC"), self.hits(res, "P-ARC"))


# ---------------------------------------------------------------- T26 slow in / slow out
class SlowTests(Case):
    def test_t26_long_linear_and_mushy_inout_warn(self):
        lay = [{"id": "fill", "pos": [0, -200], "ui": dict(CARD), "keys": [{"t": 0, "dur": "65f", "to": {"dx": 200}, "ease": "linear"}]},
               {"id": "mark", "pos": [-400, 200], "ui": dict(CARD), "keys": [{"t": 0, "dur": "40f", "to": {"dx": 800}, "ease": "inout-soft",
                                                                              "arc": 0}]}]
        _, res = self.run_p([{"id": "s", "dur": "90f", "layers": lay}], motion_version=3)
        self.assertTrue(self.hits(res, "P-SLOW", "WARN", "fill"), res)
        self.assertTrue(self.hits(res, "P-SLOW", "WARN", "mark"), res)

    def test_t26_mech_spin_is_exempt(self):
        lay = [{"id": "wheel", "pos": [0, 0], "ui": dict(CHIP), "w": 120, "mech": True,
                "keys": [{"t": 0, "dur": "60f", "to": {"rot": 360}, "ease": "linear"}]}]
        _, res = self.run_p([{"id": "s", "dur": "90f", "layers": lay}], motion_version=3)
        self.assertFalse(self.hits(res, "P-SLOW"), self.hits(res, "P-SLOW"))
        if V4:
            lay = [{"id": "wheel", "pos": [0, 0], "ui": dict(CHIP), "w": 120,
                    "keys": [{"t": 0, "spin": {"dur": "60f", "deg_per_s": 240, "ramp": "12f"}}]}]
            _, res = self.run_p([{"id": "s", "dur": "90f", "layers": lay}])
            self.assertFalse(self.hits(res, "P-SLOW"), self.hits(res, "P-SLOW"))
            self.assertFalse(self.hits(res, "P-TIME", "FAIL"), self.hits(res, "P-TIME"))


# ---------------------------------------------------------------- T27 timing
class TimeTests(Case):
    def test_t27_wheel_540_in_3f_fails(self):
        lay = [{"id": "wh0", "pos": [0, 0], "ui": dict(CHIP), "w": 120,
                "keys": [{"t": "10f", "dur": "3f", "to": {"rot": 540}, "ease": "linear"}]}]
        _, res = self.run_p([{"id": "s", "dur": "60f", "layers": lay}], motion_version=3)
        self.assertTrue(self.hits(res, "P-TIME", "FAIL", "wh0"), res)

    def test_t27_negative_duration_fails(self):
        lay = [{"id": "wh1", "pos": [0, 0], "ui": dict(CHIP), "w": 120,
                "keys": [{"t": "10f", "dur": "-1f", "to": {"rot": 90}, "ease": "linear"}]}]
        try:
            _, res = self.run_p([{"id": "s", "dur": "60f", "layers": lay}], motion_version=3)
        except ValueError:
            return                                          # the compiler refuses it outright: also fine
        self.assertTrue(self.hits(res, "P-TIME", "FAIL", "wh1"), res)

    def test_t27_even_stagger_and_spearman_warn(self):
        lay = [{"id": f"c{i}", "pos": [-880 + 160 * i, 0], "ui": dict(CHIP), "w": 120, "in": {"p": "rise", "dur": "12f"}}
               for i in range(12)]
        st = [{"ids": [L["id"] for L in lay], "t": "4f", "step": "2f", "shape": "even"}]
        _, res = self.run_p([{"id": "s", "dur": "90f", "layers": lay, "stagger": st}], motion_version=3)
        self.assertTrue(self.hits(res, "P-TIME", "WARN", "CV"), res)
        # Spearman: the far movers are short and the near movers long
        lay = [{"id": f"m{i}", "pos": [-600 + 200 * i, 0], "ui": dict(CARD),
                "in": {"p": "rise", "t": f"{8 * i}f", "from": {"dy": 30 + 80 * i}, "dur": f"{30 - 4 * i}f", "ease": "out"}}
               for i in range(6)]
        _, res = self.run_p([{"id": "s", "dur": "90f", "layers": lay}], motion_version=3)
        self.assertTrue(self.hits(res, "P-TIME", "WARN", "Spearman"), res)


# ---------------------------------------------------------------- T28 follow-through
class FollowTests(Case):
    def test_t28_five_unrigged_equal_moves_warn(self):
        lay = [{"id": f"r{i}", "pos": [-400 + 200 * i, 0], "ui": dict(CHIP), "w": 120,
                "keys": [{"t": "20f", "dur": "20f", "to": {"dy": -120}}]} for i in range(5)]
        _, res = self.run_p([{"id": "s", "dur": "90f", "layers": lay}])
        self.assertTrue(self.hits(res, "P-FOLLOW", "WARN"), res)

    @unittest.skipUnless(V4, "plan.py without rig follow")
    def test_t28_rig_with_follow_is_silent(self):
        lay = [{"id": f"r{i}", "rig": "row", "pos": [-400 + 200 * i, 0], "ui": dict(CHIP), "w": 120} for i in range(5)]
        rigs = {"row": {"label": "칩 줄", "pos": [0, 0], "keys": [{"t": "20f", "to": {"dy": -120}}], "follow": {"lag": "2f", "step": "1f"}}}
        _, res = self.run_p([{"id": "s", "dur": "90f", "layers": lay, "rigs": rigs}])
        self.assertFalse(self.hits(res, "P-FOLLOW", "WARN"), self.hits(res, "P-FOLLOW"))
        pl = self.compile([{"id": "s", "dur": "90f", "layers": lay, "rigs": rigs}])
        png = os.path.join(self.tmp.name, "row.png")
        PR.spacing_chart(pl, "칩 줄", png)                    # a component by its label
        self.assertTrue(os.path.getsize(png) > 1000)


# ---------------------------------------------------------------- T29 appeal, structure
class AppealStructTests(Case):
    def test_t29_parity_alternation_warns(self):
        lay = [{"id": f"n{i}", "pos": [-600 + 150 * i, 0], "ui": dict(CHIP), "w": 120,
                "in": {"p": "pop", "t": f"{5 * i}f", "dur": "9f" if i % 2 else "12f",
                       "ease": "overshoot-soft" if i % 2 else "out"}} for i in range(8)]
        _, res = self.run_p([{"id": "s", "dur": "90f", "layers": lay}], motion_version=3)
        self.assertTrue(self.hits(res, "P-APPEAL", "WARN"), res)

    def test_t29_twenty_layers_without_a_rig_warn(self):
        lay = [{"id": f"p{i}", "pos": [-800 + 80 * i, (i % 4) * 100 - 150], "ui": dict(CHIP), "w": 60,
                "in": {"p": "fade", "t": f"{3 * i}f"}} for i in range(20)]
        _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay}])
        self.assertTrue(self.hits(res, "P-STRUCT", "WARN"), res)


# ---------------------------------------------------------------- review fixes: v4 defaults stay silent
@unittest.skipUnless(V4, "plan.py without the v4 curves")
class V4DefaultsSilentTests(Case):
    def test_tele_default_entrances_sweep(self):
        """P-TELE reads the progress where the opacity crosses 0.3 (between frames): the v4 default entrance (`enter`
        + linear fade) is silent for rise / drop / left / right at every dur 7..40 f and at auto dur. (6 f with the
        4 f minimum fade is a real flash.)"""
        for p in ("rise", "drop", "left", "right"):
            for d in range(7, 41):
                lay = [{"id": "x", "pos": [0, 0], "ui": dict(CARD, w=520, h=320), "in": {"p": p, "dur": f"{d}f"}}]
                _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay}])
                self.assertFalse(self.hits(res, "P-TELE"), (p, d, self.hits(res, "P-TELE")))
            for w in (120, 520, 1500):
                lay = [{"id": "x", "pos": [0, 0], "ui": dict(CARD, w=w, h=200), "in": {"p": p}}]
                _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay}])
                self.assertFalse(self.hits(res, "P-TELE"), (p, w, self.hits(res, "P-TELE")))
            lay = [{"id": "t", "kind": "text", "text": "Every task, handled.", "size": 96, "pos": [0, 0], "in": {"p": p}}]
            _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay}])
            self.assertFalse(self.hits(res, "P-TELE"), (p, "text", self.hits(res, "P-TELE")))

    def test_exag_wide_default_pop_is_silent(self):
        """Layers wider than 0.35 W default to class panel (no overshoot); a 4 % card spring is not over 4 %."""
        for w in (700, 1200):
            for p in ("pop", "grow"):
                lay = [{"id": "c", "pos": [0, 0], "ui": dict(CARD, w=w, h=200), "in": {"p": p}}]
                pl, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay}])
                self.assertFalse(self.hits(res, "P-EXAG"), (w, p, self.hits(res, "P-EXAG")))
        lay = [{"id": "c", "class": "card", "pos": [0, 0], "ui": dict(CARD, w=900, h=200), "in": {"p": "pop"}}]
        _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay}])
        self.assertFalse(self.hits(res, "P-EXAG"), self.hits(res, "P-EXAG"))

    def test_time_auto_siblings_are_silent(self):
        """Auto durations rank in whole frames; siblings all on the auto law are not judged by Spearman."""
        lay = [{"id": f"c{i}", "pos": [-700 + 330 * i, 0], "ui": dict(CHIP, w=w, h=w), "in": {"p": "pop", "t": f"{[0, 5, 13, 17, 26][i]}f"}}
               for i, w in enumerate([100, 110, 120, 130, 140])]
        _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay}])
        self.assertFalse(self.hits(res, "P-TIME", "WARN", "Spearman"), self.hits(res, "P-TIME"))

    def test_arc_exits_and_invisible_moves_are_silent(self):
        """Exits are straight by default (arc 0 = opt out); a move at opacity 0 is not judged."""
        for extra in ({}, {"arc": 0}):
            for to in ({"dx": 300, "dy": 300}, {"dx": 400}):
                lay = [{"id": "c", "pos": [-300, -200], "ui": dict(CARD), "out": dict({"p": "fade", "t": "60f", "to": to}, **extra)}]
                _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay}])
                self.assertFalse(self.hits(res, "P-ARC"), (to, extra, self.hits(res, "P-ARC")))
        lay = [{"id": "c", "pos": [-300, -200], "ui": dict(CARD),
                "keys": [{"t": "10f", "dur": "8f", "to": {"opacity": 0}, "ease": "linear"},
                         {"t": "40f", "dur": "30f", "to": {"dx": 300, "dy": 300}, "ease": "out-std"}]}]
        _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay}], motion_version=3)
        self.assertFalse(self.hits(res, "P-ARC"), self.hits(res, "P-ARC"))

    def test_squash_text_at_the_documented_max_is_silent(self):
        lay = [{"id": "t", "kind": "text", "text": "Hi", "size": 96, "pos": [0, -200],
                "keys": [{"t": "10f", "to": {"dy": 100}, "squash": {"amount": 0.03}}]}]
        _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay}])
        self.assertFalse(self.hits(res, "P-SQUASH", "WARN"), self.hits(res, "P-SQUASH"))

    def test_text_pops_get_no_squash_advice(self):
        lay = [{"id": f"t{i}", "kind": "text", "text": "Word" + "x" * i, "size": 64, "pos": [-700 + 330 * i, 0],
                "in": {"p": "pop", "t": f"{7 * i}f"}} for i in range(5)]
        _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay}])
        self.assertFalse(self.hits(res, "P-SQUASH"), self.hits(res, "P-SQUASH"))


class HeroReviewTests(Case):
    @unittest.skipUnless(V4, "plan.py without rig in")
    def test_component_entrances_are_staged(self):
        """A component rig with `in` is a hero onset: two rigs entering on one frame -> P-STAGE."""
        lay = [{"id": "a1", "rig": "A", "pos": [-400, -60], "ui": dict(CARD, w=500, h=300)},
               {"id": "b1", "rig": "B", "pos": [400, -60], "ui": dict(CARD, w=500, h=300)}]
        rigs = {"A": {"pos": [-400, 0], "in": {"t": "10f", "p": "rise"}}, "B": {"pos": [400, 0], "in": {"t": "10f", "p": "rise"}}}
        _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay, "rigs": rigs}])
        self.assertTrue(self.hits(res, "P-STAGE", "WARN"), res)
        rigs["B"]["in"]["t"] = "40f"
        _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay, "rigs": rigs}])
        self.assertFalse(self.hits(res, "P-STAGE"), self.hits(res, "P-STAGE"))

    def test_ambient_drift_is_not_a_hero(self):
        """A slow linear background drift (1 px/f, z -1.2) asks for no wind-up and stages nothing."""
        lay = [{"id": "ribbon", "pos": [0, 300], "z": -1.2, "ui": dict(CARD, w=1600, h=300),
                "keys": [{"t": 0, "dur": "150f", "to": {"dx": -150}, "ease": "linear"}]}]
        _, res = self.run_p([{"id": "s", "dur": "160f", "layers": lay}])
        self.assertFalse(self.hits(res, "P-ANTIC"), self.hits(res, "P-ANTIC"))
        self.assertFalse(self.hits(res, "P-STAGE"), self.hits(res, "P-STAGE"))

    def test_anticipation_gap_is_two_frames(self):
        """A reverse move counts as the wind-up only when it ends <= 2 f before the main move."""
        for gap, warn in ((2, False), (3, True)):
            lay = [{"id": "c", "pos": [-300, 0], "ui": dict(CARD),
                    "keys": [{"t": "10f", "dur": "6f", "to": {"dx": -12}, "ease": "inout"},
                             {"t": f"{16 + gap}f", "dur": "24f", "to": {"dx": 400}, "arc": 0}]}]
            _, res = self.run_p([{"id": "s", "dur": "120f", "layers": lay}])
            self.assertEqual(bool(self.hits(res, "P-ANTIC", "WARN")), warn, (gap, res))


# ---------------------------------------------------------------- T30 lethal-like fixture
class LethalLikeTests(Case):
    """S2 + S4 of the lethal v1 plan, trimmed: a module rack with a truck and spinning wheels (S2) and a row of
    alpha cards with node pings (S4), all on v1 curves (out-soft entrances, overshoot-soft pops, a 540 deg/3f wheel)."""

    def fixture(self):
        def card(i):
            return {"id": f"card{i}", "pos": [-600 + 400 * i, 0], "ui": dict(CARD, w=340, h=420),
                    "in": {"p": "rise", "t": f"{6 * i}f", "from": {"dy": 60}, "dur": "14f", "ease": "out-soft", "fade": "4f"}}

        def node(i):
            return {"id": f"node{i}", "pos": [-600 + 400 * (i % 3), -260 + 60 * (i // 3)], "ui": dict(CHIP, w=40, h=40), "w": 40,
                    "in": {"p": "pop", "t": f"{20 + 3 * i}f", "from": {"scale": 0.6}, "dur": "9f" if i % 2 else "12f",
                           "ease": "overshoot-soft"}}
        s2 = [{"id": "rack", "pos": [0, 120], "ui": dict(CARD, w=1500, h=360), "in": {"p": "rise", "dur": "14f", "ease": "out-soft"}},
              {"id": "bay0", "pos": [-480, 120], "ui": dict(CARD, w=420, h=300), "in": {"p": "pop", "t": "6f", "dur": "10f",
                                                                                      "ease": "overshoot-soft"}},
              {"id": "truck", "pos": [-500, 200], "ui": dict(CARD, w=300, h=140),
               "keys": [{"t": "30f", "dur": "40f", "to": {"dx": 800}, "ease": "inout-soft"}]},
              {"id": "wh0", "pos": [-560, 270], "ui": dict(CHIP, w=60, h=60), "w": 60,
               "keys": [{"t": "30f", "dur": "3f", "to": {"rot": 540}, "ease": "linear"}]},
              {"id": "fill", "pos": [300, -300], "ui": dict(CARD, w=600, h=24),
               "keys": [{"t": "10f", "dur": "65f", "to": {"dx": 300}, "ease": "linear"}]}]
        s2 += [{"id": f"slot{i}", "pos": [-640 + 90 * i, -60], "ui": dict(CHIP, w=70, h=70), "w": 70,
                "in": {"p": "pop", "t": f"{12 + 2 * i}f", "from": {"scale": 0.6}, "dur": "8f", "ease": "overshoot-soft"}}
               for i in range(8)]
        s4 = [card(i) for i in range(4)] + [node(i) for i in range(9)]
        s4[0]["keys"] = [{"t": "60f", "dur": "20f", "to": {"dx": 420}, "ease": "out"}]     # the alpha card slides over
        return [{"id": "s2", "dur": "120f", "layers": s2}, {"id": "s4", "dur": "120f", "layers": s4}]

    def test_t30_lethal_like(self):
        pl, res = self.run_p(self.fixture())
        self.assertGreaterEqual(len(self.hits(res, "P-EXAG")), 10, res)
        for sid in ("s2", "s4"):
            self.assertGreaterEqual(len([r for r in self.hits(res, "P-ANTIC") if r[2] == sid]), 1, (sid, res))
        self.assertTrue(self.hits(res, "P-TIME", "FAIL", "wh0"))
        self.assertTrue(self.hits(res, "P-SLOW", None, "fill"))
        self.assertTrue(self.hits(res, "P-TELE"))
        lines = PR.table_lines(pl, res)
        self.assertTrue(any(ln.strip().startswith("s2") for ln in lines))


if __name__ == "__main__":
    unittest.main()
