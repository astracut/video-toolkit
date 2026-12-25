"""Writes signature-chain.json: a firing curve is drawn, stands up and is the pot; the pot fires; the kiln becomes the mark.
python -X utf8 signature-chain.py [OUT.json]   Lengths, curves and places are named here; every shape and every key of the plan follows from them."""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import plan as P
W, H = 1920, 1080
G, FLOOR, INK = "#AFC8B4", "#8FB39C", "#2B1410"
T = ["#3B1611", "#7C1F14", "#BF3518", "#EE7220", "#FFBE4A"]        # incandescence: cold, 600, 815, 980, 1240 degrees
HOT, PALE, LAMP = "#F78F24", "#FFF1CF", "#E9C489"
HOTT = ["#FFD27A", "#FFDD95", "#FFE6AC", "#FFECBF", PALE]            # the same bands, white-hot
GLOW = ["#B93218", "#DD5A1C", "#F0801F", "#FBA535", "#FFD27A"]   # on the way there it runs through red and orange, not through grey
U = [(0, .34), (.05, .335), (.12, .355), (.20, .45), (.28, .60), (.36, .775), (.44, .915), (.51, .98), (.58, 1.0), (.66, .965), (.73, .845), (.79, .665), (.85, .49), (.90, .41), (.95, .415), (1.0, .50)]
TH = [.34, .50, .67, .84, 1.01]
UP = .58


def spline(pts):
    """a smooth curve through the points (Catmull-Rom)."""
    def q(u):
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            if u <= b[0] + 1e-12:
                p0, p3 = pts[max(i - 1, 0)], pts[min(i + 2, len(pts) - 1)]; h = b[0] - a[0]; q_ = (u - a[0]) / h
                m0, m1 = (b[1] - p0[1]) / (b[0] - p0[0]) * h, (p3[1] - a[1]) / (p3[0] - a[0]) * h
                return ((2 * q_**3 - 3 * q_**2 + 1) * a[1] + (q_**3 - 2 * q_**2 + q_) * m0 + (-2 * q_**3 + 3 * q_**2) * b[1] + (q_**3 - q_**2) * m1)
        return pts[-1][1]
    return q


r = spline(U)                                                      # height of the curve = half width of the pot


def fr(n): return f"{n:g}f"


def fit(L):
    """a shape is drawn into a canvas of at most 2048 px: ask for the sharpness that fits."""
    q = L["shape"]; P_ = q.get("points"); w, h = (max(p[k] for p in P_) - min(p[k] for p in P_) for k in (0, 1)) if P_ else (q["w"], q["h"])
    big = max(w, h) + 2 * q.get("width", 0) + 6
    if big * q.get("res", 2) > 2040: q["res"] = int(2040 / big * 100) / 100
    return L


def shown(f, ub, pad, res, u):
    """which share of the picture of a curve 0..ub is left of u (its canvas has a margin and an even width)."""
    x0, x1 = f(0, 0)[0], f(ub, 0)[0]; w = math.ceil((x1 - x0 + 2 * pad) * res / 2) * 2 / res
    return round(((f(u, 0)[0] - (x0 + x1) / 2) + w / 2) / w, 5)


def area(tag, f, ub, wd, wipe=None, cols=T, res=2, **kw):
    """the area under the curve 0..ub in one shape with hard colour bands, and the curve itself. f(u, r) -> px.
    wipe = (u at the start, [(frame, length, u at the end, curve), ...]): drawn from left to right in steps."""
    n = max(int(ub * 48), 4); us = [ub * k / n for k in range(n + 1)]
    pts = [f(0, 0)] + [f(u, r(u)) for u in us] + [f(ub, 0)]
    a, b = f(0, 0), f(0, 1); d = 0 if abs(a[0] - b[0]) > abs(a[1] - b[1]) else 1
    at = [f(0, v)[d] for v in TH[:4]]; c = list(cols)
    if at[0] > at[-1]: at, c = at[::-1], c[::-1]
    A_ = dict({"id": tag, "shape": {"type": "path", "closed": True, "width": 0, "res": res, "bands": {"dir": "xy"[d], "at": [round(q, 2) for q in at], "fill": c}, "points": [[round(x, 1), round(y, 1)] for x, y in pts]}}, **kw)
    L_ = line(tag + "-line", f, 0, ub, wd, res=res, **kw)
    for L, pad in ((A_, 2), (L_, wd + 2)) if wipe else ():
        fit(L); q = L["shape"]["res"]
        L["reveal"] = {"dir": "left", "feather": 0, "from": shown(f, ub, pad, q, wipe[0]), "steps": [{"t": fr(t), "dur": fr(n_), "to": shown(f, ub, pad, q, u), "ease": e} for t, n_, u, e in wipe[1]]}
        t, n_ = wipe[1][-1][:2]; L["reveal"]["steps"].append({"t": fr(t + n_), "dur": "2f", "to": 1, "ease": "linear"})      # the round end of the line, under the point
    return [A_], [L_]


def line(i, f, u0, u1, w, **kw):
    pts = [f(u, r(u)) for u in [u0 + (u1 - u0) * k / max(int((u1 - u0) * 48), 4) for k in range(max(int((u1 - u0) * 48), 4) + 1)]]
    L = {"id": i, "shape": {"type": "path", "width": w, "stroke": INK, "cap": "round", "join": "round", "res": kw.pop("res", 2), "points": [[round(x, 1), round(y, 1)] for x, y in pts]}}
    return dict(L, **kw)


def full(i, x, y, h, w, prof, fill, **kw):
    """a whole pot: foot at (x, y), h high, 2 w wide."""
    side = [(prof(k / 28), k / 28) for k in range(29)]
    pts = [[round(x - w * a, 1), round(y - h * u, 1)] for a, u in side] + [[round(x + w * a, 1), round(y - h * u, 1)] for a, u in reversed(side)]
    return dict({"id": i, "shape": {"type": "path", "closed": True, "width": 0, "fill": fill, "points": pts}}, **kw)


E_CLIMB, E_TRUCK, OUTC = [.55, 0, .12, 1], [.45, 0, .15, 1], [.6, 0, .9, .7]

# ---------------------------------------------------------------- clock
A, B, C, D = 204, 342, 146, 156
t0B, t0C, t0D, END = A, A + B, A + B + C, A + B + C + D
S = 2.6                                                       # shot 1 is drawn 2.6 x larger, so its close view is sharp
# B world: the chart is 1600 x HT around x = 0, its axis at y = AX
AX, HT, MID = 296, 520, 36                                    # MID: the middle of the chart, where its rig turns
fB = lambda u, v: (-800 + 1600 * u, AX - HT * v)
fA = lambda u, v: tuple(S * c for c in fB(u, v))
# pot world: axis x = 0, foot y = 400, lip y = -400, half width PW
PW = HT / 2
fL = lambda u, v: (-PW * v, 400 - 800 * u)
fR = lambda u, v: (PW * v, 400 - 800 * u)

ROT, SW, HOP, FIRE = (84, 150), (116, 170), (226, 256), 256  # shot 2: stands up, swings round, the point drops in, it fires

# ---------------------------------------------------------------- the drawing hand: u(t) in shot 1 and 2
def seg(t, a, b, c): return 0.0 if t <= a else 1.0 if t >= b else P.bezier_y(c, (t - a) / (b - a))
W1, W2, U0, U1 = (14, 84), (106, 172), .105, .315
def uA(t): return U0 + (U1 - U0) * seg(t, *W1, E_TRUCK) + (UP - U1) * seg(t, *W2, E_CLIMB)


def path_keys(u, f, a, b, step=3):
    out, t = [], a
    while t < b:
        n = min(step, b - t); x, y = f(u(t + n), r(u(t + n)))
        out.append({"t": fr(t), "dur": fr(n), "to": {"x": round(x, 2), "y": round(y, 2)}, "ease": "linear"}); t += n
    return out


# ---------------------------------------------------------------- camera, one path in B units: (frame, scale, x, y) + curve to the next
def cam(scale, x, y, k=1.0, **kw): return dict({"zoom": 1, "x": round(x * k / 960, 6), "y": round(y * k / 540, 6), "z": round(1 - k / scale, 6)}, **kw)


def split(c, u):
    a, b = P.split_curve(c, u); return [round(v, 4) for v in a], [round(v, 4) for v in b]


F3 = (1.95, 246, -185)                                          # scale, centre x, y in B units
M1, E_M1 = (A - 28, A + 48), [.45, 0, .2, 1]
c1, c2 = split(E_M1, 28 / 76)
g = seg(A, *M1, E_M1)
def blend(p, q, k):                                             # poses are linear in (1/s, x, y)
    return (1 / (1 / p[0] + (1 / q[0] - 1 / p[0]) * k), p[1] + (q[1] - p[1]) * k, p[2] + (q[2] - p[2]) * k)
HOME = (1, 0, 0)
mid = blend(F3, HOME, g)
a_ = lambda s, x, y: (s * S, x / S, y / S)                      # a pose of shot 1 in its own px -> B units
P1, P2 = a_(1.35, -1362, 140), a_(1, -700, -8)
WIDE, HOT_IN = (.40, -978, -60), (1.5, 0, -70)
at = lambda f, pose, k=1.0, **kw: dict({"t": fr(f)}, **cam(pose[0] , pose[1], pose[2], k, **kw))
camera = [
    at(0, P1, S, cut=True), at(W1[0], P1, S, ease=E_TRUCK), at(W1[1], P2, S), at(W2[0], P2, S, ease=E_CLIMB), at(W2[1], F3, S), at(M1[0], F3, S, ease=c1), at(A, mid, S),
    at(A, mid, cut=True, ease=c2), at(M1[1], HOME), at(t0B + FIRE - 2, HOME, ease=[.5, 0, .2, 1]), at(t0B + FIRE + 56, HOT_IN),
    at(t0C, HOT_IN, ease=[.6, 0, .1, 1]), at(t0C + 66, WIDE), at(t0D, WIDE),
    at(t0D, HOME, cut=True)]

# the ground stands in the world and has lines: only so does the eye see that the camera goes, and not the graph
RULE, STEP = "#9FBBA6", 160                                     # chart paper under the curve, the tiled wall behind the kiln
def paper(cx, cy, nx, ny, step=STEP, res=1.0):
    """chart paper round (cx, cy): 2 nx times 2 ny squares; it never moves"""
    return {"id": "ground", "bg": True, "scale": 1, "pos": [round(cx, 2), round(cy, 2)], "role": "ambient",
            "ui": {"type": "bg", "base": G, "w": 2 * nx * step, "h": 2 * ny * step, "scale": res, "grid": {"shape": "lines", "step": step, "line": 3 * step / STEP, "color": RULE, "fade": False}}}
shots = []
# ================================================================ 1 draw
tx, ty, ts = -1545, 392, 126
words = "Draw the firing.".split()
adv = [P.text_adv({"font": "Inter SemiBold", "spacing": -.6, "size": ts}, " ".join(words[:k + 1])) for k in range(3)]
def when(x):                                                    # first frame the dot is past x
    return next(t for t in range(0, 400) if fA(uA(t), 0)[0] >= x)
hit = [when(tx + a + 10) + 2 for a in adv]                      # each word comes when the point is past it
steps = [hit[1] - hit[0], hit[2] - hit[1]]
d0 = fA(U0, r(U0))
temp = lambda u: 20 + (r(u) - U[0][1]) / (1 - U[0][1]) * 1220
def tip_keys():
    out, t = [], W1[0]
    while t < W2[1]:
        if W1[1] <= t < W2[0]: t = W2[0]
        n = min(3, (W1[1] if t < W1[1] else W2[1]) - t); x, y = fA(uA(t + n), r(uA(t + n)))
        out.append({"t": fr(t), "dur": fr(n), "to": {"dx": round(x - d0[0], 2), "dy": round(y - d0[1], 2)}, "ease": "linear"}); t += n
    return out
def count_keys():
    ts_ = [0] + list(range(W1[0], W1[1] + 1, 5)) + [W2[0]] + list(range(W2[0] + 6, W2[1] + 1, 5)) + [W2[1]]
    return [[fr(t), round(temp(uA(t)) / 10) * 10 if t < W2[1] else 1240] for t in sorted(set(ts_))]
lay = [paper(0, -240, 16, 9)]
for part in area("curve", fA, UP, 31, (U0, [(W1[0], W1[1] - W1[0], U1, E_TRUCK), (W2[0], W2[1] - W2[0], UP, E_CLIMB)]), res=1, role="support", group="curve"): lay += part
lay += [{"id": "say", "kind": "text", "text": "Draw the firing.", "font": "Inter SemiBold", "size": ts, "color": PALE, "spacing": -.6, "origin": "left", "pos": [tx, ty], "role": "message", "read": True, "z": .002,
         "in": {"t": fr(hit[0]), "from": {"dy": 46}}, "split": "words", "group": "say", "until": fr(W2[0] + 28), "step": [fr(q) for q in steps]},
        {"id": "degrees", "kind": "text", "text": "1,240°", "font": "Inter SemiBold", "size": 340, "color": INK, "spacing": -.8, "origin": "left", "pos": [round(d0[0] + 72, 1), round(d0[1] - 192, 1)], "rig": "tip", "role": "support", "bleed": True, "mech": True, "group": "curve",
         "anim": {"combo": {"mod": "studio.astracut.type/count", "params": {"source": "values", "length": 1, "curve": "linear", "suffix": "°", "format": "comma", "tabular": False, "from": 20}, "keys": {"to": count_keys()}}}},
        {"id": "dot", "rig": "tip", "mech": True, "group": "curve", "motif": True, "role": "message", "pos": [round(d0[0], 1), round(d0[1], 1)], "z": .004, "shape": {"type": "rect", "w": 112, "h": 112, "r": 56, "fill": PALE, "stroke": INK, "width": 31}}]
shots.append({"id": "draw", "start": 0, "dur": fr(A), "label": "Draw", "message": "Draw the firing.", "motif": True,
              "intent": "a hand point drags the firing curve up; the number rides on the point; the area behind it takes the colour of its heat",
              "rigs": {"tip": {"label": "tip", "pos": [round(d0[0], 1), round(d0[1], 1)], "keys": tip_keys()}}, "layers": lay,
              "sfx": [{"t": fr(W1[0] + 22), "name": "airy", "vol": .2}, {"t": fr(W2[0] + 30), "name": "whoosh", "vol": .22}]})

# ================================================================ 2 pot
back = lambda u, v: (-800 + 1600 * u, AX + HT * v)
def heat(L):
    """the same bands heat up through red and orange to white, 24 f after the point falls in."""
    for q in L:
        up = q["shape"]["bands"]["fill"][0] != T[0]
        glow, white = (GLOW[::-1], HOTT[::-1]) if up else (GLOW, HOTT)
        q["paint"] = [{"t": fr(FIRE), "dur": "9f", "fill": glow}, {"t": fr(FIRE + 9), "dur": "15f", "fill": white}]
    return L
FALL = [.45, 0, .2, 1]
def uB(t): return UP + (1 - UP) * seg(t, 0, 54, FALL)
g_area, g_line = area("graph", fB, 1, 12, (UP, [(0, 54, 1, FALL)]), rig="pot", role="message", group="pot")
hb, hl = area("half", back, 1, 12, rig="half", role="message", group="pot", **{"from": fr(SW[0] + 8)})
lip = fL(1, r(1))
waves = [full(f"heat{k}", 0, 400, 800, PW, r, c, z=-.03 + .005 * k, role="support", group="fire", **{"from": fr(FIRE + d - 1), "keys": [{"t": fr(FIRE + d), "dur": fr(n), "to": {"scale": 5.6}, "ease": OUTC}]})
         for k, (c, d, n) in enumerate(((T[1], 0, 34), (T[2], 8, 34), (T[3], 16, 34), (HOT, 25, 34)))]
lay = [paper(0, 0, 18, 11, STEP / S)] + waves + [
    {"id": "degrees", "kind": "text", "text": "1,240°", "font": "Inter SemiBold", "size": round(340 / S, 2), "color": INK, "spacing": -.8, "origin": "left", "z": -.002, "pos": [round((fA(UP, 1)[0] + 72) / S, 2), round((fA(UP, 1)[1] - 192) / S, 2)], "role": "support",
     "until": "94f", "in": {"p": "none"}, "out": {"p": "fade", "t": "78f", "dur": "16f"}}]
lay += heat(g_area) + g_line
lay += [{"id": "dot", "rig": "pot", "group": "pot", "motif": True, "role": "message", "mech": True, "pos": [round(v, 2) for v in fB(UP, 1)], "until": fr(HOP[0]), "shape": {"type": "rect", "w": 43, "h": 43, "r": 21.5, "fill": PALE, "stroke": INK, "width": 12}, "keys": path_keys(uB, fB, 0, 54)}]
lay += heat(hb) + hl + [
        {"id": "spark", "mech": True, "motif": True, "role": "message", "z": -.004, "from": fr(HOP[0]), "until": fr(HOP[1] + 2), "pos": [round(lip[0], 1), round(lip[1], 1)], "shape": {"type": "rect", "w": 21.5, "h": 21.5, "r": 10.75, "fill": PALE, "stroke": INK, "width": 6, "res": 6},
         "keys": [{"t": fr(HOP[0]), "dur": "14f", "to": {"dx": 92, "dy": -66, "scale": 2.4}, "ease": "enter-long"}, {"t": fr(HOP[0] + 14), "dur": "16f", "to": {"dx": 58, "dy": 200, "scale": 2.4}, "ease": OUTC}]}]
shots.append({"id": "pot", "start": fr(t0B), "dur": fr(B), "label": "Pot", "message": "The curve is the pot.", "motif": True, "long": "the proof: the curve stands up, turns round its axis, is a pot and is fired",
              "join": {"carry": "leader", "from": "dot", "to": "dot", "object": "the point on the curve"},
              "intent": "the camera leaves; the point runs down the cooling side; the curve stands up, swings round its axis and is a pot; the point drops in and the kiln fires",
              "rigs": {"pot": {"label": "pot", "bleed": True, "pos": [0, MID], "keys": [{"t": fr(ROT[0]), "dur": fr(ROT[1] - ROT[0]), "to": {"dx": -(AX - MID) / 2, "dy": -MID, "zoom": .5, "rot": -90}, "ease": "move-long"}]},
                       "half": {"label": "half", "parent": "pot", "pos": [0, AX], "keys": [{"t": fr(SW[0]), "dur": fr(SW[1] - SW[0]), "from": {"pitch": -180}, "to": {"pitch": 0}, "ease": "move"}]}},
              "layers": lay,
              "mods": [{"mod": "studio.astracut.material/warp", "label": "Heat", "start": fr(FIRE + 6), "until": fr(B), "params": {"push": 11, "size": 330, "fine": .3, "stretch": 1.4, "angle": 90, "speed": 1.6}, "keys": {"amount": [[fr(FIRE + 6), 0], [fr(FIRE + 40), 1], [fr(B), .5]]}}],
              "sfx": [{"t": fr(ROT[0] + 30), "name": "whoosh", "vol": .25}, {"t": fr(SW[1] - 8), "name": "gui", "vol": .2}, {"t": fr(FIRE), "name": "dull", "vol": .2}, {"t": fr(FIRE + 40), "name": "whoosh_v", "vol": .45}]})

# ================================================================ 3 kiln and 4 mark: one drawing, two scales
BOTTLE = spline([(0, .62), (.08, .66), (.3, .95), (.45, 1), (.6, .8), (.72, .42), (.82, .27), (.93, .28), (1, .36)])
JAR = spline([(0, .55), (.1, .62), (.4, .96), (.65, 1), (.85, .86), (.93, .74), (1, .8)])
BOWL = spline([(0, .34), (.07, .36), (.16, .52), (.45, .84), (.75, .96), (1, 1)])
CUP = spline([(0, .6), (.1, .72), (.35, .9), (.7, .92), (1, 1)])
BELL = spline([(0, .8), (.2, 1), (.45, .9), (.7, .6), (.88, .56), (1, .74)])
def arch(i, w, top, bot, fill, m, **kw):
    n = 36; pts = [(-w, bot)] + [(-w * math.cos(math.pi * k / n), top + w - w * math.sin(math.pi * k / n)) for k in range(n + 1)] + [(w, bot)]
    return dict({"id": i, "shape": {"type": "path", "closed": True, "width": 0, "fill": fill, "points": [[round(v, 1) for v in m(*q)] for q in pts]}}, **kw)
KW, KT, KB, WALL = 1100, -1180, 900, 80                          # the kiln inside: half width, top, bottom; its wall
def striped(i, x, y, h, w, prof, m, k, **kw):
    cx, cy = m(x, y); L = full(i, cx, cy, h * k, w * k, prof, T[0], **kw)
    q = w * k
    L["shape"].update(bands={"dir": "x", "at": [round(-q * .74 + cx, 1), round(-q * .45 + cx, 1), round(q * .45 + cx, 1), round(q * .74 + cx, 1)], "fill": [T[2], T[1], T[0], T[1], T[2]]})
    return [L]
def kiln(m, k, rig, who, extra):
    """m maps world px, k scales sizes."""
    pt = lambda f: (lambda u, v: m(*f(u, v)))
    small = dict(extra, rig=rig)
    cold = [("bottle", -865, 400, 690, 190, BOTTLE), ("jar", 865, 400, 450, 205, JAR), ("bowl", -770, KB, 250, 255, BOWL), ("cup", -265, KB, 330, 165, CUP), ("bell", 255, KB, 400, 205, BELL), ("crock", 775, KB, 300, 215, JAR)]
    x0, y0 = m(0, 414)
    halves = [area(tag, pt(f), 1, 6 * k if k > .9 else 3, cols=HOTT, rig="pot", role=who) for f, tag in ((fL, "left"), (fR, "right"))]
    ax, foot = m(0, 400); core = {"id": "core", "rig": "pot", "role": who, "pos": [round(ax, 1), round(foot - 400 * k, 1)], "shape": {"type": "rect", "w": round(40 * k, 1), "h": round(800 * k, 1), "r": 0, "fill": HOTT[0]}}   # over the joint of the halves
    pot = halves[0][0] + halves[1][0] + [core] + halves[0][1] + halves[1][1]
    return ([arch("wall", KW + WALL, KT - WALL, KB + WALL, INK, m, rig=rig, role=who), arch("glow", KW, KT, KB, HOT, m, rig=rig, role=who)]
            + [dict({"id": "shelf", "pos": [round(x0, 1), round(y0, 1)], "shape": {"type": "rect", "w": round(2 * KW * k, 1), "h": round(28 * k, 1), "r": 0, "fill": T[1], "res": 1}}, **small)]
            + [q for c_ in cold for q in striped(*c_, m, k, **small)] + pot)
def ground(m, k, spill=None, **kw):
    y0 = KB + WALL; x, y = m(-1000, y0 + 500); a = [m(-KW - WALL, y0), m(KW + WALL, y0), m(1700, y0 + 520), m(-2700, y0 + 520)]
    return [dict({"id": "floor", "role": "ambient", "pos": [round(x, 1), round(y, 1)], "shape": {"type": "rect", "w": 5600 * k, "h": 1000 * k, "r": 0, "fill": FLOOR, "res": 1}}, **kw),
            dict({"id": "spill", "role": "support", "shape": {"type": "path", "closed": True, "width": 0, "fill": LAMP, "res": 1, "points": [[round(v, 1) for v in q] for q in a]}}, **dict(kw, **(spill or {})))]
one = lambda x, y: (x, y)
k = WIDE[0]; scr = lambda x, y: ((x - WIDE[1]) * k, (y - WIDE[2]) * k)
LX, LY, ls = -3128, -455, 375                                   # three lines, 150 px high on the screen
def lines(m, z, **kw):
    return [dict({"id": i, "kind": "text", "text": t, "font": "Inter SemiBold", "size": round(ls * z, 2), "color": INK, "spacing": -.6, "origin": "left", "split": False, "pos": [round(v, 1) for v in m(*p)], "role": "message"}, **kw) for i, t, p in ((f"line{n}", t, (LX, LY + 1.05 * ls * n)) for n, t in enumerate(("Every pot", "keeps", "its curve.")))]
shots.append({"id": "kiln", "start": fr(t0C), "dur": fr(C), "label": "Kiln", "message": "Every pot keeps its curve.", "motif": True,
              "join": {"carry": "container", "from": "heat3", "object": "the heat: it fills the frame and is the inside of the kiln"},
              "intent": "the heat was the inside of a kiln: the camera leaves through the door; more pots, each with its own curve",
              "rigs": {"pot": {"label": "pot", "pos": [0, 0]}}, "layers": [paper(-978, -60, 16, 9)] + ground(one, 1) + kiln(one, 1, "none", "message", {"role": "support"}) + lines(one, 1),
              "mods": [{"mod": "studio.astracut.material/warp", "label": "Heat, dying", "start": 0, "until": "40f", "params": {"push": 11, "size": 330, "fine": .3, "stretch": 1.4, "angle": 90, "speed": 1.6}, "keys": {"amount": [[0, .5], ["36f", 0]]}}],
              "sfx": [{"t": "26f", "name": "airy", "vol": .3}]})
mk = scr(0, (KT + KB) / 2); potc = scr(0, 0)
gone = {"until": "14f", "out": {"p": "fade", "t": 0, "dur": "12f"}, "in": {"p": "none"}}
Z = .335
shots.append({"id": "end", "start": fr(t0D), "dur": fr(D), "label": "Name", "message": "Saggar: firing curves for studio kilns.", "motif": True, "kind": "endcard",
              "join": {"carry": "shape", "from": "wall", "to": "wall", "object": "the kiln"},
              "intent": "the kiln closes round the pot and is the mark; the name comes out from behind it; rest",
              "rigs": {"mark": {"label": "mark", "motif": True, "pos": [round(v, 1) for v in mk], "keys": [{"t": "2f", "dur": "52f", "to": {"dx": round(-335 - mk[0], 1), "dy": round(-50 - mk[1], 1), "zoom": Z}, "ease": "move-long"}]},
                       "pot": {"label": "pot", "parent": "mark", "pos": [round(v, 1) for v in potc], "keys": [{"t": "2f", "dur": "52f", "to": {"dy": 56, "zoom": 1.8}, "ease": "move-long"}]}},
              "layers": [paper(0, 0, 16, 9, STEP * k, 1 / k)] + ground(scr, k, spill=gone, keys=[{"t": "2f", "dur": "44f", "to": {"dy": 170}, "ease": "move-long"}], until="46f") + lines(scr, k, **dict(gone, role="support"))
              + [{"id": "name", "kind": "text", "text": "Saggar", "font": "Inter SemiBold", "size": 230, "color": INK, "spacing": -.8, "origin": "left", "pos": [-128, -44], "role": "message", "endcard": True, "split": False, "z": -.01, "in": {"p": "rise", "t": "30f", "dur": "30f", "from": {"dx": -70, "dy": 0}}},
                 {"id": "what", "kind": "text", "text": "Firing curves for studio kilns.", "font": "Inter Medium", "size": 66, "color": INK, "spacing": -.3, "pos": [0, 176], "role": "support", "endcard": True, "in": {"p": "rise", "t": "34f", "dur": "26f", "from": {"dy": 22}}}]
              + kiln(scr, k, "mark", "message", gone | {"role": "support"}),
              "sfx": [{"t": "50f", "name": "pluck", "vol": .3}]})
for s_ in shots:
    for L in s_["layers"]:
        if "shape" in L: fit(L)
    s_.setdefault("camera", [])

plan = {"project": "build/signature-chain.starcut.json", "assets": "build/assets", "export": "build/signature-chain.mp4", "canvas": [W, H, 60], "motion_version": 5, "world": "one",
        "motif": {"shape": "curve", "source": "the firing curve a potter programs into the kiln", "jobs": ["the graph", "the outline of the pot", "the shape of the heat", "the pot in the mark"], "becomes_logo": True},
        "director": {"idea": "The firing curve is the pot.", "tone": ["warm", "exact", "bold"], "tone_not": "cosy craft-fair", "signature": "a temperature graph stands up, swings round its axis and is a vase",
                     "energy_profile": "signature", "cut": ["app screens", "pricing", "a list of features"], "proof": "pot",
                     "treatments": ["CHOSEN The firing curve is the pot: the graph stands up and turns into the vase it fires. World: celadon ground, colours of glowing clay. Join: the point on the curve leads, the heat becomes the kiln.",
                                    "One night in ten seconds: the kiln window is the only light in a dark studio. World: black, one orange hole. Join: the window is the moon, then the dot of the name.",
                                    "The glaze wall: 200 test tiles, one per firing, change colour as one slider moves. World: a tiled wall. Join: a tile fills the frame."],
                     "palette": "ground celadon #AFC8B4, ink iron glaze #2B1410, heat #7C1F14 #BF3518 #EE7220 #FFBE4A #FFF1CF in the order of the incandescence table (dark red 600, cherry 815, orange 980, yellow 1240 degrees C)",
                     "refs": ["https://en.wikipedia.org/wiki/Red_heat", "https://en.wikipedia.org/wiki/Tenmoku"],
                     "camera": "one path: beside the point, up the ramp, out to the whole graph, in with the fire, out through the kiln door; then it stands"},
        "lens": {"layer_camera": True, "focal_mm": 50, "shutter": 180}, "camera": camera, "shots": shots}
for s_ in plan["shots"]:
    if not s_["camera"]: s_.pop("camera")
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "signature-chain.json")
def dump(o, ind=0):
    """compact JSON: short things on one line."""
    t = json.dumps(o, ensure_ascii=False)
    if len(t) <= 400 - ind or not isinstance(o, (dict, list)) or not o: return t
    pad = " " * (ind + 1)
    if isinstance(o, dict): return "{" + ",".join(f"\n{pad}{json.dumps(a)}: {dump(b, ind + 1)}" for a, b in o.items()) + "}"
    if all(isinstance(x, (list, int, float)) for x in o): return t
    return "[" + ",".join(f"\n{pad}{dump(b, ind + 1)}" for b in o) + "]"
open(out, "w", encoding="utf8", newline="\n").write(dump(plan) + "\n")
print(out, f"{END}f")
