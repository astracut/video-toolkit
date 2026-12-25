"""Tests for ui.explode (EXPLODE: a card spec -> exact, cropped part PNGs + NAME.parts.json), spec gap2 §4.9 test 7.
No AstraCut: ui.py only (Pillow + numpy)."""
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

SKILL = Path(__file__).resolve().parents[1] / "skills" / "astracut-saas-motion"
sys.path.insert(0, str(SKILL / "scripts"))
import ui  # noqa: E402

FIELDS = ("name", "kind", "group", "item", "order", "path", "w", "off", "box", "anchor", "x_frac")
# registered drawers whose example must split into more than one part at depth "deep"
MULTI = {"bars", "bar_chart", "area_chart", "sparkline", "avatar_stack", "kpi", "table", "rows", "kanban_col", "tabs", "toggle", "progress",
         "donut", "progress_ring", "checkbox", "input", "toast"}


def rgba(path):
    with Image.open(path) as im:
        return np.asarray(im.convert("RGBA"))


def card(items, w=280, h=170, theme="dark", **kw):
    d = {"type": "card", "w": w, "h": h, "radius": 20, "theme": theme, "items": items}
    d.update(kw)
    return d


def example(t):
    if t == "rows":
        return [dict(it, t="rows") if it.get("t") == "table" else it for it in ui.EXAMPLES["items"]["table"]]
    return json.loads(json.dumps(ui.EXAMPLES["items"][t]))


class ExplodeCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.n = 0

    def tearDown(self):
        self.tmp.cleanup()

    def run_explode(self, spec, **kw):
        self.n += 1
        out = os.path.join(self.tmp.name, f"x{self.n}")
        kw.setdefault("name", "c")
        return ui.explode(spec, out, **kw)

    def assert_exact(self, res, label=""):
        v = res["verify"]
        self.assertLess(v["mean"], ui.VERIFY_MEAN, f"{label} verify {v}")
        self.assertLessEqual(v["p99"], ui.VERIFY_P99, f"{label} verify {v}")
        self.assertEqual(res["residue"]["failed"], [], label)
        self.assertTrue(res["ok"], f"{label} {res['errors']}")
        for p in res["parts"]:
            self.assertIn(p["kind"], ui.EXPLODE_KINDS, f"{label} {p['name']}")


class TestExplodeExact(ExplodeCase):
    """§4.9 test 7: for every registered item type, plate + parts composited == the one-piece render
    (mean < 0.1/255, p99 <= 2) and every part passes the residue check (alpha bbox <= 1.5x geometry, <= 0.5 % outside)."""

    def test_explode_exact(self):
        types = sorted(ui.ITEMS)
        self.assertIn("rows", types)
        for t in types:
            for depth, scale in (("deep", 2), ("item", 1)):
                with self.subTest(t=t, depth=depth):
                    res = self.run_explode(card(example(t)), depth=depth, scale=scale)
                    self.assert_exact(res, f"{t}/{depth}")
                    parts = res["parts"][1:]
                    self.assertGreater(len(parts) + len(res["kept"]), 0, t)
                    if depth == "deep" and t in MULTI:
                        subs = [p for p in parts if p.get("sub")]
                        self.assertGreater(len(subs), 1, f"{t}: deep gave {[p['name'] for p in parts]}")

    def test_explode_exact_light(self):
        for t in ("kpi", "area_chart", "bars", "table", "toast", "checkbox", "donut", "tabs", "input"):
            with self.subTest(t=t):
                self.assert_exact(self.run_explode(card(example(t), theme="light"), depth="deep"), t)

    def test_standalone_items(self):
        """An item type as the part type: its own plate (toast plate, KPI tile, tracks) goes to NAME.plate.png."""
        cases = {"toast": {"type": "toast", "title": "Task completed", "sub": "3 left", "w": 460, "h": 96},
                 "kpi": {"type": "kpi", "label": "Revenue", "value": "$48,920", "delta": "+12%", "spark": [1, 3, 2, 5, 4, 6]},
                 "toggle": {"type": "toggle", "on": True},
                 "progress_ring": {"type": "progress_ring", "d": 150, "width": 16, "value": 0.25, "label": "1/4"},
                 "checkbox": {"type": "checkbox", "size": 56, "state": "on", "label": "Ship it", "done": "strike"}}
        for t, sp in cases.items():
            with self.subTest(t=t):
                res = self.run_explode(sp, depth="deep")
                self.assert_exact(res, t)
                if t in ("toast", "kpi", "toggle", "progress_ring"):
                    self.assertTrue(res["kept"], f"{t}: its base sub-part should go to the plate")
                self.assertTrue(all(p["group"] == t for p in res["parts"][1:]), t)

    def test_text_split(self):
        res = self.run_explode({"type": "text", "text": "Plan less. Ship more.", "size": 96, "font": "Inter Bold"}, depth="deep")
        self.assert_exact(res, "words")
        names = [p["name"] for p in res["parts"][1:]]
        self.assertEqual(names, ["text.w0", "text.w1", "text.w2", "text.w3"])
        self.assertEqual([p["text"] for p in res["parts"][1:]], ["Plan", "less.", "Ship", "more."])
        self.assertTrue(all(p["kind"] == "word" for p in res["parts"][1:]))
        xs = [p["box"][0] for p in res["parts"][1:]]
        self.assertEqual(xs, sorted(xs))
        res = self.run_explode({"type": "text", "text": "Ship", "size": 120, "split": "chars", "glow": {"color": "#7C5CFF", "blur": 20}})
        self.assert_exact(res, "chars")
        self.assertEqual([p["name"] for p in res["parts"][1:]], ["text.fx", "text.c0", "text.c1", "text.c2", "text.c3"])
        self.assertEqual(res["parts"][1]["kind"], "glow")
        # a card title splits into words at depth deep (>= 2 words, size >= 36); labels stay whole
        res = self.run_explode(card([{"t": "text", "id": "title", "x": 20, "y": 20, "text": "Weekly overview", "size": 40},
                                     {"t": "text", "id": "sub", "x": 20, "y": 90, "text": "Updated just now", "size": 16, "fill": "fg2"}],
                                    w=420), depth="deep")
        self.assert_exact(res, "title")
        self.assertEqual([p["name"] for p in res["parts"][1:]], ["title.w0", "title.w1", "sub"])
        self.assertEqual(res["parts"][3]["kind"], "label")

    def test_bar_caps_and_chart_parts(self):
        """Bars split into a body and a rounded cap at an integer PNG row (no flat cut tops); the chart line, area
        and dots are separate parts with x_frac, and no dot carries a ghost of the line (C9)."""
        res = self.run_explode(card([{"t": "bars", "id": "bars", "x": 20, "y": 20, "w": 240, "h": 120, "values": [0.4, 0.8, 0.6, 1.0],
                                      "r": 10}]), depth="deep")
        self.assert_exact(res, "bars")
        names = {p["name"] for p in res["parts"]}
        self.assertTrue({"bars.bar0.body", "bars.bar0.cap", "bars.bar3.cap"} <= names, names)
        caps = [p for p in res["parts"] if p["name"].endswith(".cap")]
        self.assertTrue(all(p["kind"] == "bar" for p in caps))
        self.assertEqual([p["x_frac"] for p in caps], sorted(p["x_frac"] for p in caps))
        res = self.run_explode(card([{"t": "area_chart", "id": "chart", "x": 20, "y": 20, "w": 360, "h": 160,
                                      "values": [3, 4, 3.6, 5, 4.6, 6, 7], "dots": "all"}], w=400, h=200), depth="deep")
        self.assert_exact(res, "area")
        by = {p["name"]: p for p in res["parts"]}
        self.assertIn("chart.line", by)
        self.assertIn("chart.area", by)
        dots = [p for p in res["parts"] if p["kind"] == "dot"]
        self.assertTrue(dots)
        line_w = by["chart.line"]["w"]
        for d in dots:
            self.assertLess(d["w"], 0.3 * line_w, f"{d['name']} w {d['w']} vs line {line_w}: ghost residue")
            self.assertIsNotNone(d["x_frac"])

    def test_table_rows(self):
        """Tables split per cell (row{r}.c{c}[.media]) or, with "explode": "rows", per row; rows carry y_frac, not x_frac."""
        its = example("table")
        res = self.run_explode(card(its, w=420, h=220), depth="deep")
        self.assert_exact(res, "cells")
        cells = [p for p in res["parts"][1:] if ".c" in p["name"]]
        self.assertTrue(cells)
        self.assertTrue(all(p["x_frac"] is None and p.get("y_frac") is not None for p in cells))
        its = [dict(it, explode="rows") for it in its]
        res = self.run_explode(card(its, w=420, h=220), depth="deep")
        self.assert_exact(res, "rows")
        rows = [p["sub"] for p in res["parts"][1:] if p["sub"] and p["sub"].startswith("row")]
        self.assertTrue(rows)
        self.assertTrue(all("." not in r for r in rows), rows)
        self.assertEqual(len(rows), len(set(rows)))

    def test_panels_recurse(self):
        """Panel bodies stay on the plate (frames: plate) and their children become parts named <panel>.<item>;
        "frames": "part" makes the body a "frame" part instead."""
        spec = card([{"t": "panel", "id": "side", "x": 10, "y": 10, "w": 120, "h": 150, "items": [
            {"t": "icon", "x": 12, "y": 12, "name": "home", "size": 24},
            {"t": "text", "x": 44, "y": 14, "text": "Home", "size": 18}]},
            {"t": "panel", "id": "main", "x": 140, "y": 10, "w": 130, "h": 150, "clip": True, "items": [
                {"t": "progress", "x": 10, "y": 60, "w": 110, "h": 12, "value": 0.6}]}])
        res = self.run_explode(spec, depth="deep")
        self.assert_exact(res, "panels")
        names = [p["name"] for p in res["parts"][1:]]
        self.assertEqual(names, ["side.icon0", "side.text1", "main.progress0.track", "main.progress0.fill"])
        self.assertIn("side.body", res["kept"])
        self.assertEqual(res["parts"][1]["parent"], "side")
        self.assertEqual(res["parts"][1]["anchor"], [22.0, 22.0])
        spec["explode"] = {"frames": "part"}
        res = self.run_explode(spec, depth="item")
        self.assert_exact(res, "frames part")
        self.assertEqual([p["kind"] for p in res["parts"][1:3]], ["frame", "icon"])

    def test_screen_and_pill(self):
        res = self.run_explode({"type": "pill", "w": 330, "h": 84, "text": "+38% this week", "icon": "trend", "size": 30,
                                "fill": "#0F2A22F2", "split": "words"}, depth="deep")
        self.assert_exact(res, "pill")
        self.assertEqual([p["name"] for p in res["parts"][1:]], ["icon", "label.w0", "label.w1", "label.w2"])
        res = self.run_explode({"type": "screen", "preset": "tasks", "w": 960, "h": 600, "theme": "dark"}, depth="item", scale=1)
        self.assert_exact(res, "screen")
        self.assertGreater(len(res["parts"]), 10)

    def test_glass_card(self):
        res = self.run_explode(card(example("kpi"), glass=True, fill="#FFFFFF1F"), depth="deep")
        self.assert_exact(res, "glass")
        self.assertTrue({"matte", "rim", "fill", "content", "shadow"} <= set(res["plate_extra"]))


class TestExplodeContract(ExplodeCase):
    """parts.json schema (the assemble contract, gap2 tools §4.2) + crop, stages, keep / merge / group, cache, CLI."""

    def test_parts_json_schema(self):
        spec = card([{"t": "text", "id": "title", "x": 20, "y": 16, "text": "Weekly overview", "size": 38},
                     {"t": "kpi", "id": "k1", "x": 20, "y": 70, "w": 200, "h": 120, "label": "Revenue", "value": "$48,920",
                      "delta": "+12%"},
                     {"t": "area_chart", "id": "chart", "x": 240, "y": 70, "w": 220, "h": 120, "values": [2, 3, 2.5, 4, 3.6, 5]},
                     {"t": "divider", "x": 20, "y": 200, "w": 440},
                     {"t": "avatar_stack", "id": "team", "x": 20, "y": 210, "d": 32, "n": 3}], w=480, h=260)
        res = self.run_explode(spec, depth="deep", stages=True, crop_pad=2)
        self.assert_exact(res, "schema")
        with open(os.path.join(os.path.dirname(res["plate"]), "c.parts.json"), encoding="utf-8") as fh:
            doc = json.load(fh)
        self.assertEqual(doc["parts"], res["parts"])
        for key in ("version", "name", "display", "canvas_pad", "origin", "scale", "px", "crop_pad", "one_piece", "plate", "verify",
                    "residue", "ok", "errors", "warnings", "kept", "parts", "groups", "stages", "hash"):
            self.assertIn(key, doc)
        W, H = doc["display"]
        k = doc["scale"]
        ref = rgba(doc["one_piece"])
        self.assertEqual([ref.shape[1], ref.shape[0]], doc["px"])
        plate = doc["parts"][0]
        self.assertEqual((plate["name"], plate["kind"], plate["group"], plate["order"], plate["off"]), ("plate", "plate", "plate", 0, [0.0, 0.0]))
        self.assertEqual(rgba(plate["path"]).shape, ref.shape)
        self.assertIn("divider3", doc["kept"])
        names = set()
        for i, p in enumerate(doc["parts"]):
            for f in FIELDS:
                self.assertIn(f, p, p["name"])
            self.assertEqual(p["order"], i)
            self.assertNotIn(p["name"], names)
            names.add(p["name"])
            self.assertTrue(os.path.exists(p["path"]))
            self.assertTrue(os.path.basename(p["path"]).startswith("c."))
            with Image.open(p["path"]) as im:
                size = im.size
            self.assertEqual(list(size), p["px"])
            self.assertAlmostEqual(p["w"], size[0] / k, places=2)
            self.assertIsInstance(p["off"], list)
            self.assertEqual(len(p["box"]), 4)
            self.assertEqual(len(p["anchor"]), 2)
            if i == 0:
                continue
            self.assertIn(p["kind"], ui.EXPLODE_KINDS)
            self.assertIsInstance(p["item"], int)
            self.assertTrue(p["name"] == p["group"] or p["name"].startswith(p["group"] + "."), p["name"])
            b = p["box"]
            # off = part centre - NAME.png centre (= container centre); box = container px
            self.assertAlmostEqual(p["off"][0], (b[0] + b[2]) / 2 + doc["origin"][0] - W / 2, places=2)
            self.assertAlmostEqual(p["off"][1], (b[1] + b[3]) / 2 + doc["origin"][1] - H / 2, places=2)
            self.assertAlmostEqual(b[2] - b[0], p["w"], places=2)
            if p["x_frac"] is not None:
                self.assertTrue(0.0 <= p["x_frac"] <= 1.0)
            self.assertIsInstance(p["read"], int)
        groups = [g["group"] for g in doc["groups"]]
        self.assertEqual(groups[:2], ["title", "k1"])
        self.assertEqual(sorted(groups), sorted({p["group"] for p in doc["parts"][1:]}))
        # stages: cumulative composites in reading order; the last one equals the one-piece render
        self.assertEqual(len(doc["stages"]), len(groups))
        self.assertEqual(doc["stages"][-1]["cum_groups"], groups)
        last = rgba(doc["stages"][-1]["path"])
        d = ui._diff_stats(last, ref)
        self.assertLess(d["mean"], ui.VERIFY_MEAN)
        first = rgba(doc["stages"][0]["path"])
        plate_im = rgba(plate["path"])
        self.assertGreater(int(np.abs(first.astype(int) - plate_im.astype(int)).sum()), 0)    # stage 1 = plate + "title"
        self.assertGreater(int(np.abs(first.astype(int) - last.astype(int)).sum()), 0)

    def test_crop_pad(self):
        spec = card([{"t": "badge", "x": 100, "y": 70, "text": "New", "h": 28}])
        a = self.run_explode(spec, crop_pad=0)["parts"][1]
        b = self.run_explode(spec, crop_pad=4)["parts"][1]
        self.assertEqual(b["px"][0] - a["px"][0], 8)
        self.assertEqual(b["px"][1] - a["px"][1], 8)
        self.assertAlmostEqual(a["off"][0], b["off"][0], places=3)
        al = rgba(a["path"])[..., 3]
        self.assertTrue(al[0].any() and al[-1].any() and al[:, 0].any() and al[:, -1].any())   # tight alpha bbox

    def test_keep_merge_group_minarea(self):
        # a kept item must sit below the parts it overlaps (it is drawn on the plate): put it first
        spec = card([{"t": "badge", "id": "tag", "x": 200, "y": 130, "text": "New", "h": 24}] + example("kpi"))
        spec["explode"] = {"depth": "deep", "keep": ["tag"], "merge": [["kpi1.label", "kpi1.value"]], "group": {"kpi1.spark": "spark"}}
        res = self.run_explode(spec)
        self.assert_exact(res, "cfg")
        names = [p["name"] for p in res["parts"][1:]]
        self.assertIn("tag", res["kept"])
        self.assertNotIn("tag", names)
        self.assertIn("kpi1.label", names)
        self.assertNotIn("kpi1.value", names)
        merged = next(p for p in res["parts"] if p["name"] == "kpi1.label")
        self.assertEqual(merged["merged"], ["kpi1.label", "kpi1.value"])
        self.assertEqual(next(p for p in res["parts"] if p["name"] == "kpi1.spark")["group"], "spark")
        res = self.run_explode(card([{"t": "circle", "x": 20, "y": 20, "d": 4, "fill": "#fff"},
                                     {"t": "rect", "x": 100, "y": 20, "w": 60, "h": 40, "r": 8, "fill": "accent"}]),
                               depth="item")
        res2 = self.run_explode(dict(card([{"t": "circle", "x": 20, "y": 20, "d": 4, "fill": "#fff"},
                                           {"t": "rect", "x": 100, "y": 20, "w": 60, "h": 40, "r": 8, "fill": "accent"}]),
                                     explode={"min_area": 100}), depth="item")
        self.assertEqual(len(res["parts"]) - 1, 2)
        self.assertEqual([p["name"] for p in res2["parts"][1:]], ["rect1"])
        self.assert_exact(res2, "min_area")

    def test_residue_check_catches_ghosts(self):
        """A drawer that leaks a faint stroke outside its own geometry (the C9 ghost line) fails the residue check."""
        orig = ui.ITEMS["sparkline"]

        def leaky(cv, it, ctx, ox, oy):
            orig(cv, it, ctx, ox, oy)
            ui.d_rrect(cv, (ox + 2, oy + 150, ox + 270, oy + 152), 1, "#FFFFFF10")   # faint full-width line elsewhere
        ui.ITEMS["sparkline"] = leaky
        try:
            res = self.run_explode(card([{"t": "sparkline", "x": 20, "y": 20, "w": 120, "h": 40, "values": [1, 3, 2, 4]}]))
        finally:
            ui.ITEMS["sparkline"] = orig
        self.assertFalse(res["ok"])
        self.assertTrue(res["residue"]["failed"])
        self.assertLess(res["verify"]["mean"], ui.VERIFY_MEAN)   # the composite is still exact: only the residue check sees it
        with self.assertRaises(ValueError):
            ui.ITEMS["sparkline"] = leaky
            try:
                self.run_explode(card([{"t": "sparkline", "x": 20, "y": 20, "w": 120, "h": 40, "values": [1, 3, 2, 4]}]), strict=True)
            finally:
                ui.ITEMS["sparkline"] = orig

    def test_verify_catches_kept_item_above_a_part(self):
        spec = card([{"t": "rect", "id": "a", "x": 40, "y": 40, "w": 100, "h": 60, "fill": "#FF0000"},
                     {"t": "rect", "id": "b", "x": 80, "y": 60, "w": 100, "h": 60, "fill": "#00FF00", "explode": "keep"}])
        res = self.run_explode(spec)
        self.assertFalse(res["verify"]["ok"])
        self.assertFalse(res["ok"])

    def test_normal_render_unchanged_by_hooks(self):
        """Draw hooks are inert without it["_only"]: render() equals a plain draw of the same items."""
        spec = card(example("area_chart"))
        info = ui.render(spec, os.path.join(self.tmp.name, "a.png"))
        res = self.run_explode(spec, depth="deep")
        a = rgba(info["path"])
        b = rgba(res["one_piece"])
        self.assertTrue(np.array_equal(a, b))
        self.assertEqual(info["scale"], res["scale"])

    def test_cache_and_cli(self):
        spec = card(example("badge"))
        a = self.run_explode(spec, cache=True, name="cc")
        out = os.path.dirname(a["plate"])
        b = ui.explode(spec, out, name="cc", cache=True)
        self.assertTrue(b.get("cached"))
        self.assertEqual(a["hash"], b["hash"])
        jp = os.path.join(self.tmp.name, "spec.json")
        with open(jp, "w", encoding="utf-8") as fh:
            json.dump(card(example("tabs")), fh)
        od = os.path.join(self.tmp.name, "cli")
        r = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SKILL / "scripts" / "ui.py"), "explode", jp, od, "--depth", "deep",
                            "--name", "tabs", "--stages", "rows", "--crop-pad", "3"], capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(od, "tabs.parts.json"), encoding="utf-8") as fh:
            doc = json.load(fh)
        self.assertEqual(doc["crop_pad"], 3)
        self.assertTrue(doc["stages"])
        self.assertTrue(any(p["name"].endswith(".ind") for p in doc["parts"]))
        self.assertTrue(os.path.exists(os.path.join(od, "tabs.png")) and os.path.exists(os.path.join(od, "tabs.plate.png")))

    def test_errors(self):
        with self.assertRaises(ValueError):
            self.run_explode({"type": "cursor"})
        with self.assertRaises(ValueError):
            self.run_explode(card([]), depth="rows")
        res = self.run_explode(card([], opacity=0.5, defocus=2))
        self.assertTrue(any("opacity" in w for w in res["warnings"]))
        self.assertTrue(any("defocus" in w for w in res["warnings"]))
        self.assertEqual(len(res["parts"]), 1)


def content_pads(path):
    """(left, right) display px between an opaque black pill's edges and its white content ink (rows of the pill)."""
    with Image.open(path) as im:
        a = np.asarray(im.convert("RGBA")).astype(np.float32)
    pill = a[..., 3] > 128
    xs = np.flatnonzero(pill.any(0))
    ink = pill & (a[..., :3].max(-1) > 128)
    xi = np.flatnonzero(ink.any(0))
    return float(xi[0] - xs[0]), float(xs[-1] - xi[-1])


class TestUiArt(ExplodeCase):
    """r10 art fixes: pill content centred by its ink (chips, buttons with a leading or trailing icon, dot, tracking),
    a forward arrow after the label, pill_w hugs the content; every bokeh disc at least `soft` x r soft."""

    def render_pill(self, **kw):
        spec = dict({"type": "pill", "h": 84, "size": 32, "fill": "#000000", "color": "#FFFFFF"}, **kw)
        self.n += 1
        info = ui.render(spec, os.path.join(self.tmp.name, f"p{self.n}.png"), scale=2)
        lp, rp = content_pads(info["path"])
        k = info["px"][0] / info["display"][0]
        return lp / k, rp / k

    def test_pill_padding_symmetric(self):
        cases = [dict(w=302, text="Automations", icon="bolt"), dict(w=194, text="Tasks", icon="check"),          # chips
                 dict(w=380, h=96, size=36, text="Start free", icon="arrow_right"),                            # CTA, trailing
                 dict(w=240, h=58, size=19, text="Get started", icon="arrow_right"),
                 dict(w=260, h=64, size=21, text="+1,204 today", icon="heart_fill"),
                 dict(w=220, h=56, size=20, text="Get started", icon_dot="#FFFFFF"),                            # was 6.5 px off
                 dict(w=300, h=60, size=24, text="Tracked", tracking=20),                                       # was 14 px off
                 dict(w=120, h=60, icon="plus")]                                                                # icon only
        for c in cases:
            lp, rp = self.render_pill(**c)
            self.assertLessEqual(abs(lp - rp), 2.0, f"{c}: left {lp} right {rp}")

    def test_pill_trailing_arrow_and_layout(self):
        L = ui.pill_layout({"type": "pill", "w": 380, "h": 96, "size": 36, "text": "Start free", "icon": "arrow_right"})
        self.assertEqual(L["side"], "right")
        self.assertGreater(L["icon"]["x"], L["label"]["x"] + L["label"]["w"])
        self.assertAlmostEqual(L["pad"][0], L["pad"][1], places=3)
        L = ui.pill_layout({"type": "pill", "w": 380, "h": 96, "size": 36, "text": "Start free", "icon": "arrow_right", "icon_side": "left"})
        self.assertLess(L["icon"]["x"], L["label"]["x"])
        L = ui.pill_layout({"type": "pill", "w": 302, "h": 84, "size": 32, "text": "Automations", "icon": "bolt"})
        self.assertEqual(L["side"], "left")
        # the explode parts sit where pill_layout says (a separately animated icon lands on the one-piece icon)
        res = self.run_explode({"type": "pill", "w": 380, "h": 96, "size": 36, "text": "Start free", "icon": "arrow_right",
                                "fill": "#101018"}, depth="item")
        self.assert_exact(res, "pill trailing")
        names = [p["name"] for p in res["parts"][1:]]
        self.assertEqual(names, ["icon", "label"])
        # "icon_draw": false keeps the icon's room: only the icon box differs from the full pill (arrow nudged as a layer)
        spec = {"type": "pill", "w": 380, "h": 96, "size": 36, "text": "Start free", "icon": "arrow_right", "fill": "#000000"}
        a = ui.render(spec, os.path.join(self.tmp.name, "full.png"), scale=2)
        b = ui.render(dict(spec, icon_draw=False), os.path.join(self.tmp.name, "noicon.png"), scale=2)
        d = np.abs(rgba(a["path"]).astype(int) - rgba(b["path"]).astype(int)).max(-1)
        xs = np.flatnonzero(d.max(0) > 0) / 2 - a["pad"]
        L = ui.pill_layout(spec)
        self.assertGreaterEqual(xs.min(), L["icon"]["x"] - 1)
        self.assertLessEqual(xs.max(), L["icon"]["x"] + L["icon"]["size"] + 1)
        # a native plan text label at label["plan_size"] has the pill label's advance (plan size = line box, not em)
        import plan as P
        L = ui.pill_layout({"type": "pill", "w": 302, "h": 84, "size": 32, "font": "Inter Medium", "text": "Automations", "icon": "bolt"})
        adv = P.text_adv({"kind": "text", "text": "Automations", "font": "Inter Medium", "size": L["label"]["plan_size"]}, "Automations")
        self.assertAlmostEqual(adv, L["label"]["w"], delta=0.5)

    def test_pill_w_hugs(self):
        for text, icon, pad in (("Automations", "bolt", 30), ("Docs", "list", 30), ("Start free", "arrow_right", None)):
            spec = {"type": "pill", "h": 84, "size": 32, "text": text, "icon": icon}
            w = ui.pill_w(spec, pad)
            lp, rp = self.render_pill(w=w, text=text, icon=icon)
            want = 84 * ui.PILL_PAD if pad is None else pad
            self.assertLessEqual(abs(lp - want), 2.0, f"{text}: left {lp} want {want}")
            self.assertLessEqual(abs(rp - want), 2.0, f"{text}: right {rp} want {want}")

    def test_bokeh_discs_share_softness(self):
        spec = {"type": "bokeh", "w": 900, "h": 500, "levels": 3, "n": 15, "seed": 4, "size": [30, 70],
                "colors": ["#FFFFFF"], "opacity": [0.7, 0.7]}
        info = ui.render(spec, os.path.join(self.tmp.name, "bk.png"))
        discs = info["discs"]
        self.assertEqual(len(discs), 15)
        floor = 0.14
        checked = 0
        for d in discs:
            self.assertGreaterEqual(d["sigma"] + 0.02, floor * d["r"], d)     # both rounded in "discs"
            others = [e for e in discs if e is not d and e["level"] == d["level"]]
            if any(math.hypot(e["x"] - d["x"], e["y"] - d["y"]) < d["r"] + e["r"] + 3 * (d["sigma"] + e["sigma"]) for e in others):
                continue
            # rendered edge: 90 % -> 10 % of the profile peak, measured outward along the disc's row
            a = rgba(info[f"b{d['level']}"])[..., 3].astype(np.float32)
            row = a[int(round(d["y"])), int(round(d["x"])):int(round(d["x"] + d["r"] + 4 * d["sigma"]))]
            pk = int(np.argmax(row))
            tail = row[pk:]
            x90 = pk + int(np.argmax(tail < 0.9 * row[pk]))
            x10 = pk + int(np.argmax(tail < 0.1 * row[pk]))
            self.assertGreaterEqual((x10 - x90) / d["r"], 0.25, f"hard edge {d}: 90-10 % over {x10 - x90} px")
            checked += 1
        self.assertGreaterEqual(checked, 4)
        self.assertTrue(any(d["level"] == 0 for d in discs if d["sigma"] > spec.get("blur", [1.5])[0]))
        # inset: no disc (or its blur) is cut by the canvas edge
        for lv in ("b0", "b1", "b2"):
            a = rgba(info[lv])[..., 3]
            self.assertLessEqual(max(a[0].max(), a[-1].max(), a[:, 0].max(), a[:, -1].max()), 3, lv)


if __name__ == "__main__":
    unittest.main()
