"""Tests for the v3 layer primitives (skills/astracut-saas-motion/scripts/layerfx.py, gap2 spec 4.6 items 1-4):
text split (words/chars/lines, order, step, jitter, phase2, collapse, range fallback, typewriter), v3 counters,
vector stroke draws (trim_keys / paint_keys), bar grow (stretch_y + position_y on the same key objects).
Fast tests compile in check mode (no AstraCut). The headless keytest (spec 4.9 test 11) runs only with
ASTRACUT_SLOW=1 (ASTRACUT_KT_DIR = parent folder for the render, default the system temp):
    ASTRACUT_SLOW=1 ASTRACUT_KT_DIR=/some/work/dir python -X utf8 -B -m unittest tests.test_saas_layerfx.KeytestRender"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

SKILL = Path(__file__).resolve().parents[1] / "skills" / "astracut-saas-motion"
sys.path.insert(0, str(SKILL / "scripts"))
import plan as P  # noqa: E402
import layerfx as X  # noqa: E402

BG = {"id": "bg", "bg": True, "rig": "none", "scale": 1.05, "ui": {"type": "bg", "w": 960, "h": 540}}


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def compile(self, layers, dur="120f", canvas=(960, 540, 60), checks=False, shots=None, **top):
        shots = shots or [{"id": "a", "start": 0, "dur": dur, "layers": [dict(BG)] + layers}]
        plan = {"project": "p.starcut.json", "canvas": list(canvas), "shots": shots, **top}
        path = os.path.join(self.tmp.name, "plan.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(plan, f)
        pl = P.Plan(path)
        seen = []
        orig = P.layer_look

        def spy(plan, recs):       # layer_look gets every resolved layer (aux twins and echoes included)
            seen[:] = list(recs)
            return orig(plan, recs)
        P.layer_look = spy
        try:
            cmds, rows = P.compile_plan(pl, render=False)
        finally:
            P.layer_look = orig
        if checks:
            with contextlib.redirect_stdout(io.StringIO()):
                P.check(pl, rows)
        self.recs = {r.lid: r for r in seen}
        return pl, cmds

    @staticmethod
    def sets(cmds, suffix):
        out = {}
        for c in cmds:
            if "c" in c and c["c"][0] == "set" and c["c"][1].startswith("@ptr:") and c["c"][1].endswith("/" + suffix):
                out[c["c"][1][5:-len(suffix) - 1]] = json.loads(c["c"][2])
        return out

    def warns(self, pl, text):
        return [w for w in pl.warn if text in w]


def all_texts(cmds):
    """{bind: text} of the add-text commands."""
    return {c["bind"]: c["c"][1] for c in cmds if "c" in c and c["c"][0] == "add-text"}


def frame_of(t):
    return round(t * 60)


TITLE = {"id": "t", "kind": "text", "text": "Every task.", "font": "Inter", "bold": True, "size": 120, "spacing": -0.4,
         "color": "#FFFFFF", "pos": [0, 0]}


class SplitTests(Case):
    def test_chars_positions_match_the_whole_line(self):
        L = dict(TITLE, split="chars", collapse=False)
        pl, cmds = self.compile([L])
        texts = all_texts(cmds)
        units = sorted((b for b in texts if b.startswith("a.t.c")), key=lambda b: int(b.split(".c")[1]))
        self.assertEqual("".join(texts[b] for b in units), "Everytask.")      # spaces are not units
        whole = P.text_adv(L, L["text"])
        left = -whole / 2
        sidx = [k for k, ch in enumerate(L["text"]) if not ch.isspace()]     # unit i -> string index
        for b in units:                      # centre of char k = left + advance(prefix) + gap + advance(char)/2
            k = sidx[int(b.split(".c")[1])]
            r = self.recs[b]
            pre = L["text"][:k]
            gap = -0.4 * 120 / 20 if k else 0.0
            cx = left + (P.text_adv(L, pre) if pre else 0) + gap + P.text_adv(L, L["text"][k]) / 2
            self.assertAlmostEqual(r.rest["position_x"] * 480, cx, delta=0.01)

    def test_steps_order_jitter_and_no_one_frame_gaps(self):
        L = dict(TITLE, split="chars", order="random:3", step="2f", jitter=1, **{"in": {"t": "6f"}})
        pl, cmds = self.compile([L], motion_version=3)          # v3: even 2f step + jitter 1 (v4: test_v4_split_...)
        starts = sorted(frame_of(r.c0) for b, r in self.recs.items() if b.startswith("a.t.c") and not b.endswith("-p2"))
        self.assertEqual(starts[0], 6)
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertNotIn(1, gaps)
        self.assertTrue(all(g in (0, 2, 3) for g in gaps), gaps)
        order1 = sorted((r.c0, b) for b, r in self.recs.items() if b.startswith("a.t.c"))
        pl2, _ = self.compile([dict(L)], motion_version=3)
        order2 = sorted((r.c0, b) for b, r in self.recs.items() if b.startswith("a.t.c"))
        self.assertEqual(order1, order2)                                       # deterministic
        ranks = [int(b.split(".c")[1].split("-")[0]) for _, b in order1 if not b.endswith("-p2")]
        self.assertNotEqual(ranks, sorted(ranks))                              # not reading order

    def test_rtl_and_center_orders(self):
        pl, _ = self.compile([dict(TITLE, split="chars", order="rtl", collapse=False)])
        st = {int(b.split(".c")[1]): r.c0 for b, r in self.recs.items() if b.startswith("a.t.c")}
        self.assertLess(st[9], st[0])
        pl, _ = self.compile([dict(TITLE, text="ABCDE", split="chars", order="center", collapse=False)])
        st = {int(b.split(".c")[1]): r.c0 for b, r in self.recs.items() if b.startswith("a.t.c")}
        self.assertEqual(min(st, key=st.get), 2)
        pl, _ = self.compile([dict(TITLE, text="Plan.\nShip.\nRepeat.", split="lines", order="center", collapse=False)])
        st = {int(b.split(".l")[1]): r.c0 for b, r in self.recs.items() if b.startswith("a.t.l")}
        self.assertEqual(min(st, key=st.get), 1)                               # the middle line first

    def test_char_entrance_defaults(self):
        pl, cmds = self.compile([dict(TITLE, split="chars", collapse=False)], motion_version=3)
        kf = self.sets(cmds, "keyframes")["a.t.c0"]
        self.assertAlmostEqual(kf[0]["scale"], 0.7)
        self.assertEqual(kf[0]["opacity"], 0)
        dy = (kf[0]["position_y"] - kf[-1]["position_y"]) * 270
        self.assertAlmostEqual(dy, 0.35 * X.em_px(TITLE), delta=0.05)          # rise 0.35 em
        self.assertEqual(kf[0]["curve"], P.EASE["out-soft"])                    # v3 split default

    def test_v4_split_enter_and_jitter_steps(self):
        if "enter" not in P.EASE:
            self.skipTest("plan.py without the v4 curves")
        L = dict(TITLE, text="Shipping", split="chars", step="2f", collapse=False, **{"in": {"t": "6f"}})
        pl, cmds = self.compile([L])                                            # no motion_version: v4
        self.assertEqual(self.recs["a.t.c0"].L["in"]["ease"], "enter")
        curves = [c for r in self.recs.values() if r.id.startswith("t.c") for lst in r.chk.values() for (_, _, c) in lst if c]
        self.assertIn(P.EASE["enter"], curves)
        self.assertNotIn(P.EASE["out-soft"], curves)
        starts = sorted(frame_of(r.c0) for b, r in self.recs.items() if b.startswith("a.t.c") and not b.endswith("-p2"))
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertEqual(gaps, X.shape_steps(2, len(starts), "jitter", "a.t"))  # deterministic for the id
        self.assertNotIn(1, gaps)
        mu = sum(gaps) / len(gaps)
        self.assertGreaterEqual((sum((g - mu) ** 2 for g in gaps) / len(gaps)) ** 0.5 / mu, 0.2)   # P-TIME CV bar
        pl3, _ = self.compile([dict(L, shape="even")])                          # opt out: the even step
        st3 = sorted(frame_of(r.c0) for b, r in self.recs.items() if b.startswith("a.t.c") and not b.endswith("-p2"))
        self.assertEqual({b - a for a, b in zip(st3, st3[1:])}, {2})

    def test_shape_steps(self):
        for n in (4, 6, 9, 13):
            for b in (2, 3, 5, 8):
                g = X.shape_steps(b, n, "jitter", f"k{n}{b}")
                self.assertEqual(len(g), n - 1)
                self.assertNotIn(1, g)
                mu = sum(g) / len(g)
                self.assertGreaterEqual((sum((x - mu) ** 2 for x in g) / len(g)) ** 0.5 / mu, 0.2, (b, n, g))
                self.assertEqual(g, X.shape_steps(b, n, "jitter", f"k{n}{b}"))
        d = X.shape_steps(6, 7, "decel")
        self.assertTrue(all(a >= b for a, b in zip(d, d[1:])) and min(d) >= 2, d)
        self.assertEqual(X.shape_steps(6, 7, "accel"), d[::-1])
        self.assertEqual(X.shape_steps(4, 5, "even"), [4.0] * 4)

    def test_phase2_twin_cross_fades_after_the_lag(self):
        L = dict(TITLE, split="chars", phase2={"from": "#8A8A9A", "to": "ink", "dur": "16f", "lag": "6f"},
                 collapse=False, **{"in": {"t": "10f"}})
        pl, cmds = self.compile([L])
        texts = all_texts(cmds)
        self.assertIn("a.t.c0-p2", texts)
        col = self.sets(cmds, "color")
        self.assertEqual(col["a.t.c0"], [138, 138, 154, 255])
        self.assertEqual(col["a.t.c0-p2"], [255, 255, 255, 255])
        grey, ink = self.recs["a.t.c0"], self.recs["a.t.c0-p2"]
        self.assertTrue(ink.aux)
        self.assertEqual(frame_of(grey.c0), frame_of(ink.c0))                  # same clip start: same motion
        op = ink.chk["opacity"]
        self.assertEqual((frame_of(op[0][0]), op[0][1]), (16, 0))              # fades in from start + lag
        self.assertEqual((frame_of(op[-1][0]), op[-1][1]), (32, 1.0))
        self.assertEqual(frame_of(grey.c1), 32)                                # grey copy ends when ink is opaque
        for ch in ("position_y", "scale"):                                     # both copies move identically
            for f in range(10, 30):
                self.assertAlmostEqual(grey.val(ch, f / 60), ink.val(ch, f / 60), places=6)

    def test_phase2_grey_number_and_blur_px(self):
        L = dict(TITLE, split="words", phase2={"from": 0.5, "blur": [6, 0]})
        pl, cmds = self.compile([L], canvas=(1920, 1080, 60))
        vfx = self.sets(cmds, "vfx")
        blk = vfx["a.t.w0"]["in"][0]
        self.assertEqual(blk["source"]["Mod"]["feature"], "legacy-blur")
        self.assertAlmostEqual(blk["source"]["Mod"]["params"]["strength"], (6 - 0.5) / 24, places=3)
        self.assertAlmostEqual(blk["duration"], 18 / 60, places=4)
        c = self.sets(cmds, "color")["a.t.w0"]
        self.assertTrue(100 < c[0] < 160)                                      # 50 % between surface and ink

    def test_collapse_into_one_layer_with_the_original_id(self):
        L = dict(TITLE, split="chars", phase2={}, **{"in": {"t": "4f"}})
        pl, cmds = self.compile([L], checks=True)
        whole = self.recs["a.t"]
        ends = [r.c1 for b, r in self.recs.items() if b.startswith("a.t.c")]
        self.assertAlmostEqual(max(ends), whole.c0)                            # units end where the line starts
        self.assertAlmostEqual(whole.rest["position_x"], 0.0, places=6)
        self.assertIn("collapse", " ".join(pl.info))
        self.assertFalse(self.warns(pl, "outside the clip"))

    def test_group_keys_are_baked_onto_every_piece(self):
        L = dict(TITLE, split="chars", collapse=False, keys=[{"t": 0, "dur": "120f", "to": {"dx": 60}, "ease": "linear"}],
                 **{"in": {"t": "4f"}})
        pl, cmds = self.compile([L])
        r0 = self.recs["a.t.c0"]
        x_rest = r0.rest["position_x"]
        f = 90
        self.assertAlmostEqual((r0.val("position_x", f / 60) - x_rest) * 480, 60 * f / 120, delta=0.6)
        self.assertLess(r0.val("opacity", 4 / 60), 0.01)                        # own rise still there
        self.assertFalse(self.warns(pl, "outside the clip"))

    def test_more_than_16_chars_use_the_range_animator(self):
        L = dict(TITLE, text="Plan less. Ship more. Every day", size=48, split="chars", step="2f", **{"in": {"t": "6f", "dur": "14f"}})
        pl, cmds = self.compile([L])
        an = self.sets(cmds, "animations")["a.t"]["in"]
        p = an["source"]["mod"]["params"]
        n = sum(1 for ch in L["text"] if not ch.isspace())
        D = (14 + 2 * (n - 1)) / 60
        self.assertAlmostEqual(an["duration"], D, places=4)
        self.assertAlmostEqual(p["overlap"], (14 / 60) / D, places=3)
        self.assertEqual((p["by"], p["start_scale"]), ("grapheme", 0.7))
        self.assertEqual(len([b for b in all_texts(cmds) if b.startswith("a.t")]), 1)

    def test_lines_and_hero_default(self):
        L = dict(TITLE, text="Plan less.\nShip more.", split="lines", collapse=False)
        pl, cmds = self.compile([L])
        a, b = self.recs["a.t.l0"], self.recs["a.t.l1"]
        self.assertAlmostEqual((b.rest["position_y"] - a.rest["position_y"]) * 270, 120, delta=0.01)
        self.assertEqual(frame_of(b.c0) - frame_of(a.c0), 6)
        pl, cmds = self.compile([dict(TITLE, hero=True, collapse=False)])
        self.assertEqual(len([b for b in all_texts(cmds) if b.startswith("a.t.c")]), 10)

    def test_gradient_word_is_sliced_per_char_with_a_hue_settle(self):
        L = dict(TITLE, text="workspace.", split="chars", gradient={"stops": ["#7C5CFF", "#2BD4FF"], "angle": 0},
                 phase2={"from": {"hue": 40}, "lag": "4f"}, collapse=False)
        pl, cmds = self.compile([L])
        fg = self.sets(cmds, "fill_gradient")
        meas = P.text_adv(L, L["text"])
        u = X.units_of(L, "chars")[0][3]
        ax = fg["a.t.c3-p2"]["axis"]
        # the whole-box axis 0..1 maps to (0 - x0)/w .. (meas - x0)/w in the char's own box
        self.assertAlmostEqual(ax[0][0], -(u["x0"] + meas / 2) / u["w"], places=3)
        self.assertAlmostEqual(ax[1][0], (meas - (u["x0"] + meas / 2)) / u["w"], places=3)
        self.assertNotEqual(fg["a.t.c3"]["stops"][0]["rgba"], fg["a.t.c3-p2"]["stops"][0]["rgba"])
        for b, g in fg.items():                                                # AstraCut: |axis| <= 8, ordered stops
            self.assertTrue(all(abs(v) <= 8 for p in g["axis"] for v in p), (b, g["axis"]))
            pos = [s["position"] for s in g["stops"]]
            self.assertEqual(pos, sorted(set(pos)))
        dot = fg["a.t.c9-p2"]                                                  # narrow "." at the right end: ~last colour
        self.assertLess(abs(dot["stops"][-1]["rgba"][0] - 43), 12)

    def test_old_word_split_and_rise_blur_unchanged(self):
        pl, cmds = self.compile([dict(TITLE, text="Ship it", split="words", step="8f", **{"in": {"t": "4f"}})])
        self.assertEqual(sorted(b for b in all_texts(cmds) if b.startswith("a.t")), ["a.t.0", "a.t.1"])


class TypeTests(Case):
    def test_typewriter_mod_and_caret_steps(self):
        L = {"id": "ty", "kind": "text", "text": "Add task", "size": 48, "pos": [-300, 0], "origin": "left",
             "type": {"cps": 20, "t": "10f", "caret": {"blink": "10f"}}}
        pl, cmds = self.compile([L], dur="90f")
        an = self.sets(cmds, "animations")["a.ty"]["in"]
        self.assertEqual(an["source"]["mod"]["feature"], "in-10")
        self.assertAlmostEqual(an["duration"], 7 / 20, places=5)               # 7 graphemes (space not counted)
        car = self.recs["a.ty-caret"]
        xs = car.chk["position_x"]
        jumps = [frame_of(t) for (t, v, _), (t2, v2, _) in zip(xs, xs[1:]) if abs(v2 - v) > 1e-6]
        want = [-(-(10 + 3 * (k + 1)) // 1) for k in range(7)]                 # rank k shows at 10f + (k+1)/cps
        self.assertEqual([j + 1 for j in jumps], want)
        x_end = xs[-1][1] * 480
        self.assertAlmostEqual(x_end, -300 + P.text_adv(L, "Add task") + 48 * 0.05 + max(2.0, round(48 * 0.06)) / 2, delta=0.05)
        op = car.chk["opacity"]
        flips = [frame_of(t) for (t, v, _), (t2, v2, _) in zip(op, op[1:]) if abs(v2 - v) > 0.5]
        self.assertGreaterEqual(len(flips), 4)
        self.assertTrue(all(b - a == 5 for a, b in zip(flips, flips[1:])))   # blink half-period 5 f


class CounterTests(Case):
    def counter(self, c, dur="120f", **kw):
        L = {"id": "n", "kind": "text", "text": "0", "size": 96, "bold": True, "pos": [-200, 0], "origin": "left", "counter": c}
        L.update(kw)
        return self.compile([L], dur=dur, checks=True)

    def pieces(self, prefix):
        return sorted((r for b, r in self.recs.items() if b.startswith(prefix)), key=lambda r: r.c0)

    def text_at(self, f):
        """The counter as read at frame f: visible pieces (no echoes) left to right."""
        on = [r for b, r in self.recs.items() if b.startswith("a.n-") and "-e" not in b and r.c0 <= f / 60 < r.c1 - 1e-9]
        return "".join(r.L["text"] for r in sorted(on, key=lambda r: r.rest["position_x"]))

    def test_decay_values_and_digit_split(self):
        pl, cmds = self.counter({"style": "decay", "from": 0, "to": 38, "t": "6f", "dur": "54f",
                                 "prefix": {"text": "+", "t": "-3f"}, "suffix": {"text": "%", "t": "+7f", "land_color": "#FFFFFF"}})
        tails = self.pieces("a.n-t")
        heads = self.pieces("a.n-h")
        self.assertGreater(len(tails), 10)
        self.assertEqual(self.text_at(119), "+38%")
        self.assertEqual(self.text_at(30)[0], "+")
        # increments shrink (decay x0.92 per 2 f): early tail runs change every frame, late ones last longer
        lens = [frame_of(r.c1) - frame_of(r.c0) for r in tails if frame_of(r.c0) >= 6]
        self.assertLessEqual(max(lens[:5]), 2)
        self.assertGreater(lens[-2], lens[1])
        pre, suf = self.recs["a.n-pre"], self.recs["a.n-suf"]
        self.assertEqual(frame_of(pre.c0), 3)                                  # prefix 3 f before the digits
        self.assertEqual(frame_of(suf.c0), 13)                                 # suffix +7 f
        last_suf = max((r for b, r in self.recs.items() if b.startswith("a.n-suf")), key=lambda r: r.c0)
        self.assertEqual(self.sets(cmds, "color")[last_suf.lid], [255, 255, 255, 255])        # land colour
        self.assertEqual(self.sets(cmds, "color")["a.n-suf"], list(P.ui.rgba(P.ui.THEMES["dark"]["accent"])))
        # the prefix keeps its slot; digits start right after it
        gap = 0.0
        x_pre_right = pre.rest["position_x"] * 480 + P.text_adv(pre.L, "+") / 2
        t0 = tails[0]
        self.assertAlmostEqual(t0.rest["position_x"] * 480 - P.text_adv(t0.L, t0.L["text"]) / 2, x_pre_right + gap, delta=0.05)

    def test_only_changing_digits_are_redrawn(self):
        pl, cmds = self.counter({"style": "ramp-creep", "from": 7243, "to": 55825, "t": "0f", "to95": "26f", "creep": "0.4%/f",
                                 "small": 1.0, "digit_blur": False})
        heads = self.pieces("a.n-h")
        tails = self.pieces("a.n-t")
        self.assertLess(len(heads), len(tails) / 4)                            # stable leading digits live long
        # every frame: head + tail = the value; the head never changes inside its run
        for r in tails[-10:]:
            h = next(h for h in heads if h.c0 <= r.c0 + 1e-9 and h.c1 >= r.c1 - 1e-9)
            self.assertTrue((h.L["text"] + r.L["text"]).replace(",", "").isdigit())

    def test_ramp_creep_reaches_95_percent_then_creeps_to_the_cut(self):
        F = 60
        c = {"style": "ramp-creep", "from": 0, "to": 1000, "t": "0f", "to95": "24f", "creep": "0.4%/f", "small": 1.0}
        vals, land = X.counter_values(type("p", (), {"F": F, "t": lambda s, v: float(v[:-1]) / F if isinstance(v, str) else float(v)})(),
                                      c, 0, 120, 0, "x")
        self.assertEqual(land, 24)
        self.assertAlmostEqual(vals[24], 950, places=6)
        self.assertAlmostEqual(vals[25] - vals[24], 4.0, places=6)            # 0.4 % of 1000 per frame
        self.assertAlmostEqual(vals[119], 950 + 4 * 95, places=6)
        cf = dict(c, creep="fit")
        vals, _ = X.counter_values(type("p", (), {"F": F, "t": lambda s, v: float(v[:-1]) / F if isinstance(v, str) else float(v)})(),
                                   cf, 0, 120, 0, "x")
        self.assertAlmostEqual(vals[119], 1000, places=6)                      # fit: lands on "to" at the cut

    def test_small_raised_tail_and_colour_accent_to_ink(self):
        pl, cmds = self.counter({"style": "ramp-creep", "from": 0, "to": 503000, "t": "0f", "to95": "26f", "small": 0.62})
        tails = self.pieces("a.n-t")
        heads = self.pieces("a.n-h")
        self.assertAlmostEqual(tails[-1].L["size"], 96 * 0.62, places=3)
        self.assertEqual(sum(ch.isdigit() for ch in tails[-1].L["text"]), 2)
        asc, capr = X.metrics({"size": 96, "bold": True})
        cap_top = lambda r, s: r.rest["position_y"] * 270 - s / 2 + asc * s - capr * s   # noqa: E731
        self.assertAlmostEqual(cap_top(tails[-1], 96 * 0.62), cap_top(heads[-1], 96), delta=0.05)
        col = self.sets(cmds, "color")
        accent = list(P.ui.rgba(P.ui.THEMES["dark"]["accent"]))
        first = min((r for r in heads + tails), key=lambda r: r.c0)
        self.assertEqual(col[first.lid], accent)
        self.assertEqual(col[tails[-1].lid], [255, 255, 255, 255])
        vfx = self.sets(cmds, "vfx")
        self.assertTrue(any(v["hold"] and v["hold"][0]["source"]["Mod"]["feature"] == "legacy-blur" for b, v in vfx.items()
                            if b.startswith("a.n-t")))

    def suffix_gaps(self):
        gaps = []
        for f in range(2, 119):
            on = [r for r in self.pieces("a.n-") if r.c0 <= f / 60 < r.c1 - 1e-9]
            dig = [r for r in on if "-suf" not in r.lid and "-pre" not in r.lid]
            sf = [r for r in on if "-suf" in r.lid]
            right = max(r.rest["position_x"] * 480 + P.text_adv(r.L, r.L["text"]) / 2 for r in dig)
            gaps.append(sf[0].rest["position_x"] * 480 - P.text_adv(sf[0].L, "k") / 2 - right)
        return gaps

    def test_suffix_follows_the_number(self):
        c = {"style": "ramp-creep", "from": 7243, "to": 55825, "t": "0f", "suffix": {"text": "k", "t": "+2f"}}
        pl, cmds = self.counter(c)
        gaps = self.suffix_gaps()
        self.assertLess(max(abs(g) for g in gaps), 0.01)                       # exact: glued to the right edge
        self.assertEqual(self.text_at(118)[-1], "k")
        sufs = self.pieces("a.n-suf")
        sc = [round(r.val("scale", f / 60), 4) for f in range(2, 20) for r in sufs if r.c0 <= f / 60 < r.c1]
        self.assertEqual(sc, sorted(sc))                                       # one continuous pop across slot moves
        self.assertAlmostEqual(sc[0], 0.6, places=3)
        self.assertFalse(self.warns(pl, "outside the clip"))
        n_exact = len(sufs)
        pl, cmds = self.counter(dict(c, suffix={"text": "k", "t": "+2f", "follow": 6}))
        gaps = self.suffix_gaps()
        self.assertGreaterEqual(min(gaps), -0.01)                              # chunked: never covers a digit
        self.assertLess(sum(gaps) / len(gaps), 0.2 * 96)                       # and stays close (mean < 0.2 em)
        self.assertLessEqual(len(self.pieces("a.n-suf")), min(n_exact, 118 // 6 + 3))

    def test_group_in_is_merged_with_piece_motion(self):
        pl, cmds = self.counter({"style": "decay", "from": 0, "to": 38, "t": "6f", "dur": "40f", "suffix": {"text": "%"}},
                                **{"in": {"p": "none", "t": "0f", "dur": "40f", "from": {"dy": 40}, "ease": "linear"}})
        f = 20
        suf = next(r for r in self.pieces("a.n-suf") if r.c0 <= f / 60 < r.c1)
        tail = next(r for r in self.pieces("a.n-") if r.c0 <= f / 60 < r.c1 and r.lid.startswith("a.n-t"))
        for r in (suf, tail):                                                  # both follow the group rise (40 px linear)
            self.assertAlmostEqual((r.val("position_y", f / 60) - r.rest["position_y"]) * 270, 40 * (1 - f / 40), delta=0.05)
        self.assertLess(self.recs["a.n-suf"].val("scale", 13 / 60), 0.7)       # its own pop
        self.assertFalse(self.warns(pl, "outside the clip"))

    def test_spec_syntax_takes_prefix_suffix_and_value_from_the_text(self):
        L = {"id": "n", "kind": "text", "text": "$1,280/mo", "size": 96, "bold": True, "pos": [-200, 0], "origin": "left",
             "counter": {"style": "decay", "decay": 0.92, "prefix": {"t": "-3f"}, "suffix": {"t": "+7f", "from_color": "accent",
                                                                                           "land_color": "#FFF"}, "digit_blur": True}}
        pl, cmds = self.compile([L], dur="120f")
        self.assertEqual(self.recs["a.n-pre"].L["text"], "$")
        self.assertEqual(self.text_at(119), "$1,280/mo")
        self.assertTrue(any("echo" in r.lid or "-e" in r.lid for r in self.pieces("a.n-e")))   # decay echoes
        pl, cmds = self.compile([dict(L, text="+38%", counter={"style": "ramp-creep", "creep": "fit"})], dur="120f")
        self.assertEqual(self.text_at(119), "+38%")

    def test_ease_is_deprecated_and_early_stop_warns(self):
        pl, _ = self.counter({"from": 0, "to": 99, "dur": "30f", "ease": "out"}, dur="120f")
        self.assertTrue(self.warns(pl, "deprecated"))
        self.assertTrue(self.warns(pl, "the counter stops"))
        pl, _ = self.counter({"style": "ramp-creep", "from": 0, "to": 99})
        self.assertFalse(self.warns(pl, "the counter stops"))


class DrawTests(Case):
    def test_draw_compiles_to_trim_keys_in_clip_local_seconds(self):
        L = {"id": "ln", "from": "10f", "pos": [0, 0], "shape": {"type": "line", "from": [-100, 0], "to": [100, 0], "width": 6},
             "draw": {"t": "16f", "dur": "28f", "ease": "out"}}
        pl, cmds = self.compile([L])
        sh = self.sets(cmds, "shape")["a.ln"]
        k = sh["trim_keys"]
        self.assertAlmostEqual(k[0]["time"], 6 / 60, places=5)                 # 16f - clip start 10f
        self.assertAlmostEqual(k[-1]["time"], 34 / 60, places=5)
        self.assertEqual((k[0]["end"], k[-1]["end"], k[0]["curve"]), (0.0, 1.0, P.EASE["out"]))
        self.assertFalse(sh["closed"])
        self.assertEqual(sh["stroke_width"], 12.0)                             # res 2
        self.assertAlmostEqual(self.recs["a.ln"].wsize[0], sh["width"] / 2, places=3)

    def test_ring_steps_and_start_at_twelve(self):
        L = {"id": "r", "pos": [10, 20], "shape": {"type": "ring", "r": 50, "width": 10, "stroke": "#7C5CFF"},
             "draw": {"t": 0, "dur": "60f", "steps": [0.25, [0.5, "40f"]], "to": 0.75}}
        pl, cmds = self.compile([L])
        sh = self.sets(cmds, "shape")["a.r"]
        p0 = sh["path"][0]["at"]
        self.assertAlmostEqual(p0[0], 0.5, places=4)
        self.assertLess(p0[1], 0.2)                                            # top of the ring
        ends = [(round(k["time"] * 60), k["end"]) for k in sh["trim_keys"]]
        self.assertEqual(ends, [(0, 0.0), (20, 0.25), (40, 0.5), (60, 0.75)])
        r = self.recs["a.r"]
        self.assertAlmostEqual(r.rest["position_x"] * 480, 10, places=3)        # centre stays at pos + c

    def test_check_and_paint_keys(self):
        L = {"id": "s", "pos": [0, 0], "shape": {"type": "line", "from": [-60, 0], "to": [60, 0], "width": 4, "stroke": "#FFFFFF"},
             "draw": {"t": "4f", "dur": "12f"}, "paint": [{"t": "40f", "dur": "12f", "stroke": "#9A9AA8"}]}
        pl, cmds = self.compile([L, {"id": "ck", "pos": [0, 100], "shape": {"type": "check", "size": 40, "width": 6},
                                     "draw": {"t": "6f", "dur": "8f"}}])
        pk = self.sets(cmds, "shape")["a.s"]["paint_keys"]
        self.assertEqual([round(k["time"] * 60) for k in pk], [40, 52])
        self.assertEqual((pk[0]["stroke"], pk[1]["stroke"]), ([255, 255, 255, 255], [154, 154, 168, 255]))
        ck = self.sets(cmds, "shape")["a.ck"]
        self.assertEqual(len(ck["path"]), 3)
        self.assertEqual(ck["stroke_style"]["cap"], "round")

    def test_draw_on_a_png_falls_back_to_a_feathered_reveal(self):
        L = {"id": "img", "pos": [0, 0], "ui": {"type": "card", "w": 200, "h": 100, "fill": "#333"}, "draw": {"t": "6f", "dur": "20f"}}
        pl, cmds = self.compile([L])
        pm = self.sets(cmds, "pen_mask")["a.img"]
        self.assertAlmostEqual(pm["feather"], 0.04)
        self.assertTrue(any("pen-mask reveal" in s for s in pl.info))


class GrowTests(Case):
    def bottom(self, rec, f, h):
        """display px of the bar's bottom edge at frame f: centre + stretch * h / 2 (stretch about the centre)."""
        return rec.val("position_y", f / 60) * 270 + (rec.val("stretch_y", f / 60) if "stretch_y" in rec.chk else 1.0) * h / 2

    def test_bar_grow_keeps_its_baseline(self):
        L = {"id": "b", "pos": [0, 100], "shape": {"type": "rect", "w": 40, "h": 160, "r": 4, "fill": "#7C5CFF"},
             "grow": {"t": "10f", "from": 0.15, "dur": "16f", "ease": "out", "anchor": "bottom"}}
        pl, cmds = self.compile([L])
        r = self.recs["a.b"]
        for f in range(0, 60):
            self.assertAlmostEqual(self.bottom(r, f, 160), 180.0, delta=1e-6)
        self.assertAlmostEqual(r.val("stretch_y", 10 / 60), 0.15)
        kf = self.sets(cmds, "keyframes")["a.b"]
        k0 = kf[0]
        self.assertEqual(k0["channels"] & (1024 | 8), 1024 | 8)                # same key object, one curve
        self.assertEqual(k0["curve"], P.EASE["out"])
        self.assertAlmostEqual(k0["stretch_y"], 0.15)
        self.assertEqual(kf[-1]["stretch_y"], 1.0)

    def test_ui_bar_uses_its_box_not_the_shadow_pad_and_top_anchor(self):
        L = {"id": "b", "pos": [0, 0], "ui": {"type": "card", "w": 40, "h": 120, "radius": 0, "fill": "#fff", "shadow": "soft"},
             "grow": {"from": 0.2, "dur": "12f", "anchor": "top"}}
        pl, cmds = self.compile([L])
        r = self.recs["a.b"]
        top = lambda f: r.val("position_y", f / 60) * 270 - r.val("stretch_y", f / 60) * 120 / 2   # noqa: E731
        for f in range(0, 20):
            self.assertAlmostEqual(top(f), -60.0, delta=1e-6)

    def test_cap_follows_the_body_edge(self):
        body = {"id": "body", "pos": [0, 100], "shape": {"type": "rect", "w": 40, "h": 160, "fill": "#7C5CFF"},
                "grow": {"t": "10f", "from": 0.15, "dur": "16f", "anchor": "bottom"}}
        cap = {"id": "cap", "pos": [0, 10], "shape": {"type": "rect", "w": 40, "h": 20, "r": 10, "fill": "#7C5CFF"},
               "grow": {"follow": "body"}}
        pl, cmds = self.compile([body, cap])
        b, c = self.recs["a.body"], self.recs["a.cap"]
        self.assertNotIn("stretch_y", c.chk)                                   # the rounded cap is never squashed
        for f in range(8, 40):
            top = b.val("position_y", f / 60) * 270 - b.val("stretch_y", f / 60) * 80
            self.assertAlmostEqual(c.val("position_y", f / 60) * 270 - top, 10 - 20, delta=1e-6)


class CompatTests(unittest.TestCase):
    def test_v2_plan_and_examples_compile(self):
        files = [SKILL / "examples" / "demo-chain.json"] + sorted((SKILL / "examples" / "templates").glob("*.json"))
        v2 = Path(os.environ.get("TEMP", "")) / "claude" / "s" / "182219105483" / "scratchpad" / "v2" / "demo" / "taskloop-v2.plan.json"
        v2 = Path(Path.home() / "AppData/Local/Temp/claude/s/182219105483/scratchpad/v2/demo/taskloop-v2.plan.json")
        if v2.exists():
            files.append(v2)
        for f in files:
            with self.subTest(plan=f.name):
                pl = P.Plan(str(f), out_dir=tempfile.gettempdir())
                cmds, rows = P.compile_plan(pl, render=False)
                with contextlib.redirect_stdout(io.StringIO()):
                    P.check(pl, rows)


# ---------------------------------------------------------------- spec 4.9 test 11: headless keytest (slow)
@unittest.skipUnless(os.environ.get("ASTRACUT_SLOW") == "1", "set ASTRACUT_SLOW=1 for the headless keytest")
class KeytestRender(unittest.TestCase):
    """A bar grows from its baseline (stretch_y + position_y on the same keys) while a box moves in x with "out" and
    fades with a different curve 1 frame later (per-channel curves). Renders headless and measures the frames."""

    def test_bar_baseline_and_per_channel_curves(self):
        from PIL import Image
        work = Path(tempfile.mkdtemp(prefix="lfx_kt_", dir=os.environ.get("ASTRACUT_KT_DIR")))    # keep renders where you want
        plan = {"project": "kt/kt.starcut.json", "assets": "kt/assets", "canvas": [1280, 720, 60], "lens": {"layer_camera": False},
                "shots": [{"id": "a", "start": 0, "dur": "40f", "layers": [
                    {"id": "bg", "bg": True, "rig": "none", "scale": 1.0, "ui": {"type": "bg", "w": 1280, "h": 720, "fill": "#000000"}},
                    {"id": "bar", "pos": [-200, 100], "shape": {"type": "rect", "w": 80, "h": 300, "fill": "#FFFFFF", "res": 1},
                     "grow": {"t": "2f", "from": 0.15, "dur": "24f", "ease": "out", "anchor": "bottom", "fade": 0}},
                    {"id": "box", "pos": [200, 0], "shape": {"type": "rect", "w": 100, "h": 100, "fill": "#FFFFFF", "res": 1},
                     "keys": [{"t": 0, "dur": "30f", "to": {"dx": 200}, "ease": "out"}],
                     "_fx_segs": [{"t": "1f", "dur": "30f", "from": {"opacity": 0.2}, "to": {"opacity": 1.0}, "ease": "linear"}]}]}]}
        pp = work / "kt.plan.json"
        pp.write_text(json.dumps(plan), encoding="utf-8")
        r = subprocess.run([sys.executable, "-X", "utf8", str(SKILL / "scripts" / "plan.py"), "run", str(pp), "--headless", "--fresh",
                            "--export", "kt.mp4"], capture_output=True, text=True, encoding="utf-8", cwd=str(work))
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
        mp4 = next(work.glob("kt*.mp4"))
        fr = work / "f"
        fr.mkdir()
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-fps_mode", "passthrough", str(fr / "%03d.png")], check=True)
        bottoms, xs, lum = [], [], []
        for i in range(0, 36):
            a = np.asarray(Image.open(fr / f"{i + 1:03d}.png").convert("L"), float) / 255.0
            col = a[:, 428:452].mean(axis=1)                   # bar centre column band (x 440)
            peak = col.max()
            if peak > 0.5:
                full = np.where(col > 0.98 * peak)[0]
                m = full.max()
                bottoms.append(m + 1 + col[m + 1] / peak)       # sub-pixel bottom edge
            box = a[300:420, 700:1100]
            cols = np.where(box.max(axis=0) > 0.05)[0]
            xs.append((cols.min() + cols.max()) / 2 + 700 if len(cols) else None)
            lum.append((box.max(), a[40:100, 40:100].mean()))     # box peak, background level
        self.assertLess(max(bottoms) - min(bottoms), 1.0, bottoms)                  # baseline within 1 px
        self.assertAlmostEqual(np.mean(bottoms), 610, delta=1.0)
        # x moves with "out" from frame 0, opacity linear from frame 1: per-channel curves on key objects 1 f apart
        out = P.EASE["out"]
        for f in (4, 8, 12, 20):
            ex = 840 + 200 * P.bezier_y(out, f / 30)
            self.assertAlmostEqual(xs[f], ex, delta=1.5, msg=f"x at f{f}")
            eo = 0.2 + 0.8 * (f - 1) / 30
            pk, bgl = lum[f]
            self.assertAlmostEqual((pk - bgl) / (1 - bgl), eo, delta=0.02, msg=f"opacity at f{f}")   # linear, not "out"
