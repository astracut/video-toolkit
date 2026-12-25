"""splitproxy.py: planned split proxy + piece / layer / cost checks for `plan.py check` (spec gap2/spec REPORT
§2.3, §2.4, §2.6, §4.5, §4.8). numpy only; reads the records compile_plan() leaves on the Plan (plan.recs, plan.cam).

  python -X utf8 splitproxy.py PLAN.json [--json OUT.json]    # compile in check mode, print the proxy + warnings
  plan.py check calls check_hook(plan) once (after the motion budget) and prints the same section.
  motioncheck.py split VIDEO --plan PLAN.json calls plan_timeline(PLAN) for the measured / proxy ratios.

Planned piece timeline (every layer except backgrounds and hidden helpers):
  piece  = one planned motion: entrance (in / in-fade), key, exit (out / out-fade), reveal (also "draw" on png/ui),
           text anim in/out (range animator: one piece per grapheme / word / line, own group), sweep, shape draw /
           paint, grow, counter roll (first to last value change; v3 counter3
           pieces each count), life loop (assemble.build_life keys after piece["loops"][*].t: one live piece per run of
           back-to-back keys, gaps <= 2 f, plus an alive window to the clip end for "no onset" / "dead end card"),
           hard cut-in / cut-out (clip starts / ends inside its shot without a planned motion there: 2 f).
           Keys slower than 2 px/f at 1920 / 60 fps with no opacity flip are drifts: the metric's per-cell shift
           slack absorbs them, so they are not pieces.
  group  = rec.piece["group"] of an assemble part > layer "group" > counter id > layer id (split words: one group
           per word); always per shot. family (for "same timing") = group, but split words share their text layer.
  onset  = a piece start >= 4 f after the previous piece start of the same group (spec §2.3, proxycal.py).
  concurrency(f) = number of groups with a piece in motion at frame f; no-motion = share of frames with none.
The table is a report. Professional films start 0.5-8 things a second and rest for a quarter of their time, so a low number
is not a fault. Only a shot with "kind": "montage" is held to targets: onsets/s >= 12 (>= 10 when every piece is text),
concurrency >= 3.0, share >= 3 >= 0.5, planned no-motion <= 0.10. Render / proxy = 0.38 onsets/s, 0.32 concurrency, 0.12
share >= 3 [M, one clip]; motioncheck.py split --plan prints measured / proxy.

Warnings (WARN unless noted; FAIL lines go to plan.fails and to plan.warn as "FAIL ...", like camlib.camera_checks):
  glued hero S.ID: N baked items     largest ui layer of a shot >= 1.5 s (or "hero": true) bakes >= 6 icon / label /
                                     value / image items and has no "assemble" (result glimpses <= 60 f exempt)
  split proxy S: ...                 montage shots only: targets above (shots >= 30 f)
  no onset S fA-fB                   montage shots only: > 30 f without a piece start and without a live loop
  stagger hidden S fA-fB             siblings < 4 f apart or pieces < 60x60 px start while the camera > 30 %W/s
  cam over build S fA-fB V %W/s      camera > 15 %W/s while >= 3 groups move (C-14; FAIL > 30)
  thin lanes S fA-fB (D s)           montage shots >= 2 s only: planned concurrency <= 2 for > 0.6 s, frames with the
                                     camera > 15 %W/s left out (C-14 keeps those calm)
  big pop LAYER fN                   a layer > 8 % of the frame (body box: PNG alpha > 50 %) reaches full opacity in
                                     < 6 f (60 fps) with no scale / slide of its own (< 16 px, < 4 %), or with a
                                     luminance contrast jump >= 0.45 vs the shot bg base even while it moves; entrances
                                     on the shot's cut frame, assemble stage cross-fades and faint tints (< 0.06) exempt
  layers S peak N / shot mean M      visible layers per frame of shot S: peak > 36
  layers video mean M > 18           visible layers per frame over all shots: mean > 18
  part padding FILE                  a src PNG whose alpha bbox is < 50 % of its area (uncropped parts cost ~3.8x)
  INFO est export X s/f              0.04 + 0.04 L + 0.03 masked per frame with lens shutter > 0 (layer terms halved
                                     without shutter); tools §7.2: v2 0.31 s/f measured
Camera speed for the two camera rules: plan.cam_corner_speed(plan) (camlib.screen_motion corner, %W/s per frame, NaN
on cuts = 0); without it, a bound from the motion budget series (pan + 0.574 zoom + 1.0 roll); else the rules skip.
"""
import json
import math
import os
import sys

import numpy as np

ONSET_MIN_F = 4           # onsets of one group closer than this merge (split.py resolves >= 4 f staggers)
DRIFT_PX_F = 2.0          # key moves slower than this (px/f at 1920, 60 fps) with no opacity flip are not pieces
CUTIN_F = 2               # a hard cut-in / cut-out counts as a 2 f piece
TARGET = dict(onsets_ui=12.0, onsets_type=10.0, conc=3.0, ge3=0.5, no_motion=0.10)
CALIB = dict(onsets_per_s=0.38, conc_mean=0.32, conc_ge3=0.12)     # render / proxy on cost_A [M spec C7]
NO_ONSET_F = 30
HIDDEN_CAM, BUILD_CAM_WARN, BUILD_CAM_FAIL = 30.0, 15.0, 30.0
LEGIBLE_AREA = 60 * 60    # px^2 at 1920: one analysis cell of the split metric
# thin lanes: a run of planned concurrency <= THIN["conc"] longer than THIN["s"] in a shot >= THIN["shot_s"]. 3 planned
# groups x 0.32 (CALIB) ~ 0.96 rendered. Montage shots only.
THIN = dict(conc=2, s=0.6, shot_s=2.0)                 # frames with the camera > BUILD_CAM_WARN are not thin
# big pop: a layer > POP["area"] of the frame whose entrance reaches full opacity in < POP["fast_f"] frames (60 fps) with
# no scale / slide of its own (< POP["disp_px"] px at 1920 and < POP["scale"]), or with a luminance contrast jump
# >= POP["contrast"] against the shot background even when it moves; entrances on the shot's cut frame and assemble
# stage cross-fades (a swap over identical parts) are exempt, near-invisible tints (contrast < POP["faint"]) too.
POP = dict(area=0.08, fast_f=6, disp_px=16.0, scale=0.04, contrast=0.45, faint=0.06)
LAYERS_PEAK, LAYERS_MEAN = 36, 18
COST = dict(base=0.04, layer=0.04, masked=0.03)
HERO_MIN_ITEMS, HERO_MIN_SHOT_F60, GLIMPSE_F60 = 6, 90, 60
PAD_MIN = 0.5
# ui item types that are content (icon / label / value / image); kpi = label + value + delta
HERO_ITEM = {"text": 1, "icon": 1, "app_icon": 1, "image": 1, "avatar": 1, "badge": 1, "kpi": 3, "bars": 1, "bar_chart": 1,
             "area_chart": 1, "line": 1, "sparkline": 1, "donut": 1, "progress_ring": 1, "progress": 1, "checkbox": 1,
             "toggle": 1, "tabs": 1, "input": 1, "toast": 3, "kanban_col": 1}
NOT_HERO_TYPES = {"bg", "glow", "ribbon", "noise", "lut", "bokeh", "sparkle", "cursor", "ring"}


# ------------------------------------------------------------------ helpers
def _ft(plan, v, default=0.0):
    """plan time value (s or 'Nf') -> seconds."""
    if v is None:
        return default
    return plan.t(v)


def _ease_key(e):
    return json.dumps(e) if e is not None else "linear"


def _size1920(plan, rec):
    ws = getattr(rec, "wsize", None)
    if not ws:
        return None
    k = 1920.0 / plan.W
    comp = getattr(rec, "comp", 1.0) or 1.0
    return ws[0] * comp * k, ws[1] * comp * k


def _piece_spec(rec):
    pc = getattr(rec, "piece", None)
    if not isinstance(pc, dict):
        pc = rec.L.get("piece") if isinstance(rec.L.get("piece"), dict) else rec.L.get("_piece")
    return pc if isinstance(pc, dict) else None


def _group_family(rec):
    pc = _piece_spec(rec)
    if pc and pc.get("group"):
        return str(pc["group"]), str(pc["group"])
    if rec.L.get("group"):
        return str(rec.L["group"]), str(rec.L["group"])
    if "_ctr" in rec.L:
        g = str(rec.L["_ctr"].get("id", rec.id))
        return g, g
    if "_word" in rec.L:
        return str(rec.id), str(rec.id).rsplit(".", 1)[0]
    return str(rec.id), str(rec.id)


KEY_CH = {"dx": "position_x", "x": "position_x", "dy": "position_y", "y": "position_y", "scale": "scale",
          "z": "position_z", "rx": "pitch", "ry": "yaw", "rot": "rotation", "opacity": "opacity"}


def _disp_1920(plan, rec, ts, te, keys=None):
    """approximate on-screen displacement (px at 1920) and opacity change of a layer between ts and te, over the
    channels a key moves (keys = the key's "to" dict; None = every channel)."""
    chs = None if keys is None else {KEY_CH[k] for k in keys if k in KEY_CH}
    k = 1920.0 / plan.W
    comp = getattr(rec, "comp", 1.0) or 1.0
    sz = _size1920(plan, rec) or (200.0, 100.0)
    R = max(sz) / 2

    def v(ch, t):
        if chs is not None and ch not in chs:
            return 0.0
        try:
            return float(rec.val(ch, t))
        except Exception:
            return 0.0
    dx = (v("position_x", te) - v("position_x", ts)) * plan.W / 2 * comp * k
    dy = (v("position_y", te) - v("position_y", ts)) * plan.H / 2 * comp * k
    d = math.hypot(dx, dy)
    s0, s1 = v("scale", ts), v("scale", te)
    if s0:
        d += abs(s1 / s0 - 1) * R
    d += abs(v("rotation", te) - v("rotation", ts)) * math.pi / 180 * R
    d += 0.5 * (abs(v("pitch", te) - v("pitch", ts)) + abs(v("yaw", te) - v("yaw", ts))) * math.pi / 180 * R
    z0, z1 = v("position_z", ts), v("position_z", te)
    if z0 != z1:
        try:
            d += abs(plan.zscale(z1) / plan.zscale(z0) - 1) * R
        except Exception:
            d += abs(z1 - z0) * R
    return d, abs(v("opacity", te) - v("opacity", ts))


def _loops(spec):
    if spec is None or spec is False:
        return []
    if isinstance(spec, dict):
        return [spec]
    if isinstance(spec, (list, tuple)):
        return [x for x in spec if isinstance(x, dict)]
    return [{}] if spec else []


def _macros(plan, rec):
    try:
        import principles
        return principles.macros_of(rec, plan)
    except Exception:
        return []


def _springs(plan, rec):
    """[(f0, zeta, h frames, f_vis)] of the record's spring macros (v4 rec.macros); f_vis = end of the last settle leg
    still faster than DRIFT_PX_F (the whole macro ends later)."""
    F = plan.F
    out = []
    for m in _macros(plan, rec):
        if m["kind"] != "spring":
            continue
        pr = m.get("params") or {}
        h = pr.get("h")         # plan.py v4 records h in frames ("11f" strings accepted)
        try:
            hf = float(str(h)[:-1]) if isinstance(h, str) and h.endswith("f") else (float(h) if h not in (None, "auto") else None)
        except ValueError:
            hf = None
        if hf is None:
            hf = m["dur"] * F / 3.0 if m["dur"] else 0.0
        f0, f_end = round(m["t"] * F), round((m["t"] + m["dur"]) * F)
        # visible end: the main leg plus every settle leg whose mean speed is still >= DRIFT_PX_F (the render metric
        # does not see the slower tail, so it must not keep the piece "moving" for C-14 / concurrency)
        zeta = float(pr.get("zeta", 0.45))
        try:
            import plan as _P
            r = float(_P.decay_r(zeta))
        except Exception:
            r = 0.2
        sz = _size1920(plan, rec)
        S = max(sz) if sz else 120.0
        over = abs(float(pr.get("over", 0.12) or 0.0))
        hfr = max(hf, 1.0) * 60.0 / F
        vis_end = f0 + int(round(hf))
        k = 1
        while vis_end < f_end and over * (r ** (k - 1)) * (1 + r) * S / hfr >= DRIFT_PX_F:
            vis_end += int(round(hf))
            k += 1
        out.append((f0, round(zeta, 2), int(round(hf)), min(f_end, vis_end)))
    return out


def _gen_windows(plan, rec):
    """(t0, t1) seconds of generated sub-keys (spring legs, squash, arc bump, press) that belong to one gesture."""
    return [(m["t"], m["t"] + m["dur"]) for m in _macros(plan, rec)
            if m["kind"] in ("spring", "squash", "arc", "press", "bank") and m["dur"] > 0]


# ------------------------------------------------------------------ piece timeline
def pieces(plan):
    """Planned pieces from the compiled records. Returns a list of dicts:
    sid, lid, group, family, kind, tag, f0, f1 (absolute plan frames, f1 exclusive), ease, dur (frames), visible,
    live, small, rig, start (counts as a piece start)."""
    F = plan.F
    out = []
    shots = {s["id"]: s for s in plan.p.get("shots", [])}
    recs = [r for r in (plan.recs or []) if not getattr(r, "aux", False) and not getattr(r, "bg", False)]
    ctr = {}
    split_txt = set()             # (shot, text id) of split texts: their units / twins / collapsed layer swap by design
    for r in recs:
        if "_ctr" in r.L:
            ctr.setdefault((r.sid, r.L["_ctr"].get("id")), []).append(r)
        if "_word" in r.L:
            split_txt.add((r.sid, str(r.id).rsplit(".", 1)[0]))
    for rec in recs:
        sh = shots.get(rec.sid)
        if sh is None or "_f0" not in sh:
            continue
        sf0, sf1 = sh["_f0"], sh["_f1"]
        s0 = sh["_t0"]
        c0f, c1f = int(round(rec.c0 * F)), int(round(rec.c1 * F))
        lo, hi = max(sf0, c0f), min(sf1, c1f)
        if "_ctr" in rec.L and rec.L["_ctr"].get("i", 0) == 0:      # a counter's part 0 carries the whole roll
            hi = min(sf1, max([int(round(r.c1 * F)) for r in ctr.get((rec.sid, rec.L["_ctr"].get("id")), [rec])]))
        if hi <= lo:
            continue
        group, family = _group_family(rec)
        sz = _size1920(plan, rec)
        small = bool(sz and sz[0] * sz[1] < LEGIBLE_AREA)
        base = dict(sid=rec.sid, lid=rec.lid, group=group, family=family, rig=getattr(rec, "rig", None), small=small, mech=bool(getattr(rec, "mech", False)),
                    text=(rec.kind == "text" or (isinstance(rec.L.get("ui"), dict) and rec.L["ui"].get("type") == "text")))
        is_ctr = "_ctr" in rec.L
        ci = rec.L["_ctr"] if is_ctr else {}
        own = bool(ci.get("own"))            # v3 counter pieces (layerfx.counter3): each has its own motion
        ctr_first = (not is_ctr) or own or ci.get("i", 0) == 0
        mine = []
        pc = _piece_spec(rec)
        loops = (pc or {}).get("loops") or []
        life0 = sf0 + min(int(lp.get("t", 0)) for lp in loops) if loops else None    # shot frames -> plan frames

        def add(f0, f1, kind, tag, ease=None, visible=True, live=False, timing=True):
            a, b = max(lo, int(f0)), min(hi, int(f1))
            if b <= a:
                if not (lo <= int(f0) < hi):
                    return
                b = a + 1
            mine.append(dict(base, kind=kind, tag=tag, f0=a, f1=b, ease=_ease_key(ease) if ease is not None or kind in ("in", "key", "out") else None,
                             dur=int(f1) - int(f0), visible=visible, live=live, timing=timing, start=True))
        # entrances / keys / exits (compile_plan segs: (t, d, frm, to, curve, tag))
        if ctr_first:
            segs = list(getattr(rec, "segs", []) or [])
            # v4 generated motion (rec.macros): a spring is ONE timing unit ("spring", zeta, leg h) and its legs, like
            # the squash / arc / press sub-keys, are not pieces of their own
            sprs = _springs(plan, rec)
            gen = _gen_windows(plan, rec)
            if gen:
                segs = [s for s in segs if s[5] in ("in", "out") or not any(a < s[0] - 0.5 / F <= b for a, b in gen)]
            ins = [s for s in segs if s[5] in ("in", "in-fade")]
            outs = [s for s in segs if s[5] in ("out", "out-fade")]
            for grp, kind in ((ins, "in"), (outs, "out")):
                by_t = {}
                for s in grp:
                    by_t.setdefault(round(s[0] * F), []).append(s)
                for fa, ss in by_t.items():
                    main = next((s for s in ss if s[5] in ("in", "out")), ss[0])
                    fb = max(round((s[0] + s[1]) * F) for s in ss)
                    sp = next((x for x in sprs if abs(x[0] - fa) <= 1), None)
                    if sp is not None:          # spring entrance: unit ("spring", zeta), duration = first leg h
                        n0 = len(mine)
                        # its "in" segment spans every leg; the piece moves visibly only until sp[3] (or the fade end)
                        fv = max([round((s[0] + s[1]) * F) for s in ss if s is not main] + [fa + sp[2], sp[3]])
                        add(fa, min(fb, fv), kind, main[5], ["spring", sp[1]])
                        if len(mine) > n0:
                            mine[-1]["dur"] = sp[2]
                        continue
                    add(fa, fb, kind, main[5], main[4])
            life_keys = []
            for s in segs:
                tag = s[5]
                if tag in ("in", "in-fade", "out", "out-fade"):
                    continue
                fa, fb = round(s[0] * F), round((s[0] + s[1]) * F)
                if tag not in ("key", "key-abs"):            # grow, layerfx primitives: always a visible piece
                    add(fa, fb, str(tag), tag, s[4])
                    continue
                if life0 is not None and fa >= life0:       # keys written by assemble.build_life (pulse, tick, ...)
                    life_keys.append((fa, fb))
                    continue
                if (getattr(rec, "piece", None) and isinstance(s[3], dict) and set(s[3]) == {"opacity"}
                        and not s[3]["opacity"] and abs(fb - round(rec.c1 * F)) <= 1):
                    continue                                # assemble collapse: a part fading out under its stage (a swap)
                d, dop = _disp_1920(plan, rec, s[0], s[0] + s[1], s[3] if isinstance(s[3], dict) else None)
                speed = d / max(fb - fa, 1) * (F / 60.0)
                vis = speed >= DRIFT_PX_F or dop >= 0.3
                add(fa, fb, "key" if vis else "drift", tag, s[4], visible=vis, timing=vis)
            # a life loop = one live piece per run of back-to-back loop keys (gaps <= 2 f), plus an alive window
            run = None
            for fa, fb in sorted(life_keys):
                if run and fa - run[1] <= 2:
                    run[1] = max(run[1], fb)
                else:
                    if run:
                        add(run[0], run[1], "life", "life", live=True, timing=False)
                    run = [fa, fb]
            if run:
                add(run[0], run[1], "life", "life", live=True, timing=False)
            if life0 is not None:
                add(life0, hi, "life-window", "life", visible=False, live=True, timing=False)
        L = rec.L
        # pen-mask reveal
        rv = L.get("reveal")
        if isinstance(rv, dict) and ctr_first:
            for sp in rv.get("steps") or [rv]:
                t = s0 + _ft(plan, sp.get("t"), 0.0)
                add(round(t * F), round((t + _ft(plan, sp.get("dur"), 24 / F)) * F), "reveal", "reveal", plan.ease(sp.get("ease", "out")) if hasattr(plan, "ease") else None)
        # light sweep (default 10 f after the entrance lands)
        sw = L.get("sweep")
        if sw and ctr_first:
            ends = [s[0] + s[1] for s in (getattr(rec, "segs", []) or []) if s[5] in ("in", "in-fade")]
            for sp in (sw if isinstance(sw, list) else [sw]):
                sp = {} if sp is True else dict(sp)
                t = s0 + plan.t(sp["t"]) if "t" in sp else (max(ends) if ends else rec.c0) + 10 / F
                fa = round(t * F)
                add(fa, round((t + _ft(plan, sp.get("dur"), 40 / F)) * F), "sweep", "sweep", timing=False,
                    live=life0 is not None and fa >= life0)
        # text animations (builtin / Default Mod / range animator)
        an = L.get("anim")
        if isinstance(an, dict):
            for ph, v in an.items():
                v = {"name": v} if isinstance(v, str) else (v if isinstance(v, dict) else {})
                d = _ft(plan, v.get("dur"), 0.5)
                fa, fb = (c0f, round((rec.c0 + d) * F)) if ph == "in" else (round((rec.c1 - d) * F), c1f)
                if ph in ("in", "out") and "range" in v:
                    # text-range-animator: one piece per grapheme / word / line, unit u and step u (1 - overlap)
                    rp = v["range"] if isinstance(v["range"], dict) else {}
                    by, ov = rp.get("by", "grapheme"), float(rp.get("overlap", 0.3))
                    txt = str(L.get("text", ""))
                    units = (len([c for c in txt if not c.isspace()]) if by == "grapheme" else
                             len(txt.split()) if by == "word" else max(1, len(txt.splitlines())))
                    units = max(1, units)
                    u = (fb - fa) / (1 + (units - 1) * (1 - ov))
                    for i in range(units):
                        a = fa + i * u * (1 - ov)
                        mine_n = len(mine)
                        add(int(round(a)), int(round(a + u)), ph, f"anim.{ph}.range", "range")
                        if len(mine) > mine_n:
                            mine[-1]["group"] = f"{group}~{i}"
                elif ph in ("in", "out"):
                    add(fa, fb, ph, f"anim.{ph}", v.get("name") or v.get("mod"))
                elif ph == "combo":
                    add(c0f, c1f, "anim", "anim.combo", timing=False)
        # stroke draw / paint / bar grow (P1 layer keys; any shape: dict or list of dicts with t, dur)
        seg_tags = {s[5] for s in (getattr(rec, "segs", []) or [])}
        for key, dflt in (("draw", 24), ("paint", 12), ("grow", 16)):
            if key in seg_tags or not ctr_first:
                continue
            for sp in _loops(L.get(key)):
                t0 = sp.get("t", (L.get("in") or {}).get("t", 0) if key == "grow" else 0)
                t = s0 + _ft(plan, t0, 0.0)
                e = sp.get("ease", "out")
                try:
                    e = plan.ease(e) if isinstance(e, str) else e
                except Exception:
                    pass
                add(round(t * F), round((t + _ft(plan, sp.get("dur"), dflt / F)) * F), key, key, e)
        # counter roll (part 0 carries it): value changes = part starts / ends inside the counter's span; changes
        # <= 3 f apart form one run (the metric sees a rolling area as one live event); runs >= 6 f are visible live
        # pieces (single spaced ticks are too short to keep), and first-to-last change is an alive window
        if is_ctr and ci.get("i", 0) == 0:
            parts = ctr.get((rec.sid, ci.get("id")), [rec])
            e0 = min(int(round(r.c0 * F)) for r in parts)
            e1 = max(int(round(r.c1 * F)) for r in parts)
            ch = sorted({int(round(r.c0 * F)) for r in parts} | {int(round(r.c1 * F)) for r in parts})
            ch = [f for f in ch if e0 < f < e1]
            if ch:
                run = [ch[0], ch[0]]
                for f in ch[1:] + [None]:
                    if f is not None and f - run[1] <= 3:
                        run[1] = f
                        continue
                    if run[1] + 1 - run[0] >= 6:
                        add(run[0], run[1] + 1, "counter", "counter", live=True, timing=False)
                    if f is not None:
                        run = [f, f]
                add(ch[0], ch[-1] + 1, "counter-window", "counter", visible=False, live=True, timing=False)
        # hard cut-in / cut-out: the clip appears / disappears inside its shot without a planned motion there (not for
        # counter parts, assemble parts or split-text units / collapsed texts: their swaps are invisible by design)
        if not is_ctr and pc is None and "_word" not in L and (rec.sid, str(rec.id)) not in split_txt:
            if c0f > sf0 + 1 and not any(abs(p["f0"] - c0f) <= 2 for p in mine):
                add(c0f, c0f + CUTIN_F, "cut-in", "cut-in", timing=False)
            if c1f < sf1 - 1 and not any(p["kind"] == "out" and abs(p["f1"] - c1f) <= 2 for p in mine):
                add(c1f - CUTIN_F, c1f, "cut-out", "cut-out", timing=False)
        out += mine
    # swaps: a cut-out and a cut-in of the same text / family on the same frame (+-1 f) is a collapse into one layer
    # (layerfx split units -> the whole text; phase2 twins), invisible by design: neither is a piece
    cuts_in = [p for p in out if p["kind"] == "cut-in"]
    cuts_out = [p for p in out if p["kind"] == "cut-out"]
    drop = set()
    for o in cuts_out:
        for i in cuts_in:
            if i["sid"] == o["sid"] and abs(i["f0"] - o["f1"]) <= 1 and (i["family"] == o["family"] or i["group"] == o["family"]
                                                                         or o["group"] == i["family"]):
                drop.add(id(o)); drop.add(id(i))
    out = [p for p in out if id(p) not in drop]
    out.sort(key=lambda p: (p["f0"], p["sid"], p["group"]))
    return out


def _shot_list(plan):
    return [dict(id=s["id"], f0=s["_f0"], f1=s["_f1"]) for s in plan.p.get("shots", []) if "_f0" in s]


def timeline(plan, pcs=None):
    """proxy per frame and per shot. Returns {F, n, conc (np.int array over plan frames), onsets [frames],
    shots [{id, f0, f1, pieces, groups, onsets, onsets_per_s, conc_mean, conc_ge3, no_motion, max_gap_f, type}],
    video {...}, pieces}."""
    F = plan.F
    pcs = pieces(plan) if pcs is None else pcs
    shots = _shot_list(plan)
    n = max([s["f1"] for s in shots] + [p["f1"] for p in pcs] + [1])
    conc = np.zeros(n, int)
    onsets = []
    groups = {}
    for p in pcs:
        if p["visible"]:
            groups.setdefault((p["sid"], p["group"]), []).append(p)
    for key, lst in groups.items():
        act = np.zeros(n, bool)
        for p in lst:
            act[p["f0"]:p["f1"]] = True
        conc += act
        last = -10 ** 9
        for f in sorted(p["f0"] for p in lst):
            if f - last >= ONSET_MIN_F:
                onsets.append(f)
            last = f
    onsets.sort()
    rows = []
    for s in shots:
        a, b = s["f0"], s["f1"]
        if b <= a:
            continue
        c = conc[a:b]
        ons = [f for f in onsets if a <= f < b]
        sp = [p for p in pcs if p["sid"] == s["id"] and p["visible"]]
        gaps = np.diff([a] + ons + [b])
        rows.append(dict(id=s["id"], f0=a, f1=b, frames=b - a, pieces=len(sp), groups=len({p["group"] for p in sp}),
                         onsets=len(ons), onsets_per_s=len(ons) / ((b - a) / F), conc_mean=float(c.mean()),
                         conc_ge3=float((c >= 3).mean()), no_motion=float((c == 0).mean()), max_gap_f=int(gaps.max()) if len(gaps) else b - a,
                         type=bool(sp) and all(p["text"] for p in sp)))
    tot = sum(r["frames"] for r in rows) or 1
    allf = np.concatenate([conc[r["f0"]:r["f1"]] for r in rows]) if rows else np.zeros(1, int)
    video = dict(frames=tot, onsets=sum(r["onsets"] for r in rows), onsets_per_s=sum(r["onsets"] for r in rows) / (tot / F),
                 conc_mean=float(allf.mean()), conc_ge3=float((allf >= 3).mean()), no_motion=float((allf == 0).mean()),
                 pieces=sum(r["pieces"] for r in rows))
    return dict(F=F, n=n, conc=conc, onsets=onsets, shots=rows, video=video, pieces=pcs)


def plan_timeline(path):
    """compile a plan in check mode (no rendering, no AstraCut) and return timeline() (used by motioncheck split)."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import plan as P
    pl = P.Plan(path)
    P.compile_plan(pl, render=False)
    tl = timeline(pl)
    # camera lock windows (shot, t0, t1 s, reason) for motioncheck split's per-shot rows (a lock is camera-still, not UI-dead)
    tl["locks"] = [(s["id"], a / pl.F, (b + 1) / pl.F, why) for s in (getattr(pl.cam, "shots", None) or [])
                   for (a, b, why) in s.get("locks", [])]
    return tl


# ------------------------------------------------------------------ layers and cost
def layer_load(plan):
    """visible layers and pen-masked layers per frame, and the export estimate (s/f) per frame (tools §7.2)."""
    F = plan.F
    shots = _shot_list(plan)
    n = max([s["f1"] for s in shots] + [1])
    Lc = np.zeros(n, int); M = np.zeros(n, int)
    for r in plan.recs or []:
        a, b = max(0, int(round(r.c0 * F))), min(n, int(round(r.c1 * F)))
        if b > a:
            Lc[a:b] += 1
            st = r.L.get("set") if isinstance(r.L.get("set"), dict) else {}
            if isinstance(r.L.get("reveal"), dict) or st.get("pen_mask"):     # pen-mask reveal / assemble pen mask
                M[a:b] += 1
    shutter = float((plan.lens or {}).get("shutter", 0) or 0)
    k = 1.0 if shutter > 0 else 0.5
    est = COST["base"] + k * (COST["layer"] * Lc + COST["masked"] * M)
    return dict(layers=Lc, masked=M, est=est, shutter=shutter)


def _alpha_fill(path, cache={}):
    if path in cache:
        return cache[path]
    v = None
    try:
        from PIL import Image
        with Image.open(path) as im:
            if im.mode in ("RGBA", "LA") or "transparency" in im.info:
                bb = im.convert("RGBA").getchannel("A").getbbox()
                v = 0.0 if bb is None else (bb[2] - bb[0]) * (bb[3] - bb[1]) / float(im.width * im.height)
    except Exception:
        v = None
    cache[path] = v
    return v


# ------------------------------------------------------------------ rules
def _ui_items(spec, depth=0):
    n = 0
    for it in (spec.get("items") or []) if isinstance(spec, dict) else []:
        if not isinstance(it, dict):
            continue
        t = it.get("t")
        if t == "panel":
            n += _ui_items(it, depth + 1)
        elif t == "avatar_stack":
            n += len(it.get("avatars") or it.get("seeds") or []) or int(it.get("n", 3))
        elif t in ("table", "rows"):
            n += len(it.get("rows") or []) or 1
        else:
            n += HERO_ITEM.get(t, 0)
    if isinstance(spec, dict) and not spec.get("items") and spec.get("type") in HERO_ITEM:
        n += HERO_ITEM[spec["type"]]
    return n


def _runs(frames, gap=1):
    """sorted frame list -> [(a, b)] runs (b inclusive) where consecutive frames are <= gap apart."""
    out = []
    for f in frames:
        if out and f - out[-1][1] <= gap:
            out[-1][1] = f
        else:
            out.append([f, f])
    return [tuple(r) for r in out]


def _speed_array(plan, v):
    """normalise a cam_corner_speed result to a per-plan-frame array: 1-D array / list, [(frame, speed)], a dict with
    "speed" / "corner" / "frames" / "v", or {shot id: per-frame list for that shot}."""
    if isinstance(v, dict):
        for k in ("speed", "corner", "frames", "v", "series"):
            if k in v:
                return _speed_array(plan, v[k])
        shots = {s["id"]: s for s in plan.p.get("shots", []) if "_f0" in s}
        if v and all(k in shots for k in v):
            n = max(s["_f1"] for s in shots.values())
            arr = np.zeros(n)
            for sid, lst in v.items():
                lst = np.asarray(lst, float).ravel()
                f0, f1 = shots[sid]["_f0"], shots[sid]["_f1"]
                o = f0 + (1 if len(lst) == f1 - f0 - 1 else 0)
                m = min(len(lst), n - o)
                arr[o:o + m] = lst[:m]
            return arr
        return None
    arr = np.asarray(v, float)
    if arr.ndim == 2 and arr.shape[1] >= 2:      # [(frame, speed), ...]
        n = int(arr[:, 0].max()) + 1
        a = np.zeros(n)
        a[arr[:, 0].astype(int)] = arr[:, 1]
        return a
    return arr if arr.ndim == 1 and len(arr) else None


def _budget_speed(plan):
    """fallback: corner speed %W/s bound from the motion budget series (pan %W/s + 0.574 x |zoom %/s| + 1.0 x |roll
    deg/s|; 0.574 = half-diagonal / W at 16:9), smoothed like the budget. None when plan.budget has no series."""
    bud = getattr(plan, "budget", None)
    if not isinstance(bud, dict) or not bud.get("shots"):
        return None
    hd = math.hypot(plan.W / 2, plan.H / 2) / plan.W
    n = max([s.get("f1", 0) for s in bud["shots"]] + [1])
    arr = np.zeros(n)
    for s in bud["shots"]:
        se = s.get("series") or {}
        if not all(k in se for k in ("pan", "zoom", "roll")):
            return None
        for i, (pn, z, r) in enumerate(zip(se["pan"], se["zoom"], se["roll"])):
            f = s["f0"] + 1 + i
            if f < n:
                arr[f] = abs(pn) + hd * abs(z) + hd * 100 * math.pi / 180 * abs(r)
    return arr


def _cam_speed(plan):
    """per-frame camera corner speed %W/s: plan.cam_corner_speed(plan) when plan.py has it, else a bound from the
    motion budget series; (None, why) when neither is available."""
    mod = sys.modules.get(type(plan).__module__)
    fn = getattr(mod, "cam_corner_speed", None) if mod else None
    if fn is not None:
        try:
            arr = _speed_array(plan, fn(plan))
            if arr is not None:
                return np.nan_to_num(arr), None
            why = "plan.cam_corner_speed returned an unknown shape"
        except Exception as e:
            why = f"plan.cam_corner_speed failed ({type(e).__name__}: {e})"
    else:
        why = "plan.cam_corner_speed is not available"
    try:
        arr = _budget_speed(plan)
    except Exception:
        arr = None
    if arr is not None:
        plan.info.append(f"split proxy camera speed: {why}; using the motion budget series (pan + zoom + roll bound)")
        return arr, None
    return None, why + " and there is no motion budget (static camera)"


def _lum(rgb):
    """relative luminance (0..1) of an sRGB triple 0..255."""
    def ch(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(rgb[0]) + 0.7152 * ch(rgb[1]) + 0.0722 * ch(rgb[2])


def _hex_rgba(c):
    if not isinstance(c, str) or not c.startswith("#") or len(c) not in (4, 7, 9):
        return None
    c = c[1:]
    if len(c) == 3:
        c = "".join(x * 2 for x in c)
    try:
        v = [int(c[i:i + 2], 16) for i in range(0, len(c), 2)]
    except ValueError:
        return None
    return (v[0], v[1], v[2], v[3] / 255.0 if len(v) > 3 else 1.0)


def _png_tone(path, cache={}):
    """(alpha-weighted luminance, mean alpha, (x0, y0, x1, y1) box share) of a PNG over its body: the bbox of alpha
    > 50 % (soft shadow / glow pad left out; alpha > 3 % for a faint PNG such as a chart grid), or None."""
    if path in cache:
        return cache[path]
    v = None
    try:
        from PIL import Image
        with Image.open(path) as im:
            im = im.convert("RGBA")
            w, h = im.size
            A = im.getchannel("A")
            bb = A.point(lambda x: 255 if x > 128 else 0).getbbox() or A.point(lambda x: 255 if x > 8 else 0).getbbox()
            if bb:
                im = im.crop(bb)
                im.thumbnail((96, 96))
                a = np.asarray(im, dtype=np.float64)
                al = a[..., 3] / 255.0
                if al.sum() > 0:
                    c = a[..., :3] / 255.0
                    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
                    L = lin @ np.array([0.2126, 0.7152, 0.0722])
                    v = (float((L * al).sum() / al.sum()), float(al.mean()), (bb[0] / w, bb[1] / h, bb[2] / w, bb[3] / h))
    except Exception:
        v = None
    cache[path] = v
    return v


def _rec_png(plan, rec):
    path = ((getattr(plan, "_res", None) or {}).get(rec.lid) or {}).get("path")
    if not path and rec.L.get("src"):
        path = os.path.abspath(os.path.join(os.path.dirname(plan.path), rec.L["src"]))
    return path if path and os.path.exists(path) else None


def _bg_lum(plan, sid):
    for sh in plan.p.get("shots", []):
        if sh.get("id") != sid:
            continue
        for L in sh.get("layers", []):
            ui = L.get("ui") if isinstance(L.get("ui"), dict) else {}
            if ui.get("type") == "bg":
                spec = dict(getattr(sys.modules.get("ui"), "BG_PRESETS", {}).get(ui.get("preset"), {}), **ui)
                c = _hex_rgba(spec.get("base"))
                if c is None and isinstance(spec.get("gradient"), dict):      # a linear gradient: its mean stop
                    cs = [_hex_rgba(x) for x in spec["gradient"].get("linear", []) if isinstance(x, str)]
                    cs = [x for x in cs if x]
                    return float(np.mean([_lum(x) for x in cs])) if cs else None
                return _lum(c) if c else None
    return None


def _contrast(plan, rec):
    """|luminance(layer) - luminance(shot bg base)| x mean alpha of the layer's content box, or None."""
    bl = _bg_lum(plan, rec.sid)
    if bl is None:
        return None
    sh = rec.L.get("shape") if isinstance(rec.L.get("shape"), dict) else None
    if sh is not None:
        c = sh.get("fill")
        c = _hex_rgba(c) if isinstance(c, str) else (
            (c[0], c[1], c[2], (c[3] / 255.0 if len(c) > 3 else 1.0)) if isinstance(c, (list, tuple)) and len(c) >= 3 else None)
        return abs(_lum(c) - bl) * c[3] if c else None
    path = _rec_png(plan, rec)
    t = _png_tone(path) if path else None
    return abs(t[0] - bl) * t[1] if t else None


def _big_pops(plan):
    """WARN lines for big fast entrances (POP)."""
    P = sys.modules.get(type(plan).__module__)
    if P is None or not hasattr(P, "layer_quad"):
        return []
    F = plan.F
    k60 = F / 60.0
    shots = {s["id"]: s for s in plan.p.get("shots", [])}
    out = []
    for rec in plan.recs or []:
        if rec.bg or rec.glow or getattr(rec, "aux", False) or not rec.wsize:
            continue
        pc = _piece_spec(rec) or {}
        if pc.get("kind") == "stage":
            continue
        sh = shots.get(rec.sid)
        segs = [s for s in (getattr(rec, "segs", []) or []) if s[5] in ("in", "in-fade")]
        if sh is None or "_f0" not in sh or not segs:
            continue
        fa = round(min(s[0] for s in segs) * F)
        fb = round(max(s[0] + s[1] for s in segs) * F)
        if fa <= sh["_f0"] + 1:
            continue                        # enters on the cut: the cut is the change
        op0, op1 = rec.val("opacity", fa / F), rec.val("opacity", fb / F)
        if op1 - op0 < 0.5:
            continue
        ff = next((f for f in range(fa, fb + 1) if rec.val("opacity", f / F) >= op0 + 0.95 * (op1 - op0)), fb)
        nf = ff - fa
        if nf >= POP["fast_f"] * k60:
            continue
        try:
            pts, zc, Hm = P.layer_quad(plan, rec, ff)
            if pts is None:
                continue
            path = _rec_png(plan, rec)
            tone = _png_tone(path) if path else None
            if tone and tone[1] < POP["faint"]:
                continue                    # hairlines (a chart grid): contrast <= mean alpha whatever the bg
            if tone:                        # the body box (alpha > 50 %) of the PNG on screen
                _, _, _, w, h = rec.plane(ff / F, plan.geo)
                x0, y0, x1, y1 = tone[2]
                q = []
                for u, v in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                    z = Hm @ np.array([(2 * u - 1) * w / 2, (1 - 2 * v) * h / 2, 1.0])
                    q.append((z[0] / z[2], z[1] / z[2]) if z[2] > 1e-9 else (0.0, 0.0))
                area = P.visible_area(plan, q)
            else:
                area = P.visible_area(plan, P.content_quad(plan, rec, ff, Hm))
        except Exception:
            continue
        if area <= POP["area"]:
            continue
        d, sc = 0.0, 0.0
        for s in segs:
            if s[5] != "in" or not isinstance(s[3], dict):
                continue
            d = max(d, _disp_1920(plan, rec, s[0], s[0] + s[1])[0])     # every channel (seg keys are channel names)
            try:
                s0, s1 = rec.val("scale", s[0]), rec.val("scale", s[0] + s[1])
                if s0:
                    sc = max(sc, abs(s1 / s0 - 1))
            except Exception:
                pass
        moves = d >= POP["disp_px"] or sc >= POP["scale"]
        con = _contrast(plan, rec)
        if con is not None and con < POP["faint"]:
            continue
        hot = con is not None and con >= POP["contrast"]
        if moves and not hot:
            continue
        why = (f"no scale / slide of its own ({d:.0f} px, scale {sc * 100:.0f} %)" if not moves else
               f"a contrast jump {con:.2f} >= {POP['contrast']} against the background")
        out.append(f"big pop {rec.lid} f{fa}: {area * 100:.0f} % of the frame reaches full opacity in {nf} f "
                   f"(< {POP['fast_f']} f) with {why}" + (f"; contrast vs bg {con:.2f}" if con is not None and not (hot and moves) else "")
                   + ": bring big panels in over 36-64 f with scale 0.95 -> 1 or a 24-48 px slide, fade 8-14 f inside it")
    return out


def rules(plan, tl, load):
    """[(level, code, message)] for the plan (levels WARN / FAIL / INFO)."""
    F = plan.F
    k60 = F / 60.0
    out = []
    pcs = tl["pieces"]
    conc = tl["conc"]
    shots = {s["id"]: s for s in plan.p.get("shots", [])}
    cam_shots = {s["id"]: s for s in (getattr(plan.cam, "shots", None) or [])} if getattr(plan, "cam", None) else {}
    # glued hero
    for sid, sh in shots.items():
        if "_f0" not in sh or (sh["_f1"] - sh["_f0"]) < HERO_MIN_SHOT_F60 * k60:
            continue
        recs = [r for r in (plan.recs or []) if r.sid == sid and not r.aux and not r.bg and isinstance(r.L.get("ui"), dict)
                and r.L["ui"].get("type") not in NOT_HERO_TYPES and _piece_spec(r) is None]
        flagged = [r for r in recs if r.L.get("hero")]
        if not flagged and recs:
            flagged = [max(recs, key=lambda r: (r.wsize[0] * r.wsize[1]) if r.wsize else 0)]
        for r in flagged:
            if r.L.get("assemble") or r.L.get("hero") is False:
                continue
            vis_f = min(sh["_f1"], round(r.c1 * F)) - max(sh["_f0"], round(r.c0 * F))
            if vis_f <= GLIMPSE_F60 * k60:
                continue
            nb = _ui_items(r.L["ui"])
            if nb >= HERO_MIN_ITEMS:
                out.append(("WARN", "glued hero", f"glued hero {r.lid}: {nb} baked items (icon / label / value / image) move as one "
                            f"block; explode it (ui.py explode) and build it with \"assemble\" lanes (spec §3, §4.4)"))
    # density gates: only for a shot declared "kind": "montage"; every other shot gets the table as a report. Most good shots
    # are far below these numbers, a calm hold is wanted (seniorbar B2, B3)
    dense = {s["id"] for s in (getattr(plan, "src", None) or plan.p).get("shots", []) if s.get("kind") == "montage"}
    for r in tl["shots"]:
        if r["frames"] < 30 * k60 or r["id"] not in dense:
            continue
        tgt = TARGET["onsets_type"] if r["type"] else TARGET["onsets_ui"]
        bad = []
        if r["onsets_per_s"] < tgt:
            bad.append(f"onsets/s {r['onsets_per_s']:.1f} < {tgt:.0f}")
        if r["conc_mean"] < TARGET["conc"]:
            bad.append(f"concurrency {r['conc_mean']:.2f} < {TARGET['conc']}")
        if r["conc_ge3"] < TARGET["ge3"]:
            bad.append(f"share >= 3 {r['conc_ge3']:.2f} < {TARGET['ge3']}")
        if r["no_motion"] > TARGET["no_motion"]:
            bad.append(f"no-motion {r['no_motion']:.2f} > {TARGET['no_motion']}")
        if bad:
            out.append(("WARN", "split proxy", f"split proxy {r['id']}: " + ", ".join(bad) + " (planned; this shot is declared a montage: "
                        f"let the pieces overlap more, or drop \"kind\": \"montage\")"))
    # no onset: runs > 30 f without a piece start and without a live loop, outside a read lock
    for r in tl["shots"]:
        if r["id"] not in dense:
            continue
        a, b = r["f0"], r["f1"]
        starts = set(p["f0"] for p in pcs if p["sid"] == r["id"] and p["visible"])
        alive = np.zeros(b - a, bool)
        for p in pcs:
            if p["sid"] == r["id"] and p["live"]:
                alive[max(p["f0"], a) - a:max(min(p["f1"], b) - a, 0)] = True
        for (la, lb, why) in (cam_shots.get(r["id"], {}).get("locks") or []):
            if why == "read":
                alive[max(la, a) - a:max(min(lb + 1, b) - a, 0)] = True
        run0 = None
        for f in range(a, b + 1):
            quiet = f < b and f not in starts and not alive[f - a]
            if quiet and run0 is None:
                run0 = f
            elif not quiet and run0 is not None:
                if f - run0 > NO_ONSET_F * k60:
                    out.append(("WARN", "no onset", f"no onset {r['id']} f{run0}-f{f - 1}: {f - run0}f without a new piece in a "
                                f"declared montage: move the next piece up"))
                run0 = None
    # camera speed rules
    spd, why = _cam_speed(plan)
    if spd is None:
        out.append(("INFO", "camera speed", f"stagger hidden / cam over build skipped: {why}"))
    else:
        def v_at(f):
            return float(spd[f]) if 0 <= f < len(spd) else 0.0
        for r in tl["shots"]:
            sp_ = [p for p in pcs if p["sid"] == r["id"] and p["visible"] and p["kind"] not in ("life", "counter", "drift")]
            hid = []
            for p in sp_:
                if v_at(p["f0"]) <= HIDDEN_CAM or p.get("mech"):      # a point driven along a path starts nothing new
                    continue
                sib = any(q is not p and q["rig"] == p["rig"] and q["group"] != p["group"] and abs(q["f0"] - p["f0"]) < ONSET_MIN_F
                          for q in sp_)
                if sib or p["small"]:
                    hid.append(p["f0"])
            for a, b in _runs(sorted(set(hid)), gap=6):
                vm = max(v_at(f) for f in range(a, b + 1))
                nn = sum(1 for f in hid if a <= f <= b)
                out.append(("WARN", "stagger hidden", f"stagger hidden {r['id']} f{a}-f{b}: {nn} piece start(s) (siblings < 4f apart or "
                            f"< 60x60 px) while the camera moves {vm:.0f} %W/s > {HIDDEN_CAM:.0f}; start them when the camera is "
                            f"<= 15 %W/s"))
            busy = [f for f in range(r["f0"], r["f1"]) if conc[f] >= 3 and v_at(f) > BUILD_CAM_WARN]
            for a, b in _runs(busy, gap=3):
                vm = max(v_at(f) for f in range(a, b + 1))
                lvl = "FAIL" if vm > BUILD_CAM_FAIL else "WARN"
                out.append((lvl, "cam over build", f"cam over build {r['id']} f{a}-f{b} {vm:.0f} %W/s: camera faster than "
                            f"{BUILD_CAM_WARN:.0f} %W/s while >= 3 pieces move (C-14; FAIL > {BUILD_CAM_FAIL:.0f}): lock or creep during builds"))
    # thin lanes (montage shots >= 2 s). Frames the camera carries (> BUILD_CAM_WARN %W/s: C-14 wants few
    # pieces under them) are not thin; a camera-still hold is.
    for r in tl["shots"]:
        a, b = r["f0"], r["f1"]
        if (b - a) / F < THIN["shot_s"] - 1e-9 or r["id"] not in dense:
            continue
        locks = (cam_shots.get(r["id"], {}).get("locks") or [])
        carried = (lambda f: spd is not None and 0 <= f < len(spd) and float(spd[f]) > BUILD_CAM_WARN)
        for x, y in _runs([f for f in range(a, b) if conc[f] <= THIN["conc"] and not carried(f)]):
            if (y - x + 1) / F <= THIN["s"] + 1e-9:
                continue
            lk = [(la, lb, why) for (la, lb, why) in locks if min(y, lb) - max(x, la) + 1 >= 0.5 * (y - x + 1)]
            out.append(("WARN", "thin lanes", f"thin lanes {r['id']} f{x}-f{y} ({(y - x + 1) / F:.2f} s): <= {THIN['conc']} "
                        f"planned groups move (peak {int(max(conc[x:y + 1]))})"
                        + (f" under the {lk[0][2]} lock f{lk[0][0]}-f{lk[0][1]}" if lk else "")
                        + "; a declared montage does not pause: overlap the pieces, or end the shot here"))
    # big pop
    for msg in _big_pops(plan):
        out.append(("WARN", "big pop", msg))
    # layers and cost
    Lc, est = load["layers"], load["est"]
    for r in tl["shots"]:
        seg = Lc[r["f0"]:r["f1"]]
        if len(seg) and seg.max() > LAYERS_PEAK:
            out.append(("WARN", "layers", f"layers {r['id']} peak {int(seg.max())} / shot mean {seg.mean():.1f}: "
                        f"> {LAYERS_PEAK} visible layers per frame (~0.04 s/f each with shutter); collapse settled parts"))
    vm_ = float(np.mean(np.concatenate([Lc[r['f0']:r['f1']] for r in tl["shots"]]))) if tl["shots"] else 0.0
    if vm_ > LAYERS_MEAN:
        out.append(("WARN", "layers", f"layers video mean {vm_:.1f} > {LAYERS_MEAN} visible layers per frame (peak "
                    f"{int(Lc.max())}); collapse settled lanes and keep deep explode to 1-2 hero cards per shot"))
    nfr = sum(r["frames"] for r in tl["shots"]) or 1
    ev = float(np.mean(np.concatenate([est[r['f0']:r['f1']] for r in tl["shots"]]))) if tl["shots"] else COST["base"]
    out.append(("INFO", "est export", f"est export {ev:.2f} s/f (~{ev * nfr / 60:.1f} min for {nfr} f; shutter "
                f"{load['shutter']:.0f}; 0.04 + 0.04 x layers + 0.03 x masked, halved layer terms without shutter; timing noise +-30 %)"))
    # part padding
    seen = set()
    for r in plan.recs or []:
        src = r.L.get("src")
        pc = _piece_spec(r)
        if pc and pc.get("src"):
            src = pc["src"]
        if not src:
            continue
        path = os.path.abspath(os.path.join(os.path.dirname(plan.path), src))
        if path in seen or not os.path.exists(path):
            continue
        seen.add(path)
        fill = _alpha_fill(path)
        if fill is not None and fill < PAD_MIN:
            out.append(("WARN", "part padding", f"part padding {os.path.basename(path)}: alpha bbox is {fill * 100:.0f} % of the PNG "
                        f"(< {PAD_MIN * 100:.0f} %); crop it to its alpha bbox (uncropped parts cost ~3.8x export time)"))
    return out


# ------------------------------------------------------------------ report
def summary_lines(plan, tl, load):
    F = plan.F
    L, est = load["layers"], load["est"]
    lines = [f"\n== density report  (no gate, except \"kind\": \"montage\"; planned pieces; onset = start >= {ONSET_MIN_F}f after the previous start of its group; "
             f"concurrency = groups moving; drifts < {DRIFT_PX_F:g} px/f not counted)",
             f"  {'shot':<10} {'frames':<12} {'pieces':>6} {'groups':>6} {'onsets':>6} {'ons/s':>6} {'conc':>5} {'>=3':>5} "
             f"{'no-mot':>6} {'maxgap':>6}  layers pk/mean  est s/f"]
    for r in tl["shots"]:
        seg = L[r["f0"]:r["f1"]]; es = est[r["f0"]:r["f1"]]
        lines.append(f"  {r['id']:<10} f{r['f0']}-f{r['f1']:<8} {r['pieces']:6d} {r['groups']:6d} {r['onsets']:6d} {r['onsets_per_s']:6.1f} "
                     f"{r['conc_mean']:5.2f} {r['conc_ge3']:5.2f} {r['no_motion']:6.2f} {r['max_gap_f']:5d}f  "
                     f"{int(seg.max()) if len(seg) else 0:5d} / {float(seg.mean()) if len(seg) else 0:4.1f}   {float(es.mean()) if len(es) else 0:5.2f}"
                     + ("  [type]" if r["type"] else ""))
    v = tl["video"]
    allL = np.concatenate([L[r["f0"]:r["f1"]] for r in tl["shots"]]) if tl["shots"] else np.zeros(1)
    alle = np.concatenate([est[r["f0"]:r["f1"]] for r in tl["shots"]]) if tl["shots"] else np.zeros(1)
    lines.append(f"  {'video':<10} {'':<12} {v['pieces']:6d} {'':>6} {v['onsets']:6d} {v['onsets_per_s']:6.1f} {v['conc_mean']:5.2f} "
                 f"{v['conc_ge3']:5.2f} {v['no_motion']:6.2f} {'':>6}  {int(allL.max()):5d} / {float(allL.mean()):4.1f}   {float(alle.mean()):5.2f}")
    dense = [s["id"] for s in (getattr(plan, "src", None) or plan.p).get("shots", []) if s.get("kind") == "montage"]
    if dense:
        lines.append(f"  montage {', '.join(dense)}: onsets/s >= {TARGET['onsets_ui']:.0f} (text-only {TARGET['onsets_type']:.0f}), concurrency >= "
                     f"{TARGET['conc']}, share >= 3 >= {TARGET['ge3']}, no-motion <= {TARGET['no_motion']}")
    return lines


def _emit(plan, level, msg):
    if level == "INFO":
        plan.info.append(msg)
        return
    if level == "FAIL":        # camlib.camera_checks convention: plan.fails + "FAIL ..." in plan.warn
        if not isinstance(getattr(plan, "fails", None), list):
            plan.fails = []
        plan.fails.append(msg)
        plan.warn.append("FAIL " + msg)
        return
    plan.warn.append(msg)


def check_hook(plan):
    """plan.py check(): print the split proxy section and add the split / cost warnings. Never raises."""
    try:
        tl = timeline(plan)
        load = layer_load(plan)
        for ln in summary_lines(plan, tl, load):
            print(ln)
        res = rules(plan, tl, load)
        for lvl, code, msg in res:
            _emit(plan, lvl, msg)       # FAIL lines are printed once, by plan.py check(), after the WARN lines
        plan.split = dict(timeline=tl, load=load, rules=res)
        return res
    except Exception as e:     # the split proxy is advisory: a bug here must not stop check / compile / run
        import traceback
        plan.info.append(f"split proxy skipped ({type(e).__name__}: {e})")
        if os.environ.get("SPLITPROXY_DEBUG"):
            traceback.print_exc()
        return []


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 2
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import plan as P
    pl = P.Plan(argv[1])
    P.compile_plan(pl, render=False)
    tl = timeline(pl)
    load = layer_load(pl)
    for ln in summary_lines(pl, tl, load):
        print(ln)
    res = rules(pl, tl, load)
    print()
    for lvl, code, msg in res:
        print(lvl, msg)
    if "--json" in argv:
        out = argv[argv.index("--json") + 1]
        js = dict(shots=tl["shots"], video=tl["video"], onsets=tl["onsets"], conc=tl["conc"].tolist(),
                  layers=load["layers"].tolist(), est=[round(float(x), 4) for x in load["est"]], rules=res,
                  pieces=[{k: v for k, v in p.items()} for p in tl["pieces"]])
        with open(out, "w", encoding="utf-8") as f:
            json.dump(js, f, indent=1)
    return 1 if any(l == "FAIL" for l, _, _ in res) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
