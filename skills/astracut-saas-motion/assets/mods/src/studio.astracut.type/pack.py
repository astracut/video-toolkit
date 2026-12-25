"""Features of studio.astracut.type. All times are frames at 60 fps, whatever the project's rate is."""
NAME = "Type"
DESCRIPTION = "Letter, word and line entrances and exits, an ink front with per-letter blur, a number that lands, and typing with a caret. Times are frames at 60 fps."
VERSION = "1.0.0"

def F(id, name, d, lo, hi, **k): return dict(id=id, name=name, type="float", default=float(d), min=lo, max=hi, **k)
def B(id, name, d, **k): return dict(id=id, name=name, type="bool", default=d, **k)
def T(id, name, d, **k): return dict(id=id, name=name, type="text", default=d, **k)
def E(id, name, d, opts, **k): return dict(id=id, name=name, type="choice", default=d, options=[{"id": i, "name": n} for i, n in opts], **k)
def C(id, name, hexa, **k):
    h = hexa.lstrip("#"); return dict(id=id, name=name, type="color", default=[round(int(h[i:i + 2], 16) / 255, 4) for i in (0, 2, 4)] + [1.0], **k)
def P(id, shader, inputs, size=None, fmt=None):
    r = {"id": id, "type": "shader", "shader": shader, "inputs": [dict(name=n, source=s) for n, s in inputs]}
    if size: r["size"] = {"scale": size}
    if fmt: r["format"] = fmt
    return r
def when(param, equals): return {"visible_if": {"param": param, "equals": equals}}
FR = {"unit": "frames"}

CURVES = [("auto", "Auto: long tail in, accelerating out"), ("long-tail", "Long tail"), ("soft-tail", "Soft tail"), ("expo", "Expo out"),
          ("glide", "Glide: soft start, long tail"), ("accelerate", "Accelerate"), ("linear", "Linear"), ("custom", "Custom bezier")]
def custom(): return [F(i, n, d, lo, hi, group="Curve", **when("curve", "custom")) for i, n, d, lo, hi in
                      (("x1", "Curve X1", .13, 0, 1), ("y1", "Curve Y1", 1, -2, 3), ("x2", "Curve X2", .53, 0, 1), ("y2", "Curve Y2", .98, -2, 3))]
def order(stagger):
    return [E("unit", "Unit", "letter", [("letter", "Letter"), ("word", "Word"), ("line", "Line")], group="Order"),
            E("order", "Order", "forward", [("forward", "First to last"), ("reverse", "Last to first"), ("center", "From the middle"), ("edges", "From both ends"), ("random", "Random")], group="Order"),
            F("stagger", "Stagger", stagger, 0, 120, group="Order", **FR),
            B("by_line", "Lines start on their own", False, group="Order"),
            F("line_delay", "Line delay", 3, 0, 240, group="Order", **FR, **when("by_line", True)),
            F("start", "Start delay", 0, 0, 600, group="Time", **FR)]

rise = dict(id="rise", kind="text-effect", name="Rise", category="Type", default_duration=1.0, text={"stages": ["animate"], "phases": ["in", "out"]},
    description="Letters, words or lines travel in or out. Draws letters only, so it plays live in the preview.",
    params=order(2.5) + [
        F("length", "Length of one unit", 28, 1, 600, group="Time", **FR), F("fade", "Fade", 10, 0, 600, group="Time", **FR),
        F("distance", "Distance (em)", .7, 0, 6, group="Move"), F("angle", "Travels towards (0 = up, 90 = right)", 0, -360, 360, group="Move", unit="degrees"),
        F("scale", "Scale away from rest", 1, 0, 4, group="Move"), F("turn", "Turn away from rest", 0, -360, 360, group="Move", unit="degrees"),
        E("curve", "Curve", "auto", CURVES, group="Curve")] + custom() + [
        B("tint", "Arrives tinted", False, group="Color"), C("tint_color", "Tint", "#9AA0A8", group="Color", **when("tint", True)),
        F("tint_frames", "Tint clears in", 12, 1, 600, group="Color", **FR, **when("tint", True))])

ink = dict(id="ink-wave", kind="text-effect", name="Ink wave", category="Type", default_duration=1.0, text={"stages": ["animate", "composite"], "phases": ["in", "out"]},
    description="A front runs through the text: each letter comes out of its own blur and tint and settles to the text's own color. Use it as a short In or Out.",
    params=order(1) + [
        F("length", "Length of one unit", 24, 1, 600, group="Time", **FR), F("fade", "Fade", 6, 0, 600, group="Time", **FR),
        F("blur", "Blur", 8, 0, 120, group="Look", unit="pixels"), F("blur_frames", "Blur clears in", 10, 1, 600, group="Look", **FR),
        C("tint_a", "Tint, first", "#8E949C", group="Look"), C("tint_b", "Tint, second", "#C3C8CE", group="Look"), F("tint_frames", "Tint clears in", 20, 1, 600, group="Look", **FR),
        F("tint_amount", "Tint amount", 1, 0, 1, group="Look"), F("ahead", "Opacity ahead of the front", 0, 0, 1, group="Look"),
        F("distance", "Distance (em)", 0, 0, 6, group="Move"), F("angle", "Travels towards (0 = up, 90 = right)", 0, -360, 360, group="Move", unit="degrees"),
        F("scale", "Scale away from rest", 1, 0, 4, group="Move"),
        E("curve", "Curve of the move", "auto", CURVES, group="Curve")] + custom() + [
        F("halo", "Halo", 0, 0, 2, group="Halo"), F("halo_size", "Halo size", 40, 1, 300, group="Halo", unit="pixels")],
    render={"passes": [P("open", "open.glsl", [("ink", "source")], fmt="rgba16f"),
                       P("bx", "blur.glsl", [("ink", "pass:open")], fmt="rgba16f"), P("by", "blur.glsl", [("ink", "pass:bx")], fmt="rgba16f"),
                       P("tx", "tone.glsl", [("ink", "source")], size=.25, fmt="rgba16f"), P("ty", "tone.glsl", [("ink", "pass:tx")], size=.25, fmt="rgba16f"),
                       P("hx", "halo.glsl", [("ink", "pass:by")], size=.25, fmt="rgba16f"), P("hy", "halo.glsl", [("ink", "pass:hx")], size=.25, fmt="rgba16f"),
                       P("paint", "paint.glsl", [("source", "source"), ("ink", "pass:by"), ("own", "pass:ty"), ("glow", "pass:hy")])]})

count = dict(id="count", kind="text-effect", name="Count", category="Type", default_duration=1.6, text={"stages": ["content", "animate"], "phases": ["in", "combo"]},
    description="The number inside the text counts up (or down) and lands on what is written. Type the final text, for example $12,480.",
    params=[E("source", "Number", "text", [("text", "The one written in the text"), ("values", "Set here")], group="Number"),
            F("from", "From", 0, -1e12, 1e12, group="Number"), F("to", "To", 100, -1e12, 1e12, group="Number", **when("source", "values")),
            dict(id="decimals", name="Decimals", type="int", default=0, min=0, max=6, group="Number", **when("source", "values")),
            T("prefix", "Before the number", "", group="Number", **when("source", "values")), T("suffix", "After the number", "", group="Number", **when("source", "values")),
            E("format", "Separators", "auto", [("auto", "As written (else 1,234.5)"), ("comma", "1,234.5"), ("point", "1.234,5"), ("space", "1 234,5"), ("plain", "1234.5")], group="Number"),
            F("start", "Start delay", 0, 0, 600, group="Time", **FR), F("length", "Counts for", 80, 1, 1200, group="Time", **FR),
            E("curve", "Curve", "settle", [("settle", "Settle"), ("soft", "Soft both ends"), ("even", "Even, then lands"), ("linear", "Linear"), ("custom", "Custom bezier")], group="Curve")] + custom() + [
            B("tabular", "Equal digit widths", True, group="Layout"),
            E("anchor", "Holds still", "left", [("left", "Left edge"), ("center", "Middle"), ("right", "Right edge")], group="Layout")])

type_on = dict(id="type-on", kind="text-effect", name="Type on", category="Type", default_duration=1.5, text={"stages": ["content", "animate"], "phases": ["in", "out", "combo"]},
    description="Letters appear one by one with an uneven hand and a caret. As an Out they are deleted from the end. The text does not re-center while it is typed.",
    params=[F("step", "Frames per letter", 4, .5, 60, group="Hand", **FR), F("uneven", "Unevenness", .6, 0, 1, group="Hand"),
            F("pause", "Extra wait after a word", 3, 0, 120, group="Hand", **FR), F("start", "Wait before the first letter", 10, 0, 600, group="Hand", **FR),
            E("caret", "Caret", "bar", [("bar", "Bar"), ("block", "Block"), ("line", "Underline"), ("none", "None")], group="Caret"),
            F("caret_size", "Caret size", 1, .2, 3, group="Caret"), F("blink", "Blink period when idle", 62, 0, 600, group="Caret", **FR),
            B("caret_tint", "Caret has its own color", False, group="Caret"), C("caret_color", "Caret color", "#9AA0A8", group="Caret", **when("caret_tint", True)),
            B("trail", "New letters are tinted", False, group="Color"), C("trail_color", "Tint", "#9AA0A8", group="Color", **when("trail", True)),
            F("trail_frames", "Tint clears in", 22, 1, 600, group="Color", **FR, **when("trail", True))])

FEATURES = [rise, ink, count, type_on]

def icon():
    from PIL import Image, ImageDraw
    n = 1024; im = Image.new("RGBA", (n, n), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((32, 32, n - 32, n - 32), 208, fill=(24, 26, 29, 255))
    for i, (x, dy, v) in enumerate(((232, 0, 245), (424, 0, 245), (616, 70, 150), (808, 170, 70))):   # four strokes that rise one after another
        if i < 3 or True: d.rounded_rectangle((x - 58, 300 + dy, x + 58, 724 + dy), 26, fill=(v, v, v, 255))
    d.rounded_rectangle((174, 790, 482, 812), 11, fill=(245, 245, 245, 255))
    return im.resize((256, 256), Image.LANCZOS)
