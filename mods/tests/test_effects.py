"""Exercise the distributed archives through the same CLI that ships with AstraCut."""

import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile


MODS = Path(__file__).resolve().parents[1]
FEATURES = {
    "astracut.framing": ["detail", "pullback", "roll", "card"],
    "astracut.emphasis": ["row", "exclude", "lantern", "panel"],
    "astracut.atmosphere": ["recall", "blackout", "tape", "bars", "burst"],
}
IDS = tuple(FEATURES)
FPS = 30


def run(*args, env=None, data=None):
    result = subprocess.run(args, input=data, capture_output=True, env=env, timeout=180)
    if result.returncode:
        raise AssertionError(result.stderr.decode("utf-8", errors="replace")[-4000:])
    return result.stdout


def archives():
    return [MODS / f"{mod_id}-1.0.0.acmod" for mod_id in IDS]


class PackageTests(unittest.TestCase):
    def test_each_archive_contains_exactly_the_installable_source(self):
        for mod_id, archive in zip(IDS, archives()):
            with self.subTest(mod_id=mod_id):
                self.assertTrue(archive.is_file(), f"Missing installable archive: {archive.name}")
                with zipfile.ZipFile(archive) as package:
                    self.assertEqual(set(package.namelist()), {"icon.png", "main.rhai", "manifest.json"})
                    for name in package.namelist():
                        self.assertEqual(package.read(name), (MODS / mod_id / name).read_bytes())


class RenderTests(unittest.TestCase):
    def exercise(self, folder, width, height):
        host = os.environ.get("ASTRACUT_BIN") or shutil.which("starcut")
        self.assertTrue(host, "Set ASTRACUT_BIN to the editor executable with the cli command")
        environment = dict(os.environ, STARCUT_CONFIG_DIR=str(folder / "config"),
                           STARCUT_MODS_DIR=str(folder / "config" / "Mods"))
        install = Path(environment["STARCUT_MODS_DIR"])
        install.mkdir(parents=True)
        for archive in archives():
            self.assertTrue(archive.is_file(), f"Missing installable archive: {archive.name}")
            shutil.copyfile(archive, install / archive.name)

        project = folder / "test.starcut.json"

        def cli(*args, data=None):
            return json.loads(run(host, "cli", project, *map(str, args), env=environment, data=data))

        # The off-axis white dot and black marker expose both scale and rotation.
        image = folder / "target.png"
        boxes = ("drawbox=x=iw*.08:y=ih*.88:w=iw*.04:h=ih*.06:color=white:t=fill,"
                 "drawbox=x=iw*.648:y=ih*.30:w=iw*.064:h=ih*.06:color=white:t=fill,"
                 "drawbox=x=iw*.43:y=ih*.48:w=iw*.04:h=ih*.04:color=black:t=fill")
        run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=0x387ab0:s={width}x{height}",
            "-vf", boxes, "-frames:v", "1", image)
        cli("new", width, height, FPS)
        asset = cli("import", image)["assets"][0]
        clip = cli("add-clip", asset)["clip"]
        starts = {}
        cursor = 2
        target = dict(center_x=.68, center_y=.33, zoom=2)
        settings = {"detail": target, "pullback": target, "card": dict(box_w=.36, box_h=.28),
                    "panel": dict(box_w=.5, box_h=.5)}
        for mod, names in FEATURES.items():
            for name in names:
                starts[name] = cursor
                block = cli("add-filter", f"{mod}/{name}", cursor / FPS, 13 / FPS)["filter"]
                if name in settings:
                    script = "".join(f"filter-value {block} {k} {v}\n" for k,v in settings[name].items())
                    cli("script", "-", data=script.encode())
                cursor += 14
        cli("add-filter", "astracut.atmosphere/blackout", cursor / FPS, 1 / FPS)
        cli("trim-clip", clip, 0, (cursor + 2) / FPS)

        movie = folder / "frames.mp4"
        run(host, "--project", project, "--export", movie, env=environment)
        pixels = run("ffmpeg", "-v", "error", "-i", movie, "-map", "0:v:0",
                     "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
        stride = width * height * 3
        self.assertEqual(len(pixels), (cursor + 2) * stride)

        def rgb(frame, x=.5, y=.5):
            offset = frame * stride + (round(y * height) * width + round(x * width)) * 3
            return tuple(pixels[offset:offset+3])

        def sat(pixel):
            return max(pixel) - min(pixel)

        base = rgb(0)
        self.assertGreater(sat(base), 85)
        self.assertGreater(min(rgb(starts["detail"] + 6)), 214)
        self.assertGreater(min(rgb(starts["pullback"])), 214)
        for frame in [starts["detail"], starts["detail"]+12, starts["pullback"]+12, cursor+1]:
            self.assertLess(max(abs(a-b) for a,b in zip(rgb(frame), base)), 12)
        self.assertGreater(rgb(starts["row"]+6)[2], 145)
        self.assertLess(rgb(starts["row"]+6, .5, .1)[2], 100)
        self.assertGreater(rgb(starts["exclude"]+10)[0], 170)
        self.assertGreater(rgb(starts["lantern"]+6)[2], 145)
        self.assertLess(rgb(starts["lantern"]+6, .1, .1)[2], 100)
        self.assertGreater(max(rgb(starts["panel"]+9, .25, .5)[0:2]), 165)
        self.assertLess(sat(rgb(starts["recall"])), 12)
        self.assertGreater(sat(rgb(starts["recall"]+12)), 85)
        for frame in [starts["blackout"]+6, cursor]:
            self.assertLess(max(rgb(frame)), 10)
        self.assertLess(sat(rgb(starts["tape"]+6)), 22)
        self.assertTrue(any(abs(rgb(starts["bars"]+6, .5, y)[0]-base[0]) > 80
                            for y in (.08,.22,.37,.49,.63,.8,.93)))
        self.assertGreater(min(rgb(starts["burst"])), 148)

        # Track the black marker relative to the pivot in pixels. A single fixed
        # sample can stay inside a rotated rectangle even when the angle is right.
        def direction(frame):
            blue = pixels[frame*stride+2:(frame+1)*stride:3]
            dots = [i for i,v in enumerate(blue) if v < 35]
            self.assertTrue(dots)
            dx = sum(width/2 - (i % width + .5) for i in dots)
            dy = sum(height/2 - (i // width + .5) for i in dots)
            return math.degrees(math.atan2(dy, dx))

        for name, degrees in (("roll", 8.5), ("card", 36)):
            end = starts[name]+12
            self.assertAlmostEqual(direction(end) - direction(0), degrees, delta=1.6)
            self.assertEqual(min(rgb(end, .10, .91)) > 210, name == "card")
            for x in (.01,.99):
                for y in (.01,.99):
                    self.assertGreater(rgb(end,x,y)[2], 125, name)

    def test_exports(self):
        for w, h in ((512,288), (288,512)):
            with self.subTest(size=(w,h)), tempfile.TemporaryDirectory() as tmp:
                self.exercise(Path(tmp), w, h)


if __name__ == "__main__":
    unittest.main()
