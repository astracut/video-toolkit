NAME = "AstraCut Material"
VERSION = "1.2.0"
NOTE = "Dots, halftone, pixels, water, glass, soft focus, liquid, a photographed screen and slit scan. Sizes are pixels of a 1080 picture; every effect is off at amount 0."
CAT = "AstraCut • Material"
OUT = ["astracut:output-alpha"]
AMOUNT = lambda d=1.0, note=None: F("amount", "Amount", d, 0, 1, "%", step=.001, note=note)


def front(kind="way", soft=160.0):
    side, point = ("front", "way"), ("front", "point")
    return [E("front", "Comes in", kind, [("way", "As a front"), ("point", "From a point"), ("all", "Everywhere at once")], "Front"),
            F("angle", "Direction", 0.0, -360, 360, "deg", "Front", side, note="0 goes right, 90 goes down."),
            F("from_x", "Point X", 0.5, -1, 2, "%", "Front", point), F("from_y", "Point Y", 0.5, -1, 2, "%", "Front", point),
            F("front_px", "Front width", soft, 1, 4000, "px", "Front")]


def target():
    return [F("center_x", "Target X", 0.5, -1, 2, "%", "Target", note="The front covers just the target: give the card or the title, and no time is lost."),
            F("center_y", "Target Y", 0.5, -1, 2, "%", "Target"), F("width_of", "Target width", 1920.0, 1, 16000, "px", "Target"), F("height_of", "Target height", 1080.0, 1, 16000, "px", "Target")]


FEATURES = [
    feature("dither", "effect", "Material • Dither", "Square blue-noise dots. Dissolve gains or loses dots, one-bit turns brightness into dots. Judge it at full preview size.",
        [AMOUNT(), E("look", "Look", "dissolve", [("dissolve", "Dissolve into dots"), ("one-bit", "One-bit picture")]),
         F("dot", "Dot size", 3.0, 1, 40, "px", step=1),
         F("density", "Density", 1.0, 0, 1, "%", "Tone", ("look", "one-bit")), F("contrast", "Contrast", 1.2, 0, 6, "x", "Tone", ("look", "one-bit")), F("bright", "Brightness", 0.0, -1, 1, "%", "Tone", ("look", "one-bit")),
         C("ink", "Dot color", "#FFFFFF", "Color", ("look", "one-bit")), F("keep_color", "Keep own colors", 0.0, 0, 1, "%", "Color", ("look", "one-bit")),
         C("paper", "Ground color", "#000000", "Color"), F("paper_level", "Ground opacity", 0.0, 0, 1, "%", "Color", note="0: what lies below shows between the dots. On the whole picture use 1.")]
        + front() + target(),
        [P("tile", "threshold.glsl", [], fixed=[64, 64]), P("main", "dither.glsl", ["source", ("tile", "pass:tile", {"filter": "nearest", "wrap": "repeat"})])], CAT, OUT),

    feature("halftone", "effect", "Material • Halftone", "Printed dots whose size is the tone.",
        [AMOUNT(), F("cell", "Dot spacing", 11.0, 3, 200, "px", step=.5), F("screen_angle", "Screen angle", 30.0, -180, 180, "deg"),
         E("form", "Form", "round", [("round", "Round dots"), ("line", "Lines")]), E("part", "Dots are", "light", [("dark", "Dark parts"), ("light", "Light parts")]),
         F("contrast", "Contrast", 1.2, 0, 6, "x", "Tone"), F("bright", "Brightness", 0.0, -1, 1, "%", "Tone"),
         C("ink", "Dot color", "#F2F1EC", "Color"), F("keep_color", "Keep own colors", 0.0, 0, 1, "%", "Color"),
         C("paper", "Paper color", "#0D0D0E", "Color"), F("paper_level", "Paper opacity", 1.0, 0, 1, "%", "Color")]
        + front(soft=260.0) + target(),
        [P("main", "halftone.glsl", ["source"])], CAT, OUT),

    feature("pixels", "effect", "Material • Pixels", "Mosaic that steps through block sizes.",
        [AMOUNT(), F("block", "Largest block", 36.0, 2, 600, "px", step=1), I("steps", "Steps", 3, 1, 6, note="3 steps of 36 px: 9, 18, 36."),
         F("scatter", "Uneven timing", 0.0, 0, 1, "%", note="Each large block changes at its own moment."),
         F("gap", "Gap", 0.0, 0, 200, "px", "Tiles"), F("round_by", "Roundness", 0.0, 0, 1, "%", "Tiles", note="With a gap, 1 makes dots."),
         C("gap_ink", "Gap color", "#000000", "Tiles"), F("gap_level", "Gap opacity", 0.0, 0, 1, "%", "Tiles"), F("variation", "Variation", 1.0, 0, 999, None, "Tiles", step=1)]
        + front("all", 500.0) + target(),
        [P("main", "pixels.glsl", ["source"])], CAT, OUT),

    feature("ripple", "effect", "Material • Ripple", "One ring of water leaves a point. Key the travel from 0 to 1.",
        [AMOUNT(), F("travel", "Travel", 0.35, 0, 1, "%", step=.001, note="0 and 1: still water."),
         F("center_x", "Point X", 0.5, -1, 2, "%"), F("center_y", "Point Y", 0.5, -1, 2, "%"),
         F("push", "Height", 14.0, 0, 400, "px", "Wave", note="How far the picture bends at the start. Height x 6.28 x crests / wave length stays below 0.6, else the picture folds over itself. Cards and text 10 to 14, a whole frame 50 to 55."), F("reach", "Way", 1300.0, 10, 8000, "px", "Wave", note="Radius of the ring at the end."),
         F("wide", "Wave length", 700.0, 10, 2000, "px", "Wave"), F("crests", "Crests", 1.0, 0.25, 12, None, "Wave"), F("flat_by", "Height of the view", 1.0, 0.08, 1, "%", "Wave", note="1 from above. Less lies on a floor."),
         F("light", "Light on the slopes", 0.0, 0, 1, "%", "Light"), F("split", "Color split", 0.0, 0, 1, "%", "Light"),
         C("tint", "Tint", "#FFFFFF", "Light"), F("tint_level", "Tint level", 0.0, 0, 1, "%", "Light")],
        [P("main", "ripple.glsl", ["source"])], CAT, OUT, seconds=1.2),

    feature("glass", "effect", "Material • Glass", "A rounded glass plate that bends what is below it.",
        [AMOUNT(note="Bending, frost and rim grow with it.")] + card(760, 220, 110, tilt=False) + [
         F("push", "Bending", 26.0, -400, 400, "px", "Glass", note="Above 0.4 of the edge width the picture folds over itself."), F("bevel", "Edge width", 72.0, 1, 1000, "px", "Glass"), F("zoom", "Magnify", 1.04, 0.5, 3, "x", "Glass", step=.005),
         F("frost", "Frost", 0.0, 0, 60, "px", "Glass"), F("split", "Color split", 0.06, 0, 1, "%", "Glass"),
         C("tint", "Tint", "#FFFFFF", "Glass"), F("tint_level", "Tint level", 0.05, 0, 1, "%", "Glass"),
         C("rim_ink", "Rim color", "#FFFFFF", "Rim"), F("rim", "Rim width", 2.0, 0, 40, "px", "Rim"), F("rim_level", "Rim light", 0.6, 0, 1, "%", "Rim"),
         F("uneven", "Unevenness", 0.65, 0, 1, "%", "Rim"), F("light_from", "Light from", -35.0, -360, 360, "deg", "Rim", note="0 above, 90 right.")],
        [P("blur_x", "soften.glsl", [("pic", "source")], .5, "rgba16f"), P("blur_y", "soften.glsl", [("pic", "pass:blur_x")], .5, "rgba16f"),
         P("main", "glass.glsl", ["source", ("soft", "pass:blur_y")])], CAT, OUT),

    feature("defocus", "effect", "Material • Out of focus", "The layer leaves the plane of focus. Put it on a group that stands behind the subject and key the blur.",
        [AMOUNT(), F("radius", "Blur", 14.0, 0, 160, "px", step=.1, note="A wall of cards behind a title: 14 to 24, until its words cannot be read."), F("dim", "Darker", 0.0, 0, 1, "%")],
        [P("blur_x", "soften.glsl", [("pic", "source")], .5, "rgba16f"), P("blur_y", "soften.glsl", [("pic", "pass:blur_x")], .5, "rgba16f"),
         P("main", "defocus.glsl", ["source", ("soft", "pass:blur_y")])], CAT, OUT),

    feature("warp", "effect", "Material • Liquid", "Type and shapes flow like liquid. Key the amount from 1 to 0 to let them settle.",
        [AMOUNT(), F("push", "Displacement", 70.0, 0, 1000, "px"), F("size", "Swirl size", 260.0, 10, 4000, "px"),
         F("fine", "Small swirls", 0.5, 0, 1, "%"), F("stretch", "Stretch", 1.6, 1, 8, "x", "Direction"), F("angle", "Direction", 0.0, -180, 180, "deg", "Direction"),
         F("speed", "Flow", 0.35, -5, 5, None, "Life"), F("phase", "Shape", 0.0, -100, 100, None, "Life"), F("variation", "Variation", 1.0, 0, 999, None, "Life", step=1),
         F("split", "Color split", 0.0, 0, 1, "%", "Life"), F("light", "Fold light", 0.0, 0, 1, "%", "Life", note="Shades the folds with one light from the upper left.")],
        [P("main", "warp.glsl", ["source"])], CAT, OUT, seconds=1.0),

    feature("screen", "effect", "Material • Screen", "The picture as a photograph of a display. Judge the mesh at full preview size.",
        [AMOUNT(), C("black", "Black", "#0D1013"), C("white", "White", "#C2C0C3"),
         F("band_y", "Focus height", 0.48, -1, 2, "%", "Focus", step=.001), F("band", "Focus band", 160.0, 1, 4000, "px", "Focus"), F("depth", "Falls off over", 420.0, 1, 4000, "px", "Focus"),
         F("sharp", "Blur in the band", 0.9, 0, 20, "px", "Focus", step=.05), F("blur", "Blur outside", 4.3, 0, 24, "px", "Focus", step=.05),
         F("mesh", "Mesh", 0.7, 0, 1, "%", "Mesh"), F("pitch", "Mesh pitch", 3.5, 2, 40, "px", "Mesh", step=.05),
         F("lamp", "Light on the glass", 0.0, 0, 1, "%", "Light"), C("lamp_ink", "Light color", "#5D606B", "Light"), F("lamp_x", "Light X", 0.05, -1, 2, "%", "Light"),
         F("lamp_y", "Light Y", 0.0, -1, 2, "%", "Light"), F("lamp_size", "Light size", 700.0, 10, 8000, "px", "Light")] + grain(0.008),
        [P("side", "lens_x.glsl", ["source"], None, "rgba16f"), P("main", "screen.glsl", ["source", ("side", "pass:side")])], CAT, OUT),

    feature("slit", "effect", "Material • Slit scan", "Past a line the picture is pulled into long streaks. Key the line from 0 to 1 and it builds itself.",
        [AMOUNT(1.0, "How hard the streaks are pulled."), F("line_at", "Line", 0.5, 0, 1, "%", step=.001, note="1: the whole picture is there."),
         F("angle", "Direction", 90.0, -360, 360, "deg", note="90 pulls down, 0 to the right."),
         F("lane", "Lane width", 46.0, 1, 2000, "px", "Lanes"), F("uneven", "Unevenness", 0.35, 0, 2, "%", "Lanes"), F("hard", "Hard lanes", 0.0, 0, 1, "%", "Lanes"), F("variation", "Variation", 1.0, 0, 999, None, "Lanes", step=1),
         F("fade", "Fade out", 0.0, 0, 1, "%", "Light", note="Only on a clip, a title or a group."), F("shine", "Line of light", 0.0, 0, 1, "%", "Light"), C("shine_ink", "Light color", "#FFFFFF", "Light")] + target(),
        [P("main", "slit.glsl", ["source"])], CAT, OUT, seconds=1.0),
]


def icon():
    import numpy as np
    from PIL import Image
    n = 256; c = 8; y, x = np.mgrid[0:n, 0:n]
    bn = np.array(Image.open(os.path.join(SRC, "_shared", "bluenoise64.png")).convert("L")) / 255.0
    i, j = y // c, x // c; t = np.clip((j / 31.0 - .12) / .8, 0, 1)
    on = bn[i % 64, j % 64] < 1 - t; inside = (np.abs(x + .5 - n / 2) < 88) & (np.abs(y + .5 - n / 2) < 88)
    v = np.where(on & inside, 240, 18).astype(float)
    m = np.hypot(np.maximum(np.abs(x / 255 - .5) - .38, 0), np.maximum(np.abs(y / 255 - .5) - .38, 0)) < .115
    return Image.fromarray(np.dstack([v, v, v, m * 255.0]).astype("uint8"), "RGBA")
