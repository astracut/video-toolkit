"""Integration of motion v4: plan.py check wiring (principles P-*, palette, CLI flags), one stagger law for plan.py and
layerfx, v4 grow fades, principles move grouping on real template patterns.

Everything compiles in check mode (render=False): no AstraCut, no export. The --spacing chart is a PIL diagnostic
drawn from sampled numbers, written to a temp folder."""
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
import layerfx  # noqa: E402
import principles as PR  # noqa: E402

CARD = {"type": "card", "w": 200, "h": 120, "radius": 16, "fill": "#262a40"}


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, shots, name="plan.json", **top):
        plan = {"project": "p.starcut.json", "canvas": [1920, 1080, 60], "shots": shots, **top}
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(plan, f)
        return path

    def check(self, path, argv_extra=()):
        """plan.py check through main(); returns (exit code, stdout)."""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = P.main(["plan.py", "check", path, *argv_extra])
        return rc, buf.getvalue()

    def compiled(self, path):
        pl = P.Plan(path)
        _, rows = quiet(P.compile_plan, pl, render=False)
        quiet(P.check, pl, rows)
        return pl


def tele_shot():
    """An out-soft 14 f hero text rise with a 4 f fade (the T22 pattern): P-TELE fires."""
    return [{"id": "s", "start": 0, "dur": "60f", "layers": [
        {"id": "bg", "screen": True, "ui": {"type": "bg", "preset": "dark"}},
        {"id": "t", "kind": "text", "text": "Hello", "size": 96, "pos": [0, 0], "color": "#F2F2F2",
         "in": {"p": "rise", "from": {"dy": 96}, "dur": "14f", "ease": "out-soft", "fade": "4f"}},
        {"id": "c", "pos": [-400, 200], "ui": dict(CARD), "keys": [{"t": "10f", "dur": "24f", "to": {"dx": 600}}]}]}]


class CheckWiringTests(Case):
    def test_check_runs_principles_and_prints_the_table(self):
        path = self.write(tele_shot())
        pl = self.compiled(path)
        self.assertTrue(isinstance(getattr(pl, "principles", None), list))
        self.assertTrue([w for w in pl.warn if w.startswith("P-TELE")], pl.warn)
        rc, out = self.check(path)
        self.assertEqual(rc, 0)
        self.assertNotIn("== principles", out)                  # the table only with --principles
        self.assertIn("WARN P-TELE", out)
        rc, out = self.check(path, ["--principles"])
        self.assertIn("== principles", out)
        self.assertIn("P-TELE".replace("P-", ""), out)

    def test_strict_exits_1_on_a_principle_fail(self):
        lay = [{"id": "w", "pos": [0, 0], "ui": dict(CARD), "keys": [{"t": "10f", "dur": "3f", "to": {"rot": 540}}]}]
        path = self.write([{"id": "s", "start": 0, "dur": "60f", "layers": lay}])
        rc, out = self.check(path, ["--strict"])
        self.assertIn("FAIL P-TIME", out)
        self.assertEqual(rc, 1)

    def test_dump_keys_and_spacing_flags(self):
        path = self.write(tele_shot())
        rc, out = self.check(path, ["--dump-keys", "s.c"])
        self.assertEqual(rc, 0)
        self.assertIn("== dump s.c", out)
        self.assertIn("px/f", out)
        png = os.path.join(self.tmp.name, "sp.png")
        rc, out = self.check(path, ["--spacing", "c", png])
        self.assertEqual(rc, 0)
        self.assertIn("spacing chart ->", out)
        self.assertGreater(os.path.getsize(png), 1000)

    def test_rec_and_rig_info_interface(self):
        """principles reads rec.component / label / mech / macros and plan.rig_info[...]["macros", "members", "label"]."""
        shots = [{"id": "s", "start": 0, "dur": "120f", "label": "Card",
                  "rigs": {"card": {"label": "카드", "pos": [0, 0], "in": {"p": "rise", "spring": "auto"},
                                    "follow": {"lag": "2f"}, "keys": [{"t": "60f", "by": {"dx": 240}, "antic": 0.15}]}},
                  "layers": [{"id": "bg", "screen": True, "ui": {"type": "bg", "preset": "dark"}},
                             {"id": "a", "rig": "card", "pos": [0, 0], "ui": dict(CARD)},
                             {"id": "b", "rig": "card", "pos": [0, 140], "ui": dict(CARD), "spin": {"t": "20f", "dur": "30f"}}]}]
        pl = self.compiled(self.write(shots))
        a = next(r for r in pl.recs if r.lid == "s.a")
        b = next(r for r in pl.recs if r.lid == "s.b")
        self.assertEqual(a.component, "s/card")
        self.assertEqual(PR.component_of(pl, a), "s/card")
        self.assertTrue(b.mech)
        self.assertIn("spin", [m["kind"] for m in PR.macros_of(b, pl)])
        info = pl.rig_info["s/card"]
        self.assertEqual(info["label"], "카드")
        self.assertTrue({"s.a", "s.b"} <= set(info["members"]) or {"a", "b"} <= set(info["members"]), info["members"])
        kinds = {m["kind"] for m in PR.rig_macros(pl, "s/card")}
        self.assertTrue({"spring", "antic"} <= kinds, kinds)
        self.assertEqual(PR._find_rig(pl, "카드"), "s/card")
        self.assertFalse([i for i in pl.info if "principles skipped" in i or "P-ERR" in i], pl.info)


class PaletteHookTests(Case):
    def palette(self):
        pal = {"source": "test refs", "mood": "dark warm", "base": {"shadow": "#1C1915", "bone": "#CAAC94"},
               "accents": {"hud_orange": "#D48862"}}
        p = os.path.join(self.tmp.name, "ref.palette.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(pal, f)
        return "ref.palette.json"

    def shots(self, fill):
        return [{"id": "s", "start": 0, "dur": "60f", "layers": [
            {"id": "bg", "screen": True, "ui": {"type": "bg", "preset": "dark", "fill": "#1C1915"}},
            {"id": "c", "pos": [0, 0], "ui": dict(CARD, fill=fill), "in": {"p": "rise"}}]}]

    def test_off_palette_colour_warns_and_the_key_is_not_a_generator_palette(self):
        path = self.write(self.shots("#7C5CFF"), palette=self.palette())
        pl = self.compiled(path)
        pw = [w for w in pl.warn if w.startswith("palette:")]
        self.assertTrue([w for w in pw if "#7C5CFF" in w], pw)
        self.assertFalse([w for w in pw if "generator palette" in w], pw)     # "palette": path is the reference
        self.assertTrue([i for i in pl.info if i.startswith("palette:") and "ref.palette.json" in i], pl.info)
        self.assertFalse([w for w in pl.warn if w.startswith("FAIL palette")])   # WARN only, --strict ignores it

    def test_on_palette_plan_is_quiet_and_no_key_does_nothing(self):
        pl = self.compiled(self.write(self.shots("#D48862"), palette=self.palette()))
        self.assertFalse([w for w in pl.warn if w.startswith("palette:")], pl.warn)
        pl = self.compiled(self.write(self.shots("#7C5CFF"), name="plain.json"))
        self.assertFalse([w for w in pl.warn if w.startswith("palette:")])
        self.assertFalse([i for i in pl.info if i.startswith("palette")])

    def test_missing_palette_file_warns(self):
        pl = self.compiled(self.write(self.shots("#D48862"), palette="nope.json"))
        self.assertTrue([w for w in pl.warn if w.startswith("palette: nope.json not found")], pl.warn)


class StaggerLawTests(unittest.TestCase):
    class Pl:
        F = 60

        @staticmethod
        def t(v):
            return int(v[:-1]) / 60 if isinstance(v, str) else float(v)

    def test_plan_and_layerfx_share_one_jitter(self):
        """plan.stagger_offsets uses layerfx.shape_steps: CV >= 0.2 and no 1 f gap even at a 2 f step."""
        for step in ("2f", "3f", "4f", "7f"):
            for n in (4, 6, 9, 12):
                for sid in ("a.row", "b.words", "x"):
                    off = P.stagger_offsets(self.Pl, step, n, "jitter", sid)
                    gaps = np.diff(np.round(np.array(off) * 60))
                    self.assertEqual(list(gaps), list(layerfx.shape_steps(int(step[:-1]), n, "jitter", sid)))
                    self.assertNotIn(1, list(gaps))
                    self.assertGreaterEqual(float(np.std(gaps) / np.mean(gaps)), 0.2 - 1e-9, (step, n, sid, gaps))

    def test_split_words_and_stagger_helper_use_the_whole_row(self):
        """Each unit's offset comes from the whole row (jitter is tuned over all gaps), so the starts are the row's
        cumulative gaps and strictly increase."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        ids = [f"r{i}" for i in range(6)]
        lay = [{"id": "bg", "screen": True, "ui": {"type": "bg", "preset": "dark"}}]
        lay += [{"id": i, "pos": [0, -250 + 100 * k], "ui": dict(CARD), "in": {"p": "rise"}} for k, i in enumerate(ids)]
        lay += [{"id": "h", "kind": "text", "text": "one two three four five six", "size": 60, "pos": [0, 400],
                 "split": "words", "step": "2f", "in": {"p": "rise"}}]
        plan = {"project": "p.starcut.json", "canvas": [1920, 1080, 60],
                "shots": [{"id": "s", "start": 0, "dur": "90f", "layers": lay,
                           "stagger": [{"ids": ids, "t": "4f", "step": "2f"}]}]}
        path = os.path.join(tmp.name, "plan.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(plan, f)
        pl = P.Plan(path)
        quiet(P.compile_plan, pl, render=False)
        starts = {r.lid: min(s[0] for s in r.segs if s[5] == "in") for r in pl.recs if any(s[5] == "in" for s in r.segs)}
        row = [round(starts[f"s.{i}"] * 60) for i in ids]
        want = [4 + int(v) for v in np.cumsum([0] + layerfx.shape_steps(2, 6, "jitter", ",".join(ids)))]
        self.assertEqual(row, want)
        words = sorted((k for k in starts if k.startswith("s.h.")), key=lambda k: int(k.rsplit(".", 1)[1]))
        wf = [round(starts[k] * 60) for k in words]
        self.assertEqual(len(wf), 6)
        self.assertTrue(all(b > a for a, b in zip(wf, wf[1:])), wf)
        self.assertEqual(list(np.diff(wf)), list(layerfx.shape_steps(2, 6, "jitter", "h")))


class GrowFadeTests(unittest.TestCase):
    def segs(self, mv):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        plan = {"project": "p.starcut.json", "canvas": [1920, 1080, 60], "motion_version": mv,
                "shots": [{"id": "s", "start": 0, "dur": "60f", "layers": [
                    {"id": "bar", "pos": [0, 0], "shape": {"type": "rect", "w": 80, "h": 300, "fill": "#FFFFFF"},
                     "grow": {"t": "4f", "from": 0.15, "dur": "20f", "ease": "out", "fade": "6f"}}]}]}
        path = os.path.join(tmp.name, "plan.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(plan, f)
        pl = P.Plan(path)
        quiet(P.compile_plan, pl, render=False)
        r = next(r for r in pl.recs if r.lid == "s.bar")
        return [s for s in r.segs if s[5] == "grow-fade"]

    def test_v4_grow_fade_is_linear_v3_keeps_the_grow_curve(self):
        self.assertIsNone(self.segs(4)[0][4])
        self.assertEqual(list(self.segs(3)[0][4]), list(P.EASE["out"]))


class PrincipleGroupingTests(unittest.TestCase):
    """Patterns the shipped templates hit: a pop spring cut by its "out", a grow held at its "from", a baked cursor."""

    def compile(self, layers, dur="120f"):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        plan = {"project": "p.starcut.json", "canvas": [1920, 1080, 60],
                "shots": [{"id": "s", "start": 0, "dur": dur, "layers": layers}]}
        path = os.path.join(tmp.name, "plan.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(plan, f)
        pl = P.Plan(path)
        quiet(P.compile_plan, pl, render=False)
        return pl, PR.run(pl)

    def test_spring_tail_cut_by_out_is_not_one_move(self):
        lay = [{"id": "dot", "pos": [0, 0], "from": "10f", "until": "62f", "shape": {"type": "rect", "w": 190, "h": 116, "r": 58,
                                                                                  "fill": "#EEEEF3"},
                "in": {"p": "pop", "t": "10f", "dur": "14f"}, "out": {"p": "shrink", "t": "56f", "dur": "6f"}}]
        pl, res = self.compile(lay)
        self.assertFalse([r for r in res if r[1] == "P-EXAG" and r[0] == "FAIL"], res)
        r = pl.recs[0]
        tags = [m["tag"] for m in PR.moves_of(pl, r, PR.Samples(pl, r))]
        self.assertEqual(tags[0], "in")
        self.assertIn("out", tags)

    def test_grow_from_a_sliver_is_not_a_squash(self):
        lay = [{"id": "body", "pos": [0, 0], "shape": {"type": "rect", "w": 1000, "h": 170, "fill": "#6D4DFF"},
                "grow": {"t": "40f", "from": 0.04, "dur": "40f", "ease": "linear", "anchor": "left", "h": 1000}}]
        pl, res = self.compile(lay)
        self.assertFalse([r for r in res if r[1] == "P-SQUASH" and r[0] == "FAIL"], res)


class TemplateTests(unittest.TestCase):
    def test_templates_compile_v4_with_0_fail_and_principles(self):
        files = [SKILL / "examples" / "demo-chain.json"] + sorted((SKILL / "examples" / "templates").glob("*.json"))
        for f in files:
            with self.subTest(example=f.name):
                pl = P.Plan(str(f), out_dir=tempfile.gettempdir())
                _, rows = quiet(P.compile_plan, pl, render=False)
                quiet(P.check, pl, rows)
                self.assertTrue(pl.v4)
                self.assertIsInstance(getattr(pl, "principles", None), list)
                self.assertFalse([i for i in pl.info if "principles skipped" in i or "P-ERR" in i])
                self.assertEqual([w for w in pl.warn if w.startswith("FAIL ")], [])


if __name__ == "__main__":
    unittest.main()
