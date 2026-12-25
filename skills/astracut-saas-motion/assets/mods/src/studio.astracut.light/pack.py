NAME = "AstraCut Light"
VERSION = "1.0.0"
NOTE = "Backdrops, silk, card light, a single sheen and the finishing stack. Sizes are pixels of a 1080 picture."
CAT = "AstraCut • Light"
OUT = ["astracut:output-alpha"]

FEATURES = [
    feature("canvas", "generator", "Light • Canvas", "A backdrop with one lifted corner or a soft pool of light.", [
        C("base", "Base", "#0B0C0F"),
        C("lift", "Light color", "#1A1C21"),
        C("far_side", "Far side color", "#050506"),
        F("light", "Light", 1.0, 0, 2, "%", "Light", step=.01), F("light_x", "Light X", 0.92, -1, 2, "%", "Light", step=.001),
        F("light_y", "Light Y", 1.0, -1, 2, "%", "Light", step=.001),
        F("reach", "Light size", 0.75, 0.02, 4, "%", "Light", step=.01, note="Share of the long side of the picture."),
        F("fall", "Far side", 0.7, 0, 1, "%", "Light", note="How much the side away from the light goes to its own color."),
        B("second", "Second light", False, "Second light"),
        C("lift_2", "Second color", "#16181C", "Second light", ("second", True)), F("level_2", "Second level", 1.0, 0, 1, "%", "Second light", ("second", True)),
        F("x_2", "Second X", 0.1, -1, 2, "%", "Second light", ("second", True)), F("y_2", "Second Y", 0.05, -1, 2, "%", "Second light", ("second", True)),
        F("reach_2", "Second size", 0.45, 0.02, 4, "%", "Second light", ("second", True)),
        F("smoke", "Smoke", 0.35, 0, 1, "%", "Life", note="Breaks the light up into soft uneven haze."),
        F("smoke_size", "Smoke size", 0.55, 0.05, 4, "%", "Life"), F("smoke_speed", "Smoke speed", 0.05, -2, 2, None, "Life"),
        F("drift", "Drift", 0.03, 0, 0.5, "%", "Life", note="How far the light wanders, as a share of the picture."),
        F("period", "Drift time", 14.0, 0.5, 120, "s", "Life")] + grain(0.018),
        [P("main", "canvas.glsl", [])], CAT, seconds=6.0),

    feature("silk", "generator", "Light • Silk", "Folded cloth with hard creases. Stands as a backdrop, or crosses the picture as a wipe.", [
        C("shade", "Shade", "#060607"), C("body", "Body", "#454548"), C("ridge", "Ridge", "#B4B4B2"),
        F("travel", "Travel", 0.5, 0, 1, "%", "Cloth", step=.001, note="0 before it comes in, 0.5 in the middle, 1 gone. Key it for a wipe."),
        F("width", "Cloth width", 2.4, 0.05, 6, "x", "Cloth", note="1 = the picture. 2 and more always covers it at the middle of the travel."),
        F("angle", "Crease angle", 48.0, -180, 180, "deg", "Cloth"),
        F("cover", "Dark folds hide", 1.0, 0, 1, "%", "Cloth", note="1: the cloth is solid. 0: only its light lies over the picture."),
        I("folds", "Folds", 8, 1, 14, "Folds"), F("spread", "Fold length", 0.75, 0.1, 3, None, "Folds", note="How far the light runs from a crease."),
        F("wave", "Bend", 1.0, 0, 3, None, "Folds"), F("crease", "Crease sharpness", 0.97, 0, 1, "%", "Folds"),
        F("gloss", "Ridge light", 1.0, 0, 2, "%", "Folds"),
        F("speed", "Flow", 0.12, -3, 3, None, "Life"), F("phase", "Shape", 0.0, -100, 100, None, "Life", note="Another place in the same cloth. Can be keyed."),
        F("variation", "Variation", 3.0, 0, 200, None, "Life", step=1)] + grain(0.018),
        [P("main", "silk.glsl", [])], CAT, seconds=6.0),

    feature("edge", "effect", "Light • Edge", "Light on a stretch of a card's outline. Follows the card with centre, size and turn, or with its four corners.",
        [F("amount", "Amount", 1.0, 0, 2, "%", step=.01)] + card(900, 480, 36) + [
        C("hot", "Core color", "#F2F4F5"), C("cool", "Halo color", "#8E959C"),
        F("position", "Position", 0.125, -100, 100, None, "Light", step=.001, note="Laps round the card. 0 is the top middle, 0.25 the right side."),
        F("speed", "Laps a second", 0.0, -10, 10, None, "Light"), F("share", "Lit share", 0.3, 0.01, 1, "%", "Light", note="0.2 to 0.4 of the outline."),
        F("skew", "Tail", 0.0, 0, 1, "%", "Light", note="0: even light. 1: a bright head with a long tail."),
        I("lights", "Lights", 1, 1, 6, "Light"),
        F("core", "Core width", 3.0, 0.25, 60, "px", "Shape"), F("halo", "Halo reach", 60.0, 1, 600, "px", "Shape", note="Where the glow has gone."),
        F("halo_level", "Halo", 0.7, 0, 2, "%", "Shape"), F("inside", "Halo on the card", 0.25, 0, 1, "%", "Shape"),
        F("rest", "Rest outline", 0.0, 0, 1, "%", "Shape", note="The part of the outline without light.")],
        [P("main", "edge.glsl", ["source"])], CAT, OUT),

    feature("rim", "effect", "Light • Rim", "A still neon rim with a tight and a wide glow.",
        [F("amount", "Amount", 1.0, 0, 2, "%", step=.01)] + card(900, 480, 36) + [
        C("rim", "Line color", "#E8EAEC"), C("glow", "Glow color", "#5E646B"),
        F("line", "Line width", 2.0, 0, 40, "px", "Shape"), F("tight", "Tight glow", 14.0, 0.5, 200, "px", "Shape"), F("tight_level", "Tight level", 0.55, 0, 2, "%", "Shape"),
        F("wide", "Wide glow", 45.0, 0.5, 400, "px", "Shape"), F("wide_level", "Wide level", 0.35, 0, 2, "%", "Shape"),
        F("inside", "Glow on the card", 0.0, 0, 1, "%", "Shape"),
        F("uneven", "Unevenness", 0.5, 0, 1, "%", "Direction", note="0: the same all round. A lit side reads as light, an even one as an outline."),
        F("light_from", "Light from", -35.0, -360, 360, "deg", "Direction", note="0 above, 90 right.")],
        [P("main", "rim.glsl", ["source"])], CAT, OUT),

    feature("sheen", "effect", "Light • Sheen", "One band of light crosses a title or a sheet, once.", [
        F("position", "Position", 0.5, 0, 1, "%", step=.001, note="0 and 1: the band has left the target. Key it once from 0 to 1."),
        F("amount", "Amount", 0.8, 0, 1, "%"), C("tint", "Light color", "#FFFFFF"),
        F("band", "Band width", 60.0, 0, 2000, "px", "Band"), F("soft", "Soft edge", 120.0, 1, 2000, "px", "Band"),
        F("angle", "Travel direction", 18.0, -360, 360, "deg", "Band", note="0 goes right, 90 goes down."),
        F("before", "Level before the light", 1.0, 0, 1, "%", "Reveal", note="Below 1 the light uncovers the target."),
        F("after", "Level behind the light", 1.0, 0, 1, "%", "Reveal"),
        F("spare_dark", "Spare dark parts", 0.0, 0, 1, "%", "Reveal", note="1: only the bright parts of a sheet take the light."),
        F("center_x", "Target X", 0.5, -1, 2, "%", "Target"), F("center_y", "Target Y", 0.5, -1, 2, "%", "Target"),
        F("width_of", "Target width", 1920.0, 1, 16000, "px", "Target"), F("height_of", "Target height", 200.0, 1, 16000, "px", "Target")],
        [P("main", "sheen.glsl", ["source"])], CAT, OUT, seconds=1.6),

    feature("finish", "effect", "Light • Finish", "One finishing stack over the whole picture. Every part is off at 0.", [
        F("bloom", "Bloom", 0.12, 0, 1.5, "%", "Bloom", step=.005),
        E("bloom_from", "Bloom from", "highlights", [("highlights", "Highlights"), ("blue", "Blue channel"), ("all", "Whole picture")], "Bloom"),
        F("threshold", "Highlights above", 0.7, 0, 1, "%", "Bloom", ("bloom_from", "highlights")),
        F("bloom_size", "Bloom reach", 130.0, 4, 420, "px", "Bloom"), C("bloom_tint", "Bloom tint", "#FFFFFF", "Bloom")] + grain(0.012) + [
        F("shift", "Color shift", 0.6, -12, 12, "px", "Lens", step=.05, note="Red and blue apart at the corners. Under 1 px is felt, not seen."),
        F("vignette", "Vignette", 0.0, 0, 1, "%", "Lens"), F("vignette_size", "Vignette start", 0.45, 0, 1.2, "%", "Lens")],
        [P("quarter", "bright.glsl", ["source"], .25, "rgba16f"),
         P("near_x", "spread.glsl", [("glow", "pass:quarter")], .25, "rgba16f"), P("near_y", "spread.glsl", [("glow", "pass:near_x")], .25, "rgba16f"),
         P("far_x", "spread.glsl", [("glow", "pass:near_y")], .125, "rgba16f"), P("far_y", "spread.glsl", [("glow", "pass:far_x")], .125, "rgba16f"),
         P("main", "finish.glsl", ["source", ("near_glow", "pass:near_y"), ("wide_glow", "pass:far_y")])], CAT),
]


def icon():
    import numpy as np
    from PIL import Image
    n = 256; y, x = np.mgrid[0:n, 0:n] / (n - 1.0)
    d = np.hypot(x - 0.95, y - 1.0); c = 22 + 40 * np.exp(-2.4 * (d / .8) ** 2)
    q = np.maximum(np.abs(x - .5) - .19, 0), np.maximum(np.abs(y - .5) - .12, 0); e = np.abs(np.hypot(*q) - .11)
    a = np.arctan2(y - .5, x - .5); lit = np.clip(np.cos(a + .75), 0, 1) ** 2
    c = c + 225 * lit * (np.exp(-(e / .009) ** 2) + .35 * np.exp(-e / .05)) + 26 * np.exp(-(e / .007) ** 2)
    m = np.hypot(np.maximum(np.abs(x - .5) - .38, 0), np.maximum(np.abs(y - .5) - .38, 0)) < .115
    v = np.clip(c, 0, 255)
    return Image.fromarray(np.dstack([v, v, v * 1.0 + 3, m * 255.0]).clip(0, 255).astype("uint8"), "RGBA")
