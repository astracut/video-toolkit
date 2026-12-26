"""plan.py: SaaS motion shot plan (JSON) -> AstraCut commands -> live MCP editor or headless CLI -> mp4.

  python -X utf8 plan.py check   PLAN.json [--strict] # timeline table, camera moves, motion budget, camera checks C-1..C-20,
                                                     # density report, principles P-*, palette, AI-look rules, misspelled
                                                     # fields and the senior bar B1-B25 (seniorbar.py; no AstraCut);
                                                     # --strict: exit 1 on any FAIL
         [--principles] [--dump-keys LAYER|RIG] [--spacing COMPONENT OUT.png]
                                                     # P-* per-shot table / per-frame key dump / PIL onion-skin chart
                                                     # (principles.py: sampled numbers, never a render)
  python -X utf8 plan.py compile PLAN.json [-o C.json] # render UI PNGs, write the command list (+ the check output)
  python -X utf8 plan.py run     PLAN.json --mcp [--launch-gui] | --headless   [--export OUT.mp4]
  python -X utf8 plan.py export  PLAN.json [OUT.mp4]  # headless export of the saved project (never overwrites)
  python -X utf8 plan.py mods [NAME] [--dir DIR]       # installed AstraCut mods, their features and parameters
  python -X utf8 plan.py mods --need PLAN.json         # the mods a plan names and whether they are installed
  python -X utf8 plan.py mods --install [ID ...] [--dir DIR] [--dry]   # the packs of assets/mods into the editor's folder
  --out DIR   (any command) resolve the plan's project/assets/export paths against DIR instead of the plan folder

Plan units (see ../references/plan-format.md):
  times    seconds (number) or frames ("18f"); shot-relative inside a shot (layers, shot "rigs"/"camera", sfx),
           absolute in plan-level "rigs" and "camera"
  pos      [x, y] display px from the frame centre, +y down (the resting, on-screen position)
  w        display width px of a png/shape layer at rest
  z        AstraCut depth (-4..4, + = nearer). Resting size/pos are compensated, so z changes depth
           and parallax but not the resting layout. A layer vanishes when z/4.5 >= F*(1-p) (F = focal_mm/72)
  tilt     [rotate_x, rotate_y] degrees (+x: top edge nearer, +y: right edge nearer)
  ease     name from EASE below, or [x1,y1,x2,y2]. motion v4 names (curve_library): enter / enter-quick / enter-long
           (arrivals), move / move-long (on-screen travel), wind + release (antic), leave (exits), spring-leg[.3-.7]
  keys     layer keys: dx/dy relative px, x/y absolute px (cursor: the arrow tip), scale x rest, sx/sy (stretch_x /
           stretch_y x rest), z/rx/ry/rot relative ("abs": true = absolute). "dur" defaults to "auto" (v5: the band of
           the role; v4: 8 + 12*sqrt(d/400) frames at 60 fps, 6-40; both with a ghost floor), "spring", "antic", "arc",
           "squash", "press", "spin"
  motion_version  5 (default) | 4 | 3. v5: lengths by role (BANDS_V5: UI answer 6-12 f, small part 18-30, wave item 30-55, hero
           36-64, pan 45-80, truck 55-80, second half after a cut 20-36, exit 14-54), long tails, no spring and no wind-up
           unless asked for, UI parts from scale .92, messages of 2-8 words split into words (ltr, 9 f apart), even steps
           inside a lane and 24 f of rest between lanes, exits that only accelerate, curve keys on whole frames.
           v4: auto durations,
           curve_library defaults (in: enter / spring for pop+grow / enter-long, keys: move, out: leave >= 10 f), linear
           opacity fades clamp(0.5*dur, 4, 10) f, overlaps split the running curve, sub-frame curve slots (+2 ms key
           objects, "curve_slots": "frame" = the old +1 f shift), stagger shapes (jitter / even / decel / accel)
  structure  "groups" (default; true = "groups"): every shot gets a root null "shot:<id>" ("S{n} · label"), rigs/nulls
           get display names, /timeline_names labels every clip/text/effect, and every component (labelled shot-local
           rig with >= 2 members, HUD rig "parent": "@camera.front", split text, counter) becomes an AstraCut GROUP
           (compound clip, the same as Cmd/Ctrl+G), created last, nested inner first, "S{n} · label", group clip on
           the component's null (groups.py; rig "group": false opts out; flat groups with members off z 0 hang on a
           "· 정렬" sort null at their members' z; equal depths: the group clip's track is moved to keep the draw order;
           under a lens shutter a moving inner rig stays a top-level group). "nulls" = the same without groups. false =
           no root, no names, no groups. The legacy flat `group` field is never written.
  rigs     one "to" move per rig at a time (overlap = error); rig to/from are offsets from the rig's rest (dx/dy px,
           x/y half-canvas, z = push fraction like the camera). v4: "by" keys are additive (overlaps go on chain
           nulls "<rig>·2..4"), rig "in" (rise/drop/left/right/pop/grow/fade + spring), "follow" (members trail the
           rig's moves: lag 2f + 1f/member, drag .08, settle .05), "fade_members" ("stagger" | "none"), "label",
           "group" (structure "groups": false = no AstraCut group for this component, true = also unlabelled / plan
           rigs), "parent": "@camera.front" = HUD rig (its layers are screen layers on it),
           key ease default move (v4) / beat (v3), dur default auto (v4) / 0.5 s (v3)
  text     "origin": "left"|"right", "split": "words" (+ "step", "word_color"); false = one piece (v5 splits by default)
  meaning  read by the senior bar only (seniorbar.py), nothing is drawn: plan "director", "world": "one" | "acts", "motif";
           shot "message", "kind": "montage" | "endcard" | "result", "eye_from" / "eye_to", "join": {carry, from, to, object,
           reason}; layer / rig "role": message | support | ambient, "motif", "bleed", "playful".
           One of them moves things: "join": {"carry": "speed", "dir": left|right|up|down|in|out, "peak": 240} (or shot "exit" /
           "enter" {"type": "speed", ...}) = accelerate 12 f, cut at peak speed, decelerate 28 f
  camera   ONE real camera: its keys go on /camera, the Camera row of the editor's timeline (x, y, z, pitch, yaw,
           rotation, zoom; pivot on the z=0 plane; order yaw, pitch, rot). Objects stand still in the world. Nulls that
           follow it ("@camera" > "@camera.dolly") exist only to hold screen layers. Units: x/y half-frames
           (+x content moves left, +y content moves up), z = push fraction p (magnification 1/(1-p)),
           rot/pitch/yaw degrees, zoom 2D multiplier (every depth grows alike: not a way to come closer). Plan "camera" = list, or {"keys": [...],
           "drift": {...}, "parent": RIG}; shot "camera" = list (shot-relative times). Items:
             raw key  {t, x, y, z, rot, pitch, yaw, zoom, ease, cut}   missing values carry over, "cut" resets
             preset   {t, NAME: {...}}   (times shot-relative, f = frames. Without dur the length follows role and distance; the dur below is that of motion_version 4)
               arrive     {from: {z: 0.2, x, y, rot, pitch, yaw}, dur: 42f, ease: auto}    land from an offset
               push       {to: layer id | [x, y(, z)] px, ratio: 1.25 | z: p | fill: W share, frame: [.5, .5],
                           at: [.5, .5] box point, rot/pitch/yaw deltas, dur: 36f, ease: auto}
               punch      push with ratio 1.2, dur 18f, ease auto (+ rot)
               whip       {dx: 0.6, dy, rot, dur: 18f, ease: auto (whip)}
               move       {x, y, z, rot, pitch, yaw deltas, dur: 24f, ease: auto}
               orbit      {yaw: [a, b] | b, pitch: [a, b] | b, rot, dur: 54f, ease: auto}
               dolly_zoom {z: 0.3 | [a, b], keep: layer id, dur: 60f, ease: inout}   (2D zoom on /camera)
               follow     {layer, until, lag: 4f, strength: 1, push: 1, frame, at, ease: auto}   (baked per frame)
               floor      {rate: "3%W/s", dir: auto | in | out | [dx, dy] | none, until, roll}   slow creep under the moves
               drift      (old name of floor) {rate: "0.12%/f" | "%/s" | number %/s, pan: [x, y] %W/s | "px/f", roll: deg/s, until}
                           fills every gap between moves and locks up to the shot end; rate 0 = off
               lock       {reason: click (36f) | read (120f) | video | endcard (to the shot end), dur}
           Composition: camera(f) = raw track(f) + the moves of f's shot. Presets, enter/exit macros and drift ADD
           (overlaps add); absolute targets (push "to", orbit [a, b], follow) are solved against the pose with the
           shot's earlier moves finished. Shot moves end at the shot's last frame (each shot start is a cut).
           Plan-level presets belong to the shot that contains their t. Keys: whole-pose keys with one curve per
           segment where that is exact, else baked per frame. Cuts: the old view keeps frame c-1, the new view starts
           CUT_EPS later (no shutter smear on the cut frame).
  enter/exit  shot macros on the camera (types push pull whip-left whip-right whip-up whip-down spin; SHOT_ENTER/
           SHOT_EXIT tables; enter lands from an offset over 36-42f, exit moves into the cut over 18-24f, eases from
           the camlib auto menus (enter / exit roles; the retired "land" / "exit" are opt-in); "amount" scales, "dur"/"ease" override; "on": "rig" = the old shot-rig macro (RIG_ENTER/EXIT)
  screen   layer "screen": true = screen-locked on a null that follows the camera (grain, caption; a flat bg plate hides the camera, C-19);
           "screen": "track" (default for ui cursors) = screen-locked and placed on its world track every frame
           (keeps its on-screen size during pushes); "screen": false keeps a cursor in the world. Screen layers hang
           on "@camera.front" / "@camera.back" (bg) so AstraCut's depth sort draws them above / below the world.
  roles    layer "bg": true (also ui type bg) = background: coverage check, auto scale x1.02 of the worst frame when it
           has no "scale", not content; "read": true = text that must be read (75 px margin at 1920, cap height
           >= 3.5 %H on screen; png: give "cap" px); "endcard": true = end-card lockup (75 px margin)
  lens     focal_mm default 50 (plan "lens" overrides; always written to /motion/rig), layer_camera default true
  look (layers)  blur amounts are AstraCut Blur strengths at 1920 wide (sigma 24 px x v), scaled to the canvas
           "blur": v | [[t, v], ...] (clip vfx Blur; keys shot-relative, smoothstep), "focus": false (no depth of field),
           "bloom": 0.35 | {exposure <= 0.4, radius, threshold}, "blur_motion": true (position keys move onto an auto
           null so the lens "shutter" blurs them; text ghosts above 16 px/f at 1920, any edge above 32),
           "sweep": {t (default 10f after the entrance lands), dur 40f, angle 20, width 12 (% of the layer width),
           intensity 0.35, mode builtin | glsl} or a list (builtin = LightSweep, center_x is % of the clip's own picture;
           glsl = time-driven shader that lights only opaque pixels, default for ui parts and glass),
           "reveal": {t, dur 24f, dir left|right|up|down|center, ease out, feather} (clip pen_mask wipe; not on text;
                     "from" and "steps": [{t, dur, to 0..1, ease}] = a wipe that rests on the way),
           "glass": true | {source: bg layer id, blur: sigma px (1.5 %W), fill, rim: {stops, angle, width}, mode}
           on a ui card/pill or shape: mode "matte" (default) = blurred copy of the background above it, cut by an alpha
           track matte of the card (works under 3D moves, only the background plane frosts); "backdrop" = /effects Blur
           above the background track masked to the card (flat shots only: the mask drifts under camera moves)
  focus    shot or plan "focus": {z, range 0.25, max 0.6, full 0.5, rack: [{t, z, dur 30f}]}: depth of field from z
           (rest z, camera at rest); rack = smoothstep strength keys (plan-level rack times are absolute)
  text fx  "anim": {"in" | "out" | "combo": {"name": builtin | "mod": Default Mod feature, "params" | "range": {by,
           overlap, easing, offset_y, start_scale, start_opacity}, "dur", "blur": true (+ Mod legacy-blur in vfx)}};
           "anim": "rise-blur" (+ "rise": {dy 36 at 1920, dur 12f, ease out-soft, fade 8f, blur true, mask true, edge
           0.62}) = split words, irregular steps 5/7/6/8f, rise from behind a line matte, blur-in;
           "counter": {from, to, dur 72f, t, ease out-std, format "{:,}", prefix, suffix, decimals, every} = one text
           overlay per shown value (motion baked across the parts; use origin left/right against width jitter)
  look     plan "look" -> /effects (whole frame, this order): edge_blur 0.4 | {strength, size 1.75, feather 0.5} (inverted circle mask), whip_blur true |
           {amount} (directional GLSL on the frames >= 16 px/f at 1920 around each fast camera move, <= 20f), ca {px 3, on whips |
           always}, glow {exposure 0.3 <= 0.4, radius, threshold} (or {layers: [...]} = per-layer bloom), lut path |
           {look: ui.LUT_LOOKS name, strength, mode effects | clip} (512x512 table via a GLSL sampler), vignette 0.45,
           grain {amount 0.012, fps 8} (posterized GLSL; fps 0 = Builtin Grain; >= 0.02 zeroes motioncheck soft). Custom GLSL uniforms take static values
           only; "strength" keys work. Cost at 1080p60 (this machine): plain 3D 0.23 s/f, full look stack 0.56 s/f.
  mods     "mod.id/feature" (modlib.py): plan / shot "mods" [{mod, start, dur | until, params, keys {param: [[t, v, ease]]},
           bind {param: expression}, follow LAYER|RIG, under: true | above: LAYER|RIG, label, after_look}] =
           /effects blocks; rig "mods" = the same inside the rig's group (moves with the card in 3D); layer / rig "vfx"
           [{mod, phase: in | hold | out, dur, params, keys, bind, strength, follow: true}]; "anim": {"in": {"mod": "mod.id/feature",
           "params", "keys", "dur"}}; shot "join": {mod, dur, params} (one clip on each side of the cut); plan "mods_dir".
           Missing mods and wrong parameters are FAIL lines and stop `run`
  refs     any command value may name other layers: "@clip:<shot>.<id>" -> clip/overlay id, "@track:<shot>.<id>" -> its
           track id (e.g. "set": {"track_matte": {"source": "@clip:a.card", "kind": "alpha"}}). execute() resolves
           them after the layers exist; frame effects get ids above the nulls and /next_id is raised past them.
           Helper layers get ids "<id>-matte", "<id>-mask", "<bg>-frost-<id>", counter parts "<id>-n<i>".
Checks (check/compile/run print them): camera move log, motion budget per shot and for the video (predicted
  whole-frame measurement as gap/cam, texture-weighted: flat ui bg plates are ignored like gm.py ignores flat areas;
  a report: a still camera is a choice), density report (a gate only for "kind": "montage"), empty frames > 18 f / 1-2 f
  flashes at cuts, vanish, background coverage, read/end-card margin (ui parts: their w x h box,
  not the shadow pad; own in/out skipped) and cap height, draw order of overlapping world layers vs AstraCut's
  origin-depth sort, text lines AstraCut would wrap (> 0.9*W - 2*ceil(0.3*font_size)), src PNGs over AstraCut's
  64 MiB raster cap; look: bloom/glow exposure > 0.4, glass under camera z/yaw/pitch moves, blur_motion speed and
  shutter, clip "adjust" on a PNG layer.
Requires: Python 3.9+, Pillow, numpy. The staged AstraCut exe: env ASTRACUT_EXE or the newest
%LOCALAPPDATA%/AstraCut/MCP/bin/live-*/starcut.exe.
"""
import copy, glob, json, math, os, queue, re, subprocess, sys, threading, time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ui  # noqa: E402
import layerfx  # noqa: E402   text split / v3 counters / vector draws / bar grow (gap2 spec 4.6 P1)
layerfx.bind(sys.modules[__name__])
import groups  # noqa: E402   structure "groups": components -> AstraCut groups (compound clips)
groups.bind(sys.modules[__name__])
import modlib  # noqa: E402   AstraCut mods: "mods", "vfx", "anim" mod names, "join", the `mods` command
modlib.bind(sys.modules[__name__])

# ---------------------------------------------------------------- easing (measured in AstraCut, see keys-curves.md)
import camlib  # noqa: E402  (camera v3: ease library, auto menus, desync, corner speed, camera checks)
EASE = {
    "linear": None,
    "out": [0.16, 1, 0.3, 1],          # strong ease-out: 82% of the move in the first quarter, long soft landing
    "out-soft": [0.2, 0.8, 0.2, 1],
    "out-std": [0, 0, 0.58, 1],
    "inout": [0.65, 0, 0.35, 1],       # strong ease-in-out (reflows); ends at zero speed: check warns if a hold follows
    "inout-soft": [0.42, 0, 0.58, 1],
    "in": [0.42, 0, 1, 1],             # exits
    "in-strong": [0.7, 0, 0.84, 0],    # accelerate into a cut (end speed 6.2x the average)
    "overshoot": [0.3, 1.4, 0.5, 1],   # ~5% overshoot, settles once
    "overshoot-soft": [0.25, 1.3, 0.4, 1],  # ~3%
    "overshoot-big": [0.34, 1.56, 0.64, 1],  # ~10%
    "anticipate": [0.5, -0.35, 0.3, 1],     # ~6% back-move, then ease-out
    "back-inout": [0.68, -0.55, 0.27, 1.55],
    "snap": [0.5, 0, 0, 1],            # travel of something already on screen (pan, scroll, slide, hop, punch): peak speed at 28%
    "pullback": [0.5, 0.1, 0, 0.9],    # pull-back reveal / frame-to-card (measured, peak at 28%)
    # v2 camera eases (gap/recipes-b §11.2.3, §11.2.6; audit T2). Camera opt-ins since v3: check warns when one names more
    # than 1 camera move ("camera_legacy": "auto" in a plan reads them as "auto")
    "land": [0.15, 0.25, 0, 1],        # ARRIVE / enter macros: starts at speed, peak 4.7x avg at 7%, long settle (ref-03@8.33)
    "land-hard": [0, -0.2, 0.08, 1],   # harder land, 2% dip at the start (ref-11@1.43, ref-08@3.5)
    "beat": [0.60, 0.14, 0.12, 0.81],  # mid-shot beat push / follow: peak at 38%, still moving at the end (ref-13@256.1)
    "exit": [0.85, 0.03, 0.73, 0.31],  # accelerate into the cut, end speed 2.6x avg (ref-33@115.33)
    "exit-soft": [0.15, 0, 0.65, 0.17],  # softer exit, end speed 2.4x avg (ref-11@2.47)
    "whip-legacy": [0.75, 0.1, 0.3, 0.85],  # the v2 "whip" (audit T2; not fitted on one move)
}
# camera v3 library (gap2/spec section 1.2; floor-relative refits of the reference groups). Role, family and the 60 fps
# duration range of each name: camlib.LIB. enter = starts at speed (only on a shot's first frame), mid = rest to rest,
# exit = ends at speed (only into a cut), floor = the per-shot creep, lock = into / out of a lock.
EASE.update({n: e["curve"] for n, e in camlib.LIB.items()})   # hit settle lead-in glide-in settle-stop lead glide travel
#   travel-long brake cruise whip (new bell [0.45, 0, 0.56, 1]) launch creep ramp-out ramp-in
# v4 element curves (motion v4 curve library; stats measured with camlib.stats = AstraCut's solver). v0/v1 = start/end
# speed in multiples of the average, pk@pos = peak speed / its time fraction, t50 = time of half the distance.
SPRING_LEG = {0.3: [0.299, 0, 0.548, 1], 0.4: [0.279, 0, 0.509, 1], 0.5: [0.262, 0, 0.462, 1],
              0.6: [0.245, 0, 0.402, 1], 0.7: [0.231, 0, 0.321, 1]}     # one damped-spring leg per zeta (rmse <= .007)
DECAY_R = {0.3: 0.372, 0.4: 0.254, 0.5: 0.163, 0.6: 0.095, 0.7: 0.046}   # amplitude ratio per half-cycle
# enter*, move*, leave, soft and the camera's pan: the same numbers as AstraCut's own (`help eases`); it has no truck, wind,
# release or spring-leg, and another settle. Until 2026-12 they were steeper (peaks 2.7-3.9, the camera's
# "truck" 5.2): most of the way then lay in 4-8 frames, which reads as a jump followed by a crawl, not as weight.
EASE.update({
    "enter": [0.25, 0.4, 0.25, 1],      # v0 1.6, pk 2.40@.16, t50 .23: default entrance (already moving, long settle)
    "enter-quick": [0.20, 0.60, 0.30, 1],   # v0 3.0: the answer to a click, 6-15 f only
    "enter-long": [0.30, 0.15, 0.25, 1],    # v0 .5, pk 2.30@.24: values, z/tilt entrances, plates over 18 f
    "move": [0.35, 0, 0.20, 1],         # pk 2.64@.27, t50 .33: keys and rig keys rest -> rest (asymmetric S)
    "move-long": [0.40, 0, 0.20, 1],    # pk 2.73@.30, t50 .35: travel >= 300 px
    "soft": [0.33, 0, 0.67, 1],         # pk 1.49@.50: slow drifts and values, > 2.5 s
    "wind": [0.30, 0, 0.50, 1],         # pk 1.70@.37: anticipation leg, arc bump legs
    "release": [0.22, 0, 0.25, 1],      # pk 2.29@.20: the main move after a wind-up
    "leave": [0.40, 0, 0.80, 0.50],     # v1 2.49: moving exits into the edge / cut (fade linear on top)
})
EASE_V4 = {"enter": [0.25, 0, 0.10, 1], "enter-quick": [0.30, 0.30, 0.12, 1], "enter-long": [0.33, 0, 0.18, 1],
           "move": [0.45, 0, 0.15, 1], "move-long": [0.55, 0, 0.10, 1], "release": [0.20, 0, 0.10, 1],
           "leave": [0.50, 0, 0.80, 0.40]}      # what the names meant to a plan of motion_version 4 or 3
EASE_V5 = {n: EASE[n] for n in EASE_V4}
EASE.update({f"spring-leg.{int(z * 10)}": c for z, c in SPRING_LEG.items()})
CURVE_EPS = 0.002     # s: sub-frame curve slot (> AstraCut's KEYFRAME_TIME_EPSILON 0.001, keys stay strictly increasing)
JITTER = [1.0, 0.6, 1.4, 0.8, 1.25, 0.7, 1.3]   # stagger "jitter" multipliers (rotated by crc32(id) % 7; layerfx.shape_steps tunes CV >= .2)
# v4 default entrance ease per IN preset ("spring" = the class spring, see CLASS_SPRING)
IN_EASE_V4 = {"rise": "enter", "drop": "enter", "left": "enter", "right": "enter", "pop": "spring", "grow": "spring",
              "settle": "enter-long", "fly": "enter-long", "recede": "enter-long", "tilt": "enter-long",
              "swing": "enter-long", "fade": "enter", "none": "enter"}
# class springs (over = overshoot as a fraction of the rest size, zeta = damping); 0 = no overshoot (plain "enter")
CLASS_SPRING = {"dot": (0.18, 0.4), "chip": (0.12, 0.45), "icon": (0.12, 0.45), "avatar": (0.12, 0.45),
                "tooltip": (0.10, 0.5), "image": (0.04, 0.6), "card": (0.04, 0.6), "panel": (0.0, 0.6), "text": (0.0, 0.6),
                "word": (0.0, 0.6), "char": (0.0, 0.6), "label": (0.0, 0.6), "value": (0.0, 0.6)}
# automatic class by width (screen px at 1920): < 240 chip, <= PANEL_W card, wider panel (principles.md 2: panels and
# big windows do not overshoot; P-EXAG warns over 4 % on pieces wider than 0.35 W)
PANEL_W = 0.35 * 1920


def spring_leg(zeta):
    """spring-leg curve for a damping ratio: the SPRING_LEG rows, x control points interpolated linearly."""
    z = min(max(float(zeta), 0.3), 0.7)
    ks = sorted(SPRING_LEG)
    for a, b in zip(ks, ks[1:]):
        if z <= b + 1e-9:
            u = (z - a) / (b - a)
            ca, cb = SPRING_LEG[a], SPRING_LEG[b]
            return [round(ca[0] + (cb[0] - ca[0]) * u, 4), 0, round(ca[2] + (cb[2] - ca[2]) * u, 4), 1]
    return list(SPRING_LEG[0.7])


def decay_r(zeta):
    """Spring amplitude ratio per half-cycle r(zeta): DECAY_R, log-linear interpolation."""
    z = min(max(float(zeta), 0.3), 0.7)
    ks = sorted(DECAY_R)
    for a, b in zip(ks, ks[1:]):
        if z <= b + 1e-9:
            u = (z - a) / (b - a)
            return math.exp(math.log(DECAY_R[a]) + (math.log(DECAY_R[b]) - math.log(DECAY_R[a])) * u)
    return DECAY_R[0.7]


EASE["spring-leg"] = spring_leg(0.45)

# ---- motion_version 5 (default): lengths by role instead of by distance, long tails, no bounce, even steps, exits that
# only accelerate. 3 and 4 never read these tables.
BANDS_V5 = {"ui": (6, 12), "small": (18, 30), "wave": (30, 55), "hero": (36, 64), "pan": (45, 80), "truck": (55, 80),
            "second": (20, 36), "exit": (14, 54)}      # frames at 60 fps
BAND_REACH = 800.0     # effective travel (screen px at 1920) that reaches the long end of a band
IN_V5 = {"pop": {"scale": 0.92}, "tilt": {"rx": 14, "dy": 30}, "swing": {"ry": -16, "dx": 40}}     # UI parts start at .85-.95
RIG_IN_V5 = {"pop": 0.92, "grow": 0.05}
CLASS_SPRING5 = {k: (o, 0.6) for k, o in {"dot": 0.04, "chip": 0.03, "icon": 0.03, "avatar": 0.03, "tooltip": 0.02,
                 "image": 0.015, "card": 0.01, "panel": 0.0, "text": 0.0, "word": 0.0, "char": 0.0, "label": 0.0,
                 "value": 0.0}.items()}      # only when a plan asks for "spring"
ANTIC_V5, PRESS_V5, FADE_V5 = 0.06, (0.035, 0.0), (6, 14)   # wind-up share; press depth, overshoot; fade clamp (f60)
SPLIT_V5 = {"chars": ("2.5f", "28f", "10f", 0.35), "words": ("9f", "32f", "16f", 0.38), "lines": ("12f", "40f", "16f", 0.5)}
#            step, length, fade, rise (chars: em; words / lines: cap heights)
SPEED_JOIN = {"peak": 240.0, "out": 12, "in": 28}     # "speed" exit / enter pair: %W/s at the cut, frames before / after


def band_frames(plan, band, d_eff, curve=None, ghost=None, minf=0, where=""):
    """motion_version 5 auto length: the role band (BANDS_V5), the travel only places the move inside it. The ghost
    floor of auto_frames stays, up to the long end of the band (INFO past it)."""
    lo, hi = BANDS_V5[band]
    k = plan.F / 60.0
    f = int(round((lo + (hi - lo) * min(max(d_eff, 0.0) / BAND_REACH, 1.0)) * k))
    if ghost and d_eff > 0:
        need, cap = int(math.ceil(curve_pk(curve) * d_eff / ghost - 1e-9)), int(round(hi * k))
        if need > cap:
            plan.info.append(f"{where}: {d_eff:.0f} px of travel in {cap} f passes the {ghost:.0f} px/f ghost limit; put the move "
                             f"on a rig (shutter blur)")
        f = max(f, min(need, cap))
    return max(f, int(minf), 1)


def text_defaults5(plan, shot, L):
    """motion_version 5 text: an entering message or headline of 2-8 words comes in by words, left to right, even steps
    ("split": false keeps one piece); split units get long tails, no scale and no random order."""
    if L.get("kind") != "text" or any(k in L for k in ("counter", "type", "anim", "phase2")):
        return
    words = str(L.get("text", "")).split()
    inn = L.get("in")
    if L.get("split") in (False, "none"):
        L.pop("split")
        L.pop("hero", None)
        if L.get("word_color"):
            plan.warn.append(f"{shot['id']}.{L['id']}: \"word_color\" colours nothing with \"split\": false -> \"split\": \"words\"")
        return
    if not L.get("split") and isinstance(inn, dict) and 2 <= len(words) <= 8 and (L.get("hero") or L.get("role") == "message") \
            and inn.get("p", "rise") in ("rise", "drop", "fade") and "from" not in inn and "gradient" not in L:
        L["split"] = "words"
        plan.info.append(f"{shot['id']}.{L['id']}: comes in by words (motion_version 5; \"split\": false keeps it in one piece)")
    if L.get("hero") and not L.get("split"):
        L["split"] = "words"
    mode = L.get("split")
    if L.get("word_color") and mode != "words":
        plan.warn.append(f"{shot['id']}.{L['id']}: \"word_color\" colours nothing while the line is one piece -> add \"split\": \"words\"")
    if mode not in SPLIT_V5:
        return
    if L.get("word_color"):
        L.setdefault("collapse", False)      # one collapsed line has one colour
    step, dur, fade, rise = SPLIT_V5[mode]
    L.setdefault("order", "ltr")
    held = isinstance(inn, dict) and inn.get("p") == "none"      # the line is there already (carried over a cut): no entrance per word
    L.setdefault("step", "0f" if held else step)
    L.setdefault("shape", "even")
    inn = L["in"] = dict(inn or {})
    if held:
        inn.setdefault("ease", "enter")
        return
    if "dur" not in inn:
        inn["dur"] = dur
        inn.setdefault("fade", fade)
    inn.setdefault("ease", "enter")
    if "from" not in inn:
        _, capr = layerfx.metrics(L)
        dy = rise * (layerfx.em_px(L) if mode == "chars" else capr * L.get("size", 64))
        inn["from"] = {"dy": round(dy, 2), "opacity": 0}

# entrance presets: delta FROM the resting state (dx/dy in display px, scale multiplier, z/rx/ry/rot added)
IN = {
    "fade":    {"opacity": 0},
    "rise":    {"dy": 40, "opacity": 0},
    "drop":    {"dy": -40, "opacity": 0},
    "left":    {"dx": 80, "opacity": 0},     # comes in moving left
    "right":   {"dx": -80, "opacity": 0},
    "pop":     {"scale": 0.82, "opacity": 0, "_ease": "overshoot"},
    "grow":    {"scale": 0.01, "opacity": 0, "_ease": "overshoot-big"},
    "settle":  {"scale": 1.12, "opacity": 0},
    "fly":     {"z": 1.2, "opacity": 0},     # from the camera side
    "recede":  {"z": -1.5, "opacity": 0},    # from far away
    "tilt":    {"rx": 28, "dy": 30, "opacity": 0},
    "swing":   {"ry": -32, "dx": 40, "opacity": 0},
    "none":    {},
}
OUT = {
    "fade":  {"opacity": 0},
    "sink":  {"dy": 30, "opacity": 0},
    "lift":  {"dy": -30, "opacity": 0},
    "shrink": {"scale": 0.9, "opacity": 0},
    "fly":   {"z": 1.5, "opacity": 0},
    "away":  {"z": -1.5, "opacity": 0},
    "left":  {"dx": -120, "opacity": 0},
    "right": {"dx": 120, "opacity": 0},
}
# shot enter/exit macros on the camera (default "on": "camera"). Offsets in camera units (x/y half-frames,
# +x = content moves left, +y = content moves up; z = push fraction; rot deg, + = content turns counter-clockwise).
# enter: camera starts at its pose + offset and lands (ease "land"); exit: pose -> pose + offset by the cut ("exit").
# Same type on A's exit and B's enter continues the direction (momentum cut). Values: audit R6/T3; exit amounts are
# set so the last frame reaches the reference speeds (60 fps, 1920 wide; plan.py curve maths):
#   whip-left/right x 0.9 / 18f -> 130 px/f = 6.8 %W/f (whip 6.5-7.5 %W/f, ref-08@1.42, ref-03@956.13)
#   whip-up/down   y 0.8 / 18f -> 65 px/f (ref-11@1.4: 47 then 67 px/f down across the cut)
#   push           z 0.40 / 20f -> 8.6 %/f zoom (push-through peak 8.8 %/f, ref-03@953.9)
#   pull           z -0.25 / 24f -> 2.3 %/f (zoom-out cut 0.4-2.7 %/f, ref-35@6.47)
# The enter peaks ("land" peaks at 4.7x its average, near 7 %) are 0.3-0.4x of these exits (B = 1/3-1x of A).
SHOT_ENTER = {
    "push": {"z": -0.20}, "pull": {"z": 0.15},
    "whip-left": {"x": -0.45}, "whip-right": {"x": 0.45}, "whip-up": {"y": -0.45}, "whip-down": {"y": 0.45},
    "spin": {"rot": -10, "z": -0.15},
}
SHOT_EXIT = {
    "push": {"z": 0.40}, "pull": {"z": -0.25},
    "whip-left": {"x": 0.9}, "whip-right": {"x": -0.9}, "whip-up": {"y": 0.8}, "whip-down": {"y": -0.8},
    "spin": {"rot": 10, "z": 0.2},
}
SHOT_ENTER_DUR = {"push": "42f", "pull": "36f", "whip-left": "40f", "whip-right": "40f", "whip-up": "36f", "whip-down": "36f", "spin": "42f"}
SHOT_EXIT_DUR = {"push": "20f", "pull": "24f", "whip-left": "18f", "whip-right": "18f", "whip-up": "18f", "whip-down": "18f", "spin": "20f"}
SHOT_ENTER_EASE, SHOT_EXIT_EASE = "auto", "auto"   # v3: role-menu scan (enter: settle/hit/lead-in/glide-in; exit: launch
# capped at 180 %W/s over the last 6 f, else brake/travel into the cut). Durations when "dur" is omitted: library ranges.
# legacy macros on the shot rig null ("on": "rig"): pose units (zoom multiplier, x/y half-canvas, rotation deg)
RIG_EXIT = {
    "push":  {"zoom": 1.35},  "pull": {"zoom": 0.8},
    "whip-left": {"x": -0.6}, "whip-right": {"x": 0.6}, "whip-up": {"y": -0.6}, "whip-down": {"y": 0.6},
    "spin": {"rotation": -10, "zoom": 1.2},
}
RIG_ENTER = {
    "push":  {"zoom": 0.82},  "pull": {"zoom": 1.25},
    "whip-left": {"x": 0.6},  "whip-right": {"x": -0.6}, "whip-up": {"y": 0.6}, "whip-down": {"y": -0.6},
    "spin": {"rotation": 10, "zoom": 0.85},
}
RIG_EXIT_DUR = {"push": "18f", "pull": "20f", "whip-left": "24f", "whip-right": "24f", "whip-up": "14f", "whip-down": "14f", "spin": "18f"}
RIG_ENTER_DUR = {"push": "24f", "pull": "24f", "whip-left": "30f", "whip-right": "30f", "whip-up": "24f", "whip-down": "24f", "spin": "24f"}
CH_BITS = {"scale": 1, "rotation": 2, "position_x": 4, "position_y": 8, "opacity": 16, "pitch": 32, "yaw": 64,
           "anchor_x": 128, "anchor_y": 256, "stretch_x": 512, "stretch_y": 1024, "position_z": 2048}
REQUIRED = ["scale", "rotation", "position_x", "position_y", "opacity"]

# ---------------------------------------------------------------- camera constants
CAM_CH = ("x", "y", "z", "rot", "pitch", "yaw", "zoom")
CAM0 = {"x": 0.0, "y": 0.0, "z": 0.0, "rot": 0.0, "pitch": 0.0, "yaw": 0.0, "zoom": 1.0}
PRESETS = ("arrive", "push", "punch", "whip", "move", "orbit", "dolly_zoom", "follow", "drift", "floor", "lock")
LOCK_REASONS = {"click": "36f", "read": "120f", "video": None, "endcard": None}   # default dur (None = to the shot end)
DRIFT_RATE = "0.12%/f"            # default drift zoom rate (7.2 %/s: above the 4.5 %/s CLEAR line, audit R2)
FLOOR_RATE = "3%W/s"              # default floor rate (average corner speed; <= 3 is still in the C-17 tempo bands, > 4.5 for > 1 s a creep plateau)
CAM_LEGACY = "keep"               # plan "camera_legacy": "auto" reads the retired camera eases (land, beat, exit, ...) as "auto"
CAM_ROOT, CAM_TILT, CAM_DOLLY = "@camera", "@camera.tilt", "@camera.dolly"   # nulls that follow the camera, for screen layers only (follow_poses)
CAM_FRONT, CAM_BACK = "@camera.front", "@camera.back"  # children of the last one that hold the screen layers (see screen_nulls)
CUT_EPS = 0.0005                  # s: the old view's last key sits this far before a cut frame
# motion budget: same definitions as the reference measurement (gap/cam analyze.py: per frame pair, 0.2 s mean)
CLEAR = {"zoom": 4.5, "pan": 3.0, "rot": 3.0}    # %/s, %W/s, deg/s
ANYM = {"zoom": 1.5, "pan": 1.0, "rot": 1.0}
LOCKED = {"zoom": 0.5, "pan": 0.3, "rot": 0.3}
BUDGET = {"clear": 0.55, "locked": 0.20, "shot_clear": 0.70, "hold": 0.7}   # refs: 63 %, 14 %, 0.81, holds 29 % of time
MARGIN = 75                        # px at 1920 wide, for "read" and "endcard" layers
READ_CAP = 0.035                   # on-screen cap height / H for "read" text


def find_exe():
    e = os.environ.get("ASTRACUT_EXE")
    if e and os.path.exists(e):
        return e
    if e and not getattr(find_exe, "said", False):
        find_exe.said = True
        print(f"WARN exe: ASTRACUT_EXE names {e}, which does not exist: the newest installed live-* build is used")
    c = glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "AstraCut", "MCP", "bin", "live-*", "starcut.exe"))
    if not c:
        sys.exit("starcut.exe not found: set ASTRACUT_EXE")
    return max(c, key=os.path.getmtime)


# ---------------------------------------------------------------- plan helpers
class Plan:
    def use_eases(self):
        """The eases as this plan means them: an older one keeps the picture it was made with. The table is shared."""
        EASE.update(EASE_V5 if self.v5 else EASE_V4)

    def __init__(self, path, out_dir=None):
        self.path = os.path.abspath(path)
        with open(path, encoding="utf-8") as f:
            self.p = json.load(f)
        lost = [k for k in ("project", "shots") if not self.p.get(k)] + (["canvas [w, h, fps]"] if len(self.p.get("canvas", [0] * 3)) != 3 else [])
        lost += [f"shots[{i}] {s.get('id', '')!r} {k}" for i, s in enumerate(self.p.get("shots") or []) for k in ("id", "start", "dur") if k not in s]
        if lost:
            sys.exit(f"{os.path.basename(path)}: missing " + ", ".join(lost[:8]) + "  (required fields: references/plan-format.md 1 and 2)")
        W, H, F = self.p.get("canvas", [1920, 1080, 60])
        self.W, self.H, self.F = W, H, F
        self.lens = self.p.get("lens", {})
        self.focal = self.lens.get("focal_mm", 50) / 72.0
        # outputs (project, rendered UI PNGs, export) resolve against --out DIR or the plan folder
        self.obase = os.path.abspath(out_dir) if out_dir else os.path.dirname(self.path)
        self.project = os.path.abspath(os.path.join(self.obase, self.p["project"]))
        self.assets = os.path.abspath(os.path.join(self.obase, self.p.get("assets", "assets")))
        self.warn = []
        self.fails = []    # FAIL lines (camlib camera checks, splitproxy); also in warn as "FAIL ..."
        self.info = []     # notes printed by check (auto scale, camera summary)
        self.cam = None    # CameraModel after compile_plan
        self.recs = []     # resolved layers after compile_plan
        self.budget = None
        # motion switches (plan-format section 1): "motion_version" 5 (default) | 4 | 3 (their keys byte for byte),
        # "structure" ("groups" (default) | "nulls" | false: shot root nulls, display names, timeline_names and, with
        # "groups", components as AstraCut groups = compound clips; visually the identity),
        # "curve_slots" ("sub" = CURVE_EPS sub-frame curve slots, default of version 4 | "frame" = the second curve
        # starts 1 f later, default of 5: the editor puts every key on the frame grid when it saves, so of two keys
        # 2 ms apart one is lost, and a layer that waits for its fade shows from the start of its clip)
        self.mv = int(self.p.get("motion_version", 5))
        self.v4 = self.mv >= 4
        self.v5 = self.mv >= 5
        self.motion_version = self.mv        # layerfx / assemble read this one
        self.use_eases()
        self.src = copy.deepcopy(self.p)     # the plan as written (seniorbar: unknown fields, roles, joins)
        st = self.p.get("structure", "groups")
        if st is True:
            st = "groups"
        if st not in ("groups", "nulls", False):
            raise ValueError(f"\"structure\": \"groups\" (default), \"nulls\" or false, got {st!r}")
        self.structure = st is not False
        self.structure_mode = st if st else None     # "groups" | "nulls" | None
        self.curve_slots = self.p.get("curve_slots", "sub" if self.mv == 4 else "frame")
        self.sub_slots = self.v4 and self.curve_slots != "frame"
        self.rig_info = {}   # rig key -> {"label", "comp", "macros": [...], "members"} (principles.py reads it)

    def t(self, v):
        """seconds from 1.5 / '18f' / None."""
        if v is None:
            return None
        if isinstance(v, str) and v.endswith("f"):
            return float(v[:-1]) / self.F
        return float(v)

    def snap(self, s):
        return round(s * self.F) / self.F

    def fr(self, s):
        return int(round(s * self.F))

    def ease(self, e):
        if e is None:
            return None
        if isinstance(e, list):
            return e
        if e not in EASE:
            raise ValueError(f"unknown ease {e!r}; use one of {list(EASE)} or [x1,y1,x2,y2]")
        return EASE[e]

    def zscale(self, z):
        F = self.focal
        return F / (F - z / 4.5)


def key_time(tl, dur):
    """Clip-local key time rounded to 6 decimals, never past the clip end: AstraCut's file validation rejects a key at
    round(dur, 6) > dur (a key at the cut of a 64 f clip: 1.066667 > 1.0666666666666667), and the headless runner then
    replays the whole set batch one command at a time (about 0.35 s per command)."""
    t6 = round(tl, 6)
    return t6 if t6 <= dur else math.floor(dur * 1e6) / 1e6


def bezier_y(c, x):
    """CSS cubic-bezier progress at time fraction x."""
    if c is None:
        return x
    x1, y1, x2, y2 = c
    lo, hi = 0.0, 1.0
    for _ in range(40):
        m = (lo + hi) / 2
        bx = 3 * (1 - m) ** 2 * m * x1 + 3 * (1 - m) * m ** 2 * x2 + m ** 3
        lo, hi = (m, hi) if bx < x else (lo, m)
    m = (lo + hi) / 2
    return 3 * (1 - m) ** 2 * m * y1 + 3 * (1 - m) * m ** 2 * y2 + m ** 3


def sub_curve(c, u1):
    """The curve of the first u1 (time fraction) of curve c, renormalised to [0, 1] (de Casteljau split),
    or False when it is not a valid AstraCut curve (then the caller bakes)."""
    if c is None:
        return None
    x1, y1, x2, y2 = c
    lo, hi = 0.0, 1.0
    for _ in range(50):
        m = (lo + hi) / 2
        bx = 3 * (1 - m) ** 2 * m * x1 + 3 * (1 - m) * m ** 2 * x2 + m ** 3
        lo, hi = (m, hi) if bx < u1 else (lo, m)
    t = (lo + hi) / 2
    yt = 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t ** 2 * y2 + t ** 3
    if abs(yt) < 0.02:
        return False
    q1 = (t * x1, t * y1)
    p12 = (x1 + (x2 - x1) * t, y1 + (y2 - y1) * t)
    q2 = (q1[0] + (p12[0] - q1[0]) * t, q1[1] + (p12[1] - q1[1]) * t)
    out = [q1[0] / u1, q1[1] / yt, q2[0] / u1, q2[1] / yt]
    if not (0 <= out[0] <= 1 and 0 <= out[2] <= 1 and abs(out[1]) <= 100 and abs(out[3]) <= 100):
        return False
    return [round(v, 6) for v in out]


def pose_at(pose, t):
    """AstraCut Camera::at: whole-pose keys, one curve per segment (left key), hold outside the keys."""
    keys = pose.get("keys") or []
    if not keys:
        return {k: pose.get(k, 1.0 if k == "zoom" else 0.0) for k in ("zoom", "x", "y", "z", "pitch", "yaw", "rotation")}
    ks = [k["time"] for k in keys]
    i = 0
    while i < len(ks) and ks[i] <= t + 1e-9:
        i += 1
    get = lambda k, n: k.get(n, 1.0 if n == "zoom" else 0.0)   # noqa: E731
    if i == 0 or i == len(keys):
        k = keys[0] if i == 0 else keys[-1]
        return {n: get(k, n) for n in ("zoom", "x", "y", "z", "pitch", "yaw", "rotation")}
    a, b = keys[i - 1], keys[i]
    u = (t - a["time"]) / max(b["time"] - a["time"], 1e-9)
    u = bezier_y(a.get("curve"), u)
    return {n: get(a, n) + (get(b, n) - get(a, n)) * u for n in ("zoom", "x", "y", "z", "pitch", "yaw", "rotation")}


def chan_at(lst, t, default):
    """AstraCut transform_at_keys for one channel: lst = [[t_abs, value, curve_after], ...] sorted."""
    if not lst:
        return default
    if t <= lst[0][0]:
        return lst[0][1]
    for (ta, va, ca), (tb, vb, _) in zip(lst, lst[1:]):
        if t < tb:
            u = (t - ta) / max(tb - ta, 1e-9)
            return va + (vb - va) * bezier_y(ca, u)
    return lst[-1][1]


def _bez_s(c, u):
    """Bezier parameter s where x(s) = u (CSS curve, bisection as AstraCut) and y(s)."""
    x1, y1, x2, y2 = c
    lo, hi = 0.0, 1.0
    for _ in range(60):
        m = (lo + hi) / 2
        bx = 3 * (1 - m) ** 2 * m * x1 + 3 * (1 - m) * m ** 2 * x2 + m ** 3
        lo, hi = (m, hi) if bx < u else (lo, m)
    s = (lo + hi) / 2
    return s, 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s ** 2 * y2 + s ** 3


def split_curve(c, u):
    """Exact de Casteljau split of CSS curve c at time fraction u -> (left, right), each renormalised to [0, 1]
    (left by (u, y), right by (1 - u, 1 - y)); a half whose y span is within 1e-6 of 0 falls back to linear (None);
    a half with no exact CSS curve (a renormalised control x outside [0, 1]) is False: bake it (bake_part).
    left reproduces c on [0, u], right on [u, 1]: c(x*u) = y*left(x), c(u + x(1-u)) = y + (1-y)*right(x)."""
    if c is None:
        return None, None
    u = min(max(float(u), 0.0), 1.0)
    if u <= 1e-9:
        return None, list(c)
    if u >= 1 - 1e-9:
        return list(c), None
    s, ym = _bez_s(c, u)
    x1, y1, x2, y2 = c
    lerp = lambda a, b: (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s)   # noqa: E731
    P0, P1, P2, P3 = (0.0, 0.0), (x1, y1), (x2, y2), (1.0, 1.0)
    P01, P12, P23 = lerp(P0, P1), lerp(P1, P2), lerp(P2, P3)
    P012, P123 = lerp(P01, P12), lerp(P12, P23)
    def half(xa, ya, xb, yb):
        # a renormalised control x outside [0, 1] (e.g. the right half of a curve with x2 = 0) has no exact CSS
        # curve: False, the caller bakes that part per frame (clamping it would change the timing)
        if not (-1e-6 <= xa <= 1 + 1e-6 and -1e-6 <= xb <= 1 + 1e-6):
            return False
        cl = lambda v: min(max(v, 0.0), 1.0)   # noqa: E731
        return [round(cl(xa), 6), round(ya, 6), round(cl(xb), 6), round(yb, 6)]
    left = right = None
    if abs(ym) > 1e-6:
        left = half(P01[0] / u, P01[1] / ym, P012[0] / u, P012[1] / ym)
    if abs(1 - ym) > 1e-6:
        right = half((P123[0] - u) / (1 - u), (P123[1] - ym) / (1 - ym), (P23[0] - u) / (1 - u), (P23[1] - ym) / (1 - ym))
    return left, right


def curve_slice(c, ua, ub):
    """The part of curve c between time fractions ua < ub, renormalised (two exact splits); False when it has no
    exact CSS curve (bake it)."""
    if c is None or (ua <= 1e-9 and ub >= 1 - 1e-9):
        return c
    left, _ = split_curve(c, ub) if ub < 1 - 1e-9 else (c, None)
    if ua <= 1e-9 or left is False:
        return left
    return split_curve(left, ua / ub)[1] if left is not None else None


def bake_part(t0, v0, t1, v1, c, ta, tb, F):
    """Keys [(t, v, None)] for the part [ta, tb] of the segment (t0, v0) -> (t1, v1) with curve c, one per frame of
    the plan fps (linear between): the fallback when split_curve has no exact CSS curve for that part."""
    val = lambda t: v0 + (v1 - v0) * bezier_y(c, (t - t0) / max(t1 - t0, 1e-12))   # noqa: E731
    ts = [ta] + [f / F for f in range(int(math.floor(ta * F + 1e-6)) + 1, int(math.ceil(tb * F - 1e-6)))] + [tb]
    ts = [t for i, t in enumerate(ts) if i == 0 or t > ts[i - 1] + 1e-9]
    return [(t, val(t), None) for t in ts]


def curve_pk(c):
    """Peak speed of a curve in units of its average speed (camlib.stats; linear = 1)."""
    return 1.0 if c is None else camlib.stats(c)["pk"]


def curve_t50(c):
    if c is None:
        return 0.5
    t = camlib.stats(c)["t50"]
    return 0.5 if t != t else t


def auto_frames(plan, d_eff, w, curve, ghost=None, minf=0, where=""):
    """motion v4 auto duration in frames of the plan fps: clamp(round(8 + 12 sqrt(d_eff/400) + m), 6, 40) at 60 fps
    (d_eff = effective travel, screen px at 1920; m = -2 / 0 / +1 / +2 for w < 60 / < 240 / < 700 / larger), then the
    ghost floor ceil(pk(curve) d_eff / ghost) (ghost px/f: GHOST_TEXT_PX text, GHOST_PX images, None = rig / blur),
    capped at 40 f (WARN past it)."""
    k = plan.F / 60.0
    m = -2 if w < 60 else 0 if w < 240 else 1 if w < 700 else 2
    f60 = min(max(int(math.floor(8 + 12 * math.sqrt(max(d_eff, 0.0) / 400.0) + m + 0.5)), 6), 40)
    f = max(1, int(round(f60 * k)))
    if ghost and d_eff > 0:
        need = int(math.ceil(curve_pk(curve) * d_eff / ghost - 1e-9))
        cap = int(round(40 * k))
        if need > cap:
            plan.warn.append(f"{where}: {d_eff:.0f} px travel needs {need} f to stay under the {ghost:.0f} px/f ghost limit "
                             f"(cap {cap} f): move it on a rig (shutter blur) or add blur_motion")
            need = cap
        f = max(f, need)
    return max(f, int(minf))


def stagger_offsets(plan, steps, n, shape="even", sid=""):
    """Cumulative start offsets (s) of n staggered units. steps: one step ("4f") or a list (cycled, shape ignored).
    shape (motion v4 default "jitter"): even | jitter (step x JITTER rotated by crc32(sid) % 7, no 1 f gap, CV >= 0.2) |
    decel (step*0.85^i, >= 2 f) | accel (decel reversed). Offsets are whole frames (gaps: layerfx.shape_steps)."""
    F = plan.F
    if isinstance(steps, list):
        out, cur = [], 0.0
        for i in range(n):
            out.append(cur)
            cur += plan.t(steps[i % len(steps)])
        return out
    st = plan.t(steps) * F
    if shape in (None, "even"):
        return [i * st / F for i in range(n)]
    if shape not in ("jitter", "decel", "accel"):
        raise ValueError(f"stagger shape {shape!r}: even, jitter, decel or accel")
    # one stagger law for layer rows, rig members, split words and assemble lanes: layerfx.shape_steps (whole-frame
    # gaps, no 1 f gap, jitter tuned up to CV >= 0.2 = the P-TIME bar even at 2 f steps)
    fr = [int(g) for g in layerfx.shape_steps(st, n, shape, sid)]
    out, cur = [0.0], 0
    for s in fr:
        cur += s
        out.append(cur / F)
    return out[:n]


def parse_rate(v, kind, F):
    """Drift rates -> per frame. zoom: '0.12%/f' | '6%/s' | number (%/s) -> magnification fraction per frame.
    pan: '4%W/s' | '1.5px/f' | number (%W/s) -> fraction of W per frame. roll: number (deg/s) | '0.1deg/f' -> deg/frame."""
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return {"zoom": v / 100 / F, "pan": v / 100 / F, "roll": v / F}[kind]
    s = str(v).replace(" ", "")
    m = re.match(r"^([-+0-9.]+)(%W/s|%W/f|%/s|%/f|px/f|px/s|deg/s|deg/f)$", s)
    if not m:
        raise ValueError(f"drift rate {v!r}: use e.g. '0.12%/f', '6%/s', '4%W/s', '1.5px/f', '3deg/s'")
    x, u = float(m.group(1)), m.group(2)
    per_f = {"%/s": x / 100 / F, "%/f": x / 100, "%W/s": x / 100 / F, "%W/f": x / 100,
             "px/f": x, "px/s": x / F, "deg/s": x / F, "deg/f": x}[u]
    return per_f   # px units are converted by the caller (needs W)


# ---------------------------------------------------------------- 3D model (AstraCut motion.rs/model.rs in numpy)
def rot3(pitch, yaw, rot):
    """motion.rs world(): Rx(pitch) * Ry(yaw) * Rz(rotation), degrees, nalgebra right-handed axes."""
    a, b, c = math.radians(pitch), math.radians(yaw), math.radians(rot)
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    Rx = np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]])
    Ry = np.array([[cb, 0, sb], [0, 1, 0], [-sb, 0, cb]])
    Rz = np.array([[cc, -sc, 0], [sc, cc, 0], [0, 0, 1]])
    return Rx @ Ry @ Rz


def rotc(pitch, yaw, rot):
    """camera.rs Rig::view: the camera's own axes (columns: right, down, forward) = Ry(yaw) * Rx(pitch) * Rz(rotation).
    Not the order of a null (rot3): a camera pans about the upright axis first and tilts then, so the horizon stays level."""
    return rot3(0, yaw, 0) @ rot3(pitch, 0, rot)


class Geo:
    """Where AstraCut draws a layer (layer_camera on). Source: motion.rs world()/view()/plane(), model.rs depth_scale.
    - A layer whose channels are (px, py, z) has its centre at the 3D point (px*hx, py*hy, -z*hz/4.5); its world size
      is the size plan.py asked for divided by the z compensation.
    - A null pose is T(x*hx, y*hy, -z*hz) Rx Ry Rz S(zoom); chains multiply root first.
    - The camera is /camera itself (its own keys on the top timeline): it looks at (x*hx, y*hy, 0) along
      Ry(yaw) Rx(pitch) Rz(rotation) from (1 - z)*F*hz away (F = focal_mm/72). World layers are seen through
      inv(C) * rigs, C = that pose (times the rig the camera rides on = motion.camera_parent). A point at eye depth Z
      lands at centre + zoom*F*hz*(X, Y)/Z.
    hx, hy = W/2, H/2; hz = 2*max(W, H)."""

    def __init__(self, W, H, F):
        self.W, self.H, self.F = W, H, F
        self.hx, self.hy, self.hz = W / 2, H / 2, 2.0 * max(W, H)

    def null(self, pose):
        M = np.eye(4)
        M[:3, :3] = rot3(pose.get("pitch", 0), pose.get("yaw", 0), pose.get("rotation", 0)) * min(max(pose.get("zoom", 1), 0.05), 50)
        M[:3, 3] = (pose.get("x", 0) * self.hx, pose.get("y", 0) * self.hy, -pose.get("z", 0) * self.hz)
        return M

    def cam_world(self, v):
        """plan camera value -> 4x4 pose of the camera, moved to its target's distance (identity = the frame at rest)."""
        M = np.eye(4)
        M[:3, :3] = rotc(v["pitch"], v["yaw"], v["rot"])
        M[:3, 3] = np.array([v["x"] * self.hx, v["y"] * self.hy, 0.0]) + M[:3, 2] * (self.F * v["z"] * self.hz)
        return M

    def view(self, v, parent_w=None, layer_w=None, screen=False):
        """4x4: layer space (before its rigs) -> eye space (+Z into the screen)."""
        E = np.eye(4)
        E[2, 3] = self.F * self.hz
        if screen:
            return E
        Wc = self.cam_world(v)
        if parent_w is not None:
            Wc = parent_w @ Wc
        rel = np.linalg.inv(Wc)
        if layer_w is not None:
            rel = rel @ layer_w
        return E @ rel

    def plane_h(self, V, P0, eu, ev, zoom=1.0):
        """3x3 homography: plane coords (u, v, 1) around P0 along eu/ev -> (K*X, K*Y, Z), screen offset = first two / Z."""
        K = zoom * self.F * self.hz
        A = np.array([[K, 0, 0, 0], [0, K, 0, 0], [0, 0, 1, 0]], float) @ V
        return np.column_stack([A[:, :3] @ eu, A[:, :3] @ ev, A @ np.append(P0, 1.0)])


class RigPoser:
    """Evaluates rig nulls (pose keys as written to /motion/nulls) and their world matrices."""

    def __init__(self, geo, nulls):
        self.geo, self.nulls, self._cache = geo, nulls, {}

    def world(self, name, t):
        if not name:
            return None
        key = (name, round(t, 6))
        if key not in self._cache:
            M, n = np.eye(4), name
            for _ in range(64):
                if not n:
                    break
                nd = self.nulls[n]
                M = self.geo.null(pose_at(nd["pose"], t)) @ M
                n = nd.get("_parent")
            self._cache[key] = M
        return self._cache[key]


class Rec:
    """A resolved layer: rest values, channel key lists (absolute times), roles and the commands to emit.

    motion v4 attributes (read by principles.py; also set under motion_version 3, then without macros):
      rec.component  rig key of the layer's component (shot-local or plan rig; a "<rig>·2" chain level reports its
                     base rig), or None (shot root, screen layers, no rig). (rec.comp stays the float z compensation.)
      rec.label      display label: L["label"] or the prettified id
      rec.mech       True for mechanical layers ("mech": true, or any "spin" macro): exempt from P-SLOW
      rec.macros     generated macro records [{"kind", "t" (absolute s), "dur" (s), "params": {...}}], kind one of
                     spring | antic | press | arc | squash | spin | follow | pivot (params: spring over/zeta/h (frames)/
                     legs/ch; antic amount; press depth/over/zeta/ring/peak (s); arc arc/chord/side; squash amount/
                     axis/on/t_land; spin deg_per_s/ramp [in, out] frames; follow rig/ch/lag (frames)/drag/settle)
    Rig-level macros (rig in / antic / spring / press / arc / follow sources) are in plan.rig_info[rig key]:
      {"label", "display", "shot", "macros": [...same records...], "members": [layer ids], "chain": [level keys]}."""

    def __init__(self, **kw):
        self.__dict__.update(kw)

    def val(self, ch, t):
        lst = self.chk.get(ch)
        t = min(max(t, self.c0), self.c1)
        return chan_at(lst, t, self.base_vals.get(ch, 0.0)) if lst else self.base_vals.get(ch, 0.0)

    def plane(self, t, geo):
        """(P0, eu, ev, w, h) in layer space (before rigs): centre, unit axes, world size."""
        px, py, pz = self.val("position_x", t), self.val("position_y", t), self.val("position_z", t)
        R = rot3(self.val("pitch", t), self.val("yaw", t), self.val("rotation", t))
        s = self.val("scale", t) / (self.base_vals.get("scale", 1.0) or 1.0)
        w, h = (self.wsize[0] * s, self.wsize[1] * s) if self.wsize else (0.0, 0.0)
        return np.array([px * geo.hx, py * geo.hy, -pz * geo.hz / 4.5]), R[:, 0], R[:, 1], w, h

    def point(self, t, geo, at=None):
        """Layer-space point: the centre, the hotspot (cursor tip) or `at` = [ax, ay] fractions of the box."""
        P0, eu, ev, w, h = self.plane(t, geo)
        if at is not None:
            return P0 + eu * (at[0] - 0.5) * w + ev * (at[1] - 0.5) * h
        if self.hot is not None:
            s = self.val("scale", t) / (self.base_vals.get("scale", 1.0) or 1.0)
            return P0 + eu * self.hot[0] * s + ev * self.hot[1] * s
        return P0


def ui_size(spec, size=1.0):
    """Display size [w, h] and cursor tip of a ui part without rendering it (check mode): mirrors ui.render's
    W/H for card/pill (shadow pad), cursor (size + 24), ring, glow (2r), bg; unknown types use w/h."""
    try:     # ui.display_size knows shadow presets/lists, glow and edge_light pads and every part type
        d, tip = ui.display_size(spec)
        if d:
            return [d[0] * size, d[1] * size], ([tip[0] * size, tip[1] * size] if tip else None)
    except Exception:
        pass
    typ = spec.get("type")
    if typ in ("card", "pill"):
        try:     # preset name, dict or list (same pad formula as ui.render)
            shs = ui.shadow_list(spec.get("shadow"))
        except Exception:
            shs = []
        pad = int(math.ceil(ui.shadow_pad(shs))) if shs else spec.get("pad", 2)
        pad = max(pad, spec.get("pad", 2))
        return [(spec["w"] + 2 * pad) * size, (spec["h"] + 2 * pad) * size], None
    if typ == "cursor":
        s = spec.get("size", 34)
        return [(s + 24) * size, (s + 24) * size], [-s / 2 * size, -s / 2 * size]
    if "w" in spec and "h" in spec:
        return [spec["w"] * size, spec["h"] * size], None
    if "r" in spec:
        return [2 * spec["r"] * size, 2 * spec["r"] * size], None
    if "size" in spec:
        return [spec["size"] * size, spec["size"] * size], None
    return None, None


# ---------------------------------------------------------------- camera: moves, presets, composition, keys
class Move:
    """One additive camera contribution on one channel, in frames. kind 'ease': d over f0..f1 with curve;
    'step': d from f0 on; 'samp': per-frame deltas samp[i] at f0+i (linear between, samp[0] = 0).
    Channel 'lm' = log magnification (screen-space zoom): z = 1 - (1 - z_linear) * exp(-lm)."""
    __slots__ = ("f0", "f1", "ch", "d", "curve", "kind", "samp", "src")

    def __init__(self, f0, f1, ch, d, curve=None, kind="ease", samp=None, src=""):
        if kind == "ease" and f1 <= f0:
            kind, f1 = "step", f0
        self.f0, self.f1, self.ch, self.d, self.curve, self.kind, self.samp, self.src = f0, f1, ch, d, curve, kind, samp, src
        if kind == "samp":
            self.d = samp[-1]

    def at(self, f, left=False):
        if self.kind == "step":
            return self.d if (f > self.f0 or (f == self.f0 and not left)) else 0.0
        if f <= self.f0:
            return 0.0
        if f >= self.f1:
            return self.d
        if self.kind == "samp":
            i = f - self.f0
            k = min(int(i), len(self.samp) - 2)
            return self.samp[k] + (self.samp[k + 1] - self.samp[k]) * (i - k)
        return self.d * bezier_y(self.curve, (f - self.f0) / (self.f1 - self.f0))


class CameraModel:
    """The plan camera as a function of the frame, and its keys.

    value(f) = raw track(f) + moves of the shot that contains f.
    - raw track: the legacy keyed list (plan + shot raw keys, absolute times, missing values carry over, "cut" keys
      reset to the defaults and jump). Stored as ease moves between keys and steps at cuts.
    - shot moves: presets, enter/exit macros and drift of that shot, all additive. They exist only inside the shot,
      so every shot start is a cut for them. Absolute targets (push "to", orbit [a, b], follow) are solved against
      settled(f) = raw(f) + the floor at f + the full delta of the shot's earlier moves.
    v3 composition (gap2/spec 1.1-1.8, 4.1): camera(f) = raw keys + floor(f) + sum of bells(f).
    - floor: one per shot ("floor", or the "drift" alias), curve creep over the whole shot, ramp-out >= 18 f into a
      lock and ramp-in >= 12 f after it, direction "auto" = the enter move's zoom direction.
    - roles by position: a preset starting on the shot's first frame is the enter, one ending on the last frame the
      exit, the rest mid. Enter curves used mid-shot swap to their mid twin, curves that end at speed off the cut
      swap to brake (WARN). "ease": "auto" (the default) = deterministic role-menu scan (camlib.choose); omitted
      "dur" = library range by hash (camlib.pick_dur). Zoom deltas move in log magnification ('lm').
    - multi-axis moves desync per channel group (zoom / pan / orient, camlib.desync_auto), "stage" for long moves,
      per-channel "ease" objects; the exit is capped at 180 %W/s over the last 6 f (amplitude scaled, INFO).
    Keys: one whole-pose key track (one curve per segment, as AstraCut keys work). An interval keeps one key with
    its curve when every move in it spans exactly that interval with the same curve (or all are linear); otherwise
    it is baked every frame with linear keys. At a cut the old view keeps its last value until CUT_EPS before the
    cut frame and the new view starts on the cut frame."""

    def __init__(self, plan, geo, rigs, recs):
        self.plan, self.geo, self.rigs, self.recs = plan, geo, rigs, recs
        self.base = dict(CAM0)
        self.raw, self.raw_frames, self.cut_frames = [], [], set()
        self.shots = []
        self.parent = None          # rig name the camera root rides on (legacy camera_parent)
        self.keys = []              # [(t, value, curve)]
        self.baked = 0
        self.zoom_used = False
        self.groups = []            # v3: one record per preset / macro / floor (camlib.camera_checks reads them)
        self.hist = []              # move groups in compose order (auto-ease variety rules)
        self.prev_dur, self.dur_used = None, {}
        self.whip_cap_used = False
        self.prev_end, self.prev_enter_family = None, None
        self._ktimes = None

    # ---- raw keyed track (legacy semantics)
    def build_raw(self, items):
        plan = self.plan
        items = sorted(items, key=lambda k: (plan.fr(k["t"]), bool(k.get("cut"))))
        prev, last_f, last_curve, last_moves, first_f = None, None, None, {}, None
        for k in items:
            f = plan.fr(k["t"])
            given = {ch: float(k[ch]) for ch in CAM_CH if ch in k}
            if "rotation" in k:
                given["rot"] = float(k["rotation"])
            v = dict(CAM0) if (k.get("cut") or prev is None) else dict(prev)
            v.update(given)
            if prev is None or (f == first_f and not self.raw):
                self.base, first_f = v, f
            elif k.get("cut"):
                for ch in CAM_CH:
                    if v[ch] != prev[ch]:
                        self.raw.append(Move(f, f, ch, v[ch] - prev[ch], kind="step", src="cut"))
                self.cut_frames.add(f)
                last_moves = {}
            elif f == last_f:     # same frame, not a cut: the later key replaces the earlier one
                for ch in CAM_CH:
                    dd = v[ch] - prev[ch]
                    if dd and ch in last_moves:
                        last_moves[ch].d += dd
                    elif dd:
                        self.raw.append(Move(f, f, ch, dd, kind="step", src="key"))
            else:
                last_moves = {}
                for ch in CAM_CH:
                    if v[ch] != prev[ch]:
                        m = Move(last_f, f, ch, v[ch] - prev[ch], last_curve, src="key")
                        self.raw.append(m)
                        last_moves[ch] = m
            self.raw_frames.append(f)
            prev, last_f = v, f
            last_curve = plan.ease(k.get("ease")) if k.get("ease") else None

    def raw_at(self, f, left=False):
        v = dict(self.base)
        for m in self.raw:
            if m.f0 <= f:
                v[m.ch] += m.at(f, left)
        return v

    # ---- evaluation
    def shot_at(self, f, left=False):
        for i, sh in enumerate(self.shots):
            if sh["f0"] <= f < sh["f1"] or (f == sh["f1"] and i == len(self.shots) - 1):
                if left and f == sh["f0"] and i > 0 and self.shots[i - 1]["f1"] == f:
                    return self.shots[i - 1]
                return sh
        return None

    def value(self, f, left=False):
        v = self.raw_at(f, left)
        sh = self.shot_at(f, left)
        lm = 0.0
        if sh:
            for m in sh.get("moves", ()):
                if m.f0 <= f:
                    if m.ch == "lm":
                        lm += m.at(f, left)
                    else:
                        v[m.ch] += m.at(f, left)
        return self._fold(v, lm)

    @staticmethod
    def _fold(v, lm):
        """Log-magnification moves onto the push fraction: magnification 1/(1 - z) times exp(lm)."""
        if lm:
            v["z"] = 1.0 - (1.0 - v["z"]) * math.exp(-lm)
        return v

    def settled(self, sh, f):
        """raw(f) + the floor / carry at f + the full delta of every other move of the shot so far."""
        v = self.raw_at(f)
        lm = 0.0
        for m in sh["moves"]:
            dv = m.at(f) if m.src in ("floor", "carry") else m.d
            if m.ch == "lm":
                lm += dv
            else:
                v[m.ch] += dv
        return self._fold(v, lm)

    def lm_of(self, z_from, z_to):
        """log-magnification delta of a push fraction change."""
        return math.log(max(1.0 - z_from, 1e-6) / max(1.0 - z_to, 1e-6))

    def add(self, sh, m):
        if m.kind == "samp" and not any(abs(s) > 1e-9 for s in m.samp):
            return
        if m.kind != "samp" and abs(m.d) < 1e-9:
            return
        sh["moves"].append(m)

    # ---- geometry helpers
    def parent_w(self, f):
        return self.rigs.world(self.parent, f / self.plan.F) if self.parent else None

    def find(self, sh, ref):
        # an "assemble" hero is replaced by its parts: its id targets the plate (same canvas and geometry as the one-piece)
        for lid in (f"{sh['id']}.{ref}", ref, f"{sh['id']}.{ref}.plate", f"{ref}.plate"):
            for r in self.recs:
                if r.lid == lid:
                    if r.screen is True:
                        raise ValueError(f"shot {sh['id']}: camera target {ref!r} is a screen layer (it does not move with the camera)")
                    return r
        raise ValueError(f"shot {sh['id']}: camera target {ref!r} is not a layer (use the layer id, '<shot>.<id>' or [x, y] px)")

    def locate(self, sh, ref, f, at=None):
        """World point (camera-parent space) of a target at frame f: layer id or [x, y(, z)] px on the z=0 plane."""
        g = self.geo
        if isinstance(ref, (list, tuple)):
            P = np.array([float(ref[0]), float(ref[1]), -(float(ref[2]) if len(ref) > 2 else 0.0) * g.hz / 4.5])
        else:
            rec = ref if isinstance(ref, Rec) else self.find(sh, ref)
            t = f / self.plan.F
            P = rec.point(t, g, at)
            Wl = self.rigs.world(rec.rig, t)
            if Wl is not None:
                P = (Wl @ np.append(P, 1.0))[:3]
        pw = self.parent_w(f)
        if pw is not None:
            P = (np.linalg.inv(pw) @ np.append(P, 1.0))[:3]
        return P

    def eye(self, P, v):
        """Eye-space point of P (camera-parent space) for camera value v."""
        g = self.geo
        R = rotc(v["pitch"], v["yaw"], v["rot"])
        q = R.T @ (P - np.array([v["x"] * g.hx, v["y"] * g.hy, 0.0]))
        q[2] += g.F * g.hz * (1 - v["z"])
        return q

    def screen(self, P, v):
        q = self.eye(P, v)
        K = v["zoom"] * self.geo.F * self.geo.hz
        return np.array([K * q[0] / q[2], K * q[1] / q[2]]), q[2]

    def solve(self, P, v, s, Zt=None):
        """Camera root x/y (and p when the eye depth Zt is given) that put P at screen offset s (px from the centre),
        rotation and 2D zoom taken from v. Closed form of view(): P - c = R*(sx*Z/K, sy*Z/K, Z - D), c_z = 0."""
        g = self.geo
        R = rotc(v["pitch"], v["yaw"], v["rot"])
        K = v["zoom"] * g.F * g.hz
        a, b = s[0] / K, s[1] / K
        den = R[2, 0] * a + R[2, 1] * b + R[2, 2]
        if Zt is None:
            p = v["z"]
            D = g.F * g.hz * (1 - p)
            Z = (P[2] + R[2, 2] * D) / den
        else:
            Z = Zt
            D = (Z * den - P[2]) / R[2, 2]
            p = 1 - D / (g.F * g.hz)
        c = P - R @ np.array([a * Z, b * Z, Z - D])
        return c[0] / g.hx, c[1] / g.hy, p

    def frame_off(self, fr):
        return np.array([(fr[0] - 0.5) * self.plan.W, (fr[1] - 0.5) * self.plan.H])

    # ---- presets (shot-relative frames already resolved to absolute f0)
    def dur(self, spec, default):
        return max(1, self.plan.fr(self.plan.t(spec.get("dur", default))))

    def offsets(self, d, where):
        out = {}
        for k, v in (d or {}).items():
            k2 = {"rotation": "rot"}.get(k, k)
            if k2 not in ("x", "y", "z", "rot", "pitch", "yaw"):
                raise ValueError(f"{where}: unknown camera offset {k!r} (x, y, z, rot, pitch, yaw)")
            out[k2] = float(v)
        return out

    def log(self, sh, f0, f1, text):
        sh["log"].append((f0, f1, text))

    # ---- v3: roles, eases, durations, desync, group records (camlib)
    OPT_KEYS = ("dur", "ease", "desync", "stage", "fix", "keep_dir", "cap")

    def role_of(self, sh, f0, f1):
        """enter = starts on the shot's first frame, exit = reaches its end on the shot's last frame, else mid."""
        if f0 <= sh["f0"]:
            return "enter"
        return "exit" if f1 >= sh["f1"] - 1 else "mid"

    def nominal_role(self, sh, f0, preset, spec):
        if f0 <= sh["f0"]:
            return "enter"
        d = self.dur(spec, "1f") if "dur" in spec else camlib.scale_dur(camlib.PRESET_DUR.get(preset, (24, 60))[0], self.plan.F)
        return self.role_of(sh, f0, f0 + d)

    def ease_spec(self, spec):
        """"ease" of a preset -> {'*': e, ch: e}; e = 'auto' | (name, curve). Per-channel objects take channel names
        (x y z rot pitch yaw) or groups (zoom, pan, orient); "camera_legacy": "auto" reads retired names as auto."""
        legacy = self.plan.p.get("camera_legacy", CAM_LEGACY) == "auto"

        def one(x):
            if x is None or x == "auto":
                return "auto"
            if isinstance(x, (list, tuple)):
                return (camlib.name_of(list(x), EASE), list(x))
            if legacy and x in camlib.RETIRED:
                return "auto"
            return (x, self.plan.ease(x))
        e = spec.get("ease", "auto")
        if not isinstance(e, dict):
            return {"*": one(e)}
        out = {"*": one(e.get("*", e.get("default", "auto")))}
        grp = {"zoom": ("z",), "pan": ("x", "y"), "orient": ("rot", "pitch", "yaw"), "rotation": ("rot",)}
        for k, x in e.items():
            if k in ("*", "default"):
                continue
            for ch in grp.get(k, (k,)):
                if ch not in ("x", "y", "z", "rot", "pitch", "yaw"):
                    raise ValueError(f"camera ease object: unknown channel {k!r} (x y z rot pitch yaw, zoom pan orient)")
                out[ch] = one(x)
        return out

    def swap_role_curve(self, sh, f0, f1, preset, name, c, spec):
        """Section 1.4.6: an enter curve (starts at speed) used off the shot's first frame becomes its mid twin, a curve
        that ends at speed off the shot's last frame becomes brake. GLIDE curves (linear, cruise) stay."""
        if c is None or spec.get("fix") is False or camlib.family_of(name, c) == "GLIDE":
            return name, c
        st = camlib.stats(c)
        if f0 > sh["f0"] and st["v0"] > 0.1:
            tw = "pan" if self.plan.v5 else camlib.TWIN_OF.get(name) or ("lead" if st["pos"] < 0.33 else "travel")
            self.plan.warn.append(f"cam enter-curve mid-shot {sh['id']} f{f0} {preset}: '{name}' starts at speed "
                                  f"(v0 {st['v0']:.1f}x avg); using '{tw}' (auto-fixed; \"fix\": false keeps it)")
            name, c = tw, camlib.LIB[tw]["curve"]
            st = camlib.stats(c)
        if f1 < sh["f1"] - 1 and st["v1"] > 0.1:
            self.plan.warn.append(f"cam exit-curve not at cut {sh['id']} f{f0}-f{f1} {preset}: '{name}' ends at speed "
                                  f"(v1 {st['v1']:.1f}x avg) before the cut f{sh['f1']}; using '{'pan' if self.plan.v5 else 'brake'}' "
                                  f"(auto-fixed)")
            name = "pan" if self.plan.v5 else "brake"
            c = camlib.LIB[name]["curve"]
        return name, c

    def pick(self, sh, f0, preset, spec, role, old_dur):
        """Duration (frames) and curves of a preset: (d, {'*' | ch: (name, curve)}, info). Explicit "dur" stays;
        "ease": "auto" = camlib.choose; omitted "dur" with a library curve = camlib.pick_dur (hash of plan file, shot,
        item, preset), else the v2 default old_dur."""
        plan = self.plan
        k60 = plan.F / 60.0
        es = self.ease_spec(spec)
        explicit = "dur" in spec
        room = max(1, sh["f1"] - sh["f0"]) if role == "exit" else max(1, sh["f1"] - f0)
        d = min(self.dur(spec, old_dur), room) if explicit else None
        main, auto = es["*"], False
        if main == "auto" and any(k != "*" and v != "auto" for k, v in es.items()):
            main = next(v for k, v in es.items() if k != "*" and v != "auto")
        if main == "auto" and plan.v5:
            nm, d60, auto = self.pick5(preset, role, spec), None, True
            main = (nm[0], camlib.LIB[nm[0]]["curve"])
            if not explicit:
                d = min(camlib.scale_dur(nm[1], plan.F), room)
        elif main == "auto":
            nom = camlib.PRESET_DUR.get(preset, (24, 60))[0]
            d60 = d / k60 if explicit else min(nom, room / k60)
            prev_enter = self.prev_enter_family if role == "enter" else None
            nm, broken = camlib.choose(preset, role, d60, explicit, self.hist, len(self.shots), self.prev_end, prev_enter,
                                       sh.get("_enter_family"), cap=room / k60)
            main, auto = (nm, camlib.LIB[nm]["curve"]), True
        key = (os.path.basename(plan.path), sh["id"], getattr(self, "_cur", {}).get("i", 0), preset)
        if not explicit and d is None:
            if main[0] in camlib.LIB and camlib.LIB[main[0]]["role"] not in ("floor",):
                d60 = camlib.pick_dur(main[0], key, prev=self.prev_dur, used=self.dur_used.get(preset), cap=room / k60)
                d = min(camlib.scale_dur(d60, plan.F), room)
            else:
                d = min(self.dur(spec, old_dur), room)
        d = max(1, d)
        f1 = sh["f1"] if role == "exit" else f0 + d
        g0 = sh["f1"] - d if role == "exit" else f0
        out = {}
        for k, e in es.items():
            e = main if e == "auto" else e
            out[k] = self.swap_role_curve(sh, g0, f1, preset, e[0], e[1], spec)
        return d, out, {"auto_ease": auto, "auto_dur": not explicit}

    def pick5(self, preset, role, spec):
        """motion_version 5 "auto" camera move -> (curve, frames at 60 fps): pan 45-80 f, truck 55-80 f for sideways travel of a
        quarter frame or more, 20-36 f after a cut, exits that only accelerate. The size of the move places it in its band."""
        side = max(abs(float(spec.get("x", 0) or 0)), abs(float(spec.get("y", 0) or 0))) if preset in ("move", "whip") else 0.0
        zoom = abs(math.log(max(float(spec.get("ratio", 1.2 if preset == "punch" else 1.25)), 1e-3))) if preset in ("push", "punch") else 0.0
        u = min(max(side, zoom / math.log(2)), 1.0)
        if preset == "follow":
            return "cruise", 60
        if role == "exit":
            return "launch", 24
        if role == "enter":
            return "settle", 36 if preset != "arrive" else 44
        if preset == "whip":
            return "truck", 30
        if side >= 0.5:
            return "truck", int(round(55 + 25 * u))
        return "pan", 80 if preset in ("orbit", "dolly_zoom") else int(round(45 + 35 * u))

    def amps(self, sh, f, ds):
        """Corner amplitude (%W) per channel group of a delta dict (x y lm z rot pitch yaw zoom)."""
        g = self.geo
        M = 1.0 / max(1.0 - self.settled(sh, f)["z"], 1e-6)
        zoom = abs(ds.get("lm", 0.0)) * camlib.LOG_W + abs(ds.get("zoom", 0.0)) * camlib.LOG_W
        if "z" in ds:
            zc = self.settled(sh, f)["z"]
            zoom += abs(self.lm_of(zc, zc + ds["z"])) * camlib.LOG_W
        pan = math.hypot(ds.get("x", 0.0) * g.hx, ds.get("y", 0.0) * g.hy) / self.plan.W * 100 * M
        ori = math.hypot(ds.get("rot", 0.0) * camlib.DEG_W, math.hypot(ds.get("pitch", 0.0), ds.get("yaw", 0.0)) * camlib.TILT_W)
        out = {}
        if any(c in ds for c in ("lm", "z", "zoom")):
            out["zoom"] = zoom
        if "x" in ds or "y" in ds:
            out["pan"] = pan
        if any(c in ds for c in ("rot", "pitch", "yaw")):
            out["orient"] = ori
        return out

    GROUP_OF = {"lm": "zoom", "z": "zoom", "zoom": "zoom", "x": "pan", "y": "pan", "rot": "orient", "pitch": "orient", "yaw": "orient"}

    def frames_of(self, v):
        """+30f / -4f / "4f" / 4 (frames) -> int frames at the plan rate (numbers are frames)."""
        if isinstance(v, (int, float)):
            return int(round(v))
        s = str(v).replace(" ", "")
        sign = -1 if s.startswith("-") else 1
        return sign * int(round(self.plan.t(s.lstrip("+-")) * self.plan.F))

    def place(self, sh, f0, d, ds, eases, role, preset, spec, src, info=None, steps=None, sync=False):
        """Per-channel ease Moves for ds {ch: delta} from f0 over d frames with the desync / stage offsets (section
        1.6), the steps {ch: delta} at f0 (arrive offsets), and the move-group record. Returns the record."""
        k60 = self.plan.F / 60.0
        f1 = f0 + d
        ds = {ch: v for ch, v in ds.items() if abs(v) > 1e-12}
        steps = {ch: v for ch, v in (steps or {}).items() if abs(v) > 1e-12}
        am = self.amps(sh, f0, ds)
        top = max(am.values()) if am else 0.0
        sig = {g: a for g, a in am.items() if a >= 1.0 and a >= 0.25 * top}
        off = {g: [0, 0, False] for g in am}
        mode = spec.get("desync", "auto")
        stage = spec.get("stage") or {}
        if not sync and mode not in (False, "off", "none") and isinstance(mode, (str, bool)) and len(sig) >= 2:
            for g, (s0, e0, tw) in camlib.desync_auto(d / k60, role, sig, sh.get("_si", 0)).items():
                off[g] = [int(round(s0 * k60)), int(round(e0 * k60)), tw]
        chan_off = {}
        if isinstance(mode, dict):
            for k, v in mode.items():
                for ch in ({"zoom": ("lm", "z"), "pan": ("x", "y"), "orient": ("rot", "pitch", "yaw")}.get(k, ("lm" if k == "z" else k,))):
                    chan_off.setdefault(ch, [0, 0])[1] = self.frames_of(v)
        for k, v in stage.items():
            for ch in ({"zoom": ("lm", "z"), "pan": ("x", "y"), "orient": ("rot", "pitch", "yaw")}.get(k, ("lm" if k == "z" else k,))):
                chan_off.setdefault(ch, [0, 0])[0] = self.frames_of(v)
        co = {}
        for ch in ds:
            s0, e0, tw = off.get(self.GROUP_OF.get(ch, "pan"), [0, 0, False])
            if ch in chan_off:
                s0, e0 = s0 + chan_off[ch][0], e0 + chan_off[ch][1]
            co[ch] = [s0, e0, tw]
        # late ends stay inside the shot and before the next move / lock; the shortfall moves the other ends earlier
        if role != "exit" and co:
            lim = min([sh["f1"]] + [s for s in sh.get("_starts", []) if s > f0] + [a for a, b, _ in sh["locks"] if a > f0])
            late = max([o[1] for o in co.values()] + [0])
            if late > 0 and f1 + late > lim:
                short = f1 + late - max(lim, f1)
                for ch in co:
                    co[ch][1] -= short
        chans, moves = {}, []
        for ch, val in ds.items():
            g = self.GROUP_OF.get(ch, "pan")
            s0, e0, tw = co[ch]
            nm, c = eases.get(ch if ch != "lm" else "z") or eases.get(g) or eases["*"]
            if tw and nm in camlib.TWIN_OF:
                nm = camlib.TWIN_OF[nm]
                c = camlib.LIB[nm]["curve"]
            a, b = f0 + max(0, s0), f1 + e0
            if role == "exit":
                b = min(b, sh["f1"])
            b = max(b, a + 2) if d >= 2 else max(b, a + 1)
            m = Move(a, b, ch, val, c, src=src)
            self.add(sh, m)
            moves.append(m)
            chans[ch] = (a, b, nm, c, val)
        for ch, val in (steps or {}).items():
            self.add(sh, Move(f0, f0, ch, val, kind="step", src=src))
        return self.record(sh, preset, role, f0, f1, d, chans, moves, eases["*"][0], info, am)

    def record(self, sh, preset, role, f0, f1, d, chans, moves, name, info=None, am=None):
        k60 = self.plan.F / 60.0
        if chans:     # the name of the move = the curve of its largest channel group
            big = max(chans.items(), key=lambda kv: (am or {}).get(self.GROUP_OF.get(kv[0], "pan"), 0.0))
            name = big[1][2]
        fam = camlib.family_of(name, camlib.curve_of(name) or EASE.get(name))
        z = [v[4] for ch, v in chans.items() if ch in ("lm", "z")]
        g = {"shot": sh["id"], "si": sh.get("_si", 0), "preset": preset, "role": role, "name": name, "family": fam,
             "f0": f0, "f1": f1, "f1e": max([v[1] for v in chans.values()] + [f1]), "dur": d,
             "dur_auto": bool((info or {}).get("auto_dur")), "ease_auto": bool((info or {}).get("auto_ease")),
             "amps": {k: v for k, v in (am or {}).items() if v >= 0.05}, "chans": chans, "moves": moves,
             "zsign": (1 if z and z[0] > 0 else -1 if z and z[0] < 0 else 0), "cap": None, "bracket": False}
        if role == "enter" and preset != "floor" and sh.get("_enter_family") is None:
            sh["_enter_family"] = fam
        if role == "exit" and fam == "ACCEL" and sh.get("_enter_family") == "DECAY":
            g["bracket"] = True
        sh["groups"].append(g)
        self.groups.append(g)
        if preset not in ("floor",):
            self.hist.append(g)
            d60 = int(round(d / k60))
            self.prev_dur = d60
            u = self.dur_used.setdefault(preset, {})
            u[d60] = u.get(d60, 0) + 1
        return g

    def desc(self, g):
        """Log suffix: curve, duration, per-channel timing when desynced."""
        ch = g["chans"]
        sig = {(a, b) for a, b, _, _, _ in ch.values()}
        txt = f"  [{g['name']} {g['dur']}f {g['role']}"
        if len(sig) > 1:
            txt += ", desync " + " ".join(f"{c}:{a - g['f0']:+d}/{b - g['f1']:+d}" for c, (a, b, _, _, _) in ch.items()
                                          if (a, b) != (g["f0"], g["f1"]))
        return txt + "]"

    def _arrive(self, sh, f0, offs, spec, preset, old_dur, label):
        if sh.get("_flip_z") and offs.get("z") and not spec.get("keep_dir"):
            offs = dict(offs, z=-offs["z"])
        role = "enter" if f0 <= sh["f0"] else "mid"
        d, eases, info = self.pick(sh, f0, preset, spec, role, old_dur)
        v = self.settled(sh, f0)
        steps, ds = {}, {}
        for ch, val in offs.items():
            if ch == "z":
                lm = self.lm_of(v["z"], v["z"] + val)
                steps["lm"], ds["lm"] = lm, -lm
            else:
                steps[ch], ds[ch] = val, -val
        g = self.place(sh, f0, d, ds, eases, role, preset, spec, preset, info, steps=steps)
        self.log(sh, f0, g["f1e"], label + " " + " ".join(f"{k}{v:+.2f}->0" for k, v in offs.items()) + self.desc(g))
        return g

    SPEED_DIR = {"left": ("x", 1), "right": ("x", -1), "up": ("y", 1), "down": ("y", -1), "in": ("lm", 1), "out": ("lm", -1)}

    def p_speed(self, sh, spec, side):
        """The "speed" preset of exit / enter: the content moves in "dir" (left right up down in out), the exit accelerates
        10-14 f and the enter decelerates 20-36 f; both show the same speed ("peak" %W/s) on the frame next to the cut."""
        F, k60, g = self.plan.F, self.plan.F / 60.0, self.geo
        d_ = spec.get("dir", "left")
        if d_ not in self.SPEED_DIR:
            raise ValueError(f"shot {sh['id']}: speed {side}: dir is {', '.join(self.SPEED_DIR)}, got {d_!r}")
        ch, sg = self.SPEED_DIR[d_]
        peak = spec.get("peak", SPEED_JOIN["peak"])
        peak = float(str(peak).replace("%W/s", "").strip())
        n = max(3, self.dur(spec, f"{SPEED_JOIN['out' if side == 'exit' else 'in'] * k60:g}f"))
        n = min(n, max(3, sh["f1"] - sh["f0"] - 1))
        nm = "speed-out" if side == "exit" else "speed-in"
        c = self.plan.ease(spec["ease"]) if spec.get("ease", "auto") != "auto" else camlib.LIB[nm]["curve"]
        y = lambda u: float(camlib.bez(c, np.array([u]))[0])   # noqa: E731
        # the step next to the cut that is on screen: f1-2 -> f1-1 of the exit, f0 -> f0+1 of the enter
        frac = y(1 - 1 / n) - y(1 - 2 / n) if side == "exit" else y(1 / n)
        amp = peak / F / max(frac, 1e-4)              # %W at the frame corner
        f0 = sh["f1"] - n if side == "exit" else sh["f0"]
        M = 1.0 / max(1.0 - self.settled(sh, f0)["z"], 1e-6)
        val = sg * amp / 100.0 * ({"x": self.plan.W / g.hx, "y": self.plan.W / g.hy}[ch] / M if ch != "lm" else 100.0 / camlib.LOG_W)
        if side == "exit":
            rec = self.place(sh, f0, n, {ch: val}, {"*": (nm, c)}, "exit", "exit", dict(spec, desync=False), "exit", {})
        else:
            rec = self.place(sh, f0, n, {ch: val}, {"*": (nm, c)}, "enter", "enter", dict(spec, desync=False), "enter", {},
                             steps={ch: -val})
        rec["speed"] = {"dir": d_, "peak": peak}
        sh["speed_" + side] = rec["speed"]
        sh["macros"].append((f0, rec["f1e"]))
        self.log(sh, f0, rec["f1e"], f"{side} speed {d_} {peak:.0f} %W/s at the cut" + self.desc(rec))

    def p_enter(self, sh, f0, spec):
        typ = spec["type"]
        if typ == "speed":
            return self.p_speed(sh, spec, "enter")
        if typ not in SHOT_ENTER:
            raise ValueError(f"shot {sh['id']}: enter type {typ!r} not in {list(SHOT_ENTER) + ['speed']}")
        amt = spec.get("amount", 1.0)
        sp = dict(spec) if "ease" in spec else dict(spec, ease=SHOT_ENTER_EASE)
        g = self._arrive(sh, f0, {ch: val * amt for ch, val in SHOT_ENTER[typ].items()}, sp, "enter", SHOT_ENTER_DUR[typ], f"enter {typ}")
        sh["macros"].append((f0, g["f1e"]))

    def p_exit(self, sh, f0, spec):
        typ = spec["type"]
        if typ == "carry":
            return self.p_carry(sh, spec)
        if typ == "speed":
            return self.p_speed(sh, spec, "exit")
        if typ not in SHOT_EXIT:
            raise ValueError(f"shot {sh['id']}: exit type {typ!r} not in {list(SHOT_EXIT) + ['carry', 'speed']}")
        sp = dict(spec) if "ease" in spec else dict(spec, ease=SHOT_EXIT_EASE)
        if typ in ("push", "pull") and any(k in spec for k in ("to", "ratio", "z", "fill")):
            d, _, _ = self.pick(sh, sh["f1"], "exit", sp, "exit", SHOT_EXIT_DUR[typ])
            g = self.p_push(sh, sh["f1"] - d, dict(sp, dur=f"{d}f"), preset="exit")
            g["cap"] = spec.get("cap")
            return
        d, eases, info = self.pick(sh, sh["f1"], "exit", sp, "exit", SHOT_EXIT_DUR[typ])
        f0 = sh["f1"] - d
        amt = spec.get("amount", 1.0)
        v = self.settled(sh, f0)
        ds = {}
        for ch, val in SHOT_EXIT[typ].items():
            if ch == "z":
                ds["lm"] = self.lm_of(v["z"], v["z"] + val * amt)
            else:
                ds[ch] = val * amt
        g = self.place(sh, f0, d, ds, eases, "exit", "exit", sp, "exit", info)
        g["cap"] = spec.get("cap")
        sh["macros"].append((f0, sh["f1"]))
        self.log(sh, f0, sh["f1"], f"exit {typ} " + " ".join(f"{k}{v * amt:+.2f}" for k, v in SHOT_EXIT[typ].items()) + self.desc(g))

    def p_carry(self, sh, spec):
        """Exit type carry: the last move's direction keeps going at 0.9x its average speed up to the cut (ramped in
        from its peak frame with a smoothstep), instead of letting the creep floor decay. Without a move, the floor's
        speed at 60 % of the shot is held."""
        f1 = sh["f1"]
        mv = [g for g in sh["groups"] if g["preset"] not in ("floor", "carry") and g["role"] != "exit" and g["chans"]]
        chans, moves = {}, []
        if mv:
            last = max(mv, key=lambda g: g["f1e"])
            for ch, (c0, c1, nm, c, dd) in last["chans"].items():
                pos = camlib.stats(c)["pos"] if c is not None else 0.5
                a = min(int(round(c0 + pos * (c1 - c0))), f1 - 2)
                b = max(c1, a + 1)
                vel = 0.9 * dd / max(c1 - c0, 1)
                samp = [0.0]
                for f in range(a, f1):
                    x = min(max((f + 0.5 - a) / max(b - a, 1), 0.0), 1.0)
                    samp.append(samp[-1] + vel * x * x * (3 - 2 * x))
                m = Move(a, f1, ch, 0, kind="samp", samp=samp, src="carry")
                self.add(sh, m)
                moves.append(m)
                chans[ch] = (a, f1, "carry", None, samp[-1])
        else:
            a = sh["f0"] + int(0.6 * (f1 - sh["f0"]))
            for fm in [m for m in sh["moves"] if m.src == "floor"]:
                if not (fm.f0 <= a < fm.f1 - 1):
                    continue
                va = fm.at(a + 1) - fm.at(a)
                samp = [0.0]
                for f in range(a, f1):
                    samp.append(samp[-1] + va - (fm.at(f + 1) - fm.at(f)))
                m = Move(a, f1, fm.ch, 0, kind="samp", samp=samp, src="carry")
                self.add(sh, m)
                moves.append(m)
                chans[fm.ch] = (a, f1, "carry", None, samp[-1])
        a0 = min([v[0] for v in chans.values()] + [f1 - 1])
        g = self.record(sh, "carry", "exit", a0, f1, f1 - a0, chans, moves, "carry", {"auto_dur": False}, self.amps(sh, a0, {c: v[4] for c, v in chans.items()}))
        g["name"], g["family"] = "carry", "GLIDE"
        self.log(sh, a0, f1, "exit carry (the last move's direction at 0.9x its average up to the cut)")

    def p_arrive(self, sh, f0, spec):
        frm = self.offsets(spec.get("from", {"z": 0.2}), f"shot {sh['id']} arrive")
        self._arrive(sh, f0, frm, spec, "arrive", "42f", "arrive from")

    def p_move(self, sh, f0, spec, name="move", dflt=("24f", "beat")):
        ds0 = self.offsets({k: v for k, v in spec.items() if k not in self.OPT_KEYS + ("dx", "dy")}, f"shot {sh['id']} {name}")
        if "dx" in spec:
            ds0["x"] = ds0.get("x", 0) + float(spec["dx"])
        if "dy" in spec:
            ds0["y"] = ds0.get("y", 0) + float(spec["dy"])
        role = self.nominal_role(sh, f0, name, spec)
        d, eases, info = self.pick(sh, f0, name, spec, role, dflt[0])
        role = self.role_of(sh, f0, f0 + d)
        v = self.settled(sh, f0)
        ds = {}
        for ch, val in ds0.items():
            if ch == "z":
                ds["lm"] = self.lm_of(v["z"], v["z"] + val)
            else:
                ds[ch] = val
        g = self.place(sh, f0, d, ds, eases, role, name, spec, name, info)
        self.log(sh, f0, g["f1e"], name + " " + " ".join(f"{k}{v:+g}" for k, v in ds0.items()) + self.desc(g))
        return g

    def p_whip(self, sh, f0, spec):
        spec = dict(spec)
        if "dx" not in spec and "dy" not in spec and "x" not in spec and "y" not in spec:
            spec["dx"] = 0.6
        g = self.p_move(sh, f0, spec, "whip", ("18f", "whip"))
        sh["macros"].append((f0, g["f1e"]))   # fast move: margin checks skip it like the macros

    def p_punch(self, sh, f0, spec):
        self.p_push(sh, f0, spec, punch=True)

    def p_push(self, sh, f0, spec, punch=False, preset=None):
        name = preset or ("punch" if punch else "push")
        role = "exit" if preset == "exit" else self.nominal_role(sh, f0, name, spec)
        d, eases, info = self.pick(sh, f0, name, spec, role, "12f" if punch else "36f")
        f1 = f0 + d
        role = "exit" if preset == "exit" else self.role_of(sh, f0, f1)
        v = self.settled(sh, f1)
        tgt = dict(v)
        for ch in ("rot", "pitch", "yaw"):
            tgt[ch] += float(spec.get(ch, 0))
        ref = spec.get("to")
        ratio = spec.get("ratio", 1.2 if punch else 1.25)
        if ref is None:
            tgt["z"] = float(spec["z"]) if "z" in spec else 1 - (1 - v["z"]) / ratio
            what = "centre"
        else:
            P = self.locate(sh, ref, f1, spec.get("at"))
            s = self.frame_off(spec.get("frame", [0.5, 0.5]))
            if "z" in spec:
                x, y, p = self.solve(P, dict(tgt, z=float(spec["z"])), s)
            else:
                if "fill" in spec:
                    if isinstance(ref, (list, tuple)):
                        raise ValueError(f"shot {sh['id']} {name}: 'fill' needs a layer target")
                    rec = self.find(sh, ref)
                    w = rec.plane(f1 / self.plan.F, self.geo)[3]
                    Zt = tgt["zoom"] * self.geo.F * self.geo.hz * w / (float(spec["fill"]) * self.plan.W)
                else:
                    Zt = self.eye(P, v)[2] / ratio
                x, y, p = self.solve(P, tgt, s, Zt)
            tgt.update(x=x, y=y, z=p)
            what = f"{ref}"
        ds = {ch: tgt[ch] - v[ch] for ch in ("x", "y", "rot", "pitch", "yaw")}
        ds["lm"] = self.lm_of(v["z"], tgt["z"])
        g = self.place(sh, f0, d, ds, eases, role, name, spec, name, info)
        if g["f1e"] >= sh["f1"] - 1:     # push-through into the cut: margin checks skip it like an exit
            sh["macros"].append((f0, g["f1e"]))
        M0, M1 = 1 / max(1 - v["z"], 1e-6), 1 / max(1 - tgt["z"], 1e-6)
        self.log(sh, f0, g["f1e"], f"{name} -> {what}: z {v['z']:.3f}->{tgt['z']:.3f} (x{M1 / M0:.2f}), x {v['x']:+.3f}->{tgt['x']:+.3f}, "
                                   f"y {v['y']:+.3f}->{tgt['y']:+.3f}" + (f", rot {tgt['rot']:+.1f}" if tgt["rot"] != v["rot"] else "") + self.desc(g))
        return g

    def p_orbit(self, sh, f0, spec):
        role = self.nominal_role(sh, f0, "orbit", spec)
        d, eases, info = self.pick(sh, f0, "orbit", spec, role, "54f")
        role = self.role_of(sh, f0, f0 + d)
        v = self.settled(sh, f0)
        parts, ds, steps = [], {}, {}
        for ch in ("yaw", "pitch", "rot"):
            if ch not in spec:
                continue
            val = spec[ch]
            if isinstance(val, list):
                a, b = float(val[0]), float(val[1])
                if abs(a - v[ch]) > 1.0 and f0 > sh["f0"]:
                    self.plan.warn.append(f"{sh['id']}: orbit {ch} jumps {v[ch]:+.1f}->{a:+.1f} deg at f{f0} (mid-shot); start the orbit at the cut or give one value")
                steps[ch] = a - v[ch]
            else:
                a, b = v[ch], float(val)
            ds[ch] = b - a
            parts.append(f"{ch} {a:+.1f}->{b:+.1f}")
        g = self.place(sh, f0, d, ds, eases, role, "orbit", spec, "orbit", info, steps=steps)
        self.log(sh, f0, g["f1e"], "orbit " + ", ".join(parts) + self.desc(g))

    def p_dolly_zoom(self, sh, f0, spec):
        role = self.nominal_role(sh, f0, "dolly_zoom", spec)
        d, eases, info = self.pick(sh, f0, "dolly_zoom", spec, role, "60f")
        c = eases["*"][1]
        v = self.settled(sh, f0)
        z = spec.get("z", 0.3)
        if isinstance(z, list):
            self.add(sh, Move(f0, f0, "z", float(z[0]) - v["z"], kind="step", src="dolly_zoom"))
            p0, p1 = float(z[0]), float(z[1])
        else:
            p0, p1 = v["z"], v["z"] + float(z)
        # eye depth of the kept point (layer centre, or the look-at point on z=0); the dolly moves the eye along the
        # view axis, so every eye depth changes by -F*hz*dp and size ~ zoom/depth stays when zoom ~ depth
        P = self.locate(sh, spec["keep"], f0) if spec.get("keep") else np.array([v["x"] * self.geo.hx, v["y"] * self.geo.hy, 0.0])
        zeta = self.eye(P, dict(v, z=p0))[2] - self.geo.F * self.geo.hz * (1 - p0)
        D = lambda p: self.geo.F * self.geo.hz * (1 - p) + zeta   # noqa: E731
        z1 = v["zoom"] * D(p1) / D(p0)
        mz = Move(f0, f0 + d, "z", p1 - p0, c, src="dolly_zoom")
        mzoom = Move(f0, f0 + d, "zoom", z1 - v["zoom"], c, src="dolly_zoom")
        self.add(sh, mz)
        self.add(sh, mzoom)
        nm = eases["*"][0]
        self.record(sh, "dolly_zoom", self.role_of(sh, f0, f0 + d), f0, f0 + d, d,
                    {"z": (f0, f0 + d, nm, c, p1 - p0)}, [mz, mzoom], nm, info, {"zoom": abs(self.lm_of(p0, p1)) * camlib.LOG_W})
        self.zoom_used = True
        self.log(sh, f0, f0 + d, f"dolly_zoom z {p0:.2f}->{p1:.2f}, 2D zoom {v['zoom']:.2f}->{z1:.2f} (keep {spec.get('keep', 'z=0 plane')})"
                                 f"  [{nm} {d}f, in sync]")

    def p_follow(self, sh, f0, spec):
        plan = self.plan
        if "layer" not in spec or "until" not in spec:
            raise ValueError(f"shot {sh['id']}: follow needs 'layer' and 'until'")
        rec = self.find(sh, spec["layer"])
        f1 = sh["f0"] + plan.fr(plan.t(spec["until"]))
        if f1 <= f0:
            raise ValueError(f"shot {sh['id']}: follow 'until' must be after its 't'")
        lag = plan.fr(plan.t(spec.get("lag", "4f")))
        st = float(spec.get("strength", 1.0))
        push = float(spec.get("push", 1.0))
        frole = self.role_of(sh, f0, f1)
        _, eases, info = self.pick(sh, f0, "follow", dict(spec, dur=f"{f1 - f0}f"), frole, f"{f1 - f0}f")
        info["auto_dur"] = False
        fname, c = eases["*"]
        at = spec.get("at")
        v0 = self.settled(sh, f0)
        # target track. lag > 0: a critically damped smoothing (two cascaded first-order lags, lag/2 each; ~lag frames
        # behind a steady move) that starts from rest at f0, instead of v2's pure delay, so a target that starts or stops
        # on a linear key does not put a velocity step into the camera (C-1)
        Ps = [self.locate(sh, rec, f, at) for f in range(f0, f1 + 1)]
        if lag > 0:
            a_ = 1.0 / (1.0 + lag / 2.0)
            y1 = y2 = Ps[0]
            sm_ = []
            for P_ in Ps:
                y1 = y1 + a_ * (P_ - y1)
                y2 = y2 + a_ * (y1 - y2)
                sm_.append(y2)
            Ps = sm_
        P0 = Ps[0]
        s0, Z0 = self.screen(P0, v0)
        sf = self.frame_off(spec["frame"]) if spec.get("frame") else s0
        samp = {"x": [], "y": [], "z": []}
        for i, f in enumerate(range(f0, f1 + 1)):
            u = bezier_y(c, (f - f0) / (f1 - f0))
            vs = self.settled(sh, f)
            s = s0 + (sf - s0) * u
            Zt = Z0 / (1 + (push - 1) * u)
            x, y, p = self.solve(Ps[i], vs, s, Zt)                 # the tracked point at the (eased) framing
            xs, ys, ps = self.solve(P0, vs, s, Zt)                 # the start point at that framing
            xr, yr, pr = self.solve(P0, vs, s0, Z0)                # the start point held where it was
            # deltas only: framing / push change (eased) + the tracked motion x strength. The floor and the shot's other
            # moves keep running under the follow (v2 solved absolute poses here and cancelled the floor creep: a
            # velocity step at both ends of every follow)
            for ch, val in (("x", (xs - xr) + st * (x - xs)), ("y", (ys - yr) + st * (y - ys)), ("z", p - pr)):
                samp[ch].append(val)
        n_ = len(samp["x"]) - 1
        R_ = min(12, n_ // 3)
        if lag > 0 and R_ >= 2:       # starts and ends at rest: taper the velocity over the first and last R_ frames
            for ch in samp:
                sm_ = samp[ch]
                d_ = [sm_[i] - sm_[i - 1] for i in range(1, len(sm_))]
                # ramp-in (verify): the smoothing starts at a^2 x the target speed, so a target that starts fast (an
                # out-std cursor key) still gave a C-1 velocity step at the follow start (lag 4f and 8f). The travel the
                # ramp removes is given back on a sine bell (zero speed at both ends), so the follow still arrives.
                lost_ = 0.0
                for i in range(min(R_, len(d_))):
                    w_ = (i + 0.5) / R_
                    w_ = w_ * w_ * (3 - 2 * w_)
                    lost_ += d_[i] * (1 - w_)
                    d_[i] *= w_
                bell_ = [math.sin(math.pi * (i + 0.5) / len(d_)) for i in range(len(d_))]
                sb_ = sum(bell_) or 1.0
                d_ = [dd + lost_ * b_ / sb_ for dd, b_ in zip(d_, bell_)]
                for i in range(len(d_)):
                    k_ = len(d_) - i          # frames to the end
                    if k_ <= R_:
                        w_ = (k_ - 0.5) / R_
                        d_[i] *= w_ * w_ * (3 - 2 * w_)
                acc, out_ = sm_[0], [sm_[0]]
                for dd in d_:
                    acc += dd
                    out_.append(acc)
                samp[ch] = out_
        moves, chans = [], {}
        for ch, sm in samp.items():
            sm0 = sm[0]
            m = Move(f0, f1, ch, 0, kind="samp", samp=[q - sm0 for q in sm], src="follow")
            self.add(sh, m)
            moves.append(m)
            chans[ch] = (f0, f1, fname, None, m.d)
        am = self.amps(sh, f0, {("lm" if ch == "z" else ch): v[4] for ch, v in chans.items()})
        g = self.record(sh, "follow", frole, f0, f1, f1 - f0, chans, moves, fname, info, am)
        g["name"], g["family"] = fname, camlib.family_of(fname, c)
        self.log(sh, f0, f1, f"follow {spec['layer']} lag {lag}f strength {st:g} push x{push:g}" + (f" frame {spec['frame']}" if spec.get("frame") else "")
                 + f"  [{fname} path, {f1 - f0}f]")

    # ---- floor (one per shot; "drift" is an alias) and lock ramps
    def p_floor(self, sh, f0, spec, alias=False):
        """Collect a floor segment from f0 to "until" (default the shot end); a later floor / drift item ends the
        earlier one at its start. Placed by place_floor after the locks are known."""
        plan = self.plan
        until = sh["f0"] + plan.fr(plan.t(spec["until"])) if "until" in spec else sh["f1"]
        sh["floors"] = [(a, min(b, f0), s, al) for (a, b, s, al) in sh["floors"] if min(b, f0) > a]
        sh["floors"].append((f0, min(until, sh["f1"]), spec, alias))

    def p_drift(self, sh, f0, spec):
        self.p_floor(sh, f0, spec, alias=True)

    def floor_rates(self, sh, a, spec, alias):
        """Average per-frame rates {lm, x, y, rot} of a floor segment and a log text."""
        plan, g, F = self.plan, self.geo, self.plan.F
        M = 1.0 / max(1.0 - self.raw_at(a)["z"], 1e-6)
        rates, txt = {}, []
        ez = sh.get("_enter_zsign") or sh.get("_main_zsign") or 0
        if alias:
            rz = parse_rate(spec.get("rate", DRIFT_RATE if not any(k in spec for k in ("pan", "roll")) else 0), "zoom", F)
            if rz:
                lm = math.log1p(rz) if rz > -1 else -10.0
                if spec.get("dir", "auto") == "auto" and sh.get("_enter_zsign") and math.copysign(1, lm) != sh["_enter_zsign"]:
                    self.plan.info.append(f"{sh['id']}: drift zoom follows the enter move ({'in' if sh['_enter_zsign'] > 0 else 'out'}; "
                                          f"\"dir\": \"keep\" keeps the written sign)")
                    lm = -lm
                rates["lm"] = lm
            pan = spec.get("pan", [0, 0])
            px, py = self._pan(pan[0]), self._pan(pan[1])
            if px:
                rates["x"] = px * plan.W / (g.hx * M)
            if py:
                rates["y"] = py * plan.W / (g.hy * M)
            roll = parse_rate(spec.get("roll", 0), "roll", F)
            if roll:
                rates["rot"] = roll
        else:
            r = spec.get("rate", FLOOR_RATE)
            s = str(r).replace(" ", "")
            dirv = spec.get("dir", "auto")
            if isinstance(dirv, (list, tuple)):
                n = math.hypot(float(dirv[0]), float(dirv[1])) or 1.0
                frac = (self._pan(r) if not s.endswith("%/f") else float(s[:-3]) / 100)
                rates["x"] = float(dirv[0]) / n * frac * plan.W / (g.hx * M)
                rates["y"] = float(dirv[1]) / n * frac * plan.W / (g.hy * M)
                txt.append(f"pan [{dirv[0]}, {dirv[1]}]")
            elif dirv not in (None, "none", "off"):
                if s.endswith("%/f"):
                    lm = math.log1p(float(s[:-3]) / 100)
                elif s.endswith("%/s"):
                    lm = math.log1p(float(s[:-3]) / 100 / F)
                else:
                    lm = parse_rate(r if not isinstance(r, (int, float)) else f"{r}%W/s", "pan", F) * 100 / camlib.LOG_W
                sign = {"in": 1, "out": -1}.get(dirv, ez or 1)
                rates["lm"] = sign * abs(lm)
                txt.append(f"zoom {'in' if sign > 0 else 'out'}" + (" (auto)" if dirv == "auto" else ""))
            if spec.get("roll"):
                rates["rot"] = parse_rate(spec["roll"], "roll", F)
        return rates, " ".join(txt)

    def place_floor(self, sh):
        """Floor Moves (baked samp): average rate x creep'(u) over the segment, x the lock gate: linear velocity ramp to 0
        over ramp-out (>= 18 f, or the lock's "ramp") before a lock, 0 inside, back up over ramp-in (>= 12 f) after it."""
        F = self.plan.F
        k60 = F / 60.0
        for (a, b, spec, alias) in sh["floors"]:
            n = b - a
            if n < 2:
                continue
            rates, txt = self.floor_rates(sh, a, spec, alias)
            if not rates:
                continue
            cname = spec.get("curve", "creep")
            c = None if cname in ("linear", "constant") else self.plan.ease(cname)
            prog = camlib.bez(c, np.arange(n + 1) / n)
            w = np.diff(prog) * n                     # creep'(u) per frame interval, mean 1
            ro_d, ri_d = int(round(camlib.RAMP_OUT * k60)), int(round(camlib.RAMP_IN * k60))
            gate = np.ones(n)
            tt = a + np.arange(n) + 0.5
            for (la, lb, why) in sh["locks"]:
                ro = max(ro_d, sh["ramps"].get((la, lb), 0))
                ro = min(ro, max(la - a, 0))
                gi = np.ones(n)
                if ro > 0:
                    sel = (tt >= la - ro) & (tt < la)
                    gi[sel] = (la - tt[sel]) / ro
                gi[(tt >= la) & (tt < lb)] = 0.0
                if lb < sh["f1"]:
                    sel = (tt >= lb) & (tt < lb + ri_d)
                    gi[sel] = (tt[sel] - lb) / ri_d
                gate = np.minimum(gate, gi)
            vel = w * gate
            moves, chans = [], {}
            for ch, r in rates.items():
                samp = [0.0] + list(np.cumsum(vel * r))
                m = Move(a, b, ch, 0, kind="samp", samp=samp, src="floor")
                self.add(sh, m)
                moves.append(m)
                chans[ch] = (a, b, cname, None, samp[-1])
            am = {"zoom": abs(rates.get("lm", 0)) * camlib.LOG_W * F, "pan": 0.0}
            am["pan"] = math.hypot(rates.get("x", 0) * self.geo.hx, rates.get("y", 0) * self.geo.hy) / self.plan.W * 100 * F
            g = self.record(sh, "floor", "floor", a, b, n, chans, moves, cname, {}, {k: v for k, v in am.items() if v})
            g["name"], g["family"] = cname, "GLIDE"
            g["zsign"] = (1 if rates.get("lm", 0) > 0 else -1 if rates.get("lm", 0) < 0 else 0)
            rate_txt = ", ".join(f"{k} {v:.1f}" for k, v in am.items() if v) + " %W/s average"
            locks = ", ".join(f"ramp-out to f{la}, ramp-in from f{lb}" for la, lb, _ in sh["locks"] if a < la < b)
            self.log(sh, a, b, f"floor {cname} {txt} ({rate_txt})" + (" alias drift" if alias else "") + (f"; {locks}" if locks else ""))

    def _pan(self, v):
        if isinstance(v, str) and v.replace(" ", "").endswith(("px/f", "px/s")):
            return parse_rate(v, "pan", self.plan.F) / self.plan.W
        return parse_rate(v, "pan", self.plan.F)

    def p_lock(self, sh, f0, spec):
        reason = spec.get("reason", "click")
        if reason not in LOCK_REASONS:
            raise ValueError(f"shot {sh['id']}: lock reason {reason!r} not in {list(LOCK_REASONS)}")
        dflt = LOCK_REASONS[reason]
        f1 = f0 + self.dur(spec, dflt) if (spec.get("dur") or dflt) else sh["f1"]
        f1 = min(f1, sh["f1"])
        sh["locks"].append((f0, f1, reason))
        if spec.get("ramp"):
            sh["ramps"][(f0, f1)] = max(1, self.plan.fr(self.plan.t(spec["ramp"])))
        if reason == "endcard":
            sh["endcard"] = True
        self.log(sh, f0, f1, f"lock ({reason})")

    # ---- composition
    def corner(self, f):
        """Corner speed %W/s of the composed camera from f-1 to f (plan-exact)."""
        Ha = camlib.homog(self.geo, self.value(f - 1), self.parent_w(f - 1))
        Hb = camlib.homog(self.geo, self.value(f), self.parent_w(f))
        return camlib.pair_motion(Ha, Hb, self.plan.W, self.plan.H, self.plan.F)[4]

    def zsign_item(self, sh, it):
        """Zoom direction a preset item will move in (+1 in, -1 out, 0 none / unknown), from its spec."""
        n, s = it["name"], it["spec"]
        sg = lambda x: (x > 1e-9) - (x < -1e-9)   # noqa: E731
        if n == "exit":
            if s.get("type") in ("push", "pull") and any(k in s for k in ("to", "ratio", "z")):
                n = "push"
            else:
                return sg(SHOT_EXIT.get(s.get("type"), {}).get("z", 0) * s.get("amount", 1.0))
        if n in ("push", "punch"):
            if "z" in s:
                return sg(float(s["z"]) - self.raw_at(it["f0"])["z"])
            if "fill" in s:
                return 0
            return sg(float(s.get("ratio", 1.2 if n == "punch" else 1.25)) - 1)
        if n in ("move", "whip"):
            return sg(float(s.get("z", 0)))
        if n == "follow":
            return sg(float(s.get("push", 1.0)) - 1)
        if n == "arrive":
            return -sg(float((s.get("from") or {"z": 0.2}).get("z", 0)))
        if n == "enter":
            return -sg(SHOT_ENTER.get(s.get("type"), {}).get("z", 0) * s.get("amount", 1.0))
        return 0

    def zmag_item(self, sh, it):
        """|zoom change| of a push / punch / move item from its spec (fraction), None when it cannot be told."""
        n, s = it["name"], it["spec"]
        if n in ("push", "punch") and "z" not in s and "fill" not in s:
            return abs(float(s.get("ratio", 1.2 if n == "punch" else 1.25)) - 1)
        if n in ("push", "punch") and "z" in s:
            z0, z1 = self.raw_at(it["f0"])["z"], float(s["z"])
            return abs((1 - z0) / max(1 - z1, 1e-6) - 1)
        if n == "move" and "z" in s:
            return abs(1 / max(1 - float(s["z"]), 1e-6) - 1)
        return None

    def antic_item(self, sh, it, rest):
        """Spec-level twin of camlib's C-8 antic: a zoom reversal <= 4 % with an explicit dur <= 10 f that ends <= 2 f
        before a larger opposite zoom item."""
        k60 = self.plan.F / 60.0
        m = self.zmag_item(sh, it)
        if m is None or m > 0.04 + 1e-9 or "dur" not in it["spec"]:
            return False
        d = self.dur(it["spec"], "1f")
        if d > 10 * k60 + 1e-9:
            return False
        zs = self.zsign_item(sh, it)
        for o in rest:
            gap = o["f0"] - (it["f0"] + d)
            if gap > 2 * k60 + 1e-9:
                break
            mo = self.zmag_item(sh, o)
            if self.zsign_item(sh, o) == -zs and (mo is None or mo > m):
                return True
        return False

    def compose(self, sh, items):
        """v3: locks, then the floor (direction from the enter move), then the presets in start order (roles, auto
        eases and durations, desync), then the exit cap. A zoom that would reverse right after the enter (yo-yo) flips
        the enter's z offset (WARN; "keep_dir": true keeps it)."""
        sh.update(moves=[], locks=[], floors=[], log=[], macros=[], endcard=False, groups=[], ramps={})
        sh["_si"] = next((i for i, s in enumerate(self.shots) if s is sh), 0)
        k60 = self.plan.F / 60.0
        its = sorted(items, key=lambda it: (it["f0"], it["i"]))
        for it in its:
            if it["name"] == "lock":
                self.p_lock(sh, it["f0"], it["spec"])
        for it in its:
            if it["name"] in ("floor", "drift"):
                self.p_floor(sh, it["f0"], it["spec"], alias=it["name"] == "drift")
        sh["_starts"] = sorted({it["f0"] for it in its if it["name"] not in ("lock", "floor", "drift", "exit")})
        ent = [it for it in its if it["f0"] <= sh["f0"] and it["name"] in ("arrive", "enter") and self.zsign_item(sh, it)]
        ez = self.zsign_item(sh, ent[0]) if ent else 0
        later = [it for it in its if it["name"] not in ("lock", "floor", "drift", "arrive", "enter") and self.zsign_item(sh, it)]
        while len(later) > 1 and self.antic_item(sh, later[0], later[1:]):
            later = later[1:]      # a small zoom antic before the main move (C-8 exempt) does not set the direction
        mz = self.zsign_item(sh, later[0]) if later else 0
        if ez and mz and ez != mz and not ent[0]["spec"].get("keep_dir"):
            sp = ent[0]["spec"]
            e_end = sh["f0"] + (self.dur(sp, "1f") if "dur" in sp else int(round(48 * k60)))
            if later[0]["f0"] <= e_end + int(round(30 * k60)):
                sh["_flip_z"] = True
                self.plan.warn.append(f"cam yo-yo fixed {sh['id']}: the {ent[0]['name']} zooms {'out' if ez < 0 else 'in'} and the "
                                      f"{later[0]['name']} at f{later[0]['f0']} zooms {'in' if mz > 0 else 'out'}; the enter's z "
                                      f"offset is flipped (auto-fixed; \"keep_dir\": true keeps it)")
                ez = mz
        sh["_enter_zsign"], sh["_main_zsign"] = ez, mz
        self.place_floor(sh)
        for it in its:
            if it["name"] in ("lock", "floor", "drift"):
                continue
            self._cur = it
            getattr(self, "p_" + it["name"])(sh, it["f0"], it["spec"])
        self._cur = {}
        self.cap_exit(sh)
        if sh["f1"] - sh["f0"] >= 3:
            self.prev_end = self.corner(sh["f1"] - 1)
        self.prev_enter_family = sh.get("_enter_family")

    def cap_exit(self, sh):
        """Section 1.5.1: max corner speed over the last 6 f <= cap (default 180 %W/s; one whip cut per video <= 400 with
        look.whip_blur). Scales the exit moves' amplitude (bisection) and prints an INFO line."""
        ex = [g for g in sh["groups"] if g["role"] == "exit" and g["preset"] not in ("floor", "carry") and g["moves"]]
        if not ex or sh["f1"] - sh["f0"] < 3 or sh.get("speed_exit"):      # a declared speed join is not capped
            return
        cap = camlib.EXIT_CAP
        req = [g["cap"] for g in ex if g.get("cap") is not None]
        if req:
            s = str(req[0]).replace(" ", "").replace("%W/s", "")
            c = float(s)
            if c > camlib.EXIT_CAP:
                if (self.plan.p.get("look") or {}).get("whip_blur") and not self.whip_cap_used:
                    cap = min(c, camlib.WHIP_CAP)
                    self.whip_cap_used = True
                else:
                    self.plan.warn.append(f"cam exit cap {sh['id']}: {c:.0f} %W/s needs look.whip_blur and is allowed once per video; using {cap:.0f}")
            else:
                cap = c
        n6 = max(1, int(round(camlib.CAP_FRAMES * self.plan.F / 60.0)))
        fr = list(range(max(sh["f1"] - n6, sh["f0"] + 1), sh["f1"]))

        def peak():
            return max(self.corner(f) for f in fr)
        p0 = peak()
        if p0 <= cap + 0.5:
            return
        moves = [m for g in ex for m in g["moves"]]
        d0 = [m.d for m in moves]

        def scale(k):
            for m, d in zip(moves, d0):
                m.d = d * k
                if m.kind == "samp":
                    m.samp = [x * k for x in m.samp]
        lo, hi = 0.0, 1.0
        for _ in range(24):
            mid = (lo + hi) / 2
            scale(mid)
            if peak() <= cap:
                lo = mid
            else:
                hi = mid
        scale(lo)
        for g in ex:
            g["chans"] = {ch: (a, b, nm, c, dd * lo) for ch, (a, b, nm, c, dd) in g["chans"].items()}
            g["capped"] = lo
        self.plan.info.append(f"{sh['id']}: exit capped {p0:.0f} -> {peak():.0f} %W/s over the last {len(fr)} f (cap {cap:.0f}): "
                              f"{', '.join(g['preset'] + ' ' + g['name'] for g in ex)} amplitude x{lo:.2f}")

    # ---- keys
    def curve_on(self, a, b):
        """The single curve that reproduces value() on [a, b] from keys at a and b, or 'bake'."""
        sh = self.shot_at(a)
        curves = set()
        for m in self.raw + (sh["moves"] if sh else []):
            if m.kind == "step" or m.f0 >= b or m.f1 <= a or (m.kind != "samp" and m.d == 0):
                continue
            if m.kind == "samp" or m.ch == "lm":     # log-magnification zoom is not a key curve of z: bake
                return "bake"
            if m.curve is None:
                curves.add(None)
            elif m.f0 == a and m.f1 == b:
                curves.add(tuple(m.curve))
            else:
                return "bake"
        if len(curves) > 1:
            return "bake"
        c = next(iter(curves)) if curves else None
        return list(c) if c else None

    def emit(self, end):
        """Build self.keys [(t, value, curve)]. Cuts (shot starts, raw "cut" keys): the old view's last key sits on
        frame c-1, the new view starts CUT_EPS later and holds to frame c. AstraCut samples the shutter backwards
        from each frame (t - span*i/4, span = shutter/360/fps), so frame c never mixes the two views (shutter < 349 deg
        at 60 fps) and frame c-1 keeps its own motion blur."""
        F = self.plan.F
        B = {0, end} | set(self.raw_frames) | self.cut_frames
        for sh in self.shots:
            B |= {sh["f0"], sh["f1"]}
            for m in sh["moves"]:
                B |= {m.f0, m.f1}
        for m in self.raw:
            B |= {m.f0, m.f1}
        B = sorted(b for b in B if 0 <= b <= end)
        cuts = {sh["f0"] for sh in self.shots if 0 < sh["f0"] <= end} | {f for f in self.cut_frames if 0 < f <= end}
        keys = []

        def put(t, v, c):
            if keys and abs(keys[-1][0] - t) < 1e-7:
                keys[-1] = (t, v, c)
            else:
                keys.append((t, v, c))

        def bake(a, b):
            for f in range(a, b):
                put(f / F, self.value(f), None)
            self.baked += b - a
        self.baked = 0
        for a, b in zip(B, B[1:]):
            c = self.curve_on(a, b)
            if b in cuts:
                e = b - 1                     # the old view's last rendered frame
                if e > a:
                    sc = sub_curve(c, (e - a) / (b - a)) if c not in ("bake", None) else c
                    if sc == "bake" or sc is False:
                        bake(a, e)
                    else:
                        put(a / F, self.value(a), sc)
                put(e / F, self.value(e), None)
                put(e / F + CUT_EPS, self.value(b), None)
            elif c == "bake":
                bake(a, b)
            else:
                put(a / F, self.value(a), c)
        put(B[-1] / F, self.value(B[-1], left=True), None)
        # drop keys that repeat both neighbours (static stretches)
        out = []
        for i, k in enumerate(keys):
            if 0 < i < len(keys) - 1 and k[1] == keys[i - 1][1] == keys[i + 1][1] and keys[i - 1][2] is None:
                continue
            out.append(k)
        self.keys = self.thin(out)    # full-precision times: a key rounded below its frame time would leak into the cut jump
        self._ktimes = None
        self.zoom_used = self.zoom_used or any(abs(v["zoom"] - 1) > 1e-9 for _, v, _ in self.keys)
        self.moving = len({json.dumps(v, sort_keys=True) for _, v, _ in self.keys}) > 1

    def thin(self, keys, px=0.1):
        """A move that had to be solved frame by frame, with only the keys it needs: a key stays when leaving it out would
        move a point of the picture by more than `px`. So the Camera row of the timeline has keys a person can edit."""
        g = self.geo
        deg = math.degrees(px / (g.F * g.hz))
        tol = {"x": px / g.hx, "y": px / g.hy, "z": px / g.hx, "zoom": px / g.hx, "rot": math.degrees(px / g.hx), "pitch": deg, "yaw": deg}
        step = 1.5 / self.plan.F
        keep = [False] * len(keys)

        def split(a, b):
            todo = [(a, b)]
            while todo:
                a, b = todo.pop()
                keep[a] = keep[b] = True
                (ta, va, _), (tb, vb, _) = keys[a], keys[b]
                worst, at = 1.0, None
                for i in range(a + 1, b):
                    k = (keys[i][0] - ta) / (tb - ta)
                    d = max(abs(va[n] + (vb[n] - va[n]) * k - keys[i][1][n]) / e for n, e in tol.items())
                    if d > worst:
                        worst, at = d, i
                if at is not None:
                    todo += [(a, at), (at, b)]
        i = 0
        while i < len(keys):               # a run = neighbouring frames joined by straight lines (a cut is no neighbour)
            j = i
            while j + 1 < len(keys) and keys[j][2] is None and CUT_EPS * 1.5 < keys[j + 1][0] - keys[j][0] < step:
                j += 1
            split(i, j) if j > i else keep.__setitem__(i, True)
            i = max(j, i + 1)
        self.solved = sum(1 for q in keep if not q)
        return [k for k, q in zip(keys, keep) if q]

    def follow_poses(self):
        """[(null name, pose)] root first: nulls that repeat the camera's own keys, so that screen layers can hang on them.
        Only built when the plan has screen layers; the camera itself never rides on them. A null turns Rx Ry Rz and a camera
        Ry Rx Rz, so pitch + rotation sit on a null of their own under the yaw as soon as both yaw and pitch are used.
        Every channel keeps the camera's keys and curves, so the nulls and the camera agree between the keys too."""
        F = self.geo.F
        r6 = lambda x: round(x, 7) + 0.0   # noqa: E731  (no -0.0 in the project file)
        ks = self.keys or [(0.0, dict(CAM0), None)]
        both = any(abs(v["pitch"]) > 1e-9 for _, v, _ in ks) and any(abs(v["yaw"]) > 1e-9 for _, v, _ in ks)
        still = {"zoom": 1, "x": 0, "y": 0, "rotation": 0}
        root = lambda v: dict(still, x=r6(v["x"]), y=r6(v["y"]), yaw=r6(v["yaw"]), **({} if both else {"pitch": r6(v["pitch"]), "rotation": r6(v["rot"])}))  # noqa: E731
        tilt = lambda v: dict(still, pitch=r6(v["pitch"]), rotation=r6(v["rot"]))  # noqa: E731
        dolly = lambda v: dict(still, z=r6(-F * v["z"]))  # noqa: E731
        out = []
        for name, fn in ((CAM_ROOT, root),) + (((CAM_TILT, tilt),) if both else ()) + ((CAM_DOLLY, dolly),):
            pose = fn(ks[0][1])
            if len({json.dumps(fn(v), sort_keys=True) for _, v, _ in ks}) > 1:   # this null moves
                pose["keys"] = [dict(fn(v), time=t, **({"curve": list(c)} if c else {})) for t, v, c in ks]
            out.append((name, pose))
        return out

    def camera_obj(self):
        """/camera: the camera's own keys (x, y, z, pitch, yaw, rotation, zoom + one curve a key), what the user sees and
        edits as diamonds on the Camera row of the timeline. A camera that never moves is written without keys."""
        r6 = lambda x: round(x, 7) + 0.0   # noqa: E731
        pose = lambda v: {"zoom": r6(v["zoom"]), "x": r6(v["x"]), "y": r6(v["y"]), "z": r6(v["z"]),   # noqa: E731
                          "pitch": r6(v["pitch"]), "yaw": r6(v["yaw"]), "rotation": r6(v["rot"])}
        obj = pose(self.keys[0][1] if self.keys else dict(CAM0))
        if len({json.dumps(pose(v), sort_keys=True) for _, v, _ in self.keys}) > 1:
            obj["keys"] = [dict(pose(v), time=t, **({"curve": list(c)} if c else {})) for t, v, c in self.keys]
        return obj

    def emitted(self, f):
        """Camera value at frame f evaluated from the emitted keys (what AstraCut renders)."""
        if not self.keys:
            return dict(self.base)
        import bisect
        t = f / self.plan.F
        ks = self.keys
        if self._ktimes is None or self._ktimes[0] is not ks:
            self._ktimes = (ks, [k[0] for k in ks])
        i = bisect.bisect_right(self._ktimes[1], t + 1e-9)    # first key after t (per-frame baked tracks are long)
        if i == 0 or i == len(ks):
            return dict(ks[0][1] if i == 0 else ks[-1][1])
        (ta, va, ca), (tb, vb, _) = ks[i - 1], ks[i]
        u = bezier_y(ca, (t - ta) / max(tb - ta, 1e-9))
        return {ch: va[ch] + (vb[ch] - va[ch]) * u for ch in CAM_CH}


# ---------------------------------------------------------------- compile
def soundlib():
    """The sound library of the sibling skill astracut-sfx: roles, recorded files, levels."""
    d = os.path.join(HERE, "..", "..", "astracut-sfx", "scripts")
    if d not in sys.path:
        sys.path.append(d)
    try:
        import soundlib as m
    except ImportError:
        raise SystemExit("the skill astracut-sfx is not beside this one: sounds need its scripts/soundlib.py")
    return m


def wav_peak(path):
    """(length, onset 10% of peak, peak time) of a WAV file, seconds."""
    a, sr = soundlib().samples(path)
    n = len(a); a = np.abs(a).max(axis=1)
    win = max(1, sr // 200)
    env = np.convolve(a, np.ones(win) / win, mode="same")
    pk = int(env.argmax())
    on = int(np.argmax(env > env[pk] * 0.1))
    return n / sr, on / sr, pk / sr


def sfx_dir():
    """The sound folder: ASTRACUT_SFXDIR, else the one named in astracut-sfx/sfxdir.path beside this skill."""
    if os.environ.get("ASTRACUT_SFXDIR"):
        return os.environ["ASTRACUT_SFXDIR"]
    try:
        with open(os.path.join(HERE, "..", "..", "astracut-sfx", "sfxdir.path"), encoding="utf-8-sig") as f:
            return f.read().strip()
    except OSError:
        return None


def find_sfx(plan, name):
    """(path, gain, note): a file of the plan's own "sfxdir" as it is; else the library: a recorded file by its role, brought to one level."""
    r = plan.p.get("sfxdir")
    if r:
        for cand in [os.path.join(r, name), os.path.join(r, name + ".wav")] + glob.glob(os.path.join(r, "**", name + ".wav"), recursive=True):
            if os.path.isfile(cand):
                return os.path.abspath(cand), 1.0, ""
    if not os.path.isabs(name) and not (os.environ.get("ASTRACUT_SFXDIR") or sfx_dir()):
        raise FileNotFoundError(f"SFX {name!r} not found (plan \"sfxdir\" / ASTRACUT_SFXDIR / astracut-sfx/sfxdir.path)")
    path, gain, note = soundlib().find(name)
    return os.path.abspath(path), gain, note


def text_font(L):
    name = L.get("font", "Inter")
    if L.get("bold") and (name + " bold").lower() in ui.FONT_FILES:
        name = name + " Bold"
    return name


def text_adv(L, s):
    """Advance width (display px) of string s in text layer L, as AstraCut lays it out:
    AstraCut font px = font_size * 1000 / (ascent + descent at 1000); letter_spacing adds spacing*fs/20 per gap."""
    f = ui.font(text_font(L), 1000)
    a, d = f.getmetrics()
    fs = L.get("size", 64)
    return f.getlength(s) * fs / (a + d) + max(0, len(s) - 1) * L.get("spacing", 0) * fs / 20


def text_cap(L):
    """Cap height of text layer L per unit of AstraCut font_size (Inter about 0.60)."""
    f = ui.font(text_font(L), 1000)
    a, d = f.getmetrics()
    box = f.getbbox("H")
    return (box[3] - box[1]) / (a + d)


def text_layout(L):
    """'origin': left/right makes pos the left/right edge; 'split': 'words' -> one text layer per word."""
    L = dict(L)
    pos = list(L.get("pos", [0, 0]))
    org = L.pop("origin", "center")
    if org == "center" and L.get("split") != "words":
        L["pos"] = pos
        return [L]
    total = text_adv(L, L["text"])
    if org == "left":
        pos[0] += total / 2
    elif org == "right":
        pos[0] -= total / 2
    L["pos"] = pos
    if L.get("split") != "words":
        return [L]
    words = L["text"].split()
    left = pos[0] - total / 2
    colors = {int(k): v for k, v in L.get("word_color", {}).items()}
    gap = L.get("spacing", 0) * L.get("size", 64) / 20
    out = []
    for i, w in enumerate(words):
        W_ = copy.deepcopy(L)
        for k in ("split", "word_color"):
            W_.pop(k, None)
        pre = " ".join(words[:i]) + (" " if i else "")
        cx = left + text_adv(L, pre) + (gap if i else 0) + text_adv(L, w) / 2
        W_.update({"id": f"{L['id']}.{i}", "text": w, "pos": [cx, pos[1]], "_word": i})
        if i in colors:
            W_["color"] = colors[i]
        out.append(W_)
    return out


def layer_label(L):
    """A layer's display label: "label" or its id with _ / - as spaces."""
    if L.get("label"):
        return str(L["label"])
    return re.sub(r"[_-]+", " ", str(L.get("id", ""))).strip()


KEY_GAP = 0.0011      # s: min spacing of two key objects (AstraCut's editor treats keys within 1 ms as one key)


def space_key_objects(plan, rec):
    """Sub-frame slots: key objects (1e-4 s grid) closer than KEY_GAP merge into the earlier one when their channels
    and curves do not conflict, else the later one moves to the earlier + CURVE_EPS (generated times such as the arc
    apex or a squash peak are not on the frame grid and can land within 1 ms of another key). Edits rec.chk."""
    chk = rec.chk

    def nonconst(ch, i):
        lst = chk[ch]
        return i < len(lst) - 1 and abs(lst[i + 1][1] - lst[i][1]) > 1e-12

    warned = set()
    for _ in range(64):
        slots = {}
        for ch, lst in chk.items():
            for i, k in enumerate(lst):
                slots.setdefault(round(k[0] * 1e4), []).append((ch, i))
        keys = sorted(slots)
        times = {s: min(chk[ch][i][0] for ch, i in slots[s]) for s in keys}
        changed = False
        for sa, sb in zip(keys, keys[1:]):
            ta, tb = times[sa], times[sb]
            if tb - ta >= KEY_GAP:
                continue
            A, B = slots[sa], slots[sb]
            cha, chb = {ch for ch, _ in A}, {ch for ch, _ in B}
            curves = {json.dumps(chk[ch][i][2]) for ch, i in A + B if nonconst(ch, i)}
            if not (cha & chb) and len(curves) <= 1:
                for ch, i in B:
                    chk[ch][i][0] = ta
                changed = True
                break
            ok = True
            for ch, i in B:
                lst = chk[ch]
                nt = ta + CURVE_EPS
                if (i + 1 < len(lst) and nt > lst[i + 1][0] - KEY_GAP) or nt > rec.c1 + 1e-9:
                    ok = False
            if ok:
                for ch, i in B:
                    chk[ch][i][0] = ta + CURVE_EPS
                changed = True
                break
            if (sa, sb) not in warned:
                warned.add((sa, sb))
                plan.warn.append(f"{rec.lid}: key objects at {ta:.4f}s and {tb:.4f}s are closer than 1 ms and cannot move "
                                 f"(the editor reads them as one key)")
        if not changed:
            break
    for lst in chk.values():
        lst.sort(key=lambda k: k[0])


def keyframe_objs(plan, rec):
    """Clip keyframe objects (clip-local times) from rec.chk; one curve per key object."""
    F = plan.F
    kfs = {}
    sub = plan.sub_slots     # v4: key objects on a 1e-4 s grid (sub-frame curve slots), else one per frame
    if sub:
        space_key_objects(plan, rec)
    for ch, lst in rec.chk.items():
        for i, (t, v, cv) in enumerate(lst):
            key = round(t * 1e4) if sub else round(t * F)
            kf = kfs.setdefault(key, {"_curve": None, "_chs": set(), "_t": t})
            kf[ch] = v
            kf["_chs"].add(ch)
            if cv is not None and i < len(lst) - 1 and (not sub or abs(lst[i + 1][1] - v) > 1e-12):
                kf["_curve"] = cv
    out = []
    for key in sorted(kfs):
        kf = kfs[key]
        tl = (kf["_t"] if sub else key / F) - rec.c0
        if tl < -1e-6 or tl > rec.dur + 1e-6:
            plan.warn.append(f"{rec.lid}: key at {tl + rec.c0:.3f}s is outside the clip [{rec.c0:.3f},{rec.c1:.3f}] and was clamped")
            tl = min(max(tl, 0), rec.dur)
        obj = {"time": key_time(tl, rec.dur)}
        for k in REQUIRED + ["position_z", "pitch", "yaw"]:
            v = kf.get(k, rec.base_vals.get(k))
            if k == "opacity":
                v = min(max(v, 0), 1)
            if k == "scale":
                v = min(max(v * rec.scale_mul, 0.01), 100)
            if k == "position_z":
                v = min(max(v, -4), 4)
            obj[k] = round(v, 6)
        for k in ("stretch_x", "stretch_y"):     # grow (layerfx): stretch about the centre, position compensates
            if k in kf:
                obj[k] = round(min(max(kf[k], 0.001), 100), 6)
        obj["channels"] = sum(CH_BITS[c] for c in kf["_chs"])
        if kf["_curve"]:
            obj["curve"] = kf["_curve"]
        out.append(obj)
    return out


def rig_nulls(plan, rigs):
    """Rig specs -> /motion/nulls entries {name, pose, _parent}. Pose z is the plan's push fraction times F."""
    nulls = {}
    for name, r in rigs.items():
        rest = r["rest"]
        keys = []
        cur = dict(rest)
        evs = []
        last_end = None
        for seg in sorted(r["segs"], key=lambda s: s[0]):
            (t, d, to, ease, frm), ex = seg[:5], (seg[5] if len(seg) > 5 else {})
            if last_end is not None and plan.snap(t) < last_end - 1e-6:
                raise ValueError(f"rig {name}: a move starts at f{plan.fr(t)} before the previous move ends (f{plan.fr(last_end)}). "
                                 "One move per rig: use \"by\" keys (additive, overlapping ones go on an automatic child chain) "
                                 "or put the second move on a child rig (\"parent\").")
            last_end = plan.snap(t + d)
            f0 = dict(cur)
            if frm:
                for kk, vv in frm.items():
                    f0[kk] = rest[kk] * vv if kk == "zoom" else rest[kk] + vv
            t1 = dict(f0)
            if ex.get("by") is not None:     # additive: the pose at the start plus the delta (zoom multiplies)
                for kk, vv in ex["by"].items():
                    t1[kk] = f0[kk] * vv if kk == "zoom" else f0[kk] + vv
            elif to:
                for kk, vv in to.items():
                    t1[kk] = rest[kk] * vv if kk == "zoom" else rest[kk] + vv
            else:
                t1 = dict(rest)
            evs.append((plan.snap(t), f0, ease)); evs.append((plan.snap(t + d), t1, None)); cur = t1
        for (t, v, ease) in evs:
            obj = {"time": round(t, 6), "zoom": v["zoom"], "x": v["x"], "y": v["y"], "rotation": v["rotation"]}
            for kk in ("z", "pitch", "yaw"):
                if v.get(kk):
                    obj[kk] = v[kk] * (plan.focal if kk == "z" else 1)
            if ease:
                obj["curve"] = ease
            if keys and abs(keys[-1]["time"] - obj["time"]) < 1e-6:
                keys[-1] = obj
            else:
                keys.append(obj)
        pose = {"zoom": rest["zoom"], "x": rest["x"], "y": rest["y"], "rotation": rest["rotation"]}
        for kk in ("z", "pitch", "yaw"):
            if rest.get(kk):
                pose[kk] = rest[kk] * (plan.focal if kk == "z" else 1)
        if keys:
            pose["keys"] = keys
        nulls[name] = {"name": r.get("display", name) if plan.structure else name, "pose": pose, "_parent": r["parent"]}
    return nulls


def camera_items(plan, shots):
    """Split plan/shot camera lists into raw keys (absolute seconds) and per-shot preset items (absolute frames)."""
    P = plan.p
    cam = P.get("camera", [])
    cobj = cam if isinstance(cam, dict) else {"keys": cam}
    raw, items = [], {sh["id"]: [] for sh in shots}

    def classify(k, t_abs, where):
        names = [n for n in PRESETS if n in k]
        if len(names) > 1:
            raise ValueError(f"{where}: one preset per camera item, got {names}")
        if names:
            f = plan.fr(t_abs)
            sh = next((s for s in shots if s["_f0"] <= f < s["_f1"]), None)
            if sh is None:
                raise ValueError(f"{where}: preset at f{f} is outside every shot")
            spec = k[names[0]] if isinstance(k[names[0]], dict) else {}
            items[sh["id"]].append({"f0": f, "name": names[0], "spec": spec, "i": len(items[sh["id"]]) + 1})
        else:
            raw.append(dict(k, t=t_abs))
    for k in cobj.get("keys", []):
        classify(k, plan.t(k["t"]), "camera")
    for sh in shots:
        for k in sh.get("camera", []):
            classify(k, sh["_t0"] + plan.t(k["t"]), f"shot {sh['id']} camera")
    return raw, items, cobj


def prepare_joins(plan):
    """Shot "join" {carry, from, to, dir, peak, reason, ..., mod, dur, params, label}: modlib gets only the mod fields (and only
    when there is a "mod"); plan.joins keeps the rest for the checks. carry "speed" with "dir" writes the "speed" exit of the
    shot before and the "speed" enter of this shot when neither side has a macro of its own."""
    plan.joins = {}
    shots = plan.p["shots"]
    for i, s in enumerate(shots):
        j = s.get("join")
        if not isinstance(j, dict):
            continue
        plan.joins[s["id"]] = dict(j)
        mod = {k: j[k] for k in modlib.JOIN_ITEM if k in j}
        if j.get("mod"):
            s["join"] = mod
        else:
            s.pop("join")
        if j.get("carry") == "speed" and j.get("dir") and not j.get("mod") and i:
            prev = min((o for o in shots if o is not s), key=lambda o: abs(plan.t(o["start"]) + plan.t(o["dur"]) - plan.t(s["start"])))
            side = {"type": "speed", "dir": j["dir"], **({"peak": j["peak"]} if "peak" in j else {})}
            if "exit" not in prev and "enter" not in s:
                prev["exit"], s["enter"] = dict(side), dict(side)
                plan.info.append(f"join {prev['id']} -> {s['id']}: speed {j['dir']} writes exit and enter {{\"type\": \"speed\"}} "
                                 f"({SPEED_JOIN['out']} f out, cut, {SPEED_JOIN['in']} f in)")


SHAPE_ASSET = "shape-asset"      # not an editor command: execute() adds the media entry that shape clips hang on


def compile_plan(plan, render=True):
    """Returns (cmds, report). cmds: list of {"c":[words], "bind":name?} plus one {"motion":{...}} entry."""
    plan.use_eases()
    P = plan.p
    W, H, F = plan.W, plan.H, plan.F
    cmds, rows = [], []
    blank = None
    imported = {}
    geo = Geo(W, H, plan.focal)
    layer_cam = plan.lens.get("layer_camera", True)

    PHASE = {"import": 0, SHAPE_ASSET: 0, "add-track": 1, "add-clip": 2, "add-text": 2, "trim-clip": 3}

    def C(words, bind=None):
        d = {"c": [str(w) for w in words], "_ph": PHASE.get(words[0], 4)}
        if bind:
            d["bind"] = bind
        cmds.append(d)

    def asset(path):
        nonlocal imported
        if path not in imported:
            name = f"_a{len(imported)}"
            C(["import", path], bind=name)
            imported[path] = name
        return imported[path]

    prepare_joins(plan)
    modlib.prepare(plan)
    rigs = {}      # name -> {"pos":[x,y] units, "keys":[...], "z":..}
    parents = {}   # layer bind -> rig name

    # ---- rigs (nulls): plan-level "rigs", per-shot "rig" and shot-local "rigs"
    def rig_delta(d, where):
        """rig key deltas -> pose units: dx/dy px -> x/y (half-canvas), rot -> rotation."""
        out = {}
        for k, v in (d or {}).items():
            if k == "dx":
                out["x"] = out.get("x", 0) + v / (W / 2)
            elif k == "dy":
                out["y"] = out.get("y", 0) + v / (H / 2)
            elif k in ("x", "y"):
                out[k] = out.get(k, 0) + v
            elif k in ("rot", "rotation"):
                out["rotation"] = v
            elif k in ("zoom", "z", "pitch", "yaw"):
                out[k] = v
            else:
                raise ValueError(f"{where}: unknown rig key {k!r} (zoom, dx, dy, x, y, z, pitch, yaw, rot)")
        return out

    sidx = {s["id"]: i for i, s in enumerate(P["shots"])}
    tips = {}                  # rig key -> its deepest "by" chain level (members and child rigs hang there)
    plan._rig_base = {}        # chain level -> base rig key
    plan._shot_roots = set()
    plan._hud_rigs = set()     # shot-local rigs with "parent": "@camera.front" (HUD units: their layers are screen layers)
    plan.rig_info = {}
    k60 = F / 60.0
    ZERO = {"x": 0.0, "y": 0.0, "zoom": 1.0, "rotation": 0.0, "z": 0.0, "pitch": 0.0, "yaw": 0.0}

    def display_name(name, spec):
        """Null display name: "S{n} · {shot label}" for a shot root, "S{n} · {rig label}" for shot-local rigs."""
        if name.startswith("shot:") and name[5:] in sidx:
            sh = P["shots"][sidx[name[5:]]]
            return f"S{sidx[name[5:]] + 1} · {sh.get('label') or sh['id']}"
        if "/" in name and name.split("/", 1)[0] in sidx:
            sid, rn = name.split("/", 1)
            return f"S{sidx[sid] + 1} · {spec.get('label') or rn}"
        return spec.get("label") or name

    def add_rig(name, spec, t0):
        pos = spec.get("pos", [0, 0])
        rest = {"zoom": spec.get("zoom", 1), "x": pos[0] / (W / 2), "y": pos[1] / (H / 2), "rotation": spec.get("rot", 0),
                "z": spec.get("z", 0), "pitch": spec.get("tilt", [0, 0])[0], "yaw": spec.get("tilt", [0, 0])[1]}
        rigs[name] = {"rest": rest, "segs": [], "t0": t0, "parent": spec.get("parent"), "abs": list(pos),
                      "spec": spec, "moves": [], "levels": [name], "display": display_name(name, spec)}
        tips[name] = name
        sid = name[5:] if name.startswith("shot:") else (name.split("/", 1)[0] if "/" in name else None)
        plan.rig_info[name] = {"label": spec.get("label"), "display": rigs[name]["display"], "shot": sid,
                               "macros": [], "members": [], "chain": [name]}
        rig_keys(name, spec, t0)
        return rigs[name]

    def level(name, k):
        """Chain level k (2..4) of rig `name`: a child null at pos 0 (translations add, zoom / rotation share the pivot)."""
        r = rigs[name]
        while len(r["levels"]) < k:
            j = len(r["levels"]) + 1
            if j > 4:
                raise ValueError(f"rig {name}: more than 4 overlapping \"by\" moves (chain depth 4)")
            nm = f"{name}·{j}"
            rigs[nm] = {"rest": dict(ZERO, x=0.0, y=0.0), "segs": [], "t0": r["t0"], "parent": r["levels"][-1],
                        "abs": list(r["abs"]), "spec": {}, "moves": [], "levels": [nm], "display": f"{r['display']} ·{j}",
                        "chain_of": name}
            r["levels"].append(nm)
            plan._rig_base[nm] = name
            plan.rig_info[name]["chain"].append(nm)
            tips[name] = nm
        return r["levels"][k - 1]

    def comb(a, b):          # pose offsets a (+) b: zoom multiplies, the rest adds
        out = dict(a)
        for kk, vv in b.items():
            out[kk] = out.get(kk, ZERO[kk]) * vv if kk == "zoom" else out.get(kk, ZERO[kk]) + vv
        return out

    def diff(b, a):          # b (-) a
        return {kk: (b[kk] / (a.get(kk, 1.0) or 1e-9) if kk == "zoom" else b[kk] - a.get(kk, ZERO[kk])) for kk in b}

    def px_of(dl):           # pose delta -> (dx, dy) display px
        return dl.get("x", 0.0) * W / 2, dl.get("y", 0.0) * H / 2

    def rig_keys(name, spec, t0):
        """Rig "in" and keys -> null segments. to: one move at a time on the rig (overlap = error); by: additive,
        on the rig when it is free, else on the first free chain level <rig>·2..4; spring / antic / arc / press
        generate their legs (arc always on a chain level: a null key has one curve for every channel)."""
        r = rigs[name]
        info = plan.rig_info[name]
        wr = float(spec.get("w", 600))
        cls = spec.get("class", "card" if wr * 1920 / W <= PANEL_W else "panel")
        items = []
        if spec.get("in"):
            items.append(("in", spec["in"]))
        for k in spec.get("keys", []):
            items.append(("key", k))
        if not items:
            return
        simple = not plan.v4 and not spec.get("in") and not any(
            x in k for k in spec.get("keys", []) for x in ("by", "spring", "antic", "arc", "press"))
        if simple:       # motion_version 3: the old segments, byte for byte
            for k in spec.get("keys", []):
                r["segs"].append((t0 + plan.t(k["t"]), plan.t(k.get("dur", 0.5)), rig_delta(k.get("to", {}), f"rig {name}"),
                                  plan.ease(k.get("ease", "beat")), rig_delta(k.get("from"), f"rig {name}") or None))
            return
        items.sort(key=lambda it: plan.t(it[1].get("t", 0)))
        cur = dict(ZERO)
        ends = {1: -1e9}
        lvl_cur = {}

        def place(start, end, kinds):
            for j in kinds:
                if ends.get(j, -1e9) <= start + 1e-6:
                    ends[j] = max(ends.get(j, -1e9), end)
                    return j
            raise ValueError(f"rig {name}: more than 4 overlapping \"by\" moves (chain depth 4)")

        def d_eff(dl):
            dx, dy = px_of(dl)
            de = math.hypot(dx, dy) * 1920 / W
            de += 0.5 * wr * 1920 / W * abs(dl.get("zoom", 1.0) - 1.0)
            de += 0.5 * wr * 1920 / W * abs(math.radians(dl.get("rotation", 0.0)))
            return de

        for kind, k in items:
            where = f"rig {name}"
            t = t0 + plan.t(k.get("t", 0))
            if kind == "key" and "press" in k:
                ps = dict(k["press"] if isinstance(k["press"], dict) else {})
                dd0, ov0 = PRESS_V5 if plan.v5 else (0.06, 0.10)
                depth, over, zeta = float(ps.get("depth", dd0)), float(ps.get("over", ov0)), float(ps.get("zeta", 0.45))
                d1, h = round(5 * k60) / F, round(10 * k60) / F
                leg = spring_leg(zeta)
                vals = spring_values(1 - depth, 1.0, over, zeta, 1.0, 0.004)
                legs = [(t, d1, {"zoom": 1 - depth}, EASE["wind"])]
                prev = 1 - depth
                for j, v in enumerate(vals):
                    legs.append((t + d1 + j * h, h, {"zoom": v / prev}, leg))
                    prev = v
                lv = place(t, legs[-1][0] + legs[-1][1], [1, 2, 3, 4])
                nm = level(name, lv) if lv > 1 else name
                for (a, d, dl, c) in legs:
                    rigs[nm]["segs"].append((a, d, {}, c, None, {"by": dl}))
                info["macros"].append({"kind": "press", "t": round(t, 6), "dur": round(legs[-1][0] + legs[-1][1] - t, 6),
                                       "params": {"depth": depth, "over": over, "zeta": zeta, "level": nm}})
                continue
            if kind == "in":
                p = k.get("p", "rise")
                amt = k.get("amount", 1.0)
                frm_u = {}
                pre = IN.get(p, {})
                for kk in ("dx", "dy"):
                    if kk in pre:
                        frm_u[kk] = pre[kk] * amt
                if p == "pop":
                    frm_u["zoom"] = RIG_IN_V5["pop"] if plan.v5 else 0.6
                elif p == "grow":
                    frm_u["zoom"] = 0.05
                frm_u.update(k.get("from", {}))
                frm = dict(ZERO)
                frm.update(rig_delta(frm_u, where))
                target = dict(ZERO)
                delta = diff({kk: target[kk] for kk in frm}, frm)
                en = k.get("ease") or ("enter-long" if plan.v5 else IN_EASE_V4.get(p, "enter"))
                spring = k.get("spring")
                if en == "spring":
                    en, spring = "enter", (spring if spring is not None else "auto")
                mode = "to"
            else:
                en = k.get("ease", "move" if plan.v4 else "beat")
                spring = k.get("spring")
                if "by" in k:
                    mode, frm = "by", None
                    delta = rig_delta(k["by"], where)
                    target = None
                else:
                    mode = "to"
                    frm = rig_delta(k.get("from"), where) or None
                    target = rig_delta(k.get("to", {}), where)
                    start = comb(dict(ZERO), frm) if frm else dict(cur)
                    if not target:
                        target = dict(ZERO)
                    delta = diff(target, start)
            curve = plan.ease(en)
            sp = None
            if spring not in (None, False, 0):
                sp = spring_spec(spring, cls, plan.v5)
                if sp[0] <= 0 and not sp[3]:
                    sp = None
            if kind == "key" and k.get("antic") and "ease" not in k:
                curve = EASE["release"]
            lc = spring_leg(sp[1]) if sp else curve
            if sp and sp[2] not in (None, "auto"):
                d = plan.t(sp[2])
            elif k.get("dur", "auto") != "auto":
                d = plan.t(k["dur"])
            elif plan.v5:
                de = d_eff(delta)
                d = band_frames(plan, "small" if wr * 1920 / W < 240 else "pan" if de >= BAND_REACH else "hero", de, lc, None, 0,
                                where) / F
            elif plan.v4:
                d = auto_frames(plan, d_eff(delta), wr * 1920 / W, lc, None, 0, where) / F
            else:
                d = 0.5
            ts = plan.snap(t)
            d = max(plan.snap(ts + d) - ts, 1.0 / F)
            # antic: a reverse of amount * delta before ts (keys only)
            pre_legs = []
            if kind == "key" and k.get("antic"):
                a = k["antic"]
                am0 = ANTIC_V5 if plan.v5 else 0.15
                aspec = a if isinstance(a, dict) else {"amount": am0 if a is True else float(a)}
                amount = float(aspec.get("amount", am0))
                dpx = d_eff({kk: vv for kk, vv in delta.items() if kk in ("x", "y")})
                ae = min(max(amount * dpx, 4.0), 0.2 * dpx) / dpx if dpx > 0 else min(amount, 0.2)
                if aspec.get("dur", "auto") != "auto":
                    da = plan.t(aspec["dur"])
                else:
                    da = round((8 if wr * 1920 / W > 700 else 6 if wr * 1920 / W >= 240 else 4) * k60) / F
                wound = {kk: (1 - ae * (vv - 1)) if kk == "zoom" else -ae * vv for kk, vv in delta.items()}
                pre_legs = [(ts - da, da, wound, EASE["wind"])]
                rem = {kk: (vv / wound[kk] if kk == "zoom" else vv - wound[kk]) for kk, vv in delta.items()}
                info["macros"].append({"kind": "antic", "t": round(ts - da, 6), "dur": round(da, 6), "params": {"amount": round(ae, 4)}})
            else:
                rem = dict(delta)
            # main legs (relative deltas from the leg start); spring: extrema around the target
            if sp:
                over, zeta, _, over_px = sp
                leg = spring_leg(zeta)
                mainc = max(rem, key=lambda c: abs(px_of({c: rem[c]})[0] + px_of({c: rem[c]})[1]) if c in ("x", "y")
                            else (abs(rem[c] - 1) * 0.5 * wr if c == "zoom" else abs(rem[c])))
                # over_px: x / y overshoot over_px * |d_c px| / chord px (in half-size units); zoom / rotation keep
                # `over` (spring_spec: the explicit over, else 0 when only over_px is given)
                halves = {"x": W / 2, "y": H / 2}
                chord_px = math.hypot(*[rem[c] * halves[c] for c in ("x", "y") if c in rem])
                use_px = bool(over_px) and chord_px > 1e-9
                amp0 = {}
                for c, vv in rem.items():
                    if c in halves and use_px:
                        amp0[c] = float(over_px) * abs(vv) / chord_px      # chord in px, vv in half-size units
                    elif c == "zoom":
                        amp0[c] = over if abs(vv - 1.0) > 1e-12 else 0.0
                    else:
                        amp0[c] = abs(vv) * over
                if mainc == "zoom":
                    n = spring_count(over, zeta, 1.0, 0.004)
                elif mainc in halves:
                    S = abs(rem[mainc])
                    thr = max(0.5 / halves[mainc], 0.004 * S)
                    n = spring_count(1.0, zeta, amp0[mainc], thr) if use_px else spring_count(over, zeta, S, thr)
                else:
                    n = spring_count(over, zeta, abs(rem[mainc]), 0.004 * abs(rem[mainc]))
                if use_px and mainc not in halves:
                    pc = max([c for c in halves if c in rem], key=lambda c: amp0[c] * halves[c])
                    n = max(n, spring_count(1.0, zeta, amp0[pc], 0.5 / halves[pc]))
                r_ = decay_r(zeta)
                seq = []          # cumulative relative pose after each leg
                for j in range(n + 1):
                    pose = {}
                    for c, vv in rem.items():
                        if c == "zoom":
                            amp = amp0[c] * (r_ ** j) if j < n else 0.0
                            sg = 1 if vv >= 1 else -1
                            pose[c] = vv * (1 + (sg if j % 2 == 0 else -sg) * amp) if j < n else vv
                        else:
                            sg = 1 if vv >= 0 else -1
                            amp = amp0[c] * (r_ ** j) if j < n else 0.0
                            pose[c] = vv + (sg if j % 2 == 0 else -sg) * amp
                    seq.append(pose)
                legs = []
                for j, pose in enumerate(seq):
                    legs.append((ts + j * d, d, pose, leg))
                info["macros"].append({"kind": "spring", "t": round(ts, 6), "dur": round(d * (n + 1), 6),
                                       "params": {"over": over, "zeta": zeta, "h": round(d * F, 3), "legs": n + 1}})
            else:
                legs = [(ts, d, rem, curve)]
            arrive = ts + d
            start_t = pre_legs[0][0] if pre_legs else ts
            end_t = legs[-1][0] + legs[-1][1]
            # place: "to" / "in" on the rig itself (one move at a time), "by" on the first free level
            lv = 1 if mode == "to" else place(start_t, end_t, [1, 2, 3, 4])
            if mode == "to":
                ends[1] = max(ends.get(1, -1e9), end_t)
            nm = level(name, lv) if lv > 1 else name
            if mode == "to":
                base = comb(dict(ZERO), frm) if frm else (dict(cur))
                p0 = dict(base)
                first = True
                for (a, dd, dl, c) in pre_legs:
                    p1 = comb(p0, dl)
                    rigs[nm]["segs"].append((a, dd, {kk: p1[kk] for kk in dl}, c, frm if first and frm else None))
                    first = False
                    p0 = p1
                wound0 = dict(p0)
                for (a, dd, dl, c) in legs:      # leg poses are relative to the main start (after the antic)
                    p1 = comb(wound0, dl)
                    rigs[nm]["segs"].append((a, dd, {kk: p1[kk] for kk in dl}, c, frm if first and frm else None))
                    first = False
                cur = comb(wound0, legs[-1][2]) if legs else cur
                for kk in list(cur):
                    if kk in (target or {}):
                        cur[kk] = target[kk]
            else:
                prev = {kk: (1.0 if kk == "zoom" else 0.0) for kk in delta}
                for (a, dd, dl, c) in pre_legs:
                    rigs[nm]["segs"].append((a, dd, {}, c, None, {"by": dl}))
                    prev = dict(dl)
                acc = dict(prev)
                for (a, dd, dl, c) in legs:
                    tgt = comb(prev, dl) if pre_legs else dl
                    step = diff(tgt, acc)
                    rigs[nm]["segs"].append((a, dd, {}, c, None, {"by": step}))
                    acc = tgt
                if lv == 1:
                    cur = comb(cur, delta)
            # follow sources and the arc (a perpendicular bump on a chain level, wind legs)
            dxp, dyp = px_of(delta)
            r["moves"].append({"t0": ts, "t1": arrive, "d": d, "dx": dxp, "dy": dyp, "zoom": delta.get("zoom", 1.0) - 1.0,
                               "kind": kind, "level": nm})
            if kind == "in":
                info["macros"].append({"kind": "in", "t": round(ts, 6), "dur": round(end_t - ts, 6), "params": {"p": k.get("p", "rise")}})
            arc = k.get("arc")
            chord = math.hypot(dxp, dyp)
            if arc is None and plan.v4 and not plan.v5 and mode == "by" and chord * 1920 / W >= 120:
                arc = 0.12
            if arc:
                amount = 0.12 if arc is True else (float(arc) if isinstance(arc, (int, float)) else float(arc.get("arc", 0.12)))
                side = arc.get("side", "auto") if isinstance(arc, dict) else "auto"
                if amount > 0 and chord > 1e-6:
                    nx, ny = -dyp / chord, dxp / chord
                    if side == "auto":
                        flip = ny > 0 if abs(dxp) >= abs(dyp) else nx * (-1 if r["abs"][0] > 0 else 1) < 0
                    else:
                        flip = {"up": ny > 0, "down": ny < 0, "left": nx > 0, "right": nx < 0}.get(side, False)
                    if flip:
                        nx, ny = -nx, -ny
                    bump = {"x": nx * amount * chord / (W / 2), "y": ny * amount * chord / (H / 2)}
                    tm = plan.snap(ts + curve_t50(lc) * d)
                    if tm <= ts or tm >= arrive:
                        tm = ts + d / 2
                    lv2 = place(ts, arrive, [2, 3, 4])
                    nm2 = level(name, lv2)
                    rigs[nm2]["segs"].append((ts, tm - ts, {}, EASE["wind"], None, {"by": bump}))
                    rigs[nm2]["segs"].append((tm, arrive - tm, {}, EASE["wind"], None, {"by": {kk: -vv for kk, vv in bump.items()}}))
                    info["macros"].append({"kind": "arc", "t": round(ts, 6), "dur": round(arrive - ts, 6),
                                           "params": {"arc": amount, "chord": round(chord, 2), "side": side, "level": nm2}})

    def rig_ref(shot, name, shot_rig):
        """layer/rig 'rig'/'parent' value -> rig key. 'shot' = this shot's rig, 'none' = no rig,
        a shot-local rig name wins over a plan-level one."""
        if name in (None, "none"):
            return None
        if name == "shot":
            return tips.get(shot_rig, shot_rig)
        local = f"{shot['id']}/{name}"
        if local in rigs:
            return tips.get(local, local)
        if name not in rigs:
            raise ValueError(f"shot {shot['id']}: unknown rig {name!r}")
        return tips.get(name, name)

    def rig_members(shot, order):
        """Per shot, after the layers exist: rig "fade_members" (stagger fades of members without an own "in"), rig
        "follow" (secondary keys on every member, resolved in V4Builder.follow) and press "ring" timing."""
        s0, s1 = shot["_t0"], shot["_t1"]
        mine = [L for L in order if L["_shot"] is shot]
        for rk, r in rigs.items():
            spec = r.get("spec") or {}
            levels = set(r.get("levels", [rk]))
            members = [L for L in mine if L.get("_rig") in levels]
            if not members:
                continue
            plan.rig_info.setdefault(rk, {"macros": [], "members": [], "chain": [rk]})["members"] += \
                [L["id"] for L in members if L["id"] not in plan.rig_info[rk]["members"]]
            fo = spec.get("follow")
            fo = {} if fo is True else fo
            if spec.get("in") and spec.get("fade_members", "stagger") == "stagger":
                step = plan.t((fo or {}).get("step", "2f")) if isinstance(fo, dict) and "step" in fo else (0 if plan.v5 else 2 * k60 / F)
                t_in = r["t0"] + plan.t(spec["in"].get("t", 0)) - s0
                fd = f"{(12 if plan.v5 else 6) * k60:g}f"
                for i, L in enumerate(m for m in members if "in" not in m):
                    L["in"] = {"p": "fade", "t": round(t_in + i * step, 9), "dur": fd, "fade": fd}
                plan.rig_info[rk]["macros"].append({"kind": "fade_members", "t": round(t_in + s0, 6), "dur": round(6 * k60 / F, 6),
                                                    "params": {"step": round(step * F, 3), "n": len(members)}})
            if isinstance(fo, dict) and (spec.get("follow") is not None):
                lag, step = plan.t(fo.get("lag", "2f")), plan.t(fo.get("step", "1f"))
                drag, settle, zeta = float(fo.get("drag", 0.08)), float(fo.get("settle", 0.05)), float(fo.get("zeta", 0.45))
                for mv in r["moves"]:
                    if not (s0 - 1e-6 <= mv["t0"] < s1):
                        continue
                    for ch, dv in (("dx", mv["dx"]), ("dy", mv["dy"]), ("zoom", mv["zoom"])):
                        if abs(dv) < (0.5 if ch != "zoom" else 0.002):
                            continue
                        for i, L in enumerate(members):
                            L.setdefault("_follow", []).append({"ch": ch, "delta": dv, "t0": mv["t0"], "t1": mv["t1"], "d": mv["d"],
                                                                "lag": lag + i * step, "drag": drag, "settle": settle,
                                                                "zeta": zeta, "rig": rk})
        for L in mine:      # press "ring": the ring layer starts 3 f after the spring peak (5 f press + 10 f leg)
            prs = [dict(k["press"], t=k.get("t", 0)) for k in L.get("keys", []) if isinstance(k.get("press"), dict)]
            v = L.get("press")
            prs += v if isinstance(v, list) else ([v] if isinstance(v, dict) else [])
            for pr in prs:
                if not pr.get("ring"):
                    continue
                R = next((x for x in mine if x["id"] == pr["ring"]), None)
                if R is None:
                    raise ValueError(f"shot {shot['id']}: press ring {pr['ring']!r} is not a layer of this shot")
                tr = plan.snap(plan.t(pr.get("t", 0)) + 18 * k60 / F)
                R.setdefault("in", {"p": "fade"})
                R["in"]["t"] = tr
                if plan.t(R.get("from", 0)) > tr:
                    R["from"] = tr

    for name, spec in P.get("rigs", {}).items():
        add_rig(name, spec, 0.0)

    # ---- shots
    order = []
    for si, shot in enumerate(P["shots"]):
        s0 = plan.t(shot["start"]); sd = plan.t(shot["dur"])
        shot["_t0"], shot["_t1"] = s0, s0 + sd
        shot["_f0"], shot["_f1"] = plan.fr(s0), plan.fr(s0 + sd)
        rig_name = None
        en, ex = shot.get("enter"), shot.get("exit")
        on_rig = [m for m in (en, ex) if m and (m.get("on") == "rig" or not layer_cam)]
        real_root = bool(shot.get("rig") or on_rig)
        if real_root or plan.structure:      # structure: every shot gets its root null (identity unless keyed)
            rig_name = f"shot:{shot['id']}"
            r = add_rig(rig_name, shot.get("rig", {}), s0)
            plan._shot_roots.add(rig_name)
            if en and en in on_rig:
                d = plan.t(en.get("dur", RIG_ENTER_DUR[en["type"]])); frm = dict(RIG_ENTER[en["type"]])
                r["segs"].append((s0, d, {}, plan.ease(en.get("ease", "out")), frm))
            if ex and ex in on_rig:
                d = plan.t(ex.get("dur", RIG_EXIT_DUR[ex["type"]])); to = RIG_EXIT[ex["type"]]
                r["segs"].append((s0 + sd - d, d, dict(to), plan.ease(ex.get("ease", "in-strong")), None))
        shot["_rig"] = rig_name
        # shot-local rigs: times shot-relative, parent defaults to the shot rig
        local = shot.get("rigs", {})
        for rn, spec in local.items():
            add_rig(f"{shot['id']}/{rn}", spec, s0)
        for rn, spec in local.items():
            if spec.get("parent") == CAM_FRONT:      # HUD unit: the rig hangs on "Screen overlays" (screen layers)
                rigs[f"{shot['id']}/{rn}"]["parent"] = None
                rigs[f"{shot['id']}/{rn}"]["hud"] = CAM_FRONT
                plan._hud_rigs.add(f"{shot['id']}/{rn}")
                continue
            if isinstance(spec.get("parent"), str) and spec["parent"].startswith("@camera"):
                raise ValueError(f"shot {shot['id']}: rig {rn}: \"parent\" \"{spec['parent']}\" - a rig can hang on "
                                 f"\"{CAM_FRONT}\" (HUD) only")
            rigs[f"{shot['id']}/{rn}"]["parent"] = rig_ref(shot, spec.get("parent", "shot"), rig_name)

        def steps_off(steps, i, shape=None, sid="", n=None):
            if plan.v4:      # stagger shape (v4 default "jitter"; a list of steps keeps working as given)
                if not isinstance(steps, list) and plan.t(steps) <= 0:
                    return 0.0
                # n = the whole row: jitter gaps are tuned over the row (CV >= 0.2), so a prefix is not the same row
                return stagger_offsets(plan, steps, max(n or 0, i + 1), shape or ("even" if plan.v5 else "jitter"), sid)[i]
            steps = steps if isinstance(steps, list) else [steps]
            return sum(plan.t(steps[j % len(steps)]) for j in range(i))
        frost = []   # glass cards (mode matte): (background id, frosted copy) placed right after the background
        import assemble   # "assemble" heroes -> exploded part layers (lanes, life, collapse); "life" -> keys (assemble.py)
        asm_ctx = {"rigs": rigs, "add_rig": add_rig, "rig_ref": rig_ref, "rig_delta": rig_delta,
                   "shot_rig": rig_name if real_root else None}     # a structure-only root never takes an entrance
        n_rigs = set(rigs)
        for L0 in assemble.expand_shot(plan, shot, asm_ctx, render):
            L0 = copy.deepcopy(L0)
            if plan.v5:
                text_defaults5(plan, shot, L0)
            modlib.take_vfx(plan, shot, L0)
            pre = [L0]
            if "counter" in L0:
                pre = expand_counter(plan, shot, L0)
            elif L0.get("anim") == "rise-blur":
                pre = expand_rise(plan, shot, L0)
            elif glass_spec(L0) is not None:
                pre, more = expand_glass(plan, shot, L0, shot["layers"])
                frost += more
            for Lx in modlib.split_anim(plan, shot, pre, layerfx.expand):     # split / type / v3 counter / shape types / draw fallback
                parts = text_layout(Lx) if Lx.get("kind") == "text" else [Lx]
                for L in parts:
                    L["_shot"] = shot
                    L["_rig"] = rig_ref(shot, L["rig"], rig_name) if "rig" in L else rig_name
                    if "_word" in L and "in" in L:   # split words: in.t + cumulative "step"
                        L["in"]["t"] = plan.t(L["in"].get("t", 0)) + steps_off(L.get("step", "8f"), L["_word"], L.get("shape"),
                                                                                 str(L["id"]).rsplit(".", 1)[0], len(parts))
                        if "_rise" in L:     # rise-blur words start their clip with the rise (the vfx.in blur runs then)
                            L["from"] = max(L["in"]["t"], plan.t(L.get("from", 0)))
                    order.append(L)
        for src, B in frost:
            i = next(k for k, x in enumerate(order) if x["_shot"] is shot and x["id"] == src)
            B["_shot"], B["_rig"] = shot, order[i]["_rig"]
            order.insert(i + 1, B)
        # stagger helper: {"ids":[...], "t": start, "step": "4f" | ["4f","6f",...]} sets in.t for each
        for st in shot.get("stagger", []):
            for i, lid in enumerate(st["ids"]):
                hit = False
                for L in order:
                    if L["id"] == lid and L["_shot"] is shot:
                        hit = True
                        L.setdefault("in", {})
                        L["in"]["t"] = plan.t(st["t"]) + steps_off(st["step"], i, st.get("shape"), ",".join(map(str, st["ids"])),
                                                                       len(st["ids"]))
                        if "p" in st:
                            L["in"].setdefault("p", st["p"])
                if not hit:
                    raise ValueError(f"shot {shot['id']}: stagger id {lid!r} is not a layer of this shot")
        if real_root is False and rig_name:       # assemble rigs made without a shot rig hang on the structure root
            for nm in set(rigs) - n_rigs:
                if rigs[nm]["parent"] is None and nm.startswith(f"{shot['id']}/"):
                    rigs[nm]["parent"] = rig_name
        rig_members(shot, order)

    # a rig may name a shot rig ("shot:<id>") that only existed because of the shot's enter/exit macros (now on the
    # camera): give it an empty (keyless) shot rig so old plans keep compiling
    for name, r in list(rigs.items()):
        par = r["parent"]
        if par and par not in rigs and par.startswith("shot:"):
            shot = next((s for s in P["shots"] if f"shot:{s['id']}" == par), None)
            if shot is not None:
                add_rig(par, {}, shot["_t0"])
    # plan-level (and shot-root) rigs name their parent raw: hang them on the parent's deepest chain level, as
    # rig_ref does for shot-local rigs, so a child rig sees the parent's arcs / overlapping "by" moves / presses
    for name, r in rigs.items():
        if r["parent"] and "chain_of" not in r:
            r["parent"] = tips.get(r["parent"], r["parent"])
    # nested rigs: a rig with "parent" stores its pose relative to the parent rig's origin
    for name, r in rigs.items():
        if r["parent"] and r["parent"] not in rigs:
            raise ValueError(f"rig {name}: unknown parent {r['parent']!r}")
        if r["parent"]:
            pa = rigs[r["parent"]]["abs"]
            r["rest"]["x"] = (r["abs"][0] - pa[0]) / (W / 2)
            r["rest"]["y"] = (r["abs"][1] - pa[1]) / (H / 2)
    hud = set()      # every chain level of a HUD rig and of the rigs below it
    for name in rigs:
        n, seen = name, set()
        while n and n not in seen:
            seen.add(n)
            if plan._rig_base.get(n, n) in plan._hud_rigs:
                hud.add(name)
                break
            n = rigs[n]["parent"] if n in rigs else None
    plan._hud_levels = hud
    nulls = rig_nulls(plan, rigs)
    poser = RigPoser(geo, nulls)

    def ident(n, depth=0):
        nd = nulls.get(n)
        if nd is None or depth > 64:
            return False
        ps = nd["pose"]
        if ps.get("keys") or any(abs(ps.get(k, 1.0 if k == "zoom" else 0.0) - (1.0 if k == "zoom" else 0.0)) > 1e-12
                                 for k in ("zoom", "x", "y", "rotation", "z", "pitch", "yaw")):
            return False
        return nd.get("_parent") is None or ident(nd["_parent"], depth + 1)
    plan._ident_rigs = {n for n in nulls if ident(n)}     # keyless identity chains (structure roots): no-ops

    # draw order: tracks are created bottom -> top; every new track goes on top
    order.sort(key=lambda L: L.get("layer", 0))
    if render:   # check (render=False) must not create output folders next to the plan
        os.makedirs(plan.assets, exist_ok=True)

    def blank_asset():
        nonlocal blank
        if blank is None:
            blank = "_shape"
            C([SHAPE_ASSET], bind=blank)      # an entry without a picture file: the editor draws clip.shape itself
        return blank

    plan._rigabs = {name: tuple(r["abs"]) for name, r in rigs.items()}
    plan._res = {}     # lid -> rendered PNG {path, px, disp, info, pad} (glass derives its matte / frosted copy from it)
    recs = [resolve_layer(plan, L, render, asset, blank_asset) for L in order]
    # counters: bake each part's motion from the whole-range layer; blur_motion: position keys onto an auto null
    ctr = {}
    for rec in recs:
        if "_ctr" in rec.L:
            ctr.setdefault((rec.sid, rec.L["_ctr"]["id"]), []).append(rec)
    for parts in ctr.values():
        tL = dict(parts[0].L["_ctr_tpl"], _shot=parts[0].L["_shot"], _rig=parts[0].L["_rig"])
        bake_counter(plan, parts, resolve_layer(plan, text_layout(tL)[0], False, asset, blank_asset))
        parts[0].row_c1 = parts[-1].c1
    for rec in recs:
        if rec.L.get("blur_motion"):
            blur_motion(plan, rec, nulls)
    layer_look(plan, recs)
    vis = [r for r in recs if not r.aux]     # hidden mattes / frosted copies stay out of the camera model and checks

    # ---- camera: /camera with its own keys; raw keys + shot presets/macros composed (CameraModel)
    cam_parent = P.get("camera_parent")
    raw, items, cobj = camera_items(plan, P["shots"])
    cam_parent = cobj.get("parent", cam_parent)
    cam = CameraModel(plan, geo, poser, vis)
    if cam_parent:
        if cam_parent not in rigs:
            raise ValueError(f"camera parent {cam_parent!r} is not a rig")
        cam.parent = tips.get(cam_parent, cam_parent)      # the rig's deepest chain level (arcs, overlapping by)
    cam.build_raw(raw)
    drift0 = []
    if cobj.get("drift"):
        drift0 = [cobj["drift"]]
    for shot in P["shots"]:
        sh = {"id": shot["id"], "f0": shot["_f0"], "f1": shot["_f1"], "rig": shot["_rig"]}
        cam.shots.append(sh)
    cam.shots.sort(key=lambda s: s["f0"])
    for shot in P["shots"]:
        sh = next(s for s in cam.shots if s["id"] == shot["id"])
        its = list(items[shot["id"]])
        for spec in drift0:
            if not any(it["name"] == "drift" and it["f0"] == sh["f0"] for it in its):
                its.append({"f0": sh["f0"], "name": "drift", "spec": spec, "i": -1})
        en, ex = shot.get("enter"), shot.get("exit")
        if en and layer_cam and en.get("on", "camera") == "camera":
            its.append({"f0": sh["f0"], "name": "enter", "spec": en, "i": -2})
        if ex and layer_cam and ex.get("on", "camera") == "camera":
            dd = max(1, plan.fr(plan.t(ex.get("dur", SHOT_EXIT_DUR.get(ex["type"], "24f")))))
            its.append({"f0": sh["f1"] - dd, "name": "exit", "spec": ex, "i": 10 ** 6})
        cam.compose(sh, its)
    end = max([s["f1"] for s in cam.shots] + [0])
    cam.emit(end)
    plan.cam, plan.recs, plan.poser, plan.geo = cam, vis, poser, geo
    live = layer_cam and (cam.moving or cam.parent or any(r.screen for r in recs))
    plan.cam_live = live

    # ---- layers that depend on the camera: screen-tracked (cursors) and world backgrounds (coverage auto scale)
    for rec in recs:
        if rec.screen == "track":
            if live:
                track_to_screen(plan, rec)
            else:
                rec.screen = False
        if rec.screen and not live:
            plan.warn.append(f"{rec.lid}: \"screen\" needs layer_camera (lens) - ignored")
            rec.screen = False
    for rec in recs:
        if rec.aux and rec.L.get("_from", [None])[0] == "blur":
            continue        # a frosted glass copy takes its background's scale (below)
        if rec.bg and rec.auto_scale and rec.wsize:
            need = coverage_need(plan, rec)
            if need > 1.0:
                rec.scale_mul = need * 1.02
                plan.info.append(f"{rec.lid}: {'screen' if rec.screen else 'world'} background auto scale x{rec.scale_mul:.2f} "
                                 f"(covers the frame on every frame{'' if rec.screen else ' of the camera path'})")
    by_lid = {r.lid: r for r in recs}
    for rec in recs:
        if rec.aux and rec.L.get("_from", [None])[0] == "blur":
            rec.scale_mul = by_lid[rec.L["_from"][1]].scale_mul
    screen_null = screen_nulls(plan, recs) if live else {}
    layer_sweeps(plan, recs)
    modlib.layer_vfx(plan, recs)
    effects = look_effects(plan, recs, render)
    look_checks(plan, recs)

    # ---- emit layers
    for rec in recs:
        for words, bind in rec.head:
            C(words, bind)
        if rec.kind != "text":
            static = dict(rec.static)
            static["scale"] = static["scale"] * rec.scale_mul
            if rec.screen == "track":
                static["position_x"], static["position_y"] = rec.base_vals["position_x"], rec.base_vals["position_y"]
            for k, v in static.items():
                C(["set", f"@ptr:{rec.lid}/{k}", json.dumps(v, separators=(",", ":"))])
        elif rec.screen == "track":
            for k in ("position_x", "position_y"):
                C(["set", f"@ptr:{rec.lid}/{k}", json.dumps(max(-1.0, min(1.0, rec.base_vals[k])))])
        if rec.kind == "text":               # AstraCut holds a text's own position inside -1..1; a key may lie further out in the world
            for k in ("position_x", "position_y"):
                if abs(rec.base_vals[k]) > 1 and not rec.chk.get(k):
                    rec.chk[k] = [[rec.c0, rec.base_vals[k], None]]
        kf = keyframe_objs(plan, rec)
        if kf:
            C(["set", f"@ptr:{rec.lid}/keyframes", json.dumps(kf, separators=(",", ":"))])
        vj = vfx_json(rec)
        if vj:
            C(["set", f"@ptr:{rec.lid}/vfx", json.dumps(vj, ensure_ascii=False, separators=(",", ":"))])
        for k, v in rec.extra.items():
            C(["set", f"@ptr:{rec.lid}/{k}", json.dumps(v, ensure_ascii=False, separators=(",", ":"))])
        if rec.screen and live:
            parents[rec.lid] = rec.rig if rec.rig else (CAM_BACK if rec.bg else CAM_FRONT)
        elif rec.rig:
            parents[rec.lid] = rec.rig
        if rec.aux or ("_ctr" in rec.L and rec.L["_ctr"]["i"] > 0):
            continue
        if "_ctr" in rec.L:
            rows.append((rec.sid, rec.L["_ctr"]["id"], "counter", rec.c0, getattr(rec, "row_c1", rec.c1), rec.segrows, rec.z))
            continue
        rows.append((rec.sid, rec.id, rec.kind, rec.c0, rec.c1, rec.segrows, rec.z))

    # ---- SFX
    tracks = []  # [(bind, [(a,b)])]
    first_audio = True
    for shot in P["shots"]:
        for sx in shot.get("sfx", []):
            path, gain, note = find_sfx(plan, sx["name"])
            if note and not any(note in w for w in plan.warn):
                plan.warn.append(f"{shot['id']}: {note}")
            ln, on, pk = wav_peak(path)
            hit = shot["_t0"] + plan.t(sx["t"])
            off = {"peak": pk, "onset": on, "start": 0}[sx.get("align", "peak")]
            st = max(0.0, hit - off)
            if hit - off < -0.5 / F:
                plan.warn.append(f"{shot['id']}: sfx {sx['name']} needs to start {off - hit:.2f}s before 0; its {sx.get('align', 'peak')} "
                                 f"lands at f{round((st + off) * F)}, not f{round(hit * F)}")
            ln_use = min(ln, plan.t(sx["len"])) if "len" in sx else ln
            iv = (st, st + ln_use)
            for tb in tracks:
                if all(iv[1] <= a or iv[0] >= b for (a, b) in tb[1]):
                    tb[1].append(iv); tname = tb[0]; break
            else:
                if first_audio:
                    tname = "_audio0"; first_audio = False
                else:
                    tname = f"_audio{len(tracks)}"
                    C(["add-track", "audio"], bind=tname)
                tracks.append((tname, [iv]))
            a = asset(path)
            sid = f"sfx{len(rows)}_{sx['name']}"
            C(["add-clip", "@" + a, "@" + tname, f"{st:.6f}"], bind=sid)
            if "len" in sx:
                C(["trim-clip", "@" + sid, "0", f"{ln_use:.9f}"])
            vol = round(sx.get("vol", 1) * gain, 4)
            if vol != 1:
                C(["set", f"@ptr:{sid}/volume", json.dumps(vol)])
            rows.append((shot["id"], "sfx:" + sx["name"], "sfx", st, st + ln_use, [(round(hit * F), round(hit * F), f"hit (peak {pk:.3f}s)")], 0))

    # ---- /camera: the camera itself, with its own keys
    C(["set", "/camera", json.dumps(cam.camera_obj(), separators=(",", ":"))])

    # ---- motion scene (resolved by the runner: null ids need /next_id)
    if screen_null:                  # screen layers hang on nulls that follow the camera; without them there are none
        par = cam.parent
        for name, pose in cam.follow_poses():
            nulls[name] = {"name": {CAM_ROOT: "Follows the camera", CAM_TILT: "Follows the camera · tilt", CAM_DOLLY: "Follows the camera · distance"}[name],
                           "pose": pose, "_parent": par}
            par = name
        nulls.update(screen_null)
    for rk in plan._hud_rigs:        # HUD rigs hang on "Screen overlays" (identity on screen, in front in the depth order)
        if CAM_FRONT in nulls and rk in nulls:
            nulls[rk]["_parent"] = CAM_FRONT
    motion = {"layer_camera": layer_cam}
    rig = {k: plan.lens[k] for k in ("one_node", "wiggle", "frequency", "shutter") if k in plan.lens}
    rig["focal_mm"] = plan.focal * 72      # always written: AstraCut's own default is 72
    motion["rig"] = rig
    cmds.sort(key=lambda d: d["_ph"])  # structure first (few round trips), then properties
    entry = {"motion": motion, "nulls": nulls, "parents": parents, "camera_parent": cam.parent if live else None,
             "effects": effects}
    plan._all_recs = recs
    if plan.structure:
        entry.update(structure_names(plan, recs, effects, rigs))
    if plan.structure_mode == "groups":     # components -> AstraCut groups (compound clips), created last by execute()
        entry["camera"] = cam.camera_obj()
        entry["groups"] = groups.plan_groups(plan, recs, nulls, parents, rigs, effects, entry, entry.get("names"))
    modlib.compile_mods(plan, recs, entry)
    cmds.append(entry)
    return cmds, rows


def structure_names(plan, recs, effects, rigs):
    """structure -> timeline labels (resolved to ids by execute()). names: {bind: "S{n} · {component} · {layer}"} for
    every clip and text (split units "· 글자|단어|줄 i/N", counter parts "· 값"); fx_names: one per /effects block
    ("LOOK · {name}", whip blur "S{n} · whip blur"). Groups (components -> AstraCut groups = compound clips) are
    planned by groups.plan_groups; the legacy flat `group` field is never written."""
    P = plan.p
    sidx = {s["id"]: i for i, s in enumerate(P["shots"])}
    F = plan.F

    def comp_label(rec):
        c = getattr(rec, "component", None)
        if not c:
            return None
        info = plan.rig_info.get(c) or {}
        if info.get("label"):
            return info["label"]
        return c.split("/", 1)[1] if "/" in c else c

    def unit_word(rec):
        """split unit noun by the unit id: <id>.c3 chars -> 글자, <id>.w2 / <id>.2 words -> 단어, <id>.l1 lines -> 줄."""
        tail = str(rec.L["id"]).rsplit(".", 1)[-1][:1]
        return {"c": "글자", "l": "줄"}.get(tail, "단어")

    def src_of(rec):
        L = rec.L
        if "_ctr" in L:
            return "ctr", str(L["_ctr"]["id"])
        if "_word" in L and "." in str(L["id"]):
            return "split", str(L["id"]).rsplit(".", 1)[0]
        return None, None
    units = {}
    for rec in recs:
        k, src = src_of(rec)
        if k:
            units.setdefault((rec.sid, k, src), []).append(rec)
    names = {}
    for rec in recs:
        n = sidx[rec.sid] + 1
        k, src = src_of(rec)
        if k:
            lab = layer_label(dict(rec.L, id=src, label=rec.L.get("label")))
            if k == "split":
                grp = sorted(units[(rec.sid, k, src)], key=lambda r: r.L["_word"])
                lab += f" · {unit_word(rec)} {grp.index(rec) + 1}/{len(grp)}"
            else:
                lab += " · 값"
        else:
            lab = layer_label(rec.L)
        cl = comp_label(rec)
        names[rec.lid] = f"S{n} · {cl} · {lab}" if cl else f"S{n} · {lab}"
    fx_names, seen = [], {}
    for b in effects:
        src = b.get("source") or {}
        nm = src.get("Builtin") or (src.get("Custom") or {}).get("name") or (src.get("Mod") or {}).get("name") or "effect"
        if nm == "whip blur":
            f = int(round(b.get("start", 0) * F))
            sh = max((s for s in P["shots"] if s["_f0"] <= f + 1), key=lambda s: s["_f0"], default=P["shots"][0])
            base = f"S{sidx[sh['id']] + 1} · whip blur"
        elif b.get("pen_clip"):
            base = f"LOOK · {nm} (glass)"
        else:
            base = f"LOOK · {nm}"
        seen[base] = seen.get(base, 0) + 1
        fx_names.append(base if seen[base] == 1 else f"{base} {seen[base]}")
    return {"names": names, "fx_names": fx_names}


def resolve_layer(plan, L, render, asset, blank_asset):
    """One plan layer -> Rec: rest values, channel keys, roles, and the structure/property commands to emit."""
    W, H, F = plan.W, plan.H, plan.F
    shot = L["_shot"]; s0, s1 = shot["_t0"], shot["_t1"]
    lid = f"{shot['id']}.{L['id']}"
    kind = L.get("kind", "png")
    c0 = plan.snap(s0 + plan.t(L.get("from", 0)))
    c1 = plan.snap(s0 + plan.t(L["until"])) if "until" in L else plan.snap(s1 + plan.t(L.get("tail", 0)))
    dur = c1 - c0
    rz = L.get("z", 0.0)
    comp = plan.zscale(rz) if L.get("compensate", True) else 1.0
    screen = L.get("screen")
    uitype = L.get("ui", {}).get("type") if isinstance(L.get("ui"), dict) else None
    if screen is None and uitype == "cursor":
        screen = "track"
    if screen not in (None, False, True, "track"):
        raise ValueError(f"layer {lid}: \"screen\" is true, false or \"track\"")
    hud = L.get("_rig") in getattr(plan, "_hud_levels", ())     # a HUD rig's layers are screen layers on that rig
    if hud:
        if screen is False:
            raise ValueError(f"layer {lid}: rig {L.get('rig')!r} hangs on {CAM_FRONT} (HUD): its layers are screen layers")
        screen = True
    if screen is True and "rig" in L and L["rig"] not in ("none", None) and not hud:
        raise ValueError(f"layer {lid}: a \"screen\" layer cannot also be on rig {L['rig']!r}")
    rigname = L["_rig"] if hud else (None if screen is True else L["_rig"])     # "track" keeps its rig for the world track
    head = []

    def C(words, bind=None):
        head.append((list(words), bind))
    pos = L.get("pos", [0, 0])
    rest = {"position_z": rz, "pitch": L.get("tilt", [0, 0])[0], "yaw": L.get("tilt", [0, 0])[1],
            "rotation": L.get("rot", 0), "opacity": L.get("opacity", 1.0)}
    rpos = plan._rigabs.get(rigname, (0, 0)) if rigname else (0, 0)   # layer pos is screen px; the rig origin is subtracted
    rest["position_x"] = (pos[0] - rpos[0]) / (W / 2) / comp
    rest["position_y"] = (pos[1] - rpos[1]) / (H / 2) / comp
    unit = 1.0
    tipoff = (0.0, 0.0)  # cursor: display px from the PNG centre to the arrow tip (absolute x/y keys target the tip too)
    disp = None
    static = {}
    vfx = {"in": [], "out": [], "hold": []}     # clip/overlay vfx blocks (look features add more after resolve)
    padf = (0.0, 0.0)                           # transparent pad share of the PNG per axis (shadow / glow pad)
    extra = {}                                  # other clip/overlay fields set after the layer exists
    if "_matte" in L:                           # glass frosted copy / rise-blur word: alpha track matte (hidden source)
        extra["track_matte"] = {"source": "@clip:" + L["_matte"], "kind": "alpha"}
    if kind in ("png", "ui"):
        if "ui" in L:
            spec = L["ui"]
            out = os.path.join(plan.assets, re.sub(r"[^\w.-]", "_", lid) + ".png")
            size = L.get("size", 1.0)
            uinfo = None
            if render:
                info = ui.render(spec, out)
                uinfo = info
                tip = info.get("tip")
                disp = [info["display"][0] * size, info["display"][1] * size]
                path, (pw, ph) = info["path"], info["px"]
            else:
                disp, tip0 = ui_size(spec, size)
                tip = [tip0[0] / size, tip0[1] / size] if tip0 else None
                path, (pw, ph) = out, ((disp or [2, 2])[0] * 2, (disp or [2, 2])[1] * 2)
            disp_w = disp[0] if disp else 1.0
            if tip and L.get("tip_at_pos", True):  # cursor: pos is the tip
                tipoff = (tip[0] * size, tip[1] * size)
                rest["position_x"] -= tipoff[0] / (W / 2) / comp
                rest["position_y"] -= tipoff[1] / (H / 2) / comp
        elif "_from" in L:   # glass: matte side file of a ui card / frosted copy of a background (same canvas)
            path, (pw, ph), disp = derived_png(plan, L, render)
            disp_w = disp[0]
            uinfo = None
        elif "src" not in L:
            raise SystemExit(f'{lid}: a layer needs one of "ui": {{"type": ...}}, "src": "file.png", "kind": "text" + "text", or "kind": "shape"'
                             + (' (it has "text": add "kind": "text")' if "text" in L else ""))
        else:
            path = os.path.abspath(os.path.join(os.path.dirname(plan.path), L["src"]))
            from PIL import Image
            if not os.path.exists(path):     # verify: was a bare FileNotFoundError traceback (a final plan before its art)
                raise SystemExit(f"layer {lid}: src not found: {path} (render or copy the art "
                                 f"first; check needs every src PNG for its size)")
            with Image.open(path) as _im:
                pw, ph = _im.size
                if _im.mode in ("RGBA", "LA", "PA") and pw * ph <= 16 << 20:
                    # transparent pad share (crop pad, reveal border, glow): the content rect of the depth-order and
                    # margin checks is the alpha (> 8) bbox, taken symmetric about the PNG centre
                    _bb = _im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
                    if _bb:
                        padf = (min(0.9, max(0.0, 1 - 2 * max(pw / 2 - _bb[0], _bb[2] - pw / 2) / pw)),
                                min(0.9, max(0.0, 1 - 2 * max(ph / 2 - _bb[1], _bb[3] - ph / 2) / ph)))
            if pw * ph * 4 > 64 << 20:
                plan.warn.append(f"{lid}: {L['src']} is {pw}x{ph} = {pw * ph / 1e6:.1f} MP; AstraCut's general renderer refuses images over "
                                 f"64 MiB RGBA (16.7 MP) and the export fails at frame 0. Downscale it")
            disp_w = L.get("w", pw / 2)
            disp = [disp_w, disp_w * ph / pw]
            uinfo = None
        plan._res[lid] = {"path": path, "px": (pw, ph), "disp": disp, "info": uinfo,
                          "pad": uinfo["pad"] * L.get("size", 1.0) if uinfo else None}
        sp_ = L.get("ui") if isinstance(L.get("ui"), dict) else {}
        if disp and disp[0] > 0 and disp[1] > 0 and all(isinstance(sp_.get(k), (int, float)) for k in ("w", "h")):
            sz_ = L.get("size", 1.0)      # shadow / glow pad around the w x h box: margin checks use the box
            padf = (min(0.9, max(0.0, 1 - sp_["w"] * sz_ / disp[0])), min(0.9, max(0.0, 1 - sp_["h"] * sz_ / disp[1])))
        fit = min(W / pw, H / ph)
        unit = disp_w / (fit * pw) / comp
        a = asset(path)
        C(["add-clip", "@" + a, "new", f"{c0:.6f}"], bind=lid)
        C(["trim-clip", "@" + lid, "0", f"{dur:.9f}"])     # 9 decimals: AstraCut floors lengths to frames (+1e-6 f), 6 lost a frame
    elif kind == "shape":
        sh = layerfx.shape_keys(plan, L, L["shape"], c0, s0)     # "draw" -> trim_keys, "paint" -> paint_keys
        C(["add-clip", "@" + blank_asset(), "new", f"{c0:.6f}"], bind=lid)
        C(["trim-clip", "@" + lid, "0", f"{dur:.9f}"])
        C(["set", "@ptr:" + lid + "/shape", json.dumps(sh, separators=(",", ":"))])
        cw, chh = sh.get("width", 640), sh.get("height", 360)
        fit = min(W / cw, H / chh)
        unit = L.get("w", cw) / (fit * cw) / comp
        disp = [L.get("w", cw), L.get("w", cw) * chh / cw]
    elif kind == "text":
        C(["add-text", L["text"], f"{c0:.6f}", f"{dur:.9f}"], bind=lid)
        st = {"background": [0, 0, 0, 0], "font": L.get("font", "Inter"), "font_size": L.get("size", 64) / comp,
              "color": list(ui.rgba(L.get("color", "#ffffff"))), "position_x": max(-1.0, min(1.0, rest["position_x"])), "position_y": max(-1.0, min(1.0, rest["position_y"]))}
        if L.get("bold"):
            st["bold"] = True
        if "spacing" in L:
            st["letter_spacing"] = L["spacing"]
        if rz:
            st["position_z"] = rz
        if any(rest[k] for k in ("pitch", "yaw", "rotation")):
            st.update({k: rest[k] for k in ("pitch", "yaw", "rotation") if rest[k]})
        st.update(L.get("set", {}))
        for k, v in st.items():
            C(["set", f"@ptr:{lid}/{k}", json.dumps(v, ensure_ascii=False)])
        if isinstance(L.get("anim"), dict) and L["anim"]:
            an = {ph: anim_entry(plan, lid, ph, v, (s0, c0, dur)) for ph, v in L["anim"].items()}
            an = {ph: e for ph, e in an.items() if e}      # a mod phase that failed its check is left out
            C(["set", f"@ptr:{lid}/animations", json.dumps(an, ensure_ascii=False)])
            for ph, v in L["anim"].items():     # "blur": true -> Default Mod blur over the phase (text vfx Blur is a no-op)
                if isinstance(v, dict) and v.get("blur") and ph in ("in", "out"):
                    vfx[ph].append((VFX_ORDER["blur"], len(vfx[ph]), legacy_blur(plan.t(v.get("dur", 0.5)))))
        elif isinstance(L.get("anim"), str):
            raise ValueError(f"layer {lid}: a string \"anim\" must be \"rise-blur\"")
        if L.get("_rise", {}).get("blur"):
            vfx["in"].append((VFX_ORDER["blur"], len(vfx["in"]), legacy_blur(plan.t(L["_rise"]["dur"]))))
        for ph_, blk_ in layerfx.text_blur_block(plan, L, dur):     # split units ("blur" [px, 0]) / rolling counter digits
            vfx[ph_].append((VFX_ORDER["blur"], len(vfx[ph_]), blk_))
        disp = [text_adv(L, L["text"]), L.get("size", 64)]
        fs_a = st.get("font_size", L.get("size", 64) / comp)      # AstraCut wraps a line at 0.9 W - 2 ceil(0.3 font_size)
        lim = 0.9 * W - 2 * math.ceil(0.3 * fs_a)                 # (media.rs flat_caption_laid); origin left/right breaks too
        for line in L["text"].split("\n"):
            wa = text_adv(L, line) / comp
            if wa > lim:
                plan.warn.append(f"{lid}: text line {line[:24]!r} is {wa:.0f}px wide in AstraCut units > {lim:.0f}px: AstraCut wraps it "
                                 f"onto a second line (limit 0.9*W - 0.6*font_size). Shorten it, lower the size, or split it into words / lines")
    else:
        raise ValueError(f"layer {lid}: unknown kind {kind!r}")

    if kind != "text":
        static = {"scale": unit * L.get("scale", 1.0), "position_x": rest["position_x"], "position_y": rest["position_y"]}
        for k in ("position_z", "pitch", "yaw", "rotation"):
            if rest[k]:
                static[k] = rest[k]
        if rest["opacity"] != 1:
            static["opacity"] = rest["opacity"]
        if "anchor" in L:
            static["anchor_x"], static["anchor_y"] = L["anchor"]
        if "blend" in L:
            static["blend"] = L["blend"]
        static.update(L.get("set", {}))
    rest["scale"] = (unit * L.get("scale", 1.0)) if kind != "text" else L.get("scale", 1.0)
    rest["stretch_x"] = rest["stretch_y"] = 1.0

    # ---- channel segments
    segs = []   # (t_abs_start, dur, {ch: from}, {ch: to}, curve)

    def user_to_ch(delta, base, absolute=False):
        """plan deltas -> channel values relative to `base` (dict of channel values)."""
        out = {}
        for k, v in delta.items():
            if k.startswith("_"):
                continue
            if k == "dx":
                out["position_x"] = base["position_x"] + v / (W / 2) / comp
            elif k == "dy":
                out["position_y"] = base["position_y"] + v / (H / 2) / comp
            elif k == "x":
                out["position_x"] = (v - rpos[0] - tipoff[0]) / (W / 2) / comp
            elif k == "y":
                out["position_y"] = (v - rpos[1] - tipoff[1]) / (H / 2) / comp
            elif k == "scale":
                out["scale"] = rest["scale"] * v
            elif k == "z":
                out["position_z"] = v if absolute else base["position_z"] + v
            elif k == "rx":
                out["pitch"] = v if absolute else base["pitch"] + v
            elif k == "ry":
                out["yaw"] = v if absolute else base["yaw"] + v
            elif k == "rot":
                out["rotation"] = v if absolute else base["rotation"] + v
            elif k == "opacity":
                out["opacity"] = v
            elif k in ("sx", "sy"):            # stretch multipliers of rest 1 (stretch_x / stretch_y, about the centre)
                out["stretch_x" if k == "sx" else "stretch_y"] = v
            else:
                raise ValueError(f"layer {lid}: unknown move key {k!r}")
        return out

    if plan.v4:
        fxs = layerfx.fx_segs(plan, L, s0, user_to_ch, rest) + layerfx.grow_segs(plan, L, rest, comp, disp, s0)
        vb = V4Builder(plan, L, lid, kind, s0, c0, c1, rest, comp, disp, user_to_ch, rpos, fxs)
        chk = vb.build()
        segs, macros, mech = vb.segs, vb.macros, vb.mech
    else:
        macros, mech = [], bool(L.get("mech"))
        if "in" in L:
            spec = L["in"]; pre = IN[spec.get("p", "rise")]
            amt = spec.get("amount", 1.0)
            pre2 = {k: (v * amt if k in ("dx", "dy") else v) for k, v in pre.items()}
            if "scale" in pre and amt != 1.0:
                pre2["scale"] = 1 + (pre["scale"] - 1) * amt
            pre2.update(spec.get("from", {}))
            t = s0 + plan.t(spec.get("t", 0)); d = plan.t(spec.get("dur", "30f"))
            ease = plan.ease(spec.get("ease", pre.get("_ease", "out")))
            frm = user_to_ch(pre2, rest)
            to = {k: rest[k] for k in frm}
            fade = plan.t(spec.get("fade", d * 0.6))
            if "opacity" in frm:
                op = frm.pop("opacity"); to.pop("opacity")
                segs.append((t, fade, {"opacity": op}, {"opacity": rest["opacity"]}, ease, "in-fade"))
            if frm:
                segs.append((t, d, frm, to, ease, "in"))
        for k in L.get("keys", []):
            t = s0 + plan.t(k["t"]); d = plan.t(k.get("dur", "24f"))
            segs.append((t, d, None, k.get("to", {}), plan.ease(k.get("ease", "inout")), "key-abs" if k.get("abs") else "key"))
        if "out" in L:
            spec = L["out"]; pre = OUT[spec.get("p", "fade")]
            d = plan.t(spec.get("dur", "14f"))
            t = s0 + plan.t(spec["t"]) if "t" in spec else c1 - d
            ease = plan.ease(spec.get("ease", "in"))
            to = user_to_ch({**pre, **spec.get("to", {})}, rest)
            if "opacity" in to:
                op = to.pop("opacity"); fd = plan.t(spec.get("fade", d * 0.7))
                segs.append((t + d - fd, fd, None, {"opacity": op}, plan.ease("linear"), "out-fade"))
            if to:
                segs.append((t, d, None, to, ease, "out"))
        segs += layerfx.fx_segs(plan, L, s0, user_to_ch, rest)            # internal segs of split units / carets / counters
        segs += layerfx.grow_segs(plan, L, rest, comp, disp, s0)           # "grow": stretch + position on the same keys

        # per channel key lists: ch -> [(t, value, curve_after)]
        segs.sort(key=lambda s: s[0])
        chk = {}
        cur = dict(rest)
        for (t, d, frm, to, ease, tag) in segs:
            if tag in ("key", "key-abs"):
                # dx/dy/z/rx/ry/rot relative to the value before this key ("abs": true -> z/rx/ry/rot absolute);
                # x/y are absolute screen px by construction; scale is a multiplier of the resting scale
                to = user_to_ch(to, cur, absolute=(tag == "key-abs"))
            for ch, v_to in to.items():
                v_from = frm[ch] if frm and ch in frm else cur.get(ch, rest.get(ch))
                lst = chk.setdefault(ch, [])
                ts, te = plan.snap(t), plan.snap(t + d)
                if te <= ts:
                    te = ts + 1 / F
                lst.append([ts, v_from, ease])
                lst.append([te, v_to, None])
                cur[ch] = v_to

        # clean: merge duplicate times per channel (later wins), keep curve of the segment that starts there
        for ch, lst in chk.items():
            lst.sort(key=lambda x: x[0])
            merged = []
            for item in lst:
                if merged and abs(merged[-1][0] - item[0]) < 1e-6:
                    if item[2] is not None or merged[-1][2] is None:
                        merged[-1] = [item[0], merged[-1][1] if item[2] is not None else item[1], item[2] if item[2] is not None else merged[-1][2]]
                    continue
                merged.append(item)
            chk[ch] = merged

        # resolve curve conflicts: channels starting a segment at the same time must share one curve
        def times_map():
            tm = {}
            for ch, lst in chk.items():
                for i, (t, v, cv) in enumerate(lst):
                    tm.setdefault(round(t * F), []).append((ch, i, cv))
            return tm
        for _ in range(8):
            changed = False
            for fr_, items in sorted(times_map().items()):
                curves = {json.dumps(cv) for (ch, i, cv) in items if cv is not None and i < len(chk[ch]) - 1}
                if len(curves) > 1:
                    keep = json.loads(sorted(curves)[0])
                    for (ch, i, cv) in items:
                        if cv is not None and cv != keep and i < len(chk[ch]) - 1:
                            nt = chk[ch][i][0] + 1 / F
                            if nt < chk[ch][i + 1][0] - 1e-6:
                                chk[ch][i][0] = plan.snap(nt)
                                plan.warn.append(f"{lid}: {ch} segment at f{fr_} moved +1f (curve conflict)")
                                changed = True
                    break
            if not changed:
                break

    if kind == "text":
        base_vals = {"scale": 1.0, "rotation": rest["rotation"], "position_x": rest["position_x"], "position_y": rest["position_y"],
                     "opacity": 1.0, "position_z": rest["position_z"], "pitch": rest["pitch"], "yaw": rest["yaw"]}
    else:
        base_vals = {k: rest[k] for k in ("scale", "rotation", "position_x", "position_y", "opacity", "position_z", "pitch", "yaw")}
    sc = L.get("scale", 1.0)          # world size at rest includes the layer's own "scale"
    wsize = [disp[0] * sc / comp, disp[1] * sc / comp] if disp else None
    cap = None
    if L.get("read") and kind == "text":
        cap = text_cap(L) * L.get("size", 64) / comp        # world px at rest (screen = x zscale at rest)
    elif L.get("read") and L.get("cap"):
        cap = float(L["cap"]) / comp
    bg = bool(L.get("bg")) or uitype == "bg"
    rk = getattr(plan, "_rig_base", {}).get(rigname, rigname)
    comp_key = rk if rk and rk not in getattr(plan, "_shot_roots", set()) else None
    flat = False     # ui bg without grid / wordmark / rays: no texture for the measurement (motion_budget skips it)
    if uitype == "bg":
        bspec = dict(ui.BG_PRESETS.get(L["ui"].get("preset"), {}), **L["ui"])
        flat = not any(bspec.get(k) for k in ("grid", "wordmark", "rays"))
    return Rec(L=L, lid=lid, sid=shot["id"], id=L["id"], kind=kind, c0=c0, c1=c1, dur=dur, z=rz, comp=comp,
               rest=rest, base_vals=base_vals, chk=chk, static=static, head=head, rig=rigname, screen=screen,
               bg=bg, flat=flat, glow=uitype == "glow", read=bool(L.get("read")), endcard=bool(L.get("endcard")), cap=cap,
               wsize=wsize, hot=((tipoff[0] / comp, tipoff[1] / comp) if (tipoff[0] or tipoff[1]) else None),
               tipoff=tipoff, padf=padf, scale_mul=1.0, auto_scale=("scale" not in L), vfx=vfx, extra=extra, aux=bool(L.get("_aux")), dof=0.0,
               segs=segs, segrows=sorted(((round(s[0] * F), round((s[0] + s[1]) * F), s[5]) for s in segs)),
               piece=L.get("piece"),     # assemble part metadata (group, kind, lane, life, src) for the split proxy
               component=comp_key, label=layer_label(L), mech=mech, macros=macros)


# ---------------------------------------------------------------- motion v4: layer channel builder (plan-format section 4)
PIVOTS = {"center": (0.5, 0.5), "bottom": (0.5, 1.0), "top": (0.5, 0.0), "left": (0.0, 0.5), "right": (1.0, 0.5)}


def pivot_of(v, where=""):
    """"pivot": center | bottom | top | left | right | [fx, fy] (fractions of the displayed box) -> (fx, fy) or None."""
    if v is None:
        return None
    if isinstance(v, str):
        if v not in PIVOTS:
            raise ValueError(f"{where}: pivot is center, bottom, top, left, right or [fx, fy]")
        return PIVOTS[v]
    return (float(v[0]), float(v[1]))


def spring_spec(v, cls, v5=False):
    """spring field -> (over, zeta, h or None, over_px or None); "auto" / true = the class default (CLASS_SPRING)."""
    tab = CLASS_SPRING5 if v5 else CLASS_SPRING
    o, z = tab.get(cls, tab["chip"])
    if v in ("auto", True, None):
        return o, z, None, None
    d = dict(v)
    if d.get("over") == "auto" or ("over" not in d and "over_px" not in d):
        d["over"] = o
    return float(d.get("over", 0.0) or 0.0), float(d.get("zeta", z)), d.get("h", "auto"), d.get("over_px")


def spring_count(over, zeta, s_ref, thr):
    """Number of spring extrema (<= 4) whose amplitude over * r^n * s_ref stays >= thr; the next key is the rest."""
    r, n = decay_r(zeta), 0
    while n < 4 and over * r ** n * s_ref >= thr:
        n += 1
    return n


def spring_values(v_from, v_to, over, zeta, s_ref, thr):
    """Spring key values after v_from: the extrema v_to +- over * r^n * s_ref (alternating, first along the travel)
    and the rest v_to. Used for layer channels and rig poses alike."""
    S = v_to - v_from
    sg = 1.0 if S >= 0 else -1.0
    r = decay_r(zeta)
    n = spring_count(over, zeta, s_ref, thr)
    return [v_to + (sg if j % 2 == 0 else -sg) * over * s_ref * r ** j for j in range(n)] + [v_to]


class V4Move:
    """One authored or generated motion of a layer (absolute times, channel values)."""

    def __init__(self, kind, t, d, frm=None, to=None, curve=None, given=False, tag=None, **kw):
        self.kind, self.t, self.d, self.frm, self.to, self.curve, self.given = kind, t, d, frm, to or {}, curve, given
        self.tag = tag or kind
        self.spring = kw.get("spring")      # spring field / (over, zeta, h, over_px) or None
        self.antic = kw.get("antic")
        self.arc = kw.get("arc")            # None = default (0.12 on >= 120 px), 0 = off, number or {arc, side}
        self.squash = kw.get("squash")
        self.eps = kw.get("eps", 0.0)
        self.spec = kw.get("spec", {})
        self.order = kw.get("order", 0)


class V4Builder:
    """motion v4 keys of one layer (plan-format 4.1-4.5): auto durations, linear fades on a sub-frame curve slot,
    overlap from the sampled value (exact curve split), macros (spring, antic, arc, squash, press, spin), rig follow
    keys, pivot compensation and the sub-frame curve-conflict resolver.
    build() -> chk {ch: [[t_abs, value, curve_after], ...]}; also .segs (legacy (t, d, frm, to, curve, tag) rows for the
    reports), .macros ([{kind, t, dur, params}], times absolute s) and .mech."""

    def __init__(self, plan, L, lid, kind, s0, c0, c1, rest, comp, disp, user_to_ch, rpos, extra):
        self.plan, self.L, self.lid, self.kind = plan, L, lid, kind
        self.s0, self.c0, self.c1, self.rest, self.comp, self.disp = s0, c0, c1, rest, comp, disp
        self.user_to_ch, self.rpos, self.extra = user_to_ch, rpos, extra
        self.W, self.H, self.F = plan.W, plan.H, plan.F
        self.k60 = plan.F / 60.0
        self.chk, self.segs, self.macros, self.mech = {}, [], [], bool(L.get("mech"))
        sc = L.get("scale", 1.0)
        self.w = (disp[0] if disp else 0.0) * sc            # display px (canvas)
        self.h = (disp[1] if disp else 0.0) * sc
        self.w19 = self.w * 1920.0 / self.W                  # screen px at 1920
        pk = (L.get("piece") or {}).get("kind") if isinstance(L.get("piece"), dict) else None
        self.cls = L.get("class") or (pk if pk in CLASS_SPRING else None) or \
            ("text" if kind == "text" else ("chip" if self.w19 < 240 else "card" if self.w19 <= PANEL_W else "panel"))
        self.ghost = None if L.get("blur_motion") else (GHOST_TEXT_PX if kind == "text" else GHOST_PX)
        self.pivot = pivot_of(L.get("pivot"), lid)
        self.stretch_pivot = None
        self.cur = dict(rest)
        self.quiet = "_ctr" in L        # counter parts: their keys are re-baked from the template (bake_counter)

    # ---- units
    def px(self, ch):
        """display px per channel unit (position channels)."""
        return {"position_x": self.W / 2 * self.comp, "position_y": self.H / 2 * self.comp}.get(ch)

    def f(self, n):
        return n * self.k60 / self.F     # n frames at 60 fps -> s at the plan fps

    def snap(self, t):
        return self.plan.snap(t)

    def default(self, ch):
        return self.rest.get(ch, 1.0 if ch.startswith("stretch") else 0.0)

    def d_eff(self, frm, to):
        """effective travel, screen px at 1920: |dpos| + 0.5 w |dscale| + 0.5 w |dsx| + 0.5 h |dsy| (z as its apparent
        scale, rotation as the half-size arc)."""
        k = 1920.0 / self.W
        dx = (to["position_x"] - frm.get("position_x", to["position_x"])) * self.px("position_x") if "position_x" in to else 0.0
        dy = (to["position_y"] - frm.get("position_y", to["position_y"])) * self.px("position_y") if "position_y" in to else 0.0
        d = math.hypot(dx, dy) * k
        rs = self.rest.get("scale", 1.0) or 1.0
        if "scale" in to:
            d += 0.5 * self.w * k * abs(to["scale"] - frm.get("scale", rs)) / rs
        if "stretch_x" in to:
            d += 0.5 * self.w * k * abs(to["stretch_x"] - frm.get("stretch_x", 1.0))
        if "stretch_y" in to:
            d += 0.5 * self.h * k * abs(to["stretch_y"] - frm.get("stretch_y", 1.0))
        if "position_z" in to:
            za, zb = frm.get("position_z", 0.0), to["position_z"]
            d += 0.5 * self.w * k * abs(self.plan.zscale(zb) / self.plan.zscale(za) - 1)
        if "rotation" in to:
            d += 0.5 * max(self.w, self.h) * k * abs(math.radians(to["rotation"] - frm.get("rotation", 0.0)))
        return d

    def auto(self, frm, to, curve, minf=0, phase="key"):
        if self.plan.v5:
            n = band_frames(self.plan, "exit" if phase == "out" else self.band(), self.d_eff(frm, to), curve, self.ghost, minf, self.lid)
        else:
            n = auto_frames(self.plan, self.d_eff(frm, to), self.w19, curve, self.ghost, minf, self.lid)
        return n / self.F

    def band(self):
        """motion_version 5 role band: rows of a "stagger" -> wave; message, cards, panels, big type -> hero; the rest small."""
        L = self.L
        if any(L["id"] in (st.get("ids") or []) for st in L["_shot"].get("stagger") or []):
            return "wave"
        if L.get("role") == "message" or self.cls in ("card", "panel", "image"):
            return "hero"
        if self.kind == "text":
            return "hero" if L.get("size", 64) * 1920.0 / self.W >= 72 else "small"
        return "small"

    # ---- channel lists
    def sample(self, ch, t):
        lst = self.chk.get(ch)
        if not lst:
            return self.cur.get(ch, self.default(ch))
        return chan_at(lst, t, self.default(ch))

    def last_t(self, ch):
        lst = self.chk.get(ch)
        return lst[-1][0] if lst else -1e9

    def put(self, ch, keys):
        """Append keys [(t, v, curve_after)] to a channel (cut_at first when the start is inside its last segment)."""
        lst = self.chk.setdefault(ch, [])
        for (t, v, c) in keys:
            if lst and abs(lst[-1][0] - t) < 1e-9:
                lst[-1] = [lst[-1][0], v, c]
            elif lst and t < lst[-1][0]:
                raise ValueError(f"{self.lid}: {ch} key at {t:.4f}s before {lst[-1][0]:.4f}s (internal)")
            else:
                lst.append([t, v, c])

    def cut_at(self, ch, t):
        """Overlap without jumps: truncate the channel at t (exact left split of the running segment's curve) and
        return the sampled value there."""
        lst = self.chk.get(ch)
        if not lst:
            return self.cur.get(ch, self.default(ch))
        if t >= lst[-1][0] - 1e-9:
            return lst[-1][1]
        if t <= lst[0][0] + 1e-9:
            v = lst[0][1]
            del lst[:]
            lst.append([t, v, None])
            return v
        i = max(j for j in range(len(lst)) if lst[j][0] <= t + 1e-9)
        a, b = lst[i], lst[i + 1]
        v = chan_at(lst, t, self.default(ch))
        if t - a[0] < 1e-9:
            del lst[i + 1:]
            a[2] = None
            return a[1]
        u = (t - a[0]) / (b[0] - a[0])
        left = split_curve(a[2], u)[0] if a[2] is not None else None
        del lst[i + 1:]
        if left is False:          # no exact CSS curve for the part: per-frame keys
            lst[i:] = [list(k) for k in bake_part(a[0], a[1], b[0], b[1], a[2], a[0], t, self.F)]
            lst[-1][1] = v
            return v
        a[2] = left
        lst.append([t, v, None])
        return v

    def window_busy(self, ch, a, b):
        """True when the channel changes inside (a, b): a key inside, or a non-constant segment spanning it."""
        lst = self.chk.get(ch) or []
        if any(a + 1e-9 < k[0] < b - 1e-9 for k in lst):
            return True
        for p, q in zip(lst, lst[1:]):
            if p[0] <= a + 1e-9 and q[0] >= b - 1e-9 and abs(p[1] - q[1]) > 1e-12:
                return True
        return False

    def insert(self, ch, keys):
        """Insert keys into a free window of a channel (follow keys)."""
        lst = self.chk.setdefault(ch, [])
        for (t, v, c) in keys:
            j = next((i for i, k in enumerate(lst) if abs(k[0] - t) < 1e-9), None)
            if j is not None:
                lst[j] = [lst[j][0], v, c]
            else:
                lst.append([t, v, c])
        lst.sort(key=lambda k: k[0])

    def macro(self, kind, t, dur, **params):
        self.macros.append({"kind": kind, "t": round(t, 6), "dur": round(dur, 6), "params": params})

    # ---- authored moves -> V4Move list
    def moves(self):
        plan, L, rest, s0 = self.plan, self.L, self.rest, self.s0
        mv = []
        if "in" in L:
            spec = L["in"]
            p = spec.get("p", "rise")
            pre = dict(IN[p], **IN_V5.get(p, {})) if plan.v5 else IN[p]
            amt = spec.get("amount", 1.0)
            pre2 = {k: (v * amt if k in ("dx", "dy") else v) for k, v in pre.items() if not k.startswith("_")}
            if "scale" in pre and amt != 1.0:
                pre2["scale"] = 1 + (pre["scale"] - 1) * amt
            pre2.update(spec.get("from", {}))
            t = s0 + plan.t(spec.get("t", 0))
            frm = self.user_to_ch(pre2, rest)
            to = {k: rest[k] for k in frm}
            op = frm.pop("opacity", None)
            to.pop("opacity", None)
            for k in [k for k in frm if abs(frm[k] - to[k]) < 1e-12]:
                frm.pop(k)
                to.pop(k)
            en = spec.get("ease") or ("enter-long" if plan.v5 and self.band() == "hero" else "enter" if plan.v5 else
                                      IN_EASE_V4.get(p, "enter"))
            spring = spec.get("spring")
            if en == "spring":
                en = "enter"
                spring = spring if spring is not None else "auto"
            curve = plan.ease(en)
            sp = None
            if spring not in (None, False, 0) and frm:
                sp = spring_spec(spring, self.cls, plan.v5)
                if sp[0] <= 0 and not sp[3]:
                    sp = None
            if "antic" in spec:
                plan.info.append(f"{self.lid}: antic on \"in\" ignored (the element is not visible yet)")
            lc = spring_leg(sp[1]) if sp else curve
            if sp and sp[2] not in (None, "auto"):
                d = plan.t(sp[2])
            elif spec.get("dur", "auto") != "auto":
                d = plan.t(spec["dur"])
            else:
                d = self.auto(frm, to, lc) if frm else (plan.t(spec["fade"]) if "fade" in spec else self.f(10))
            if frm:
                mv.append(V4Move("in", t, d, frm, to, curve, "ease" in spec, spring=sp, arc=spec.get("arc"),
                                 squash=spec.get("squash"), spec=spec, order=0))
            if op is not None:
                if "fade" in spec:
                    fd = plan.t(spec["fade"])
                elif frm:
                    f_lo, f_hi = FADE_V5 if plan.v5 else (4, 10)
                    fd = min(max(round(0.5 * d * self.F), round(f_lo * self.k60)), round(f_hi * self.k60)) / self.F
                    fd = min(fd, d)
                else:
                    fd = d
                eps = CURVE_EPS if (frm and plan.sub_slots) else 0.0
                mv.append(V4Move("in-fade", t, fd, {"opacity": op}, {"opacity": rest["opacity"]}, None, True, eps=eps, order=1))
        for i, k in enumerate(L.get("keys", [])):
            t = s0 + plan.t(k.get("t", 0))
            if "press" in k:
                ps = dict(k["press"] if isinstance(k["press"], dict) else {})
                mv.append(V4Move("press", t, 0, spec=ps, order=2 + i))
                continue
            if "spin" in k:
                ps = dict(k["spin"] if isinstance(k["spin"], dict) else {})
                ps.setdefault("dur", k.get("dur"))
                mv.append(V4Move("spin", t, 0, spec=ps, order=2 + i))
                continue
            kind = "key-abs" if k.get("abs") else "key"
            mv.append(V4Move(kind, t, k.get("dur", "auto"), None, k.get("to", {}), plan.ease(k.get("ease", "move")),
                             "ease" in k, spring=k.get("spring"), antic=k.get("antic"), arc=k.get("arc"),
                             squash=k.get("squash"), spec=k, order=2 + i))
        for key in ("press", "spin"):
            v = L.get(key)
            for j, ps in enumerate(v if isinstance(v, list) else ([v] if isinstance(v, dict) else [])):
                mv.append(V4Move(key, s0 + plan.t(ps.get("t", 0)), 0, spec=ps, order=500 + j))
        if "out" in L:
            spec = L["out"]
            pre = OUT[spec.get("p", "fade")]
            to = self.user_to_ch({**pre, **spec.get("to", {})}, rest)
            op = to.pop("opacity", None)
            for k in [k for k in to if abs(to[k] - rest[k]) < 1e-12]:
                to.pop(k)
            curve = plan.ease(spec.get("ease", "leave"))
            if spec.get("dur", "auto") != "auto":
                d = plan.t(spec["dur"])
            elif to:
                d = self.auto({k: rest[k] for k in to}, to, curve, minf=round(10 * self.k60), phase="out")
            else:
                d = plan.t(spec["fade"]) if "fade" in spec else self.f(14)
            t = s0 + plan.t(spec["t"]) if "t" in spec else self.c1 - d
            if to:
                mv.append(V4Move("out", t, d, None, to, curve, "ease" in spec, antic=spec.get("antic"), spec=spec,
                                 arc=spec.get("arc", 0), squash=spec.get("squash"), order=900))
            if op is not None:
                fd = min(plan.t(spec.get("fade", d * 0.7)), d) if to else d
                mv.append(V4Move("out-fade", t + d - fd, fd, None, {"opacity": op}, None, True, order=901))
        return mv

    # ---- one move
    def run(self, M):
        plan, F = self.plan, self.F
        if M.kind == "press":
            return self.run_press(M)
        if M.kind == "spin":
            return self.run_spin(M)
        t0 = self.snap(M.t)
        ts = t0 + M.eps
        if isinstance(M.d, str) or M.d is None:
            M.d = None if M.d in (None, "auto") else plan.t(M.d)
        if M.kind in ("key", "key-abs"):
            to = self.user_to_ch(M.to, self.cur, absolute=(M.kind == "key-abs"))
        else:
            to = dict(M.to)
        frm = {ch: (M.frm[ch] if M.frm and ch in M.frm else self.sample(ch, ts)) for ch in to}
        op = None
        if M.kind in ("key", "key-abs") and "opacity" in to and len(to) > 1:
            op = (frm.pop("opacity"), to.pop("opacity"))          # opacity stays linear on its own slot
        moving = [ch for ch in to if abs(to[ch] - frm[ch]) > 1e-12]
        for ch in to:
            self.cur[ch] = to[ch]
        sp = M.spring if isinstance(M.spring, tuple) else None
        if M.spring not in (None, False, 0) and sp is None:
            sp = spring_spec(M.spring, self.cls, plan.v5)
            if sp[0] <= 0 and not sp[3]:
                sp = None
        curve = M.curve
        if M.antic and moving and M.kind in ("key", "key-abs", "out") and not M.given:
            curve = EASE["release"]
        lc = spring_leg(sp[1]) if sp else curve
        if M.d is None:
            M.d = self.auto(frm, to, lc, phase=M.kind) if moving else self.f(12)
        if sp and sp[2] not in (None, "auto"):
            M.d = plan.t(sp[2])
        te = self.snap(M.t + M.d)
        if te <= t0 + 1e-9:
            te = t0 + 1.0 / F
        if not moving:
            if op:
                self.fade_key(ts, te, op)
            elif to and M.kind == "in-fade" or M.kind == "out-fade" or M.kind == "fx":
                for ch in to:     # a constant segment still holds its keys (e.g. an fx hold)
                    self.cut_at(ch, ts)
                    self.put(ch, [(ts, frm[ch], None), (te, to[ch], None)])
            return
        if M.antic and M.kind in ("key", "key-abs", "out"):
            frm = self.antic(M, ts, frm, to, moving)
        keys = {}
        h = te - ts
        if sp:
            over, zeta, _, over_px = sp
            leg = spring_leg(zeta)

            def mag(c):
                if c in ("position_x", "position_y"):
                    return abs(to[c] - frm[c]) * self.px(c)
                if c == "scale":
                    return abs(to[c] - frm[c]) / (self.rest.get("scale", 1.0) or 1.0) * 0.5 * self.w
                return abs(to[c] - frm[c])
            main = max(moving, key=mag)
            S_main = abs(to[main] - frm[main])
            # over_px: the position overshoot in px along the travel (each position channel gets over_px * |d_ch| /
            # chord, in its own units); every other channel keeps `over` (spring_spec: the explicit over, else 0)
            pos_ch = [c for c in moving if c in ("position_x", "position_y")]
            chord = math.hypot(*[(to[c] - frm[c]) * self.px(c) for c in pos_ch]) if pos_ch else 0.0
            use_px = bool(over_px) and chord > 1e-9
            amp_of = {}
            for ch in moving:
                S = to[ch] - frm[ch]
                if ch in pos_ch and use_px:
                    amp_of[ch] = float(over_px) * abs(S) / chord       # chord in px, S in channel units
                elif ch == "scale":
                    amp_of[ch] = self.rest.get("scale", 1.0) * over
                else:
                    amp_of[ch] = abs(S) * over
            if main == "scale":
                rs = self.rest.get("scale", 1.0)
                s_ref, thr = rs, max(0.004 * rs, 0.5 * rs / max(self.w, 1.0))     # 0.5 px of the width
                n = spring_count(over, zeta, s_ref, thr)
            elif main in pos_ch:
                thr = max(0.5 / self.px(main), 0.004 * S_main)
                n = spring_count(1.0, zeta, amp_of[main], thr) if use_px else spring_count(over, zeta, S_main, thr)
            else:
                n = spring_count(over, zeta, S_main, 0.004 * S_main)
            if use_px and main not in pos_ch:      # the px overshoot still rings when another channel leads
                pm = max(pos_ch, key=lambda c: amp_of[c] * self.px(c))
                n = max(n, spring_count(1.0, zeta, amp_of[pm], 0.5 / self.px(pm)))
            r = decay_r(zeta)
            for ch in moving:
                S = to[ch] - frm[ch]
                sg = 1.0 if S >= 0 else -1.0
                amp = amp_of[ch]
                vals = [to[ch] + (sg if j % 2 == 0 else -sg) * amp * r ** j for j in range(n)] + [to[ch]]
                ks = [(ts, frm[ch], leg)]
                for j, v in enumerate(vals):
                    ks.append((ts + (j + 1) * h, v, leg if j < len(vals) - 1 else None))
                keys[ch] = ks
            self.macro("spring", ts, h * (n + 1), over=round(over, 4), zeta=zeta, h=round(h * F, 3), legs=n + 1,
                       over_px=over_px, ch=main)
            arrive = ts + h
            leg_end = {ch: keys[ch][1][1] for ch in moving}
            lcur = leg
        else:
            for ch in moving:
                keys[ch] = [(ts, frm[ch], curve), (te, to[ch], None)]
            arrive, leg_end, lcur = te, {ch: to[ch] for ch in moving}, curve
        if M.kind in ("in", "key", "key-abs") or M.arc not in (None, 0, False):
            self.arc(M, ts, arrive, frm, leg_end, keys, lcur, moving)
        for ch, ks in keys.items():
            self.cut_at(ch, ks[0][0])
            self.put(ch, ks)
        if op:
            self.fade_key(ts, te, op)
        if M.squash:
            self.squash(M, ts, arrive, h, frm, leg_end, moving, lcur)
        end = max(ks[-1][0] for ks in keys.values())
        self.segs.append((ts, end - ts, M.frm, M.to, curve, M.tag))

    def fade_key(self, ts, te, op):
        a = ts + (CURVE_EPS if self.plan.sub_slots else 0.0)
        v0 = self.cut_at("opacity", a) if self.chk.get("opacity") else op[0]
        self.put("opacity", [(a, v0, None), (te, op[1], None)])
        self.cur["opacity"] = op[1]

    def antic(self, M, ts, frm, to, moving):
        plan, F = self.plan, self.F
        a = M.antic
        am0 = ANTIC_V5 if plan.v5 else 0.15
        spec = a if isinstance(a, dict) else {"amount": a if isinstance(a, (int, float)) and not isinstance(a, bool) else am0}
        amount = float(spec.get("amount", am0))
        dpx = math.hypot(*[((to[c] - frm[c]) * self.px(c) * 1920 / self.W) if c in moving else 0.0
                           for c in ("position_x", "position_y")])
        if dpx > 0:
            ae = min(max(amount * dpx, 4.0), 0.2 * dpx) / dpx
        elif "scale" in moving:
            ds = abs(to["scale"] - frm["scale"]) / (self.rest.get("scale", 1.0) or 1.0)
            ae = min(max(amount * ds, 0.03), 0.2 * ds) / ds if ds > 0 else 0.0
        else:
            ae = min(amount, 0.2)
        if spec.get("dur", "auto") != "auto":
            da = plan.t(spec["dur"])
        else:
            da = self.f(8 if (self.w19 > 700 or self.L.get("hero")) else 6 if self.w19 >= 240 else 4)
        da = round(da * F) / F
        last = max([self.last_t(c) for c in moving] + [self.c0])
        if ts - da < last - 1e-9:
            room = round((ts - last) * F) / F
            if room >= self.f(3) - 1e-9:
                plan.info.append(f"{self.lid}: antic shortened to {room * F:.0f} f (the previous segment ends at f{last * F:.0f})")
                da = room
            else:
                plan.info.append(f"{self.lid}: antic at f{ts * F:.0f} skipped (no room after the previous segment)")
                return frm
        out = dict(frm)
        for c in moving:
            out[c] = frm[c] - ae * (to[c] - frm[c])
            self.cut_at(c, ts - da)
            self.put(c, [(ts - da, frm[c], EASE["wind"]), (ts, out[c], None)])
        self.macro("antic", ts - da, da, amount=round(ae, 4))
        self.segs.append((ts - da, da, None, None, EASE["wind"], "antic"))
        return out

    def arc(self, M, ts, te, frm, end, keys, lc, moving):
        """Arc on position moves >= 120 px (screen px at 1920): one axis -> perpendicular bump keys 0 -> bump -> 0 (wind
        legs, apex at the leg curve's t50); diagonal -> a mid key on both channels (exact split halves of the curve)."""
        spec = M.arc
        if spec == 0 or spec is False or (spec is None and self.plan.v5):      # v5: straight unless the plan asks for an arc
            return
        amount = 0.12 if spec in (None, True) else (float(spec) if isinstance(spec, (int, float)) else float(spec.get("arc", 0.12)))
        side = spec.get("side", "auto") if isinstance(spec, dict) else "auto"
        if amount <= 0:
            return
        pc = [c for c in ("position_x", "position_y") if c in moving]
        if not pc:
            return
        dxp = (end["position_x"] - frm["position_x"]) * self.px("position_x") if "position_x" in moving else 0.0
        dyp = (end["position_y"] - frm["position_y"]) * self.px("position_y") if "position_y" in moving else 0.0
        chord = math.hypot(dxp, dyp)
        if chord < 1e-6 or (spec in (None, True) and chord * 1920 / self.W < 120):
            return
        tm = ts + curve_t50(lc) * (te - ts)
        if not self.plan.sub_slots:
            tm = self.snap(tm)
        wx = self.rest["position_x"] * self.px("position_x") + self.rpos[0]
        if len(pc) == 1 or min(abs(dxp), abs(dyp)) < 0.5:
            horiz = abs(dxp) >= abs(dyp)
            p = "position_y" if horiz else "position_x"
            if horiz:
                sg = {"up": -1, "down": 1}.get(side, -1)
            else:
                sg = {"left": -1, "right": 1}.get(side, -1 if wx > 0 else 1)
            if p in moving or self.window_busy(p, ts, te):
                self.plan.info.append(f"{self.lid}: arc skipped (own {p} segment during the move)")
                return
            b = self.sample(p, ts)
            bump = sg * amount * chord / self.px(p)
            e = CURVE_EPS if self.plan.sub_slots else 0.0
            w = EASE["wind"]
            self.cut_at(p, ts + e)
            self.put(p, [(ts + e, b, w), (tm, b + bump, w), (te, b, None)])
        else:
            nx, ny = -dyp / chord, dxp / chord
            if side == "auto":
                if abs(dxp) >= abs(dyp):
                    flip = ny > 0                                   # bow up
                else:
                    flip = nx * (-1 if wx > 0 else 1) < 0           # toward the screen centre
            else:
                flip = {"up": ny > 0, "down": ny < 0, "left": nx > 0, "right": nx < 0}.get(side, False)
            if flip:
                nx, ny = -nx, -ny
            u = curve_t50(lc)
            left, right = split_curve(lc, u)
            if left is False or right is False:
                self.plan.info.append(f"{self.lid}: arc skipped (the move's curve has no exact split at its midpoint)")
                return
            lin = [1 / 3, 1 / 3, 2 / 3, 2 / 3]          # a linear segment as a CSS curve (x = t)
            L_, R_ = left or lin, right or lin
            yu = bezier_y(lc, u)
            # channel = main(t) + n_c A B(t): B rises 0 -> 1 on [ts, tm] and falls back on [tm, te] with zero slope
            # at tm (and at the ends). B uses the x control points of the exact split halves, so each half stays one
            # exact CSS curve per channel (y controls = the sum of both parts) and the tangent is continuous at the
            # apex (no V). x and y get different curves: resolve_slots gives them their own sub-frame slots.
            new = {}
            for c, nv in (("position_x", nx), ("position_y", ny)):
                ks = keys[c]
                v0, v1 = ks[0][1], ks[1][1]
                D, A = v1 - v0, nv * amount * chord / self.px(c)
                vm = v0 + D * yu + A
                da, db = vm - v0, v1 - vm
                if abs(da) < 1e-9 or abs(db) < 1e-9:
                    new = None
                    break
                ca = [L_[0], D * yu * L_[1] / da, L_[2], (D * yu * L_[3] + A) / da]
                cb = [R_[0], D * (1 - yu) * R_[1] / db, R_[2], (D * (1 - yu) * R_[3] - A) / db]
                if max(abs(v) for v in ca + cb) > 20:
                    new = None
                    break
                new[c] = [(ks[0][0], v0, [round(v, 6) for v in ca]), (tm, vm, [round(v, 6) for v in cb])] + ks[1:]
            if new is None:     # the bump cancels one channel's travel in a half: mid key with the plain halves
                self.plan.info.append(f"{self.lid}: arc apex is a corner (the bump cancels one axis' travel)")
                for c, nv in (("position_x", nx), ("position_y", ny)):
                    ks = keys[c]
                    v0, v1 = ks[0][1], ks[1][1]
                    vm = v0 + (v1 - v0) * yu + nv * amount * chord / self.px(c)
                    keys[c] = [(ks[0][0], v0, left), (tm, vm, right)] + ks[1:]
            else:
                keys.update(new)
        self.macro("arc", ts, te - ts, arc=amount, chord=round(chord, 2), side=side)
        self.segs.append((ts, te - ts, None, None, EASE["wind"], "arc"))

    def squash(self, M, ts, tl, h, frm, end, moving, lc):
        plan = self.plan
        sq = M.squash
        spec = sq if isinstance(sq, dict) else {"amount": sq if isinstance(sq, (int, float)) and not isinstance(sq, bool) else 0.10}
        a = float(spec.get("amount", 0.10))
        if self.w > 0.35 * self.W:
            plan.info.append(f"{self.lid}: squash skipped ({self.w:.0f} px is wider than 0.35 W)")
            return
        if self.kind == "text" and a > 0.03:
            plan.warn.append(f"{self.lid}: squash {a} on text clamped to 0.03 (stretch resamples the strokes)")
            a = 0.03
        dxp = abs(end.get("position_x", 0) - frm.get("position_x", 0)) * self.px("position_x") if "position_x" in moving else 0.0
        dyp = abs(end.get("position_y", 0) - frm.get("position_y", 0)) * self.px("position_y") if "position_y" in moving else 0.0
        axis = spec.get("axis", "auto")
        if axis == "auto":
            axis = "x" if dxp > dyp else "y"
        al, cr = ("stretch_y", "stretch_x") if axis == "y" else ("stretch_x", "stretch_y")
        if axis == "y" and self.pivot is None and "grow" not in self.L:
            self.stretch_pivot = PIVOTS["bottom"]       # a y landing squashes onto its bottom edge
        r = decay_r(0.4)
        leg = spring_leg(0.4)
        hs = min(max(round(0.6 * h * self.F), round(4 * self.k60)), round(8 * self.k60)) / self.F
        pre = max(ts, tl - self.f(3))
        ba, bc = self.sample(al, pre), self.sample(cr, pre)
        ka = [(pre, ba, EASE["move"]), (tl, ba * (1 - a), leg), (tl + hs, ba * (1 + a * r), leg), (tl + 2 * hs, ba, None)]
        kc = [(pre, bc, EASE["move"]), (tl, bc / (1 - a), leg), (tl + hs, bc / (1 + a * r), leg), (tl + 2 * hs, bc, None)]
        if spec.get("on") == "both":
            st = camlib.stats(lc) if lc is not None else {"pos": 0.5}
            tp = ts + st["pos"] * (tl - ts)
            if ts + 1e-9 < tp < pre - self.f(1):
                ka = [(ts, ba, EASE["move"]), (tp, ba * (1 + 0.6 * a), EASE["move"])] + ka
                kc = [(ts, bc, EASE["move"]), (tp, bc / (1 + 0.6 * a), EASE["move"])] + kc
        for ch, ks in ((al, ka), (cr, kc)):
            if self.window_busy(ch, ks[0][0], ks[-1][0]):
                plan.info.append(f"{self.lid}: squash skipped (own {ch} keys)")
                return
        for ch, ks in ((al, ka), (cr, kc)):
            self.cut_at(ch, ks[0][0])
            self.put(ch, ks)
            self.cur[ch] = ks[-1][1]
        self.macro("squash", ka[0][0], ka[-1][0] - ka[0][0], amount=a, axis=axis, on=spec.get("on", "land"), t_land=round(tl, 6))
        self.segs.append((ka[0][0], ka[-1][0] - ka[0][0], None, None, leg, "squash"))

    def run_press(self, M):
        """press {t, depth .06, ring}: scale 1 -> 1 - depth over 5 f (wind), then a spring back (over .10, zeta .45,
        h 10 f; over is a share of the size)."""
        plan, F = self.plan, self.F
        sp = M.spec
        t = self.snap(self.s0 + plan.t(sp["t"])) if sp.get("t") is not None else self.snap(M.t)
        dd0, ov0 = PRESS_V5 if plan.v5 else (0.06, 0.10)
        depth = float(sp.get("depth", dd0))
        S0 = self.cut_at("scale", t) if self.chk.get("scale") else self.cur.get("scale", self.rest["scale"])
        d1, h = self.f(5), self.f(10)
        over, zeta = float(sp.get("over", ov0)), float(sp.get("zeta", 0.45))
        leg = spring_leg(zeta)
        vals = spring_values(S0 * (1 - depth), S0, over, zeta, S0, 0.004 * S0)
        ks = [(t, S0, EASE["wind"]), (t + d1, S0 * (1 - depth), leg)]
        for j, v in enumerate(vals):
            ks.append((t + d1 + (j + 1) * h, v, leg if j < len(vals) - 1 else None))
        self.put("scale", ks)
        self.cur["scale"] = S0
        self.macro("press", t, ks[-1][0] - t, depth=depth, over=over, zeta=zeta, ring=sp.get("ring"),
                   peak=round(t + d1 + h, 6))
        self.segs.append((t, ks[-1][0] - t, None, None, EASE["wind"], "press"))

    def run_spin(self, M):
        """spin {t, dur, deg_per_s 240, ramp 12f | [in, out]}: ramp-in -> linear body -> ramp-out (the ramps end /
        start at 2x their average speed = the body speed). Marks the layer mech."""
        plan, F = self.plan, self.F
        sp = M.spec
        t = self.snap(self.s0 + plan.t(sp["t"])) if sp.get("t") is not None else self.snap(M.t)
        D = plan.t(sp["dur"]) if sp.get("dur") not in (None, "auto") else max(self.c1 - t, 1.0 / F)
        v = float(sp.get("deg_per_s", 240.0))
        ramp = sp.get("ramp", "12f")
        ri, ro = ramp if isinstance(ramp, list) else [ramp, ramp]
        ri = plan.t(ri) if ri not in (None, 0, "0f", False) else 0.0
        ro = plan.t(ro) if ro not in (None, 0, "0f", False) else 0.0
        if ri + ro > D:
            sc = D / (ri + ro)
            ri, ro = ri * sc, ro * sc
        a0 = self.cut_at("rotation", t) if self.chk.get("rotation") else self.cur.get("rotation", self.rest["rotation"])
        ks = [(t, a0, EASE["ramp-in"] if ri else None)]
        a = a0 + v * ri / 2
        if ri:
            ks.append((t + ri, a, None))
        a += v * (D - ri - ro)
        if ro:
            if D - ro > ri + 1e-9:
                ks.append((t + D - ro, a, EASE["ramp-out"]))
            else:
                ks[-1] = (ks[-1][0], ks[-1][1], EASE["ramp-out"])
            a += v * ro / 2
        ks.append((t + D, a, None))
        self.put("rotation", ks)
        self.cur["rotation"] = a
        self.mech = True
        self.macro("spin", t, D, deg_per_s=v, ramp=[round(ri * F, 3), round(ro * F, 3)])
        self.segs.append((t, D, None, None, None, "spin"))

    def follow(self):
        """Rig follow-through (rig "follow"): secondary keys on the member's matching channel: 0 -> -drag*delta at
        0.35 d -> +settle*delta at t1 + lag_i -> 0 (text: drag / 2, settle 0)."""
        plan, F = self.plan, self.F
        for fo in self.L.get("_follow") or []:
            ch = {"dx": "position_x", "dy": "position_y", "zoom": "scale"}[fo["ch"]]
            dv = self.rest.get("scale", 1.0) * fo["delta"] if ch == "scale" else fo["delta"] / self.px(ch)
            t0, t1, d = fo["t0"], fo["t1"], fo["d"]
            hf = min(max(round(0.5 * d * F), round(4 * self.k60)), round(10 * self.k60)) / F
            leg = spring_leg(fo["zeta"])
            text = self.kind == "text"
            drag = fo["drag"] / 2 if text else fo["drag"]
            settle = 0.0 if text else fo["settle"]
            tz = [self.snap(t0), self.snap(t0 + 0.35 * d), self.snap(t1 + fo["lag"])]
            if settle:
                tz.append(tz[-1] + hf)
            if any(b <= a + 1e-9 for a, b in zip(tz, tz[1:])):
                continue
            if self.window_busy(ch, tz[0], tz[-1]):
                plan.info.append(f"{self.lid}: follow on {ch} skipped (own segment during the rig move)")
                continue
            base = self.sample(ch, tz[0])
            ks = [(tz[0], base, EASE["move"]), (tz[1], base - drag * dv, leg)]
            ks += [(tz[2], base + settle * dv, leg), (tz[3], base, None)] if settle else [(tz[2], base, None)]
            self.insert(ch, ks)
            self.macro("follow", tz[0], tz[-1] - tz[0], rig=fo["rig"], ch=fo["ch"], lag=round(fo["lag"] * F, 3),
                       drag=drag, settle=settle)
            self.segs.append((tz[0], tz[-1] - tz[0], None, None, EASE["move"], "follow"))

    # ---- pivot: scale / stretch act about the centre, so position compensates
    def pivot_comp(self):
        piv_s = self.pivot
        piv_t = self.pivot or self.stretch_pivot
        if (piv_s in (None, (0.5, 0.5))) and (piv_t in (None, (0.5, 0.5))):
            return
        if not any(c in self.chk for c in ("scale", "stretch_x", "stretch_y")):
            return
        if "grow" in self.L:
            self.plan.info.append(f"{self.lid}: pivot ignored on a \"grow\" layer (grow anchors itself)")
            return
        th = math.radians(self.rest.get("rotation", 0.0))
        cs, sn = math.cos(th), math.sin(th)
        rs = self.rest.get("scale", 1.0) or 1.0

        def offs(pv):
            return ((pv[0] - 0.5) * self.w, (pv[1] - 0.5) * self.h) if pv else (0.0, 0.0)
        oxs, oys = offs(piv_s)
        oxt, oyt = offs(piv_t)
        # AstraCut draws size = scale * stretch (canvas.rs), so the box is S sx w by S sy h (S = scale / rest). The
        # scale pivot o_s stays put under S, the stretch pivot o_t (in the scaled box) under sx / sy:
        # centre offset (display px) = R ((1 - S) o_s + S (1 - s) o_t) per axis (= R (1 - S s) o when o_s = o_t).
        # Affine in each channel while the others hold, so a segment where one of them changes keeps its curve
        # (exact); several at once -> baked per frame
        for pch, (ax, ay) in (("position_x", (cs, -sn)), ("position_y", (sn, cs))):
            need = {"scale": abs(ax * oxs + ay * oys) + abs(ax * oxt) + abs(ay * oyt), "stretch_x": abs(ax * oxt),
                    "stretch_y": abs(ay * oyt)}
            chans = [c for c in ("scale", "stretch_x", "stretch_y") if c in self.chk and need[c] > 1e-9]
            if not chans:
                continue
            own = self.chk.get(pch)
            srcs = chans + ([pch] if own else [])
            times = sorted({round(k[0], 9) for c in srcs for k in self.chk[c]})
            pxu = self.px(pch)

            def val(t):
                v = chan_at(own, t, self.rest[pch]) if own else self.rest[pch]
                g = {c: (chan_at(self.chk[c], t, self.default(c)) if c in self.chk else self.default(c))
                     for c in ("scale", "stretch_x", "stretch_y")}
                S = g["scale"] / rs
                lx = (1 - S) * oxs + S * (1 - g["stretch_x"]) * oxt
                ly = (1 - S) * oys + S * (1 - g["stretch_y"]) * oyt
                return v + (ax * lx + ay * ly) / pxu

            def seg_of(c, a, b):
                lst = self.chk[c]
                for p, q in zip(lst, lst[1:]):
                    if p[0] <= a + 1e-9 and q[0] >= b - 1e-9:
                        if abs(p[1] - q[1]) < 1e-12:
                            return None
                        if p[2] is None:
                            return "lin"
                        cv = curve_slice(p[2], (a - p[0]) / (q[0] - p[0]), (b - p[0]) / (q[0] - p[0]))
                        return "bake" if cv is False else (cv or "lin")
                return None
            new = []
            for a, b in zip(times, times[1:]):
                var = [(c, seg_of(c, a, b)) for c in srcs]
                var = [(c, cv) for c, cv in var if cv is not None]
                if len(var) <= 1 and not (var and var[0][1] == "bake"):
                    cv = var[0][1] if var else None
                    new.append([a, val(a), None if cv == "lin" else cv])
                else:
                    fa, fb = int(math.ceil(a * self.F - 1e-6)), int(math.floor(b * self.F + 1e-6))
                    for x in [a] + [f / self.F for f in range(fa, fb + 1) if a + 1e-9 < f / self.F < b - 1e-9]:
                        new.append([x, val(x), None])
            new.append([times[-1], val(times[-1]), None])
            self.chk[pch] = new
        self.macro("pivot", self.c0, self.c1 - self.c0, pivot=list(piv_s or piv_t))

    # ---- clip range and the curve slots
    def clamp_clip(self):
        for ch, lst in self.chk.items():
            if lst and lst[0][0] < self.c0 - 1e-6:
                v = chan_at(lst, self.c0, self.default(ch))
                i = max(j for j in range(len(lst)) if lst[j][0] <= self.c0 + 1e-9)
                c = lst[i][2]
                part = None
                if i + 1 < len(lst) and c is not None and lst[i][0] < self.c0 - 1e-9:
                    a_, b_ = lst[i], lst[i + 1]
                    c = split_curve(c, (self.c0 - a_[0]) / (b_[0] - a_[0]))[1]
                    if c is False:     # no exact CSS curve for the rest of the segment: per-frame keys
                        part = [list(k) for k in bake_part(a_[0], a_[1], b_[0], b_[1], a_[2], self.c0, b_[0], self.F)][:-1]
                del lst[:i + 1]
                if part:
                    part[0][1] = v
                    lst[0:0] = part
                else:
                    lst.insert(0, [self.c0, v, c])
                if not self.quiet:
                    self.plan.info.append(f"{self.lid}: {ch} keys before the clip start cut at f{self.c0 * self.F:.0f}")
            if lst and lst[-1][0] > self.c1 + 1e-6:
                self.cut_at(ch, self.c1)
                if not self.quiet:
                    self.plan.info.append(f"{self.lid}: {ch} keys past the clip end cut at f{self.c1 * self.F:.0f}")

    def resolve_slots(self):
        """A key object carries one curve: segments with different curves starting in one slot (1e-4 s grid) move
        CURVE_EPS apart (sub-frame slots; constant segments do not count); "curve_slots": "frame" -> +1 f as before."""
        plan, F = self.plan, self.F
        step = CURVE_EPS if plan.sub_slots else 1.0 / F
        shifted = {}
        for _ in range(16):
            tm = {}
            for ch, lst in self.chk.items():
                for i, (t, v, cv) in enumerate(lst):
                    tm.setdefault(round(t * 1e4) if plan.sub_slots else round(t * F), []).append((ch, i, cv))
            changed = False
            for key, items in sorted(tm.items()):
                st = [(ch, i, cv) for (ch, i, cv) in items
                      if i < len(self.chk[ch]) - 1 and abs(self.chk[ch][i + 1][1] - self.chk[ch][i][1]) > 1e-12]
                curves = {json.dumps(cv) for (_, _, cv) in st}
                if len(curves) <= 1:
                    continue
                main = [json.dumps(cv) for (ch, _, cv) in st if ch in ("position_x", "position_y", "scale", "rotation")]
                keep = json.loads(main[0] if main else sorted(curves)[0])
                for (ch, i, cv) in st:
                    if cv == keep:
                        continue
                    lst = self.chk[ch]
                    nt = lst[i][0] + step
                    if nt < lst[i + 1][0] - 1e-6:
                        lst[i][0] = nt if plan.sub_slots else plan.snap(nt)
                        shifted[(ch, key)] = shifted.get((ch, key), 0.0) + step
                        changed = True
                    elif plan.v5 and not plan.sub_slots and (lst[i + 1][0] - lst[i][0]) * F < 1.5:
                        pass                      # one frame long: both ends are keys, the curve between them is never seen
                    else:
                        plan.warn.append(f"{self.lid}: {ch} segment at f{lst[i][0] * F:.2f} shares a key object with another "
                                         f"curve and has no room to move (curve conflict)")
                if changed:
                    break
            if not changed:
                break
        for (ch, key), s in ([] if self.quiet else shifted.items()):
            fr_ = key / 1e4 * F if plan.sub_slots else key
            if plan.sub_slots and s <= CURVE_EPS + 1e-9:
                plan.info.append(f"{self.lid}: {ch} segment at f{fr_:.0f} on a +{s * 1000:.0f} ms curve slot")
                if ch == "opacity" and not plan.v5:
                    plan.slot_fades = getattr(plan, "slot_fades", 0) + 1
            elif plan.v5 and s * F < 1.5:
                pass
            else:
                plan.warn.append(f"{self.lid}: {ch} segment at f{fr_:.0f} moved +{s * F:.2f}f (curve conflict)")

    def build(self):
        mv = self.moves()
        mv += [V4Move("fx", s[0], s[1], s[2], s[3], s[4], True, tag=s[5], arc=0, order=800 + i) for i, s in enumerate(self.extra)]
        mv.sort(key=lambda m: (self.snap(m.t) + m.eps, m.order))
        for M in mv:
            self.run(M)
        self.follow()
        self.pivot_comp()
        self.clamp_clip()
        self.resolve_slots()
        for lst in self.chk.values():
            lst.sort(key=lambda k: k[0])
        return self.chk


# ---------------------------------------------------------------- look: DOF, blur keys, sweep, bloom, glass, text, /effects
MOD_HASH = "f7eb6c7eb4b47ec9535fbbc60b692103ec26ce5bd9ac32382cc1f76ef2a26d9d"   # Default Mod 0.1.5 (user profile)
MOD_NAMES = {"text-range-animator": "범위 애니메이터", "in-09": "블러 리빌", "in-13": "순차 스태거", "legacy-blur": "블러"}
RANGE_DEFAULT = {"by": "grapheme", "overlap": 0.3, "easing": "out", "offset_y": 40.0, "start_scale": 0.6, "start_opacity": 0.0}
FOCUS_DEFAULT = {"z": 0.0, "range": 0.25, "max": 0.6, "full": 0.5, "dur": "30f"}
GHOST_PX = 32.0       # image speed px/frame at 1920 wide above which the 5-sample shutter shows separate copies (caps)
GHOST_TEXT_PX = 16.0  # ... on text strokes (52 px Inter SemiBold): striped copies at 19-22 px/f, clean at 14 (render, 1080)
RISE_STEPS = ["5f", "7f", "6f", "8f"]   # irregular word steps for "rise-blur" (references: words 5-8 f apart)
# size 1.75 / feather 0.5 blurs only from ~880 px off centre at 1080p (corners, outer sides). The caps D3 mask (1.3 / 0.9)
# starts ~580 px out and softened the first letter of wide headlines (demo v2 r4 'E' of 'Every', 'O' of 'One'; r5 clean).
EDGE_MASK = {"shape": "Circle", "center_x": 0, "center_y": 0, "size": 1.75, "rotation": 0, "feather": 0.5, "invert": True}
VFX_ORDER = {"sweep": 0, "bloom": 1, "blur": 2}    # stack order inside a clip's vfx (blur last: it softens the sweep too)
GLASS_RIM = [[0.0, [255, 255, 255, 190]], [0.45, [255, 255, 255, 30]], [1.0, [170, 150, 255, 150]]]   # caps L2

# Custom GLSL (AstraCut subset: vec4 effect(vec2 uv), texture(uv), time, strength, resolution, uniform float x = v).
# Uniforms take static "values" only (keys/expressions on a uniform do nothing, caps L4); "strength" keys work.
# uv is canvas uv with y down; "time" is clip-local in clip vfx and block-local in /effects (render-verified).
GLSL_SWEEP = """uniform float x0 = 0.0;
uniform float x1 = 1920.0;
uniform float cy = 540.0;
uniform float nx = 0.94;
uniform float ny = 0.34;
uniform float hw = 60.0;
uniform float delay = 0.0;
uniform float dur = 0.66;
uniform float gain = 0.35;
uniform float lo = 0.85;
uniform float hi = 0.98;
uniform float lift = 0.0;
uniform float cw = 1920.0;
uniform float chh = 1080.0;
vec4 effect(vec2 uv) {
    vec4 c = texture(uv);
    float k = (time - delay) / dur;
    if (k < 0.0 || k > 1.0) return c;
    float u = k * k * (3.0 - 2.0 * k);
    vec2 p = uv * vec2(cw, chh);
    float d = abs((p.x - (x0 + (x1 - x0) * u)) * nx + (p.y - cy) * ny);
    float t = max(1.0 - d / hw, 0.0);
    float L = t * t * (3.0 - 2.0 * t) * gain * strength * smoothstep(lo, hi, c.a);
    float a2 = c.a + (1.0 - c.a) * L * lift;
    vec3 p0 = c.rgb * c.a;
    vec3 p2 = p0 + (vec3(a2, a2, a2) - p0) * L;
    return vec4(p2 / max(a2, 0.0001), a2);
}
"""
GLSL_GRAIN = """uniform float amount = 0.012;
uniform float rate = 8.0;
vec4 effect(vec2 uv) {
    vec4 c = texture(uv);
    float t = floor(time * rate);
    vec2 p = floor(uv * resolution) + vec2(t * 17.0, t * 31.0);
    float n = fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;
    return vec4(c.rgb + vec3(n * amount * 2.0 * strength), c.a);
}
"""
GLSL_CA = """uniform float amount = 0.0016;
vec4 effect(vec2 uv) {
    vec2 d = (uv - vec2(0.5, 0.5)) * amount * 2.0 * strength;
    vec4 c = texture(uv);
    return vec4(texture(uv + d).r, c.g, texture(uv - d).b, c.a);
}
"""
GLSL_DIRBLUR = """uniform float dx = 0.02;
uniform float dy = 0.0;
vec4 effect(vec2 uv) {
    vec4 acc = vec4(0.0);
    for (int i = 0; i < 24; i++) {
        float o = (float(i) / 23.0 - 0.5) * strength;
        acc += texture(uv + vec2(dx, dy) * o);
    }
    return acc / 24.0;
}
"""
GLSL_LUT = """uniform sampler2D lut;
vec3 lutslice(float b, vec2 rg) {
    vec2 o = vec2(mod(b, 8.0) * 64.0, floor(b / 8.0) * 64.0);
    vec2 p0 = floor(rg);
    vec2 p1 = min(p0 + vec2(1.0, 1.0), vec2(63.0, 63.0));
    vec2 f = rg - p0;
    vec3 a = texture(lut, (o + p0 + vec2(0.5, 0.5)) / 512.0).rgb;
    vec3 b1 = texture(lut, (o + vec2(p1.x, p0.y) + vec2(0.5, 0.5)) / 512.0).rgb;
    vec3 c = texture(lut, (o + vec2(p0.x, p1.y) + vec2(0.5, 0.5)) / 512.0).rgb;
    vec3 d = texture(lut, (o + p1 + vec2(0.5, 0.5)) / 512.0).rgb;
    return mix(mix(a, b1, f.x), mix(c, d, f.x), f.y);
}
vec4 effect(vec2 uv) {
    vec4 c = texture(uv);
    vec3 col = clamp(c.rgb, 0.0, 1.0) * 63.0;
    float b0 = floor(col.b);
    float b1 = min(b0 + 1.0, 63.0);
    vec3 g = mix(lutslice(b0, col.rg), lutslice(b1, col.rg), col.b - b0);
    return vec4(mix(c.rgb, g, strength), c.a);
}
"""


def blur_s(plan, s):
    """Plan blur amount -> AstraCut Blur strength on this canvas. Plan amounts are the strength at 1920 wide
    (Gaussian sigma = 24 px x strength at the design width, builtin_effects.rs; reach 3 sigma <= 96 px; strength
    clamps at 1), so the look keeps its size relative to the frame at other canvas sizes."""
    return round(min(max(float(s) * plan.W / 1920.0, 0.0), 1.0), 4)


def down(t):
    """Seconds for a block start, never rounded up past its frame: a start after the frame time leaves that frame empty."""
    return math.floor(t * 1e9 + 1e-3) / 1e9


def vblock(source, dur, start=0.0, strength=1.0, **kw):
    """One effect block (clip vfx entry or /effects segment; id assigned at emission)."""
    b = {"id": 0, "start": down(start), "duration": round(max(dur, 1e-3), 9), "source": source,
         "strength": strength, "enabled": True}
    b.update({k: v for k, v in kw.items() if v is not None})
    return b


def custom(code, name):
    return {"Custom": {"code": code, "name": name, "saved": False}}


def mod_source(feature, params=None, label=None, key="mod"):
    """Default Mod source: key "mod" inside text animations, "Mod" inside vfx / /effects."""
    return {key: {"mod": "com.astracut.default", "feature": feature, "name": label or MOD_NAMES.get(feature, feature),
                  "mod_name": "Default Mod", "version": "0.1.5", "package_hash": MOD_HASH, "params": dict(params or {})}}


def legacy_blur(dur):
    return vblock(mod_source("legacy-blur", {"strength": 1.0}, key="Mod"), dur)


def anim_entry(plan, lid, ph, v, clip=None):
    """Text "anim" phase -> {source, duration}: {"name"} builtin, {"mod", "params"} Default Mod feature or, with a "/",
    "mod.id/feature" (modlib), {"range": {...}} text-range-animator (per grapheme / word / line)."""
    if isinstance(v, str):
        v = {"name": v}
    if "range" in v:
        rp = v["range"] if isinstance(v["range"], dict) else {}
        src = mod_source("text-range-animator", dict(RANGE_DEFAULT, **rp))
    elif "mod" in v and "/" in str(v["mod"]):
        return modlib.anim(plan, lid, ph, v, *clip)
    elif "mod" in v:
        src = mod_source(v["mod"], v.get("params"), v.get("label"))
    elif "name" in v:
        src = {"builtin": v["name"]}
    else:
        raise ValueError(f"layer {lid}: anim.{ph} needs \"name\" (builtin), \"mod\" (Default Mod feature) or \"range\"")
    return {"source": src, "duration": plan.t(v.get("dur", 0.5))}


def add_vfx(rec, phase, kind, block):
    rec.vfx[phase].append((VFX_ORDER.get(kind, 9), len(rec.vfx[phase]), block))


def vfx_json(rec):
    """Clip/overlay vfx stack from the collected blocks (ids 1..n); None when empty."""
    if not any(rec.vfx.values()):
        return None
    out, n = {"in": [], "out": [], "hold": [], "lead": 0, "tail": 0}, 0
    for ph in ("in", "out", "hold"):
        for _, _, b in sorted(rec.vfx[ph], key=lambda x: (x[0], x[1])):
            n += 1
            out[ph].append(dict(b, id=n))
    return out


def clip_keys(rec, pairs):
    """[(t_abs, value)] -> effect keyframes [{time, value}] in clip-local seconds (clamped into the clip)."""
    out = []
    for t, v in sorted(pairs, key=lambda p: p[0]):
        tl = key_time(min(max(t - rec.c0, 0.0), rec.dur), rec.dur)
        if out and abs(out[-1]["time"] - tl) < 1e-6:
            out[-1]["value"] = v
        else:
            out.append({"time": tl, "value": v})
    return out


def reveal_steps(plan, rec, rv, s0):
    """"reveal": {"dir", "from": 0, "steps": [{"t", "dur", "to": share of the picture shown 0..1, "ease"}, ...]}: a wipe that rests on the way."""
    d, o = rv.get("dir", "left"), 0.02
    if d == "center":
        raise ValueError(f"layer {rec.lid}: reveal steps need dir left, right, up or down")

    def path(v):
        v = 1 + o if v >= 1 else max(v, -o + 0.0005)
        return rect_path(*{"left": (-o, -o, v, 1 + o), "right": (1 - v, -o, 1 + o, 1 + o), "up": (-o, 1 - v, 1 + o, 1 + o), "down": (-o, -o, 1 + o, v)}[d])
    at, keys = float(rv.get("from", 0)) or -o, []
    for st in sorted(rv["steps"], key=lambda q: plan.t(q["t"])):
        a = s0 + plan.t(st["t"]) - rec.c0
        b = a + plan.t(st.get("dur", "24f"))
        if keys and a < keys[-1]["_t"] - 1e-6:
            raise ValueError(f"layer {rec.lid}: reveal steps overlap at {st['t']}")
        if keys and a < keys[-1]["_t"] + 1e-6:
            keys.pop()
        ease = plan.ease(st.get("ease", "out"))
        keys.append({"_t": a, "time": key_time(min(max(a, 0), rec.dur), rec.dur), "path": path(at), **({"curve": ease} if ease else {})})
        at = float(st.get("to", 1))
        keys.append({"_t": b, "time": key_time(min(max(b, 0), rec.dur), rec.dur), "path": path(at)})
    return [{k: v for k, v in q.items() if k != "_t"} for q in keys]


def rect_path(x0, y0, x1, y1):
    return {"points": [{"at": [round(x0, 6), round(y0, 6)]}, {"at": [round(x1, 6), round(y0, 6)]},
                       {"at": [round(x1, 6), round(y1, 6)]}, {"at": [round(x0, 6), round(y1, 6)]}], "closed": True}


def rrect_points(x0, y0, x1, y1, rx, ry):
    """Rounded rect as AstraCut path points (0..1 picture units, relative bezier handles)."""
    K = 0.5522847498307936
    r = lambda v: [round(v[0], 6), round(v[1], 6)]   # noqa: E731
    P = lambda a, i=(0, 0), o=(0, 0): {"at": r(a), "in_handle": r(i), "out_handle": r(o)}   # noqa: E731
    kx, ky = rx * K, ry * K
    return [P((x0 + rx, y0), (-kx, 0)), P((x1 - rx, y0), (0, 0), (kx, 0)), P((x1, y0 + ry), (0, -ky)),
            P((x1, y1 - ry), (0, 0), (0, ky)), P((x1 - rx, y1), (kx, 0)), P((x0 + rx, y1), (0, 0), (-kx, 0)),
            P((x0, y1 - ry), (0, ky)), P((x0, y0 + ry), (0, 0), (0, -ky))]


def rect_shape(w, h, fill=(255, 255, 255, 255)):
    """Shape JSON of a plain rectangle (shape width/height are integers in AstraCut)."""
    return {"width": max(1, int(round(w))), "height": max(1, int(round(h))), "path": rect_path(0, 0, 1, 1)["points"],
            "closed": True, "fill": list(fill), "stroke": [0, 0, 0, 0], "stroke_width": 0}


# ---- layer expansion (before resolve): counter, rise-blur, glass
def expand_counter(plan, shot, L):
    """"counter": {from, to, dur: 72f, ease: out-std, t, format, prefix, suffix, decimals, every} on a text layer ->
    one text overlay per displayed value (AstraCut has no text keys). Values follow the eased progress, so with an
    ease-out the last steps are the slowest. The parts' motion (in/keys/out) is baked from the whole layer later.
    v3 ("style": "decay" | "ramp-creep", or prefix/suffix objects, "creep", "to95", "digit_blur"): layerfx.counter3
    (separate prefix / head / rolling tail / suffix pieces, counts that keep moving to the cut)."""
    c = dict(L.pop("counter"))
    if L.get("kind") != "text":
        raise ValueError(f"layer {L['id']}: \"counter\" needs kind text")
    if L.get("split"):
        raise ValueError(f"layer {L['id']}: \"counter\" and \"split\" do not mix")
    if layerfx.is_counter3(c):
        n0 = len(plan.warn)
        out = layerfx.counter3(plan, shot, L, c)
        if plan.v5:                               # a number is read after it stops (B2): no call for more motion
            plan.warn[n0:] = [w for w in plan.warn[n0:] if ": the counter stops at " not in w]
        return out
    if "ease" in c and not plan.v5:
        plan.warn.append(f"{shot['id']}.{L['id']}: counter \"ease\" is deprecated (one eased count that stops reads as glued); "
                         f"use \"style\": \"decay\" | \"ramp-creep\"")
    F, s0, sf0 = plan.F, shot["_t0"], shot["_f0"]
    c0 = plan.snap(s0 + plan.t(L.get("from", 0)))
    c1 = plan.snap(s0 + plan.t(L["until"])) if "until" in L else plan.snap(shot["_t1"] + plan.t(L.get("tail", 0)))
    t0 = s0 + plan.t(c.get("t", (L.get("in") or {}).get("t", 0)))
    d = max(plan.t(c.get("dur", "72f")), 1.0 / F)
    ease = plan.ease(c.get("ease", "out-std"))
    a, b = float(c.get("from", 0)), float(c["to"])
    dec = c.get("decimals")
    if dec is None:
        dec = 0 if a.is_integer() and b.is_integer() else 1
    fmt = c.get("format", "{:,}" if dec == 0 else "{:,.%df}" % dec)
    every = max(1, int(c.get("every", 1)))

    def text_of(v):
        v = round(v, dec)
        return f"{c.get('prefix', '')}{fmt.format(int(v) if dec == 0 else v)}{c.get('suffix', '')}"
    fa, fb = round(c0 * F), round(c1 * F)
    parts = []
    for f in range(fa, fb):
        fs = fa + ((f - fa) // every) * every
        u = min(max((fs / F - t0) / d, 0.0), 1.0)
        s = text_of(a + (b - a) * bezier_y(ease, u))
        if parts and parts[-1][2] == s:
            parts[-1][1] = f + 1
        else:
            parts.append([f, f + 1, s])
    n = len(parts)
    out = []
    for i, (pa, pb, s) in enumerate(parts):
        P = copy.deepcopy(L)
        P.update({"id": f"{L['id']}-n{i}", "text": s, "from": f"{pa - sf0}f", "until": f"{pb - sf0}f",
                  "_ctr": {"i": i, "n": n, "id": L["id"]}})
        P.pop("tail", None)
        if isinstance(P.get("anim"), dict):
            P["anim"] = {ph: v for ph, v in P["anim"].items() if not ((ph == "in" and i > 0) or (ph == "out" and i < n - 1))}
            if not P["anim"]:
                P.pop("anim")
        for k in ("sweep", "reveal"):
            P.pop(k, None)
        out.append(P)
    tpl = copy.deepcopy(L)
    tpl["text"] = parts[-1][2]
    tpl.pop("anim", None)
    out[0]["_ctr_tpl"] = tpl
    layerfx.stop_warning(plan, shot, L, parts[-1][0] if n > 1 else fa, f"{shot['id']}.{L['id']}")
    return out


def expand_rise(plan, shot, L):
    """"anim": "rise-blur" on a text layer: split into words; each word rises dy px (36 at 1920) in 12f "out-soft"
    from behind a line mask (alpha track matte of a hidden rect over the line), with a Default Mod blur-in
    (legacy-blur in vfx.in) and irregular word steps (RISE_STEPS). "rise": {dy, dur, ease, fade, blur, mask}."""
    rb = dict(L.pop("rise", None) or {})
    L.pop("anim")
    if L.get("kind") != "text":
        raise ValueError(f"layer {L['id']}: \"anim\": \"rise-blur\" needs kind text")
    dy = rb.get("dy", 36 * plan.W / 1920)
    dur = rb.get("dur", "12f")
    L["split"] = "words"
    L.setdefault("step", list(RISE_STEPS))
    inn = dict(L.get("in") or {})
    inn.update({"p": "rise", "from": {"dy": dy, "opacity": 0}, "dur": dur, "ease": rb.get("ease", "out-soft"),
                "fade": rb.get("fade", "8f")})
    L["in"] = inn
    L["_rise"] = {"blur": rb.get("blur", True), "dur": dur}
    if not rb.get("mask", True):
        return [L]
    fs = L.get("size", 64)
    total = text_adv(L, L["text"])
    org = L.get("origin", "center")
    pos = list(L.get("pos", [0, 0]))
    cx = pos[0] + (total / 2 if org == "left" else -total / 2 if org == "right" else 0)
    top, bot = fs * 1.4, fs * rb.get("edge", 0.62)    # mask box around the text centre: room above (lifts), edge below
    mw = total + fs
    mid = f"{L['id']}-mask"
    M = {"id": mid, "kind": "shape", "shape": rect_shape(mw, top + bot), "w": mw, "pos": [cx, pos[1] + (bot - top) / 2],
         "_aux": True}
    for k in ("z", "tilt", "rot", "rig", "screen", "from", "until", "tail", "layer", "compensate"):
        if k in L:
            M[k] = copy.deepcopy(L[k])
    L["_matte"] = f"{shot['id']}.{mid}"
    return [L, M]


def glass_spec(L):
    g = L.get("glass")
    if g is True:
        g = {}
    return dict(g) if isinstance(g, dict) else None


def expand_glass(plan, shot, L, shot_layers):
    """"glass": {source, blur, fill, rim, mode} on a card layer (ui card / pill or shape).
    mode "matte" (default, caps L2): a Pillow-blurred copy of the source background is drawn just above it with the
    same geometry, cut by an alpha track matte (an opaque hidden copy of the card); the card itself becomes a thin
    glass fill with a gradient rim. Works under 3D camera moves; only the background plane is frosted.
    mode "backdrop" (caps L1): a /effects Blur above the background track, pen-masked to the card. Flat shots only.
    Returns (card + matte layers, [(bg layer id, frosted copy layer)])."""
    g = glass_spec(L)
    sid = shot["id"]
    bgs = [x for x in shot_layers if x.get("bg") or (isinstance(x.get("ui"), dict) and x["ui"].get("type") == "bg")]
    src = g.get("source") or (bgs[0]["id"] if bgs else None)
    bgL = next((x for x in shot_layers if x["id"] == src), None)
    if bgL is None:
        raise ValueError(f"layer {L['id']}: glass needs a background layer in shot {sid} (\"glass\": {{\"source\": ID}})")
    if bgL.get("kind", "png") != "png":
        raise ValueError(f"layer {L['id']}: glass source {src!r} must be a png/ui layer")
    sigma = float(g.get("blur", 0.015 * plan.W))
    mode = g.get("mode", "matte")
    if mode not in ("matte", "backdrop"):
        raise ValueError(f"layer {L['id']}: glass mode is \"matte\" or \"backdrop\"")
    L["_glass"] = {"mode": mode, "src": f"{sid}.{src}", "blur": sigma}
    kind = L.get("kind", "png")
    if kind == "shape":
        sh = L["shape"]
        rim = g.get("rim") or {}
        stops = rim.get("stops") or GLASS_RIM
        stops = [[s[0], list(ui.rgba(s[1]))] if isinstance(s, list) else [i / max(len(stops) - 1, 1), list(ui.rgba(s))]
                 for i, s in enumerate(stops)]
        ang = math.radians(rim.get("angle", 135) - 90)      # 135 = top-left -> bottom-right
        sx, sy = 0.5 - 0.5 * math.cos(ang), 0.5 - 0.5 * math.sin(ang)
        sh = dict(sh, fill=list(ui.rgba(g.get("fill", "#FFFFFF1C"))), stroke=[255, 255, 255, 255],
                  stroke_width=rim.get("width", 1.5),
                  stroke_style={"cap": "butt", "gradient": {"mapping": {"linear": {"start": [round(sx, 4), round(sy, 4)],
                                                                                   "end": [round(1 - sx, 4), round(1 - sy, 4)]}},
                                                            "stops": [{"position": p, "rgba": c} for p, c in stops]}})
        L["shape"] = sh
    elif isinstance(L.get("ui"), dict):
        L["ui"] = dict(L["ui"], glass=True)
        if "fill" in g:
            L["ui"]["fill"] = g["fill"]
    else:
        raise ValueError(f"layer {L['id']}: glass needs a ui card/pill or a shape layer")
    if mode == "backdrop":
        return [L], []
    keep = ("pos", "z", "tilt", "rot", "scale", "size", "anchor", "in", "keys", "out", "from", "until", "tail", "rig",
            "screen", "opacity", "compensate", "tip_at_pos", "layer", "w", "blur_motion")
    M = {k: copy.deepcopy(L[k]) for k in keep if k in L}
    M.update({"id": f"{L['id']}-matte", "_aux": True})
    if kind == "shape":
        M.update({"kind": "shape", "shape": dict(L["shape"], fill=[255, 255, 255, 255], stroke=[0, 0, 0, 0], stroke_width=0)})
        M["shape"].pop("stroke_style", None)
        M["shape"].pop("effects", None)
    else:
        M["_from"] = ["matte", f"{sid}.{L['id']}", None]
    keepb = ("pos", "z", "tilt", "rot", "scale", "anchor", "in", "keys", "out", "from", "until", "tail", "rig", "screen",
             "opacity", "compensate", "layer", "bg", "w")
    B = {k: copy.deepcopy(bgL[k]) for k in keepb if k in bgL}
    B.update({"id": f"{src}-frost-{L['id']}", "bg": True, "_aux": True, "_from": ["blur", f"{sid}.{src}", sigma],
              "_matte": f"{sid}.{M['id']}"})
    L["_glass"]["copy"] = f"{sid}.{B['id']}"
    return [L, M], [(src, B)]


def derived_png(plan, L, render):
    """PNG of a layer derived from an earlier one: the glass matte side file of a ui card, or a blurred copy of a
    background. Returns (path, (px w, px h), display [w, h])."""
    kind, src, arg = L["_from"]
    r = plan._res.get(src)
    if r is None:
        raise ValueError(f"layer {L['id']}: {src} must come before it in draw order")
    base = os.path.join(plan.assets, re.sub(r"[^\w.-]", "_", src))
    if kind == "matte":
        path = (r.get("info") or {}).get("matte") or base + ".matte.png"
        return path, r["px"], r["disp"]
    path = f"{base}.frost{int(round(arg))}.png"
    if render:
        from PIL import Image, ImageFilter
        im = Image.open(r["path"]).convert("RGBA")
        im.filter(ImageFilter.GaussianBlur(arg * r["px"][0] / r["disp"][0])).save(path)
    return path, r["px"], r["disp"]


# ---- per-layer look after resolve (no camera needed)
def focus_for(plan, shot):
    """Shot "focus" (shot-relative rack times) or plan "focus" (absolute) -> dict with "keys" [(t_abs, z_focus)]."""
    fo, base = shot.get("focus"), shot["_t0"]
    if fo is None:
        fo, base = plan.p.get("focus"), 0.0
    if fo is None or fo is False:
        return None
    if isinstance(fo, (int, float)):
        fo = {"z": fo}
    out = dict(FOCUS_DEFAULT, **{k: v for k, v in fo.items() if k != "rack"})
    keys, z = [(-1e9, out["z"])], out["z"]
    for r in sorted(fo.get("rack", []), key=lambda r: plan.t(r["t"])):
        t = base + plan.t(r["t"])
        d = plan.t(r.get("dur", out["dur"]))
        keys += [(t, z), (t + d, r["z"])]
        z = r["z"]
    out["keys"] = keys
    return out


def focus_at(fo, t):
    ks = fo["keys"]
    for (ta, za), (tb, zb) in zip(ks, ks[1:]):
        if ta <= t < tb:
            u = (t - ta) / max(tb - ta, 1e-9)
            return za + (zb - za) * u * u * (3 - 2 * u)
    return ks[-1][1]


def coc(plan, z, zf):
    """Relative circle of confusion of depth z with the focus plane at zf (thin lens, camera at rest):
    |1/d - 1/df| scaled so that zf = 0 gives |z|/4.5 / (F - z/4.5)."""
    F = plan.focal
    return abs(z - zf) / 4.5 / max(F - z / 4.5, 0.05) * F / max(F - zf / 4.5, 0.05)


def dof_strength(plan, fo, z, zf):
    """Blur strength (plan units, at 1920) for depth z: 0 inside +-range of the focus plane, rising to "max" at
    circle of confusion "full". Defaults give z -1.2 -> 0.28, +0.8 -> 0.37, +1.0 -> 0.56 at focus 0, focal 50."""
    c, cr = coc(plan, z, zf), coc(plan, zf + fo["range"], zf)
    return fo["max"] * min(max((c - cr) / max(fo["full"] - cr, 1e-6), 0.0), 1.0)


def layer_look(plan, recs):
    """Layer blur (static or keys), depth of field (focus / rack), bloom, reveal (pen_mask wipe), adjust guard."""
    W = plan.W
    lk = plan.p.get("look") or {}
    glow_layers = set((lk.get("glow") or {}).get("layers", []) if isinstance(lk.get("glow"), dict) else [])
    for rec in recs:
        L, shot = rec.L, rec.L["_shot"]
        if rec.aux:
            continue
        s0 = shot["_t0"]
        b = L.get("blur")
        if b is not None and b is not False:
            if rec.kind == "text":
                plan.warn.append(f"{rec.lid}: \"blur\" on a text layer does nothing in AstraCut (text vfx Blur is a no-op); "
                                 f"use \"anim\": \"rise-blur\", anim.in.blur or a png text")
            elif isinstance(b, (int, float)):
                if b > 0:
                    add_vfx(rec, "hold", "blur", vblock({"Builtin": "Blur"}, rec.dur, strength=blur_s(plan, b)))
            else:
                pairs = []
                for k in b:
                    t, v = (k[0], k[1]) if isinstance(k, (list, tuple)) else (k["t"], k["v"])
                    pairs.append((s0 + plan.t(t), blur_s(plan, v)))
                add_vfx(rec, "hold", "blur", vblock({"Builtin": "Blur"}, rec.dur, keyframes={"strength": clip_keys(rec, pairs)}))
        else:
            fo = focus_for(plan, shot)
            if fo and L.get("focus", True) is not False and rec.kind != "text" and not rec.glow and not (rec.screen and not rec.bg):
                ts = sorted({rec.c0, rec.c1} | {t for t, _ in fo["keys"] if rec.c0 < t < rec.c1})
                pairs = [(t, blur_s(plan, dof_strength(plan, fo, rec.z, focus_at(fo, t)))) for t in ts]
                vals = [v for _, v in pairs]
                if max(vals) >= 0.005:
                    if max(vals) - min(vals) < 1e-4:
                        add_vfx(rec, "hold", "blur", vblock({"Builtin": "Blur"}, rec.dur, strength=vals[0]))
                    else:
                        add_vfx(rec, "hold", "blur", vblock({"Builtin": "Blur"}, rec.dur, keyframes={"strength": clip_keys(rec, pairs)}))
                    rec.dof = max(vals)
        bl = L.get("bloom")
        if bl is None and (rec.id in glow_layers or rec.lid in glow_layers):
            bl = {k: v for k, v in lk["glow"].items() if k in ("exposure", "radius", "threshold")} or True
        if bl:
            bl = {} if bl is True else ({"exposure": bl} if isinstance(bl, (int, float)) else dict(bl))
            ex = bl.get("exposure", 0.35)
            if ex > 0.4:
                plan.warn.append(f"{rec.lid}: bloom exposure {ex} > 0.4 blows saturated fills to white (caps L5); clamped to 0.4")
                ex = 0.4
            add_vfx(rec, "hold", "bloom", vblock({"Builtin": "Glow"}, rec.dur, values={
                "exposure": [ex], "radius": [round(bl.get("radius", 60 * W / 1920), 2)], "threshold": [bl.get("threshold", 55)]}))
        rv = L.get("reveal")
        if rv:
            if rec.kind == "text":
                plan.warn.append(f"{rec.lid}: \"reveal\" (pen_mask) is for png/ui/shape clips; text overlays have no pen_mask - ignored")
            else:
                rv = {} if rv is True else dict(rv)
                inn = L.get("in") or {}
                t = s0 + plan.t(rv.get("t", inn.get("t", 0)))
                d = plan.t(rv.get("dur", "24f"))
                e, o = 0.0005, 0.02
                start = {"left": (-o, -o, -o + e, 1 + o), "right": (1 + o - e, -o, 1 + o, 1 + o), "up": (-o, 1 + o - e, 1 + o, 1 + o),
                         "down": (-o, -o, 1 + o, -o + e), "center": (0.5 - e, -o, 0.5 + e, 1 + o)}.get(rv.get("dir", "left"))
                if start is None:
                    raise ValueError(f"layer {rec.lid}: reveal dir is left, right, up, down or center")
                k0 = {"time": key_time(min(max(t - rec.c0, 0), rec.dur), rec.dur), "path": rect_path(*start)}
                ease = plan.ease(rv.get("ease", "out"))
                if ease:
                    k0["curve"] = ease
                k1 = {"time": key_time(min(max(t + d - rec.c0, 0), rec.dur), rec.dur), "path": rect_path(-o, -o, 1 + o, 1 + o)}
                rec.extra["pen_mask"] = {"keys": reveal_steps(plan, rec, rv, s0) if rv.get("steps") else [k0, k1], "feather": rv.get("feather", 0.02)}
        if "adjust" in L.get("set", {}) and not rec.bg:
            plan.warn.append(f"{rec.lid}: clip \"adjust\" paints the transparent area of a PNG black (caps L11); "
                             f"use it on full-frame opaque clips only, or grade with look.lut")


def bake_counter(plan, parts, tpl):
    """Counter parts: per-frame keys of every keyed channel, sampled from the whole-range template layer
    (so in/keys/out run continuously across the value swaps). Origin left/right offsets are kept per part."""
    F = plan.F
    for rec in parts:
        f0, f1 = round(rec.c0 * F), round(rec.c1 * F)
        chk = {}
        if rec.L.get("_ctr", {}).get("own"):     # layerfx pieces: own motion (rise, grow, roll) + the group's motion
            if not tpl.chk:
                continue
            for ch in set(tpl.chk) | set(rec.chk):
                mul = ch in ("scale", "opacity", "stretch_x", "stretch_y")
                tb = tpl.base_vals.get(ch, 1.0 if mul else 0.0)
                rb = rec.base_vals.get(ch, 1.0 if mul else 0.0)
                vals = []
                for f in range(f0, f1 + 1):
                    t = f / F
                    own = rec.val(ch, t) if ch in rec.chk else rb
                    if ch not in tpl.chk:
                        g = own
                    elif mul:
                        g = own * (tpl.val(ch, t) / tb if tb else 1.0)
                    else:
                        g = own + tpl.val(ch, t) - tb
                    vals.append((t, g))
                if max(v for _, v in vals) - min(v for _, v in vals) < 1e-9:
                    vals = [vals[0], vals[-1]] if len(vals) > 1 else vals
                chk[ch] = [[t, v, None] for t, v in vals]
            rec.chk = chk
            rec.segrows = sorted(set(rec.segrows) | set(tpl.segrows))
            continue
        for ch in tpl.chk:
            off = rec.rest.get(ch, 0.0) - tpl.rest.get(ch, 0.0) if ch in ("position_x", "position_y") else 0.0
            vals = [(f / F, tpl.val(ch, f / F) + off) for f in range(f0, f1 + 1)]
            if max(v for _, v in vals) - min(v for _, v in vals) < 1e-9:
                vals = [vals[0], vals[-1]] if len(vals) > 1 else vals
            chk[ch] = [[t, v, None] for t, v in vals]
        rec.chk = chk
        rec.segs, rec.segrows = tpl.segs, tpl.segrows


def blur_motion(plan, rec, nulls):
    """"blur_motion": true -> the layer's position keys move onto an auto null (baked per frame, linear), so
    AstraCut's shutter (camera/null motion only, 5 samples) blurs the move. The layer keeps its rest position."""
    chs = [c for c in ("position_x", "position_y", "position_z") if c in rec.chk]
    if not chs:
        return
    if rec.screen:
        plan.warn.append(f"{rec.lid}: blur_motion is not available on screen layers - ignored")
        return
    F = plan.F
    f0, f1 = round(rec.c0 * F), round(rec.c1 * F)
    base = {c: rec.base_vals.get(c, 0.0) for c in ("position_x", "position_y", "position_z")}
    keys = []
    for f in range(f0, f1 + 1):
        t = f / F
        dv = {c: rec.val(c, t) - base[c] for c in ("position_x", "position_y", "position_z")}
        keys.append({"time": round(t, 6), "zoom": 1, "x": round(dv["position_x"], 7) + 0.0, "y": round(dv["position_y"], 7) + 0.0,
                     "rotation": 0, "z": round(dv["position_z"] / 4.5, 7) + 0.0})
    for c in chs:
        rec.chk.pop(c)
    name = f"{rec.lid}/motion"
    pose = {k: keys[0][k] for k in ("zoom", "x", "y", "rotation", "z")}
    pose["keys"] = keys
    nulls[name] = {"name": f"{rec.lid} motion", "pose": pose, "_parent": rec.rig}
    rec.rig = name
    rec.motion_null = name


# ---- after the camera: sweeps, frame effects, checks
def quad_box(plan, rec, f):
    pts = layer_quad(plan, rec, f)[0]
    if not pts:
        return None
    xs, ys = [p[0] + plan.W / 2 for p in pts], [p[1] + plan.H / 2 for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def layer_sweeps(plan, recs):
    """"sweep": {t, dur: 40f, angle: 20, width: 12, intensity: 0.35, mode} (or a list): one light band across the
    layer, default 10f after its entrance lands. width = band width in % of the layer's on-screen width; angle = band
    lean (deg, + = top leans right). mode "builtin" = LightSweep with center_x keys (% of the clip's own picture,
    smoothstep), default for shape / png / text; "glsl" = time-driven custom shader (default for ui parts: it lights
    only opaque pixels, so a ui drop shadow stays dark); glass cards sweep their frosted copy."""
    F, W, H = plan.F, plan.W, plan.H
    by = {r.lid: r for r in recs}
    for rec in recs:
        sw = rec.L.get("sweep")
        if not sw or rec.aux:
            continue
        for sp in (sw if isinstance(sw, list) else [sw]):
            sp = {} if sp is True else dict(sp)
            ends = [s[0] + s[1] for s in rec.segs if s[5] in ("in", "in-fade")]
            t = rec.L["_shot"]["_t0"] + plan.t(sp["t"]) if "t" in sp else (max(ends) if ends else rec.c0) + 10 / F
            d = plan.t(sp.get("dur", "40f"))
            if t + d > rec.c1 + 1e-6:
                plan.warn.append(f"{rec.lid}: sweep at {t:.2f}s runs past the clip end ({rec.c1:.2f}s)")
            ang, width, inten = sp.get("angle", 20), sp.get("width", 12), sp.get("intensity", 0.35)
            nx, ny = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            g = rec.L.get("_glass")
            target, lo, hi, lift = rec, 0.85, 0.98, 0.0
            mode = sp.get("mode") or ("glsl" if ("ui" in rec.L or g) else "builtin")
            if g and g.get("copy") in by:
                target, lo, hi, mode = by[g["copy"]], 0.0, 0.001, "glsl"
            elif g:
                lo, hi, lift = 0.02, 0.06, 1.0
            if mode == "builtin":
                sw_ = (rec.wsize[0] * rec.comp) if rec.wsize else 200.0
                sh_ = (rec.wsize[1] * rec.comp) if rec.wsize else 100.0
                hw = width / 100 * sw_ / 2
                mar = 100 * ((sh_ / 2) * abs(ny) + hw) / max(abs(nx), 0.2) / sw_
                add_vfx(target, "hold", "sweep", vblock({"Builtin": "LightSweep"}, target.dur, values={
                    "direction": [ang], "edge_intensity": [0], "sweep_intensity": [round(inten * 400, 1)], "width": [round(2 * hw, 2)],
                    "center_y": [50]}, keyframes={"center_x": clip_keys(target, [(t, round(-mar, 2)), (t + d, round(100 + mar, 2))])}))
                continue
            ba, bb = quad_box(plan, rec, plan.fr(t)), quad_box(plan, rec, plan.fr(t + d))
            if not ba or not bb:
                plan.warn.append(f"{rec.lid}: sweep skipped (layer behind the eye at the sweep)")
                continue
            hw = width / 100 * (ba[2] - ba[0]) / 2
            mar = lambda b: ((b[3] - b[1]) / 2 * abs(ny) + hw) / max(abs(nx), 0.2)   # noqa: E731
            vals = {"x0": ba[0] - mar(ba), "x1": bb[2] + mar(bb), "cy": (ba[1] + ba[3] + bb[1] + bb[3]) / 4, "nx": nx, "ny": ny,
                    "hw": max(hw, 1.0), "delay": t - target.c0, "dur": d, "gain": inten, "lo": lo, "hi": hi, "lift": lift,
                    "cw": W, "chh": H}
            add_vfx(target, "hold", "sweep", vblock(custom(GLSL_SWEEP, "sweep"), target.dur,
                                                    values={k: [round(v, 4)] for k, v in vals.items()}))


def cam_corner_speed(plan):
    """numpy array, one value per global frame f (0 .. end-1): the composed camera's fastest-frame-corner speed from
    f-1 to f in %W/s (gap/cam definition: zoom = log scale x 57.3, pan %W, roll 1 %W per degree; a similarity fitted
    on a 9x5 screen grid, so tilts count by their screen motion). NaN on frame 0 and on cut frames (shot starts, raw
    "cut" keys). Plan-exact (CameraModel.value), no rendering; needs compile_plan first. camlib.screen_motion(plan)
    has the components (zoom, panx, pany, roll)."""
    return camlib.screen_motion(plan)["corner"]


def cam_flow(plan):
    """Per frame f (from f-1): (median image speed px/f, unit direction (ux, uy), directional?) of the camera,
    measured on a 5x3 grid of the z=0 world plane. A shot's first frame copies the next frame (cut jump)."""
    cam, geo = plan.cam, plan.geo
    end = max([s["f1"] for s in cam.shots] + [0])
    cuts = {s["f0"] for s in cam.shots}
    pts = [np.array([x * geo.hx, y * geo.hy, 0.0, 1.0]) for x in (-0.8, -0.4, 0, 0.4, 0.8) for y in (-0.6, 0, 0.6)]

    def proj(f):
        v = cam.emitted(f)
        Vm = geo.view(v, parent_w=cam.parent_w(f))
        K = (v["zoom"] if cam.zoom_used else 1.0) * geo.F * geo.hz
        out = []
        for P in pts:
            e = Vm @ P
            out.append(e[:2] * K / e[2] if e[2] > 1e-6 else None)
        return out
    P = [proj(f) for f in range(end + 1)]
    flow = [(0.0, (1.0, 0.0), False)] * (end + 1)
    for f in range(1, end + 1):
        ds = [b - a for a, b in zip(P[f - 1], P[f]) if a is not None and b is not None]
        if not ds:
            continue
        mags = [float(np.hypot(*d)) for d in ds]
        m = float(np.median(mags))
        mean = np.mean(ds, axis=0)
        mn = float(np.hypot(*mean))
        flow[f] = (m, (mean[0] / mn, mean[1] / mn) if mn > 1e-9 else (1.0, 0.0), mn >= 0.7 * m)
    for f in sorted(cuts):
        if 0 < f < end:
            flow[f] = flow[f + 1]
    if len(flow) > 1:
        flow[0] = flow[1]
    return flow


def whip_windows(plan, n=6, cap=20, thr=None):
    """Fast camera moves: runs of frames above thr px/f (default GHOST_TEXT_PX, 16 px/f at 1920), split at a cut
    where the direction turns. A window covers the run's frames at or above the text ghost speed (where the
    5-sample shutter shows striped copies on thin strokes), at least the n fastest frames around the peak, at most
    cap frames (the slowest ends are dropped first)."""
    flow = cam_flow(plan)
    ghost = GHOST_TEXT_PX * plan.W / 1920
    thr = thr if thr is not None else ghost
    cuts = sorted({s["f0"] for s in plan.cam.shots})
    runs = []
    for a, b in runs_of([f for f, (m, _, _) in enumerate(flow) if m >= thr]):
        st = a
        for c in (x for x in cuts if a < x <= b):
            d0, d1 = flow[c - 1][1], flow[c][1]
            if d0[0] * d1[0] + d0[1] * d1[1] < 0.7:
                runs.append((st, c - 1))
                st = c
        runs.append((st, b))
    out = []
    for a, b in runs:
        pk = max(range(a, b + 1), key=lambda f: flow[f][0])
        hot = [f for f in range(a, b + 1) if flow[f][0] >= ghost]
        lo, hi = (min(hot), max(hot)) if hot else (pk, pk)
        while hi - lo + 1 < n and (lo > a or hi < b):
            if hi < b and (lo <= a or flow[hi + 1][0] >= flow[lo - 1][0]):
                hi += 1
            else:
                lo -= 1
        while hi - lo + 1 > cap:
            if lo < pk and (hi <= pk or flow[lo][0] <= flow[hi][0]):
                lo += 1
            else:
                hi -= 1
        out.append({"f0": lo, "f1": hi, "pk": pk, "speed": flow[pk][0], "dir": (float(flow[pk][1][0]), float(flow[pk][1][1])),
                    "directional": bool(flow[pk][2]), "flow": {f: flow[f][0] for f in range(lo, hi + 1)}})
    return out


def look_lut(plan, spec, render):
    """look.lut -> (table path, block strength). "file.png" | {"table": path, "strength"} | {"look": name or dict,
    "strength", lift/gamma/gain/sat/contrast/temp/tint/sh/hi} (generated with ui.make_lut, 512x512)."""
    if isinstance(spec, str):
        spec = {"table": spec}
    if "table" in spec:
        p = os.path.abspath(os.path.join(os.path.dirname(plan.path), spec["table"]))
        return p, spec.get("strength", 1.0)
    look = spec.get("look", "neutral")
    over = {k: spec[k] for k in ("lift", "gamma", "gain", "sat", "contrast", "temp", "tint", "sh", "hi") if k in spec}
    name = re.sub(r"[^\w.-]", "_", look if isinstance(look, str) else "custom")
    p = os.path.join(plan.assets, f"_lut_{name}_{spec.get('strength', 1.0)}.png")
    if render:
        ui.make_lut(look, spec.get("strength", 1.0), **over).save(p)
    return p, 1.0


def look_effects(plan, recs, render=True):
    """Plan "look" -> /effects blocks (whole frame, in this order): glass backdrop blurs, edge_blur, whip_blur, ca,
    glow, lut, vignette, grain. Values with ids/track refs are resolved by execute()."""
    lk = plan.p.get("look") or {}
    F, W, H = plan.F, plan.W, plan.H
    end = max([s["f1"] for s in plan.cam.shots] + [0])
    T = end / F
    fx = []
    for rec in recs:
        g = rec.L.get("_glass")
        if g and g["mode"] == "backdrop":
            r = plan._res.get(rec.lid) or {}
            if rec.kind == "shape":
                pts = rec.L["shape"]["path"]
            else:
                dw, dh = r.get("disp") or [1, 1]
                spec, sz = rec.L.get("ui", {}), rec.L.get("size", 1.0)
                pad = r.get("pad")
                if pad is None:
                    pad = (dw - spec.get("w", dw / sz) * sz) / 2
                rad = spec.get("radius", spec.get("h", 0) / 2 if spec.get("type") == "pill" else 24) * sz
                pts = rrect_points(pad / dw, pad / dh, 1 - pad / dw, 1 - pad / dh, rad / dw, rad / dh)
            fx.append(vblock({"Builtin": "Blur"}, rec.dur, rec.c0, blur_s(plan, g["blur"] * 1920 / W / 24),
                             above=f"@track:{g['src']}", pen_clip=f"@clip:{rec.lid}",
                             pen_mask={"keys": [{"time": 0, "path": {"points": pts, "closed": True}}], "feather": 0}))
    eb = lk.get("edge_blur")
    if eb:
        eb = {} if eb is True else ({"strength": eb} if isinstance(eb, (int, float)) else dict(eb))
        mask = dict(EDGE_MASK, **{k: eb[k] for k in ("size", "feather") if k in eb})
        fx.append(vblock({"Builtin": "Blur"}, T, 0.0, blur_s(plan, eb.get("strength", 0.4)), mask=mask))
    wins = whip_windows(plan) if (lk.get("whip_blur") or lk.get("ca")) and plan.cam_live else []
    if (lk.get("whip_blur") or (isinstance(lk.get("ca"), dict) and lk["ca"].get("on", "whips") == "whips")) and not plan.cam_live:
        plan.warn.append("look: whip_blur / ca on whips need a moving camera (layer_camera on) - skipped")
    wb = lk.get("whip_blur")
    if wb:
        wb = {} if wb is True else dict(wb)
        sh = max(plan.lens.get("shutter", 0), 180)
        for w in wins:
            if not w["directional"]:
                continue
            reach = w["speed"] * sh / 360 * wb.get("amount", 1.0)
            st = max((w["f0"] - 0.5) / F, 0.0)     # a window at f0 would start before 0 (invalid effect time range)
            ks = [{"time": round(f / F - st, 6), "value": round(min(w["flow"][f] / w["speed"], 1.0), 4)} for f in range(w["f0"], w["f1"] + 1)]
            fx.append(vblock(custom(GLSL_DIRBLUR, "whip blur"), min((w["f1"] + 0.5) / F, T) - st, st,
                             values={"dx": [round(w["dir"][0] * reach / W, 5)], "dy": [round(w["dir"][1] * reach / H, 5)]},
                             keyframes={"strength": ks}))
    ca = lk.get("ca")
    if ca:
        ca = {} if ca is True else ({"px": ca} if isinstance(ca, (int, float)) else dict(ca))   # bool before int
        amount = round(ca.get("px", 3) / 1920, 6)        # px at the frame edge, at 1920 wide
        if ca.get("on", "whips") == "always":
            fx.append(vblock(custom(GLSL_CA, "chromatic aberration"), T, 0.0, values={"amount": [amount]}))
        else:
            for w in wins:
                a, b = max(w["f0"] - 2, 0), min(w["f1"] + 2, end)
                st = max((a - 0.5) / F, 0.0)
                ks = [{"time": round(f / F - st, 6), "value": round(min(w["flow"].get(f, 0.0) / w["speed"], 1.0), 4)} for f in range(a, b + 1)]
                fx.append(vblock(custom(GLSL_CA, "chromatic aberration"), min((b + 0.5) / F, T) - st, st, values={"amount": [amount]},
                                 keyframes={"strength": ks}))
    gl = lk.get("glow")
    if gl and not (isinstance(gl, dict) and gl.get("layers")):
        gl = {} if gl is True else ({"exposure": gl} if isinstance(gl, (int, float)) else dict(gl))
        ex = gl.get("exposure", 0.3)
        if ex > 0.4:
            plan.warn.append(f"look.glow exposure {ex} > 0.4 blows saturated fills to white (caps L5); clamped to 0.4")
            ex = 0.4
        fx.append(vblock({"Builtin": "Glow"}, T, 0.0, values={"exposure": [ex], "radius": [round(gl.get("radius", 85 * W / 1920), 2)],
                                                             "threshold": [gl.get("threshold", 65)]}))
    lut = lk.get("lut")
    if lut:
        mode = lut.get("mode", "effects") if isinstance(lut, dict) else "effects"
        path, st = look_lut(plan, lut, render)
        if mode == "clip":
            for rec in recs:
                if rec.kind != "text" and not rec.aux:
                    rec.extra["look"] = {"name": os.path.splitext(os.path.basename(path))[0], "table": path, "strength": st}
        else:
            fx.append(vblock(custom(GLSL_LUT, "lut"), T, 0.0, st, pictures={"lut": path}))
    vg = lk.get("vignette")
    if vg:
        fx.append(vblock({"Builtin": "Vignette"}, T, 0.0, 0.45 if vg is True else (vg if isinstance(vg, (int, float)) else dict(vg).get("strength", 0.45))))
    gr = lk.get("grain")
    if gr:
        gr = {} if gr is True else ({"amount": gr} if isinstance(gr, (int, float)) else dict(gr))
        fps = gr.get("fps", 8)
        amt = gr.get("amount", 0.012)     # 0.012-0.015 kept motioncheck "soft" alive next to strong blur (templates);
        if fps:                            # 0.02 / 0.035 / 0.04 drove it to 0 (style.md 14.2, headline v1, demo v2 r1)
            fx.append(vblock(custom(GLSL_GRAIN, "grain"), T, 0.0, values={"amount": [amt], "rate": [fps]}))
        else:
            fx.append(vblock({"Builtin": "Grain"}, T, 0.0, gr.get("strength", round(min(amt * 6, 1.0), 3))))
    return fx


def look_checks(plan, recs):
    """Warnings: glass under camera z/yaw/pitch moves, blur_motion speed (ghosting) and shutter."""
    F, W = plan.F, plan.W
    cam = plan.cam
    for rec in recs:
        g = rec.L.get("_glass")
        if g:
            f0, f1 = round(rec.c0 * F), round(rec.c1 * F)
            vs = [cam.emitted(f) for f in range(f0, f1)]
            moves = [ch for ch, eps in (("z", 0.003), ("yaw", 0.3), ("pitch", 0.3)) if vs and max(v[ch] for v in vs) - min(v[ch] for v in vs) > eps]
            if moves and g["mode"] == "backdrop":
                plan.warn.append(f"{rec.lid}: glass \"backdrop\" under camera {'/'.join(moves)} moves: the blur mask drifts off the card "
                                 f"under layer_camera (caps L1); use mode \"matte\" or a flat shot")
            elif moves:
                plan.warn.append(f"{rec.lid}: glass in a shot with camera {'/'.join(moves)} moves: the frosted copy follows the background "
                                 f"plane (caps L2), but layers between the background and the card stay sharp behind the glass "
                                 f"and the blur does not change with depth; keep glass shots flat (2D) where possible")
        mn = getattr(rec, "motion_null", None)
        if mn:
            if not plan.lens.get("shutter"):
                plan.warn.append(f"{rec.lid}: blur_motion needs lens \"shutter\" (e.g. 180); AstraCut's default shutter is 0 (no blur)")
            peak, prev = 0.0, None
            for f in range(round(rec.c0 * F), round(rec.c1 * F)):
                b = quad_box(plan, rec, f)
                c = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) if b else None
                if c and prev:
                    peak = max(peak, math.hypot(c[0] - prev[0], c[1] - prev[1]))
                prev = c
            lim, lim2 = GHOST_TEXT_PX * W / 1920, GHOST_PX * W / 1920
            if peak > lim:
                plan.warn.append(f"{rec.lid}: blur_motion peak {peak:.0f} px/f > {lim:.0f} px/f: the 5-sample shutter shows striped "
                                 f"copies on thin strokes (text) above {lim:.0f} px/f and separate copies of any edge above "
                                 f"{lim2:.0f}; slow the move down or move the camera and use look.whip_blur")


def track_to_screen(plan, rec):
    """'screen': 'track' (ui cursors by default): the layer becomes a screen layer (parented to the null that follows the camera) whose
    position keys put its hotspot where its world track (own keys + rigs) projects through the camera on every frame.
    It keeps its on-screen size and angle while the camera pushes, rolls or whips (a world cursor would grow with
    the push). Keys are simplified to within 0.25 px; frames where another channel starts a curved segment keep a
    key on that frame and the next one, so the shared key curve only bends a 1-frame position segment."""
    geo, cam, F = plan.geo, plan.cam, plan.F
    f0, f1 = round(rec.c0 * F), round(rec.c1 * F)
    if (rec.rig is None or rec.rig in getattr(plan, "_ident_rigs", ())) and cam.parent is None and \
            all(cam.emitted(f) == CAM0 for f in range(f0, f1 + 1)):
        return   # identity camera over the whole clip: the world keys already are the screen keys
    hot = rec.hot or (0.0, 0.0)
    pts = []
    for f in range(f0, f1 + 1):
        t = f / F
        # tracked point: centre + the rest hotspot offset (not turned or scaled with the layer), so with a still
        # camera the keys equal the plain 2D keys and a press/turn of the cursor acts on screen exactly as in 2D
        P = rec.plane(t, geo)[0] + np.array([hot[0], hot[1], 0.0])
        Wl = plan.poser.world(rec.rig, t)
        if Wl is not None:
            P = (Wl @ np.append(P, 1.0))[:3]
        v = cam.emitted(f)
        q = geo.view(v, parent_w=cam.parent_w(f)) @ np.append(P, 1.0)
        K = v["zoom"] * geo.F * geo.hz
        k = geo.F / (geo.F - rec.val("position_z", t) / 4.5) * v["zoom"]   # screen layer at depth z: px per channel px
        sx, sy = K * q[0] / max(q[2], 1e-6), K * q[1] / max(q[2], 1e-6)
        pts.append((f, (sx / k - hot[0]) / geo.hx, (sy / k - hot[1]) / geo.hy))
    curved = set()
    for ch, lst in rec.chk.items():
        if ch in ("position_x", "position_y"):
            continue
        for i, (t, v, cv) in enumerate(lst[:-1]):
            if cv is not None:
                fr_ = round(t * F)
                curved |= {fr_, fr_ + 1}
    tol = 0.25
    keep = {0, len(pts) - 1} | {i for i, p in enumerate(pts) if p[0] in curved}

    def rdp(i, j):
        if j <= i + 1:
            return
        (fa, xa, ya), (fb, xb, yb) = pts[i], pts[j]
        worst, wi = 0.0, None
        for m in range(i + 1, j):
            u = (pts[m][0] - fa) / (fb - fa)
            d = math.hypot((xa + (xb - xa) * u - pts[m][1]) * geo.hx, (ya + (yb - ya) * u - pts[m][2]) * geo.hy)
            if d > worst:
                worst, wi = d, m
        if worst > tol:
            keep.add(wi)
            rdp(i, wi)
            rdp(wi, j)
    ks = sorted(keep)
    for i, j in zip(ks, ks[1:]):
        rdp(i, j)
    ks = sorted(keep)
    rec.chk["position_x"] = [[pts[i][0] / F, pts[i][1], None] for i in ks]
    rec.chk["position_y"] = [[pts[i][0] / F, pts[i][2], None] for i in ks]
    rec.base_vals["position_x"], rec.base_vals["position_y"] = pts[0][1], pts[0][2]
    rec.world_rig, rec.rig = rec.rig, None


def screen_nulls(plan, recs):
    """Screen layers sit on children of the camera dolly: "@camera.front" (overlays: cursor, caption) and
    "@camera.back" (bg plates). AstraCut draws layers in camera-depth order whenever layer_camera is on (model.rs
    depth_order: eye depth of the layer's parent axis at its z), so a screen layer left at the default eye distance
    goes BEHIND world content as soon as the camera pushes in (render-verified: the cursor vanished). Each child null
    moves its layers to a depth in front of (behind) every world layer on every frame and scales them by
    s = (F - z)/F about the frame centre, which cancels the perspective size change exactly: on screen the layers keep
    the plan layout, only the draw order changes."""
    geo, F, cam = plan.geo, plan.F, plan.cam
    hz, Fl = geo.hz, geo.F
    world = [r for r in recs if not r.screen]
    front = [r for r in recs if r.screen and not r.bg]
    back = [r for r in recs if r.screen and r.bg]
    if not (front or back):
        return {}
    dmin, dmax = float("inf"), -float("inf")
    for r in world:
        for f in range(round(r.c0 * F), round(r.c1 * F)):
            t = f / F
            if r.val("opacity", t) <= 0.01:
                continue
            v = cam.emitted(f)
            Vm = geo.view(v, parent_w=cam.parent_w(f), layer_w=plan.poser.world(r.rig, t))
            d = (Vm @ np.array([0.0, 0.0, -r.val("position_z", t) * hz / 4.5, 1.0]))[2] / hz
            dmin, dmax = min(dmin, d), max(dmax, d)
    out = {}
    if front:
        zz = max(-min(r.val("position_z", r.c0) for r in front) / 4.5, 0.0)
        zc = max(0.02 * Fl, Fl - dmin + zz + 0.02 * Fl) if dmin < float("inf") else 0.02 * Fl
        if zc > 0.9 * Fl:
            plan.warn.append(f"screen overlays ({', '.join(r.lid for r in front)}) cannot be drawn in front of every world layer: "
                             f"world content comes to {dmin / Fl * 100:.0f}% of the eye distance; push less or keep near layers out of frame")
            zc = 0.9 * Fl
        out[CAM_FRONT] = {"name": "Screen overlays", "_parent": CAM_DOLLY,
                          "pose": {"zoom": round((Fl - zc) / Fl, 7), "x": 0, "y": 0, "rotation": 0, "z": round(zc, 7)}}
        plan.info.append(f"screen overlays on {CAM_FRONT}: depth {zc / Fl * 100:.0f}% of the eye distance nearer, scale x{(Fl - zc) / Fl:.3f} "
                         f"(keeps them above world layers in AstraCut's depth order)")
    if back:
        zz = min(-max(r.val("position_z", r.c0) for r in back) / 4.5, 0.0)
        zb = min(-0.02 * Fl, Fl - dmax + zz - 0.02 * Fl) if dmax > -float("inf") else -0.02 * Fl
        out[CAM_BACK] = {"name": "Screen plates", "_parent": CAM_DOLLY,
                         "pose": {"zoom": round((Fl - zb) / Fl, 7), "x": 0, "y": 0, "rotation": 0, "z": round(zb, 7)}}
    return out


def coverage_need(plan, rec):
    """Largest scale factor a background needs so its plane covers the frame on every frame it is shown
    (every frame: an exit whip covers half the frame in its last 2 frames)."""
    need = 0.0
    for f in range(round(rec.c0 * plan.F), round(rec.c1 * plan.F)):
        need = max(need, cover_factor(plan, rec, f))
    return need


def layer_view(plan, rec, f):
    t = f / plan.F
    v = plan.cam.emitted(f)
    if rec.screen:     # screen layer; a HUD rig's pose applies in screen space ("Screen overlays" cancels its depth)
        V = plan.geo.view(v, screen=True)
        if rec.rig:
            V = V @ plan.poser.world(rec.rig, t)
        return V, (v["zoom"] if plan.cam.zoom_used else 1.0)
    return plan.geo.view(v, parent_w=plan.cam.parent_w(f), layer_w=plan.poser.world(rec.rig, t)), v["zoom"]


def cover_factor(plan, rec, f):
    """Scale factor (about the layer centre) the layer needs to cover the frame at frame f (inf: cannot)."""
    geo = plan.geo
    P0, eu, ev, w, h = rec.plane(f / plan.F, geo)
    if w <= 0 or h <= 0:
        return 0.0
    Vm, zoom = layer_view(plan, rec, f)
    Hm = geo.plane_h(Vm, P0, eu, ev, zoom)
    try:
        Hi = np.linalg.inv(Hm)
    except np.linalg.LinAlgError:
        return float("inf")
    need = 0.0
    for cx in (-geo.hx, geo.hx):
        for cy in (-geo.hy, geo.hy):
            u, vv, s = Hi @ np.array([cx, cy, 1.0])
            if s <= 1e-12:
                return float("inf")
            need = max(need, abs(u / s) / (w / 2), abs(vv / s) / (h / 2))
    return need


def layer_quad(plan, rec, f):
    """Screen quad (offsets from the centre) of the layer at frame f and the eye depth of its centre;
    quad None when any corner is behind the eye."""
    geo = plan.geo
    P0, eu, ev, w, h = rec.plane(f / plan.F, geo)
    Vm, zoom = layer_view(plan, rec, f)
    Hm = geo.plane_h(Vm, P0, eu, ev, zoom)
    zc = Hm[2, 2]
    pts = []
    for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        q = Hm @ np.array([su * w / 2, sv * h / 2, 1.0])
        if q[2] <= 1e-9:
            return None, zc, Hm
        pts.append((q[0] / q[2], q[1] / q[2]))
    return pts, zc, Hm


def content_quad(plan, rec, f, Hm):
    """Screen quad of the layer's content box: the PNG quad minus its transparent pad (rec.padf)."""
    _, _, _, w, h = rec.plane(f / plan.F, plan.geo)
    fx, fy = getattr(rec, "padf", (0.0, 0.0))
    pts = []
    for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        q = Hm @ np.array([su * w / 2 * (1 - fx), sv * h / 2 * (1 - fy), 1.0])
        pts.append((q[0] / q[2], q[1] / q[2]) if q[2] > 1e-9 else (0.0, 0.0))
    return pts


# ---------------------------------------------------------------- check: geometry, motion budget, rules
def visible_area(plan, pts):
    """Share of the frame covered by the bbox of the quad (clipped)."""
    hx, hy = plan.W / 2, plan.H / 2
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1 = max(min(xs), -hx), min(max(xs), hx)
    y0, y1 = max(min(ys), -hy), min(max(ys), hy)
    if x1 <= x0 or y1 <= y0:
        return 0.0
    return (x1 - x0) * (y1 - y0) / (plan.W * plan.H)


def runs_of(frames):
    out = []
    for f in sorted(frames):
        if out and f == out[-1][1] + 1:
            out[-1][1] = f
        else:
            out.append([f, f])
    return out


def geometry_checks(plan):
    """Per-frame geometry (camera keys as emitted): dead frames and flashes at cuts (every frame), vanish,
    background coverage, read/end-card margin and read cap height (every 2nd frame)."""
    F, W, H = plan.F, plan.W, plan.H
    cam = plan.cam
    warn = []
    end = max([s["f1"] for s in cam.shots] + [0])
    cuts = sorted({s["f0"] for s in cam.shots if s["f0"] > 0})
    content = [r for r in plan.recs if not r.bg and not r.glow and r.wsize]
    vis = {r.lid: set() for r in content}
    seen = [0] * (end + 1)
    for r in content:
        for f in range(round(r.c0 * F), min(round(r.c1 * F), end + 1)):
            t = f / F
            if r.val("opacity", t) < 0.1:
                continue
            pts, zc, _ = layer_quad(plan, r, f)
            if pts is None or zc <= 0:
                continue
            if visible_area(plan, pts) >= 0.002:
                vis[r.lid].add(f)
                seen[f] += 1
    for a, b in runs_of([f for f in range(end) if seen[f] == 0]):
        n60 = (b - a + 1) * 60 / F       # a short empty ground is a breath; good films stay under 18f
        if n60 <= 18 or b >= end - 1 and a > 0.5 * end:
            continue
        warn.append(f"dead frame{'s' if b > a else ''} f{a}{'-f' + str(b) if b > a else ''}: no content layer visible "
                    f"(opacity >= 0.1, on screen). Carry something through the cut (\"join\"), or start the first part closer to it")
    for r in content:
        for a, b in runs_of(vis[r.lid]):
            if b - a + 1 <= 2 and any(abs(a - c) <= 3 or abs(b - c) <= 3 for c in cuts) and round(r.c1 * F) - round(r.c0 * F) > 3:
                warn.append(f"{r.lid}: visible only f{a}-f{b} next to a cut (1-2 frame flash)")
    warn += depth_order_checks(plan, content, end)
    macro_frames = {}
    for sh in cam.shots:
        fr = set()
        for (a, b) in sh["macros"]:
            fr |= set(range(a, b + 1))
        macro_frames[sh["id"]] = fr
    m = MARGIN * W / 1920
    for r in plan.recs:
        if not r.wsize:
            continue
        f0, f1 = round(r.c0 * F), round(r.c1 * F)
        vanish, cover, margin, caps = [], 0.0, [], []
        lock_read = [(a, b) for sh in cam.shots if sh["id"] == r.sid for (a, b, why) in sh["locks"] if why == "read"]
        moving_in_out = [(a, b) for (a, b, kd) in getattr(r, "segrows", []) if kd in ("in", "out", "in-fade", "out-fade")]
        for f in range(f0, f1, 1 if r.bg else 2):
            t = f / F
            op = r.val("opacity", t)
            if op < 0.05:
                continue
            pts, zc, Hm = layer_quad(plan, r, f)
            if zc <= 0.05 * plan.geo.F * plan.geo.hz and not r.screen:
                vanish.append(f)
                continue
            if r.bg:
                cover = max(cover, cover_factor(plan, r, f) / r.scale_mul)
            settled = (op >= 0.9 and f not in macro_frames.get(r.sid, ()) and f - f0 >= 6 and f1 - f >= 6
                       and not any(a <= f <= b for a, b in moving_in_out))     # the layer's own entrance / exit
            if pts and settled and (r.read or r.endcard):
                cq = content_quad(plan, r, f, Hm)       # the card box without its shadow / glow pad
                xs, ys = [p[0] for p in cq], [p[1] for p in cq]
                over = max(-plan.W / 2 + m - min(xs), max(xs) - (plan.W / 2 - m), -plan.H / 2 + m - min(ys), max(ys) - (plan.H / 2 - m))
                if over > 0.5:
                    margin.append((f, over))
            if r.read and r.cap and settled and (not lock_read or any(a <= f < b for a, b in lock_read)):
                caps.append(r.cap * (r.val("scale", t) / (r.base_vals.get("scale", 1.0) or 1.0)) * screen_scale(Hm) / H)
        if vanish:
            a, b = vanish[0], vanish[-1]
            warn.append(f"{r.lid}: passes the eye / vanishes f{a}-f{b} (z/4.5 >= F(1-p); keep near layers under 4.5*F*(1-p_max))")
        if r.bg and cover > 1.0 + 1e-3:
            warn.append(f"{r.lid}: background does not cover the frame (needs scale x{cover:.2f} of its rest size on the worst frame); "
                        f"drop \"scale\" for auto scale, scale it up, or make it \"screen\": true")
        if margin:
            f, over = max(margin, key=lambda x: x[1])
            warn.append(f"{r.lid}: {'read text' if r.read else 'end-card lockup'} reaches {over:.0f}px past the {m:.0f}px safe margin "
                        f"(worst f{f}, {len(margin)} sampled frames outside enter/exit/whip moves)")
        if caps:
            med = float(np.median(caps))
            if med < READ_CAP:
                warn.append(f"{r.lid}: read text cap height {med * 100:.1f}%H on screen (median) < {READ_CAP * 100:.1f}%H; size it up or push closer")
    return warn


def draw_depth(plan, rec, f, Vm=None):
    """AstraCut's sort depth of a world layer (motion.rs depth): the eye depth of the layer's origin on its parent
    chain at its own position_z, ignoring its own x/y and tilt. Larger = farther = drawn first."""
    if Vm is None:
        Vm, _ = layer_view(plan, rec, f)
    zl = -rec.val("position_z", f / plan.F) * plan.geo.hz / 4.5
    return float(Vm[2] @ np.array([0.0, 0.0, zl, 1.0]))


def depth_order_checks(plan, content, end, step=3):
    """AstraCut draws world layers by draw_depth (model.rs depth_order: the eye depth of each layer's origin, ties keep
    the authored order), not per pixel. Where two world layers overlap on screen, the nearer one at the overlap (same
    depth: the later one) should be on top; pairs where AstraCut's order disagrees are reported once (a child on another
    rig than its tilted card sinks behind it; a layer slides over a nearer one after a rig move)."""
    F = plan.F
    idx = {id(r): i for i, r in enumerate(plan.recs)}
    world = [r for r in content if not r.screen and not getattr(r, "aux", False)]
    seen, out = set(), []
    for f in range(0, end, step):
        t = f / F
        now = []
        for r in world:
            if not (r.c0 * F - 1e-6 <= f < r.c1 * F - 1e-6) or r.val("opacity", t) < 0.3:
                continue
            pts, zc, Hm = layer_quad(plan, r, f)
            if pts is None or zc <= 0:
                continue
            try:
                Hi = np.linalg.inv(Hm)
            except np.linalg.LinAlgError:
                continue
            cq = content_quad(plan, r, f, Hm)
            xs, ys = [p[0] for p in cq], [p[1] for p in cq]
            _, _, _, w_, h_ = r.plane(t, plan.geo)
            fx_, fy_ = getattr(r, "padf", (0.0, 0.0))
            now.append((r, draw_depth(plan, r, f), Hi, (min(xs), min(ys), max(xs), max(ys)),
                        (w_ / 2 * (1 - fx_), h_ / 2 * (1 - fy_))))

        def inside(Hi_, half, x, y):      # screen point inside the layer's content rect (plane-local coordinates)
            q = Hi_ @ np.array([x, y, 1.0])
            return q[2] > 0 and abs(q[0] / q[2]) <= half[0] and abs(q[1] / q[2]) <= half[1]
        for i, (ra, da, Ha, ba, hfa) in enumerate(now):
            for rb, db, Hb, bb, hfb in now[i + 1:]:
                key = tuple(sorted((ra.lid, rb.lid)))
                if key in seen:
                    continue
                ix0, iy0, ix1, iy1 = max(ba[0], bb[0]), max(ba[1], bb[1]), min(ba[2], bb[2]), min(ba[3], bb[3])
                small = min((ba[2] - ba[0]) * (ba[3] - ba[1]), (bb[2] - bb[0]) * (bb[3] - bb[1]))
                if ix1 <= ix0 or iy1 <= iy0 or (ix1 - ix0) * (iy1 - iy0) < 0.2 * max(small, 1.0):
                    continue
                # the screen bboxes of tilted / rotated quads overlap more than the quads: keep the pair only when
                # >= 20 % of a 7x7 grid over the bbox intersection lies inside both content rects (integration v3:
                # exploded parts on a tilted card gave false 'should cover' WARNs from bbox-only overlaps)
                pin = [(x, y) for x in np.linspace(ix0, ix1, 7) for y in np.linspace(iy0, iy1, 7)
                       if inside(Ha, hfa, x, y) and inside(Hb, hfb, x, y)]
                if len(pin) < 10:
                    continue
                p = np.array([np.mean([q[0] for q in pin]), np.mean([q[1] for q in pin]), 1.0])
                qa, qb = Ha @ p, Hb @ p
                if qa[2] <= 0 or qb[2] <= 0:
                    continue
                za, zb = 1 / qa[2], 1 / qb[2]          # eye depth of each plane under the overlap centre
                later_b = idx[id(rb)] > idx[id(ra)]
                tol = 2e-4 * max(za, zb)
                want_b = zb < za - tol or (abs(za - zb) <= tol and later_b)      # b should be on top
                drawn_b = db < da - 1e-9 or (abs(da - db) <= 1e-9 and later_b)  # AstraCut draws b on top
                if want_b == drawn_b:
                    continue
                seen.add(key)
                top, low = (rb, ra) if want_b else (ra, rb)
                out.append(f"{top.lid} should cover {low.lid} where they overlap (f{f}) but AstraCut draws it behind: it sorts world layers "
                           f"by the depth of each layer's origin on its rig, not per pixel. Put both on the same rig, or raise "
                           f"{top.id}'s z by 0.02-0.05 (more for bigger tilts), or bake it into the card PNG")
    return out


def screen_scale(Hm):
    """Screen px per plane px at the plane origin (isotropic estimate)."""
    z = Hm[2, 2]
    jx = (Hm[:2, 0] * z - Hm[:2, 2] * Hm[2, 0]) / z ** 2
    jy = (Hm[:2, 1] * z - Hm[:2, 2] * Hm[2, 1]) / z ** 2
    return math.sqrt(abs(jx[0] * jy[1] - jx[1] * jy[0]))


def fit_sim(p, q):
    """Least-squares similarity q = [[a,-b],[b,a]] p + t (centred px). Returns a, b, tx, ty."""
    A = np.zeros((2 * len(p), 4)); y = np.zeros(2 * len(p))
    for i, ((px, py), (qx, qy)) in enumerate(zip(p, q)):
        A[2 * i] = (px, -py, 1, 0); y[2 * i] = qx
        A[2 * i + 1] = (py, px, 0, 1); y[2 * i + 1] = qy
    return np.linalg.lstsq(A, y, rcond=None)[0]


def frame_layers(plan, f, recs):
    """Visible layers at frame f in AstraCut's draw order (bottom first): [(rec, Hm, inverse Hm, half w, half h)].
    Order: screen plates, then world layers by draw_depth (far first, ties keep the authored order; model.rs
    depth_order), then screen overlays. Glows and nearly transparent layers do not count."""
    t = f / plan.F
    out = []
    for i, r in enumerate(recs):
        if not r.wsize or r.glow or not (r.c0 * plan.F - 1e-6 <= f < r.c1 * plan.F - 1e-6) or r.val("opacity", t) < 0.3:
            continue
        pts, zc, Hm = layer_quad(plan, r, f)
        if pts is None:
            continue
        _, _, _, w, h = r.plane(t, plan.geo)
        try:
            Hi = np.linalg.inv(Hm)
        except np.linalg.LinAlgError:
            continue
        key = (0, 0.0, i) if (r.screen and r.bg) else (2, 0.0, i) if r.screen else (1, -draw_depth(plan, r, f), i)
        out.append((key, r, Hm, Hi, w / 2, h / 2))
    out.sort(key=lambda x: x[0])
    return [x[1:] for x in out]


def fit_sim_robust(p, q, sig, w0=None):
    """Similarity fit with Cauchy IRLS (c = 2.385 sigma), like gap/cam gm.py: the dominant motion wins.
    w0: optional per-point texture weights (soft layers count less, as in gm.py's gradient-weighted fit)."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    A = np.zeros((2 * len(p), 4)); y = np.zeros(2 * len(p))
    A[0::2, 0], A[0::2, 1], A[0::2, 2] = p[:, 0], -p[:, 1], 1
    A[1::2, 0], A[1::2, 1], A[1::2, 3] = p[:, 1], p[:, 0], 1
    y[0::2], y[1::2] = q[:, 0], q[:, 1]
    base = np.ones(len(y)) if w0 is None else np.repeat(np.asarray(w0, float), 2)
    wts = base.copy()
    for _ in range(8):
        sol = np.linalg.lstsq(A * wts[:, None], y * wts, rcond=None)[0]
        r = (A @ sol - y).reshape(-1, 2)
        rr = np.hypot(r[:, 0], r[:, 1])
        c = 2.385 * max(sig, 1.4826 * float(np.median(rr)))
        wts = base * np.repeat(1 / np.sqrt(1 + (rr / c) ** 2), 2)
    return sol


def texture_weight(r):
    """Texture weight of a layer for the budget prediction: 0 flat ui bg, 0.1 soft (ui ribbon / bokeh, or a blur /
    DOF strength >= 0.15), 1 otherwise. gm.py weights pixels by gradient, so soft layers barely steer the fit."""
    if getattr(r, "flat", False):
        return 0.0
    ui_t = r.L.get("ui", {}).get("type") if isinstance(r.L.get("ui"), dict) else None
    b = r.L.get("blur")
    bmax = b if isinstance(b, (int, float)) else max([(k[1] if isinstance(k, (list, tuple)) else k.get("v", 0)) for k in b] or [0]) if b else 0
    if ui_t in ("ribbon", "bokeh") or bmax >= 0.15 or getattr(r, "dof", 0.0) >= 0.15:
        return 0.1
    return 1.0


def motion_budget(plan):
    """Predicted camera-motion measurement of the render, per shot and for the video. Each frame pair: a 16x9 grid
    of screen points; each point moves with the top visible layer under it (draw order of frame_layers, so a
    screen-locked plate reads as still and a far world background shows its parallax). Points carry texture_weight:
    a flat ui bg (no grid / wordmark / rays) is skipped and soft layers (ribbon, bokeh, blur / DOF >= 0.15) count
    0.1, as gm.py's gradient-weighted fit ignores flat areas; frames with fewer than 3 textured points count as
    still. A robust similarity fit
    (gm.py style) gives zoom %/s, pan %W/s and roll deg/s; 0.2 s moving mean; CLEAR / ANY / LOCKED thresholds and
    holds as gap/cam analyze.py and holds.py. Render-checked: measured CLEAR/LOCKED per shot equal these."""
    F, W, H = plan.F, plan.W, plan.H
    cam = plan.cam
    grid = [((i + 0.5) / 16 * W - W / 2, (j + 0.5) / 9 * H - H / 2) for i in range(16) for j in range(9)]
    corners = [(sx * W / 2, sy * H / 2) for sx in (-1, 1) for sy in (-1, 1)]
    win = max(3, round(0.2 * F)) // 2
    sig = W / 320.0
    shots, allc, alll, alla, allcorner, tot = [], 0, 0, 0, [], 0
    for sh in cam.shots:
        n = sh["f1"] - sh["f0"]
        if n < 3:
            continue
        recs = [r for r in plan.recs if r.c1 * F > sh["f0"] and r.c0 * F < sh["f1"]]
        lay = {f: frame_layers(plan, f, recs) for f in range(sh["f0"], sh["f1"])}
        rz, rx, ry, rr, rc = [], [], [], [], []
        for f in range(sh["f0"] + 1, sh["f1"]):
            now = {id(x[0]): x for x in lay[f]}
            src, dst, wsrc = [], [], []
            for gx, gy in grid:
                for r, Hm, Hi, hw, hh in reversed(lay[f - 1]):
                    u = Hi @ np.array([gx, gy, 1.0])
                    if u[2] <= 0 or abs(u[0] / u[2]) > hw or abs(u[1] / u[2]) > hh:
                        continue
                    tw = texture_weight(r)
                    if tw <= 0:
                        break
                    if id(r) in now:
                        q = now[id(r)][1] @ np.array([u[0] / u[2], u[1] / u[2], 1.0])
                        if q[2] > 0:
                            src.append((gx, gy)); dst.append((q[0] / q[2], q[1] / q[2])); wsrc.append(tw)
                    break
            if len(src) < 3:
                rz.append(0); rx.append(0); ry.append(0); rr.append(0); rc.append(0); continue
            a, b, tx, ty = fit_sim_robust(src, dst, sig, wsrc)
            rz.append(math.log(max(math.hypot(a, b), 1e-9)) * F * 100)
            rx.append(tx / W * 100 * F); ry.append(ty / W * 100 * F)
            rr.append(math.degrees(math.atan2(b, a)) * F)
            rc.append(max(math.hypot((a - 1) * cx - b * cy + tx, b * cx + (a - 1) * cy + ty) for cx, cy in corners) / W * 100 * F)

        def smooth(x):
            return [sum(x[max(0, i - win):i + win + 1]) / len(x[max(0, i - win):i + win + 1]) for i in range(len(x))]
        rz, rr, rc = smooth(rz), smooth(rr), smooth(rc)
        rp = [math.hypot(x, y) for x, y in zip(smooth(rx), smooth(ry))]
        clear = [abs(z) >= CLEAR["zoom"] or p >= CLEAR["pan"] or abs(r) >= CLEAR["rot"] for z, p, r in zip(rz, rp, rr)]
        anym = [abs(z) >= ANYM["zoom"] or p >= ANYM["pan"] or abs(r) >= ANYM["rot"] for z, p, r in zip(rz, rp, rr)]
        locked = [abs(z) < LOCKED["zoom"] and p < LOCKED["pan"] and abs(r) < LOCKED["rot"] for z, p, r in zip(rz, rp, rr)]
        m = len(clear)
        lockf = set()
        for (a, b, why) in sh["locks"]:
            lockf |= set(range(a, b + 1))
        holds = []
        i = 0
        while i < m:
            if not clear[i]:
                j = i
                while j + 1 < m and not clear[j + 1]:
                    j += 1
                fa, fb = sh["f0"] + 1 + i, sh["f0"] + 1 + j
                if (j - i + 1) / F >= BUDGET["hold"]:
                    tagged = sum(1 for f in range(fa, fb + 1) if f in lockf) >= 0.8 * (fb - fa + 1)
                    holds.append((fa, fb, tagged))
                i = j + 1
            else:
                i += 1
        st = {"id": sh["id"], "f0": sh["f0"], "f1": sh["f1"], "n": m, "clear": sum(clear) / m, "any": sum(anym) / m,
              "locked": sum(locked) / m, "corner_med": float(np.median(rc)), "corner_p90": float(np.percentile(rc, 90)),
              "holds": holds, "endcard": sh.get("endcard", False) or any(r.endcard for r in plan.recs if r.sid == sh["id"]),
              "clear_frames": [sh["f0"] + 1 + i for i in range(m) if clear[i]],
              "series": {"zoom": rz, "pan": rp, "roll": rr}}
        shots.append(st)
        allc += sum(clear); alll += sum(locked); alla += sum(anym); allcorner += rc; tot += m
    total = {"clear": allc / tot if tot else 0, "locked": alll / tot if tot else 0, "any": alla / tot if tot else 0,
             "corner_med": float(np.median(allcorner)) if allcorner else 0, "corner_p90": float(np.percentile(allcorner, 90)) if allcorner else 0,
             "hold_time": sum((b - a + 1) for s in shots for a, b, _ in s["holds"]) / F, "time": tot / F}
    return {"shots": shots, "total": total}


def budget_warnings(plan, bud):
    F = plan.F
    cam = plan.cam
    warn = []       # CLEAR / LOCKED / holds are printed as a report: a still camera needs no reason (floor 0-3 %W/s or none)
    # locks: the camera is still
    for sh in cam.shots:
        for (a, b, why) in sh["locks"]:
            moving = [m for m in cam.raw + sh["moves"] if m.kind != "step" and m.f0 < b and m.f1 > a and m.src not in ("drift", "floor", "carry")
                      and (m.f1 > a + 1)]
            if moving:
                warn.append(f"{sh['id']}: lock ({why}) f{a}-f{b} overlaps camera moves ({', '.join(sorted({m.src or 'key' for m in moving}))})")
    return warn


def palette_hook(plan):
    """Plan "palette": path to a palette.json / theme.json (palette.py extract / theme; relative to the plan file) ->
    palette.py check on this plan: a WARN per hex colour > dE2000 "palette_de" (default 12) from every reference swatch,
    unfilled source / mood, named generator palettes. No "palette" key -> nothing. Never raises."""
    ref = plan.p.get("palette")
    if not isinstance(ref, str) or not ref:
        return
    try:
        import palette as PAL
        path = ref if os.path.isabs(ref) else os.path.join(os.path.dirname(plan.path), ref)
        if not os.path.isfile(path):
            plan.warn.append(f"palette: {ref} not found (plan \"palette\" is a palette.json / theme.json path, "
                             f"relative to the plan file)")
            return
        body = {k: v for k, v in plan.p.items() if k not in ("palette", "palette_de")}   # the reference is not a colour
        warns, info = PAL.check(PAL.load_json(path), body, float(plan.p.get("palette_de", 12.0)))
        plan.warn += warns
        plan.info += [f"{s} ({os.path.basename(path)})" for s in info]
    except Exception as e:     # advisory, like the split proxy
        plan.info.append(f"palette check skipped ({type(e).__name__}: {e})")


def group_lines(msgs, head=""):
    """Repeated findings as one line: messages that differ only in names and numbers are printed once, with their count and the
    other names. The order is by size of the group (a pattern is worth more than a single case), first message kept."""
    name = re.compile(r"[A-Za-z][\w-]*(?:[./][\w-]+)+|'[^']*'")
    num = re.compile(r"[-+]?\d[\d.,]*")
    keys = {}
    for m in msgs:
        n = name.findall(m)
        k = num.sub("#", name.sub("@", m))
        keys.setdefault(re.sub(r"(?:@|#|f#)(?:, (?:@|#|f#))*", "@", k), []).append((m, n[0] if n else None))
    out = []
    for g in sorted(keys.values(), key=lambda g: -len(g)):
        if len(g) < 3:
            out += [m for m, _ in g]
            continue
        rest = list(dict.fromkeys(n for _, n in g[1:] if n and n != g[0][1]))
        out.append(f"{len(g)}x {g[0][0]}" + (f"  [also {', '.join(rest[:5])}{f' +{len(rest) - 5}' if len(rest) > 5 else ''}]" if rest else ""))
    return out


def check(plan, rows):
    F = plan.F
    print(f"canvas {plan.W}x{plan.H} @{F}fps   project {plan.project}")
    cur = None
    sidx = {s["id"]: i for i, s in enumerate(plan.p["shots"])}
    for (sid, lid, kind, c0, c1, segs, z) in sorted(rows, key=lambda r: (sidx[r[0]], r[2] == "sfx", r[3])):
        if sid != cur:
            sh = next(s for s in plan.p["shots"] if s["id"] == sid)
            print(f"\n== shot {sid}  f{plan.fr(sh['_t0'])}-f{plan.fr(sh['_t1'])} ({plan.fr(sh['_t1'] - sh['_t0'])}f)  {sh.get('intent', '')}")
            cur = sid
        seg = "  ".join(f"{tag}:f{a}-{b}" for a, b, tag in segs)
        print(f"  {lid:<16} {kind:<5} clip f{plan.fr(c0)}-f{plan.fr(c1)}  z{z:+.2f}  {seg}")
    # rules
    # assemble output: collapse stages (cross-fades) and travel clones are not entrances; assemble parts start in parallel
    # lanes on purpose (assemble validates its own steps / collision snap), so they skip the "N on one frame" rule
    pc = {(r.sid, r.id): r.piece for r in plan.recs if getattr(r, "piece", None)}
    not_entr = {k for k, pv in pc.items() if pv.get("kind") in ("stage", "plate") or str(pv.get("name", "")).endswith(".travel")}
    for sh in plan.p["shots"]:
        ent = [(min(a for a, b, tag in r[5] if tag in ("in", "in-fade")), (r[0], r[1])) for r in rows
               if r[0] == sh["id"] and r[2] != "sfx" and (r[0], r[1]) not in not_entr
               and any(tag in ("in", "in-fade") for a, b, tag in r[5])]
        # split units run on their own step; members of a rig that enters are one arrival
        rin = {f"{sh['id']}/{n}" for n, r in (sh.get("rigs") or {}).items() if isinstance(r, dict) and r.get("in")}
        units = {(r.sid, r.id) for r in plan.recs if "_word" in r.L or getattr(r, "component", None) in rin}
        starts = sorted(s for s, k in ent if k not in units and k not in pc)
        for a, b in zip(starts, starts[1:]):
            if 0 < b - a < 2:
                plan.warn.append(f"{sh['id']}: entrances {a}f and {b}f are 1 frame apart (use 2-6f staggers or start together)")
        same = {}
        for s, k in ent:
            if k in pc or k in units:
                continue
            same[s] = same.get(s, 0) + 1
        for s, n in same.items():
            if n > 3:
                plan.warn.append(f"{sh['id']}: {n} entrances start on f{s}; stagger them")
        nf = plan.fr(plan.t(sh["dur"]))
        last = sh is plan.p["shots"][-1]
        if not last and nf > 180 * F / 60 and not sh.get("long"):
            plan.info.append(f"{sh['id']}: shot is {nf}f; teaser shots average 96-120f. Fine for one thought with a rest; two thoughts are "
                             f"two shots (\"long\": the reason)")
    cam = plan.cam
    if cam is not None:
        mode = (("one camera, own keys on /camera" + (f", rides rig {cam.parent}" if cam.parent else "")) if plan.cam_live
                else ("/camera (layer_camera off)" if not plan.lens.get("layer_camera", True) else "static"))
        print(f"\n== camera  {mode}, focal {plan.focal * 72:.0f}mm, {len(cam.keys)} keys")
        for sh in cam.shots:
            lines = sorted(sh["log"])
            if lines:
                print(f"  {sh['id']}")
                for a, b, txt in lines:
                    print(f"    f{a}-f{b}  {txt}")
        bud = motion_budget(plan)
        plan.budget = bud
        print("\n== motion budget  (predicted whole-frame measurement: top visible layer per point, robust fit, 0.2 s mean; "
              "CLEAR >= 4.5%/s zoom | 3%W/s pan | 3deg/s roll)")
        print(f"  {'shot':<10} {'frames':<12} {'CLEAR':>6} {'ANY':>5} {'LOCKED':>7}  corner med/p90 %W/s  holds >= {BUDGET['hold']}s")
        for s in bud["shots"]:
            hs = ", ".join(f"f{a}-{b}{'' if tg else ' untagged'}" for a, b, tg in s["holds"]) or "-"
            print(f"  {s['id']:<10} f{s['f0']}-f{s['f1']:<7} {s['clear'] * 100:5.0f}% {s['any'] * 100:4.0f}% {s['locked'] * 100:6.0f}%  "
                  f"{s['corner_med']:7.1f} / {s['corner_p90']:6.1f}       {hs}{'  [end card]' if s['endcard'] else ''}")
        tt = bud["total"]
        print(f"  {'video':<10} {'':<12} {tt['clear'] * 100:5.0f}% {tt['any'] * 100:4.0f}% {tt['locked'] * 100:6.0f}%  "
              f"{tt['corner_med']:7.1f} / {tt['corner_p90']:6.1f}       holds {tt['hold_time']:.2f}s of {tt['time']:.2f}s")
        print("  report only: a still camera is a choice; what is checked is speed at a build (cam over build), at a click (B13) and the "
              "shape of the moves (B6)")
        plan.warn += budget_warnings(plan, bud)
        plan.warn += camlib.camera_checks(plan, bud)    # camera v3: C-1..C-13, C-16 on the composed camera (FAIL lines too)
        plan.warn += geometry_checks(plan)
    __import__("splitproxy").check_hook(plan)     # split proxy + piece / layer / cost checks (splitproxy.py; never raises)
    # Disney 12 -> UI checks P-* (principles.py; never raises); --principles prints the per-shot table
    __import__("principles").check_hook(plan, table=getattr(plan, "show_principles", False))
    if plan.p.get("motion_version") is None:
        plan.info.append("motion_version not set: 5 (lengths by role, no springs, split words); 3 or 4 keep the keys of an older plan")
    if getattr(plan, "slot_fades", 0):
        plan.warn.append(f"{plan.slot_fades} fade(s) start 2 ms after their move: the editor rounds keys to frames and drops them, so the layer "
                         f"pops or shows too early -> \"curve_slots\": \"frame\" (default in motion_version 5)")
    modlib.check_hook(plan)                       # mods table, Default Mod missing
    palette_hook(plan)                            # "palette": "palette.json|theme.json" -> off-palette colour WARNs
    try:
        import ailook                             # colour, motion and copy cliches that read as AI-made
        ailook.check_hook(plan)
    except ImportError:
        plan.info.append("ailook.py not found: no check for AI-looking combinations")
    print()
    for s in group_lines(plan.info):
        print("INFO", s)
    fl = [w for w in plan.warn if w.startswith("FAIL ")]   # FAIL lines (plan.fails) print last, once, without "WARN"
    for w in group_lines([w for w in plan.warn if not w.startswith("FAIL ")]):
        print("WARN", w)
    for w in group_lines(fl):
        print(w)
    for lv, ln in __import__("seniorbar").check_hook(plan):      # senior bar B1-B25 + unknown fields: one block, printed once
        plan.warn.append("FAIL " + ln if lv == "FAIL" else ln)
        fl += [ln] if lv == "FAIL" else []
    print(f"{len(plan.warn) - len(fl)} warning(s), {len(fl)} FAIL")
    return plan.warn


# ---------------------------------------------------------------- runners
class Headless:
    def __init__(self, exe, project):
        self.exe, self.project = exe, project

    def run(self, words):
        r = subprocess.run([self.exe, "cli", self.project] + words, capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0:
            raise RuntimeError(f"{' '.join(words)[:200]}\n{r.stdout[-500:]}{r.stderr[-800:]}")
        lines = [l for l in r.stdout.splitlines() if l.strip()]
        try:
            return json.loads(lines[-1]) if lines else None
        except Exception:
            return lines[-1] if lines else None

    def batch(self, cmds):
        """Structure commands run one process each. Runs of `set` are written into the project file in one
        edit (a `set` is a JSON-pointer assignment) and AstraCut re-reads the file (`info`) to validate it.
        If that fails, the file is restored and the sets are replayed one by one, so the error names the command."""
        out, sets = [], []
        for c in cmds:
            if c[0] == "set" and len(c) == 3:
                sets.append(c); out.append(None); continue
            self._sets(sets); sets = []
            out.append(self.run(c))
        self._sets(sets)
        return out

    def _sets(self, sets):
        if not sets:
            return
        raw = open(self.project, encoding="utf-8").read()
        try:
            self._file_sets(raw, sets)
        except Exception:
            open(self.project, "w", encoding="utf-8").write(raw)
            for c in sets:
                if sum(len(w) for w in c) > 30000:     # too long for one Windows command line (WinError 206)
                    cur = open(self.project, encoding="utf-8").read()
                    try:
                        self._file_sets(cur, [c])
                    except Exception as e:
                        open(self.project, "w", encoding="utf-8").write(cur)
                        raise RuntimeError(f"set {c[1]} (long value, written to the file): {e}")
                else:
                    self.run(c)

    def _file_sets(self, raw, sets):
        j = json.loads(raw)
        for _, ptr, val in sets:
            parts = [q.replace("~1", "/").replace("~0", "~") for q in ptr.split("/")[1:]]
            node = j
            for q in parts[:-1]:
                node = node[int(q)] if isinstance(node, list) else node[q]
            v = json.loads(val)
            if isinstance(node, list):
                node[int(parts[-1])] = v
            else:
                node[parts[-1]] = v
        open(self.project, "w", encoding="utf-8").write(json.dumps(j, ensure_ascii=False))
        self.run(["info"])

    def get(self, ptr):
        return self.run(["get", ptr])


class MCP:
    def __init__(self, exe, project, workspace=None):
        self.project = project
        ws = workspace or os.path.join(os.environ.get("LOCALAPPDATA", ""), "AstraCut", "MCP", "Mods")
        self.proc = subprocess.Popen([exe, "--mods-mcp", "--workspace", ws], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, bufsize=0)
        self.q = queue.Queue()
        threading.Thread(target=lambda: [self.q.put(l) for l in iter(self.proc.stdout.readline, b"")], daemon=True).start()
        self.nid = 0
        self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "plan.py", "version": "1"}})
        self.proc.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        self.revision = None

    def rpc(self, method, params):
        self.nid += 1
        self.proc.stdin.write((json.dumps({"jsonrpc": "2.0", "id": self.nid, "method": method, "params": params}) + "\n").encode())
        while True:
            m = json.loads(self.q.get(timeout=600).decode("utf-8", "replace"))
            if m.get("id") == self.nid:
                return m

    def call(self, args):
        m = self.rpc("tools/call", {"name": "project_cli", "arguments": args})
        res = m.get("result", {})
        txt = "".join(c.get("text", "") for c in res.get("content", []))
        if res.get("isError") or "error" in m:
            raise RuntimeError(txt or json.dumps(m.get("error")))
        out = json.loads(txt)
        self.revision = out.get("revision", self.revision)
        return out

    def read(self):
        return self.call({"project": self.project, "commands": [["info"]]})

    # The GUI refuses a whole edit batch, before it applies any command of it, while a mouse press, a text field, a text
    # inspector buffer or a dialog is in progress (editor_mcp_check_edit -> mcp_edit_in_progress). The inspector re-syncs
    # its buffer on the next UI frame, so the refusal is usually gone a frame later: wait, read the revision, send again.
    BUSY = "Finish the current gesture, text edit or dialog"
    BUSY_WAIT = 120.0     # s; a real dialog stays until someone closes it, then the run carries on

    def batch(self, cmds, reveal=None, sleep=time.sleep):
        if self.revision is None:
            self.read()
        waited, i = 0.0, 0
        while True:
            args = {"project": self.project, "commands": cmds, "revision": self.revision}
            if reveal is not None:
                args["reveal_frame"] = reveal
            try:
                return self.call(args)["results"]
            except RuntimeError as e:
                if self.BUSY not in str(e) or waited >= self.BUSY_WAIT:
                    raise
                if i == 0:
                    print(f"  GUI busy (gesture / text edit / dialog): batch of {len(cmds)} not applied, retrying",
                          file=sys.stderr)
                dt = min(0.2 * (i + 1), 2.0)
                sleep(dt); waited += dt; i += 1
                self.read()

    def get(self, ptr):
        return self.call({"project": self.project, "commands": [["get", ptr]], **({"revision": self.revision} if False else {})})["results"][0]


RESULT_KEYS = ("clip", "text", "track", "group", "filter", "marker")


TOKEN = re.compile(r'"@(clip|track):([\w.:-]+)"')   # inside a set value: the id of a bound clip/text, or of its track


def execute(plan, cmds, backend, log=print):
    ids, ptrs, track_of = {"_audio0": "2"}, {}, {}
    dirty = [True]
    grouped = [False]     # after groups exist, members live in /compounds/N/contents

    def refresh():
        if grouped[0]:
            ptrs.update(groups.nested_ptrs(backend))
        tracks = backend.get("/tracks")
        for ti, tr in enumerate(tracks):
            for ci, c in enumerate(tr.get("clips", [])):
                ptrs[str(c["id"])] = f"/tracks/{ti}/clips/{ci}"
                track_of[str(c["id"])] = tr["id"]
        try:
            ovs = backend.get("/overlays")
        except Exception:
            ovs = []
        for oi, o in enumerate(ovs or []):
            ptrs[str(o["id"])] = f"/overlays/{oi}"
        dirty[0] = False

    def needs(c):
        names = re.findall(r"@ptr:([\w.:-]+?)(?=/|$)", " ".join(c["c"])) + [w[1:] for w in c["c"] if w.startswith("@") and not w.startswith("@ptr:")]
        toks = TOKEN.findall(" ".join(c["c"]))
        return names + [n for _, n in toks], any(w.startswith("@ptr:") for w in c["c"]) or any(k == "track" for k, _ in toks)

    def token(m):
        cid = ids[m.group(2)]
        return cid if m.group(1) == "clip" else str(track_of[cid])

    def resolve(c):
        out = []
        for w in c["c"]:
            if w.startswith("@ptr:"):
                m = re.match(r"@ptr:([\w.:-]+?)(/.*)?$", w)
                out.append(ptrs[ids[m.group(1)]] + (m.group(2) or ""))
            elif w.startswith("@"):
                out.append(ids[w[1:]])
            else:
                out.append(TOKEN.sub(token, w))
        return out

    pending, meta = [], []

    def flush():
        if not pending:
            return
        t0 = time.time()
        res = backend.batch([list(p) for p in pending])
        for (c, r) in zip(meta, res):
            if c.get("bind"):
                if isinstance(r, dict):
                    v = next((r[k] for k in RESULT_KEYS if k in r), None) or (r.get("assets") or [None])[0]
                    ids[c["bind"]] = str(v)
            if c["c"][0] in ("add-clip", "add-text", "add-track", "group", "delete-clip", "move-clip"):
                dirty[0] = True
        log(f"  batch {len(pending)} cmds  {time.time() - t0:.2f}s")
        pending.clear(); meta.clear()

    def shape_asset():
        """The media entry of the shape clips ("shape://none"): shapes are vectors of the editor, no .png is made or imported."""
        flush()
        have = backend.get("/assets") or []
        found = next((a for a in have if a["path"] == "shape://none"), None)
        if found:
            return str(found["id"])
        nid = int(backend.get("/next_id"))
        have.append({"id": nid, "path": "shape://none", "name": "Shape", "kind": "Image", "duration": 5.0,
                     "width": 16, "height": 16, "has_audio": False})
        backend.batch([["set", "/next_id", str(nid + 1)],
                       ["set", "/assets", json.dumps(have, ensure_ascii=False, separators=(",", ":"))]])
        return str(nid)

    motion_entry = None
    for c in cmds:
        if "motion" in c:
            motion_entry = c
            continue
        if c["c"][0] == SHAPE_ASSET:
            ids[c["bind"]] = shape_asset()
            continue
        names, uses_ptr = needs(c)
        if any(n not in ids for n in names) or (uses_ptr and dirty[0]):
            flush()
            if uses_ptr and dirty[0]:
                refresh()
        pending.append(resolve(c)); meta.append(c)
        if len(pending) >= 400:
            flush()
    flush()

    if motion_entry:
        nid = int(backend.get("/next_id"))
        nmap, nulls = {}, {}
        for i, (name, n) in enumerate(motion_entry["nulls"].items()):
            nmap[name] = nid + 10 + i
        for name, n in motion_entry["nulls"].items():
            n = dict(n); par = n.pop("_parent", None)
            if par:
                n["parent"] = nmap[par]
            nulls[str(nmap[name])] = n
        motion = dict(motion_entry["motion"])
        if nulls:
            motion["nulls"] = nulls
            motion["parents"] = {ids[lid]: nmap[r] for lid, r in motion_entry["parents"].items() if r in nmap}
        if motion_entry.get("camera_parent"):
            motion["camera_parent"] = nmap[motion_entry["camera_parent"]]
        # /effects (look, glass backdrop): ids after the nulls (ids are unique across the project), refs resolved
        fx = motion_entry.get("effects") or []
        if fx:
            if dirty[0] or not track_of:
                refresh()
            try:
                fx0 = backend.get("/effects") or []
            except Exception:
                fx0 = []
            fx = [dict(json.loads(TOKEN.sub(token, json.dumps(b, ensure_ascii=False))), id=nid + 10 + len(nulls) + i) for i, b in enumerate(fx)]
            fx = fx0 + fx
        # ids: nulls nid+10+i, then the frame effects; /next_id goes past all of them (groups take ids after it)
        n_fx = len(motion_entry.get("effects") or [])
        gid0 = nid + 10 + len(nulls) + n_fx
        specs = motion_entry.get("groups") or []
        sets = [["set", "/next_id", str(gid0 + 50)],
                ["set", "/motion", json.dumps(motion, separators=(",", ":"))]]
        if fx:
            sets.append(["set", "/effects", json.dumps(fx, ensure_ascii=False, separators=(",", ":"))])
        if "names" in motion_entry:      # structure: timeline labels (merged with the project's own)
            try:
                tn = dict(backend.get("/timeline_names") or {})
            except Exception:
                tn = {}
            for lid, name in motion_entry["names"].items():
                if lid in ids:
                    tn[str(ids[lid])] = name
            for i, name in enumerate(motion_entry.get("fx_names") or []):
                tn[str(nid + 10 + len(nulls) + i)] = name
            sets.append(["set", "/timeline_names", json.dumps(tn, ensure_ascii=False, separators=(",", ":"))])
        backend.batch(sets)
        log(f"  motion: {len(nulls)} null(s), {len(motion.get('parents', {}))} parented layer(s), {n_fx} frame effect(s)"
            + (f", {len(motion_entry.get('names') or {})} timeline label(s)" if "names" in motion_entry else ""))
        # structure "groups": components -> AstraCut groups (compound clips), the LAST step: create_group moves the
        # members into /compounds/N/contents (a later command that addresses a member resolves it there)
        if specs:
            made = groups.run_groups(backend, specs, ids, nmap, plan.F, log=log)
            for gi, gid in made.items():
                ids["group:" + specs[gi]["key"]] = str(gid)
            grouped[0] = bool(made)
            dirty[0] = True
        if motion_entry.get("mods"):     # tracks are final now: place the frame blocks, add the mod transitions
            modlib.place(backend, motion_entry["mods"], ids, nid + 10 + len(nulls), log=log)
    return ids


def font_note(exe):
    """starcut.exe finds Inter in the folder "fonts" beside it or among the installed fonts; without both it draws Arial, silently.
    Said once, by check and run before anything is built, or by export."""
    if getattr(font_note, "said", False):
        return
    font_note.said = True
    beside = os.path.join(os.path.dirname(os.path.abspath(exe)), "fonts")
    system = [os.path.join(os.environ.get("WINDIR", ""), "Fonts"),
              os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")]
    if not glob.glob(os.path.join(beside, "**", "Inter-*.ttf"), recursive=True) and \
            not any(glob.glob(os.path.join(d, "Inter*.ttf")) for d in system):
        print(f"WARN fonts: no Inter in {beside} and none installed: this program draws Inter text in Arial without a message. "
              f"Copy starcut.exe and the Inter files into one folder (fonts/Inter-*.ttf) and set ASTRACUT_EXE to it")


def export(plan, out=None):
    exe = find_exe()
    font_note(exe)
    out = out or plan.p.get("export") or os.path.splitext(plan.project)[0].replace(".starcut", "") + ".mp4"
    out = os.path.abspath(os.path.join(plan.obase, out))
    base, ext = os.path.splitext(out)
    i = 2
    while os.path.exists(out):
        out = f"{base}-{i}{ext}"; i += 1
    t0 = time.time()
    r = subprocess.run([exe, "--project", plan.project, "--export", out], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0 or not os.path.exists(out):
        raise RuntimeError(r.stdout[-800:] + r.stderr[-800:])
    print(f"exported {out}  ({time.time() - t0:.1f}s)")
    return out


def main(argv):
    if len(argv) > 1 and argv[1] == "mods":
        return modlib.command(argv[2:])
    if len(argv) < 3 or argv[1] in ("-h", "--help", "help") or "-h" in argv or "--help" in argv:
        print(__doc__); return 2
    out_dir = None
    if "--out" in argv:
        i = argv.index("--out")
        out_dir = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    cmd, path = argv[1], argv[2]
    plan = Plan(path, out_dir)
    if cmd in ("check", "run") and '"Inter' in json.dumps(plan.p):
        try:
            font_note(find_exe())
        except SystemExit:
            if cmd == "run":
                raise
    if cmd == "check":
        plan.show_principles = "--principles" in argv
        _, rows = compile_plan(plan, render=False)
        w = check(plan, rows)
        import principles   # verification without a render (principles.py): key dumps, PIL spacing chart
        if "--dump-keys" in argv:
            print()
            principles.dump_keys(plan, argv[argv.index("--dump-keys") + 1])
        if "--spacing" in argv:
            i = argv.index("--spacing")
            print("spacing chart ->", principles.spacing_chart(plan, argv[i + 1], argv[i + 2]))
        # --strict: exit 1 when any FAIL line was raised (camera C-1 / C-5, C-14 cam over build, same timing > 70 %,
        # P-* principle FAILs)
        return 1 if "--strict" in argv and any(s.startswith("FAIL ") for s in w) else 0
    if cmd == "compile":
        cmds, rows = compile_plan(plan)
        out = argv[argv.index("-o") + 1] if "-o" in argv else os.path.splitext(path)[0] + ".cmds.json"
        json.dump(cmds, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        check(plan, rows); print(f"{len(cmds)} commands -> {out}"); return 0
    if cmd == "export":
        modlib.use_dir(plan)
        export(plan, argv[3] if len(argv) > 3 and not argv[3].startswith("--") else None); return 0
    if cmd == "run":
        exe = find_exe()
        cmds, rows = compile_plan(plan)
        check(plan, rows)
        if modlib.blocked(plan):
            return 1
        modlib.use_dir(plan)
        fresh = not os.path.exists(plan.project) or "--fresh" in argv
        if fresh:
            if os.path.exists(plan.project):
                bak = plan.project + f".bak{int(time.time())}"
                os.replace(plan.project, bak); print(f"old project moved to {bak}")
            os.makedirs(os.path.dirname(plan.project), exist_ok=True)
            subprocess.run([exe, "cli", plan.project, "new", str(plan.W), str(plan.H), str(plan.F)], check=True, capture_output=True)
        if "--mcp" in argv:
            if "--launch-gui" in argv:
                # detached: the GUI must not inherit our stdout/stderr (a pipe reader such as `| tail` would wait for the GUI to close)
                p = subprocess.Popen([exe, "--mcp-editor", "--project", plan.project], stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True,
                                     creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0))
                open(plan.project + ".gui_pid", "w").write(str(p.pid))
                print(f"GUI pid {p.pid} (closes only with this pid)")
            be = MCP(exe, plan.project)
            for i in range(40):
                try:
                    be.read(); break
                except Exception as e:
                    if i == 39:
                        raise
                    time.sleep(0.5)
        else:
            be = Headless(exe, plan.project)
        t0 = time.time()
        execute(plan, cmds, be)
        print(f"applied {len(cmds)} commands in {time.time() - t0:.1f}s")
        if "--mcp" not in argv:
            import timecheck                 # times in the saved project that would lose a frame
            with open(plan.project, encoding="utf-8-sig") as f:
                for k, s in timecheck.check(json.load(f)):
                    print(f"WARN time {k}: {s}")
        if "--export" in argv:
            i = argv.index("--export")
            export(plan, argv[i + 1] if len(argv) > i + 1 and not argv[i + 1].startswith("--") else None)
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
