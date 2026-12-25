// AstraCut Line: numbers for the stroke. Sizes in px of a 1080 picture become pixels of this pass here.
fn frame(feature, ctx, p) {
    let px = unit(ctx);
    let a = rad(p.angle);
    let u = #{
        middle: [p.center_x * ctx.resolution[0], p.center_y * ctx.resolution[1]], along: [cos(a), sin(a)],
        span: max(p.length, 1.0) * px,
        // A stroke shorter than it is thick starts thin: the first frame of a drawn line is not already a full dot.
        thick: p.thickness * px * min(1.0, abs(p.trim_end - p.trim_start) * max(p.length, 1.0) / max(p.thickness, 0.001)), bend: clamp(p.bend, -0.49 * p.length, 0.49 * p.length) * px,
        height: p.amplitude * px, phase: p.phase + ctx.time * p.phase_speed,
        voice: p.voice * px, bar_height: p.bar_height * px, pitch: max(p.bar_step, 1.0) * px, bar_width: p.bar_width * px,
        scroll: (p.scroll + ctx.time * p.scroll_speed) * px, beat: ctx.time * p.beat_rate,
        rise: p.rise * px, grip: [p.x1, p.y1, p.x2, p.y2],
        glow: p.glow * px, start_size: p.start_size * px, end_size: p.end_size * px, hollow: p.hollow * px,
    };
    u.reach = abs(u.bend) * 0.5 + abs(u.height) + abs(u.voice) * 1.35 + u.bar_height * p.bars + abs(u.rise) * 0.5 * overshoot(p);
    if p.rise != 0.0 { u.ease = table(p.x1, p.y1, p.x2, p.y2); }
    #{ bypass: p.amount <= 0.0 || (p.trim_start == p.trim_end && p.start_size <= 0.0 && p.end_size <= 0.0), uniforms: u }
}
fn overshoot(p) { max(1.0, 1.0 + 2.0 * max(max(p.y1 - 1.0, p.y2 - 1.0), max(-p.y1, -p.y2))) }
// The cubic bezier as 65 heights at even steps of x.
fn table(x1, y1, x2, y2) {
    let out = [0.0];
    let ax = 0.0; let ay = 0.0; let j = 1;
    for i in 1..=192 {
        let s = i / 192.0; let r = 1.0 - s;
        let b1 = 3.0 * s * r * r; let b2 = 3.0 * s * s * r; let b3 = s * s * s;
        let x = x1 * b1 + x2 * b2 + b3; let y = y1 * b1 + y2 * b2 + b3;
        while j <= 64 && j / 64.0 <= x + 0.0000001 {
            out.push(if x > ax { ay + (y - ay) * (j / 64.0 - ax) / (x - ax) } else { y });
            j += 1;
        }
        ax = x; ay = y;
    }
    while out.len() < 65 { out.push(1.0); }
    out
}
