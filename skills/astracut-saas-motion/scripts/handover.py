"""Does a hand-over show?   python -X utf8 handover.py VIDEO FIRST LAST

Prints for each frame how much the picture changed since the one before (0-255, mean) and how much fine detail it has.
A hand-over nobody sees: the change stays on the line of its neighbours, and the detail stays level.
  one high change between low ones     the two drawings do not match (place, size, brightness, light, grain)
  detail jumps, the change is small     grain or a blur is switched on or off at once: key it
  two or three middling changes         both drawings are half clear at the same time: the picture dips. Keep the lower one whole
Read it beside view.py VIDEO out.png FIRST LAST 1. Needs ffmpeg and numpy."""
import subprocess, sys
import numpy as np

if len(sys.argv) != 4: sys.exit(__doc__)
v, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
r = subprocess.run(["ffmpeg", "-v", "error", "-i", v, "-vf", f"select=between(n\\,{a}\\,{b}),scale=960:540,format=gray",
                    "-fps_mode", "passthrough", "-f", "rawvideo", "-"], capture_output=True)
if r.returncode or len(r.stdout) < 2 * 540 * 960: sys.exit("fewer than two frames: " + r.stderr.decode("utf8", "replace")[-300:])
x = np.frombuffer(r.stdout, np.uint8).reshape(-1, 540, 960).astype(float)
change = np.abs(np.diff(x, axis=0)).mean((1, 2)); detail = np.abs(np.diff(x, axis=2)).mean((1, 2))
print("frame  change  detail")
for i in range(len(x)):
    d = change[i - 1] if i else 0.0
    near = [change[j] for j in (i - 2, i) if 0 <= j < len(change)]
    note = "  <- change" if i and d > .5 and near and d > 2.5 * max(near) else ""
    if i and abs(detail[i] - detail[i - 1]) > .25 * max(detail[i - 1], .2): note += "  <- detail"
    print(f"{a + i:5d}  {d:6.2f}  {detail[i]:6.2f}{note}")
