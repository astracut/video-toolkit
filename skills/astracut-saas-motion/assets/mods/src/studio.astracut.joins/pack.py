"""Features of studio.astracut.joins. Pixel sizes are for a picture whose short side is 1080; times are frames at 60 fps."""
NAME = "Joins"
DESCRIPTION = "Ways from one shot to the next: portal, slice, stairs, speed-through cut, shockwave and light sweep. As transitions, and as keyable effects on one layer or group."
VERSION = "1.0.0"
CAT = "Joins"
def F(id, name, d, lo, hi, **k): return dict(id=id, name=name, type="float", default=float(d), min=lo, max=hi, **k)
def I(id, name, d, lo, hi, **k): return dict(id=id, name=name, type="int", default=d, min=lo, max=hi, **k)
def B(id, name, d, **k): return dict(id=id, name=name, type="bool", default=d, **k)
def E(id, name, d, opts, **k): return dict(id=id, name=name, type="choice", default=d, options=[{"id": i, "name": n} for i, n in opts], **k)
def C(id, name, hexa, **k):
    h = hexa.lstrip("#"); return dict(id=id, name=name, type="color", default=[round(int(h[i:i + 2], 16) / 255, 4) for i in (0, 2, 4)] + [1.0], **k)
def when(param, equals): return {"visible_if": {"param": param, "equals": equals}}
PX, DEG, FR = {"unit": "pixels"}, {"unit": "degrees"}, {"unit": "frames"}
def one(shader, *inputs): return {"passes": [{"id": "main", "type": "shader", "shader": shader, "inputs": [{"name": n, "source": n, **({} if n == "source" else {"wrap": "mirror"})} for n in inputs]}]}
LAYER = {"tags": ["astracut:output-alpha"]}

CURVES = [("steady", "Steady, a little faster at the end"), ("accelerate", "Accelerate"), ("tail", "Long tail"), ("both", "Soft both ends"), ("snap", "Fast start, long tail"), ("linear", "Linear"), ("custom", "Custom bezier")]
def curve(default, name="Curve"):
    return [E("curve", name, default, CURVES, group="Time")] + [F(i, n, d, lo, hi, group="Time", **when("curve", "custom")) for i, n, d, lo, hi in
            (("x1", "Curve X1", .5, 0, 1), ("y1", "Curve Y1", 0, -2, 3), ("x2", "Curve X2", .5, 0, 1), ("y2", "Curve Y2", 1, -2, 3))]
def own(length, name="Open"):           # an effect on a clip runs on the clip's clock: start and length are its own
    return [F("start", "Starts at (below 0 = before the end)", 0, -100000, 100000, group="Time", **FR), F("length", "Takes", length, 1, 100000, group="Time", **FR),
            E("run", "Runs", "time", [("time", "By start and length"), ("keys", "By the keys below")], group="Time"), F("open", name, 0, 0, 1, group="Time", **when("run", "keys"))]
def run(name, d=0): return [E("run", "Runs", "block", [("block", "With the block"), ("keys", "By the keys below")], group="Time"),
                            F("open", name, d, 0, 1, group="Time", **when("run", "keys"))]

def shape(layer):
    return [E("shape", "Shape", "circle", [("circle", "Circle"), ("box", "Rounded box"), ("diamond", "Diamond"), ("star", "Star"), ("squircle", "Squircle")], group="Shape"),
            F("center_x", "Center X", .5, -.5, 1.5, group="Shape"), F("center_y", "Center Y", .5, -.5, 1.5, group="Shape"),
            F("ratio", "Width : height", 1.7778, .1, 10, group="Shape", **when("shape", "box")), F("corner", "Corner radius", 48, 0, 1000, group="Shape", **PX, **when("shape", "box")),
            F("first", "Size at the start", 0, 0, 4000, group="Shape", **PX), F("angle", "Angle", 0, -360, 360, group="Shape", **DEG), F("spin", "Turns by", 0, -1080, 1080, group="Shape", **DEG),
            F("feather", "Soft edge", 40, 0, 600, group="Edge", **PX), F("rim", "Rim light (use a soft edge of 2-8 px)", 0, 0, 2, group="Edge"), F("rim_width", "Rim width", 5, .5, 100, group="Edge", **PX),
            F("rim_angle", "Rim light from (0 = right, -90 = top)", -40, -360, 360, group="Edge", **DEG), C("rim_color", "Rim color", "#FFFFFF", group="Edge")]
portal = dict(id="portal", kind="transition", name="Portal", category=CAT, default_duration=.2, params=shape(0) + [
    B("close", "Closes on the old picture", False, group="Shape"), F("inside", "New picture starts at scale", 1.1, .2, 5, group="Pictures"), F("outside", "Old picture ends at scale", 1, .2, 5, group="Pictures")] + curve("steady"),
    description="The next picture opens inside a shape that grows from a point (or the old one closes into it).", render=one("portal.glsl", "from", "to"))
portal_layer = dict(id="portal-layer", kind="effect", name="Portal on a layer", category=CAT, default_duration=.2, **LAYER, params=own(12) + shape(1) + [
    B("close", "Closes instead of opens", False, group="Shape"), F("inside", "Picture starts at scale", 1.1, .2, 5, group="Pictures")] + curve("steady"),
    description="Shows this layer or group only inside a growing shape; what lies below stays visible outside.", render=one("portal_layer.glsl", "source"))
portal_fill = dict(id="portal-fill", kind="generator", name="Portal color", category=CAT, default_duration=.2, params=own(12) + [C("fill", "Color", "#F4F4F2", group="Shape")] + shape(1) + curve("steady"),
    description="A flat color that opens from a point, then fills the frame until the block ends.", render=one("portal_fill.glsl"))

def cut(): return [F("center_x", "Cut at X", .5, -.5, 1.5, group="Cut"), F("center_y", "Cut at Y", .5, -.5, 1.5, group="Cut"), F("angle", "Angle (0 = level cut)", 0, -360, 360, group="Cut", **DEG)]
def edges(): return [F("shade", "Shadow under the halves", 0, 0, 1, group="Look"), F("light", "Light on the cut edge", 0, 0, 2, group="Look"), C("light_color", "Edge light color", "#FFFFFF", group="Look"), F("shutter", "Motion blur", .5, 0, 1, group="Look")]
slice_t = dict(id="slice", kind="transition", name="Slice", category=CAT, default_duration=.6, params=cut() + [F("offset", "First slips along the cut by", 28, -2000, 2000, group="Cut", **PX), F("slip", "Slip takes", .4, .02, 1, group="Time"),
    F("turn", "Halves turn by", 0, -45, 45, group="Cut", **DEG), F("inside", "New picture starts at scale", 1.06, .2, 5, group="Pictures")] + curve("accelerate", "Curve of the parting") + edges(),
    description="The picture is cut along a line, the halves slip against each other, part and show the next one.", render=one("slice.glsl", "from", "to"))
slice_layer = dict(id="slice-layer", kind="effect", name="Slice a layer", category=CAT, default_duration=.6, **LAYER, params=own(36, "Parted") + cut() + [
    F("offset", "Slips along the cut by", 28, -2000, 2000, group="Cut", **PX), F("slip", "Slip takes", .4, .02, 1, group="Time"), F("turn", "Halves turn by", 0, -45, 45, group="Cut", **DEG),
    F("gap", "Extra gap", 0, 0, 4000, group="Cut", **PX), F("slide", "Extra slide along the cut", 0, -4000, 4000, group="Cut", **PX)] + curve("accelerate", "Curve of the parting") + edges(),
    description="Cuts this layer or group in two. By itself the halves leave the frame; with keys, gap and slide hold any position.", render=one("slice_layer.glsl", "source"))

GREY = ["#F4F4F2", "#DEDEDC", "#C4C4C3", "#A6A7A8", "#86888B", "#66686C", "#47494E", "#2A2C31"]
def bands():
    return [I("bands", "Bands", 8, 2, 16, group="Bands"), F("band_time", "One band takes", 13, 1, 120, group="Time", **FR), F("band_step", "Next band after", 2, 0, 60, group="Time", **FR),
            E("way", "Moves", "right", [("right", "To the right"), ("left", "To the left"), ("down", "Down"), ("up", "Up")], group="Bands"), B("flip", "Last band starts", False, group="Bands")] + [
            C(f"color{i + 1}", f"Color {i + 1}", g, group="Colors") for i, g in enumerate(GREY)]
stairs = dict(id="stairs", kind="transition", name="Stairs", category=CAT, default_duration=.9, params=bands(), description="Color bands cover the picture one after the other and leave in reverse order. Two times seven steps of 2 frames and 13 frames a band: 54 frames.",
    render=one("stairs.glsl", "from", "to"))
stairs_fill = dict(id="stairs-fill", kind="generator", name="Stairs color", category=CAT, default_duration=.9, params=run("Position") + bands(), description="The bands alone. The frame is covered in the middle of the block: put the cut there.", render=one("stairs_fill.glsl"))

def speed(cutparam):
    return cutparam + [F("out_scale", "Old picture ends at scale", .82, .1, 6, group="Out"), F("out_slide", "Old picture slides by (% of width)", 0, -100, 100, group="Out"),
            F("in_scale", "New picture starts at scale", 1.5, .1, 6, group="In"), F("in_slide", "New picture comes from (% of width)", 0, -100, 100, group="In"),
            F("angle", "Slide towards (0 = right, 90 = down)", 0, -360, 360, group="In", **DEG), F("center_x", "Center X", .5, -1, 2, group="Center"), F("center_y", "Center Y", .5, -1, 2, group="Center"),
            F("roll", "Roll at the cut", 0, -45, 45, group="Center", **DEG), F("shutter", "Motion blur", .5, 0, 1, group="Look"),
            E("edges", "Outside the picture", "mirror", [("mirror", "Mirror"), ("stretch", "Edge color"), ("clear", "Empty")], group="Look")]
through = dict(id="through", kind="transition", name="Speed-through cut", category=CAT, default_duration=1.0, params=speed([F("cut", "Cut at", .5, .05, .95, group="Time")]),
    description="The old picture accelerates into the cut, the new one starts oversized and settles in the same direction.", render=one("through.glsl", "from", "to"))
through_cut = dict(id="through-cut", kind="effect", name="Speed-through on a cut", category=CAT, default_duration=68 / 60, params=speed([F("cut", "Cut at frame", 28, 0, 600, group="Time", **FR)]),
    description="The same move on the whole canvas: start the block this many frames before the cut. After the block everything is at rest.", render=one("through_cut.glsl", "source"))

def wave():
    return [F("center_x", "Center X", .5, -.5, 1.5, group="Wave"), F("center_y", "Center Y", .5, -.5, 1.5, group="Wave"), F("front", "Width of the fronts", 350, 1, 3000, group="Wave", **PX),
            F("lag", "Second front starts at", .42, 0, .95, group="Time"), F("rush", "Second front accelerates", 3, 1, 8, group="Time"),
            C("tint", "First front tints", "#B9BDC3", group="Color"), F("tint_amount", "Tint amount", 1, 0, 1, group="Color"), F("push", "Push at the front", 0, -300, 300, group="Wave", **PX)]
shock = dict(id="shockwave", kind="transition", name="Shockwave", category=CAT, default_duration=20 / 60, params=wave(), description="A soft ring of tint runs out from a point, then the new theme follows from the same point.", render=one("shockwave.glsl", "from", "to"))
shock_layer = dict(id="shockwave-layer", kind="effect", name="Shockwave on a layer", category=CAT, default_duration=19 / 60, **LAYER, params=own(19, "Position") + wave(), description="For the new theme lying above the old one: tint and picture run out from a point over what is below.", render=one("shockwave_layer.glsl", "source"))

def band():
    return [F("angle", "Travels towards (0 = right, 90 = down)", 20, -360, 360, group="Light", **DEG), F("beam", "Light width", 260, 1, 3000, group="Light", **PX), F("amount", "Light", 1, 0, 2, group="Light"),
            C("color", "Light color", "#FFFFFF", group="Light"), F("glow", "Lights up the pictures", .6, 0, 3, group="Light"), F("feather", "Softness of the change", 120, 0, 3000, group="Light", **PX)]
sweep = dict(id="sweep", kind="transition", name="Light sweep", category=CAT, default_duration=24 / 60, params=band() + curve("steady"), description="A soft band of light crosses the frame; behind it lies the next world.", render=one("sweep.glsl", "from", "to"))
sweep_layer = dict(id="sweep-layer", kind="effect", name="Light sweep on a layer", category=CAT, default_duration=24 / 60, **LAYER, params=own(24, "Position") + band() + curve("steady"), description="For the new world lying above the old one: it appears behind the band of light.", render=one("sweep_layer.glsl", "source"))
sweep_light = dict(id="sweep-light", kind="generator", name="Light sweep only", category=CAT, default_duration=24 / 60, params=run("Position") + [p for p in band() if p["id"] not in ("glow", "feather")] + curve("steady"), description="The band of light alone, over whatever is below.", render=one("sweep_light.glsl"))

FEATURES = [portal, portal_layer, portal_fill, slice_t, slice_layer, stairs, stairs_fill, through, through_cut, shock, shock_layer, sweep, sweep_layer, sweep_light]

def icon():
    from PIL import Image, ImageDraw
    n = 1024; im = Image.new("RGBA", (n, n), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((32, 32, n - 32, n - 32), 208, fill=(24, 26, 29, 255))
    for i in range(6):                                                      # a stair of bands: half of the frame is the next picture
        y = 212 + i * 100; d.rectangle((196, y, 828, y + 100), fill=(70, 73, 78, 255)); d.rectangle((196, y, 700 - i * 84, y + 100), fill=(245, 245, 245, 255))
    return im.resize((256, 256), Image.LANCZOS)
