"""Contact sheet with frame numbers: python -X utf8 view.py VIDEO OUT.png F0 F1 STEP COLS [WIDTH]   (one picture every STEP frames, WIDTH px wide, default 480)"""
import subprocess, sys, os
from PIL import Image, ImageDraw, ImageFont
if len(sys.argv) < 7: sys.exit(__doc__)
v, out, a, b, st, cols = sys.argv[1], sys.argv[2], *map(int, sys.argv[3:7]); w = int(sys.argv[7]) if len(sys.argv) > 7 else 480
h = w * 9 // 16; r = subprocess.run(["ffmpeg", "-v", "error", "-i", v, "-vf", f"select='between(n,{a},{b})*not(mod(n-{a},{st}))',scale={w}:{h}", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
n = len(r) // (w*h*3)
if not n: sys.exit(f"no frames {a}-{b} in {v}")
rows = -(-n // cols); S = Image.new("RGB", (cols*(w+4), rows*(h+4)), "#777"); d = ImageDraw.Draw(S)
for i in range(n):
    x, y = (i % cols)*(w+4), (i // cols)*(h+4); S.paste(Image.frombytes("RGB", (w, h), r[i*w*h*3:(i+1)*w*h*3]), (x, y)); d.rectangle((x, y, x+40, y+15), fill="#fff"); d.text((x+3, y+2), str(a + i*st), fill="#c00")
S.save(out); print(n, S.size)
