"""modlib.py: AstraCut mods in a plan (plan.py hooks; ../references/plan-format.md "mods").

A name with "/" is "mod.id/feature"; a text "anim" name without "/" stays a Default Mod feature (plan.py mod_source).
The manifests come from the folder the editor reads: STARCUT_MODS_DIR, else STARCUT_CONFIG_DIR/Mods, else
%APPDATA%/AstraCut/Mods; the plan field "mods_dir" adds one more folder (use_dir() links both into one for our own runs).

AstraCut skips a mod it does not have without a message, clamps values and ignores unknown parameter names, so every
name, parameter, range and kind is checked here and reported as "FAIL mods: ...". `plan.py run` stops on those.

Where a mod can sit (all proven by export):
  plan / shot "mods"     /effects blocks: the whole frame, "above": a layer, "under": true = behind the shot
  rig "mods"             /effects of the group's own timeline: moves with the card in 3D, light may leave the card
  layer / rig "vfx"      clip vfx stack (in | hold | out): frame coordinates, cut to the layer's own alpha unless the
                         feature has the tag astracut:output-alpha
  text "anim"            {"in" | "out" | "combo": {"mod": "mod.id/feature", "params", "keys", "dur"}}
  shot "join"            mod transition from the shot before (only when each side of the cut is one clip)
Keys: AstraCut eases between effect keys with smoothstep and between text animation keys linearly. On a 2-frame grid
both give the mean of the neighbours on the frame between (smoothstep(0.5) = 0.5), so every other curve is baked there.
"""
import copy
import difflib
import json
import math
import os
import re
import shutil
import sys
import zipfile

import numpy as np

import ui

P = None          # plan module (bind)
DEFAULT_MOD = "com.astracut.default"
SHIPPED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "mods").replace("\\", "/")
ALPHA_TAG = "astracut:output-alpha"
ITEM = ("mod", "start", "dur", "until", "params", "keys", "bind", "follow", "strength", "label")
AMOUNT = ("gain", "opacity", "amount", "alpha", "intensity", "level", "mix")     # usual names of a mod's own fade parameter
FRAME_ITEM = ITEM + ("under", "above", "after_look")
VFX_ITEM = ITEM + ("phase",)
ANIM_ITEM = ("mod", "params", "keys", "dur", "label", "blur", "bind", "follow")
JOIN_ITEM = ("mod", "dur", "params", "label")
FOLLOW = ("center_x", "center_y", "width", "height")
TILT_PX, TILT_SHARE = 4.0, 0.015     # corner error of the followed box above which the target counts as tilted


def bind(plan_module):
    global P
    P = plan_module


# ---------------------------------------------------------------- installed mods
def editor_dir():
    """The mods folder the editor reads (astracut-host mods_folder())."""
    e = os.environ
    if e.get("STARCUT_MODS_DIR"):
        return e["STARCUT_MODS_DIR"]
    if e.get("STARCUT_CONFIG_DIR"):
        return os.path.join(e["STARCUT_CONFIG_DIR"], "Mods")
    if e.get("APPDATA"):
        new, old = (os.path.join(e["APPDATA"], n) for n in ("AstraCut", "Starcut"))
        return os.path.join(old if not os.path.exists(new) and os.path.exists(old) else new, "Mods")
    base = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "AstraCut")
    return os.path.join(base if sys.platform == "darwin" else
                        os.path.join(e.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "astracut"), "Mods")


def _toml(text):
    try:
        import tomllib
    except ImportError:
        try:
            import tomli as tomllib
        except ImportError:
            raise ValueError("manifest.toml needs Python 3.11+ (tomllib)")
    return tomllib.loads(text)


def _manifest(path):
    """Manifest dict of a package folder or .acmod / .starcutmod archive; None when it is not a package."""
    if os.path.isdir(path):
        for n, read in (("manifest.toml", _toml), ("manifest.json", json.loads)):
            q = os.path.join(path, n)
            if os.path.isfile(q):
                with open(q, encoding="utf-8-sig") as f:
                    return read(f.read())
        return None
    with zipfile.ZipFile(path) as z:
        for n, read in (("manifest.toml", _toml), ("manifest.json", json.loads)):
            if n in z.namelist():
                return read(z.read(n).decode("utf-8-sig"))
    return None


class Mod:
    def __init__(self, man, path, folder):
        self.id, self.name, self.version = str(man.get("id", "")), str(man.get("name", "")), str(man.get("version", ""))
        self.path, self.folder, self.enabled = path, folder, True
        self.features = {f["id"]: Feature(self, f) for f in man.get("features") or [] if f.get("id")}


class Feature:
    def __init__(self, mod, f):
        self.mod, self.id, self.kind, self.name = mod, f["id"], f.get("kind", ""), str(f.get("name") or f["id"])
        self.params = {p["id"]: p for p in f.get("params") or [] if p.get("id")}
        self.tags = list(f.get("tags") or [])
        self.history = bool((f.get("temporal") or {}).get("frames_before") or (f.get("temporal") or {}).get("sequential"))
        self.phases = list((f.get("text") or f.get("animation") or {}).get("phases") or []) or ["in", "out", "combo"]
        self.dur = f.get("default_duration")
        self.key = f"{mod.id}/{f['id']}"

    def source(self, params, label=None, key="Mod"):
        return {key: {"mod": self.mod.id, "feature": self.id, "name": label or self.name, "mod_name": self.mod.name,
                      "version": self.mod.version, "package_hash": "", "params": params}}


class Store:
    """The mods of one or more folders; the first folder wins when an id is in both."""

    def __init__(self, folders):
        self.folders = [os.path.abspath(d) for d in folders]
        self.mods, self.problems = {}, []
        for d in self.folders:
            self._scan(d)

    def _scan(self, folder):
        off = set()
        try:
            with open(os.path.join(folder, ".state.json"), encoding="utf-8-sig") as f:
                off = set(json.load(f).get("disabled") or [])
        except (OSError, ValueError, AttributeError):
            pass
        for e in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            path = os.path.join(folder, e)
            ext = os.path.splitext(e)[1].lower()
            if e.startswith(".") or not (os.path.isdir(path) or ext in (".acmod", ".starcutmod", ".modlink")):
                continue
            try:
                if ext == ".modlink" and os.path.isfile(path):
                    with open(path, encoding="utf-8-sig") as f:
                        path = f.read().strip()
                man = _manifest(path)
                if man is None:
                    continue
                m = Mod(man, path, folder)
                m.enabled = m.id not in off
                self.mods.setdefault(m.id, m)
            except Exception as ex:      # one broken package must not hide the others
                self.problems.append(f"{e}: {type(ex).__name__}: {ex}")

    def where(self):
        return " + ".join(self.folders)


def mods_dirs(plan=None):
    out = [editor_dir()]
    extra = plan.p.get("mods_dir") if plan is not None else None
    if extra:
        out.append(os.path.join(os.path.dirname(plan.path), extra))
    return out


def store(plan):
    if getattr(plan, "_mod_store", None) is None:
        plan._mod_store = Store(mods_dirs(plan))
        for d in plan._mod_store.folders[1:]:
            if not os.path.isdir(d):
                fail(plan, f"\"mods_dir\" {d} does not exist")
    return plan._mod_store


def use_dir(plan):
    """Our own AstraCut processes (headless run, export, --launch-gui) read one folder. With "mods_dir" that is
    <assets>/_mods: links to every enabled mod of both folders. The person's own mods folder is never changed."""
    if not plan.p.get("mods_dir"):
        return
    st = store(plan)
    d = os.path.join(plan.assets, "_mods")
    if any(os.path.normcase(os.path.realpath(d)) == os.path.normcase(os.path.realpath(q)) for q in st.folders):
        raise SystemExit(f"\"mods_dir\" is {d}, the folder plan.py writes itself; keep your mods in another folder")
    os.makedirs(d, exist_ok=True)
    mark = os.path.join(d, ".plan-mods.json")         # {name plan.py wrote: mod id}; only these are ever removed
    try:
        with open(mark, encoding="utf-8") as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}
    new = {}
    for m in st.mods.values():
        if m.enabled:
            new[m.id + (".modlink" if os.path.isdir(m.path) else os.path.splitext(m.path)[1])] = m
    for n, mid in old.items():
        if n not in new:
            if os.path.isfile(os.path.join(d, n)):
                os.remove(os.path.join(d, n))
            q = os.path.join(d, mid)                  # AstraCut unpacks an .acmod into a folder named by the id
            if n.endswith(".acmod") and re.fullmatch(r"[\w.-]*\w", mid) and os.path.isdir(q) and not os.path.islink(q):
                shutil.rmtree(q)
    for n, m in new.items():
        if n.endswith(".modlink"):
            with open(os.path.join(d, n), "w", encoding="utf-8") as f:
                f.write(os.path.abspath(m.path))
        else:
            shutil.copy2(m.path, os.path.join(d, n))
    with open(mark, "w", encoding="utf-8") as f:
        json.dump({n: m.id for n, m in new.items()}, f)
    keep = new
    os.environ["STARCUT_MODS_DIR"] = d
    print(f"mods: this run reads {d} ({len(keep)} mods, \"mods_dir\" included). An editor that is already open reads "
          f"{st.folders[0]}")


# ---------------------------------------------------------------- messages
def fail(plan, msg):
    s = "mods: " + msg
    if s not in plan.fails:
        plan.fails.append(s)
        plan.warn.append("FAIL " + s)
    plan.mods_blocked = True


def warn(plan, msg):
    if "mods: " + msg not in plan.warn:
        plan.warn.append("mods: " + msg)


def like(name, names):
    names = list(names)
    hit = difflib.get_close_matches(str(name), names, 1, 0.6)
    return f" (did you mean {hit[0]!r}?)" if hit else ""


def feature(plan, name, where, kinds):
    """"mod.id/feature" -> Feature, or None after a FAIL line."""
    if not isinstance(name, str) or "/" not in name:
        return fail(plan, f"{where}: \"mod\" is \"mod.id/feature\", got {name!r}")
    mid, fid = name.split("/", 1)
    st = store(plan)
    m = st.mods.get(mid)
    if m is None:
        own = Store([SHIPPED]).mods.get(mid)
        return fail(plan, f"{where}: mod {mid!r} is not installed in {st.where()}{like(mid, st.mods)}. AstraCut would skip it "
                          f"without a message. " + (f"The skill ships it: plan.py mods --install {mid} (or, for headless runs only, "
                          f"\"mods_dir\": {json.dumps(SHIPPED)})" if own else
                          "Install it in the editor or point \"mods_dir\" at the folder that has it"))
    if not m.enabled:
        return fail(plan, f"{where}: mod {mid!r} is turned off in the editor ({m.folder}); turn it on")
    f = m.features.get(fid)
    if f is None:
        return fail(plan, f"{where}: mod {mid!r} {m.version} has no feature {fid!r}{like(fid, m.features)}; it has: "
                          + ", ".join(sorted(k for k, v in m.features.items() if v.kind in kinds)[:30]))
    if f.kind not in kinds:
        return fail(plan, f"{where}: {name} has the kind {f.kind}; this place takes {' or '.join(kinds)}")
    return f


def fields(plan, spec, allowed, where):
    if not isinstance(spec, dict):
        fail(plan, f"{where}: needs an object {{\"mod\": \"mod.id/feature\", ...}}, got {spec!r}")
        return False
    bad = [k for k in spec if k not in allowed]
    if bad:
        fail(plan, f"{where}: unknown field {bad[0]!r}{like(bad[0], allowed)}; fields: {', '.join(allowed)}")
    return not bad


# ---------------------------------------------------------------- parameters
def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _colour(plan, v):
    th = ui.THEMES.get(plan.p.get("theme")) if isinstance(plan.p.get("theme"), str) else None
    if isinstance(v, str):
        c = ui.rgba(th[v] if th and v in th else v)
    elif isinstance(v, (list, tuple)) and len(v) in (3, 4) and all(_num(x) and x >= 0 for x in v):
        if max(v) <= 1:
            return [round(float(x), 6) for x in v] + [1.0] * (4 - len(v))
        c = (list(v) + [255])[:4]
        if max(c) > 255:
            raise ValueError
    else:
        raise ValueError
    return [round(x / 255.0, 6) for x in c]


def value(plan, d, v, where):
    """Plan value -> manifest value of parameter d. Raises ValueError(text) when AstraCut would drop or change it."""
    k = d.get("type")
    if k in ("float", "int"):
        if not _num(v) or (k == "int" and v != int(v)):
            raise ValueError(f"needs {'a whole number' if k == 'int' else 'a number'}, got {v!r}")
        lo, hi = d.get("min", -math.inf), d.get("max", math.inf)
        if not lo <= v <= hi:
            raise ValueError(f"{v:g} is outside {lo:g}..{hi:g} (AstraCut would clamp it)")
        return int(v) if k == "int" else float(v)
    if k == "bool":
        if not isinstance(v, bool):
            raise ValueError(f"needs true or false, got {v!r}")
        return v
    if k == "choice":
        ids = [o["id"] for o in d.get("options") or []]
        if v not in ids:
            raise ValueError(f"needs one of {', '.join(ids)}, got {v!r}")
        return v
    if k == "color":
        try:
            return _colour(plan, v)
        except (ValueError, TypeError, KeyError):
            raise ValueError(f"needs \"#RRGGBB\", \"#RRGGBBAA\", [r, g, b(, a)] or a token of the plan theme, got {v!r}")
    if k == "point":
        if not (isinstance(v, (list, tuple)) and len(v) == 2 and all(_num(x) for x in v)):
            raise ValueError(f"needs [x, y] as shares 0..1, got {v!r}")
        return [float(x) for x in v]
    if k == "curve":
        if not (isinstance(v, (list, tuple)) and len(v) >= 2 and all(
                isinstance(q, (list, tuple)) and len(q) == 2 and all(_num(x) and 0 <= x <= 1 for x in q) for q in v)):
            raise ValueError(f"needs at least two [x, y] points in 0..1, got {v!r}")
        return [[float(x) for x in q] for q in sorted(v, key=lambda q: q[0])]
    if k == "text":
        if not isinstance(v, str):
            raise ValueError(f"needs text, got {v!r}")
        if d.get("max_length") and len(v) > d["max_length"]:
            raise ValueError(f"is longer than {d['max_length']} characters")
        return v
    if k in ("image", "audio"):
        if v is None or (isinstance(v, dict) and list(v) == ["asset"] and isinstance(v["asset"], str)):
            return v
        q = v.get("file") if isinstance(v, dict) and list(v) == ["file"] else v
        if not isinstance(q, str):
            raise ValueError(f"needs a file path or {{\"asset\": path in the mod}}, got {v!r}")
        q = os.path.abspath(os.path.join(os.path.dirname(plan.path), q))
        if not os.path.isfile(q):
            raise ValueError(f"file not found: {q}")
        return {"file": q.replace("\\", "/")}
    if k == "font":
        v = {"family": v} if isinstance(v, str) else v
        if not (isinstance(v, dict) and isinstance(v.get("family"), str)):
            raise ValueError(f"needs a font family or {{\"family\", \"weight\", \"italic\"}}, got {v!r}")
        return {"family": v["family"], "weight": int(v.get("weight", 400)), "italic": bool(v.get("italic", False))}
    if k == "target":
        if v is None:
            return None
        lid = v if isinstance(v, str) else None
        if lid is None or lid not in {r.lid for r in plan.recs}:
            raise ValueError(f"needs a layer as \"shot.layer\", got {v!r}")
        kind = "text" if next(r for r in plan.recs if r.lid == lid).kind == "text" else "clip"
        if d.get("kinds") and kind not in d["kinds"]:
            raise ValueError(f"{lid} is a {kind}; the parameter takes {' or '.join(d['kinds'])}")
        return {"kind": kind, "id": "@clip:" + lid}
    raise ValueError(f"has the unknown kind {k!r}")


def param_def(plan, feat, name, where):
    d = feat.params.get(name)
    if d is None:
        fail(plan, f"{where} ({feat.key}): unknown parameter {name!r}{like(name, feat.params)}; it has: "
                   f"{', '.join(feat.params) or 'none'}")
    return d


def params_of(plan, feat, spec, where):
    out = {}
    if not isinstance(spec.get("params") or {}, dict):
        fail(plan, f"{where}: \"params\" is an object {{name: value}}")
        return out
    for n, v in (spec.get("params") or {}).items():
        d = param_def(plan, feat, n, where)
        if d is not None:
            try:
                out[n] = value(plan, d, v, where)
            except ValueError as e:
                fail(plan, f"{where} ({feat.key}): parameter {n!r} {e}")
    return out


# ---------------------------------------------------------------- expressions (audio_response/expression.rs grammar)
ARITY = {"abs": 1, "sin": 1, "cos": 1, "min": 2, "max": 2, "clamp": 3}
VARS = ("time", "base", "pi", "sound", "level", "bass", "mid", "high", "hit")
_TOK = re.compile(r"\s*(?:(\d+\.?\d*|\.\d+)|([A-Za-z]+)|(.))")


def check_expr(text):
    """Error text of an expression AstraCut would refuse (an invalid one makes the whole project unreadable), or None."""
    if not isinstance(text, str):
        return "needs text"
    if len(text) > 192:
        return "is longer than 192 characters"
    toks = [m.group(1) and ("n", m.group(1)) or m.group(2) and ("w", m.group(2)) or ("o", m.group(3))
            for m in _TOK.finditer(text) if m.group(0).strip()]
    pos, ops = [0], [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else ("", "")

    def need(c):
        if peek() != ("o", c):
            raise ValueError(f"needs {c!r} at {''.join(t[1] for t in toks[pos[0]:])[:12] or 'the end'!r}")
        pos[0] += 1

    def expr(lo, depth):
        if depth > 16:
            raise ValueError("has more than 16 levels of brackets")
        k, v = peek()
        pos[0] += 1
        ops[0] += 1
        if (k, v) == ("o", "("):
            ops[0] -= 1
            expr(0, depth + 1)
            need(")")
        elif k == "o" and v in "+-":
            expr(3, depth + 1)
        elif k == "w" and v in ARITY:
            need("(")
            for i in range(ARITY[v]):
                if i:
                    need(",")
                expr(0, depth + 1)
            need(")")
        elif k == "w" and v not in VARS:
            raise ValueError(f"has the unknown name {v!r} (names: {', '.join(VARS)}; functions: {', '.join(ARITY)})")
        elif k not in ("n", "w"):
            raise ValueError(f"needs a number or a name at {v or 'the end'!r}")
        while peek()[0] == "o" and peek()[1] in "+-*/%":
            pr = 1 if peek()[1] in "+-" else 2
            if pr < lo:
                break
            pos[0] += 1
            ops[0] += 1
            expr(pr + 1, depth + 1)
    try:
        expr(0, 0)
        if pos[0] < len(toks):
            raise ValueError(f"has an unexpected {peek()[1]!r}")
        if ops[0] > 64:
            raise ValueError("has more than 64 steps")
    except ValueError as e:
        return str(e)
    return None


# ---------------------------------------------------------------- keys
def smooth(u):
    return u * u * (3.0 - 2.0 * u)


def thin(pts):
    """Drop the inner points of constant runs (exact for smoothstep and linear)."""
    return [q for i, q in enumerate(pts) if i in (0, len(pts) - 1) or not (pts[i - 1][1] == q[1] == pts[i + 1][1])]


def bake(plan, keys, f0, f1, linear=False):
    """[(frame, value, curve)] (curve = the move that arrives at the key: "smooth" | "hold" | None (linear) | bezier)
    -> [(frame, value)] on frames f0..f1 that AstraCut plays back as those curves."""
    def at(f):
        if f <= keys[0][0]:
            return keys[0][1]
        for (fa, va, _), (fb, vb, c) in zip(keys, keys[1:]):
            if f <= fb:
                u = (f - fa) / (fb - fa)
                if c == "hold":
                    return vb if f >= fb else va
                return va + (vb - va) * (smooth(u) if c == "smooth" else P.bezier_y(c, u))
        return keys[-1][1]
    native = "smooth" if not linear else None
    inside = f0 <= keys[0][0] and keys[-1][0] <= f1
    fr = {max(f0, min(f1, k[0])) for k in keys}
    for (fa, va, _), (fb, vb, c) in zip(keys, keys[1:]):
        a, b = max(fa, f0), min(fb, f1)
        if b <= a or va == vb or (c == native and inside):
            continue
        if c == "hold":
            fr |= {max(a, b - 1)}
            continue
        # a straight line: smoothstep between keys k frames apart is off by 0.096 k/n of the move. Up to 480 frames the
        # 2-frame grid stays exact; longer lines keep about 240 keys (error under 0.05 % of the move).
        step = max(2, (fb - fa) // 240) if c is None and not linear else 2
        fr |= set(range(a, b, step))
    return thin([(f, round(at(f), 6)) for f in sorted(fr)])


def keys_of(plan, feat, spec, clock, f0, f1, where, linear=False):
    """"keys" {param: [[t, value, ease], ...]} -> {param: [(frame, value)]} (absolute frames)."""
    out = {}
    for n, ks in (spec.get("keys") or {}).items():
        w = f"{where} keys.{n}"
        if n == "strength" and not linear:       # the block's own mix, also when the feature has such a parameter
            d = {"id": n, "type": "float", "min": 0, "max": 1}
            if n in feat.params:
                warn(plan, f"{w}: keys named \"strength\" move the block's mix, not the feature's parameter")
        else:
            d = param_def(plan, feat, n, where)
        if d is None:
            continue
        if d.get("type") not in ("float", "int", "bool") or d.get("keyframes") is False:
            fail(plan, f"{w}: a {d.get('type')} parameter cannot have keys (only float, int and bool can)")
            continue
        if not (isinstance(ks, list) and ks and all(isinstance(k, list) and len(k) in (2, 3) for k in ks)):
            fail(plan, f"{w}: needs [[t, value] or [t, value, ease], ...]")
            continue
        seq = []
        for k in ks:
            try:
                e = k[2] if len(k) == 3 and k[2] is not None else "smooth"
                if isinstance(e, str) and e not in ("smooth", "hold") and e not in P.EASE:
                    raise ValueError(f"unknown ease {e!r}{like(e, P.EASE)}: smooth, hold, an ease of the plan or [x1, y1, x2, y2]")
                c = "hold" if d["type"] == "bool" else e if e in ("smooth", "hold") else plan.ease(e)
                seq.append((plan.fr(clock + plan.t(k[0])), float(value(plan, d, k[1], w)), c))
            except (ValueError, TypeError) as x:
                fail(plan, f"{w}: {k}: {x}")
                seq = None
                break
        if seq is None:
            continue
        if any(b[0] <= a[0] for a, b in zip(seq, seq[1:])):
            fail(plan, f"{w}: key times must go up by at least one frame")
            continue
        if seq[-1][0] <= f0 and len(seq) > 1 or seq[0][0] >= f1:
            warn(plan, f"{w}: all keys are outside the block (f{f0}-f{f1}): the value never moves")
        out[n] = bake(plan, seq, f0, f1, linear)
    return out


def key_objs(plan, pts, f0):
    return [{"time": round((f - f0) / plan.F, 6), "value": v} for f, v in pts]


# ---------------------------------------------------------------- follow: the screen box of a layer or rig
def quad_box(q):
    """Corner points (tl, tr, br, bl) -> (cx, cy, w, h, off): the straight box that fits best, off = worst corner error."""
    q = np.asarray(q, float)
    e = [float(np.hypot(*(q[(i + 1) % 4] - q[i]))) for i in range(4)]
    w, h = (e[0] + e[2]) / 2, (e[1] + e[3]) / 2
    cx, cy = (q.min(0) + q.max(0)) / 2
    box = np.array([[cx - w / 2, cy - h / 2], [cx + w / 2, cy - h / 2], [cx + w / 2, cy + h / 2], [cx - w / 2, cy + h / 2]])
    return cx, cy, w, h, float(np.hypot(*(q - box).T).max())


def screen_quad(plan, rec, f):
    """The layer's content corners on the frame (px from the centre), or None behind the eye."""
    pts, zc, Hm = P.layer_quad(plan, rec, f)
    return None if pts is None or zc <= 0 else P.content_quad(plan, rec, f, Hm)


class GroupSpace:
    """Corners of group members in the canvas of their group's own timeline (groups.simulate, one spec at a time)."""

    def __init__(self, plan, entry):
        G = P.groups
        self.plan, self.specs = plan, entry["groups"]
        self.by = {r.lid: r for r in plan._all_recs}
        cur = G.parent_motion(entry)
        self.home, self.child, self.n = {}, {}, 0
        for i, g in enumerate(self.specs):
            st = self.span(i)[0]
            cp = G.enter_group(cur, list(g["members"]) + [f"#g{j}" for j in g["inner"]], st)
            self.child[i] = G.Scene(plan.W, plan.H, G.child_motion(g, cp, st, plan.F, lambda n: n, lambda x: x,
                                                                   lambda j: f"#g{j}", self._id))
            for m in list(g["members"]) + [f"#g{j}" for j in g["inner"]]:
                self.home[m] = i
                cur.get("parents", {}).pop(m, None)
            if g["parent"] is not None:
                cur.setdefault("parents", {})[f"#g{i}"] = g["parent"]

    def _id(self):
        self.n += 1
        return f"#d{self.n}"

    def span(self, i):
        """(start, end) seconds of a group clip: its members' life."""
        g = self.specs[i]
        sp = [(self.by[m].c0, self.by[m].c1) for m in g["members"]] + [self.span(j) for j in g["inner"]]
        return min(s for s, _ in sp), max(e for _, e in sp)

    def quad(self, i, rec, f):
        G, t = P.groups, f / self.plan.F
        pts, z = G.quad2d(self.plan, rec, t)
        c = np.array(pts[4])
        px, py = getattr(rec, "padf", (0.0, 0.0))
        u, v = (np.array(pts[1]) - pts[0]) / 2 * (1 - px), (np.array(pts[3]) - pts[0]) / 2 * (1 - py)
        q = [c - u - v, c + u - v, c + u + v, c - u + v]
        at, z_ = self.home[rec.lid], z
        q = G._apply(self.child[at].plane(rec.lid, t - self.span(at)[0], z_), q)
        while at != i:
            me = f"#g{at}"
            at = self.home[me]
            q = G._apply(self.child[at].plane(me, t - self.span(at)[0], 0.0), q)
        return [(float(x) - self.plan.W / 2, float(y) - self.plan.H / 2) for x, y in q]


def follow_keys(plan, feat, spec, recs, quad, f0, f1, where, taken):
    """Bake the box of recs into center_x / center_y (share of the frame) and width / height (px of a frame whose
    short side is 1080 when the parameter is in pixels, else share). Returns (static params, {param: [(frame, value)]})."""
    fo = spec["follow"]
    fo = fo if isinstance(fo, dict) else {}
    pad = fo.get("pad", 0)
    px, py = pad if isinstance(pad, (list, tuple)) else (pad, pad)
    names = [n for n in FOLLOW if n in feat.params and n not in taken]
    if not names:
        fail(plan, f"{where} ({feat.key}): \"follow\" needs a parameter named {', '.join(FOLLOW)}"
                   + (" that is not set by hand" if any(n in feat.params for n in FOLLOW) else ""))
        return {}, {}
    rows, worst = [], (0.0, 0, None, 1.0)
    for f in sorted(set(range(f0, f1, 2)) | {max(f0, f1 - 1)}):
        boxes = []
        for r in recs:
            a, b = round(r.c0 * plan.F), round(r.c1 * plan.F) - 1
            g = min(max(f, a), b)
            if len(recs) > 1 and (g != f or r.val("opacity", g / plan.F) < 0.05):
                continue
            q = quad(r, g)
            if q is not None:
                boxes.append((r,) + quad_box(q))
        if not boxes:
            continue
        big = max(boxes, key=lambda b: b[3] * b[4])
        lim = max(TILT_PX, TILT_SHARE * min(big[3], big[4]))
        if big[5] > lim and big[5] > worst[0]:
            worst = (big[5], f, big[0], lim)
        x0, x1 = min(b[1] - b[3] / 2 for b in boxes), max(b[1] + b[3] / 2 for b in boxes)
        y0, y1 = min(b[2] - b[4] / 2 for b in boxes), max(b[2] + b[4] / 2 for b in boxes)
        rows.append((f, {"center_x": 0.5 + (x0 + x1) / 2 / plan.W, "center_y": 0.5 + (y0 + y1) / 2 / plan.H,
                         "width": x1 - x0 + 2 * px, "height": y1 - y0 + 2 * py}))
    if not rows:
        fail(plan, f"{where}: the followed layer is never on screen in f{f0}-f{f1}")
        return {}, {}
    if worst[2] is not None:
        warn(plan, f"{where}: {worst[2].lid} is tilted or turned: a straight box misses its corners by up to {worst[0]:.0f}px "
                   f"(f{worst[1]}). Put the mod inside the group (\"mods\" on its rig): it then moves with the card in 3D")
    stat, keys = {}, {}
    for n in names:
        d = feat.params[n]
        k = 1.0
        if n in ("width", "height"):
            pixels = d.get("unit") == "pixels" or d.get("max", 0) > 4
            k = 1080.0 / min(plan.W, plan.H) if pixels else 1.0 / (plan.W if n == "width" else plan.H)
        lo, hi = d.get("min", -math.inf), d.get("max", math.inf)
        vals = [(f, r[n] * k) for f, r in rows]
        if any(not lo - 1e-9 <= v <= hi + 1e-9 for _, v in vals):
            f, v = max(vals, key=lambda q: max(lo - q[1], q[1] - hi))
            warn(plan, f"{where}: {n} leaves the parameter's range {lo:g}..{hi:g} ({v:.3g} on f{f}); it is held at the limit")
        vals = thin([(f, round(min(max(v, lo), hi), 5 if k < 0.01 or n.startswith("center") else 3)) for f, v in vals])
        if max(v for _, v in vals) - min(v for _, v in vals) < (2e-4 if hi <= 4 else 0.2):
            stat[n] = vals[0][1]
        else:
            stat[n], keys[n] = vals[0][1], vals
    return stat, keys


# ---------------------------------------------------------------- blocks
FOLD = {   # feature -> (push, wave length, crests, steepness of the wave)
    "studio.astracut.material/ripple": ("push", "wide", "crests", 6.28), "studio.astracut.material/warp": ("push", "size", None, 3.1)}


def fold(plan, feat, params, keys, where):
    """A wave over a whole picture folds it back over itself when push x 6.28 x crests / wave length passes about 0.6."""
    if feat.key not in FOLD:
        return
    pn, ln, cn, k = FOLD[feat.key]

    def top(n, pick=max):
        v = [q[1] for q in keys[n]] if n in keys else [params.get(n, (feat.params.get(n) or {}).get("default", 1.0))]
        return pick(float(x) for x in v)
    push = top(pn) * top("amount")
    crests = top(cn) if cn else 1.0
    v = push * k * crests / max(top(ln, min), 1e-6)
    if v > 0.65:
        warn(plan, f"{where}: {feat.key} folds the picture ({pn} {push:g} x {k:g}{f' x {crests:g} crests' if cn else ''} / {ln} "
                   f"{top(ln, min):g} = {v:.2f}, max 0.6): whole interfaces are torn into shreds. For a full frame: {pn} 50-55 px, {ln} "
                   f"600 px or more{', 1 crest' if cn else ''}{'; over cards and text: push 10-14, wide 700' if cn else ''}; on one title use it as \"vfx\"")


def times(plan, spec, clock, a, b, where):
    """"start" + "dur" | "until" -> absolute frames (defaults: a, b)."""
    try:
        f0 = a if spec.get("start") is None else plan.fr(clock + plan.t(spec["start"]))
        f1 = (f0 + plan.fr(plan.t(spec["dur"])) if spec.get("dur") is not None
              else plan.fr(clock + plan.t(spec["until"])) if spec.get("until") is not None else b)
    except (ValueError, TypeError):
        fail(plan, f"{where}: a time is seconds or \"24f\", got start {spec.get('start')!r}, dur {spec.get('dur')!r}, "
                   f"until {spec.get('until')!r}")
        return None
    if f1 <= f0:
        fail(plan, f"{where}: the block is empty (f{f0}-f{f1})")
        return None
    return f0, f1


def block(plan, feat, spec, clock, f0, f1, where, target=None, quad=None, mix=False):
    """One /effects or vfx entry on frames f0..f1 (id and place are set by the caller). mix: the place honours the block's
    "strength" (vfx). AstraCut draws a mod block of a timeline at full strength whatever it says."""
    if not mix:
        used = [n for n, on in (("strength", spec.get("strength", 1) != 1), ("keys.strength", "strength" in (spec.get("keys") or {})),
                                ("bind.strength", "strength" in (spec.get("bind") or {}))) if on]
        if used:
            own = [n for n, d in feat.params.items() if n in AMOUNT and d.get("type") == "float"]
            fail(plan, f"{where} ({feat.key}): AstraCut ignores {' and '.join(used)} on a mod block in the timeline and draws it in "
                       f"full. " + (f"Use the mod's own parameter {' or '.join(own)}" if own else
                                    "This mod has no amount parameter (gain, opacity, amount ...): give it one, or use \"vfx\""))
            spec = dict(spec, strength=1.0, **{k: {n: v for n, v in (spec.get(k) or {}).items() if n != "strength"}
                                               for k in ("keys", "bind")})
    params = params_of(plan, feat, spec, where)
    keys = keys_of(plan, feat, spec, clock, f0, f1, where)
    if not mix:
        fold(plan, feat, params, keys, where)
    binds = {}
    for n, e in (spec.get("bind") or {}).items():
        d = {"type": "float"} if n == "strength" else param_def(plan, feat, n, where)
        if d is None:
            continue
        err = "works on float and int parameters only" if d.get("type") not in ("float", "int") else check_expr(e)
        if err:
            fail(plan, f"{where} bind.{n}: {e!r} {err}")
        else:
            binds[n] = e
            if n in keys and not re.search(r"\bbase\b", e):
                warn(plan, f"{where}: bind.{n} does not use \"base\", so the keys of {n} do nothing")
    if spec.get("follow") and target:
        s, k = follow_keys(plan, feat, spec, target, quad, f0, f1, where, set(params) | set(keys) | set(binds))
        params.update(s)
        keys.update(k)
    for n, pts in keys.items():
        if n in feat.params and n != "strength" and n not in params:
            v = pts[0][1]
            ty = feat.params[n]["type"]
            params[n] = bool(v) if ty == "bool" else int(round(v)) if ty == "int" else v
    st = spec.get("strength", 1.0)
    if not _num(st) or not 0 <= st <= 1:
        fail(plan, f"{where}: \"strength\" is 0..1, got {st!r}")
        st = 1.0
    b = P.vblock(feat.source(params, spec.get("label")), (f1 - f0) / plan.F, f0 / plan.F, float(st))
    if keys:
        b["keyframes"] = {n: key_objs(plan, pts, f0) for n, pts in keys.items()}
    if binds:
        b["expressions"] = binds
    return b


def vfx_item(plan, it, i, clock, t0, t1, where, into, target):
    """One "vfx" entry -> a block in into[phase] for a clip that lives t0..t1 (seconds)."""
    w = f"{where} vfx[{i}]"
    if not fields(plan, it, VFX_ITEM, w):
        return
    feat = feature(plan, it.get("mod"), w, ("effect", "generator"))
    ph = it.get("phase", "hold")
    if ph not in ("in", "hold", "out"):
        fail(plan, f"{w}: \"phase\" is in, hold or out, got {ph!r}")
        return
    if feat is None:
        return
    c0, c1 = round(t0 * plan.F), round(t1 * plan.F)
    f0, f1, gate = c0, c1, None
    if ph == "hold":
        if any(k in it for k in ("start", "dur", "until")):     # a hold block runs with the clip: gate its mix
            gate = times(plan, it, clock, c0, c1, w)
            if gate is None:
                return
    else:
        if "start" in it or "until" in it:
            fail(plan, f"{w}: phase \"{ph}\" is tied to the clip's {'start' if ph == 'in' else 'end'}; give only \"dur\"")
            return
        d = max(1, plan.fr(plan.t(it.get("dur", feat.dur or 0.5))))
        if d > c1 - c0:
            warn(plan, f"{w}: {d}f is longer than the clip ({c1 - c0}f); AstraCut shortens the phase")
            d = c1 - c0
        f0, f1 = (c0, c0 + d) if ph == "in" else (c1 - d, c1)
    b = block(plan, feat, it, clock, f0, f1, w, target, lambda r, f: screen_quad(plan, r, f), mix=True)
    b["start"] = 0.0
    if gate and (gate[0] > c0 or gate[1] < c1):
        if "strength" in b.get("keyframes", {}):
            fail(plan, f"{w}: use \"start\"/\"dur\" or keys.strength on a hold effect, not both")
            return
        s = b["strength"]
        on = [(c0, 0.0), (gate[0] - 1, 0.0), (gate[0], s)] if gate[0] > c0 else [(c0, s)]
        off = [(gate[1] - 1, s), (gate[1], 0.0)] if gate[1] < c1 else []
        b.setdefault("keyframes", {})["strength"] = key_objs(plan, sorted(dict(on + off).items()), c0)
    if feat.kind == "effect" and ALPHA_TAG not in feat.tags and re.search(r"halo|glow|rim|light|edge|shadow", feat.id):
        plan.info.append(f"mods: {w} ({feat.key}): without the tag {ALPHA_TAG} light outside the layer is cut off")
    into[ph].append((P.VFX_ORDER.get("mod", 9), len(into[ph]), b))
    note(plan, w, feat, f0, f1, b, ph)


def note(plan, where, feat, f0, f1, b, place):
    """A row of check's mods table."""
    n = sum(len(k) for k in b.get("keyframes", {}).values()) if b else 0
    ks = ", ".join(f"{k} x{len(v)}" for k, v in (b.get("keyframes") or {}).items()) if b else ""
    plan.mod_rows = getattr(plan, "mod_rows", [])
    plan.mod_rows.append((where, feat.key, f0, f1, place, ks, n))


# ---------------------------------------------------------------- compile hooks
def prepare(plan):
    """Before the rigs exist: a rig with "mods" or "vfx" has to be an AstraCut group."""
    for rigs in [plan.p.get("rigs")] + [s.get("rigs") for s in plan.p["shots"]]:
        for spec in (rigs or {}).values():
            if isinstance(spec, dict) and (spec.get("mods") or spec.get("vfx")):
                spec.setdefault("group", True)
    plan._mod_split = {}


def _is_mod(v):
    return isinstance(v, dict) and isinstance(v.get("mod"), str) and "/" in v["mod"]


def take_vfx(plan, shot, L):
    """"vfx" of a layer that becomes several clips (split, counter, typing) goes to its group clip."""
    if L.get("vfx") and L.get("kind") == "text" and (L.get("split") or L.get("hero") or L.get("counter") or L.get("type")
                                                     or L.get("anim") == "rise-blur"):
        plan._mod_split[(shot["id"], str(L["id"]))] = L.pop("vfx")


def split_anim(plan, shot, layers, expand):
    """layerfx.expand with mod text effects on split text: every unit runs the mod from its own staggered start. The mod
    replaces the unit's rise unless "in" has a "from"; "out" plays on the joined line when the units collapse."""
    done, out = {}, []
    for L in layers:
        an = L.get("anim")
        if L.get("kind") != "text" or not isinstance(an, dict) or not any(_is_mod(v) for v in an.values()) \
                or not (L.get("split") or L.get("hero")):
            continue
        L.pop("anim")
        L.setdefault("order", "ltr")          # plain "words" takes the same path as the other split modes
        if _is_mod(an.get("in")):
            inn = L["in"] = dict(L.get("in") or {})
            inn.setdefault("from", {})
            inn["dur"] = an["in"].get("dur", 0.5)
        if "combo" in an:
            L["collapse"] = False
        done[str(L["id"])] = an
    for x in expand(plan, shot, layers):
        base = str(x["id"]).rsplit(".", 1)[0] if "_word" in x else str(x["id"])
        if base in done and x.get("kind") == "text":
            x["_manim"] = base
        out.append(x)
    for base, an in done.items():
        mine = [x for x in out if x.get("_manim") == base]
        units, whole = [x for x in mine if "_word" in x], [x for x in mine if "_word" not in x]
        for x in mine:
            x.pop("_manim")
            keep = an if not units else {k: v for k, v in an.items() if (k == "out") == ("_word" not in x) or
                                         (k == "out" and not whole)}
            if keep:
                x["anim"] = copy.deepcopy(keep)
    return out


def anim(plan, lid, ph, v, clock, c0, dur):
    """Text "anim" phase with a "mod.id/feature" name -> {source, duration, keyframes} or None after a FAIL."""
    w = f"{lid} anim.{ph}"
    if ph not in ("in", "out", "combo"):
        return fail(plan, f"{w}: the phases are in, out and combo")
    if not fields(plan, v, ANIM_ITEM, w):
        return None
    for k in ("bind", "follow"):
        if v.get(k):
            fail(plan, f"{w}: a text animation has no \"{k}\"; put an effect in \"vfx\" for that")
    feat = feature(plan, v["mod"], w, ("text-effect",))
    if feat is None:
        return None
    if ph not in feat.phases:
        return fail(plan, f"{w}: {feat.key} plays in {', '.join(feat.phases)} only")
    a, b = round(c0 * plan.F), round((c0 + dur) * plan.F)
    d = b - a if ph == "combo" else max(1, plan.fr(plan.t(v.get("dur", feat.dur or 0.5))))
    if d > b - a:
        warn(plan, f"{w}: {d}f is longer than the text ({b - a}f)")
    e = {"source": feat.source(params_of(plan, feat, v, w), v.get("label"), "mod"), "duration": round(d / plan.F, 9)}
    ks = keys_of(plan, feat, v, clock, a, b, w, linear=True)      # times from the text start, linear between keys
    if ks:
        e["keyframes"] = {n: key_objs(plan, pts, a) for n, pts in ks.items()}
    note(plan, w, feat, a if ph != "out" else b - d, a + d if ph != "out" else b, e, "text " + ph)
    return e


def _in_rig(plan, r, key):
    n = r.rig
    while n is not None:
        if plan._rig_base.get(n, n) == key:
            return True
        n = (plan.poser.nulls.get(n) or {}).get("_parent")
    return False


def _recs_of(plan, sid, name):
    """Layers a name points at: a layer, a split text / counter (its parts), or a rig (its members)."""
    al = [r for r in plan._all_recs if not r.aux]
    s, n = (name.split(".", 1) if "." in name and name.split(".", 1)[0] in {x["id"] for x in plan.p["shots"]} else (sid, name))
    hit = [r for r in al if r.sid == s and str(r.L["id"]) == n] if s else []
    if hit:
        return hit, None
    hit = [r for r in al if r.sid == s and ("_word" in r.L and str(r.L["id"]).rsplit(".", 1)[0] == n
                                            or "_ctr" in r.L and str(r.L["_ctr"]["id"]) == n)] if s else []
    if hit:
        return hit, ("counter:" if "_ctr" in hit[0].L else "split:") + f"{s}.{n}"
    for key in ([f"{s}/{n}"] if s else []) + [name]:
        hit = [r for r in al if not r.bg and _in_rig(plan, r, key)]
        if hit:
            return hit, "rig:" + key
    return [], None


def _target(plan, sid, spec, where, own=None):
    fo = spec.get("follow")
    if not fo:
        return None
    if isinstance(fo, dict):
        bad = [k for k in fo if k not in ("layer", "pad")]
        if bad:
            fail(plan, f"{where} follow: unknown field {bad[0]!r}; fields: layer, pad")
            return None
        name = fo.get("layer", True)
    else:
        name = fo
    if name is True:
        if own is None:
            fail(plan, f"{where}: \"follow\" needs a layer or rig name here")
        return own
    recs, _ = _recs_of(plan, sid, str(name))
    if not recs:
        fail(plan, f"{where}: \"follow\" {name!r} is not a layer or rig" + like(name, _names(plan, sid)))
    return recs or None


def _names(plan, sid):
    out = set()
    for r in plan._all_recs:
        if r.sid == sid or sid is None:
            pre = "" if sid else r.sid + "."
            out.add(pre + str(r.L["id"]))
            if getattr(r, "component", None):
                out.add(r.component.split("/", 1)[-1] if sid else r.component)
    return out


def layer_vfx(plan, recs):
    """Layer "vfx" -> rec.vfx (called when the camera is composed, before the layers are written)."""
    plan._all_recs = recs
    for r in recs:
        if r.L.get("vfx") and not r.aux:
            for i, it in enumerate(r.L["vfx"] if isinstance(r.L["vfx"], list) else [r.L["vfx"]]):
                t = _target(plan, r.sid, it, f"{r.lid} vfx[{i}]", [r]) if isinstance(it, dict) else None
                vfx_item(plan, it, i, r.L["_shot"]["_t0"], r.c0, r.c1, r.lid, r.vfx, t)


def compile_mods(plan, recs, entry):
    """After the groups are planned: frame blocks, group blocks and joins. Adds to entry only what the plan uses."""
    p = plan.p
    specs = entry.get("groups") or []
    byk = {g["key"]: i for i, g in enumerate(specs)}
    outer = {}
    for i, g in enumerate(specs):
        for m in list(g["members"]) + [("g", j) for j in g["inner"]]:
            outer[m] = i

    def top(ref):
        """Outermost group index that holds a layer id or ("g", i); None outside every group."""
        i = outer.get(ref)
        while i is not None and ("g", i) in outer:
            i = outer[("g", i)]
        return i
    space = []

    def spc():
        if not space:
            space.append(GroupSpace(plan, entry))
        return space[0]
    order = {r.lid: n for n, r in enumerate(recs)}
    end = max([s["_f1"] for s in p["shots"]] + [0])

    # ---- rigs: "mods" inside the group, "vfx" on the group clip; "vfx" of split texts / counters
    jobs = []
    for sid, clock, rigs in [(None, 0.0, p.get("rigs"))] + [(s["id"], s["_t0"], s.get("rigs")) for s in p["shots"]]:
        for n, spec in (rigs or {}).items():
            if isinstance(spec, dict) and (spec.get("mods") or spec.get("vfx")):
                key = f"{sid}/{n}" if sid else n
                jobs.append((f"rig {key}", "rig:" + key, sid, clock, spec.get("mods") or [], spec.get("vfx") or []))
    for (sid, lid), v in getattr(plan, "_mod_split", {}).items():
        clock = next(s["_t0"] for s in p["shots"] if s["id"] == sid)
        one = next((r for r in recs if r.lid == f"{sid}.{lid}" and "_word" not in r.L), None)
        key = next((k for k in (f"split:{sid}.{lid}", f"counter:{sid}.{lid}") if k in byk), None)
        if key is None and one is not None:
            fail(plan, f"{sid}.{lid}: \"vfx\" on this text needs it as one layer or as a group of parts; put the text on a rig "
                       f"with a \"label\" and give the rig the \"vfx\"")
            continue
        jobs.append((f"{sid}.{lid}", key or f"split:{sid}.{lid}", sid, clock, [], v))
    for where, key, sid, clock, mods, vfx in jobs:
        gi = byk.get(key)
        if gi is None:
            why = ("\"structure\" is not \"groups\"" if plan.structure_mode != "groups" else
                   "a group needs two layers or more that can go inside (see the INFO lines \"stay outside\")")
            fail(plan, f"{where}: \"mods\" / \"vfx\" need the {key.split(':')[0]} to be an AstraCut group, and it is not one: {why}. "
                       f"For one layer use the layer's \"vfx\" or a shot \"mods\" entry with \"follow\"")
            continue
        s0, s1 = spc().span(gi)
        c0, c1 = round(s0 * plan.F), round(s1 * plan.F)
        mem = _members(specs, gi, spc().by)
        solid = [r for r in mem if not r.aux]
        out = {}
        for i, it in enumerate(vfx if isinstance(vfx, list) else [vfx]):
            into = out.setdefault("vfx", {"in": [], "out": [], "hold": []})
            t = _target(plan, sid, it, f"{where} vfx[{i}]", solid) if isinstance(it, dict) else None
            vfx_item(plan, it, i, clock, s0, s1, where, into, t)
        if "vfx" in out:
            out["vfx"] = _stack(out["vfx"])
        for i, it in enumerate(mods if isinstance(mods, list) else [mods]):
            w = f"{where} mods[{i}]"
            if not fields(plan, it, ITEM + ("under", "above"), w):
                continue
            feat = feature(plan, it.get("mod"), w, ("effect", "generator"))
            span = feat and times(plan, it, clock, c0, c1, w)
            if not span:
                continue
            f0, f1 = max(span[0], c0), min(span[1], c1)
            if f1 <= f0:
                fail(plan, f"{w}: f{span[0]}-f{span[1]} is outside the group's life f{c0}-f{c1}")
                continue
            if feat.history:
                warn(plan, f"{w}: {feat.key} reads earlier frames; inside a group every frame is drawn alone, so it has no history")
            t = _target(plan, sid, it, w, solid)
            if t and any(r not in mem for r in t):
                fail(plan, f"{w}: \"follow\" inside a group must name a layer of that group")
                continue
            b = block(plan, feat, it, clock, f0, f1, w, t, lambda r, f: spc().quad(gi, r, f))
            b["start"] = P.down((f0 - c0) / plan.F)
            ref = None
            if it.get("under"):
                ref = {"under": True}
            elif it.get("above"):
                hit, k = _recs_of(plan, sid, str(it["above"]))
                hit = [r for r in hit if r in mem]
                if not hit:
                    fail(plan, f"{w}: \"above\" {it['above']!r} is not a layer of that group")
                    continue
                j = outer[hit[0].lid]
                while j != gi and outer.get(("g", j)) != gi:
                    j = outer[("g", j)]
                ref = {"group": j} if j != gi else {"lid": hit[0].lid} if hit[0].kind != "text" else None
            out.setdefault("mods", []).append({"block": b, "ref": ref, "name": str(it.get("label") or feat.name)})
            note(plan, w, feat, f0, f1, b, "in group" + (", under" if it.get("under") else ""))
        if out:
            specs[gi]["fx"] = out

    # ---- frame blocks
    look = entry["effects"]
    blocks, late, places = [], [], []

    def add(b, name, ref, after):
        (late if after else blocks).append((b, name, ref))
    for sid, sh in [(None, None)] + [(s["id"], s) for s in p["shots"]]:
        items = (sh or p).get("mods") or []
        clock, a, z = (sh["_t0"], sh["_f0"], sh["_f1"]) if sh else (0.0, 0, end)
        for i, it in enumerate(items if isinstance(items, list) else [items]):
            w = (f"shot {sid} " if sid else "") + f"mods[{i}]"
            if not fields(plan, it, FRAME_ITEM, w):
                continue
            feat = feature(plan, it.get("mod"), w, ("effect", "generator"))
            span = feat and times(plan, it, clock, a, z, w)
            if not span:
                continue
            if it.get("under") and it.get("above"):
                fail(plan, f"{w}: \"under\" and \"above\" do not go together")
                continue
            f0, f1 = max(span[0], 0), min(span[1], end)
            if f1 <= f0:
                fail(plan, f"{w}: f{span[0]}-f{span[1]} is outside the film f0-f{end}")
                continue
            if (f0, f1) != span:
                warn(plan, f"{w}: f{span[0]}-f{span[1]} is cut to the film f{f0}-f{f1}")
            b = block(plan, feat, it, clock, f0, f1, w, _target(plan, sid, it, w), lambda r, f: screen_quad(plan, r, f))
            n = str(it.get("label") or feat.name)
            name = f"S{p['shots'].index(sh) + 1} · {n}" if sh else f"MOD · {n}"
            place = "frame"
            if it.get("under"):
                place = _under(plan, w, feat, b, name, sid, f0, f1, recs, order, add)
            elif it.get("above"):
                hit, k = _recs_of(plan, sid, str(it["above"]))
                if not hit:
                    fail(plan, f"{w}: \"above\" {it['above']!r} is not a layer or rig" + like(it["above"], _names(plan, sid)))
                    continue
                last = max(hit, key=lambda r: order[r.lid])
                g = top(last.lid)
                if g is None and last.kind == "text":
                    plan.info.append(f"mods: {w}: text layers draw above every track, so a block above {last.lid} covers the whole frame")
                    add(b, name, None, False)
                else:
                    add(b, name, {"group": specs[g]["key"]} if g is not None else {"lid": last.lid}, False)
                    _order_warn(plan, w, last, g, specs, recs, order, f0, f1, spc)
                    place = f"above {it['above']}"
            else:
                add(b, name, None, bool(it.get("after_look")))
            note(plan, w, feat, f0, f1, b, place)
    if blocks or late:
        entry["effects"] = [b for b, _, _ in blocks] + look + [b for b, _, _ in late]
        if "fx_names" in entry:
            entry["fx_names"] = [n for _, n, _ in blocks] + entry["fx_names"] + [n for _, n, _ in late]
        places = [{"i": i, "ref": r} for i, (_, _, r) in enumerate(blocks) if r]
    joins = [j for j in (_join(plan, s, recs, specs, top, spc) for s in p["shots"] if s.get("join")) if j]
    if places or joins:
        entry["mods"] = {"place": places, "join": joins}


def _members(specs, i, by):
    g = specs[i]
    return [by[m] for m in g["members"]] + [r for j in g["inner"] for r in _members(specs, j, by)]


def _stack(v):
    out, n = {"in": [], "out": [], "hold": [], "lead": 0, "tail": 0}, 0
    for ph in ("in", "out", "hold"):
        for _, _, b in v[ph]:
            n += 1
            out[ph].append(dict(b, id=n))
    return out


def _under(plan, w, feat, b, name, sid, f0, f1, recs, order, add):
    """Behind the content: above the shot's background layer, else below every track. Tracks run shot after shot, so a
    block over several shots is cut at the shot starts; "lead" keeps its clock and keys running."""
    F = plan.F
    cuts = []
    for s in plan.p["shots"]:
        if sid is not None and s["id"] != sid:
            continue
        a, z = max(f0, s["_f0"]), min(f1, s["_f1"])
        if z <= a:
            continue
        bg = [r for r in recs if r.bg and not r.aux and r.sid == s["id"] and round(r.c0 * F) < z and round(r.c1 * F) > a]
        ref = {"lid": max(bg, key=lambda r: order[r.lid]).lid} if bg else {"under": True}
        if cuts and cuts[-1][2] == ref == {"under": True} and cuts[-1][1] == a:
            cuts[-1][1] = z
        else:
            cuts.append([a, z, ref])
    if not cuts:
        fail(plan, f"{w}: \"under\" works inside {'its shot' if sid else 'the shots'}; f{f0}-f{f1} is outside")
        return "under"
    if feat.kind == "effect" and any("lid" not in c[2] for c in cuts):
        fail(plan, f"{w}: {feat.key} is an effect: \"under\" changes the background layer, and the shot has none (\"bg\": true)")
    if len(cuts) > 1 and feat.history:
        warn(plan, f"{w}: {feat.key} reads earlier frames; its history starts again at each cut")
    for a, z, ref in cuts:
        c = copy.deepcopy(b)
        c["start"], c["duration"] = P.down(a / F), round((z - a) / F, 9)
        if a > f0:
            c["lead"] = round((a - f0) / F, 9)
        add(c, name, ref, False)
    if any((r.L.get("_glass") or {}).get("mode") == "matte" for r in recs if sid in (None, r.sid)):
        warn(plan, f"{w}: a glass card shows the background layer, not the mod under it; use a background layer or leave the glass out")
    return "under" + (f" (cut into {len(cuts)})" if len(cuts) > 1 else "")


def _order_warn(plan, w, last, g, specs, recs, order, f0, f1, spc):
    """AstraCut sorts world layers by depth, but never across an effect: layers on tracks above the block then always
    draw over the ones below it."""
    if last.screen:
        return
    inside = {r.lid for r in _members(specs, g, spc().by)} if g is not None else {last.lid}
    cut = max(order[x] for x in inside)
    world = [r for r in recs if not r.screen and not r.aux and not r.bg and r.wsize and r.lid not in inside]
    low = [r for r in world if order[r.lid] < cut] + [last]
    high = [r for r in world if order[r.lid] > cut and r.kind != "text"]
    for f in range(f0, f1, 6):
        t = f / plan.F
        live = lambda r: r.c0 <= t < r.c1 and r.val("opacity", t) >= 0.3      # noqa: E731
        hi = [(r, P.draw_depth(plan, r, f), screen_quad(plan, r, f)) for r in high if live(r)]
        for a in low if hi else []:
            if not live(a):
                continue
            da, qa = P.draw_depth(plan, a, f), screen_quad(plan, a, f)
            for r, d, q in hi:
                if qa is None or q is None or d <= da + 1e-6:
                    continue
                (ax, ay), (bx, by) = zip(*qa), zip(*q)
                if min(max(ax), max(bx)) - max(min(ax), min(bx)) > 8 and min(max(ay), max(by)) - max(min(ay), min(by)) > 8:
                    warn(plan, f"{w}: the block separates the depth order: {a.lid} is nearer than {r.lid} but now draws under it "
                               f"(f{f}). List {r.id} before {a.id}, or put the mod inside the group")
                    return


def _join(plan, shot, recs, specs, top, spc):
    j, sid, cut = shot["join"], shot["id"], shot["_f0"]
    w = f"shot {sid} join"
    if not fields(plan, j, JOIN_ITEM, w):
        return None
    feat = feature(plan, j.get("mod"), w, ("transition",))
    if feat is None:
        return None
    params = params_of(plan, feat, j, w)
    prev = next((s for s in plan.p["shots"] if s["_f1"] == cut and s is not shot), None)
    if prev is None:
        return fail(plan, f"{w}: no shot ends on f{cut}")
    F, sides = plan.F, []
    for s, at in ((prev, cut - 1), (shot, cut)):
        items = {}
        for r in recs:
            if round(r.c0 * F) <= at < round(r.c1 * F):
                g = top(r.lid)
                items[("group", specs[g]["key"], specs[g]["name"]) if g is not None else ("lid", r.lid, r.lid)] = (r, g)
        sides.append(items)
    d = max(2, plan.fr(plan.t(j.get("dur", feat.dur or 0.5))))
    d += d % 2                                          # half of it lies on each side of the cut: whole frames only
    bad = None
    if any(len(s) != 1 for s in sides):
        bad = " and ".join(f"f{at} has {len(s)} ({', '.join(k[2] for k in list(s)[:5])}{' …' if len(s) > 5 else ''})"
                           for s, at in zip(sides, (cut - 1, cut)) if len(s) != 1)
    elif any(k[0] == "lid" and r.kind == "text" for s in sides for k, (r, _) in s.items()):
        bad = "a text layer is not a clip"
    else:
        ends = []
        for n, s in enumerate(sides):
            (k, (r, g)), = s.items()
            span = spc().span(g) if g is not None else (r.c0, r.c1)
            ends.append(round(span[1 - n] * F))
            have = round((span[1] - span[0]) * F)
            if d // 2 > have:
                warn(plan, f"{w}: the transition takes {d // 2}f of the clip {k[2]}, which is only {have}f long. Shorten \"dur\"")
        if ends != [cut, cut]:
            bad = f"the clips meet at f{ends[0]} / f{ends[1]}, not on the cut f{cut}"
    if bad:
        return fail(plan, f"{w}: a mod transition needs exactly one clip on each side of the cut; {bad}. Use a canvas effect: in shot "
                          f"{sid} \"mods\": [{{\"mod\": an effect, \"start\": \"-{d // 2}f\", \"dur\": \"{d}f\", \"keys\": {{...}}}}]")
    pa, pb = plan.cam.emitted(cut - 1), plan.cam.emitted(cut)
    if any(abs(pa[k] - pb[k]) > 2e-3 for k in pa if _num(pa[k]) and _num(pb.get(k))):
        warn(plan, f"{w}: the camera jumps on the cut, and the transition shows both shots through the camera of each frame. Give "
                   f"both shots the same camera on the cut")
    note(plan, w, feat, cut - d // 2, cut + d - d // 2, {}, "transition")
    a, b = (next(iter(s)) for s in sides)
    # 0.02 frame more: with an exact length AstraCut shows the next clip for one frame before about 1 transition in 10
    return {"a": {a[0]: a[1]}, "b": {b[0]: b[1]}, "name": feat.key, "dur": round((d + 0.02) / F, 6), "params": params}


# ---------------------------------------------------------------- run hooks (JSON pointers; headless file or live editor)
def _js(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def _ids(v, ids):
    """Blocks with "@clip:shot.layer" targets -> ids."""
    return json.loads(P.TOKEN.sub(lambda m: str(ids[m.group(2)]), _js(v)))


def group_sets(backend, g, gid, child, clip_ptr, tracks, ids, made, alloc):
    """groups.run_groups, before the group is closed: the mods of a group spec as `set` commands."""
    fx = g["fx"]
    sets = []
    if fx.get("vfx"):
        sets.append(["set", clip_ptr + "/vfx", _js(_ids(fx["vfx"], ids))])
    if not fx.get("mods"):
        return sets
    video = [t for t in tracks if t.get("kind") == "Video"]
    rows, names = [], {}
    for m in fx["mods"]:
        b, ref = dict(_ids(m["block"], ids), id=alloc()), m["ref"]
        if ref and ref.get("under"):
            full = [t for t in video if t.get("clips")]
            if full:
                b.update(above=full[-1]["id"], below_only=True)
            elif video:
                b["above"] = video[-1]["id"]
        elif ref:
            cid = int(ids[ref["lid"]]) if "lid" in ref else int(made[ref["group"]])
            b["above"] = next(t["id"] for t in tracks if any(int(c["id"]) == cid for c in t.get("clips", [])))
        rows.append(b)
        names[str(b["id"])] = m["name"]
    try:
        tn = dict(backend.get(child + "/timeline_names") or {})
    except Exception:
        tn = {}
    # next_id first: a live editor checks the project after every single command
    return sets + [["set", child + "/next_id", str(alloc())], ["set", child + "/effects", _js(rows)],
                   ["set", child + "/timeline_names", _js(dict(tn, **names))]]


def place(backend, mods, ids, first, log=print):
    """After the groups exist: the track each frame block sits on, then the mod transitions. first = id of block 0."""
    tracks = backend.get("/tracks") or []
    at = {str(c["id"]): t["id"] for t in tracks for c in t.get("clips", [])}

    def cid(ref):
        return str(ids[ref["lid"]] if "lid" in ref else ids["group:" + ref["group"]])
    if mods["place"]:
        fx = backend.get("/effects") or []
        ix = {int(b["id"]): i for i, b in enumerate(fx)}
        video = [t for t in tracks if t.get("kind") == "Video"]
        full = [t for t in video if t.get("clips")]
        sets = []
        for p in mods["place"]:
            i = ix[first + p["i"]]
            b = dict(fx[i])
            if not p["ref"].get("under"):
                b["above"] = at[cid(p["ref"])]
            elif full:
                b.update(above=full[-1]["id"], below_only=True)
            elif video:
                b["above"] = video[-1]["id"]
            sets.append(["set", f"/effects/{i}", _js(b)])
        backend.batch(sets)
        log(f"  mods: {len(sets)} frame block(s) placed between the tracks")
    for j in mods["join"]:
        a, b = cid(j["a"]), cid(j["b"])
        tracks = backend.get("/tracks") or []
        ta, tb = (next(t for t in tracks if any(str(c["id"]) == x for c in t.get("clips", []))) for x in (a, b))
        if ta is not tb:
            cb = next(c for c in tb["clips"] if str(c["id"]) == b)
            tb["clips"] = [c for c in tb["clips"] if c is not cb]
            hit = [c for c in ta["clips"] if c["start"] < cb["start"] + cb["duration"] - 1e-6
                   and c["start"] + c["duration"] > cb["start"] + 1e-6]
            if hit:
                raise RuntimeError(f"join {j['name']}: track {ta['id']} is not free after the cut")
            ta["clips"] = sorted(ta["clips"] + [cb], key=lambda c: c["start"])
            backend.batch([["set", "/tracks", _js(tracks)]])
        res = backend.batch([["add-transition", b, j["name"], f"{j['dur']:g}"]])[0]
        tid = int(res["transition"] if isinstance(res, dict) else res)
        if j["params"]:
            k = next(i for i, t in enumerate(backend.get("/mod_transitions") or []) if int(t["id"]) == tid)
            backend.batch([["set", f"/mod_transitions/{k}/effect/params", _js(_ids(j["params"], ids))]])
        log(f"  mods: transition {j['name']} on the cut at {next(c['start'] for t in tracks for c in t['clips'] if str(c['id']) == b):.3f}s")


# ---------------------------------------------------------------- check / command line
def check_hook(plan):
    """plan.py check: the mods table, and a warning when a Default Mod feature the plan needs is not installed."""
    rows = getattr(plan, "mod_rows", [])
    if rows:
        print(f"\n== mods  ({store(plan).where()})")
        for w, key, f0, f1, pl, ks, n in rows:
            print(f"  {w:<28} {key:<44} f{f0}-f{f1}  {pl}{'  keys ' + ks if ks else ''}")
            if n > 1200:
                warn(plan, f"{w}: {n} keys; use fewer moving parameters or a shorter block")
    for s in getattr(getattr(plan, "_mod_store", None), "problems", []):
        warn(plan, f"package not readable: {s}")
    used = sorted({fid for r in getattr(plan, "_all_recs", None) or [] for fid in _default_used(r)})
    if used:
        m = store(plan).mods.get(DEFAULT_MOD)
        miss = used if m is None or not m.enabled else [u for u in used if u not in m.features]
        if miss:
            warn(plan, f"Default Mod {'is not installed or turned off' if miss is used else 'has no feature ' + ', '.join(miss)} in "
                       f"{store(plan).where()}: AstraCut skips {', '.join(miss)} without a message")


def _default_used(rec):
    txt = json.dumps([b for v in (getattr(rec, "vfx", None) or {}).values() for _, _, b in v]) \
        + " ".join(w for words, _ in getattr(rec, "head", []) for w in words if DEFAULT_MOD in str(w))
    return re.findall(r'"mod": "%s", "feature": "([\w.-]+)"' % re.escape(DEFAULT_MOD), txt)


def blocked(plan):
    """run stops when a mod is missing or wrong: AstraCut would export the film without it and say nothing."""
    if getattr(plan, "mods_blocked", False):
        print("\nnot run: fix the \"FAIL mods\" lines first (AstraCut leaves such a mod out without a message)")
        return True
    return False


def _pline(d):
    k = d.get("type")
    s = f"{d['id']:<16} {k:<7}"
    if k in ("float", "int"):
        s += f" {d.get('min', '')}..{d.get('max', '')}" + (f" {d['unit']}" if isinstance(d.get("unit"), str) else "")
    if k == "choice":
        s += " " + "|".join(o["id"] for o in d.get("options") or [])
    s += f"  default {json.dumps(d.get('default'), ensure_ascii=False)}"
    return s + ("" if k in ("float", "int", "bool") and d.get("keyframes") is not False else "  (no keys)")


def list_mods(st, pat=None):
    print("mods folder: " + st.where())
    for m in sorted(st.mods.values(), key=lambda m: m.id):
        fs = [f for f in m.features.values() if f.kind not in ("command", "panel")]
        hit = [f for f in fs if pat and (pat in f.key or pat == m.id)]
        if pat and not hit:
            continue
        print(f"\n{m.id} {m.version}  \"{m.name}\"{'' if m.enabled else '  TURNED OFF'}  {m.path}")
        if not pat and len(fs) > 40:
            kinds = {}
            for f in fs:
                kinds[f.kind] = kinds.get(f.kind, 0) + 1
            print("  " + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items())) + f"  (list: plan.py mods {m.id})")
            continue
        detail = pat and len(hit) <= 12
        for f in sorted(hit if pat else fs, key=lambda f: (f.kind, f.id)):
            extra = [f"phases {'/'.join(f.phases)}"] if f.kind in ("text-effect", "animation") else []
            extra += ["output-alpha"] if ALPHA_TAG in f.tags else []
            extra += ["reads earlier frames"] if f.history else []
            print(f"  {f.kind:<12} {f.key}  \"{f.name}\"{'  [' + ', '.join(extra) + ']' if extra else ''}"
                  + ("" if detail else "  (" + ", ".join(f.params) + ")"))
            for d in f.params.values() if detail else []:
                print("      " + _pline(d))
    for s in st.problems:
        print("not readable: " + s)


def needed(p):
    """[(name, where)] of every mod feature written in a plan."""
    out = []

    def put(items, w):
        for i, it in enumerate(items if isinstance(items, list) else [items] if items else []):
            if isinstance(it, dict) and it.get("mod"):
                out.append((str(it["mod"]), f"{w}[{i}]"))

    def rigs(d, w):
        for n, r in (d or {}).items():
            if isinstance(r, dict):
                put(r.get("mods"), f"{w}rig {n} mods")
                put(r.get("vfx"), f"{w}rig {n} vfx")
    put(p.get("mods"), "mods")
    rigs(p.get("rigs"), "")
    for s in p.get("shots") or []:
        w = f"shot {s.get('id')} "
        put(s.get("mods"), w + "mods")
        rigs(s.get("rigs"), w)
        if isinstance(s.get("join"), dict) and s["join"].get("mod"):      # {"carry": ...} names how the cut is carried, no mod
            out.append((str(s["join"]["mod"]), w + "join"))
        for L in s.get("layers") or []:
            put(L.get("vfx"), f"{w}{L.get('id')} vfx")
            an = L.get("anim")
            for ph, v in an.items() if isinstance(an, dict) else []:
                if isinstance(v, dict) and v.get("mod"):
                    n = str(v["mod"])
                    out.append((n if "/" in n else f"{DEFAULT_MOD}/{n}", f"{w}{L.get('id')} anim.{ph}"))
                if isinstance(v, dict) and "range" in v:
                    out.append((f"{DEFAULT_MOD}/text-range-animator", f"{w}{L.get('id')} anim.{ph}"))
                if isinstance(v, dict) and v.get("blur"):
                    out.append((f"{DEFAULT_MOD}/legacy-blur", f"{w}{L.get('id')} anim.{ph}"))
            if L.get("kind") == "text" and (an == "rise-blur" or isinstance(L.get("blur"), list)):
                out.append((f"{DEFAULT_MOD}/legacy-blur", f"{w}{L.get('id')} blur"))
    return out


def _ver(v):
    """"1.10.0" -> (1, 10, 0); a part that is not a number counts as 0."""
    return tuple(int(x) if x.isdigit() else 0 for x in re.split(r"[.+-]", str(v))[:3])


def install(ids, folder, dry=False):
    """Copy the packages of assets/mods into the editor's mods folder. AstraCut (open or not) unpacks an .acmod it finds
    there into a folder named by the id and replaces an older one. A version that is the same or newer is left alone."""
    ship, have = Store([SHIPPED]), Store([folder])
    unknown = [i for i in ids if i not in ship.mods]
    for i in unknown:
        print(f"  not shipped      {i}{like(i, ship.mods)}; shipped: {', '.join(sorted(ship.mods))}")
    bad = len(unknown)
    print(f"mods folder: {os.path.abspath(folder)}{'  (dry run)' if dry else ''}")
    for m in sorted(ship.mods.values(), key=lambda m: m.id):
        if ids and m.id not in ids:
            continue
        old = have.mods.get(m.id)
        off = "" if old is None or old.enabled else "  TURNED OFF in the editor: turn it on there"
        if old is not None and _ver(old.version) >= _ver(m.version):
            print(f"  {'kept' if _ver(old.version) == _ver(m.version) else 'kept (newer)':<16} {m.id} {old.version}{off}")
            continue
        if old is not None and os.path.normcase(os.path.abspath(old.path)) != os.path.normcase(os.path.abspath(os.path.join(folder, m.id))) \
                and os.path.isdir(old.path):
            bad += 1                                    # a link to somebody's working folder: AstraCut refuses a second copy
            print(f"  NOT INSTALLED    {m.id}: {old.version} is linked from {old.path}. Remove the link in the editor first")
            continue
        if not dry:
            os.makedirs(folder, exist_ok=True)
            name = os.path.basename(old.path) if old is not None and os.path.isfile(old.path) else os.path.basename(m.path)
            tmp = os.path.join(folder, f".{os.path.basename(m.path)}.part")      # AstraCut skips names with a dot in front
            shutil.copyfile(m.path, tmp)
            os.replace(tmp, os.path.join(folder, name))
        word = ("installed" if old is None else "updated") if not dry else ("would install" if old is None else "would update")
        print(f"  {word:<16} {m.id} {old.version + ' -> ' if old else ''}{m.version}{off}")
    return 1 if bad else 0


def command(argv):
    """plan.py mods [NAME] [--dir DIR] | --need PLAN.json | --install [ID ...] [--dir DIR] [--dry]: what is installed /
    what a plan needs (exit 1 if missing) / put the packs of assets/mods into the editor's mods folder."""
    rest = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] not in ("--dir", "--need"))]
    dirs = [argv[argv.index("--dir") + 1]] if "--dir" in argv else [editor_dir()]
    if "--install" in argv:
        return install(rest, dirs[0], "--dry" in argv)
    if "--need" not in argv:
        st = Store(dirs)
        list_mods(st, rest[0] if rest else None)
        return 0 if st.mods else 1
    path = argv[argv.index("--need") + 1]
    with open(path, encoding="utf-8") as f:
        p = json.load(f)
    if p.get("mods_dir"):
        dirs.append(os.path.join(os.path.dirname(os.path.abspath(path)), p["mods_dir"]))
    st, bad, seen = Store(dirs), 0, {}
    for n, w in needed(p):
        seen.setdefault(n, []).append(w)
    print(f"{path}: {len(seen)} mod feature(s); folder: {st.where()}")
    for n, ws in seen.items():
        mid, _, fid = n.partition("/")
        m = st.mods.get(mid)
        s = ("MISSING mod" if m is None else "TURNED OFF" if not m.enabled else
             "MISSING feature" if fid not in m.features else f"ok {m.version}")
        bad += not s.startswith("ok")
        print(f"  {s:<16} {n}   {', '.join(ws[:4])}{' …' if len(ws) > 4 else ''}")
    return 1 if bad else 0
