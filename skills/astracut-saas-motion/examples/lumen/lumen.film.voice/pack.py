"""lumen.film.voice: the bars of a voice, the audience they turn into, and the words a voice says."""
from PIL import Image, ImageDraw
NAME = "Voice"
VERSION = "1.0.0"
DESCRIPTION = "A voice as round bars: mumbled in front of an edge, full behind it. The bars can stand on a floor and turn into people who jump on the beat. With it: words that are muffled until the edge has passed, and the light a lit screen throws."


def icon():
    im = Image.new("RGBA", (512, 512)); g = ImageDraw.Draw(im); g.rounded_rectangle((0, 0, 511, 511), 122, fill="#EA3F30")
    g.ellipse((166, 70, 346, 250), fill="#F3D5D4")
    for i, h in enumerate((110, 170, 130, 190, 100)): g.rounded_rectangle((96 + i*68, 452 - h, 140 + i*68, 452), 22, fill="#160B0D")
    return im.resize((256, 256), Image.LANCZOS)


def CAM():
    return [F("cam_x", "Camera X", 0, -20000, 20000, "px", "Camera"), F("cam_y", "Camera Y", 0, -20000, 20000, "px", "Camera"), F("zoom", "Zoom", 1, .01, 100, None, "Camera")]


CANVAS = F("canvas", "Design height", 1080, 16, 16384, "px", "Setup")
FEATURES = [
    feature("voice", "generator", "Voice to people", "Round bars of a voice. Behind the edge they are full, in front of it they are a mumble. Stand puts them on a floor, People turns every bar into a listener.", CAM() + [
        F("x", "First bar X", -500, -20000, 20000, "px"), F("y", "Middle line Y", 0, -20000, 20000, "px"), F("count", "Bars", 24, 1, 400), F("first", "First bar number", 0, 0, 400), F("pitch", "Spacing", 34, 2, 2000, "px"),
        F("width", "Bar width", 18, 1, 1000, "px"), F("height", "Full height", 300, 1, 4000, "px"), F("rough", "Mumbled height", .28, 0, 1), F("take", "Take", 1, 0, 1000),
        F("front", "Clean up to X", 20000, -20000, 20000, "px"), F("band", "Edge width", 120, 1, 4000, "px"), F("kick", "Jump at the edge", .35, 0, 3), F("upto", "Spoken up to X", 20000, -20000, 20000, "px"),
        F("tremble", "Mumble trembles", 0, 0, 1), F("dance", "Bars move on the beat", 0, 0, 1), F("stand", "Stand on the floor", 0, 0, 1), F("floor_y", "Floor Y", 300, -20000, 20000, "px"), F("even", "Same height", 0, 0, 1),
        F("people", "Bars to people", 0, 0, 1), F("body", "Body width", 60, 1, 4000, "px", "People"), F("tall", "Person height", 220, 1, 8000, "px", "People"),
        F("hop", "Hop", 0, 0, 2000, "px", "People"), F("beat", "Beat", 0, -1000, 1000, None, "People"), F("arms", "Raised arms", 0, 0, 1, None, "People"),
        F("rim", "Edge light width", 0, 0, 400, "px", "Light"), F("light_x", "Light X", 0, -20000, 20000, "px", "Light"), F("light_y", "Light Y", -400, -20000, 20000, "px", "Light"), F("lit", "Edge light", 0, 0, 1, None, "Light"),
        F("ring_x", "Ring X", 0, -40000, 40000, "px", "Ring"), F("ring_y", "Ring Y", 0, -40000, 40000, "px", "Ring"), F("ring_r", "Ring radius", 0, 0, 40000, "px", "Ring", note="Inside the ring the ink changes: the edge of a colour that floods the screen."), C("over_ink", "Ink inside the ring", "#160B0D", "Ring"), F("level", "Opacity", 1, 0, 1), C("ink", "Clean", "#F3D5D4"), C("dull", "Mumbled", "#4C2327"), C("glow", "Edge light", "#EA3F30", "Light"), CANVAS],
        [P("main", "voice.glsl", [])], "Voice", seconds=6.0),
    feature("say", "effect", "Muffled to clear", "Words are blurred, dark and swaying in front of the edge and clear behind it. Goes over a group that holds only the words.", [
        F("front", "Clear up to X", -20000, -20000, 20000, "px"), F("band", "Edge width", 160, 1, 4000, "px"), F("upto", "Spoken up to X", 20000, -20000, 20000, "px"),
        F("blur", "Blur", 9, 0, 60, "px"), F("sway", "Sway", 9, 0, 200, "px"), F("dim", "Muffled opacity", .75, 0, 1), F("tint", "Muffled colour", 1, 0, 1), F("time_scale", "Speed", 1, 0, 10), C("dull", "Muffled", "#A6747B"), F("ring_x", "Ring X", 0, -40000, 40000, "px", "Ring"), F("ring_y", "Ring Y", 0, -40000, 40000, "px", "Ring"), F("ring_r", "Ring radius", 0, 0, 40000, "px", "Ring", note="Inside the ring the ink changes: the edge of a colour that floods the screen."), C("over_ink", "Ink inside the ring", "#160B0D", "Ring"), CANVAS],
        [P("main", "say.glsl", ["source"])], "Voice"),
    feature("spill", "generator", "Light of a screen", "The light that a lit card or a lit dot throws on the dark around it. No bands.", CAM() + [
        F("x", "X", 0, -20000, 20000, "px"), F("y", "Y", 0, -20000, 20000, "px"), F("width", "Width", 600, 0, 20000, "px"), F("height", "Height", 600, 0, 20000, "px"), F("reach", "Reach", 400, 1, 8000, "px"),
        F("down", "Falls down", 0, 0, 1), F("amount", "Light", .5, 0, 1), C("color", "Colour", "#EA3F30"), CANVAS],
        [P("main", "spill.glsl", [])], "Voice", seconds=6.0),
]
