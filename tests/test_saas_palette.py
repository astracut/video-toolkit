"""Tests for skills/astracut-saas-motion/scripts/palette.py (reference palette -> theme -> off-palette check).
Synthetic images with known colours; no AstraCut, no rendering. The real Lethal Company screenshots are used when
they exist on this machine (skipped otherwise)."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

SKILL = Path(__file__).resolve().parents[1] / "skills" / "astracut-saas-motion"
sys.path.insert(0, str(SKILL / "scripts"))
import palette as PAL  # noqa: E402
import ui  # noqa: E402

LC_DIR = Path(Path.home() / "ego/lc-palette-20261220")

BASE = ["#121014", "#2E2A26", "#5A4E44", "#8C8A86", "#D8D0C4"]
ACCENTS = {"red": "#E03C3C", "blue": "#2E9BE8"}


def synthetic(path, base=BASE, accents=ACCENTS, size=(480, 270), noise=2.0, page=None, seed=3):
    """Vertical bands of the base colours (big areas) + two accent rectangles (~3 % each), light RGB noise.
    page = hex: put the picture inside a flat viewer page (72 px top/bottom, 40 px left/right)."""
    W, H = size
    a = np.zeros((H, W, 3), float)
    bw = W // len(base)
    for i, c in enumerate(base):
        a[:, i * bw:(i + 1) * bw if i < len(base) - 1 else W] = PAL.hex_rgb(c)[:3]
    for j, c in enumerate(accents.values()):
        x0 = 40 + j * 220
        a[100:160, x0:x0 + 70] = PAL.hex_rgb(c)[:3]
    a += np.random.default_rng(seed).normal(0, noise, a.shape)
    img = Image.fromarray(np.clip(np.round(a), 0, 255).astype(np.uint8))
    if page:
        P = Image.new("RGB", (W + 80, H + 144), PAL.hex_rgb(page)[:3])
        P.paste(img, (40, 72))
        img = P
    img.save(path)
    return path


def nearest(hx, hexes):
    return min(PAL.de_hex(hx, h) for h in hexes)


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()


class ColourMath(unittest.TestCase):
    def test_de2000_sharma_reference_pairs(self):
        # Sharma, Wu, Dalal (2005) test data
        pairs = [((50, 2.6772, -79.7751), (50, 0, -82.7485), 2.0425),
                 ((50, 3.1571, -77.2803), (50, 0, -82.7485), 2.8615),
                 ((50, 0, 0), (50, -1, 2), 2.3669),
                 ((50, 2.5, 0), (73, 25, -18), 27.1492),
                 ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644)]
        for l1, l2, want in pairs:
            self.assertAlmostEqual(float(PAL.de2000(l1, l2)), want, places=3)
            self.assertAlmostEqual(float(PAL.de2000(l2, l1)), want, places=3)

    def test_lab_round_trip_and_contrast(self):
        for h in ("#000000", "#FFFFFF", "#E03C3C", "#2E9BE8", "#5A4E44"):
            self.assertEqual(PAL.rgb_hex(PAL.lab_to_rgb(PAL.hex_lab(h))), h)
        self.assertAlmostEqual(PAL.contrast("#000000", "#FFFFFF"), 21.0, places=2)
        self.assertAlmostEqual(PAL.contrast("#777777", "#FFFFFF"), 4.48, places=2)

    def test_first_hex_reads_annotated_values(self):
        self.assertEqual(PAL.first_hex("#D48862 (measured; the HUD reads ~#E8762A)"), "#D48862")
        self.assertEqual(PAL.first_hex("dim teal-green text (pick ~#5fd3a8 at reduced alpha)"), "#5FD3A8")
        self.assertIsNone(PAL.first_hex("no colour here"))


class Roles(unittest.TestCase):
    def test_luminance_roles(self):
        got = [PAL.luminance_role(L) for L in (1, 10, 20, 40, 55, 80)]
        self.assertEqual(got, ["black", "shadow", "deep", "mid", "fog", "light"])

    def test_hue_roles(self):
        want = {"#E03C3C": "red", "#E8892E": "orange", "#E8D52E": "yellow", "#3CC83C": "green", "#2EC8B4": "teal",
                "#2E6BE8": "blue", "#8C3CE0": "violet", "#E03C8C": "violet", "#E03C46": "red"}
        for hx, role in want.items():
            self.assertEqual(PAL.hue_role(hx), role, hx)

    def test_unique_names(self):
        self.assertEqual(PAL._unique_names(["fog", "fog", "red", "fog"]), ["fog", "fog_2", "red", "fog_3"])


class Extract(Tmp):
    def test_recovers_known_colours(self):
        p = synthetic(self.d / "a.png")
        pal, _ = PAL.extract([str(p)])
        base, acc = list(pal["base"].values()), list(pal["accents"].values())
        for c in BASE:
            self.assertLess(nearest(c, base), 3.0, f"{c} not in base {base}")
        for role, c in ACCENTS.items():
            self.assertLess(nearest(c, acc), 3.0, f"{c} not in accents {acc}")
            self.assertTrue(any(k.startswith(role) and PAL.de_hex(v, c) < 3 for k, v in pal["accents"].items()), role)
        # saturated colours are accents, not base swatches
        for c in ACCENTS.values():
            self.assertGreater(nearest(c, base), 10)
        self.assertEqual(len(base), len(BASE))
        # base is ordered dark -> light and named by luminance
        Ls = [PAL.hex_lab(h)[0] for h in base]
        self.assertEqual(Ls, sorted(Ls))
        self.assertEqual(list(pal["base"])[0], "black")
        self.assertEqual(list(pal["base"])[-1], "light")
        sh = pal["shares"]
        self.assertAlmostEqual(sh["saturated"], 2 * 60 * 70 / (480 * 270), delta=0.01)
        self.assertTrue(pal["source"].startswith("FILL") and pal["mood"].startswith("FILL"))

    def test_deterministic(self):
        p = synthetic(self.d / "a.png")
        a, _ = PAL.extract([str(p)])
        b, _ = PAL.extract([str(p)])
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def test_masks_viewer_page(self):
        p = synthetic(self.d / "v.png", page="#D9D9D9")
        im = Image.open(p)
        box, masked = PAL.content_box(im)
        self.assertEqual(masked, "#D9D9D9")
        self.assertEqual(box, (40, 72, 520, 342))
        pal, _ = PAL.extract([str(p)])
        self.assertGreater(nearest("#D9D9D9", pal["base"].values()), 3.0)
        for c in BASE:
            self.assertLess(nearest(c, pal["base"].values()), 3.0)
        nomask, _ = PAL.extract([str(p)], mask_bg="none")
        self.assertLess(nearest("#D9D9D9", nomask["base"].values()), 3.0)

    def test_letterbox_inside_viewer_and_single_flat_edge(self):
        W, H = 400, 300
        pic = np.full((H, W, 3), 0, np.uint8)
        pic[40:260] = np.random.default_rng(1).integers(40, 220, (220, W, 3))   # content between black bars
        P = Image.new("RGB", (W, H + 100), (210, 210, 210))
        P.paste(Image.fromarray(pic), (0, 50))
        box, masked = PAL.content_box(P)
        self.assertEqual(masked, "#D2D2D2")
        self.assertEqual(box, (0, 90, 400, 310))
        sky = np.random.default_rng(2).integers(40, 220, (H, W, 3)).astype(np.uint8)
        sky[:60] = 0   # one flat edge only (a black sky): keep everything
        box, masked = PAL.content_box(Image.fromarray(sky))
        self.assertEqual((box, masked), ((0, 0, W, H), None))

    def test_cli_writes_json_swatch_and_contact(self):
        p = synthetic(self.d / "a.png")
        out = self.d / "out" / "ref.palette.json"
        with contextlib.redirect_stdout(io.StringIO()):
            rc = PAL.main(["extract", str(p), "--out", str(out), "--source", "unit test", "--mood", "dusty, warm"])
        self.assertEqual(rc, 0)
        pal = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual((pal["source"], pal["mood"]), ("unit test", "dusty, warm"))
        for key in ("swatch", "contact"):
            self.assertTrue(os.path.isfile(pal[key]), pal[key])
        with Image.open(pal["swatch"]) as im:
            self.assertEqual(im.width, 120 * len(pal["swatches"]))
        for k in ("source", "mood", "base", "accents", "shares", "swatch"):
            self.assertIn(k, pal)


@unittest.skipUnless(all((LC_DIR / f"ss{i}.png").is_file() for i in range(3)), "Lethal Company screenshots not on this machine")
class RealLethal(unittest.TestCase):
    def test_lethal_screenshots(self):
        paths = [str(LC_DIR / f"ss{i}.png") for i in range(3)]
        pal, _ = PAL.extract(paths)
        for im in pal["images"]:
            self.assertIsNotNone(im["masked_bg"])      # the browser's grey viewer page
            self.assertGreater(im["content_box"][1], 100)
            self.assertGreater(PAL.de_hex(im["masked_bg"], "#808080"), 10)
            self.assertGreater(nearest(im["masked_bg"], pal["base"].values()), 3.0)
        self.assertLess(pal["shares"]["saturated"], 0.15)      # low-saturation horror look
        self.assertIn(pal["shares"]["dominant_side"], ("dark (L*<40)",))
        self.assertTrue(any(PAL.hue_role(h) in ("red", "orange") for h in pal["accents"].values()), pal["accents"])
        th = PAL.make_theme(pal, "lc")
        self.assertEqual(th["base"], "dark")
        self.assertGreaterEqual(th["contrast"]["fg/bg"], 4.5)


class Theme(unittest.TestCase):
    DARK = {"source": "t", "mood": "t",
            "base": {"black": "#030303", "shadow": "#1A1A1E", "deep": "#2A2A30", "mid": "#4A4A50"},
            "accents": {"red": "#8A1C1C", "teal": "#2EC8B4 (terminal)", "yellow": "#E8D52E"}}

    def test_keys_match_ui_themes_and_parse(self):
        th = PAL.make_theme(self.DARK, "t")
        self.assertEqual(list(th["theme"]), list(ui.THEMES["dark"]))
        for k, v in th["theme"].items():
            ui.rgba(v)   # raises on a bad colour
        self.assertEqual(set(th["overrides"]), {"accent", "accent2", "good", "bad", "fg", "fg2", "fg3"})
        T = ui._theme(dict({"theme": th["base"], "fill": th["theme"]["surface"]}, **th["overrides"]))
        for k, v in th["overrides"].items():
            self.assertEqual(T[k], v)
        # a whole registered theme works as a named theme inside the same process
        ui.THEMES["unit_ref"] = th["theme"]
        try:
            self.assertEqual(ui._theme({"theme": "unit_ref"})["surface2"], th["theme"]["surface2"])
        finally:
            del ui.THEMES["unit_ref"]

    def test_contrast_guarantees_and_nudges(self):
        th = PAL.make_theme(self.DARK, "t")
        T, bg = th["theme"], th["bg"]
        self.assertEqual(th["base"], "dark")
        self.assertEqual(bg, "#1A1A1E")   # pure black gives way to the near-black above it
        for s in (bg, T["surface"], T["raised"]):
            self.assertGreaterEqual(PAL.contrast(T["fg"], s), 4.5)
        fg2 = PAL.rgb_hex(PAL.over(T["fg"], int(T["fg2"][7:9], 16) / 255, T["surface"]))
        self.assertGreaterEqual(PAL.contrast(fg2, T["surface"]), 4.5)
        for k in ("accent", "accent2", "good", "bad", "warn"):
            self.assertGreaterEqual(PAL.contrast(T[k], bg), 3.0, k)
            self.assertGreaterEqual(PAL.contrast(T[k], T["surface"]), 3.0, k)
        keys = {n["key"] for n in th["nudged"]}
        self.assertIn("fg", keys)        # #4A4A50 is far too dark for text
        self.assertIn("accent", keys)    # #8A1C1C is too dark for an accent on near-black
        self.assertEqual(PAL.hue_role(T["accent"]), "red")   # the nudge keeps the hue
        self.assertGreater(PAL.hex_lab(T["accent"])[0], PAL.hex_lab("#8A1C1C")[0])
        self.assertEqual(th["roles"]["good"], "teal")
        self.assertEqual(T["good"], "#2EC8B4")
        self.assertEqual(th["roles"]["warn"], "yellow")
        self.assertEqual(T["invert_fg"], bg)
        self.assertEqual(th["contrast"]["fg/bg"], round(PAL.contrast(T["fg"], bg), 2))

    def test_light_base_and_missing_status_colours(self):
        pal = {"base": {"light": "#F4EFE6", "fog": "#C9C0B0", "mid": "#7A7266", "deep": "#3B362F"},
               "accents": {"blue": "#5AA8F0"}}
        th = PAL.make_theme(pal, "l")
        T = th["theme"]
        self.assertEqual(th["base"], "light")
        self.assertEqual(th["bg"], "#F4EFE6")
        self.assertGreaterEqual(PAL.contrast(T["fg"], th["bg"]), 4.5)
        self.assertGreaterEqual(PAL.contrast(T["accent"], th["bg"]), 3.0)
        self.assertLess(PAL.hex_lab(T["accent"])[0], PAL.hex_lab("#5AA8F0")[0])   # darkened on a light bg
        for k in ("good", "bad", "warn"):
            self.assertIn(k, th["derived"])
            self.assertEqual(th["roles"][k], PAL.BUILTIN)
            self.assertGreaterEqual(PAL.contrast(T[k], th["bg"]), 3.0, k)   # fallbacks are nudged too
        self.assertEqual(T["bad"], ui.THEMES["light"]["bad"])   # fallback = the built-in value when it passes as is
        self.assertEqual(PAL.hue_role(T["good"]), "green")
        # check does not accept a built-in fallback as a reference colour
        warns, _ = PAL.check(dict(th, source="s", mood="m"), {"shots": [{"layers": [{"id": "a", "color": T["good"]}]}]})
        self.assertTrue(any(T["good"] in w for w in warns), warns)
        self.assertEqual(list(T), list(ui.THEMES["light"]))

    def test_fallbacks_track_ui_themes(self):
        for base in ("dark", "light"):
            for k, v in PAL.FALLBACK[base].items():
                self.assertEqual(v, ui.THEMES[base][k], (base, k))

    def test_picks_and_bad_pick(self):
        th = PAL.make_theme(self.DARK, "t", pick={"accent": "yellow", "accent2": "teal"})
        self.assertEqual(th["roles"]["accent"], "yellow")
        self.assertEqual(th["roles"]["accent2"], "teal")
        with self.assertRaises(SystemExit):
            PAL.make_theme(self.DARK, "t", pick={"accent": "nope"})

    def test_cli_theme_on_worked_example_format(self):
        pal = {"source": "s", "mood": "m", "base": {"black": "#050504", "shadow": "#1C1915", "bone": "#CAAC94"},
               "accents": {"hud_orange": "#D48862 (measured)", "terminal_teal": "dim teal (pick ~#5FD3A8)"}}
        with tempfile.TemporaryDirectory() as d:
            p, out = os.path.join(d, "p.json"), os.path.join(d, "t.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump(pal, f)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(PAL.main(["theme", p, "--name", "x", "--out", out]), 0)
            th = json.loads(Path(out).read_text(encoding="utf-8"))
        self.assertEqual((th["name"], th["mood"], th["source"]), ("x", "m", "s"))
        self.assertEqual(th["theme"]["accent"], "#D48862")
        self.assertEqual(th["theme"]["good"], "#5FD3A8")


class Check(Tmp):
    PAL = {"source": "s", "mood": "m", "base": {"shadow": "#1C1915", "bone": "#CAAC94"},
           "accents": {"orange": "#D48862"}}

    def run_check(self, plan, pal=None, de=12.0):
        return PAL.check(pal or self.PAL, plan, de)

    def test_flags_invented_colour_only(self):
        plan = {"shots": [{"layers": [
            {"id": "a", "ui": {"type": "card", "fill": "#1E1B17", "items": [{"t": "text", "color": "#CBAD95CC"}]}},
            {"id": "b", "color": "#FF00FF"},
            {"id": "c", "ui": {"shadow": [{"color": "#00000066"}], "glow": "#FFFFFF"}},
            {"id": "d", "ui": {"fill": "#12345600"}},
            {"id": "e", "text": "#hashtag"}]}]}
        warns, info = self.run_check(plan)
        self.assertEqual(len(warns), 1, warns)
        self.assertIn("#FF00FF", warns[0])
        self.assertIn("shots[0].layers[1].color", warns[0])
        self.assertIn("1 off-palette", info[0])
        self.assertIn("2 pure black/white", info[0])

    def test_named_generator_palette_and_unfilled_fields(self):
        plan = {"shots": [{"layers": [{"id": "a", "ui": {"type": "art", "kind": "orbs", "palette": "candy"}}]}]}
        warns, _ = self.run_check(plan, dict(self.PAL, mood="FILL: 3-6 mood words"))
        self.assertTrue(any('"candy"' in w for w in warns), warns)
        self.assertTrue(any("mood is empty" in w for w in warns), warns)

    def test_theme_file_accepts_its_own_values(self):
        th = PAL.make_theme(Theme.DARK, "t")
        nudged_fg = th["theme"]["fg"]
        plan = {"shots": [{"layers": [{"id": "a", "color": nudged_fg}, {"id": "b", "ui": {"base": th["bg"]}}]}]}
        warns, _ = self.run_check(plan, th)
        self.assertEqual(warns, [])

    def test_cli_strict_exit_code(self):
        pp, plp = self.d / "p.json", self.d / "plan.json"
        pp.write_text(json.dumps(self.PAL), encoding="utf-8")
        plp.write_text(json.dumps({"shots": [{"layers": [{"id": "x", "color": "#00FF00"}]}]}), encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(PAL.main(["check", str(pp), str(plp)]), 0)
            self.assertEqual(PAL.main(["check", str(pp), str(plp), "--strict"]), 1)
        self.assertIn("WARN palette: #00FF00", buf.getvalue())
        plp.write_text(json.dumps({"shots": [{"layers": [{"id": "x", "color": "#D08560"}]}]}), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(PAL.main(["check", str(pp), str(plp), "--strict"]), 0)


if __name__ == "__main__":
    unittest.main()
