"""Assemble, validate and package the six AstraCut packs of this skill.

python -X utf8 build.py [light material line type joins motif | mod id ...] [--check] [--pack] [--exe PATH] [--out DIR]

src/<mod id>/pack.py   features and parameters (Python data; packs with a NOTE use the helpers below)
src/<mod id>/*.glsl    shaders; "//! include x.glsl" takes src/_shared/x.glsl in, "//#include x.glsl" a file of the same pack
src/<mod id>/*.rhai    the script; packs with a NOTE get src/_shared/shared.rhai in front of main.rhai
DIR/<mod id>/          the result (--out DIR; without it a folder "astracut-mod-build" in the temp folder): manifest.json, scripts, icon.png. Works as an installed mod:
                       run the editor with STARCUT_MODS_DIR = that folder
--check asks the editor's own validator (it compiles the shaders and the script). --pack checks, then writes
<mod id>-<version>.acmod beside this file. --folder DIR checks (and with --pack packages, beside DIR) one finished mod folder
that did not come from src/. Raise VERSION in pack.py first: an installed copy with the same version is kept."""
import glob, json, os, re, shutil, subprocess, sys, zipfile, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src")
OUT = os.path.join(tempfile.gettempdir(), "astracut-mod-build")
PACKS = {m.rsplit(".", 1)[-1]: m for m in sorted(os.listdir(SRC)) if os.path.isfile(os.path.join(SRC, m, "pack.py"))}


# words of the script language: "p.print" does not compile
RESERVED = set("print debug type_of eval call curry this fn is_def_var is_def_fn var static shared goto match case public protected new use with is module "
               "package super thread spawn go await async sync yield default void null nil true false let const if else switch do while until loop for in "
               "continue break return throw try catch private import export as".split())


def find_exe():
    c = [os.environ["ASTRACUT_EXE"]] if os.environ.get("ASTRACUT_EXE") else \
        glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "AstraCut", "MCP", "bin", "live-*", "starcut.exe"))
    if not c: sys.exit("starcut.exe not found: set ASTRACUT_EXE or give --exe PATH")
    return max(c, key=os.path.getmtime)


def hexa(h):
    h = h.lstrip("#")
    return [round(int(h[i:i + 2], 16) / 255, 4) for i in (0, 2, 4)] + [round(int(h[6:8], 16) / 255, 4) if len(h) == 8 else 1.0]


def F(id, name, d, lo, hi, unit=None, group=None, when=None, step=None, note=None):
    """A number that can be keyed. when = (param, value): shown only then."""
    p = dict(id=id, name=name, type="float", default=float(d), min=float(lo), max=float(hi))
    if unit: p["unit"] = {"px": "pixels", "%": "percent", "deg": "degrees", "s": "seconds", "x": "multiplier"}[unit]
    if step: p["step"] = float(step)
    return more(p, group, when, note)


def I(id, name, d, lo, hi, group=None, when=None, note=None):
    return more(dict(id=id, name=name, type="int", default=d, min=lo, max=hi, keyframes=False), group, when, note)


def C(id, name, d, group=None, when=None, note=None):
    return more(dict(id=id, name=name, type="color", default=hexa(d)), group, when, note)


def B(id, name, d, group=None, when=None, note=None):
    return more(dict(id=id, name=name, type="bool", default=d), group, when, note)


def E(id, name, d, options, group=None, when=None, note=None):
    return more(dict(id=id, name=name, type="choice", default=d, options=[dict(id=a, name=b) for a, b in options]), group, when, note)


def more(p, group, when, note):
    if note: p["description"] = note
    if group: p["group"] = group
    if when: p["visible_if"] = dict(param=when[0], equals=when[1])
    return p


def grain(d, rate=24.0):
    return [F("grain", "Grain", d, 0, 0.2, "%", "Grain", step=0.001, note="Strength of the film grain. 1 to 2 % also hides bands."),
            F("grain_rate", "Grain pictures a second", rate, 0, 60, None, "Grain", note="0 holds one grain picture, as in a still photograph.")]


def card(w, h, corner, tilt=True):
    """Where the card is: a plan bakes its screen path into these. tilt: it may also be given by its four corners."""
    g, box, corners = "Card", ("place", "box") if tilt else None, ("place", "corners")
    r = [E("place", "Placement", "box", [("box", "Centre and size"), ("corners", "Four corners")], g, note="Four corners follows a tilted card.")] if tilt else []
    r += [F("center_x", "Centre X", 0.5, -2, 3, "%", g, box, .0001), F("center_y", "Centre Y", 0.5, -2, 3, "%", g, box, .0001),
          F("width", "Width", w, 1, 16000, "px", g), F("height", "Height", h, 1, 16000, "px", g),
          F("corner", "Corner radius", corner, 0, 4000, "px", g), F("angle", "Turn", 0, -360, 360, "deg", g, box)]
    if tilt:
        for k, n, v in (("tl", "Top left", (.25, .25)), ("tr", "Top right", (.75, .25)), ("br", "Bottom right", (.75, .75)), ("bl", "Bottom left", (.25, .75))):
            r += [F(f"{k}_{a}", f"{n} {a.upper()}", v[i], -4, 5, "%", g, corners, .0001) for i, a in enumerate("xy")]
    return r


def P(id, shader, inputs, scale=None, fmt=None, fixed=None):
    """One pass. inputs: "name", ("name", "pass:x") or ("name", "pass:x", {"filter": "nearest"})."""
    r = dict(id=id, type="shader", shader=shader, inputs=[
        dict(name=i, source=i) if isinstance(i, str) else dict(name=i[0], source=i[1], **(i[2] if len(i) > 2 else {})) for i in inputs])
    if scale: r["size"] = dict(scale=scale)
    if fixed: r["size"] = dict(fixed=fixed)
    if fmt: r["format"] = fmt
    return r


def feature(id, kind, name, note, params, passes, category, tags=None, seconds=4.0):
    f = dict(id=id, kind=kind, name=name, description=note, category=category, default_duration=seconds, params=params, render=dict(passes=passes))
    if tags: f["tags"] = tags
    return f


def read(*p):
    with open(os.path.join(SRC, *p), encoding="utf-8") as f: return f.read()


def shader(mod, name, seen=()):
    text = re.sub(r"^//! include (\S+)\n", lambda m: read("_shared", m[1]), read(mod, name), flags=re.M)
    return re.sub(r"^//#include\s+(\S+)\s*$", lambda m: "" if m[1] in seen else shader(mod, m[1], (*seen, m[1])), text, flags=re.M)


def lean(glsl):
    """Shaders live in JSON: drop blank lines."""
    return "\n".join(line.rstrip() for line in glsl.splitlines() if line.strip()) + "\n"


def build(mod):
    scope = {k: v for k, v in globals().items() if not k.startswith("__")}
    exec(compile(read(mod, "pack.py"), mod + "/pack.py", "exec"), scope)
    features = scope["FEATURES"]
    used = {p["shader"] for f in features for p in f.get("render", {}).get("passes", [])}
    helped = "NOTE" in scope
    if helped:
        man = dict(schema=1, runtime="rhai", id=mod, name=scope["NAME"], version=scope["VERSION"], api="^0.1", abi=1,
                   description=scope["NOTE"], license="MIT", features=features, shaders={s: shader(mod, s) for s in sorted(used)})
        scripts = {"main.rhai": read("_shared", "shared.rhai") + read(mod, "main.rhai")}
    else:
        man = dict(schema=1, runtime="rhai", id=mod, name=scope["NAME"], description=scope["DESCRIPTION"], version=scope["VERSION"], api="^0.1", abi=1,
                   features=features, shaders={s: lean(shader(mod, s)) for s in sorted(used)})
        scripts = {n: read(mod, n) for n in sorted(os.listdir(os.path.join(SRC, mod))) if n.endswith(".rhai")}
    for f in features:
        ids = [p["id"] for p in f["params"]]
        assert len(ids) == len(set(ids)), (f["id"], "parameter twice")
        bad = [i for i in ids if i == "strength" or i.startswith("mask") or i.lower() in RESERVED]
        assert not bad, (f["id"], "reserved parameter name", bad)
    if helped: feeds(man, scripts["main.rhai"])
    out = os.path.join(OUT, mod)
    if os.path.isfile(os.path.join(out, "manifest.json")): shutil.rmtree(out)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8", newline="\n") as f: json.dump(man, f, ensure_ascii=False, indent=1)
    for n, text in scripts.items():
        with open(os.path.join(out, n), "w", encoding="utf-8", newline="\n") as f: f.write(text)
    scope["icon"]().save(os.path.join(out, "icon.png"))
    return man


def feeds(man, script):
    """A uniform nobody sets is silently 0, a parameter nobody reads silently does nothing: refuse both."""
    given = set(re.findall(r"\b(?:u|out)\.(\w+)\s*=(?!=)", script)) | set(re.findall(r"\b(\w+)\s*:", script))
    for f in man["features"]:
        ids = {p["id"] for p in f["params"]}
        code = "\n".join(man["shaders"][p["shader"]] for p in f["render"]["passes"])
        code = re.sub(r"//.*", "", code)
        wants = set(re.findall(r"^\s*uniform\s+\w+\s+(\w+)", code, re.M))
        lost = wants - ids - given
        idle = {i for i in ids - wants if not re.search(r"\bp\." + i + r"\b", script)}
        assert not lost and not idle, (man["id"], f["id"], "uniforms without a value", sorted(lost), "parameters without a use", sorted(idle))


def check(mods, exe, root=None, env=None):
    msgs = [dict(id=1, method="initialize", params=dict(protocolVersion="2025-06-18", capabilities={}, clientInfo=dict(name="build", version="1"))),
            dict(method="notifications/initialized")]
    msgs += [dict(id=i + 2, method="tools/call", params=dict(name="mod_validate", arguments=dict(mod_id=m))) for i, m in enumerate(mods)]
    r = subprocess.run([exe, "--mods-mcp", "--workspace", root or OUT], input="".join(json.dumps(dict(jsonrpc="2.0", **m)) + "\n" for m in msgs),
                       capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
    back = {}
    for line in r.stdout.splitlines():
        try: j = json.loads(line); back[j.get("id")] = j
        except ValueError: pass
    good = True
    for i, m in enumerate(mods):
        res = (back.get(i + 2) or {}).get("result") or back.get(i + 2) or {}
        text = (res.get("content") or [{}])[0].get("text", str(res))
        bad = res.get("isError", not res) or '"valid": false' in text or '"valid":false' in text
        good &= not bad
        print(m, "ERROR " + text[:3000] if bad else "valid")
    return good


def pack(mod, version, root=None, to=HERE):
    out, src = os.path.join(to, f"{mod}-{version}.acmod"), os.path.join(root or OUT, mod)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n in ("manifest.json", *sorted(n for n in os.listdir(src) if n.endswith(".rhai")), "icon.png"):
            info = zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0)); info.compress_type = zipfile.ZIP_DEFLATED
            with open(os.path.join(src, n), "rb") as f: z.writestr(info, f.read())
    print("packed", out, os.path.getsize(out), "bytes")


if __name__ == "__main__":
    a = sys.argv[1:]
    exe = a[a.index("--exe") + 1] if "--exe" in a else None
    if "--folder" in a:
        root, mod = os.path.split(os.path.abspath(a[a.index("--folder") + 1]))
        if not check([mod], exe or find_exe(), root): sys.exit(1)
        if "--pack" in a:
            with open(os.path.join(root, mod, "manifest.json"), encoding="utf-8") as f: pack(mod, json.load(f)["version"], root, root)
        sys.exit()
    if "--out" in a: OUT = os.path.abspath(a[a.index("--out") + 1])
    mods = [m for k, m in PACKS.items() if k in a or m in a] or list(PACKS.values())
    versions = {}
    for m in mods:
        man = build(m); versions[m] = man["version"]; print("built", m, man["version"], [f["id"] for f in man["features"]])
    if "--check" in a or "--pack" in a:
        if not check(mods, exe or find_exe()): sys.exit(1)
    if "--pack" in a:
        for m in mods: pack(m, versions[m])
