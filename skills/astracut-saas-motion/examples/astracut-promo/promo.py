"""AstraCut promo: "Edit anything. Even the editor." 1920x1080, 60 fps. One world, one camera on the top timeline, no cut.
python -X utf8 promo.py [NAME] [x] --root WORK   x also exports. See README.md"""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from film import *
OUT, HERO, TRUCK, PAN, SOFT = [.1, .9, .2, 1], [.5, 0, 0, 1], [.7, 0, .1, 1], [.3, 0, .05, 1], [.4, 0, .2, 1]   # what this film was timed with; a new film takes film.py's (gentler) and longer moves
from PIL import Image, ImageFont
M = "studio.astracut.motif/"; MAT = "studio.astracut.material/"; TYPE = "studio.astracut.type/"; LIGHT = "studio.astracut.light/"
AMBER, INK, CREAM, INK2, INK3 = "#FFD180", "#111123", "#FFF4DF", "#1D1D37", "#33335C"
GRID = "#EDB458"
UMBRA = "#7A4708"                                       # shadows on amber are warm
TILE_LIGHT = .8
SP = -0.035
_F = ImageFont.truetype(font_file("Inter-ExtraBold.ttf"), 1000)
WS = "\u2005\u200a"           # word space: Inter's own closes up at this tracking
SHUT, WAKE = [0.4, 0, 0.6, 1], [0.35, 0, 0.25, 1]           # an eye closes and opens with pictures in between
def adv(t, fs): return sum(_F.getlength(k) for k in t) / 1000 * fs / 1.2102 + len(t) * SP * fs
def piece_x(full, a, b, fs): return -(adv(full, fs) - SP*fs) / 2 + adv(full[:a], fs) + (adv(full[a:b], fs) - SP*fs) / 2
def flat(name, color):
    p = os.path.join(ROOT, "assets", name + ".png")
    if not os.path.exists(p): Image.new("RGBA", (32, 18), tuple(rgba(color))).save(p)
    return p

# ================================================================ the world
# Nothing here is moved to look like a camera move. The things stand in one space, in px, z into the picture, and one camera flies through it:
#   z -2450  the face, whose mouth becomes the long clip (half size)      z -600  the editor window
#   z     0  the graph paper with the curve, and on the card the wall     z 596  the logo          z 3000  the paper of the night
M1, M3 = .5, .5
Z_CLIP, Z_WIN, Z_NIGHT = -2450.0, -600.0, 3000.0
IN1, E1_ = 12, 12; OFF2 = -24; LATE = -6              # film frame = the shot's own count - 12 (shot 1), - 24 (shot 2), - 6 (3 to 6)
W4 = 360.0                                             # height of the words of shot 4 on the screen
Z3 = W4 / 168                                          # the card fills the picture
TILE_WORD = 124.0                                      # size of the word on the tile in the middle of the wall
M4 = 168 * M3 / TILE_WORD; M5 = M4 * 1.55 / 1.9        # the word on the card is the word on the tile; the tile "Your turn" is the prompt
A, C1, C2, B = (-780, 400), (-130, 400), (90, -360), (780, -360)
FOCAL = 50.0; EYE_ = FOCAL/72*3840                     # px from the eye to what is shown at its own size
P4 = (B[0]*M3, B[1]*M3, 0.0)                           # the wall stands where the card has landed
YW, ZW = -50.0, 1.12                                   # the view of the whole window
PX_, PY_, PW, PH = 64, -177, 680, 382                  # the player picture in the window
LS = 312; M6 = M5*PH/LS                                # the picture of the player keeps its height when it becomes the logo
LOGO_IN = (2.2, -11.0, 5.0, 0.0)                           # how the camera arrives at the logo: show, yaw, pitch, roll
WF, GAPX = 296, 66                                     # the name beside the tile
TILE_AT = (-(GAPX + adv("AstraCut", WF) - SP*WF)/2, -76.0)     # the tile in the logo
def places(r):
    r.cam = Cam(focal=FOCAL); S = {}
    S["clip"] = Stage(r, (-M1*XC, 0.0, Z_CLIP), M1, OFF2)
    S["paper"] = Stage(r, (0.0, 0.0, 0.0), M3, LATE)
    S["wall"] = Stage(r, P4, M4, LATE); T_ = S["wall"].world(530, 320)
    at = (T_[0] - M5*PX_, T_[1] - M5*PY_)
    S["behind"] = Stage(r, at + (0.0,), M5, O5 + LATE)                      # the wall again, in the px of the window
    S["window"] = Stage(r, at + (Z_WIN,), M5, O5 + LATE, rest=(0.0, YW, ZW), dur=H5 - O5)
    w = S["window"].world(0, YW); ax = axes(*LOGO_IN[1:])[2]; d = EYE_*M6/LOGO_IN[0]      # the eye goes straight through the player picture, and what it sees then is the tile of the logo
    S["logo"] = Stage(r, (w[0] - 2 + ax[0]*d - TILE_AT[0]*M6, w[1] - 122 + ax[1]*d - TILE_AT[1]*M6, -206 + ax[2]*d), M6, O6 + LATE)
    S["world"] = Stage(r, (0.0, 0.0, 0.0), 1.0, 0); return S
def fly(S, cam):
    """The whole way of the camera. One key a picture, one curve a move: x, y, distance and the turn go together, as with a real one."""
    def K(f, place, x, y, show, yaw=0, pitch=0, roll=0, ease=SOFT, lift=0): cam.key(f, S[place].world(x, y, lift), show/S[place].m, yaw, pitch, roll, ease)
    LONG, REST = [0.6, 0, 0.05, 1], [0.4, 0, 0.6, 1]
    # the eye wakes; it steps back; the dive to the left end of the mouth
    K(0, "clip", EYE[0] - WX, EYE[1] - BY, .5908, -20, 8, -3, LONG)
    K(48, "clip", 16 - WX, 39 - BY, Z0, 4, -3, 0, REST)
    K(88, "clip", 16 - WX, 39 - BY, Z0*1.05, 0, 0, 0, [0.55, 0, 0.1, 1])
    K(150, "clip", 60 - WX, 0, 1, 20, -7, 2, [0.62, 0, 0.1, 1])
    # along the clip to the words, the cut, and through the cut to the paper behind it
    K(240, "clip", 0, 0, 1, -7, 3, 0, REST)
    K(318, "clip", XC, 0, 1.1, 0, 0, 0, [0.6, 0, 0.7, 0.8])
    cam.pass_(350, (-14.0, -10.0, Z_CLIP + 50), -Z_CLIP - 50, 1.5, -1.8, -.4, [0.2, 0.4, 0.2, 1])      # the eye is in the cut itself; it arrives there and leaves at the same speed
    K(404, "paper", -160, 84, .74, 17, -19, -4, [0.55, 0, 0.12, 1])
    K(482, "paper", 225, -44, .80, 10, -14, -2, REST)
    K(502, "paper", 235, -50, .81, 9, -13, -2, [0.6, 0, 0.12, 1])
    K(552, "paper", B[0], B[1], Z3, 0, 0, 0, REST)                          # = the word on the wall
    # it reads the word, comes round it while the slider is dragged, and leaves it for the wall
    K(602, "wall", 0, 2, 2.96, 3, -2, 0, [0.3, 0, 0.1, 1])
    K(638, "wall", 0, YSL, 2.903, 4, -3, 0, [0.45, 0, 0.12, 1])
    K(708, "wall", 0, YSL, 2.903*PUSHIN, -19, 9, -3, REST)
    K(742, "wall", 0, YSL, 2.903*PUSHIN*1.02, -21, 10, -3, WALL)
    K(812, "wall", 60, 20, .98, 16, -16, 6, REST)
    K(866, "wall", 84, 26, .95, 10, -12, 5, DIVE4)
    # the last tile comes off the wall and is the prompt; the camera goes back with it
    K(900, "behind", PX_, PY_, 1.55, 0, 0, 0, [0.4, 0, 0.1, 1])
    K(948, "window", PX_ - 10, PY_, 1.94, 14, -8, -2, REST)
    K(964, "window", PX_ + 8, PY_, 1.94, 12, -7, -2, [0.5, 0, 0.1, 1])
    K(998, "window", PX_, PY_, 1.5, -8, 5, 0, REST)
    K(1066, "window", PX_, PY_, 1.47, -5, 3, 0, [0.5, 0, 0.1, 1])
    K(1124, "window", 30, -34, 1.4, 13, -9, 1, REST)
    K(1138, "window", 30, -34, 1.4, 12, -8, 1, DOCK)
    K(1196, "window", 0, YW, ZW, 0, 0, 0, REST)
    K(1250, "window", 4, YW + 2, ZW*1.03, 2, -2, 0, [0.5, 0, 0.12, 1])
    # beside the playhead; close to the mod that is clicked; back on the wave
    K(1296, "window", 58, 10, 1.25, 8, -13, 1, REST)
    K(1378, "window", 66, 12, 1.28, 11, -14, 2, [0.5, 0, 0.12, 1])
    K(1428, "window", XR, YR, ZR, 17, -25, 4, REST)
    K(1453, "window", XR + 4, YR, ZR + .03, 16, -24, 4, [0.35, 0, 0.12, 1])
    K(1496, "window", 0, YW, ZW, 0, 0, 0, REST)
    K(1556, "window", 0, YW, ZW*1.03, 0, 0, 0, [0.55, 0, 0.2, 1])
    # through the window to the logo
    K(1602, "logo", *TILE_AT, *LOGO_IN, ease=[0.5, 0, 0.1, 1], lift=24)
    K(1668, "logo", 0, 0, .97, 0, 0, 0, REST)
    K(FILM - 1, "logo", 0, 0, 1.0, 0, 0, 0)
def camblur(r, a, b, above=None, name="Camera blur", shutter=180.0):
    """Motion blur of the camera: read off the camera's own keys, at the point it looks at. a..b = film frames."""
    fl = {f: r.cam.flow(f) for f in range(a, b + 1)}; q = lambda i: (lambda f: fl[f][i])
    r.mod(M + "camera-blur", name, start=a, end=b, above=above, params=dict(shutter=shutter), keys=dict(speed_x=q(0), speed_y=q(1), grow=q(2)))
def lines(name, dur, w, h, step, wide, color, soft=2.3):
    """A sheet with lines, wide enough that the camera never sees its end. Its lines go through its middle."""
    c = Comp(name, dur, w, h); nx, ny = int(w/2/step[0]), int(h/2/step[1])
    for nm, k, al in (("Lines", 1, .72), ("Lines · soft edge", soft, .42)):       # a line with a soft edge does not crawl in steps
        c.mod(M + "rule", nm, above="bottom", params=dict(x0=-nx*step[0], x1=nx*step[0], y0=-ny*step[1], y1=ny*step[1], step_x=step[0], step_y=step[1], width=wide*k, every=1, ink=color, level=al))
    return c

# ---------------------------------------------------------------- 1 Wake
H1 = 172                                               # hand-over to shot 2 (its count)
FS = 39.0                                              # the face in the px of shot 2 (mouth line = 460 px)
BAR_L, WX, BAR_R, BY = -776.0, 3500.0, 4262.0, 819.0
BAR_W, BAR_X, BAR_H = BAR_R - BAR_L, (BAR_R + BAR_L) / 2, 460.0
Z0 = 6.4 / FS; EYE = (-1870.0, -190.0)
def wake(S):
    """The face stands in the world; its mouth grows into the long clip, which stands in the same place."""
    s = S["clip"]; D = 138; Kf = .55; mx, my = 600.0, -100.0; c = Comp("Face", D, 4400, 1870); q = lambda t: (lambda f: t.at(f + IN1))
    opening = Track((0, .0, LIN), (22, 0, [0.2, 0.9, 0.3, 1]), (34, 1.08, SOFT), (42, 1, LIN), (53, 1, SHUT), (57, .06, LIN), (59, .06, WAKE), (67, 1))
    look = Track((0, 0, LIN), (38, 0, [0.5, 0, 0, 1]), (51, -9, LIN), (58, -9, [0.5, 0, 0, 1]), (74, 10, LIN), (82, 10, [0.4, 0, 0.1, 1]), (100, 0))
    looky = Track((0, 0, LIN), (38, 0, SOFT), (51, 2, LIN), (58, 2, SOFT), (74, -5, LIN), (82, -5, SOFT), (100, 0))
    c.mod(M + "face", "Face", above="bottom", params=dict(size=FS, cam_x=mx, cam_y=my, zoom=Kf, bar_x=BAR_X, bar_y=BY, bar_w=BAR_W, bar_h=BAR_H, bar_r=64.0, ink=INK), keys=dict(
        open=q(opening), look_x=q(look), look_y=q(looky),
        draw=q(Track((0, 0, LIN), (60, 0, [0.4, 0, 0.1, 1]), (86, 1))), smile=q(Track((0, .2, LIN), (66, .2, OUT), (92, 1))),
        melt=q(Track((0, 0, LIN), (104, 0, [0.6, 0, 0.15, 1]), (150, 1)))))
    s.group(c, x=mx - WX, y=my - BY, scale=1/Kf, start=-OFF2, track="Hero")

# ---------------------------------------------------------------- 2 Cut it.
CUT, PUSH, H2 = 300, 344, 380                          # counts of shot 2
FSZ = 330; CUTIT = "Cut" + WS + "it."
XC = piece_x(CUTIT, 1, 2, FSZ)                         # the blade falls through the u
XB = -(adv(CUTIT, FSZ) - SP*FSZ)/2 - 62                # the playhead waits in front of the word, then steps into it
head2 = Track((H1, 60 - WX - 560, LIN), (178, 60 - WX - 560, [0.6, 0, 0.1, 1]), (256, XB, LIN), (CUT - 14, XB, [0.7, 0, 0.8, 0.5]), (CUT, XC))
W0 = 150                                               # the sound starts while the bar is still landing
wave_edge = Track((W0, -2460, LIN), (W0 + 10, -2460, [0.4, 0, 0.3, 1]), (W0 + 50, 700))
WAVE_R = WX - BAR_X - adv(CUTIT, FSZ) / 2 - 150
WAVE_LOOK = dict(pitch=30.0, width=13.0, height=300.0, rest=.42, kick=.46, color=AMBER)
def cut(S):
    s = S["clip"]; cam = s.r.cam; o = W0; d = H2 - o; h1 = H1 - o
    lc = Comp("Long clip", d, 5360, 820); up = lambda v: Track((h1, 0, [0.4, 0, 0.1, 1]), (h1 + 30, v))
    lc.mod(M + "card", "Clip body", above="bottom", start=162 - o, params=dict(width=BAR_W, height=BAR_H, radius=64.0, fill=INK), keys=dict(light=up(1), depth=up(16)))
    ax = lambda f: cam.aim(f + o + OFF2)[0]/M1; fast = lambda f: abs(ax(f + .5) - ax(f - .5)) / 30; smooth = lambda t: (lambda k: k*k*(3 - 2*k))(min(1, max(0, t)))
    lc.mod(M + "wave", "Waveform", above="bottom", params=dict(WAVE_LOOK, x0=BAR_L - BAR_X + 90, x1=WAVE_R), keys=dict(
        edge=lambda f: wave_edge.at(f + o), smear=lambda f: .85 * smooth((fast(f) - .42) / .4), head=lambda f: head2.at(f + o) + WX - BAR_X, beat=lambda f: (f + o) / 30))
    lc.text(CUTIT, x=WX - BAR_X, size=FSZ, color=AMBER, spacing=SP, start=162 - o)
    ru = Comp("Ruler", H2 - H1, 5440, 170)
    ru.mod(M + "rule", "Ticks", above="bottom", params=dict(x0=-2400.0, x1=2500.0, y0=-20.0, y1=40.0, step_x=48.0, step_y=0.0, width=5.0, every=5, short_by=.45, ink=[.0667, .0667, .1373, .62]))
    for i in range(0, 11): ru.text(f"00:{i:02d}", x=-2400 + i*480 + 58, y=-32, size=40, font="Inter SemiBold", color=INK, op=.76)
    gap = Track((CUT, 0, [0.1, 0.8, 0.2, 1]), (CUT + 30, 150, LIN), (PUSH, 156, [0.6, 0, 0.6, 1]), (PUSH + 30, 460)); slip = Track((CUT, 0, [0.1, 0.8, 0.2, 1]), (CUT + 30, 66, LIN), (H2, 70))
    for q, oo in ((lc, o), (ru, H1)): q.mod(M + "slice", "Slice", start=CUT - oo, params=dict(x=XC + WX - BAR_X), keys=dict(gap=lambda f, oo=oo: gap.at(f + oo), shift=lambda f, oo=oo: slip.at(f + oo)))
    # every half casts its own shadow: a shadow that is cut with the clip ends in a hard edge
    sd = Comp("Shadow of the clip", H2 - H1, 5400, 900); FAR, BIT = BAR_W/2, XC + WX - BAR_X; q0 = CUT - H1; LOOK = dict(height=BAR_H, fill=[0, 0, 0, 0], shadow_ink=UMBRA, shadow_size=70.0, shadow_x=26.0)
    sd.mod(M + "card", "Whole", above="bottom", end=q0 + 6, params=dict(LOOK, width=BAR_W, radius=64.0), keys=dict(shadow=Track((0, 0, [0.4, 0, 0.1, 1]), (30, .62, LIN), (q0, .62), (q0 + 5, 0)), shadow_y=Track((0, 0, [0.4, 0, 0.1, 1]), (30, 56))))
    for nm, a, b, s_ in (("Left half", -FAR, BIT, -1), ("Right half", BIT, FAR, 1)):
        sd.mod(M + "card", nm, above="bottom", start=q0, params=dict(LOOK, width=b - a, radius=40.0, shadow_y=56.0), keys=dict(shadow=Track((q0, 0), (q0 + 5, .62, LIN), (PUSH + 6 - H1, .62, SOFT), (PUSH + 26 - H1, 0)), x=lambda f, m=(a + b)/2, s_=s_: m + s_*gap.at(f + H1)/2, y=lambda f, s_=s_: -s_*slip.at(f + H1)/2))
    s.group(sd, x=BAR_X - WX, start=H1, lift=-36, track="Set · back")
    g = s.group(ru, x=BAR_X - WX, y=-330, start=H1, lift=-30, track="Ruler"); s.keys(g, op=[(H1, 0, SOFT), (H1 + 24, 1)])
    s.group(lc, x=BAR_X - WX, start=o, track="Clip")
    # the playhead runs along the clip, cuts it, and flies ahead of the camera through the cut: on the paper it is the line that bends into the curve
    PD = LAND3 - H1; big = lambda f: reach(cam, f + H1); ph = Comp("Playhead", PD, 420, 2*round(390*big(PD)) + 260); dip = Track((CUT - 5 - H1, 0, EXIT), (CUT - H1, 26, OUT), (CUT + 26 - H1, 0)); Y = lambda k: (lambda f: k*390*big(f) + dip.at(f)); knob = Track((0, 0, OUT), (16, 34))
    ph.mod(M + "stroke", "Playhead", above="bottom", params=dict(ax=0.0, bx=0.0, c1x=0.0, c2x=0.0, head_b=0.0, ink=INK, paper=AMBER), keys=dict(rim=Track((CUT + 1 - H1, 8, SOFT), (CUT + 9 - H1, 0)), ay=Y(-1), c1y=Y(-.33), c2y=Y(.33), by=Y(1),
        width=lambda f: 9*big(f), upto=Track((0, 0, LIN), (6, 0, [0.4, 0, 0.1, 1]), (30, 1)), head_a=lambda f: knob.at(f)*big(f)))
    p = s.group(ph, x=head2.at(H1), start=H1, lift=16, track="Hand"); s.keys(p, x=[k for k in head2.k], lift=[(PUSH + 2, 16, FLIGHT), (LAND3, Z_CLIP + 6)])
FLIGHT = [0.5, 0.2, 0.7, 0.8]                           # so that it only ever looks smaller while it flies ahead
def reach(cam, f):
    """How many times longer the line has to be than on the clip (count of shot 2). It flies away from the eye, but in a push forward nothing may get smaller: it grows with what stands beside it."""
    if f <= PUSH + 2: return 1.0
    f = min(f, LAND3); t = (f - PUSH - 2)/(LAND3 - PUSH - 2); z = Z_CLIP - 16 - (Z_CLIP - 10)*bez(FLIGHT, t); sh = lambda f, z: cam.see(f + OFF2, (0, 0, z))[2]
    return sh(PUSH + 2, Z_CLIP - 16)/sh(f, z)*(1 + .45*t)
LAND3 = 350 - OFF2                                     # the line lies on the paper (film frame 350)

# ---------------------------------------------------------------- 3 Move it.
O3, DIVE3, H3 = 340, 506, 560
def bz(t): m = 1 - t; return tuple(m**3*A[i] + 3*m*m*t*C1[i] + 3*m*t*t*C2[i] + t**3*B[i] for i in (0, 1))
go = Track((414, .0, [0.55, 0, 0.1, 1]), (486, 1.0))
CS = .528
def move(S):
    s = S["paper"]; d = H3 - O3 + 8; o = O3; GS = 1.6
    gr = Comp("Graph grid", d, 2720, 1760)             # drawn smaller than it is shown: fine lines that are shrunk break up
    for nm, wide, al in (("Graph grid", 1.8, .72), ("Graph grid · soft edge", 4.2, .42)):
        gr.mod(M + "rule", nm, above="bottom", params=dict(x0=-1293.75, x1=1293.75, y0=-787.5, y1=787.5, step_x=143.75, step_y=131.25, width=wide, every=1, ink=GRID), keys=dict(level=Track((0, 0, SOFT), (26, al))))
    s.group(gr, scale=GS, start=o, track="Paper")
    cu = Comp("Easing curve", d, 3200, 2760)
    for i, (at_, f, al) in enumerate(((414, 430, .24), (444, 446, .46))):
        q = bz(go.at(at_)); t = f - o + 2
        cu.mod(M + "card", f"Onion skin {i+1}", start=t, above="bottom", params=dict(x=q[0], y=q[1], width=760.0, height=420.0, radius=56.0, fill=[0, 0, 0, 0], edge=[.0667, .0667, .1373, al]), keys=dict(line=Track((t, 0, SOFT), (t + 14, 4))))
    t0, t1 = 356 - o, 402 - o; E = [0.5, 0, 0.05, 1]; k_ = reach(s.r.cam, LAND3); L_ = 390*k_
    cu.mod(M + "stroke", "Curve", start=t0, params=dict(ink=INK), keys=dict(
        ax=Track((t0, 0, E), (t1, A[0])), ay=Track((t0, L_, E), (t1, A[1])), c1x=Track((t0, 0, E), (t1, C1[0])), c1y=Track((t0, L_/3, E), (t1, C1[1])),
        c2x=Track((t0, 0, E), (t1, C2[0])), c2y=Track((t0, -L_/3, E), (t1, C2[1])), bx=Track((t0, 0, E), (t1, B[0])), by=Track((t0, -L_, E), (t1, B[1])),
        width=Track((t0, 9*k_, E), (t1, 16)), head_b=Track((t0, 34*k_, E), (t1, 40)), head_a=Track((t0, 0, LIN), (t1 - 28, 0, [0.2, 1.4, 0.4, 1]), (t1 - 12, 40, LIN), (t1 - 9, 40, LIN), (t1 - 8, 0, LIN), (t1 + 2, 0, LIN), (t1 + 3, 40)), turn_b=Track((t0, 45, E), (t1, 135))))
    ca = Comp("Card · Move it.", d, 1920, 1080); g0, g1 = DIVE3 + 6 - o, DIVE3 + 44 - o; G = [0.5, 0, 0.3, 1]; s0 = 394 - o; K = [0.2, 0.8, 0.15, 1]; D0 = 80/CS
    ca.mod(M + "card", "Card", above="bottom", params=dict(fill=INK, soft=2.0), keys=dict(light=Track((s0 + 8, 0, SOFT), (s0 + 26, 1, LIN), (g0, 1, G), (g1, 0)), depth=Track((s0 + 8, 0, SOFT), (s0 + 26, 26, LIN), (g0, 26, G), (g1 - 8, 0)), width=Track((s0, D0, K), (s0 + 22, 1440, LIN), (g0, 1440, G), (g1, 1920)), height=Track((s0, D0, K), (s0 + 22, 796, LIN), (g0, 796, G), (g1, 1080)),
        radius=Track((s0, 18, K), (s0 + 22, 106, LIN), (g0, 106, G), (g1, 0)), angle=Track((s0, 45, K), (s0 + 18, 0))))
    MV = "Move" + WS + "it."
    for t in words(ca, MV, 168 / CS, AMBER, [(0, 2), (2, 4), (6, 9)], start=s0 + 9): ca.keys(t, op=[(s0 + 9, 0, SOFT), (s0 + 17, 1)], y=[(s0 + 9, 60, OUT), (s0 + 30, 0)])
    # the shadow lies on the paper, the card is above it: the camera sees between them
    sh_ = Comp("Shadow of the card", d, 2300, 1500)
    sh_.mod(M + "card", "Shadow", above="bottom", start=s0, params=dict(fill=[0, 0, 0, 0], shadow_ink=UMBRA, shadow=.62, shadow_size=130.0, shadow_x=0.0, shadow_y=0.0), keys=dict(width=Track((s0, D0, K), (s0 + 22, 1440)), height=Track((s0, D0, K), (s0 + 22, 796)), radius=Track((s0, 18, K), (s0 + 22, 106)), angle=Track((s0, 45, K), (s0 + 18, 0))))
    cs = cu.group(sh_, scale=CS, start=s0, in_f=s0, end=g0 + 26); at3 = lambda i: Fn(lambda f: bz(go.at(f + o))[i] + (26, 88)[i]*bez(SOFT, (f - s0)/16), s0, g0 + 26)
    cu.keys(cs, x=at3(0).k, y=at3(1).k, op=[(f, bez(SOFT, (f - s0)/12)*(1 - bez(SOFT, (f - g0 - 4)/20)), LIN) for f in range(s0, g0 + 27)])
    s.group(cu, start=o, track="Set · middle")
    cc = s.group(ca, scale=CS, start=s0 + o, in_f=s0, lift=0, track="Hero"); fr = range(s0 + o, 489)
    s.keys(cc, x=[(f, bz(go.at(f))[0], LIN) for f in fr], y=[(f, bz(go.at(f))[1], LIN) for f in fr], lift=[(f, 14 + (CARD_H - 14)*bez(SOFT, min(1, (f - s0 - o)/30)), LIN) for f in fr] + [(DIVE3, CARD_H, [0.6, 0, 0.12, 1]), (H3 - 2, 1)])
CARD_H = 70.0                                          # px of the world between the card and the paper
def words(c, full, fs, color, parts, x=0, y=0, **k):
    return [c.text(full[a:b], x=x + piece_x(full, a, b, fs), y=y, size=fs, color=color, spacing=SP, **k) for a, b in parts]


# ---------------------------------------------------------------- 4 Mod it.
O4, SEL, TYPED, SL0, DRAG, OUT4, TRAV, H4 = 560, 568, 586, 606, 646, 750, 874, 906
E4 = H4 + 7                                             # the wall of shot 5 stands exactly here and waits for this
SWAP = [0.3, 0, 0.05, 1]; MOD = "Mod" + WS + "it."; MOVE = "Move" + WS + "it."
TW, TH, TR = 496, 286, 38
PULL, REL = 66, 78                                      # the drag; the pointer lets go
value = Track((DRAG, 0, [0.45, 0, 0.12, 1]), (DRAG + PULL, .72, LIN), (DRAG + REL, .72))
WR = 1.7                                                # the word is drawn this much larger
WALL, DIVE4 = [0.6, 0, 0.08, 1], [0.75, 0, 0.12, 1]
PUSHIN = 1.42                                           # so much nearer the camera comes while the slider is dragged
US = 1/2.903                                            # one px of the screen in px of the wall while the word is read
SY = 345.0; YSL = 68*US                                 # the slider lies this far under the word; the camera looks between them
DIM = .80
PAD = 24                                                # a card never touches the edge of its group: that edge is not smoothed in 3D
def pulse(rest, peak, at, up=9, down=15, every=0, end=400):
    ks = [(0, rest, LIN)]; t = at
    while t < end:
        ks += [(t, rest, SOFT), (t + up, peak, SOFT), (t + up + down, rest, LIN)]
        if not every: break
        t += every
    return Track(*ks)
REST_ = .12                                               # a tile that has had its turn stays lit until the wall goes dark
TURN0, TURN1 = TRAV + 8 - OUT4, H4 - 3 - OUT4              # dark glass over a full tile -> a thin tile without glass, the way shot 5 has them, at the same brightness
turns = lambda f: bez(SOFT, (f - TURN0)/(TURN1 - TURN0)); thin = lambda f: 1 - (1 - DIMW)*turns(f)
DIMW = .22                                                 # the wall while it types
def tile(name, body, D, draw, lit=None, stay=False, off=0):
    """lit = the frame on which it lights up, for 30 frames. Before and after it is a dark screen on which the picture just shows."""
    t = Comp("Tile · " + name, D, 744 + PAD, 430 + PAD)
    t.mod(M + "card", "Tile body", above="bottom", params=dict(width=744.0, height=430.0, radius=TR*1.5, fill=body, light=TILE_LIGHT)); draw(t)
    if lit is not None:
        u = Comp("Unlit", D, 744 + PAD, 430 + PAD); u.mod(M + "card", "Dark glass", above="bottom", params=dict(width=744.0, height=430.0, radius=TR*1.5, fill=INK2, soft=2.0))
        dark = lambda f: DIM*(1 - bez(SOFT, (f - lit)/8)) if f < lit + 30 else REST_*bez(SOFT, (f - lit - 30)/18)
        t.keys(t.group(u, end=lit + 9 if stay else D), op=[(0, DIM, LIN), (lit, DIM, SOFT), (lit + 8, 0)] if stay else [(0, DIM, LIN)] + [(f, dark(f) + (DIM - dark(f))*bez(SOFT, (f - off)/22) if f < TURN0 else 1 - (1 - DIM + (DIMW - 1 + DIM)*turns(f))/thin(f), LIN) for f in range(lit, TURN1 + 1)])
    return t
def word(t, ink, use=None, name="Mod", params=None, keys=None, size=(744, 430), lead=0, **k):
    w = Comp("Words", t.dur + lead, *size); w.text(MOD, size=186, color=ink, spacing=SP, **k)
    if use: w.mod(use, name, params=params, keys=keys)
    t.group(w, in_f=lead, end=t.dur); return w
BOX = dict(front="way", front_px=420.0, width_of=744.0, height_of=430.0)
def tiles(D, at, every=0, lit=None, lead=0):
    """One group per mod. at(name) = the frame its mod acts; the rest of the time it shows its look and waits."""
    P = lambda n, rest, peak, **k: pulse(rest, peak, at(n), every=every, end=D, **k); T_ = {}
    def add(n, body, draw): T_[n] = tile(n, body, D, draw, at(n) - 6 if lit else None, off=lit(n) if lit else 0)
    add("Halftone", AMBER, lambda t: word(t, INK, MAT + "halftone", "Halftone", dict(BOX, cell=27.0, part="dark", ink=INK, paper_level=0.0, bright=.42, contrast=1.0), dict(amount=P("Halftone", .62, 1))))
    add("Warp", INK2, lambda t: word(t, AMBER, MAT + "warp", "Warp", dict(push=120.0, size=300.0, speed=.55, light=.85), dict(amount=lambda f, k=P("Warp", .72, .95): k.at(f - lead)), size=(992, 558), lead=lead))      # the word of shot 4, smaller: same numbers, same clock
    add("Glass", INK3, lambda t: word(t, CREAM, MAT + "glass", "Glass", dict(width=300.0, height=300.0, corner=150.0, bevel=60.0, zoom=1.35, tint_level=0.0, rim_level=0.0, split=0.0), dict(center_x=P("Glass", .415, .8, up=16, down=22), push=P("Glass", 0, 50, up=16, down=22))))
    add("Pixels", CREAM, lambda t: word(t, INK, MAT + "pixels", "Pixels", dict(BOX, block=34.0), dict(amount=P("Pixels", .45, 1))))
    add("Dither", INK2, lambda t: word(t, AMBER, MAT + "dither", "Dither", dict(dot=8.0, front="all"), dict(amount=P("Dither", .3, .72))))
    add("Slit", CREAM, lambda t: word(t, INK, MAT + "slit", "Slit", dict(lane=22.0, width_of=744.0, height_of=430.0), dict(line_at=P("Slit", .74, .45))))
    add("Ripple", INK3, lambda t: word(t, CREAM, MAT + "ripple", "Ripple", dict(push=74.0, reach=560.0, wide=190.0, light=0.0, split=0.0, center_x=.2), dict(travel=Track((0, .42, LIN), (at("Ripple"), .42, LIN), (at("Ripple") + 22, .95, LIN), (at("Ripple") + 23, .02, LIN), (at("Ripple") + 44, .42)))))
    add("Screen", INK2, lambda t: word(t, AMBER, MAT + "halftone", "Screen", dict(BOX, cell=20.0, part="light", ink=AMBER, paper_level=0.0, bright=-.32, contrast=1.0, front="all", screen_angle=0.0), dict(amount=P("Screen", 1, .3))))
    add("Slice", CREAM, lambda t: word(t, INK, M + "slice", "Slice", dict(angle=20.0), dict(gap=P("Slice", 16, 80), shift=P("Slice", 12, 52))))
    add("Lines", CREAM, lambda t: word(t, INK, MAT + "halftone", "Lines", dict(BOX, cell=24.0, form="line", part="dark", ink=INK, paper_level=0.0, bright=.4, contrast=1.0, screen_angle=0.0), dict(amount=P("Lines", .62, 1))))
    add("Select", CREAM, lambda t: word(t, INK, M + "select", "Text selection", dict(left=-318.0, top=-104.0, bottom=104.0, a=INK, b=CREAM), dict(right=P("Select", -20, 318))))
    def face(t):
        b = at("Face"); t.mod(M + "face", "Face", above="bottom", params=dict(size=2.5, ink=INK), keys=dict(open=BLINK(*range(b, D, every or 9999))))
    add("Face", AMBER, face)
    add("Waveform", INK2, lambda t: t.mod(M + "wave", "Waveform", above="bottom", params=dict(x0=-300.0, x1=300.0, pitch=24.0, width=11.0, height=210.0, edge=900.0, head=900.0, rest=1.0, color=AMBER), keys=dict(grow=P("Waveform", .55, 1))))
    def curve(t):
        L = dict(ax=-240.0, ay=110.0, c1x=-40.0, c1y=110.0, c2x=40.0, c2y=-110.0, bx=240.0, by=-110.0, width=12.0, head_a=24.0, turn_a=45.0, turn_b=45.0, ink=CREAM)
        t.mod(M + "stroke", "Curve", above="bottom", params=dict(L, head_b=24.0))
        u = P("Curve", 0, 1, up=24, down=8); q = lambda f, i: (lambda m, s: m**3*(-240, 110)[i] + 3*m*m*s*(-40, 110)[i] + 3*m*s*s*(40, -110)[i] + s**3*(240, -110)[i])(1 - u.at(f), u.at(f))
        t.mod(M + "card", "Bead", above="bottom", params=dict(width=66.0, height=66.0, radius=33.0, fill=CREAM), keys=dict(x=lambda f: q(f, 0), y=lambda f: q(f, 1)))
    add("Curve", INK3, curve)
    def rise(t):
        b = at("Rise"); w = Comp("Words", D, 744, 430); w.keys(w.text(MOD, size=186, color=INK, spacing=SP, end=b), op=[(0, 1, LIN), (b - 10, 1, SOFT), (b - 1, 0)])
        x = w.text(MOD, size=186, color=INK, spacing=SP, start=b); x["animations"] = {"in": {"duration": T(50), "source": {"mod": modsource(TYPE + "rise", dict(stagger=2.5, length=26.0, distance=.7, fade=6.0))}}}; t.group(w)
    add("Rise", AMBER, rise)
    def echo(t):
        w = Comp("Words", D, 744, 430); e = P("Echo", 26, 74)
        for i, op in ((3, .14), (2, .26), (1, .45), (0, 1)):
            x = w.text(MOD, size=186, color=AMBER, spacing=SP, op=op, y=(i - 1.2)*26)
            w.keys(x, y=[(f, (i - 1.2)*v, c) for f, v, c in e.k if f <= D])
        t.group(w)
    add("Echo", INK2, echo)
    def slide(t): t.mod(M + "slider", "Slider", above="bottom", params=dict(width=520.0, line=18.0, knob=44.0, color=CREAM, track=[1, .957, .875, .3]), keys=dict(value=P("Slider", .3, .8)))
    add("Slider", INK3, slide)
    def roll(t):
        w = Comp("Words", D, 744, 360); b = at("Roll")
        line = Comp("Word", D, 744, 300); line.text(MOD, size=186, color=INK, spacing=SP)
        for y in (0, 360): x = w.group(line, y=y); w.keys(x, y=[(b, y, [0.5, 0, 0.05, 1]), (b + 30, y - 360)])
        t.group(w)
    add("Roll", AMBER, roll)
    return T_
BLINK = lambda *at: Track((0, 1, LIN), *[k for b in at for k in ((b, 1, SHUT), (b + 4, .06, LIN), (b + 6, .06, WAKE), (b + 14, 1, LIN))])
def pointer(c, name, path, start, end, w=72, lift=0.0, **k):
    """path(f) = where the tip is."""
    from PIL import ImageDraw
    p = os.path.join(ROOT, "assets", "pointer.png")
    if not os.path.exists(p):
        S = 8; im = Image.new("RGBA", (72*S, 92*S)); g = ImageDraw.Draw(im); q = [(10, 8), (10, 70), (25, 57), (35, 81), (47, 76), (37, 53), (57, 52)]
        g.line([(x*S, y*S) for x, y in q + q[:2]], fill=(17, 17, 35, 255), width=11*S, joint="curve"); g.polygon([(x*S, y*S) for x, y in q], fill=(255, 244, 223, 255))
        im.resize((144, 184), Image.LANCZOS).save(p)
    l = c.image(name, p, w=w, start=start, end=end, lift=lift, track="Hand")
    c.keys(l, x=[(f, path(f)[0] + 26*w/72) for f in range(start, end + 1)], y=[(f, path(f)[1] + 38*w/72) for f in range(start, end + 1)], **k); return l
# columns 0 to 2 of rows 2 to 4 are the nine that become the Mods panel (the big word in the middle is its "Warp")
ORDER = [["Slider", "Screen", "Dither", "Lines", "Roll", "Pixels", "Face"], ["Rise", "Curve", "Waveform", "Echo", "Select", "Screen", "Pixels"], ["Halftone", "Glass", None, "Lines", "Face", "Dither", "Rise"],
         ["Pixels", "Dither", "Slice", "Your turn", "Slider", "Roll", "Glass"], ["Ripple", "Screen", "Slit", "Rise", "Waveform", "Echo", "Select"], ["Lines", "Select", "Curve", "Face", "Roll", "Halftone", "Screen"]]

def mod(S):
    s = S["wall"]; d = E4 - O4; o = O4; W = Comp("Words · Mod it.", d, round(1920*WR), round(1080*WR))
    F = W4*WR; old = lambda a, b: piece_x(MOVE, a, b, F); new = lambda a, b: piece_x(MOD, a, b, F)
    mo, ve = W.text("Mo", x=old(0, 2), size=F, color=AMBER, spacing=SP), W.text("ve", x=old(2, 4), size=F, color=AMBER, spacing=SP, end=TYPED - o)
    it = W.text("it.", x=old(6, 9), size=F, color=AMBER, spacing=SP)
    slide = new(0, 2) - old(0, 2); dd = W.text("d", x=new(2, 3) - slide, size=F, color=AMBER, spacing=SP, start=TYPED - o)
    a, b = TYPED - o, TYPED + 22 - o
    W.keys(mo, x=[(a, old(0, 2), SWAP), (b, new(0, 2))]); W.keys(dd, x=[(a, new(2, 3) - slide, SWAP), (b, new(2, 3))]); W.keys(it, x=[(a, old(6, 9), SWAP), (b, new(5, 8))])
    ink_r = new(2, 3) + (adv("d", F) - SP*F)/2 + 12*WR; go_ = Track((a, ink_r - slide, SWAP), (b, ink_r))
    W.mod(M + "card", "Caret", above="bottom", start=a, end=a + 26, params=dict(width=10.0*WR, height=300.0*WR, radius=5.0*WR, fill=CREAM), keys=dict(x=go_))
    vw = adv("ve", F) - SP*F; r_ = old(2, 4) + vw/2 + 2*WR; l = old(2, 4) - vw/2 + 2*WR
    W.mod(M + "select", "Text selection", start=SEL - o, end=TYPED - o, params=dict(right=r_, top=-150.0*WR, bottom=150.0*WR, a=AMBER, b=INK), keys=dict(left=Track((SEL - o, r_, [0.3, 0, 0.2, 1]), (SEL + 9 - o, l))))
    W.mod(MAT + "warp", "Warp", start=DRAG - o, params=dict(push=120.0, size=300.0, speed=.55, light=.85), keys=dict(amount=lambda f: value.at(f + o)))
    # the wall: it stands there, dark, and the camera steps back from it
    D = E4 - OUT4; order = ORDER[:5]
    far = lambda i, j: math.hypot((i - 2)*1.1, (j - 2)*.9)             # one wave from the warped word outwards
    seen = sorted([(far(i, j), j, n) for j, row in enumerate(order) for i, n in enumerate(row) if n and n != "Your turn" and 1 <= i <= 4 and (1 <= j <= 3 or i in (2, 3))]); when = {}
    for q_, j, n in seen: when.setdefault(n, 34 + 3*len(when))
    at_ = lambda n: when.get(n, 60); gone = {}
    for q_, j, n in seen: gone.setdefault(n, TRAV - 30 - OUT4 + round(16*(1 - min(1, math.hypot((order[j].index(n) - 3)*1.1, (j - 3)*.9)/3))))      # the farthest goes dark first
    ts = tiles(D, at_, lit=lambda n: gone.get(n, TRAV - 30 - OUT4)); off = lambda f: 122 <= f < 130   # each mod acts once: a wave, not a crowd
    yt = tile("Your turn", AMBER, D, lambda t: t.mod(M + "card", "Caret", above="bottom", params=dict(width=10.0, radius=5.0, fill=INK), keys=dict(height=lambda f: 0 if off(f) else 150)), lit=TRAV - 14 - OUT4, stay=True)      # it lights last, and stays
    RW = 1.2; wl = Comp("Wall of mods", D, round(3760*RW), round(1640*RW)); X, Y = lambda i: ((i - 2)*530 - 530)*RW, lambda j: (j - 2)*320*RW
    away = [(f, thin(f), LIN) for f in range(TURN0, TURN1 + 1)] + [(H4 - OUT4, DIMW, LIN), (E4 - 1 - OUT4, 0)]
    for j, row in enumerate(order):
        for i, n in enumerate(row):
            if n == "Your turn": continue
            g = wl.group(ts[n] if n else tile("body", INK2, D, lambda t: None), x=X(i), y=Y(j), scale=RW/1.5, name=f"Tile · {n or 'the word'} {j}-{i}"); wl.keys(g, op=[(0, 0, SOFT), (12 if n else 34, 1, LIN)] + away)
    s.group(wl, x=530, scale=1/RW, start=OUT4, track="Set · back")
    g = s.group(yt, x=530, y=320, scale=1/1.5, start=OUT4, end=H4, lift=1, track="Set · middle"); s.keys(g, op=[(OUT4, 0, SOFT), (OUT4 + 12, 1)])
    g = s.group(W, scale=TILE_WORD/F, start=O4, lift=3, track="Clip"); s.keys(g, op=[(O4, 0, LIN), (O4 + 6, 1, LIN)] + [(f + OUT4, *k) for f, *k in away])      # the word that rests is handed over softly
    # the slider lies in the same plane as the word: when the camera turns, both turn
    KS_ = 1.5; e0 = SL0; e1 = OUT4 + 10; sl = Comp("Slider", e1 - e0, round(1160*KS_), round(300*KS_)); q = lambda t: Track(*[(f - e0, v, c) for f, v, c in t.k])
    sl.mod(M + "slider", "Slider", above="bottom", params=dict(y=40.0*KS_, width=980.0*KS_, line=12.0*KS_, knob=32.0*KS_, color=AMBER, track=[1, .957, .875, .36]), keys=dict(
        show=q(Track((SL0, 0, [0.2, 0.7, 0.1, 1]), (SL0 + 18, 1, LIN), (OUT4 - 8, 1, [0.5, 0, 0.5, 1]), (OUT4 + 8, .02))), value=q(value), press=q(Track((DRAG - 6, 0, SOFT), (DRAG + 3, 1, LIN), (DRAG + REL - 4, 1, SOFT), (DRAG + REL + 6, 0)))))
    lab = sl.text("Warp", x=(-490 + (adv("Warp", 58) - SP*58)/2)*KS_, y=-50*KS_, size=58*KS_, font="Inter SemiBold", color=CREAM, spacing=-.02, start=4, op=.0)
    sl.keys(lab, op=[(6, 0, SOFT), (16, .85, LIN), (OUT4 - 10 - e0, .85, SOFT), (OUT4 + 2 - e0, 0)])
    g = s.group(sl, y=(SY - 40)*US, scale=US/KS_, start=e0, lift=6, track="Slider"); s.keys(g, op=[(e0, 0, SOFT), (e0 + 5, 1, LIN), (OUT4 - 4, 1, SOFT), (OUT4 + 6, 0)])
    h0, h1, h2, h3 = SL0 + 2, DRAG - 8, DRAG + REL, DRAG + REL + 26; inn = Track((h0, 0, [0.3, 0, 0.1, 1]), (h1, 1)); outt = Track((h2, 0, [0.6, 0, 0.7, 0.6]), (h3, 1))
    def tip(f):
        kx = -490 + 980*value.at(f); i = inn.at(f); q_ = outt.at(f)
        return ((kx + (1 - i)*800 + q_*420)*US, (SY + (1 - i)*330 + 60*math.sin(math.pi*i)*(1 - i) + q_*400)*US)
    pointer(s, "Pointer · slider", tip, h0, h3, w=72*US, lift=9, s=[(DRAG - 6, 1, OUT), (DRAG, .86, LIN), (DRAG + REL - 4, .86, SOFT), (DRAG + REL + 4, 1)])

# ---------------------------------------------------------------- 5 Or just ask.  (place "window": px of the app window, 1600 x 820, its top left at -800, -460)
O5, TYPE5, SEND, LAND, WIN = 906, 936, 1032, 1080, 1146
RUN0, RUN1, RIP, H5, HEND = 1270, 1388, 1450, 1568, 1814   # the playhead runs through the film; a click on a mod; the window is left behind; end
O6, H6 = H5, HEND
ZP = 1.55; FSP = 155 / ZP; ASK = "Or" + WS + "just" + WS + "ask."
DOCK = [0.4, 0, 0.05, 1]
ZR, XR, YR = 1.86, -340.0, -70.0                            # close to the mod that is clicked
S5 = O5 + 4                                                # the two walls are the same picture while they hand over
REW = 24                                                   # frames of the rewind
LEAVE = 44                                                 # frames in which the camera passes the window
def box(n): b = list(map(int, open(os.path.join(ROOT, "assets", f"ui-{n}.txt")).read().split())); return (b[0] + b[2])/4 - 800, (b[1] + b[3])/4 - 460, (b[2] - b[0])/2, (b[3] - b[1])/2
def ui(s, n, start, **k):
    x, y, w, h = box(n); return s.image("UI · " + n, os.path.join(ROOT, "assets", f"ui-{n}.png"), x=x, y=y, w=w, start=start, **k)
KS = 1.3                                                   # the strip is drawn larger than it is shown: the camera stands at 1.2
FILM = HEND + LATE                                         # frames of the whole film: the ruler, the clips and the clock agree with it
PPS = 47                                                   # the ruler: 94 px = 2 s
FULL = FILM/60*PPS                                         # the length of the film on it
CLIP_D = "#3E3E72"                                         # a dark clip has to stand off the track it lies on
CLIPS = [("Face", AMBER, INK, 190, None), (CUTIT, CLIP_D, AMBER, 230, 1), (MOVE, AMBER, INK, 262, 1), (MOD, CLIP_D, AMBER, 262, 2), (ASK, AMBER, INK, round(FULL) - 944 - 24, 1)]      # the colours of the shots
_real = lambda x, a, b: x + (b - a)*PPS/60                  # the playhead at real speed
PH0 = LAND + 62
_a = -628.0; _b = _real(_a, PH0 + 12, RUN0); _c = -598.0
def smooth_run(pts):
    """A curve through (frame, x) that never turns back and has no corners: one key a frame."""
    n = len(pts); h = [pts[i+1][0] - pts[i][0] for i in range(n - 1)]; q = [(pts[i+1][1] - pts[i][1])/h[i] for i in range(n - 1)]
    m = [PPS/60] + [2*q[i-1]*q[i]/(q[i-1] + q[i]) for i in range(1, n - 1)] + [0]; out = []
    for i in range(n - 1):
        for f in range(pts[i][0], pts[i+1][0]):
            t = (f - pts[i][0])/h[i]; out.append((f, (2*t**3 - 3*t*t + 1)*pts[i][1] + (t**3 - 2*t*t + t)*h[i]*m[i] + (3*t*t - 2*t**3)*pts[i+1][1] + (t**3 - t*t)*h[i]*m[i+1], LIN))
    return out + [(pts[-1][0], pts[-1][1], [0.5, 0, 0.1, 1])]
_edge = lambda i: -650 + sum(k[3] + 6 for k in CLIPS[:i]) - 3
# it runs through the clips at the pace of the lines: short, short, long on the mod, then to the end
RUN = smooth_run([(RUN0, _b), (RUN0 + 10, _edge(1)), (RUN0 + 32, _edge(2)), (RUN0 + 54, _edge(3)), (RUN0 + 90, _edge(4)), (RUN1, -650 + FULL - 3)])
head5 = Track((PH0, _a, LIN), (PH0 + 12, _a, LIN), *RUN, (RUN1 + REW, _c, LIN), (H5 + 44, _real(_c, RUN1 + REW, H5 + 44)))
def under(f):
    """Which clip the playhead is on."""
    x = head5.at(f) + 650; e = 0
    for i, k in enumerate(CLIPS):
        e += k[3] + 6
        if x < e - 3: return i
    return len(CLIPS) - 1
CLIP_WARP = dict(amount=.6, push=160.0, size=760.0, speed=.55)      # long waves: with short ones the o closes and the word reads "Mad"
_made = {}
def once(fn): return lambda: _made[fn.__name__] if fn.__name__ in _made else _made.setdefault(fn.__name__, fn())
@once
def strip():
    """The timeline with the film on it. Frame 0 = LAND; its middle is (0, 250) in the window. The clips come out from behind the player."""
    D = H5 - LAND + 44; S = Comp("Timeline clips", D, 2500, 1400); Y = lambda y: (y - 250)*KS; x = -650; IN = [0.35, 0, 0.1, 1]
    for i, (n, bg, ink, wd, t) in enumerate(CLIPS):
        k = Comp("Clip · " + n.replace(WS, " "), D, wd*2 + 16, 212); q = i*6; pick = Track((WIN + 40 - LAND, 0, SOFT), (WIN + 54 - LAND, 8))      # chosen when the panel that names its mod comes in
        k.mod(M + "card", "Clip body", above="bottom", params=dict(width=wd*2.0, height=196.0, radius=22.0, fill=bg, edge=CREAM, light=.6), keys=dict(line=pick) if t == 2 else None)
        if t == 2: w = Comp("Words", D, wd*2, 196); w.text(n, size=96, color=ink, spacing=SP); w.mod(MAT + "warp", "Warp", params=CLIP_WARP); k.group(w)
        elif t: k.text(n, size=96, color=ink, spacing=SP)
        else: k.mod(M + "face", "Face", above="bottom", params=dict(size=1.5, ink=ink))
        cx = x + wd/2; g = S.group(k, scale=.5*KS, x=cx*KS, y=Y(207), start=q, end=D); x0 = PX_ + (i - 2)*70
        S.keys(g, x=[(q, x0*KS, IN), (q + 34, cx*KS)], y=[(q, Y(-60), [0.45, 0, 0.2, 1]), (q + 30, Y(207))], r=[(q, (i - 2)*7, IN), (q + 36, 0)], s=[(q, .7, IN), (q + 30, 1)]); x += wd + 6
    t0, t1 = 46, 74; AW = FULL*2; run = lambda f: head5.at(f + LAND)
    wide = Track((t0, 0, [0.6, 0, 0.1, 1]), (t1, AW)); full_ = Track((t1 - 8, 0, SOFT), (t1 + 10, 1))      # the bars fall off over 260 in front of the edge
    au = Comp("Audio clip", D, round(AW) + 16, 144); au.mod(M + "card", "Clip body", above="bottom", params=dict(height=128.0, radius=18.0, fill=INK3), keys=dict(width=wide, x=lambda f: (wide.at(f) - AW)/2))
    au.mod(M + "wave", "Waveform", above="bottom", params=dict(x0=20 - AW/2, x1=AW/2 - 20, pitch=13.0, width=6.0, height=100.0, rest=.5, kick=.5, color=AMBER), keys=dict(edge=lambda f: wide.at(f) - AW/2 - 290 + 300*full_.at(f), head=lambda f: (run(f) + 650)*2 - AW/2, beat=lambda f: f/30))
    S.group(au, scale=.5*KS, x=(-650 + FULL/2)*KS, y=Y(300), start=t0, in_f=t0)
    h0 = PH0 - LAND; ph = Comp("Playhead", D, 120, 760); ph.mod(M + "stroke", "Playhead", above="bottom", params=dict(ax=0.0, bx=0.0, c1x=0.0, c2x=0.0, ay=-266.0, c1y=-130.0, c2y=20.0, by=156.0, width=6.0, head_b=0.0, ink=CREAM, rim=6.0, paper=INK), keys=dict(upto=Track((h0, 0, HERO), (h0 + 20, 1)), head_a=Track((h0, 0, [0.2, 1.3, 0.4, 1]), (h0 + 12, 24))))
    pc = S.group(ph, scale=.5*KS, y=Y(262), start=h0, in_f=h0); S.keys(pc, x=[(f, run(f)*KS, LIN) for f in range(h0, D + 1)])
    return S
TC0 = WIN + 8                                              # the clock arrives with the player panel
_FS = ImageFont.truetype(font_file("Inter-SemiBold.ttf"), 1000)
@once
def clock():
    """The player's clock says where the playhead is. Frame 0 = TC0."""
    D = H5 + 44 - TC0; t = Comp("Timecode", D, 220, 40); w = lambda q: _FS.getlength(q)/1000*25; z, k = w("0"), w(":"); kw = dict(size=30.25, font="Inter SemiBold", color=AMBER)
    val = lambda f: min(FILM, max(0, round((head5.at(f + TC0) + 650) / PPS * 60))); at = [-110]
    for q in "00:00:00:00": at.append(at[-1] + (k if q == ":" else z))       # every sign has a place of its own: the line keeps its length while the digits run
    for i in range(6): t.text("00:00:"[i], x=(at[i] + at[i + 1])/2, **kw)
    t.text(":", x=(at[8] + at[9])/2, **kw); shown = []; f = 0
    while f < D:                                           # new every second frame, every frame while it runs back
        n = 1 if RUN1 - 1 <= f + TC0 < RUN1 + REW + 1 else 2; v = val(f); shown.append((f, f"{v // 60:02d}{v % 60:02d}")); f += n
    for i, j in enumerate((6, 7, 9, 10)):
        runs = []
        for f, q in shown:
            if not runs or runs[-1][1] != q[i]: runs.append((f, q[i]))
        for (f, q), e in zip(runs, [r_[0] for r_ in runs[1:]] + [D]): t.text(q, x=(at[j] + at[j + 1])/2, start=f, end=e, **kw)
    return t
SHOWN = ["Halftone", "Glass", "Warp", "Pixels", "Dither", "Slice", "Ripple", "Screen", "Slit"]
SHELF = lambda i: ((122 + (i % 3)*113 + 52)*2 - 470, (130 + (i // 3)*112 + 30)*2 - 470)      # middle of picture i in the panel, drawn at double size
FLY1 = WIN + 48                                            # the window is complete
@once
def wall5():
    """The tiles of the wall, on the clock of shot 5: behind the prompt, in flight and in the panel they are the same groups."""
    return tiles(H5 + 44 - O5, lambda n: WIN - O5 + 78 + 9*(SHOWN.index(n) if n in SHOWN else 0), every=112, lead=O5 - DRAG)

QW = 1.9 / ZP                                              # the wall as shot 4 leaves it
WALL_AT = lambda i, j: (PX_ + (i - 3)*530*QW, PY_ + (j - 3)*320*QW)
DIMQ = .10                                                 # its brightness behind the clips
@once
def shelf():
    """The Mods panel. Its pictures are the same mods as on the wall, running. Frame 0 = WIN."""
    D = H5 + 44 - WIN; s = Comp("Mods panel", D, 940, 940); im = s.image("UI · media", os.path.join(ROOT, "assets", "ui-media.png"), w=940); s.keys(im, op=[(38, 0, SOFT), (52, 1)])
    ts = wall5(); hit = RIP - WIN
    for i, n in enumerate(SHOWN):
        x, y = SHELF(i); q = 20 + 2*i; g = s.group(ts[n], x=x, y=y, scale=.28, start=q, in_f=q + WIN - O5, name="Preview · " + n); s.keys(g, op=[(q, 0, SOFT), (q + 10, 1)])
        if n == "Ripple": s.keys(g, op=[(q, 0, SOFT), (q + 10, 1)], s=[(hit - 3, 1, SOFT), (hit + 3, .84, [0.3, 0, 0.2, 1]), (hit + 20, 1)])
    ring = Comp("Selected", D, 784, 470); ring.mod(M + "card", "Outline", above="bottom", params=dict(width=772.0, height=458.0, radius=70.0, fill=[0, 0, 0, 0], edge=AMBER, line=11.0)); x, y = SHELF(SHOWN.index("Ripple"))
    s.keys(s.group(ring, x=x, y=y, scale=.28, start=hit, in_f=hit), op=[(hit, 0, SOFT), (hit + 7, 1)]); return s
@once
def sliders():
    """The controls in the Details panel draw themselves. Frame 0 = WIN."""
    D = H5 + 44 - WIN; s = Comp("Details · sliders", D, 684, 940)
    for i, v in enumerate(((.72, .34), (.314, .56), (.35, .5), (.5, .42))):
        q = 45 + 4*i; e = s.mod(M + "slider", f"Control {i+1}", above="bottom", start=q, params=dict(x=0.0, y=(96 + (i + 1)*62)*2.0 - 470, width=612.0, line=8.0, knob=15.0, color=AMBER, track=[1, .957, .875, .26]), keys=dict(value=Track((RIP - WIN + 2 + 2*i, v[0], [0.3, 0, 0.1, 1]), (RIP - WIN + 22 + 2*i, v[1])), show=Track((q, 0, [0.4, 0, 0.1, 1]), (q + 18, 1))))
    return s
PANEL, EDGE_ = "#24244A", "#3B3B6B"
def body(n, grow):
    """The plain panel that opens before its contents: grow(comp half-width, half-height) gives the start (x, y, w, h) relative to its middle."""
    x, y, w, h = box(n); b = Comp("Panel · " + n, 60, round(w) + 16, round(h) + 16); X, Y, W, H = grow(w, h); E = [0.4, 0, 0.05, 1]; N = 30
    b.mod(M + "card", "Panel body", above="bottom", params=dict(radius=10.0, fill=PANEL, edge=EDGE_, line=1.0), keys=dict(x=Track((0, X, E), (N, 0)), y=Track((0, Y, E), (N, 0)), width=Track((0, W, E), (N, w)), height=Track((0, H, E), (N, h)))); return b, x, y
def window(s, at):
    """The editor around the picture, in its own px: every part is one layer that stands a little in front of the last one. The panels open from what is already there; at the end the camera flies through the player, and the panels go by because they stand still."""
    end = H5 - O5 + LEAVE; e0 = H5 - O5; BASE = -22
    sh = s.image("Shadow", os.path.join(ROOT, "assets", "shadow.png"), y=-50 + 26, w=2000, start=at, end=end, lift=BASE - 6, track="Window · shadow"); s.keys(sh, op=[(at, 0, SOFT), (at + 30, 1, LIN), (e0 - 10, 1, SOFT), (e0 - 1, 0)])
    q = ui(s, "win", at, end=end, lift=BASE, track="Window · body"); s.keys(q, op=[(at, 0, SOFT), (at + 18, 1, LIN), (e0 - 10, 1, SOFT), (e0 - 1, 0)])
    opens = dict(timeline=(0, lambda w, h: (-650 + FULL/2 - box("timeline")[0], 245 - box("timeline")[1], FULL + 28, 196)), player=(5, lambda w, h: (0, 4, PW, PH)), media=(9, lambda w, h: (-w/2 + 10, 0, 20, h)), details=(18, lambda w, h: (w/2 - 10, 0, 20, h)))
    for n, (t, g) in opens.items():
        b, x, y = body(n, g); s.keys(s.group(b, x=x, y=y, start=at + t, end=at + t + 60, lift=BASE + 4, track="Window · opens " + n), op=[(at + t, 0, SOFT), (at + t + 6, 1)])
    #        in: frame, x, fade    lift
    P = dict(timeline=(22, 0, 12, -12), player=(28, 0, 12, -4), clock=(29, 0, 12, -3), menu=(28, 0, 14, -12), shelf=(16, 0, 0, -7), details=(42, 40, 14, -12), sliders=(30, 0, 0, -8))
    for n, (t, dx, n_, lift) in P.items():
        a = at + t
        if n == "clock": x, y = -276 + 58 + 5.8, 31.8; l = s.group(clock(), scale=.58, x=x, y=y, start=a, end=end, in_f=a + O5 - TC0, lift=lift, track="Window · clock")
        elif n == "shelf": x, y = box("media")[:2]; l = s.group(shelf(), scale=.5, x=x, y=y, start=a, end=end, in_f=t, lift=lift, track="Window · mods")
        elif n == "sliders": x, y = box("details")[:2]; l = s.group(sliders(), scale=.5, x=x, y=y, start=a, end=end, in_f=t, lift=lift, track="Window · sliders")
        elif n == "details":                               # the panel names the mod that was clicked
            x, y = box("details")[:2]; l = ui(s, n, a, end=at + RIP - WIN + 9, lift=lift, track="Window · details"); s.keys(l, op=[(a, 0, SOFT), (a + n_, 1)], x=[(a, x + dx, OUT), (a + 26, x)])
            l = ui(s, "ripple", at + RIP - WIN, end=end, lift=lift + .5, track="Window · details 2"); s.keys(l, op=[(at + RIP - WIN, 0, SOFT), (at + RIP - WIN + 8, 1)]); continue
        else: x, y = box(n)[:2]; l = ui(s, n, a, end=end, lift=lift, track="Window · " + n)
        if n_: s.keys(l, op=[(a, 0, SOFT), (a + n_, 1, LIN)] + ([(e0 - 10, 1, SOFT), (e0 - 1, 0)] if n in ("player", "clock") else []))
ARROW = (("Arrow stem", (0, 44), (0, -40)), ("Arrow left", (-38, -4), (0, -42)), ("Arrow right", (38, -4), (0, -42)))
def line_(a, b, m=1.0, x=0.0):
    """A straight line for the mod stroke."""
    P = dict(ax=a[0]*m + x, ay=a[1]*m, bx=b[0]*m + x, by=b[1]*m); return dict(P, c1x=P["ax"]*2/3 + P["bx"]/3, c1y=P["ay"]*2/3 + P["by"]/3, c2x=P["ax"]/3 + P["bx"]*2/3, c2y=P["ay"]/3 + P["by"]*2/3)
def picture(i, D, K):
    """What the player shows when the playhead is on clip i: the same colours, the same move."""
    n, bg, ink, wd, t = CLIPS[i]; W, H = round(PW*K), round(PH*K); pc = Comp("Picture · " + n.replace(WS, " "), D, W, H); E = [0.2, 0.8, 0.15, 1]; F = (0, 300, 220, 300, 147)[i]; bg = AMBER if i in (1, 2) else INK; ink = INK if i == 4 else AMBER
    pc.mod(M + "card", "Ground", above="bottom", params=dict(width=W + 80.0, height=H + 80.0, radius=0.0, fill=bg))
    w = Comp("Words", D, W, H); w.text(n, size=F, color=ink, spacing=SP)
    if i == 1:                                             # the dark clip on the amber sheet, cut in two
        k = w; w = Comp("Clip", D, W, H); w.mod(M + "card", "Clip body", above="bottom", params=dict(width=W + 200.0, height=400.0, radius=40.0, fill=INK, light=1.0)); w.group(k)
        w.mod(M + "slice", "Slice", params=dict(x=piece_x(n, 1, 2, F)), keys=dict(gap=Track((8, 0, E), (18, 90)), shift=Track((8, 0, E), (18, 60))))
    if i == 3: w.mod(MAT + "warp", "Warp", params=dict(push=110.0, size=280.0, speed=1.2), keys=dict(amount=Track((0, .2, SOFT), (14, .7))))
    if i == 2:                                             # the dark card slides over the amber sheet
        k = Comp("Card", D, W, H); k.mod(M + "card", "Card", above="bottom", params=dict(width=1010.0, height=560.0, radius=74.0, fill=INK2, light=1.0, shadow=.5, shadow_ink=UMBRA, shadow_size=60.0, shadow_y=30.0)); k.group(w)
        pc.keys(pc.group(k), x=[(0, -520, E), (min(D, 14), 0)], y=[(0, 150, E), (min(D, 14), 0)])
    elif i == 4:                                           # the prompt
        k = Comp("Prompt", D, W, H); m = 1180/1600; k.mod(M + "card", "Prompt body", above="bottom", params=dict(width=1180.0, height=299*m, radius=299*m/2, fill=AMBER, light=.8, depth=14.0))
        w = Comp("Words", D, W, H); fs = FSP*2*m; x0 = -590 + 108*m; wd_ = adv(n, fs) - SP*fs; w.text(n, x=x0 + wd_/2, size=fs, color=INK, spacing=SP); k.group(w); bx = 590 - 299*m/2
        k.mod(M + "card", "Caret", params=dict(x=x0 + wd_ + 12, width=7.4, height=131.0, radius=3.7, fill=INK)); k.mod(M + "card", "Button", params=dict(x=bx, width=237*m, height=237*m, radius=400.0, fill=INK, light=.8))
        for nm, a, b in ARROW: k.mod(M + "stroke", nm, params=dict(line_(a, b, m, bx), width=16*m, head_a=0.0, head_b=0.0, ink=AMBER))
        pc.group(k)
    else: pc.group(w)
    return pc
def rewind(D, K):
    """The film runs back through the player as one strip, tied to the playhead, and ends on the face."""
    W, H = round(PW*K), round(PH*K); rw = Comp("Rewind", D, W, H); mid = []; e = -650
    for k in CLIPS: mid.append(e + k[3]/2); e += k[3] + 6
    def at(f):
        x = head5.at(f + RUN1)
        if x <= mid[0]: return 0.0
        if x >= mid[3]: return 3 + min(1, (x - mid[3])/(-650 + FULL - 3 - mid[3]))
        i = next(i for i in range(4) if x < mid[i + 1]); return i + (x - mid[i])/(mid[i + 1] - mid[i])
    fc = Comp("Picture · Face", D, W, H); fc.mod(M + "card", "Ground", above="bottom", params=dict(width=W + 80.0, height=H + 80.0, radius=0.0, fill=AMBER)); fc.mod(M + "face", "Face", params=dict(ink=INK, size=FACE_W, open=1.0, draw=1.0, look_x=-10.0, look_y=5.0))
    for j in range(5):
        g = rw.group(fc if j == 0 else picture(j, D + 16, K), end=D, in_f=0 if j == 0 else 16, name="Back · " + CLIPS[j][0].replace(WS, " ")); rw.keys(g, x=[(f, (j - at(f))*W, LIN) for f in range(D + 1)])
    rw.mod(M + "camera-blur", "Blur of the rewind", params=dict(shutter=180.0), keys=dict(speed_x=lambda f: (at(max(0, f - .5)) - at(f + .5))*W)); return rw
def ring(i, j):
    """Frame on which the light of the press reaches a tile, and how it rises and falls there."""
    x, y = WALL_AT(i, j); return SEND + 2 + round(9*math.hypot((x - PX_ - 330)/650, (y - PY_)/392))
def ask(S):
    d = H5 - O5; o = O5; s, back = S["window"], S["behind"]; cam = s.r.cam
    # the wall stays where it is, out of focus; the press sends a ring of light over it
    ts = wall5(); KW = .7; wl = Comp("Wall behind", WIN + 16 - o, round(4560*KW), round(2000*KW))
    for j, row in enumerate(ORDER):
        for i, n in enumerate(row):
            if n == "Your turn" or j == 0: continue
            x, y = WALL_AT(i, j); t = ring(i, j) - o
            g = wl.group(ts[n or "Warp"], x=(x - PX_)*KW, y=(y - PY_)*KW, scale=QW/1.5*KW, end=wl.dur, name=f"Wall · {n} {j}-{i}")
            wl.keys(g, op=[(0, 0, LIN), (6, DIMW, LIN), (t, DIMW, SOFT), (t + 12, .72, LIN), (t + 15, .72, SOFT), (max(t + 40, LAND + 12 - o), DIMQ), (WIN - 6 - o, DIMQ, SOFT), (WIN + 14 - o, 0)])
    wl.mod(MAT + "defocus", "Out of focus", keys=dict(radius=lambda f: 1080/min(wl.w, wl.h)*KW * Track((S5 - o, 0, [0.4, 0, 0.1, 1]), (S5 + 40 - o, 26, LIN), (SEND + 2 - o, 26, SOFT), (SEND + 20 - o, 9, SOFT), (LAND - o, 26)).at(f)))
    back.group(wl, x=PX_, y=PY_, scale=1/KW, track="Set · middle")
    window(s, WIN - o)
    s.group(strip(), scale=1/KS, y=250, start=LAND - o, end=d + LEAVE, lift=-6, track="Window · clips")
    # the prompt: tile -> pill -> player
    K = 2.0; pr = Comp("Prompt → player", d, 2080, 1280); E1 = [0.5, 0, 0.05, 1]; E2 = [0.6, 0, 0.1, 1]; m0, m1 = SEND + 9 - o, SEND + 46 - o; q = 34
    tw, th, tr_ = TW*1.9/ZP*K, TH*1.9/ZP*K, TR*1.9/ZP*K; pw, ph_ = 1240/ZP*K, 232/ZP*K
    press = Track((SEND - 1 - o, 0, SOFT), (SEND + 4 - o, 1, LIN), (SEND + 6 - o, 1, [0.3, 0, 0.2, 1]), (SEND + 20 - o, 0))
    W_, H_, R_ = Track((S5 - o, tw, E1), (q, pw, LIN), (m0, pw, E2), (m1, PW*K)), Track((S5 - 3 - o, th, E1), (q - 4, ph_, LIN), (m0, ph_, E2), (m1, PH*K)), Track((S5 - 3 - o, tr_, E1), (q - 4, ph_/2, LIN), (m0, ph_/2, E2), (m1, 0))
    soft = Track((0, 0, E1), (q, 1, LIN), (LAND - o, 1, SOFT), (WIN + 6 - o, 0))      # it lifts off the wall, and lies flat in the window
    lift = Track((0, 0, E1), (q, 1, LIN), (FLY1 - 10 - o, 1, SOFT), (FLY1 + 14 - o, 0))
    pr.mod(M + "card", "Prompt body", above="bottom", params=dict(fill=AMBER, shadow_size=110.0, shadow_x=26.0), keys=dict(light=lambda f: TILE_LIGHT * (1 - (1 - soft.at(f)) * (f > q)), depth=lambda f: 18*soft.at(f)*(1 - press.at(f)), shadow=lambda f: .7*lift.at(f), shadow_y=lambda f: 56*lift.at(f), width=lambda f: W_.at(f) - 22*press.at(f), height=lambda f: H_.at(f) - 14*press.at(f), radius=R_))
    left = -pw/2 + 84/ZP*K; fs = FSP*K; step = 3.2; T0 = TYPE5 - o; t = ASK; n = len(t)
    tx = Comp("Prompt text", d, 1700, 300)
    tw_ = adv(t, fs) - SP*fs; wd = tx.text(t, x=left + tw_/2, size=fs, color=INK, spacing=SP, start=T0 - 2)
    wd["animations"] = {"in": {"duration": T(int(n*step) + 20), "source": {"mod": modsource(TYPE + "type-on", dict(step=step, uneven=0.0, pause=0.0, start=2.0, caret="none"))}}}
    cx = lambda f: left + (adv(t[:max(0, min(n, math.ceil((f - T0 + 1) / step)))], fs) + 10 if f >= T0 else 0)
    homex = Track((S5 - 3 - o, 0, E1), (q, left)); cw, ch = 10*1.9/1.5/ZP*K, 150*1.9/1.5/ZP*K             # the caret of the tile it comes from
    tx.mod(M + "card", "Caret", above="bottom", end=m0 + 10, params=dict(radius=5.0, fill=INK), keys=dict(width=Track((S5 - 3 - o, cw, E1), (q, 10)), x=lambda f: homex.at(f) if f < T0 else cx(f), height=Track((S5 - 3 - o, ch, E1), (q, 178))))
    tc = pr.group(tx, end=m0 + 14); pr.keys(tc, y=[(m0 - 3, 0, EXIT), (m0 + 6, -150)], op=[(m0 - 1, 1, SOFT), (m0 + 6, 0)])
    bx = pw/2 - ph_/2; q0 = q - 13; se = Comp("Send", m0 + 16 - q0, 300, 300); bw = ph_ - 62
    se.mod(M + "card", "Button", above="bottom", params=dict(width=bw, height=bw, fill=INK, radius=400.0, light=.8))
    for nm, a, b_ in ARROW: se.mod(M + "stroke", nm, start=4, params=dict(line_(a, b_), width=16.0, head_a=0.0, head_b=0.0, ink=AMBER), keys=dict(upto=Track((4, 0, OUT), (14, 1))))
    S = Track((q0, 0.12, [0.2, 0.8, 0.1, 1]), (q + 2, 1, LIN), (m0, 1, [0.5, 0, 0.6, 1]), (m0 + 14, 0)); sg = pr.group(se, x=bx, start=q0, in_f=0, end=m0 + 14)
    pr.keys(sg, s=[(f, max(.045, S.at(f) * (1 - .15*press.at(f))), LIN) for f in range(q0, m0 + 15)], op=[(q0, 1, LIN), (m0 + 11, 1, LIN), (m0 + 14, 0, LIN)])
    f0 = m0 + 11; pr.mod(M + "face", "Face", start=f0, above="bottom", params=dict(ink=INK), keys=face_keys(f0, o, K))
    a = RUN0; RW = RUN1
    while a < RW:                                          # the player shows the clip under the playhead
        i = under(a); b = a
        while b < RW and under(b) == i: b += 1
        if i: pr.group(picture(i, b - a, K), start=a - o, end=b - o, track="Pictures")
        a = b
    pr.group(rewind(REW + 6, K), start=RUN1 - o, end=RUN1 + REW + 6 - o, track="Pictures")
    g = s.group(pr, scale=1/K, x=PX_, y=PY_, track="Prompt"); s.keys(g, lift=[(0, Z_WIN, [0.4, 0, 0.1, 1]), (948 - LATE - o, 0)])      # it comes off the wall, and the camera goes back with it
    ins, outs = Track((SEND - 34, 0, [0.3, 0, 0.08, 1]), (SEND - 5, 1)), Track((SEND + 9, 0, [0.6, 0, 0.8, 0.6]), (SEND + 32, 1)); sx, sy = PX_ + bx/K + 6, PY_ + 10
    def tap(f):
        f += o; i, q_ = ins.at(f), outs.at(f); return sx + (1 - i)*250 + 210*q_, sy + (1 - i)*330 + 34*math.sin(math.pi*i)*(1 - i) + 480*q_
    pointer(s, "Pointer · send", tap, SEND - 34 - o, SEND + 32 - o, w=50, lift=8, s=[(SEND - 3 - o, 1, SOFT), (SEND + 2 - o, .84, LIN), (SEND + 6 - o, .84, OUT), (SEND + 16 - o, 1)])
    tx_, ty_ = SHELF(SHOWN.index("Ripple")); tx_, ty_ = box("media")[0] + tx_/2 + 14, box("media")[1] + ty_/2 - 2
    GRAB, FREE = RUN0 - 5, RUN1 + REW + 2; hx, hy = (lambda f: head5.at(f) + 3), 134.0
    in5, go5, out5 = Track((RUN0 - 34, 0, [0.3, 0, 0.08, 1]), (GRAB - 2, 1)), Track((FREE, 0, [0.5, 0, 0.08, 1]), (RIP - 5, 1)), Track((RIP + 36, 0, [0.5, 0, 0.7, 0.9]), (RIP + 60, 1))
    def tip(f):
        f += o; i, g_, q_ = in5.at(f), go5.at(f), out5.at(f); x = hx(f) + (1 - i)*300; y = hy + (1 - i)*330 + 40*math.sin(math.pi*i)*(1 - i)
        return x + (tx_ - x)*g_ - (tx_ + 960/ZW + 60)*q_, y + (ty_ - y)*g_ + 40*math.sin(math.pi*g_) + 46*q_
    pointer(s, "Pointer", tip, RUN0 - 34 - o, RIP + 60 - o, w=52, lift=-4, s=[(GRAB - 2 - o, 1, SOFT), (GRAB + 3 - o, .84, LIN), (FREE - 2 - o, .84, SOFT), (FREE + 6 - o, 1, LIN), (RIP - 4 - o, 1, SOFT), (RIP - o, .84, LIN), (RIP + 3 - o, .84, SOFT), (RIP + 14 - o, 1)])
    # one long wave, never steeper than the picture can bend (push < wave length / 10 / crests); the camera goes back while it runs
    hit = s.world(tx_, ty_, -7); f0_ = RIP + LATE; at = lambda f: cam.see(f, hit)
    s.r.mod(MAT + "ripple", "Ripple · on the editor", start=f0_, end=H5 + LATE, params=dict(push=136.0, reach=2500.0, wide=1400.0, crests=1.0, light=.42, split=0.0, flat_by=.9), keys=dict(
        center_x=lambda f: .5 + at(f)[0]/1920, center_y=lambda f: .5 + at(f)[1]/1080, travel=Track((f0_, 0, [0.47, 0.2, 0.86, 0.8]), (f0_ + 98, 1))))
FACE_W = 4.0                                               # logo units -> px at K = 2 while the face is in the player
def face_keys(f0, o, K):
    b = BLINK(RIP + 88 - o); op = Track((f0, .06, LIN), (f0 + 6, .06, [0.2, 0.9, 0.3, 1]), (f0 + 16, 1)); r = lambda f: f - o
    return dict(size=Track((f0, .02, [0.3, 0.3, 0.1, 1]), (f0 + 20, FACE_W)), open=lambda f: min(op.at(f), b.at(f)), draw=Track((f0 + 10, 0, [0.4, 0, 0.1, 1]), (f0 + 32, 1)),
        look_y=Track((f0, 0, LIN), (r(LAND + 2), 0, SOFT), (r(LAND + 16), 9, LIN), (r(WIN + 34), 9, SOFT), (r(WIN + 50), 0, LIN), (r(RUN1), 5, LIN), (r(RIP + 6), 5, SOFT), (r(RIP + 30), 0)),
        look_x=Track((f0, 0, LIN), (r(LAND + 2), 0, SOFT), (r(LAND + 16), -8, SOFT), (r(LAND + 50), 9, LIN), (r(WIN + 6), 9, SOFT), (r(WIN + 24), -9, LIN), (r(WIN + 34), -9, SOFT), (r(WIN + 50), 0, LIN), (r(RUN1), -10, LIN), (r(RIP + 6), -10, SOFT), (r(RIP + 34), 0)))


# ---------------------------------------------------------------- 6 End
TAG = "Edit anything. Even the editor."; TF = 86
def end(S):
    s = S["logo"]; d = H6 - O6; o = O6; s0, s1 = 38, 60; E = [0.5, 0, 0.03, 1]
    ww = adv("AstraCut", WF) - SP*WF; gapx = GAPX; total = LS + gapx + ww; tx = -total/2 + LS/2; ty = -76; wx = tx + LS/2 + gapx + ww/2; ly = 196
    # the picture of the player flies ahead of the camera, through the window, to the place of the logo
    KL = 1.4; lg = Comp("Logo", d, round(1000*KL), round(700*KL)); M_ = lambda v0, v1, k=KL: Track((10, v0*k, E), (44, v1*k)); W0_ = PW*M5/M6
    lg.mod(M + "card", "Logo tile", above="bottom", params=dict(fill=AMBER, height=LS*KL, shadow_size=90.0*KL, shadow_x=20.0*KL, shadow_y=34.0*KL), keys=dict(width=M_(W0_, LS), radius=M_(0, 57*LS/240), light=M_(0, .9, 1), shadow=M_(0, .5, 1)))
    lg.mod(M + "face", "Logo face", above=None, params=dict(ink=INK), keys=dict(size=M_(FACE_W/2*M5/M6, LS/160), open=BLINK(170)))
    # it flies a little ahead of the eye and never gets smaller; when the eye has arrived it stands in the logo
    cam = s.r.cam; N = 1602 - o - LATE; q0 = cam.see(o + LATE, S["window"].world(PX_, PY_, 2)); a1 = LOGO_IN[0]/M6; at = {}
    for f in range(N + 1):
        e = bez([0.4, 0, 0.2, 1], f/N); eye, (rt, dn, fw), _ = cam.eye(f + o + LATE); sh = q0[2]*(a1/q0[2])**e; z = cam.F/sh; at[f] = [eye[i] + fw[i]*z + rt[i]*q0[0]*(1 - e)/sh + dn[i]*q0[1]*(1 - e)/sh for i in range(3)]
    g = s.group(lg, x=tx, y=ty, scale=1/KL, track="Prompt"); s.keys(g, x=[(f, (v[0] - s.at[0])/M6, LIN) for f, v in at.items()], y=[(f, (v[1] - s.at[1])/M6, LIN) for f, v in at.items()], lift=[(f, s.at[2] - v[2], LIN) for f, v in at.items()])
    # the name is cut in two and closes on the playhead, the way the clip opened
    hw, hh = round(ww) + 100, 344; wm = Comp("AstraCut · name", d, hw + 260, hh); S_ = [0.15, 0.7, 0.15, 1]
    for nm, a, b, sg, ox_ in (("Astra", 0, 5, 1, -34), ("Cut", 5, 8, -1, 34)):
        h = Comp("Half · " + nm, d, hw, hh); h.text(nm, x=piece_x("AstraCut", a, b, WF), size=WF, color=CREAM, spacing=SP); g = wm.group(h, start=s0)
        wm.keys(g, y=[(s0, sg*hh, S_), (s1 - 6, sg*34, LIN), (s1, sg*34, [0.6, 0, 0.2, 1]), (s1 + 9, 0)], x=[(s0, ox_, LIN), (s1, ox_, [0.6, 0, 0.2, 1]), (s1 + 9, 0)])
    # the playhead: down through the cut, then along the line, which it writes
    tfont = lambda t: sum(_FS.getlength(k) for k in t)/1000*TF/1.2102 - .02*TF*len(t); lw = tfont(TAG) + .02*TF; left = -lw/2; T0 = s1 + 26; step = 1.35; n = len(TAG); T1 = T0 + round(n*step)
    ln = Comp("Line", d, 1640, 150); q = ln.text(TAG, size=TF, font="Inter SemiBold", color=CREAM, spacing=-.02, start=T0 - 2)
    q["animations"] = {"in": {"duration": T(int(n*step) + 20), "source": {"mod": modsource(TYPE + "type-on", dict(step=step, uneven=0.0, pause=0.0, start=2.0, caret="none"))}}}
    s.group(ln, y=ly, start=T0 - 2, in_f=T0 - 2, track="Set · middle")
    def pen(f):
        k = (f - T0 + 1)/step + .9; i = min(n, max(0, math.floor(k))); return left + 11 + tfont(TAG[:i]) + (tfont(TAG[i:i+1])*(k - i) if 0 <= k < n else 0)
    xc = wx + piece_x("AstraCut", 0, 5, WF) + (adv("Astra", WF) - SP*WF)/2 - 8.5; J = [0.6, 0, 0.15, 1]
    px_ = lambda f: xc + (pen(T0) - xc)*bez([0.5, 0, 0.2, 1], (f - s1 - 13)/(T0 - s1 - 13)) if f < T0 else pen(f) + 8*bez(OUT, (f - T1)/12)
    py = Track((s0 + 2, ty - 420, [0.2, 0.7, 0.1, 1]), (s0 + 18, ty, LIN), (s1 + 4, ty, [0.5, 0, 0.1, 1]), (s1 + 20, ly)); hh_ = Track((s0 + 2, 60, OUT), (s0 + 18, 222, LIN), (s1 - 1, 222, OUT), (s1 + 3, 240, SOFT), (s1 + 5, 222, [0.4, 0, 0.1, 1]), (s1 + 18, 62, LIN), (T1 + 2, 62, [0.5, 0, 0.4, 1]), (T1 + 18, 0))
    y_ = lambda s_: (lambda f: py.at(f) + s_*hh_.at(f)); ph = Comp("Playhead", T1 + 19, 1920, 1500)
    ph.mod(M + "stroke", "Playhead", start=s0 + 2, params=dict(head_b=0.0, ink=AMBER), keys=dict(width=Track((s0 + 2, 7, LIN), (T1 + 8, 7, [0.5, 0, 0.4, 1]), (T1 + 18, 0)), ax=px_, bx=px_, c1x=px_, c2x=px_, ay=y_(-1), c1y=y_(-.33), c2y=y_(.33), by=y_(1), head_a=Track((s0 + 2, 26, LIN), (s1 + 5, 26, [0.4, 0, 0.1, 1]), (s1 + 18, 15, LIN), (T1 + 2, 15, [0.5, 0, 0.4, 1]), (T1 + 18, 0))))
    ph.mod(M + "camera-blur", "Blur of the fall", start=s0 + 2, end=s0 + 18, params=dict(shutter=180.0), keys=dict(speed_y=lambda f: py.at(f + .5) - py.at(f - .5)))
    s.group(ph, start=s0 + 2, in_f=s0 + 2, end=T1 + 19, track="Hand", lift=-2, name="Playhead · end"); s.group(wm, x=wx, y=ty, track="Clip")      # it falls behind the letters: only the gap shows it

def sounds(r):
    """Recorded sounds from one library (Mixkit), in film frames. The whooshes are one series, the interface sounds another, and all that ring are C or G.
    First the moves and the hits: a whoosh peaks where the picture moves fastest and is as loud as the move is big. Then the small things, 5 dB and more below.
    Loudest: the press that sends the wave through the window; nothing sounds in the third of a second before it."""
    S = lambda n, f, db, **k: r.cue(n, f, db, **k); L = LATE
    AIR, WIND, DEEP, LOW, FAST, BIG, BLADE, TAPE = "2605", "2632", "2604", "1489", "168", "1469", "3115", "1088"
    POP, SOFTPOP, BUBBLE, TAP, SWITCH, PICK, START, TICK, KEY, KEY2, HIT, BASS, TONE = "2364", "3005", "2925", "2585", "2582", "2573", "2574", "3124", "2542", "2541", "774", "2299", "2870"
    # 1 the eye opens, the camera steps back, the smile, the dive
    S(SOFTPOP, 13, -24); S(AIR, 25, -26, fout=.3); S(BUBBLE, 56, -29, peak="onset"); S(WIND, 111, -22, fout=.2); S(LOW, 190, -27, fout=.4)
    # 2 the cut
    c = CUT + OFF2; S(BLADE, c - 1, -26); S(SWITCH, c, -23); S(BASS, c, -17, fout=.3); S(BIG, 345, -19, fout=.25)
    # 3 two keys, the card between them, the dive
    S(TICK, 374, -27); S(TICK, 390, -27, speed=1.122); S(FAST, 433, -23, fout=.1); S("2607", 521, -19, fout=.3)
    # 4 one key turns the word; the drag; the wall
    S(PICK, SEL + 2 + L, -28, peak="onset", dur=.3, fout=.12); S(KEY, TYPED + L, -28); S(POP, TYPED + L, -23, dur=.12)
    S(TAP, DRAG + L, -28); S(TAP, DRAG + REL + L, -30, speed=1.19); S(DEEP, 779, -20, dur=1.7, fout=.8); S("1471", 882, -21, fout=.2)
    # 5 the prompt, the answer, the window
    for k, i in enumerate(i for i, ch in enumerate(ASK) if ch not in WS and i % 2 == 0): S(KEY2 if k % 3 else KEY, TYPE5 + round(i*3.2) + L, -33 + (k % 2), speed=(1.0, 1.08, .95, 1.04)[k % 4])
    S(SWITCH, SEND + L, -23); S(START, SEND + 2 + L, -26, peak="onset", dur=1.0, fout=.5); S(WIND, 1047, -25, fout=.2)
    for i in range(5): S(POP, LAND + i*6 + 9 + L, -28 + i*.7, speed=(1, 1.059, 1.122, 1.189, 1.26)[i], dur=.12)
    S(AIR, 1153, -26, fout=.3); S(SOFTPOP, FLY1 - 4 + L, -29); S(TAP, RUN0 - 4 + L, -30); S(FAST, 1265, -26, fout=.1)
    for i, f in enumerate(f for f in range(RUN0 + 1, RUN1 + 1) if under(f) != under(f - 1)): S(TICK, f + L, -28, speed=(1, 1.059, 1.122, 1.189)[i])
    S(TAPE, 1396, -24, speed=1.35, cut=.55, dur=.56, fin=.1, fout=.2, peak=.99)
    S(SWITCH, RIP + L, -22); S(HIT, RIP + 1 + L, -14.5, dur=2.2, fout=1.2); S(DEEP, 1463, -21, cut=.16, dur=1.5, fin=.08, fout=.8)
    # 6 the window leaves, the name closes on the playhead, the line is written
    n = O6 + 69 + L; S("2607", 1578, -20, fout=.3); S(BLADE, 1601, -31); S(SWITCH, n, -25); S(BASS, n, -18, fout=.3); S(TONE, n + 1, -25, dur=1.0, fout=.5)
    S(LOW, 1668, -32, fout=.4); S(START, 1692, -28, peak="onset", dur=1.4, fout=.6)
LANES = ["Ground", "Far paper", "Paper", "Set · back", "Ruler", "Set · middle", "Clip", "Hero", "Prompt", "Slider", "Hand"]
def film():
    r = Comp("AstraCut promo", FILM); S = places(r); fly(S, r.cam); cam, w = r.cam, S["world"]; B0 = O4 + LATE
    for n in LANES: r.track(n, n)
    w.image("Amber", flat("amber", AMBER), w=36000, end=B0, lift=-3300, track="Ground"); g = w.image("Ink", flat("ink", INK), w=36000, start=B0, end=FILM, lift=-3300, track="Ground")
    up = lambda v, n=80: Track((B0, 0, LIN), (B0 + 6, 0, [0.4, 0, 0.3, 1]), (B0 + n, v))
    # the light stands in the world too, far behind the wall: it drifts when the camera moves
    LX = (-650.0, -800.0, Z_NIGHT); sun = lambda i: (lambda f: max(-1, min(2, .5 + cam.see(f, LX)[i]/(1920, 1080)[i])))
    r.mod(LIGHT + "canvas", "Light in the dark", start=B0, above=g, params=dict(base=INK, lift="#2A2A58", far_side="#07070F", smoke=.3, smoke_speed=.02, grain_rate=0.0, drift=0.0), keys=dict(light=up(1.0), fall=up(.55), grain=up(.012), light_x=sun(0), light_y=sun(1), reach=lambda f: .62*max(.9, min(1.5, cam.see(f, LX)[2]/.6))))
    p = w.group(lines("Paper", B0, 3700, 2040, (92, 84), 2.0, "#EDB458"), x=-1840, y=-420, scale=2.5, lift=-4, track="Far paper"); w.keys(p, op=[(0, 1, LIN), (336, 1, SOFT), (396, .6)])      # the finer lines of the curve come between these: the paper stays the same paper
    p = w.group(lines("Paper of the night", FILM - B0 - 6, 4000, 2560, (80, 80), 1.8, "#34346A"), x=700, y=0, scale=2.75, start=B0 + 6, lift=-Z_NIGHT, track="Far paper"); w.keys(p, op=[(B0 + 6, 0, SOFT), (B0 + 60, .5, LIN), (896, .5, SOFT), (930, .12, LIN), (WIN + LATE - 4, .12, SOFT), (WIN + LATE + 34, .75, LIN), (O6 + LATE + 40, .75, SOFT), (O6 + LATE + 130, .4)])
    wake(S); cut(S); move(S); mod(S); ask(S); end(S)
    clip = lambda n: dict(id=next(c for c in r.root_tracks[n]["clips"])["id"])
    camblur(r, 4, 46, name="Camera blur · step back"); camblur(r, 90, 150, name="Camera blur · dive")
    camblur(r, 150, 244, above=clip("Hero"), name="Camera blur · along the clip"); camblur(r, 320, 350, above=clip("Hero"), name="Camera blur · through the cut"); camblur(r, 350, 404, name="Camera blur · to the paper")
    camblur(r, 410, 482, name="Camera blur · with the card"); camblur(r, 504, 552, name="Camera blur · into the card"); camblur(r, 742, 812, name="Camera blur · back from the wall"); camblur(r, 866, 948, name="Camera blur · to the last tile")
    camblur(r, 964, 1000, name="Camera blur · one step back"); camblur(r, 1068, 1196, name="Camera blur · to the window"); camblur(r, 1250, 1298, name="Camera blur · ride"); camblur(r, 1380, 1428, name="Camera blur · close"); camblur(r, 1453, 1498, name="Camera blur · back"); camblur(r, 1558, 1602, name="Camera blur · through the window"); camblur(r, 1603, 1650, name="Camera blur · back from the tile")
    r.markers = []
    sounds(r); return r
if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "promo"; print("film", FILM, "frames")
    p = save(film(), os.path.join(ROOT, "out", name + ".starcut.json")); print("saved", p)
    if "x" in sys.argv: export(p, os.path.join(ROOT, "out", name + ".mp4"))
