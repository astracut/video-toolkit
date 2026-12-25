NAME = "AstraCut Line"
VERSION = "1.0.0"
NOTE = "One clean stroke that becomes a line, a smile, a sine wave, a voice or an easing curve. Sizes are pixels of a 1080 picture."
CAT = "AstraCut • Line"

FEATURES = [
    feature("wave", "generator", "Line • Wave", "A stroke with round caps. Key the heights to morph from one shape to the next without a cut.", [
        F("amount", "Opacity", 1.0, 0, 1, "%"), C("ink", "Color", "#F4F4F2"),
        F("center_x", "Centre X", 0.5, -2, 3, "%", "Place", step=.001), F("center_y", "Centre Y", 0.5, -2, 3, "%", "Place", step=.001),
        F("length", "Length", 900.0, 1, 16000, "px", "Place"), F("angle", "Turn", 0.0, -3600, 3600, "deg", "Place"),
        F("thickness", "Thickness", 10.0, 0, 400, "px", "Stroke", step=.1), F("pinch", "Thinner ends", 0.0, 0, 1, "%", "Stroke"),
        F("trim_start", "Trim start", 0.0, 0, 1, "%", "Stroke", step=.001), F("trim_end", "Trim end", 1.0, 0, 1, "%", "Stroke", step=.001),
        F("bend", "Bend", 0.0, -4000, 4000, "px", "Curve", note="Sag of a round arc. Positive smiles, negative frowns. At most half the length."),
        F("amplitude", "Wave height", 0.0, -4000, 4000, "px", "Curve", note="From the middle line to a crest."),
        F("waves", "Waves", 3.0, 0, 200, None, "Curve", step=.05), F("phase", "Phase", 0.0, -1000, 1000, None, "Curve", step=.01, note="In waves. Key it, or use the speed."),
        F("phase_speed", "Waves a second", 0.0, -20, 20, None, "Curve"), F("taper", "Quiet ends", 1.0, 0, 1, "%", "Curve", note="Waves and voice calm down towards both ends."),
        F("bars", "Line to bars", 0.0, 0, 1, "%", "Voice", step=.01, note="0 is one line, 1 is separate bars."), F("bar_height", "Bar height", 120.0, 0, 4000, "px", "Voice", note="From the middle to the tip of the loudest bar."),
        F("bar_step", "Bar spacing", 18.0, 1, 1000, "px", "Voice"), F("bar_width", "Bar width", 8.0, 0.25, 500, "px", "Voice"),
        F("voice", "Voice line height", 0.0, 0, 4000, "px", "Voice", note="A voice as one unbroken line."), F("detail", "Voice line detail", 14.0, 0.5, 200, None, "Voice"),
        F("scroll", "Scroll", 0.0, -100000, 100000, "px", "Voice"), F("scroll_speed", "Scroll a second", 0.0, -4000, 4000, "px", "Voice"),
        F("beat_rate", "Changes a second", 0.0, 0, 30, None, "Voice", note="How often each bar takes a new height. 0 stands still."), F("variation", "Variation", 1.0, 0, 999, None, "Voice", step=1),
        F("rise", "Easing height", 0.0, -8000, 8000, "px", "Easing curve", note="The stroke climbs by this much along the curve below."),
        F("x1", "Handle 1 X", 0.5, 0, 1, None, "Easing curve", step=.01), F("y1", "Handle 1 Y", 0.0, -2, 3, None, "Easing curve", step=.01),
        F("x2", "Handle 2 X", 0.0, 0, 1, None, "Easing curve", step=.01), F("y2", "Handle 2 Y", 1.0, -2, 3, None, "Easing curve", step=.01),
        F("handles", "Show handles", 0.0, 0, 1, "%", "Easing curve"),
        E("ends", "Point shape", "round", [("round", "Round"), ("diamond", "Diamond"), ("square", "Square")], "Points"),
        F("start_size", "Start point", 0.0, 0, 1000, "px", "Points"), F("end_size", "End point", 0.0, 0, 1000, "px", "Points", note="Follows the trimmed end: a dot that draws the line."),
        F("hollow", "Hollow point line", 0.0, 0, 100, "px", "Points", note="0 is solid."), C("point_ink", "Point color", "#F4F4F2", "Points"),
        F("gradient", "Second color", 0.0, 0, 1, "%", "Color"), C("ink_end", "Color at the end", "#8C8C88", "Color"),
        F("tail", "Fade the start", 0.0, 0, 1, "%", "Color", note="A bright head with a tail that vanishes."),
        F("glow", "Glow reach", 0.0, 0, 400, "px", "Color"), F("glow_level", "Glow", 0.35, 0, 1, "%", "Color")],
        [P("main", "wave.glsl", [])], CAT, seconds=4.0),
]


def icon():
    import numpy as np
    from PIL import Image
    n = 256; y, x = np.mgrid[0:n, 0:n] / (n - 1.0)
    d = np.full_like(x, 9.0)
    for t in np.linspace(0, 1, 900):
        d = np.minimum(d, np.hypot(x - .16 - .68 * t, y - .5 + .17 * 4 * t * (1 - t) * np.sin(t * 4 * np.pi)))
    a = np.clip((.030 - d) * n + .5, 0, 1); a = np.maximum(a, np.clip((.055 - np.hypot(x - .84, y - .5)) * n + .5, 0, 1))
    c = 20 + 224 * a
    m = np.hypot(np.maximum(np.abs(x - .5) - .38, 0), np.maximum(np.abs(y - .5) - .38, 0)) < .115
    return Image.fromarray(np.dstack([c, c, c, m * 255.0]).clip(0, 255).astype("uint8"), "RGBA")
