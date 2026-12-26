"""Lumen launch film, 1920x1080, 60 fps. Frames are film frames, sizes are pixels of the world (camera zoom 1).
python -X utf8 lumen.py NAME [x] --root WORK      x also exports. DRAFT=0.5 = half size."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from film import *
OUT, HERO, TRUCK, PAN, SOFT = [.1, .9, .2, 1], [.5, 0, 0, 1], [.7, 0, .1, 1], [.3, 0, .05, 1], [.4, 0, .2, 1]   # what this film was timed with; a new film takes film.py's (gentler) and longer moves
from PIL import Image, ImageDraw, ImageFont
M, V = "studio.astracut.motif/", "lumen.film.voice/"
NIGHT, ROOM, DEEP, FOG, PALE, LIGHT, RED, PINK = "#1C0D10", "#0E0608", "#4C2327", "#A6747B", "#F3E5DE", "#F3D5D4", "#EA3F30", "#FBC0E7"   # measured on references with palette.py
FONT, SP, FS = "Inter ExtraBold", -.035, 210
_F = ImageFont.truetype(font_file("Inter-ExtraBold.ttf"), 1000)
def adv(t, fs=FS): return sum(_F.getlength(k) for k in t)/1000*fs/1.2102 + (len(t) - 1)*SP*fs
def lerp(a, b, k): return a + (b - a)*k
def ease(f, a, b, c): return bez(c, (f - a)/(b - a))
def flat(name, color, wh=(32, 18)):
    p = os.path.join(ROOT, "assets", name + ".png"); Image.new("RGBA", wh, tuple(rgba(color))).save(p); return p
def disc(color):
    p = os.path.join(ROOT, "assets", "dot.png"); im = Image.new("RGBA", (1040, 1040)); ImageDraw.Draw(im).ellipse((20, 20, 1020, 1020), fill=color); im.resize((520, 520), Image.LANCZOS).save(p); return p

# ---------------------------------------------------------------- the clock of the film
PULL, SEE, STOP, DIVE = 88, 150, 178, 184
CUT = [236, 286, 320, 392]                                   # um, uh, like, you know
RET, DONE, WHOLE = 352, 436, 478
JUMP = WHOLE + 98                                            # the clean sentence stands for 8 words x 12 f, then its full stop is pressed
FLOOD, BACK, HALL, OUT_ = JUMP + 30, JUMP + 118, JUMP + 192, JUMP + 236      # the screen is red; the camera backs out; the hall; to the name
END = OUT_ + 180                                             # the last line is whole at OUT_ + 92 and stands for 84 f

# ---------------------------------------------------------------- the memo: two rows of words with their voice above them
GAP, SPACE, PITCH, BAR, TALL = 62, 50, 34, 18, 300; WS_ = "\u2004"                 # a word space as wide as the gaps between the pieces
YB = (-400, 196); YW = (-155, 441)
ROWS = [["um", "the" + WS_ + "best", "uh", "ideas", "like", "happen"], ["on", "you" + WS_ + "know", "the walk home"]]
FILL = {"um": 0, "uh": 1, "like": 2, "you" + WS_ + "know": 3}
CLOSE = [0.45, 0, 0.08, 1]; GAPS = (8, 8, 8, 15)                # frames after the cut in which the gap starts to close: the last one waits until the fallen word is out of the way
# how a cut word falls, each by its own weight: frames, way in x, turn, size at the end, hop. Short ones tumble, the long one just sinks
FALLS = [(25, -210, -46, 2.2, 52), (31, 160, 21, 2.7, 34), (27, -120, -15, 2.4, 44), (28, -170, 12, 2.6, 14)]
def width(w): return adv("the") + adv("walk") + adv("home") + 2*SPACE if w == "the walk home" else adv(w)
LEFT0 = {}
for r in ROWS:
    x = 0
    for w in r: LEFT0[w] = x; x += width(w) + GAP
ROUGH1 = LEFT0["happen"] + width("happen")
def left(w, f):
    """The left end of a word at a frame: the gaps of the words that were cut before it have closed."""
    row = next(r for r in ROWS if w in r); x = LEFT0[w]
    for v in row[:row.index(w)]:
        if v in FILL: x -= (width(v) + GAP)*ease(f, CUT[FILL[v]] + GAPS[FILL[v]], CUT[FILL[v]] + GAPS[FILL[v]] + 19, CLOSE)
    return x
def front_of(w, f): return -20000 if w in FILL else front(row_of(w), f)
def row_of(w): return 0 if w in ROWS[0] else 1
CLEAN = {w: left(w, 9999) for r in ROWS for w in r}
E1 = CLEAN["happen"] + width("happen"); E2 = CLEAN["the walk home"] + width("the walk home")

# ---- the dot writes: quick on words, it hangs on the "uh"
say = Track((0, 150, LIN), (8, 262, SOFT), (15, 296, [0.3, 0, 0.4, 1]), (36, LEFT0["uh"] - 30, [0.2, 0.4, 0.5, 1]), (54, LEFT0["ideas"] - 24, [0.4, 0, 0.4, 1]), (70, LEFT0["like"] - 40, [0.3, 0, 0.5, 1]), (PULL, LEFT0["happen"] - 34, [0.3, 0, 0.4, 1]), (PULL + 26, ROUGH1 + 20))
write2 = Track((PULL + 26, -40, LIN), (PULL + 28, -40, [0.3, 0, 0.6, 1]), (STOP + 2, 2400))
# ---- the play head cleans: (frame, x) on each row
P = -44
head = Track((0, P, LIN), (CUT[0] + 17, P, [0.4, 0, 0.35, 1]), (CUT[1] - 4, CLEAN["ideas"] - 36, LIN), (CUT[1] + 13, CLEAN["ideas"] - 36, [0.4, 0, 0.35, 1]), (CUT[2] - 2, CLEAN["happen"] - 36, LIN), (CUT[2] + 12, CLEAN["happen"] - 36, [0.4, 0, 0.4, 1]), (RET, E1 + 40))
head2 = Track((RET, P, LIN), (RET + 28, P, [0.4, 0, 0.4, 1]), (CUT[3] - 2, CLEAN["the walk home"] - 36, LIN), (CUT[3] + 14, CLEAN["the walk home"] - 36, [0.35, 0, 0.3, 1]), (DONE, E2 + 60))
def front(row, f): return -20000 if (row == 0 and f < CUT[0] + 4) or (row == 1 and f < RET + 20) else 20000 if (row == 0 and f > RET + 14) or (row == 1 and f > DONE + 8) else (head if row == 0 else head2).at(f) + (max(0, f - RET)*30 if row == 0 else max(0, f - DONE)*30)

# ---------------------------------------------------------------- the phone round the memo
PHW, PHH = 3300, 6900; PHX, PHY = 1310, 900; PS = 3.0
BTN = (PHX, PHY + 2560); BR = 330

# ---------------------------------------------------------------- the show
CX, CY = 1000, 120; SIDE = 1080                              # the cover
TS = 1.62; TX = CX - 446; LINE = [(TX, CY - 300), (TX, CY - 58), (TX, CY + 184)]
HOLE = (E2 + 48, YW[1] + 42)                                 # where the full stop sits
SUN = (CX + 226, CY - 166, 220)
def big(f, d=0): return ease(f, BACK + d, HALL - 16 + d, [0.55, 0, 0.12, 1])                       # 0 = the poster fills the screen, 1 = it is a square cover
WS = 2.1; WX = CX - 860; WIDE = [(WX, CY - 262), (WX + (adv("the") + SPACE)*WS, CY - 262), (WX, CY + 62)]; SUNW = (CX + 548, CY + 214, 306)

# ---------------------------------------------------------------- the camera: one way through the film
def dolly(a, b, k):
    """From pose a to pose b (x, y, zoom): even in the eye, the middle goes along with the distance."""
    z = math.exp(lerp(math.log(a[2]), math.log(b[2]), k)); u = (1/z - 1/a[2])/(1/b[2] - 1/a[2]) if abs(a[2]/b[2] - 1) > .02 else k
    return (lerp(a[0], b[0], u), lerp(a[1], b[1], u), z)
def smooth(tr, f, n=9): return sum(tr(f + i)*(n + 1 - abs(i)) for i in range(-n, n + 1))/(n + 1)**2
def SMOOTH01(k): k = max(0, min(1, k)); return k*k*(3 - 2*k)
def soft(a, b, k, s=1): return s*-k*math.log(math.exp(-s*a/k) + math.exp(-s*b/k)) if abs(a - b) < 30*k else (min(a, b) if s > 0 else max(a, b))
def writing(f): return (soft(smooth(lambda q: say.at(max(0, min(q, PULL + 4))), f, 10) - 190, 470, 60, -1), -284, lerp(1.5, 1.14, SMOOTH01(f/PULL)))
P1 = (PHX - 60, PHY + 330, .158); TILT = (-12, 27, -33)                       # yaw, pitch, roll of the phone picture; A2 = (640, -300, 1.14)
_lean = Track((0, 1.36, LIN), (CUT[0] + 2, 1.36, [0.4, 0, 0.3, 1]), (CUT[1] - 8, 1.17, [0.5, 0, 0.3, 1]), (CUT[1] + 8, 1.30, [0.4, 0, 0.4, 1]), (CUT[2] + 6, 1.18, [0.4, 0, 0.5, 1]), (RET, 1.04))
def lean(f): return smooth(_lean.at, f, 6)
def inside(x, z): return soft(x, PHX - PHW/2 + 960/z + 60, 40, -1)            # the edge of the phone stays outside the picture
def playing(f): return (inside(soft(smooth(head.at, f, 12) + lerp(640, 200, min(1, max(0, (f - CUT[0])/90)))/lean(f), E1 - 380, 60), lean(f)), -352, lean(f))
def second(f): return (soft(smooth(head2.at, f, 10) + 640 - P, E2 - 340, 60), 226, 1.06)
P2 = (E1/2 + 8, 24, .80); P3 = (CX, CY, 1.0); P4 = (CX, CY + 226, .62)
ICON, IX, IY = 250, -430, -70; zi = ICON/SIDE; P5 = (CX - IX/zi, CY - IY/zi, zi)
def on(p, f, f0, rate): return (p[0], p[1], p[2]*(1 + rate*(f - f0)))
p1 = lambda f: on(P1, f, SEE, -.0009)
p2 = lambda f: P2                                            # eight words to read: the camera stands
p3 = lambda f: on(P3, f, JUMP + 72, .0005)
p4 = lambda f: on(P4, f, HALL, -.0008)
_memo = {}
def cam(f):
    if f in _memo: return _memo[f]
    if f < PULL: p = writing(f)
    elif f < DIVE: p = dolly(writing(PULL), p1(f), ease(f, PULL, SEE, [0.55, 0, 0.12, 1]))
    elif f < CUT[0] + 2: p = dolly(p1(f), playing(CUT[0] + 2), ease(f, DIVE, CUT[0] + 2, [0.6, 0, 0.18, 1]))
    elif f < RET: p = playing(f)
    elif f < RET + 32: k = ease(f, RET, RET + 32, [0.55, 0, 0.15, 1]); a, b = playing(RET), second(RET + 32); p = (lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k) - .10*math.sin(math.pi*k))
    elif f < DONE - 12: p = second(f)
    elif f < JUMP: p = dolly(second(DONE - 12), p2(f), ease(f, DONE - 12, WHOLE, [0.35, 0, 0.1, 1]))
    elif f < BACK: p = dolly(p2(f), p3(f), ease(f, JUMP + 2, JUMP + 72, [0.4, 0, 0.05, 1]))
    elif f < OUT_: p = dolly(p3(f), p4(f), ease(f, BACK, HALL, [0.6, 0, 0.12, 1]))
    else: p = dolly(p4(f), P5, ease(f, OUT_, OUT_ + 60, [0.5, 0, 0.08, 1]))
    _memo[f] = p; return p
cx, cy, cz = (lambda f: cam(f)[0]), (lambda f: cam(f)[1]), (lambda f: cam(f)[2])
def scr(x, y, f): c = cam(f); return (x - c[0])*c[2], (y - c[1])*c[2]
def camblur(c, a, b, off=0, above=None):
    d = lambda fn, f: fn(f + .5) - fn(f - .5)
    c.mod(M + "camera-blur", "Camera blur", start=a - off, end=b - off, above=above, params=dict(shutter=170.0), keys=dict(speed_x=lambda f: -d(cx, f + off)*cz(f + off), speed_y=lambda f: -d(cy, f + off)*cz(f + off), grow=lambda f: d(lambda g: math.log(cz(g)), f + off)))

# ---------------------------------------------------------------- pieces: a word with its voice is one group
E_A = FLOOD + 6
flood = Track((JUMP, 25, LIN), (JUMP + 6, 25, [0.62, 0, 0.3, 1]), (FLOOD, 2500))
def ringed(f): return flood.at(f) if f > JUMP + 6 else 0
def play(f): return .30*ease(f, DONE + 4, DONE + 16, SOFT)*(1 - ease(f, DONE + 22, WHOLE, SOFT))       # the bars are still while the sentence is read
def pulse(f): return (f - HALL)/30
def bars(c, w, k, x0, y0, off=0, n=None):
    r = row_of(w); i = list(LEFT0).index(w)
    c.mod(V + "voice", "Voice", above="bottom", params=dict(x=x0 + BAR/2*k, y=y0, count=float(n or int((width(w) + PITCH - BAR)//PITCH)), pitch=PITCH*k, width=BAR*k, height=TALL*k, rough=.34, take=float(i + 2), band=70*k, kick=.42, tremble=1.0, ink=LIGHT, dull="#86505A"),
          keys=dict(dance=play, beat=pulse, front=lambda f: (front_of(w, f) - left(w, f))*k + x0 if abs(front_of(w, f)) < 19000 else front_of(w, f), upto=lambda f: ((say if r == 0 else write2).at(f) - LEFT0[w])*k + x0 if f <= STOP + 2 else 20000))
def words(c, t, k, x0, w, dx=0, ring=None):
    r = row_of(w); fs = FS*k
    c.text(t, x=x0 + adv(t, fs)/2, size=fs, color=PALE, font=FONT, spacing=SP)
    ks = dict(front=lambda f: (front_of(w, f) - left(w, f) - dx)*k + x0 if abs(front_of(w, f)) < 19000 else front_of(w, f), upto=lambda f: ((say if r == 0 else write2).at(f) - LEFT0[w] - dx)*k + x0 if f <= STOP + 2 else (20000 if not ring or f < OUT_ - 6 else x0 + adv(t, fs) + 80 - (adv(t, fs) + 180)*ease(f, OUT_ - 6 + dx/140, OUT_ + 8 + dx/140, [0.5, 0, 0.6, 1])))
    if ring: ks.update(ring_x=lambda f: ring(f)[0], ring_y=lambda f: ring(f)[1], ring_r=lambda f: ring(f)[2])
    c.mod(V + "say", "Muffled to clear", params=dict(blur=7.0*k, sway=8.0*k, band=90*k, dull=FOG, dim=.88), keys=ks)
R = 1.25; PAD = 90
def piece(w):
    wd = width(w); c = Comp("Word · " + w, E_A, round((wd + 2*PAD)*R), 860); x0 = -wd/2*R
    bars(c, w, R, x0, -122*R)
    t = Comp("Letters · " + w, E_A, round(max(wd*R/.6, wd*R + 460)), 330); words(t, w, R, x0, w); c.group(t, y=122*R)
    return c
RT = 2.0
TITLE = ["the", "walk", "home"]; TDX = [0, adv("the") + SPACE, adv("the") + adv("walk") + 2*SPACE]
stack = [Track((JUMP + 14 + d, 0, [0.5, 0, 0.05, 1]), (JUMP + 60 + d, 1)) for d in (0, 5, 15)]
def title_pose(i, f):
    """middle x, y and size of a word of the title: first it stands in the row, then in the poster."""
    k = stack[i].at(f); w = adv(TITLE[i]); x0 = left("the walk home", f) + TDX[i]; s = lerp(1, TS, k)
    b = big(f); bx = big(f, (0, 7, 0)[i]); by = big(f, (0, -5, -7)[i]); s1 = lerp(WS, TS, b); s = lerp(1, s1, k)
    return lerp(x0 + w/2, lerp(WIDE[i][0], LINE[i][0], bx) + w*s1/2, k), lerp(YW[1], lerp(WIDE[i][1], LINE[i][1], by), k), s
def title_word(i, dur):
    t = TITLE[i]; c = Comp("Title · " + t, dur, round(adv(t)*RT/.6), 560)
    def ring(f): x, y, s = title_pose(i, f); return ((HOLE[0] - x)/s*RT, (HOLE[1] - y)/s*RT, ringed(f)/s*RT) if f < FLOOD + 12 else (0, 0, 20000)
    words(c, t, RT, -adv(t)/2*RT, "the walk home", TDX[i], ring); return c
_t = {}
def title(i): return _t.setdefault(i, title_word(i, OUT_ + 20))

# ---------------------------------------------------------------- 1 Memo
def dot_pose(f):
    """x, y and radius of the red dot: it writes, it is the button, it is the head of the play line, it is the full stop."""
    top = lambda r: YB[r] - 236
    if f < PULL + 8: x, y, rad = say.at(f), YB[0], 25
    elif f < STOP:
        k = ease(f, PULL + 8, PULL + 62, [0.62, 0, 0.1, 1]); a = (say.at(PULL + 8), YB[0]); x = lerp(a[0], BTN[0], k) + 420*math.sin(math.pi*k); y = lerp(a[1], BTN[1], k); rad = lerp(25, 235, k)
        rad *= 1 + .07*math.sin(f/60*2*math.pi*1.0)*min(1, max(0, (f - PULL - 40)/20))
    elif f < CUT[0]:
        q = ease(f, STOP, STOP + 6, SOFT); k = ease(f, DIVE, CUT[0] - 12, [0.5, 0, 0.12, 1]); x = lerp(BTN[0], P, k) - 700*math.sin(math.pi*k); y = lerp(BTN[1], top(0), k); rad = lerp(235*(1 - .22*q), 30, k)
    elif f < RET: x, y, rad = head.at(f), top(0), 30
    elif f < DONE + 6: k = ease(f, RET, RET + 28, [0.55, 0, 0.12, 1]); x = lerp(E1 + 40, P, k) if f < RET + 28 else head2.at(f); y = lerp(top(0), top(1), k); rad = 30
    else: k = ease(f, DONE + 6, DONE + 30, [0.5, 0, 0.3, 1]); x = lerp(head2.at(DONE + 6), HOLE[0], k); y = lerp(top(1), HOLE[1], k); rad = lerp(30, 25, k)
    if f < RET:
        for c in CUT[:3]: rad *= 1 + .45*math.exp(-((f - c - 1)/4)**2)
    else: rad *= 1 + .6*math.exp(-((f - CUT[3] - 1)/4)**2)
    if f > JUMP - 8: rad *= 1 - .22*ease(f, JUMP - 8, JUMP + 2, SOFT)
    return x, y, rad
def line_len(f): return ease(f, CUT[0] - 18, CUT[0] - 4, [0.3, 0, 0.1, 1])*(1 - ease(f, DONE + 2, DONE + 16, [0.6, 0, 0.9, 0.7]))
def memo():
    c = Comp("1 · Memo", E_A, focal=85, camera=dict(x=Fn(lambda f: cx(f) - PHX, 0, E_A), y=Fn(lambda f: cy(f) - PHY, 0, E_A), zoom=Fn(cz, 0, E_A)))
    tilt = [0.5, 0, 0.1, 1]; t0, t1, t2, t3 = PULL, SEE + 4, DIVE, CUT[0] - 8
    c.camera_parent = c.null("Orbit", x=PHX, y=PHY, yaw=[(t0, 0, tilt), (t1, TILT[0], LIN), (t2, TILT[0]*.86, tilt), (t3, 0)], pitch=[(t0, 0, tilt), (t1, TILT[1], LIN), (t2, TILT[1]*.94, tilt), (t3, 0)], rotation=[(t0, 0, tilt), (t1, TILT[2], LIN), (t2, TILT[2]*.94, tilt), (t3, 0)])
    c.mod(M + "card", "Room", above="bottom", params=dict(width=4000.0, height=3000.0, radius=0.0, fill=ROOM))
    ph = Comp("Phone", E_A, round(PHW/PS) + 60, round(PHH/PS) + 60); u = lambda y: (y - PHY)/PS
    ph.mod(M + "card", "Phone body", above="bottom", params=dict(width=PHW/PS, height=PHH/PS, radius=170.0, fill=NIGHT, edge=FOG, line=5.0))
    ph.mod(M + "card", "Speaker", above="bottom", params=dict(y=u(PHY - PHH/2 + 210), width=300.0, height=74.0, radius=37.0, fill=ROOM))
    ph.mod(M + "card", "Button ring", above="bottom", params=dict(x=(BTN[0] - PHX)/PS, y=u(BTN[1]), fill=[0, 0, 0, 0], edge=PALE, line=14.0), keys=dict(width=Track((0, 2*BR/PS, LIN), (STOP, 2*BR/PS, SOFT), (STOP + 6, 1.72*BR/PS)), height=Track((0, 2*BR/PS, LIN), (STOP, 2*BR/PS, SOFT), (STOP + 6, 1.72*BR/PS)), radius=Track((0, BR/PS, LIN), (STOP, BR/PS, SOFT), (STOP + 6, .86*BR/PS))))
    ph.text("memo 14", y=u(-1985), size=92, color=FOG, font="Inter SemiBold")
    for a, b, t in ((0, 120, "31:07"), (120, E_A, "31:08")): ph.text(t, y=u(-1420), size=330, color=PALE, font=FONT, spacing=-.04, start=a, end=b)
    pg = c.group(ph, x=PHX, y=PHY, scale=PS)
    gl = Comp("Light of the record dot", E_A, 960, 960); gl.mod(V + "spill", "Light", params=dict(color=RED, width=57.0, height=57.0, reach=170.0), keys=dict(amount=lambda f: .86*ease(f, PULL + 36, SEE, SOFT)*(1 - ease(f, DIVE, DIVE + 24, SOFT))*(1 + .16*math.sin(f/60*2*math.pi))))
    c.group(gl, x=BTN[0], y=BTN[1], scale=1900*PS/720, start=PULL + 34, end=DIVE + 26, in_f=PULL + 34)
    for w in LEFT0:
        if w == "the walk home": continue
        g = piece(w); r = row_of(w); y = (YB[r] + YW[r])/2; f0 = 0; fell = w in FILL
        e = CUT[FILL[w]] + FALLS[FILL[w]][0] if fell else E_A
        l = c.group(g, x=left(w, 0) + width(w)/2, y=y, scale=1/R, end=e)
        if not fell: ks = Fn(lambda f, w=w: left(w, f) + width(w)/2, CUT[0], CUT[3] + 36); c.keys(l, x=ks.k and [(a, b, d) for a, b, d in ks.k])
        else:
            q = CUT[FILL[w]]; _, dx, turn, big_, hop_ = FALLS[FILL[w]]; ks = [(f, left(w, f) + width(w)/2) for f in range(CUT[0], q + 1)] if q > CUT[0] else [(q, left(w, q) + width(w)/2)]
            c.keys(l, x=[(f, v, LIN) for f, v in ks] + [(e, ks[-1][1] + dx, LIN)], y=[(q, y, [0.2, 0.6, 0.5, 1]), (q + 5, y - hop_, DROP), (e, y + 1500)], r=[(q, 0, DROP), (e, turn)], s=[(q, 1, [0.3, 0, 0.7, 1]), (q + 5, 1.06, DROP), (e, big_)])
    w = "the walk home"; b = Comp("Voice · the walk home", E_A, round((width(w) + 2*PAD)*R), 640); bars(b, w, R, -width(w)/2*R, 0)
    l = c.group(b, x=left(w, 0) + width(w)/2, y=YB[1], scale=1/R, end=JUMP); c.keys(l, x=[(f, left(w, f) + width(w)/2, LIN) for f in range(CUT[3], CUT[3] + 36)])
    for i in range(3):
        l = c.group(title(i), x=title_pose(i, 0)[0], y=YW[1], scale=1/RT, end=JUMP); c.keys(l, x=[(f, title_pose(i, f)[0], LIN) for f in range(CUT[3], CUT[3] + 36)])
    ln = c.image("Play line", flat("line", RED, (120, 600)), w=12, start=CUT[0] - 18, end=DONE + 17); H = YW[0] + 90 - (YB[0] - 236); base = H/60
    row = lambda f: ease(f, RET, RET + 28, [0.55, 0, 0.12, 1])
    fs = range(CUT[0] - 18, DONE + 18)
    c.keys(ln, x=[(f, dot_pose(f)[0], LIN) for f in fs], y=[(f, dot_pose(f)[1] + H*line_len(f)/2, LIN) for f in fs], sy=[(f, max(.01, base*line_len(f)), LIN) for f in fs])
    d = c.image("Record dot", disc(RED), w=520, end=JUMP + 6)
    fs = range(0, JUMP + 7); c.keys(d, x=[(f, dot_pose(f)[0], LIN) for f in fs], y=[(f, dot_pose(f)[1], LIN) for f in fs], s=[(f, dot_pose(f)[2]/250, LIN) for f in fs])
    camblur(c, PULL, SEE); camblur(c, DIVE, CUT[0] + 2); camblur(c, RET, WHOLE)
    return c

# ---------------------------------------------------------------- 2 Show
O = JUMP                                                     # first film frame of this group
def show():
    D = END - O; c = Comp("2 · Show", D, camera=dict(x=Fn(lambda f: cx(f + O), 0, D), y=Fn(lambda f: cy(f + O), 0, D), zoom=Fn(lambda f: cz(f + O), 0, D)))
    at = lambda fn: (lambda f: fn(f + O))
    hall = c.image("Hall", flat("hall", ROOM), x=CX, y=CY, w=40000, start=FLOOD + 4 - O, end=D)
    side = lambda f: (lerp(2700, SIDE, big(f)), lerp(1700, SIDE, big(f)), lerp(0, 58, big(f)) + (240 - 58)*ease(f, OUT_, OUT_ + 50, SOFT))
    CAMK = dict(cam_x=at(cx), cam_y=at(cy), zoom=at(cz))
    c.mod(V + "spill", "Light of the cover", start=BACK - O, above=hall, params=dict(x=float(CX), y=float(CY), color=RED, down=1.0), keys=dict(CAMK, width=at(lambda f: side(f)[0]), height=at(lambda f: side(f)[1]), reach=at(lambda f: lerp(620, 420, ease(f, OUT_, OUT_ + 60, SOFT))), amount=at(lambda f: .62*(1 - .62*ease(f, OUT_, OUT_ + 60, SOFT)))))
    def field(f):
        if f < FLOOD + 4: x, y = scr(*HOLE, f); r = flood.at(f)*cz(f); return x, y, 2*r, 2*r, r
        x, y = scr(CX, CY, f); w, h, r = side(f); z = cz(f); return x, y, w*z, h*z, r*z
    c.mod(M + "card", "Red: the full stop, then the cover", above=hall, params=dict(fill=RED), keys={k: (lambda f, i=i: min(19999, field(f + O)[i])) for i, k in enumerate(("x", "y", "width", "height", "radius"))})
    rise = lambda f: ease(f, JUMP + 34, JUMP + 96, [0.2, 0.6, 0.1, 1]); toi = lambda f: ease(f, OUT_ + 2, OUT_ + 56, [0.5, 0, 0.1, 1])
    def sun(f):
        b = big(f); x = lerp(lerp(SUNW[0], SUN[0], b), CX, toi(f)); y = lerp(lerp(CY + 950, lerp(SUNW[1], SUN[1], b), rise(f)), CY - 214, toi(f)); r = lerp(lerp(SUNW[2], SUN[2], b), 176, toi(f)); a, b = scr(x, y, f); z = cz(f); return a, b, 2*r*z, 2*r*z, r*z
    c.mod(M + "card", "Lamp", start=JUMP + 34 - O, above=hall, params=dict(fill=LIGHT), keys={k: at(lambda f, i=i: sun(f)[i]) for i, k in enumerate(("x", "y", "width", "height", "radius"))})
    # the voice of "the walk home": bars, then the first row of listeners, then the bars of the mark
    n = int((width("the walk home") + PITCH - BAR)//PITCH); X0 = left("the walk home", 9999) + BAR/2; i = list(LEFT0).index("the walk home") + 2
    fall = lambda f: ease(f, JUMP + 7, JUMP + 48, [0.5, 0, 0.35, 1]); loud = Track((JUMP, TALL, LIN), (JUMP + 3, TALL, [0.5, 0, 0.3, 1]), (JUMP + 18, 30, LIN), (JUMP + 30, 30, [0.3, 0, 0.05, 1]), (JUMP + 78, 325)).at; ppl = lambda f: ease(f, BACK + 14, HALL - 6, [0.4, 0, 0.1, 1]); FL = CY + 640
    pit = lambda f: lerp(lerp(PITCH, 50.3, fall(f)), 96, ppl(f)); mid = lambda f: lerp(X0 + (n - 1)*PITCH/2, CX, fall(f)); m5 = (n - 1)//2
    hop = lambda f: 34*ease(f, HALL - 20, HALL + 6, SOFT)*(1 - ease(f, OUT_ - 4, OUT_ + 14, SOFT)); beat = lambda f: (f - HALL)/30
    sink = lambda f: 6500*ease(f, OUT_ - 2, OUT_ + 34, [0.6, 0, 0.95, 0.6])
    common = dict(take=float(i), band=70.0, kick=0.0, ink=LIGHT, dull=NIGHT, glow=RED, rim=7.0, arms=.22, light_x=float(CX), light_y=float(CY + 100))
    def rowk(q=None, off=0):
        k = dict(CAMK, x=at(lambda f: mid(f) - pit(f)*(n - 1)/2), y=at(lambda f: YB[1]), pitch=at(pit), width=at(lambda f: lerp(BAR, 28, fall(f))), height=at(loud), stand=at(fall), floor_y=at(lambda f: FL + (sink(f) if q != "mark" else 0)),
                 dance=at(lambda f: .36*ease(f, JUMP + 60, JUMP + 90, SOFT)*(1 - ppl(f))), people=at(ppl), body=at(lambda f: 78), tall=at(lambda f: 236), hop=at(hop), beat=at(beat), lit=at(lambda f: .95*ppl(f)), ring_x=at(lambda f: HOLE[0]), ring_y=at(lambda f: HOLE[1]), ring_r=at(lambda f: ringed(f) if f < FLOOD + 4 else 39000)); return k
    c.mod(V + "voice", "Voice, then the first row", end=OUT_ - O, above=hall, params=dict(common, count=float(n)), keys=rowk())
    for name, a, m in (("First row, left", 0, m5 - 2), ("First row, right", m5 + 3, n - m5 - 3)): c.mod(V + "voice", name, start=OUT_ - O, end=OUT_ + 40 - O, above=hall, params=dict(common, first=float(a), count=float(m)), keys=rowk())
    for name, sgn in (("First row, far left", -1), ("First row, far right", 1)):
        kf = rowk(); kf["x"] = at(lambda f, sgn=sgn: mid(f) + (-pit(f)*((n - 1)/2 + 30) if sgn < 0 else pit(f)*((n - 1)/2 + 1)))
        c.mod(V + "voice", name, start=OUT_ - 4 - O, end=OUT_ + 40 - O, above=hall, params=dict(common, take=float(i + 5*sgn + 6), count=30.0), keys=kf)
    # five of them stay and stand in the mark
    five = lambda f: ease(f, OUT_, OUT_ + 50, [0.5, 0, 0.1, 1]); km = rowk("mark")
    km.update(pitch=at(lambda f: lerp(pit(f), 142, five(f))), x=at(lambda f: CX - lerp(pit(f), 142, five(f))*m5 + (mid(f) + pit(f)*(m5 - (n - 1)/2) - CX)*(1 - five(f))), width=at(lambda f: lerp(28, 84, five(f))), body=at(lambda f: lerp(78, 84, five(f))), people=at(lambda f: 1 - five(f)), stand=at(lambda f: 1 - five(f)), y=at(lambda f: CY + 210), height=at(lambda f: 420), floor_y=at(lambda f: FL), even=at(five), lit=at(lambda f: .95*(1 - five(f))))
    c.mod(V + "voice", "Five listeners become the mark", start=OUT_ - O, above=hall, params=dict(common, first=float(m5 - 2), count=5.0), keys=km)
    # the title rides on the cover
    for j in range(3):
        l = c.group(title(j), scale=1/RT, in_f=O, end=OUT_ + 16 - O); fs = range(O, OUT_ + 16)
        a, b = JUMP + 14, JUMP + 76
        ks = [*range(a, b + 1), *range(BACK - 8, HALL)]; c.keys(l, x=[(f - O, title_pose(j, f)[0], LIN) for f in ks], y=[(f - O, title_pose(j, f)[1], LIN) for f in ks], s=[(f - O, title_pose(j, f)[2], LIN) for f in ks])
        l["scale"] = l["scale"]*1.0
    for t, side_ in (("ep. 1", 1), ("22 min", -1)):
        w = adv(t, 72*2); ep = Comp("Small print · " + t, D, round(w/.6), 240); ep.text(t, size=144, color=NIGHT, font=FONT, spacing=SP); a = JUMP + 66 - O
        px_ = lambda f, w=w, q=side_: CX - q*lerp(860, 446, big(f)) + q*w*.42/2
        e = c.group(ep, x=px_(0), y=CY - 466, scale=.42, start=a, in_f=a, end=OUT_ + 14 - O); c.keys(e, op=[(a, 0, SOFT), (a + 18, 1, LIN), (OUT_ - 2 - O, 1, SOFT), (OUT_ + 10 - O, 0)], x=[(f - O, px_(f), LIN) for f in range(BACK, HALL)])
    # the listeners in front: nearer to the eye, so they come in while the camera backs through them
    top_ = c.track("Front"); clear = c._clip(c.asset(flat("clear", "#00000000")), 0, D, top_)
    for name, q, tk, fy, tl, bd, ri, sh in (("Second row", .62, 21, 712, 330, 112, 7., .8), ("Third row", 1.0, 33, 800, 380, 132, 6., .55)):
        def zr(f, q=q): k = 1/cz(f) - q; return 1/k if k > .12 else .01
        st = next(f for f in range(BACK, HALL) if 1/cz(f) - q > .16); N = 57 if q < .8 else 45; pt = bd*.93
        c.mod(V + "voice", name, start=st - O, end=OUT_ + 44 - O, above=dict(id=clear["id"]), params=dict(x=CX - pt*(N - 1)/2 + (0 if q < .8 else 40), count=float(N), pitch=pt, take=float(tk), stand=1.0, people=1.0, body=float(bd), tall=float(tl), width=20.0, height=300.0, rim=ri, arms=.34, light_x=float(CX), light_y=float(CY - 500), ink=ROOM, glow=RED, lit=sh),
              keys=dict(cam_x=at(cx), cam_y=at(cy), zoom=lambda f, zr=zr: zr(f + O), floor_y=at(lambda f, fy=fy: CY + fy + sink(f)*.7), hop=at(lambda f: hop(f)*1.2), beat=at(lambda f, q=q: beat(f) + .12*q)))
    camblur(c, BACK, HALL, off=O, above=dict(id=clear["id"])); camblur(c, OUT_, OUT_ + 60, off=O, above=dict(id=clear["id"]))
    return c

# ---------------------------------------------------------------- 3 the name
def name():
    S = OUT_ + 34; D = END - S; c = Comp("3 · Name", D); FN = 300; L = IX + ICON/2 + 58
    w = Comp("Lumen", D, 1500, 420); w.text("Lumen", x=-600 + adv("Lumen", FN)/2, size=FN, color=PALE, font=FONT, spacing=SP)
    w.mod(V + "say", "Muffled to clear", params=dict(blur=16.0, sway=14.0, band=150.0, dull=FOG, dim=.5), keys=dict(front=Track((0, -700, LIN), (12, -700, [0.35, 0, 0.2, 1]), (46, 700))))
    g = c.group(w, x=L + 600, y=IY + 2); c.keys(g, op=[(0, 0, SOFT), (12, 1)], x=[(0, L + 640, OUT), (34, L + 600)])
    X = IX - ICON/2 + 2; TT = 92
    a, b = "Mumble in.", "Show out"; ty = IY + ICON/2 + 114; wa, wb = adv(a, TT), adv(b, TT); end = X + wa + 28 + wb + 20; base = ty + 20
    drop, go, land = 24, 34, 58; run = Track((0, X + 34, LIN), (go - 3, X + 34, [0.4, 0, 0.3, 1]), (land, end)); fall = Track((0, IY + ICON/2 - 20, LIN), (drop, IY + ICON/2 - 20, [0.5, 0, 0.8, 0.6]), (go, base, OUT)); size = Track((0, 20, LIN), (go, 20, IO), (land, 10.4))
    line = Comp("Mumble in. Show out", D, 1700, 200); lx = -500
    line.text(a, x=lx + wa/2, size=TT, color=FOG, font=FONT, spacing=SP); line.text(b, x=lx + wa + 28 + wb/2, size=TT, color=PALE, font=FONT, spacing=SP)
    line.mod(V + "say", "Written by the dot", params=dict(front=20000.0), keys=dict(upto=lambda f: run.at(f) - X + lx - 10 - 90*(1 - ease(f, go - 3, go + 5, SOFT)) if f < land else 20000))
    c.group(line, x=X - lx, y=ty, start=go - 4, in_f=go - 4)
    d = c.image("Record dot", disc(RED), x=run.at(0), y=fall.at(0), w=520, start=drop); fs = range(drop, land + 1); c.keys(d, x=[(f, run.at(f), LIN) for f in fs], y=[(f, fall.at(f), LIN) for f in fs], s=[(f, size.at(f)/250, LIN) for f in fs])
    return c, S

def film():
    c = Comp("Lumen", END)
    c.group(memo(), end=E_A, track="A"); c.group(show(), start=O, track="B"); n, s = name(); c.group(n, start=s, track="C")
    S = c.sound
    S("scribble", 14, .55); S("scribble", 66, .45)                                    # somebody mumbles
    S("whoosh_v", 107, .50); S("click", STOP + 3, 1.5); S("whoosh", 206, .55)      # out to the phone, stop, into the wave
    for q, v in zip(CUT, (1.05, .80, .80, 1.2)): S("shutter", q + 1, v)                    # the cuts
    S("dull", CUT[3] + 3, .60); S("swipe", RET + 9, .60); S("pluck", DONE + 29, .50) # carriage return; full stop
    S("whoosh_v", JUMP + 16, 1.0); S("bloom", JUMP + 19, .95); S("dull", JUMP + 19, 1.0)            # the climax
    S("wind", BACK + 23, .70)
    for q, v in ((-120, .50), (-90, .50), (-60, .55), (-30, .60), (0, .75), (30, .75)): S("dull", HALL + q, v) # the beat the bars and then the hall move to
    for q, v in ((-105, .22), (-75, .22), (-45, .26), (-15, .32), (15, .36)): S("tick_down", HALL + q, v)
    S("whoosh", OUT_ + 16, .45); S("shimmer", s + 26, .55); S("confirm", s + 58, .45)
    lines(c, s); return c
def lines(c, s):
    """what must be read, whole and still from this frame on (motioncheck.py bar --reads)"""
    def box(x0, x1, y0, y1, f): a, b = scr(x0, y0, f), scr(x1, y1, f); return (a[0] + b[0])/2, (a[1] + b[1])/2, b[0] - a[0], b[1] - a[1]
    c.read("the best ideas happen on the walk home", WHOLE, *box(0, max(E1, E2), YW[0] - 80, YW[1] + 80, WHOLE + 30))
    f = JUMP + 76; c.read("the walk home", f, *box(WIDE[0][0], WIDE[1][0] + adv("walk")*WS, WIDE[0][1] - 170, WIDE[2][1] + 170, f))
    c.read("Mumble in. Show out.", s + 58, IX - ICON/2 + 500, IY + ICON/2 + 114, 1000, 90, "last")
if __name__ == "__main__":
    nm = sys.argv[1] if len(sys.argv) > 1 else "lumen"; p = save(film(), os.path.join(ROOT, "out", nm + ".starcut.json")); print(p, END, "frames", END/60, "s")
    if "x" in sys.argv: export(p, os.path.join(ROOT, "out", nm + ".mp4"))
