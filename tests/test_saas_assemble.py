"""Tests for skills/astracut-saas-motion/scripts/assemble.py (ASSEMBLE: lanes, life loops, collapse; spec gap2 §4.4,
§4.9 test 8). A synthetic exploded card (parts PNGs + parts.json, written with Pillow) stands in for ui.explode, so
the tests need no AstraCut and no ui.explode."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SKILL = Path(__file__).resolve().parents[1] / "skills" / "astracut-saas-motion"
sys.path.insert(0, str(SKILL / "scripts"))
import assemble as ASM  # noqa: E402
import plan as P  # noqa: E402

MAG = 2
CW, CH = 600, 360          # card display size (px at 1920)


def _part_canvas():
    return Image.new("RGBA", (CW * MAG, CH * MAG), (0, 0, 0, 0))


def make_card(d):
    """Draw a dashboard card as separate full-canvas layers, crop each to its alpha bbox (+2 px), write
    card.parts.json, the parts and the one-piece composite card.png. Returns the parts.json path."""
    os.makedirs(d, exist_ok=True)
    layers = []          # (name, kind, image, x_frac)

    def add(name, kind, draw_fn, x_frac=None):
        im = _part_canvas()
        draw_fn(ImageDraw.Draw(im))
        layers.append((name, kind, im, x_frac))
    S = MAG
    add("plate", "plate", lambda g: g.rounded_rectangle([0, 0, CW * S - 1, CH * S - 1], 28 * S, fill=(22, 22, 32, 240)))
    add("title", "text", lambda g: g.rectangle([24 * S, 18 * S, 230 * S, 44 * S], fill=(240, 240, 250, 255)))
    add("sub", "text", lambda g: g.rectangle([24 * S, 52 * S, 190 * S, 62 * S], fill=(150, 150, 170, 255)))
    add("live", "chip", lambda g: g.rounded_rectangle([520 * S, 20 * S, 572 * S, 42 * S], 11 * S, fill=(52, 211, 153, 255)))
    for i in range(3):
        x = 24 + i * 180
        add(f"k{i + 1}.label", "label", lambda g, x=x: g.rectangle([x * S, 88 * S, (x + 80) * S, 98 * S], fill=(160, 160, 180, 255)))
        add(f"k{i + 1}.value", "value", lambda g, x=x: g.rectangle([x * S, 106 * S, (x + 100) * S, 136 * S], fill=(255, 255, 255, 255)))
        add(f"k{i + 1}.delta", "chip", lambda g, x=x: g.rounded_rectangle([(x + 110) * S, 112 * S, (x + 154) * S, 130 * S], 9 * S,
                                                                           fill=(52, 211, 153, 255)))
    pts = [(24 + 300 * k / 9, 300 - 110 * (0.3 + 0.7 * (k / 9) ** 1.4)) for k in range(10)]
    add("chart.grid", "chart.grid", lambda g: [g.line([24 * S, (170 + 40 * j) * S, 324 * S, (170 + 40 * j) * S], fill=(255, 255, 255, 40),
                                                      width=S) for j in range(4)])
    add("chart.area", "chart.area", lambda g: g.polygon([(x * S, y * S) for x, y in pts] + [(324 * S, 300 * S), (24 * S, 300 * S)],
                                                        fill=(124, 92, 255, 70)))
    add("chart.line", "chart.line", lambda g: g.line([(x * S, y * S) for x, y in pts], fill=(160, 140, 255, 255), width=4 * S))
    for j in (4, 7, 9):
        x, y = pts[j]
        add(f"chart.dot{j}", "chart.dot", lambda g, x=x, y=y: g.ellipse([(x - 7) * S, (y - 7) * S, (x + 7) * S, (y + 7) * S],
                                                                       fill=(255, 255, 255, 255)), x_frac=j / 9)
    for j in range(6):
        h = 30 + 14 * j
        add(f"bars.bar{j}", "bar", lambda g, j=j, h=h: g.rectangle([(360 + 34 * j) * S, (300 - h) * S, (380 + 34 * j) * S, 300 * S],
                                                                  fill=(124, 92, 255, 255)), x_frac=j / 5)
    for j in range(4):
        add(f"team.av{j}", "avatar", lambda g, j=j: g.ellipse([(360 + 22 * j) * S, 316 * S, (388 + 22 * j) * S, 344 * S],
                                                              fill=(200 - 30 * j, 120 + 20 * j, 255, 255)))
    one = layers[0][2].copy()
    parts = []
    for order, (name, kind, im, xf) in enumerate(layers):
        if order:
            one = Image.alpha_composite(one, im)
        a = np.asarray(im)[:, :, 3]
        ys, xs = np.nonzero(a)
        x0, y0 = max(0, xs.min() - 4), max(0, ys.min() - 4)
        x1, y1 = min(im.size[0], xs.max() + 5), min(im.size[1], ys.max() + 5)
        x1 += (x1 - x0) % 2
        y1 += (y1 - y0) % 2
        crop = im.crop((x0, y0, x1, y1))
        path = os.path.join(d, f"card.{name}.png")
        crop.save(path)
        cx, cy = (x0 + x1) / 2 / MAG, (y0 + y1) / 2 / MAG
        parts.append({"name": name, "kind": kind, "path": os.path.basename(path), "w": crop.size[0] / MAG,
                      "off": [cx - CW / 2, cy - CH / 2], "box": [x0 / MAG, y0 / MAG, x1 / MAG, y1 / MAG], "x_frac": xf,
                      "order": order})
    one.save(os.path.join(d, "card.png"))
    pj = os.path.join(d, "card.parts.json")
    with open(pj, "w", encoding="utf-8") as f:
        json.dump({"display": [CW, CH], "parts": parts}, f, indent=1)
    return pj


LANES = [
    {"id": "header", "groups": ["title", "sub", "live"], "start": "0f", "steps": [5, 6], "life": [{"p": "pulse", "on": "live"}]},
    {"id": "kpis", "groups": ["k1", "k2", "k3"], "start": "6f", "steps": [7, 5]},
    {"id": "chart", "groups": ["chart"], "start": "12f",
     "life": [{"p": "travel", "on": "chart.line", "dur": "40f", "every": "50f"}]},
    {"id": "bars", "groups": ["bars"], "start": "18f"},
    {"id": "team", "groups": ["team"], "start": "24f", "cluster": True},
]


class AsmCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpc = tempfile.TemporaryDirectory()
        cls.parts = make_card(os.path.join(cls.tmpc.name, "card"))

    @classmethod
    def tearDownClass(cls):
        cls.tmpc.cleanup()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self, asm=None, render=False, shot_dur="150f", hero_extra=None, rig_keys=None, lanes=None, layers_extra=None, mv=3):
        """mv: plan "motion_version". The v3 tables / paths are pinned by the tests below (mv=3); the v4 tests pass mv=4."""
        A = {"content_at": "4f", "enter": {"from": {"dy": 50, "zoom": 0.94}, "dur": "24f", "ease": "out"},
             "lanes": lanes if lanes is not None else LANES, "collapse": "stages"}
        A.update(asm or {})
        hero = {"id": "dash", "rig": "card", "pos": [0, 40], "parts": self.parts, "assemble": A}
        hero.update(hero_extra or {})
        rig = {"pos": [0, 40], "tilt": [10, -14], "rot": -2}
        if rig_keys:
            rig["keys"] = rig_keys
        p = {"project": "p.starcut.json", "canvas": [1920, 1080, 60], "motion_version": mv,
             "shots": [{"id": "s", "start": 0, "dur": shot_dur, "rigs": {"card": rig},
                        "camera": [{"t": 0, "z": 0.05}],
                        "layers": [{"id": "bgc", "kind": "shape", "screen": True, "bg": True,
                                    "shape": {"kind": "Rect", "width": 1920, "height": 1080, "fill": [10, 10, 16, 255]}}]
                        + (layers_extra or []) + [hero]}]}
        path = os.path.join(self.tmp.name, "plan.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(p, f)
        pl = P.Plan(path)
        with contextlib.redirect_stdout(io.StringIO()):
            cmds, rows = P.compile_plan(pl, render=render)
        return pl, cmds

    @staticmethod
    def parts_of(pl):
        return [r for r in pl.recs if getattr(r, "piece", None) and r.piece.get("src") == "dash"]

    @staticmethod
    def frame(v):
        return int(round(float(str(v).rstrip("f"))))

    # ---- §4.9 test 8: lanes
    def test_first_three_lanes_within_28f(self):
        pl, _ = self.plan()
        starts = {}
        for r in self.parts_of(pl):
            pc = r.piece
            if pc["kind"] in ("plate", "stage") or pc["lane"] in ("", "rest"):
                continue
            starts[pc["lane"]] = min(starts.get(pc["lane"], 1e9), round(r.c0 * 60))
        s3 = sorted(starts.values())[:3]
        self.assertGreaterEqual(len(starts), 5)
        self.assertLessEqual(s3[2] - s3[0], 28)

    def test_steps_at_least_min_step_except_clusters(self):
        pl, _ = self.plan()
        by = {}
        for r in self.parts_of(pl):
            pc = r.piece
            if pc["kind"] in ("plate", "stage") or pc["name"].endswith(".travel"):
                continue
            by.setdefault(pc["lane"], {}).setdefault(pc["group"], []).append(round(r.c0 * 60))
        for lane, groups in by.items():
            if lane == "team":      # cluster lane
                continue
            onsets = sorted(min(v) for v in groups.values())
            for a, b in zip(onsets, onsets[1:]):
                self.assertGreaterEqual(b - a, 4, f"lane {lane}: group onsets {onsets}")

    def test_no_starts_one_frame_apart(self):
        pl, _ = self.plan()
        starts = sorted({round(r.c0 * 60) for r in self.parts_of(pl) if r.piece["kind"] not in ("plate", "stage")
                         and not r.piece["name"].endswith(".travel")})
        for a, b in zip(starts, starts[1:]):
            self.assertNotEqual(b - a, 1, starts)

    def test_parts_sit_on_the_rig_with_the_entrance(self):
        pl, cmds = self.plan()
        recs = self.parts_of(pl)
        self.assertGreater(len(recs), 25)
        rigs = {r.rig for r in recs}
        self.assertEqual(rigs, {"s/card"}, rigs)
        nulls = next(c for c in cmds if "motion" in c)["nulls"]
        keys = nulls["s/card"]["pose"].get("keys", [])
        self.assertGreaterEqual(len(keys), 2)
        self.assertAlmostEqual(keys[0]["zoom"], 0.94, places=6)          # entrance on the rig
        self.assertAlmostEqual(keys[-1]["zoom"], 1.0, places=6)
        self.assertAlmostEqual(keys[-1]["time"], 24 / 60, places=4)

    def test_child_rig_when_the_card_rig_already_moves(self):
        pl, cmds = self.plan(rig_keys=[{"t": "10f", "dur": "100f", "to": {"pitch": -4}, "ease": "out-std"}])
        rigs = {r.rig for r in self.parts_of(pl)}
        self.assertEqual(rigs, {"s/asm-dash"})
        nulls = next(c for c in cmds if "motion" in c)["nulls"]
        self.assertEqual(nulls["s/asm-dash"]["_parent"], "s/card")
        self.assertTrue(nulls["s/asm-dash"]["pose"].get("keys"))

    def test_piece_metadata_on_recs(self):
        pl, _ = self.plan()
        for r in self.parts_of(pl):
            pc = r.piece
            for k in ("group", "kind", "lane", "life", "src"):
                self.assertIn(k, pc)
        live = [r for r in self.parts_of(pl) if r.piece["life"]]
        self.assertTrue(any(r.piece["name"] == "live" for r in live))
        self.assertTrue(any(r.piece["name"].endswith(".travel") for r in live))

    # ---- per-kind durations, eases, amplitude
    def test_per_kind_durations_and_amplitude(self):
        pl, _ = self.plan()
        seen = {}
        for r in self.parts_of(pl):
            pc, L = r.piece, r.L
            if "in" in L and pc["kind"] not in ("plate",) and not pc["name"].endswith(".travel"):
                seen[pc["kind"]] = (L["in"].get("dur"), L["in"].get("ease"), L["in"].get("from", {}))
                sz = max(r.wsize or (0, 0))
                fr = L["in"].get("from", {})
                if sz >= 60 and pc["kind"] not in ASM.NO_AMP and (fr.get("dy") or fr.get("dx") or "scale" in fr):
                    moved = max(abs(fr.get("dx", 0)), abs(fr.get("dy", 0)))
                    self.assertTrue(moved >= 24 or fr.get("scale", 1) <= 0.7, f"{pc['name']}: {fr}")
        self.assertEqual(seen["label"][0], "10f")
        self.assertEqual(seen["value"][0], "20f")
        self.assertEqual(seen["chip"][0], "8f")
        self.assertEqual(seen["avatar"][1], "overshoot-soft")        # v3 table (motion_version 3)
        self.assertEqual(seen["dot"][0], "6f")

    # ---- v4 (spec 2.4): KINDS v4, auto durations, springs, part-group rigs
    def test_v4_kinds_springs_and_curves(self):
        pl, _ = self.plan(mv=4)
        seen = {}
        for r in self.parts_of(pl):
            pc, L = r.piece, r.L
            if "in" in L and not pc["name"].endswith(".travel"):
                seen.setdefault(pc["kind"], (L["in"], r))
        av, _r = seen["avatar"]
        self.assertEqual(av.get("spring"), {"over": 0.12, "zeta": 0.45})   # avatar: spring 0.12, not overshoot-soft
        self.assertNotIn("ease", av)
        self.assertNotIn("z", av.get("from", {}))                           # no z lift under an overshooting entrance
        self.assertEqual(seen["chip"][0].get("spring"), {"over": 0.12, "zeta": 0.45})
        self.assertEqual(seen["dot"][0].get("spring"), {"over": 0.18, "zeta": 0.4})
        self.assertEqual(seen["label"][0]["ease"], ASM._ez(pl, "enter"))
        self.assertEqual(seen["value"][0]["ease"], ASM._ez(pl, "enter-long"))
        for kind in ("label", "value", "chip"):                          # durations from travel and size (auto)
            L, r = seen[kind]
            fr = dict(ASM.KINDS_V4[kind].get("from", {}))
            want = ASM.auto_dur(pl, r.wsize[0], r.wsize[1], fr, text=bool(ASM.KINDS_V4[kind].get("ghost")),
                                curve=ASM.KINDS_V4[kind].get("ease") or "enter")
            self.assertEqual(self.frame(L["dur"]), round(want), kind)
        self.assertEqual(ASM.KINDS_V3["avatar"]["ease"], "overshoot-soft")  # v3 table kept

    def test_v4_auto_dur_law(self):
        pl, _ = self.plan(mv=4)
        self.assertEqual(round(ASM.auto_dur(pl, 120, 40, {"scale": 0.6})), 11)            # chip pop 0.6 -> 1
        self.assertEqual(round(ASM.auto_dur(pl, 520, 300, {"dy": 48, "scale": 0.96})), 14)  # card rise
        self.assertEqual(round(ASM.auto_dur(pl, 1540, 860, {"scale": 0.96})), 13)          # window (rule 16 band)
        self.assertEqual(round(ASM.auto_dur(pl, 96, 96, {"dy": 96}, text=True)), 19)       # text: ghost floor

    def test_v4_group_rigs_carry_the_lane_entrance(self):
        pl, cmds = self.plan(mv=4)
        nulls = next(c for c in cmds if "motion" in c)["nulls"]
        grp = [n for n in nulls if n.startswith("s/asm-dash/")]
        self.assertTrue(grp, list(nulls))
        for n in grp:
            self.assertEqual(nulls[n]["_parent"], "s/card")
            keys = nulls[n]["pose"].get("keys") or []
            self.assertGreaterEqual(len(keys), 2)
            self.assertGreater(keys[0]["y"], keys[-1]["y"])                  # rises onto its rest (dy from below)
        by_rig = {}
        for r in self.parts_of(pl):
            by_rig.setdefault(r.rig, []).append(r)
        for n in grp:
            mem = by_rig.get(n, [])
            self.assertGreaterEqual(len(mem), 2, n)
            # the group rig's pos is the members' bbox centre (screen px at rest)
            xs = [(r.L["pos"][0] - r.wsize[0] / 2, r.L["pos"][0] + r.wsize[0] / 2) for r in mem]
            cx = (min(a for a, _ in xs) + max(b for _, b in xs)) / 2
            self.assertAlmostEqual(pl._rigabs[n][0], cx, delta=1.0)
        self.assertIn("s/card", by_rig)                                       # plate / draws stay on the card rig

    def test_chart_lane_draw_area_dots_pass(self):
        pl, _ = self.plan()
        R = {r.piece["name"]: r for r in self.parts_of(pl)}
        line, area = R["chart.line"].L, R["chart.area"].L
        lt = self.frame(line["reveal"]["t"])
        self.assertEqual(line["reveal"]["dur"], "28f")
        self.assertEqual(self.frame(area["reveal"]["t"]) - lt, 2)              # area_lag 2f (+-1 f collision snap)
        self.assertGreater(area["reveal"]["feather"], 0.05)                       # 24 px feather on a ~300 px part
        d4, d9 = self.frame(R["chart.dot4"].L["in"]["t"]), self.frame(R["chart.dot9"].L["in"]["t"])
        self.assertLess(d4, d9)
        self.assertLessEqual(d9, lt + 28)
        bars = sorted(self.frame(R[f"bars.bar{j}"].L["grow"]["t"]) for j in range(6))
        self.assertTrue(all(b - a >= 2 for a, b in zip(bars, bars[1:])), bars)
        self.assertEqual(R["bars.bar0"].L["grow"]["anchor"], "bottom")

    # ---- collapse
    def test_collapse_stages_exact_and_z_keys(self):
        pl, _ = self.plan(render=True)
        recs = self.parts_of(pl)
        stages = sorted([r for r in recs if r.piece["kind"] == "stage"], key=lambda r: r.c0)
        self.assertGreaterEqual(len(stages), 3)
        plate = next(r for r in recs if r.piece["kind"] == "plate")
        X = 24 / 60                                                   # default crossfade
        # integration v3: with a crossfade the stages hold the parts only and the plate stays to the hero end (a stage
        # fading in over the translucent plate it contained doubled the glass / glow pixels until the plate cut)
        self.assertAlmostEqual(plate.c1, max(r.c1 for r in recs), places=6)
        for a, b in zip(stages, stages[1:]):       # integration v3: crossfade stages are not cumulative, they stay
            self.assertAlmostEqual(a.c1, plate.c1, places=6)
            self.assertGreater(b.c0, a.c0)
        order = {id(r): i for i, r in enumerate(pl.recs)}
        for s in stages:                                              # fades in, above the parts it replaces
            self.assertEqual(s.L["in"]["dur"], "24f")
            self.assertAlmostEqual(s.val("opacity", s.c0), 0.0, places=6)
            self.assertAlmostEqual(s.val("opacity", s.c0 + X), 1.0, places=6)
            mine = [r for r in recs if r.piece["kind"] not in ("plate", "stage") and abs(r.c1 - (s.c0 + X)) < 1e-6]
            self.assertTrue(mine)
            self.assertTrue(all(order[id(r)] < order[id(s)] for r in mine))
        # the plate + every stage (in order) + the live parts' own pixels = the one-piece card (stages hold no plate)
        acc = None
        for s in stages:
            im = Image.open(s.L["src"]).convert("RGBA")
            acc = im if acc is None else Image.alpha_composite(acc, im)
        last = np.asarray(acc).astype(float)
        live = [r.piece["name"] for r in recs if r.piece["life"] and not r.piece["name"].endswith(".travel")]
        with open(self.parts, encoding="utf-8") as f:
            doc = json.load(f)
        ref_parts = ASM.build_parts(pl, dict(doc, parts=[dict(p, path=os.path.join(os.path.dirname(self.parts), p["path"]))
                                                           for p in doc["parts"]]), {"id": "card"}, 1.0)
        pl0 = next(p for p in ref_parts if p["plate"])
        _, _, full = ASM.composite(pl0, [p for p in ref_parts if not p["plate"] and p["name"] not in live], None,
                                   include_plate=False)
        diff = np.abs(np.asarray(full).astype(float) - last)
        self.assertLess(diff.mean(), 0.1)
        self.assertLessEqual(np.percentile(diff, 99), 2)
        # every part = one-piece composite exactness (all parts over the plate vs card.png)
        _, _, allc = ASM.composite(pl0, [p for p in ref_parts if not p["plate"]], None)
        one = np.asarray(Image.open(os.path.join(os.path.dirname(self.parts), "card.png")).convert("RGBA")).astype(float)
        d2 = np.abs(np.asarray(allc).astype(float) - one)
        self.assertLess(d2.mean(), 0.1)
        self.assertLessEqual(np.percentile(d2, 99), 2)
        # collapsed parts end on their swap and rest on the plate plane (rest "plate": the kind z is the entrance lift),
        # so the swap needs no z key; their pixels are exactly the composite's geometry
        for r in recs:
            if r.piece["kind"] in ("plate", "stage") or r.piece["life"]:
                continue
            sw = round(r.c1 * 60) - 24
            self.assertTrue(any(abs(s.c0 * 60 - sw) < 1e-6 for s in stages), r.piece["name"])
            self.assertFalse([k for k in r.L.get("keys", []) if "z" in k["to"]], r.piece["name"])
            for f in (sw - 2, sw - 1):
                self.assertAlmostEqual(r.val("position_z", f / 60), plate.z, places=6)
                self.assertAlmostEqual(r.val("scale", f / 60), r.val("scale", r.c1 - 1e-6), places=9)
        lifted = [r for r in recs if (r.L.get("in") or {}).get("from", {}).get("z")]
        self.assertTrue(lifted)
        for r in lifted:
            self.assertGreater(r.val("position_z", r.c0), plate.z)          # enters above the card

    def test_rest_lift_sinks_slowly_before_the_swap(self):
        pl, _ = self.plan(asm={"rest": "lift", "sink": "20f"})
        recs = self.parts_of(pl)
        plate = next(r for r in recs if r.piece["kind"] == "plate")
        n = 0
        for r in recs:
            if r.piece["kind"] in ("plate", "stage") or r.piece["life"]:
                continue
            sw = round(r.c1 * 60) - 24
            zk = [k for k in r.L.get("keys", []) if "z" in k["to"]]
            self.assertEqual(len(zk), 1, r.piece["name"])
            k0, kd = self.frame(zk[0]["t"]), self.frame(zk[0]["dur"])
            self.assertEqual(k0 + kd, sw - 2)
            self.assertGreaterEqual(kd, 20)                       # slow: the tilt parallax is spread over the sink
            self.assertGreater(r.val("position_z", (k0 - 1) / 60), plate.z)
            for f in (sw - 2, sw - 1):
                self.assertAlmostEqual(r.val("position_z", f / 60), plate.z, places=6)
            n += 1
        self.assertGreater(n, 10)

    def test_revealed_parts_are_padded(self):
        pl, _ = self.plan(render=True)
        R = {r.piece["name"]: r for r in self.parts_of(pl)}
        for nm in ("chart.line", "chart.area"):
            L = R[nm].L
            self.assertIn(".pad", os.path.basename(L["src"]))
            with Image.open(L["src"]) as im:
                a = np.asarray(im.convert("RGBA"))[:, :, 3]
            fpx = L["reveal"]["feather"] * L["w"]
            border = int(fpx * im.size[0] / L["w"])
            self.assertEqual(int(a[:, :border].max()), 0)       # the feather band falls on transparent pixels
            self.assertEqual(int(a[:, -border:].max()), 0)
            self.assertEqual(int(a[:border].max()), 0)

    def test_hard_swap(self):
        pl, _ = self.plan(asm={"xfade": 0})
        recs = self.parts_of(pl)
        stages = sorted([r for r in recs if r.piece["kind"] == "stage"], key=lambda r: r.c0)
        plate = next(r for r in recs if r.piece["kind"] == "plate")
        self.assertAlmostEqual(plate.c1, stages[0].c0, places=6)
        self.assertNotIn("in", stages[0].L)

    def test_collapse_off(self):
        pl, _ = self.plan(asm={"collapse": False})
        self.assertFalse([r for r in self.parts_of(pl) if r.piece["kind"] == "stage"])

    # ---- life
    def test_life_phases_never_in_phase(self):
        loops = [{"p": "pulse", "spec": dict(ASM.LIFE["pulse"], p="pulse"), "t0": 40 + i, "period": 26.0} for i in range(4)]
        ASM.phase_offsets(None, loops)
        for i, a in enumerate(loops):
            for b in loops[i + 1:]:
                P_, Q = a["period"], b["period"]
                if abs(P_ - Q) / max(P_, Q) < 0.10:
                    d = (a["t0"] - b["t0"]) % Q
                    self.assertGreaterEqual(min(d, Q - d), 10)

    def test_life_presets_compile(self):
        lanes = [dict(LANES[0], life=[{"p": "pulse", "on": "live"}, {"p": "sway", "on": "title"}]),
                 dict(LANES[1], life=[{"p": "tick", "on": "k1.value"}, {"p": "roll", "on": "k2.value"},
                                      {"p": "creep", "on": "k3.value"}, {"p": "blink", "on": "k1.delta"}]),
                 dict(LANES[2]), dict(LANES[3], life=[{"p": "drain", "on": "bars.bar5"}, {"p": "shimmer", "on": "bars.bar4"},
                                                      {"p": "sweep", "on": "bars.bar3"}]),
                 dict(LANES[4], life=[{"p": "cycle", "on": "team.av*"}, {"p": "scroll", "on": "team.av0"},
                                      {"p": "scale-creep", "on": "team.av1"}])]
        pl, _ = self.plan(lanes=lanes, asm={"life": [{"p": "scale-creep", "on": "hero", "rate": 0.08}]})
        R = {r.piece["name"]: r for r in self.parts_of(pl)}
        self.assertTrue(R["live"].L["keys"])
        self.assertTrue(any("rot" in k["to"] for k in R["title"].L["keys"]))
        self.assertTrue(R["bars.bar4"].L.get("sweep"))
        self.assertIn("pen_mask", R["bars.bar5"].L["set"])
        for nm in ("live", "title", "k1.value", "bars.bar5", "team.av0", "team.av3"):
            self.assertTrue(R[nm].piece["life"], nm)
            self.assertAlmostEqual(R[nm].c1, 150 / 60, places=6)        # live parts never collapse
        cyc = [R[f"team.av{j}"].piece["loops"][0] for j in range(4)]
        for i, a in enumerate(cyc):
            for b in cyc[i + 1:]:
                if abs(a["period"] - b["period"]) / max(a["period"], b["period"]) < 0.10:
                    d = (a["t"] - b["t"]) % b["period"]
                    self.assertGreaterEqual(min(d, b["period"] - d), 10)
        msgs = "\n".join(pl.warn)
        self.assertNotIn("curve conflict", msgs)
        self.assertNotIn("outside the clip", msgs)

    def test_travel_follows_the_line(self):
        pl, _ = self.plan()
        R = {r.piece["name"]: r for r in self.parts_of(pl)}
        tr = R["chart.dot9.travel"]
        xs = [tr.val("position_x", f / 60) for f in range(int(tr.c0 * 60), 149)]
        self.assertGreater(max(xs) - min(xs), 0.15)                     # crosses a good part of the chart

    def test_life_on_a_plain_layer(self):
        extra = [{"id": "chip", "pos": [600, -300], "ui": {"type": "pill", "w": 200, "h": 60, "text": "Live"},
                  "in": {"p": "pop", "t": "4f", "dur": "10f"}, "life": [{"p": "pulse"}, {"p": "sweep", "every": "50f"}]}]
        pl, _ = self.plan(layers_extra=extra)
        r = next(r for r in pl.recs if r.id == "chip")
        self.assertTrue(r.L["keys"])
        self.assertTrue(r.L["sweep"])
        self.assertTrue(r.piece["life"])

    # ---- second wave, counters, validation
    def test_second_wave_and_exact_part_names(self):
        lanes = [dict(LANES[0]), dict(LANES[1]), dict(LANES[2]), dict(LANES[3]), dict(LANES[4]),
                 {"id": "deltas", "groups": ["k1.delta", "k2.delta"], "start": "0f", "steps": [6]}]
        pl, _ = self.plan(lanes=lanes, asm={"second_wave": {"t": "62f", "lanes": ["deltas"]}})
        R = {r.piece["name"]: r for r in self.parts_of(pl)}
        self.assertEqual(R["k1.delta"].piece["lane"], "deltas")
        self.assertEqual(R["k3.delta"].piece["lane"], "kpis")
        self.assertEqual(round(R["k1.delta"].c0 * 60), 4 + 62)
        self.assertEqual(round(R["k2.delta"].c0 * 60), 4 + 62 + 6)

    def test_count_lane_makes_counter_layers(self):
        spec = {"type": "card", "w": CW, "h": CH, "items": [{"t": "text", "name": "k1.value", "text": "1,284"},
                                                            {"t": "text", "name": "k2.value", "text": "92%"},
                                                            {"t": "text", "name": "k3.value", "text": "36h"}]}
        lanes = [dict(LANES[0]), dict(LANES[1], count={"style": "ramp-creep"}), dict(LANES[2]), dict(LANES[3]), dict(LANES[4])]
        pl, _ = self.plan(lanes=lanes, hero_extra={"ui": spec})
        ctr = [r for r in self.parts_of(pl) if r.kind == "text"]
        self.assertTrue(ctr)
        self.assertTrue(all(r.piece["life"] for r in ctr))
        self.assertTrue(any(r.L.get("text", "").endswith("%") for r in ctr))

    def test_validation_warnings(self):
        lanes = [{"id": "a", "groups": ["title", "sub"], "start": "0f", "steps": [2]},
                 {"id": "b", "groups": ["k1", "k2", "k3"], "start": "20f"},
                 {"id": "c", "groups": ["chart"], "start": "40f"},
                 {"id": "d", "groups": ["nothing*"], "start": "44f"}]
        pl, _ = self.plan(lanes=lanes)
        msgs = "\n".join(pl.warn)
        self.assertIn("first 3 lanes start over", msgs)
        self.assertIn("< min_step", msgs)
        self.assertIn("matches no part group", msgs)
        self.assertIn("in no lane", msgs)
        R = {r.piece["name"]: r for r in self.parts_of(pl)}
        self.assertGreaterEqual(round(R["sub"].c0 * 60) - round(R["title"].c0 * 60), 4)

    def test_random_order_is_deterministic(self):
        lanes = [dict(LANES[0]), dict(LANES[1], order="random:7", per_frame=[1, 2]), dict(LANES[2]), dict(LANES[3]), dict(LANES[4])]
        a, _ = self.plan(lanes=lanes)
        b, _ = self.plan(lanes=lanes)
        fa = {r.piece["name"]: round(r.c0 * 60) for r in self.parts_of(a)}
        fb = {r.piece["name"]: round(r.c0 * 60) for r in self.parts_of(b)}
        self.assertEqual(fa, fb)

    def test_auto_lanes_without_lane_list(self):
        pl, _ = self.plan(lanes=[])
        lanes = {r.piece["lane"] for r in self.parts_of(pl) if r.piece["kind"] not in ("plate", "stage")}
        self.assertGreaterEqual(len(lanes), 3)

    # ---- pure helpers
    def test_snap_collisions(self):
        ps = [{"t": 10, "kind": "label"}, {"t": 11, "kind": "label"}, {"t": 11, "kind": "chip"}, {"t": 20, "kind": "dot"},
              {"t": 21, "kind": "icon"}]
        ASM.snap_collisions(ps, 2)
        ts = sorted({p["t"] for p in ps})
        self.assertTrue(all(b - a >= 2 for a, b in zip(ts, ts[1:])), ts)
        self.assertEqual(ps[1]["t"], 10)          # same kind snaps back

    def test_canon_kind(self):
        self.assertEqual(ASM.canon_kind({"kind": "area_chart.line", "name": "dash.chart.line"}), "line")
        self.assertEqual(ASM.canon_kind({"kind": "bars", "name": "dash.bars.bar3.body"}), "bar")
        self.assertEqual(ASM.canon_kind({"kind": "bars", "name": "dash.bars.bar3.cap"}), "cap")
        self.assertEqual(ASM.canon_kind({"kind": "avatar_stack", "name": "dash.team.av2"}), "avatar")
        self.assertEqual(ASM.canon_kind({"kind": "kpi", "name": "dash.k1.delta"}), "chip")
        self.assertEqual(ASM.canon_kind({"kind": "tabs", "name": "dash.tabs.ind"}), "ind")
        self.assertEqual(ASM.canon_kind({"kind": "glow", "name": "dash.title.fx"}), "grid")      # explode text fx: fade

    def test_translucent_fade_keeps_coverage(self):
        # integration v3: a translucent part (core alpha a) fades out under its stage (opacity t, linear) on the
        # FADE_FIT curve; the composite coverage t a + (1 - t a) u a stays a (no doubling bump, no step at the cut)
        for a in (0.2, 0.35, 0.5, 0.6, 0.8, 0.9):
            c = ASM._fade_curve(a)
            for t in np.linspace(0, 1, 11):
                u = 1 - P.bezier_y(c, t)
                cov = t * a + (1 - t * a) * u * a
                self.assertLess(abs(cov - a), 0.02, (a, t))
        self.assertEqual(ASM._fade_curve(0.05), "linear")

    def test_key_time_never_past_the_clip_end(self):
        # integration v3: a fade key that ends on the cut of a 64 f clip rounded to 1.066667 > 1.0666666666666667;
        # AstraCut's validation rejected the whole set batch and the runner replayed it one command at a time
        d = 64 / 60
        self.assertLessEqual(P.key_time(d, d), d)
        self.assertAlmostEqual(P.key_time(d, d), d, places=5)
        self.assertEqual(P.key_time(0.5, d), 0.5)
        for n in range(1, 400):
            dur = n / 60
            self.assertLessEqual(P.key_time(dur, dur), dur)

    def test_core_rows_of_a_glow_bar(self):
        # integration v3: the grow anchor / cap travel use the opaque core, not the PNG's glow pad
        d = Path(self.tmp.name)
        im = Image.new("RGBA", (40, 200), (0, 0, 0, 0))
        im.paste(Image.new("RGBA", (40, 200), (120, 90, 255, 60)), (0, 0))                  # glow pad, alpha 60
        im.paste(Image.new("RGBA", (20, 120), (120, 90, 255, 255)), (10, 30))               # core rows 30-149
        im.save(d / "bar.png")
        p = {"path": str(d / "bar.png"), "h": 100.0}                                          # display px (k 0.5)
        pt, pb = ASM._core_rows(p)
        self.assertAlmostEqual(pt, 15.0, places=6)
        self.assertAlmostEqual(pb, 25.0, places=6)

    def test_v2_plan_still_compiles(self):
        v2 = Path(Path.home() / "AppData/Local/Temp/claude/s/182219105483/scratchpad/v2/demo/taskloop-v2.plan.json")
        if not v2.exists():
            self.skipTest("v2 demo plan not on this machine")
        pl = P.Plan(str(v2), out_dir=self.tmp.name)
        with contextlib.redirect_stdout(io.StringIO()):
            P.compile_plan(pl, render=False)
        self.assertTrue(pl.recs)


if __name__ == "__main__":
    unittest.main()
