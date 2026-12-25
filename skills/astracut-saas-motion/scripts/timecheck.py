"""timecheck.py: times in a saved AstraCut project that lose a frame or stop it from loading.

  python -X utf8 timecheck.py PROJECT.starcut.json      exit 1 when something is wrong

Looks at every level (groups inside groups):
  start     a picture clip or text whose start was rounded up past its own frame (946/60 -> 15.766667): it is not drawn on that
            frame, so the film shows one empty frame. Write frame / fps unrounded
  overlap   two clips on one track that overlap, even by a rounding error. Duration = end - start of the exact times
  key       a key after the end of its clip, text or effect
  scale     a clip, text or key smaller than 0.01 or larger than 100: the editor refuses the project ("Invalid clip 46"). End a
            shrinking thing at 2 % and then let it end
  before    a clip or text that starts before frame 0: the editor refuses the project
  depth     a position z outside -4..4: the editor refuses the project (3413 px on a canvas 1920 wide)
plan.py run looks at its own project with check(); use the command for projects made with film.py or by hand."""
import json
import sys


def levels(p, name=""):
    """(name, project) of the film and of every group in it."""
    yield name or "film", p
    names = {a.get("id"): a.get("name") for a in p.get("assets") or []}
    for c in p.get("compounds") or []:
        n = names.get(c.get("asset_id")) or f"group {c.get('asset_id')}"
        yield from levels(c.get("contents") or {}, f"{name} > {n}" if name else n)


def check(p):
    """[(kind, text)]"""
    out = []
    for lv, d in levels(p):
        fps = float(d.get("fps") or 60)
        nm = {a.get("id"): a.get("name") for a in d.get("assets") or []}

        def size(o, what):
            v = [o.get("scale")] + [k.get("scale") for k in o.get("keyframes") or [] if isinstance(k, dict)]
            v = [x for x in v if x is not None and not 0.01 <= x <= 100]
            if v:
                out.append(("scale", f"{lv}: {what} has scale {min(v):.4g} (the editor takes 0.01 to 100)"))

        def one(o, what, seen=True):
            s, dur = float(o.get("start") or 0), float(o.get("duration") or 0)
            f = round(s * fps)
            if seen and 1e-9 < s - f / fps < 0.01 / fps:
                out.append(("start", f"{lv}: {what} starts {s!r}, after its frame f{f} ({f / fps!r}): f{f} is empty"))
            if s < 0:
                out.append(("before", f"{lv}: {what} starts at f{s * fps:.0f}, before the film (the editor refuses the project)"))
            ks = o.get("keyframes") or []
            zs = [q.get("position_z") for q in [o] + (ks if isinstance(ks, list) else []) if isinstance(q, dict) and q.get("position_z") is not None]
            if zs and max(map(abs, zs)) > 4:
                out.append(("depth", f"{lv}: {what} has position z {max(zs, key=abs):.2f} (the editor takes -4 to 4)"))
            for n, rows in ks.items() if isinstance(ks, dict) else [("", ks)]:
                late = [k["time"] for k in rows if isinstance(k, dict) and k.get("time", 0) > dur + 1e-6]
                if late:
                    out.append(("key", f"{lv}: {what} has {len(late)} key(s){' of ' + n if n else ''} after its end "
                                       f"(f{late[-1] * fps:.2f} of f{dur * fps:.2f})"))
        for t in d.get("tracks") or []:
            cs = sorted(t.get("clips") or [], key=lambda c: c["start"])
            for c in cs:
                what = f"clip {nm.get(c.get('asset_id')) or c.get('id')} (track {t.get('name') or t.get('id')})"
                one(c, what, t.get("kind") != "Audio")
                if t.get("kind") != "Audio":
                    size(c, what)
            for a, b in zip(cs, cs[1:]):
                if a["start"] + a["duration"] > b["start"]:
                    out.append(("overlap", f"{lv}: on track {t.get('name') or t.get('id')} {nm.get(a.get('asset_id'))} ends "
                                           f"{(a['start'] + a['duration'] - b['start']) * fps:.2g}f after {nm.get(b.get('asset_id'))} starts"))
        for o in d.get("overlays") or []:
            one(o, f"text {str(o.get('text'))[:30]!r}")
            size(o, f"text {str(o.get('text'))[:30]!r}")
        for e in d.get("effects") or []:
            m = (e.get("source") or {}).get("Mod") or {} if isinstance(e.get("source"), dict) else {}
            one(e, f"effect {m.get('mod', '')}/{m.get('feature', '')}" if m else f"effect {e.get('id')}")
    return out


def main(argv):
    if len(argv) != 1 or argv[0].startswith("-"):
        print(__doc__)
        return 2
    with open(argv[0], encoding="utf-8-sig") as f:
        bad = check(json.load(f))
    for k, s in bad:
        print(f"FAIL {k}: {s}")
    print(f"{argv[0]}: {len(bad)} time fault(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
