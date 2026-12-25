// Position of the join, 0..1. The frame before the block is 0 and the frame after it is 1, so nothing stands still
// on the cut and the last frame leads straight into the rest state: (frame + 1) / (length + 1).
fn shaped(p, t) {
    switch p.curve {
        "steady" => t * (0.8 + 0.2 * t),
        "accelerate" => bez(t, 0.5, 0.0, 0.85, 0.5),
        "tail" => ease("long-tail", true, t, 0.0, 0.0, 1.0, 1.0),
        "both" => ease("soft", true, t, 0.0, 0.0, 1.0, 1.0),
        "snap" => ease("expo", true, t, 0.0, 0.0, 1.0, 1.0),
        _ => ease(p.curve, true, t, p.x1, p.y1, p.x2, p.y2)
    }
}
fn corners(w, h, x, y) { [[-x, -y], [w - x, -y], [-x, h - y], [w - x, h - y]] }
fn radians(a) { a * PI() / 180.0 }

fn portal(p, w, h, px, e) {
    let x = p.center_x * w; let y = p.center_y * h;
    let a = radians(p.angle); let c = cos(a); let s = sin(a);
    let soft = max(p.feather * px * 0.62, 0.5) + px; let r = p.ratio; let full = 0.0;
    if p.shape == "box" { soft += p.corner * px * 0.3; }
    for q in corners(w, h, x, y) {
        let u = abs(c * q[0] + s * q[1]); let v = abs(c * q[1] - s * q[0]);
        let need = switch p.shape {
            "box" => if r >= 1.0 { max(u + soft, (v + soft) * r) } else { max((u + soft) / r, v + soft) },
            "diamond" => u + v + soft * 1.5,
            "star" => (u ** 0.56 + v ** 0.56) ** (1.0 / 0.56) + soft * 3.0,
            "squircle" => (u ** 4.0 + v ** 4.0) ** 0.25 + soft * 1.3,
            _ => sqrt(u * u + v * v) + soft
        };
        full = max(full, need);
    }
    // The hollow sides of the star reach the corners long after its tips: more time for the part that is seen.
    if p.shape == "star" { e = e ** 1.6; }
    let first = p.first * px * 0.5; let b = radians(p.rim_angle);
    let out = #{
        mid: [x, y], middle: [p.center_x, p.center_y], px: px, form: switch p.shape { "box" => 1, "diamond" => 2, "star" => 3, "squircle" => 4, _ => 0 },
        size: first + (full - first) * e, turn: radians(p.angle + p.spin * (e - 1.0)), ratio: r, corner: p.corner * px, feather: p.feather * px,
        rim_width: p.rim_width * px, rim_way: [cos(b), sin(b)]
    };
    out
}

// Halves of a cut picture at position t: [gap of one half, gap of the other, slide, turn].
fn parted(p, t, one, two, px) {
    let slip = max(p.slip, 0.02);
    let a = ease("expo", true, saturate(t / slip), 0.0, 0.0, 1.0, 1.0);
    let wait = slip * 0.55;
    let e = shaped(p, saturate((t - wait) / (1.0 - wait)));
    [one * e, two * e, p.offset * px * a, radians(p.turn) * e]
}
fn cut_picture(p, w, h, px, t, before) {
    let x = p.center_x * w; let y = p.center_y * h; let a = radians(p.angle);
    let c = cos(a); let s = sin(a); let one = 0.0; let two = 0.0;
    for q in corners(w, h, x, y) { let d = q[0] * s - q[1] * c; one = max(one, d); two = max(two, -d); }
    let more = px * (2.0 + 240.0 * p.shade) + abs(sin(radians(p.turn))) * (w + h);
    one += more; two += more;
    let now = parted(p, t, one, two, px); let was = parted(p, before, one, two, px);
    let far = max(max(abs(now[0] - was[0]), abs(now[1] - was[1])), abs(now[2] - was[2])) + abs(now[3] - was[3]) * w * 0.5;
    #{ at0: [x, y], way: [c, s], px: px, now: now, was: was, taps: clamp(ceiling(far / (1.2 * px)), 1.0, 24.0).to_int() }
}

// Speed-through: x counts frames at 60 fps, c = the cut, n = frames after it.
fn flown(p, x, c, n, w) {
    let a = radians(p.angle); let e = 0.0; let slide = 0.0; let scale = 1.0; let roll = 0.0;
    if c >= 0.0 {
        e = bez(x / (c + 1.0), 0.8, 0.0, 1.0, 0.4);
        scale = 1.0 + (p.out_scale - 1.0) * e; slide = p.out_slide * e; roll = p.roll * e;
    } else {
        e = 1.0 - bez(x / (n + 1.0), 0.05, 0.85, 0.1, 0.95);
        scale = 1.0 + (p.in_scale - 1.0) * e; slide = -p.in_slide * e; roll = -p.roll * e;
    }
    [scale, cos(a) * slide * 0.01 * w, sin(a) * slide * 0.01 * w, radians(roll)]
}
fn through(p, ctx, i, w, h, px, c) {
    let k = 60.0 / ctx.rate; let x = (i + 1) * k; let n = max(ctx.duration_frames * k - c, 1.0);
    let second = i * k > c - 0.01;
    if second { x -= c; }
    let mark = if second { -1.0 } else { c };
    let now = flown(p, x, mark, n, w); let was = flown(p, max(x - p.shutter * k, 0.0), mark, n, w);
    let half = sqrt(w * w + h * h) * 0.5;
    let far = abs(now[0] / was[0] - 1.0) * half + abs(now[1] - was[1]) + abs(now[2] - was[2]) + abs(now[3] - was[3]) * half;
    #{ uniforms: #{ middle: [p.center_x * w, p.center_y * h], px: px, now: now, was: was, second: second, taps: clamp(ceiling(far / (1.5 * px)), 1.0, 32.0).to_int() },
       still: abs(now[0] - 1.0) * half + abs(now[1]) + abs(now[2]) + abs(now[3]) * half < 0.02 }
}

fn stairs(p, ctx, t) {
    let half = (p.bands - 1) * p.band_step + p.band_time;
    #{ at: t * 2.0 * half, leave: half }
}
fn wave(p, w, h, px, t) {
    let x = p.center_x * w; let y = p.center_y * h; let far = 0.0; let front = p.front * px;
    for q in corners(w, h, x, y) { far = max(far, sqrt(q[0] * q[0] + q[1] * q[1])); }
    let full = far + front; let lag = p.lag;
    let first = if t <= 0.0 { 0.0 } else { front * 0.8 + (full - front * 0.8) * saturate(t / max(lag, 0.05)) };
    let second = if t <= lag { 0.0 } else { full * ((t - lag) / (1.0 - lag)) ** p.rush };
    #{ mid: [x, y], px: px, front: front, reach1: first, reach2: second, push: p.push * px }
}
fn light(p, w, h, px, e, soft) {
    let a = radians(p.angle); let c = cos(a); let s = sin(a); let lo = 1000000.0; let hi = -1000000.0; let size = p.beam * px;
    for q in corners(w, h, 0.0, 0.0) { let d = q[0] * c + q[1] * s; lo = min(lo, d); hi = max(hi, d); }
    lo -= max(0.72 * size, 0.3 * soft); hi += max(1.8 * size, 0.3 * soft);
    #{ way: [c, s], line: lo + (hi - lo) * e, beam_size: size, tail: saturate((1.0 - e) / 0.15), px: px }
}

fn frame(feature, ctx, p) {
    let w = ctx.resolution[0].to_float(); let h = ctx.resolution[1].to_float(); let px = min(w, h) / 1080.0;
    // A transition with an odd number of frames starts between two frames, and the editor then counts 0 1 3 4 4 5 7.
    // In a row of frames the count goes on by one instead.
    let n = ctx.local_frame;
    if ctx.duration_frames % 2 == 1 {
        if this.at == ctx.frame - 1 { n = min(this.n + 1, ctx.duration_frames); } else if this.at == ctx.frame { n = this.n; }
        this.at = ctx.frame; this.n = n;
    }
    let step = 1.0 / (ctx.duration_frames + 1); let t = (n + 1) * step; let keyed = false;
    if feature.contains("-") && feature != "through-cut" {
        keyed = p.run == "keys";
        if keyed { t = p.open; }
        else if feature != "stairs-fill" && feature != "sweep-light" {
            let k = 60.0 / ctx.rate; let from = if p.start < 0.0 { ctx.duration_frames * k + p.start } else { p.start };
            let x = n * k - from;
            t = if x < -0.001 { 0.0 } else { min((x + k) / (p.length + k), 1.0) };
            step = k / (p.length + k);
        }
    }
    switch feature {
        "portal" | "portal-layer" | "portal-fill" => {
            let e = if keyed { t } else { shaped(p, t) };
            let u = portal(p, w, h, px, if feature != "portal-fill" && p.close { 1.0 - e } else { e });
            if feature != "portal-fill" { u.inner = 1.0 + (p.inside - 1.0) * (1.0 - e); }
            if feature == "portal" { u.outer = 1.0 + (p.outside - 1.0) * e; }
            #{ uniforms: u, bypass: feature == "portal-layer" && t >= 1.0 && !p.close }
        }
        "slice" | "slice-layer" => {
            let before = if keyed { t } else { max(t - p.shutter * step, 0.0) };
            let u = cut_picture(p, w, h, px, t, before);
            if feature == "slice" { u.inner = 1.0 + (p.inside - 1.0) * (1.0 - ease("expo", true, t, 0.0, 0.0, 1.0, 1.0)); return #{ uniforms: u }; }
            let now = u.now; let was = u.was; let gap = p.gap * px * 0.5; let slide = p.slide * px * 0.5;
            u.now = [now[0] + gap, now[1] + gap, now[2] + slide, now[3]]; u.was = [was[0] + gap, was[1] + gap, was[2] + slide, was[3]];
            #{ uniforms: u, bypass: t <= 0.0 && gap == 0.0 && slide == 0.0 }
        }
        "stairs" | "stairs-fill" => #{ uniforms: stairs(p, ctx, if keyed { t } else { (n + 0.5) / ctx.duration_frames }) },
        "through" => #{ uniforms: through(p, ctx, n, w, h, px, floor(p.cut * ctx.duration_frames + 0.5) * 60.0 / ctx.rate).uniforms },
        "through-cut" => { let r = through(p, ctx, n, w, h, px, p.cut); r.uniforms.remove("second"); #{ uniforms: r.uniforms, bypass: r.still } }
        "shockwave" | "shockwave-layer" => #{ uniforms: wave(p, w, h, px, t), bypass: feature == "shockwave-layer" && t >= 1.0 },
        _ => {
            let soft = if feature == "sweep-light" { 0.0 } else { p.feather * px };
            let u = light(p, w, h, px, if keyed { t } else { shaped(p, t) }, soft);
            if feature != "sweep-light" { u.feather = soft; }
            #{ uniforms: u, bypass: feature == "sweep-layer" && t >= 1.0 }
        }
    }
}
