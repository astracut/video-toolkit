"""Build an editable AstraCut project from four Flashback exports of the scene."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess


HERE = Path(__file__).resolve().parent
EDIT = json.loads((HERE / "edit.json").read_text(encoding="utf8"))
PACK = HERE.parents[1] / "sfxdir/local/pressure-plate"
FPS = EDIT["fps"]


def build(editor, source_folder, dest, pack=PACK):
    for cue in EDIT["sfx"]:
        if not (pack / cue["file"]).is_file():
            raise FileNotFoundError(f"See sfx/README.md or set --sfx-root. Missing {pack / cue['file']}")
    dest.mkdir(parents=True, exist_ok=True)
    project = dest / "safe-plate.starcut.json"
    output = dest / "safe-plate.mp4"
    if project.exists() or output.exists():
        raise FileExistsError(f"Use a fresh output folder: {dest}")
    mods = dest / "config/Mods"
    mods.mkdir(parents=True, exist_ok=True)
    for path in (HERE.parents[1] / "mods").glob("*.acmod"):
        shutil.copyfile(path, mods / path.name)
    env = dict(os.environ, STARCUT_CONFIG_DIR=str(mods.parent), STARCUT_MODS_DIR=str(mods))

    def cli(*args):
        command = [str(editor), "cli", str(project), *map(str, args)]
        result = subprocess.run(command, env=env, capture_output=True, check=True)
        return json.loads(result.stdout)

    def put(pointer, value):
        cli("set", pointer, json.dumps(value, ensure_ascii=False, separators=(",", ":")))

    cli("new", *EDIT["size"], FPS)
    put("/name", EDIT["title"])
    put("/tracks/0/name", "Flashback 원본")
    put("/tracks/1/name", "전환 · 충격 · 클릭")
    assets = {name: cli("import", source_folder / f"{name}.mp4")["assets"][0]
              for name in dict.fromkeys(s["roll"] for s in EDIT["shots"])}
    position = 0
    for n, shot in enumerate(EDIT["shots"]):
        identifier = cli("add-clip", assets[shot["roll"]], 1, position / FPS)["clip"]
        cli("trim-clip", identifier, shot["in_frame"] / FPS, shot["frames"] / FPS)
        put(f"/tracks/0/clips/{n}/volume", 1.45)
        position += shot["frames"]
    media = dest / "sfx"
    media.mkdir(exist_ok=True)
    for n, cue in enumerate(EDIT["sfx"]):
        audio = media / Path(cue["file"]).name
        source = pack / cue["file"]
        if source.suffix.lower() == ".mp3":
            # Native seeking in the short click's MP3 bit reservoir fails during export.
            audio = audio.with_suffix(".wav")
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", source,
                            "-ar", "48000", "-c:a", "pcm_s16le", audio], check=True)
        else:
            shutil.copyfile(source, audio)
        sound = cli("import", audio)["assets"][0]
        clip = cli("add-clip", sound, 2, cue["start"] / FPS)["clip"]
        # The third cue begins during the inaudible tail of the second.
        if n + 1 < len(EDIT["sfx"]):
            gap = EDIT["sfx"][n+1]["start"] - cue["start"]
            if cli("info")["tracks"][1]["clips"][n]["duration"] > gap / FPS:
                cli("trim-clip", clip, 0, gap / FPS)
        put(f"/tracks/1/clips/{n}/volume", cue["volume"])
    for n, title in enumerate(EDIT["titles"]):
        cli("add-text", title["text"], title["start"] / FPS, (title["end"] - title["start"]) / FPS)
        for key, value in {
            "font": "Malgun Gothic", "font_size": title["size"], "bold": True, "color": title["color"],
            "position_y": title["y"], "stroke_width": 4.0, "position_x": 0.0, "background": [0, 0, 0, 0],
            "stroke_color": [11, 26, 38, 255], "shadow_color": [9, 20, 29, 215], "shadow_distance": 4.0,
        }.items():
            put(f"/overlays/{n}/{key}", value)
    for effect in EDIT["effects"]:
        block = cli("add-filter", effect["feature"], effect["start"] / FPS, effect["frames"] / FPS)["filter"]
        for key, value in effect["values"].items():
            cli("filter-value", block, key, value)
        cli("lower-filter", block, 1)
    with (dest / "export.log").open("wb") as log:
        subprocess.run([str(editor), "--project", str(project), "--export", str(output)],
                       env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    print(project)
    print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--editor", type=Path, required=True)
    parser.add_argument("--rolls", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New folder for the project and movie")
    parser.add_argument("--sfx-root", type=Path, default=PACK, help="Folder with whoosh.wav, hit.wav and click.mp3")
    args = parser.parse_args()
    build(args.editor.resolve(), args.rolls.resolve(), args.output.resolve(), args.sfx_root.resolve())
