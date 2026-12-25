"""Writes v3-golden.json from a PRE-v4 plan.py: python -X utf8 capture_v3.py <scripts dir of the pre-v4 skill>."""
import json
import os
import sys

sys.path.insert(0, sys.argv[1])
import plan as P  # noqa: E402  (the pre-v4 module)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import golden_util as G  # noqa: E402

cmds, _ = G.compile_template(P)
with open(G.GOLDEN, "w", encoding="utf-8") as f:
    json.dump(cmds, f, ensure_ascii=False, sort_keys=True, indent=0)
print(len(cmds), "commands,", len(G.keyframes(cmds)), "keyframe sets ->", G.GOLDEN)
