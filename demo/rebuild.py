"""Rebuild the edit from the owner's POV movie and private LC Replay camera rolls."""

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import tempfile

from soundtrack import write_mix


ROOT = Path(__file__).resolve().parent
EDIT = json.loads((ROOT / "edit.json").read_text(encoding="utf-8"))
FPS = EDIT["fps"]
LENGTH = sum(clip["frames"] for clip in EDIT["clips"])


def run(args, **kwargs):
    return subprocess.run(list(map(str, args)), check=True, **kwargs)


def probe_count(path):
    result = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                  "stream=nb_frames", "-of", "default=nk=1:nw=1", path], capture_output=True)
    return int(result.stdout)


def check_count(path, count):
    actual = probe_count(path)
    if actual != count:
        raise ValueError(f"{path.name} has {actual} frames, expected {count}")


def cut_picture(args):
    folder = args.work / "cuts"
    folder.mkdir(parents=True, exist_ok=True)
    width, height = EDIT["width"], EDIT["height"]

    def encode(clip):
        first, count, source = clip["first"], clip["frames"], clip["source"]
        command = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "3", "-filter_threads", "3"]
        filters = []
        if source == "pov":
            # Seek to a whole second, then count original 60 Hz frames from it.
            second, local = divmod(first, EDIT["pov_fps"])
            command += ["-ss", second, "-i", args.pov]
            x, y, w, h = clip.get("crop", EDIT["pov_crop"])
            filters += [f"trim=start_frame={local}:end_frame={local + 2 * count}",
                        "select='not(mod(n,2))'", f"setpts=N/({FPS}*TB)",
                        f"crop={w}:{h}:{x}:{y}", f"scale={width}:{height}:flags=lanczos",
                        "eq=gamma=1.07:saturation=1.08"]
        else:
            folder_in = args.rolls / source
            if clip.get("hold"):
                command += ["-loop", "1", "-framerate", FPS, "-i", folder_in / f"{first:04d}.jpg"]
            else:
                command += ["-framerate", FPS, "-start_number", first, "-i", folder_in / "%04d.jpg"]
            filters += [f"scale={width}:{height}:flags=lanczos:in_range=full:out_range=tv:out_color_matrix=bt709",
                        "curves=all='0/0.004 0.12/0.055 0.20/0.145 0.27/0.285 0.40/0.50 0.68/0.75 1/0.99'",
                        "eq=saturation=1.14", "unsharp=5:5:0.35:3:3:0.0"]
        output = folder / (clip["id"] + ".mp4")
        filters += ["setsar=1", "format=yuv420p"]
        command += ["-map", "0:v:0", "-an", "-map_metadata", "-1", "-vf", ",".join(filters),
                    "-frames:v", count, "-r", FPS, "-c:v", "libx264", "-preset", "fast", "-threads", "3",
                    "-crf", 16, "-g", FPS, "-bf", "0", "-colorspace", "bt709", "-color_primaries", "bt709",
                    "-color_trc", "bt709", "-movflags", "+faststart", output]
        run(command)
        check_count(output, count)
        print(f'{clip["id"]}: {count} frames', flush=True)
        return output

    with ThreadPoolExecutor(max_workers=2) as pool:
        files = list(pool.map(encode, EDIT["clips"]))
    concat = args.work / "cuts.ffconcat"
    concat.write_text("ffconcat version 1.0\n" + "".join(f"file 'cuts/{p.name}'\n" for p in files), encoding="utf-8")
    output = args.work / "cut-picture.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", 0, "-i", concat,
         "-c", "copy", "-an", "-movflags", "+faststart", output])
    check_count(output, LENGTH)


def render_effects(args):
    folder = Path(tempfile.mkdtemp(prefix="native-", dir=args.work))
    install = folder / "config" / "Mods"
    install.mkdir(parents=True)
    environment = dict(os.environ, STARCUT_CONFIG_DIR=str(install.parent), STARCUT_MODS_DIR=str(install))
    project = folder / "camera-effects.starcut.json"
    for effect in EDIT["effects"]:
        mod = effect["feature"].split("/")[0]
        archive = ROOT.parent / "mods" / f"{mod}-1.0.0.acmod"
        shutil.copyfile(archive, install / archive.name)

    def cli(*params, data=None):
        result = run([args.editor, "cli", project, *params], env=environment, input=data, capture_output=True)
        return json.loads(result.stdout)

    cli("new", EDIT["width"], EDIT["height"], FPS)
    asset = cli("import", args.work / "cut-picture.mp4")["assets"][0]
    cli("add-clip", asset)
    for effect in EDIT["effects"]:
        block = cli("add-filter", effect["feature"], effect["start"] / FPS, effect["frames"] / FPS)["filter"]
        lines = "".join(f"filter-value {block} {key} {value}\n" for key, value in effect["values"].items())
        cli("script", "-", data=lines.encode())
    picture = folder / "picture.mp4"
    with (folder / "export.log").open("wb") as log:
        run([args.editor, "--project", project, "--export", picture], env=environment, stdout=log, stderr=subprocess.STDOUT)
    check_count(picture, LENGTH)
    shutil.copyfile(picture, args.work / "effect-picture.mp4")
    print(f"Native project and export log: {folder}", flush=True)


def finish(args):
    args.output.parent.mkdir(parents=True, exist_ok=True)
    wav = args.work / "design.wav"
    write_mix(wav, LENGTH)
    shutil.copyfile(ROOT / "titles.ass", args.work / "titles.ass")
    # A local font copy in the private render folder helps libass find the specified font.
    fonts = args.work / "fonts"
    fonts.mkdir(exist_ok=True)
    if args.font:
        shutil.copyfile(args.font, fonts / args.font.name)
    fade_frame = LENGTH - 10
    filters = f"ass=titles.ass:fontsdir=fonts,fade=t=out:s={fade_frame}:n=9,format=yuv420p"
    run(["ffmpeg", "-v", "warning", "-y", "-i", args.work / "effect-picture.mp4", "-i", wav,
         "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "-1", "-vf", filters,
         "-af", f"loudnorm=I=-18:TP=-1.7:LRA=11,aresample=48000,atrim=end_sample={LENGTH * 48000 // FPS},asetpts=N/SR/TB",
         "-c:v", "libx264", "-preset", "slow", "-crf", 18, "-threads", "5", "-g", 60,
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", args.output], cwd=args.work)
    check_count(args.output, LENGTH)
    print(args.output, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pov", type=Path, required=True, help="Original 60 fps cockpit capture")
    parser.add_argument("--rolls", type=Path, required=True, help="Folder containing Q7/ and CarVerified/")
    parser.add_argument("--editor", type=Path, required=True, help="AstraCut executable with the cli command")
    parser.add_argument("--work", type=Path, required=True, help="Dedicated scratch folder for renders")
    parser.add_argument("--output", type=Path, required=True, help="Final .mp4 path")
    parser.add_argument("--font", type=Path, help="Locally installed Pretendard static bold/black font")
    parser.add_argument("--stage", choices=("all", "cuts", "effects", "finish"), default="all")
    args = parser.parse_args()
    for name in ("pov", "rolls", "editor", "work", "output"):
        setattr(args, name, getattr(args, name).resolve())
    if args.output == args.pov:
        parser.error("Choose a different path for the edited movie and the original recording.")
    args.work.mkdir(parents=True, exist_ok=True)
    steps = {"cuts": cut_picture, "effects": render_effects, "finish": finish}
    for name, step in steps.items():
        if args.stage in ("all", name):
            step(args)


if __name__ == "__main__":
    main()
