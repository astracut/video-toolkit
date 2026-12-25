"""Validate each source folder and create its .acmod archive with AstraCut."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess


ROOT = Path(__file__).resolve().parent
MOD_IDS = ("astracut.framing", "astracut.emphasis", "astracut.atmosphere")


def call(host, name, **options):
    messages = [
        {"id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-11-25", "capabilities": {},
            "clientInfo": {"name": "video-toolkit", "version": "1.0.0"},
        }},
        {"method": "notifications/initialized"},
    ]
    for index, mod_id in enumerate(MOD_IDS, 2):
        messages.append({"id": index, "method": "tools/call", "params": {
            "name": name, "arguments": {"mod_id": mod_id, **options},
        }})
    data = "".join(json.dumps({"jsonrpc": "2.0", **msg}) + "\n" for msg in messages)
    proc = subprocess.run([host, "--mods-mcp", "--workspace", ROOT], input=data,
                          capture_output=True, text=True, encoding="utf-8", timeout=90, check=True)
    responses = {item["id"]: item for item in map(json.loads, proc.stdout.splitlines())}
    for index, mod_id in enumerate(MOD_IDS, 2):
        item = responses[index]
        if "error" in item:
            raise SystemExit(f"{mod_id}: {item['error']}")
        result = item["result"]
        payload = result["content"][0]["text"]
        if result.get("isError"):
            raise SystemExit(f"{mod_id}: {payload}")
        info = json.loads(payload)
        print(f"{name} {mod_id}  {info.get('archive', info['hash'])}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=os.environ.get("ASTRACUT_BIN") or shutil.which("starcut"),
                        help="AstraCut editor executable (or set ASTRACUT_BIN)")
    parser.add_argument("--replace", action="store_true", help="replace the existing archives")
    args = parser.parse_args()
    if not args.host:
        parser.error("Supply --host or ASTRACUT_BIN")
    for mod_id in MOD_IDS:
        target = ROOT / f"{mod_id}-1.0.0.acmod"
        if target.exists() and not args.replace:
            parser.error(f"{target.name} already exists. Use --replace to rebuild.")
    call(args.host, "mod_validate")
    call(args.host, "mod_package", replace=args.replace)


if __name__ == "__main__":
    main()
