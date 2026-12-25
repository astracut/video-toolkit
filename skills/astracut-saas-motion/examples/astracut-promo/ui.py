"""Render the parts of ui.html to transparent pictures: python -X utf8 ui.py TOTAL --root WORK   (TOTAL = length of the film as shown on the clock, 00:00:26:50)
Writes WORK/assets/ui-*.png (2x), ui-*.txt (left top right bottom in the 2x page) and shadow.png. Needs Chrome: CHROME=path if it is not in Program Files."""
import os, subprocess, sys
from PIL import Image, ImageFilter, ImageDraw
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from film import ROOT, font_file
R = ROOT.replace("\\", "/"); os.makedirs(R + "/ui", exist_ok=True)
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui.html"), encoding="utf8").read().replace("TOTAL", sys.argv[1])
src = src.replace("FONTS", "file:///" + os.path.dirname(font_file("Inter-SemiBold.ttf")).replace("\\", "/"))
open(R + "/ui/_ui.html", "w", encoding="utf8").write(src); CH = os.environ.get("CHROME", "C:/Program Files/Google/Chrome/Application/chrome.exe")
def shot(id, s): subprocess.run([CH, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files", "--default-background-color=00000000", f"--force-device-scale-factor={s}", "--user-data-dir=" + os.path.normpath(R + "/chrome"), "--window-size=1600,820", "--screenshot=" + os.path.normpath(f"{R}/ui/{id}.png"), "file:///" + R.replace("\\", "/") + "/ui/_ui.html" + ("" if id == "all" else "#" + id)], capture_output=True)
for n in "win menu media player details ripple timeline".split():
    shot(n, 2); im = Image.open(f"{R}/ui/{n}.png").convert("RGBA"); b = im.getbbox(); b = (b[0]//2*2, b[1]//2*2, (b[2] + 1)//2*2, (b[3] + 1)//2*2); im.crop(b).save(f"{R}/assets/ui-{n}.png"); open(f"{R}/assets/ui-{n}.txt", "w").write(" ".join(map(str, b))); print(n, b)
shot("all", 1)
S = Image.new("L", (1000, 610), 0); ImageDraw.Draw(S).rounded_rectangle((100, 100, 900, 510), 9, fill=150); S = S.filter(ImageFilter.GaussianBlur(24)); o = Image.new("RGBA", S.size, (4, 4, 12, 255)); o.putalpha(S); o.save(R + "/assets/shadow.png")
