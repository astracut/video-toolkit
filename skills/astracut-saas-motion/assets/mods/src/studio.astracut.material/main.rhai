// AstraCut Material: numbers for the shaders. Sizes in px of a 1080 picture become pixels of this pass here.
fn frame(feature, ctx, p) {
    let px = unit(ctx);
    let rx = ctx.resolution[0].to_float(); let ry = ctx.resolution[1].to_float();
    if feature == "ripple" {
        let t = clamp(p.travel, 0.0, 1.0);
        let push = p.amount * p.push * px * (1.0 - t) ** 1.4 * smoothstep(0.0, 0.05, t);
        let fading = smoothstep(0.0, 0.05, t) * (1.0 - smoothstep(0.55, 1.0, t));
        return #{ bypass: t <= 0.0 || t >= 1.0 || p.amount <= 0.0, uniforms: #{
            middle: [p.center_x * rx, p.center_y * ry], flat_by: p.flat_by, ring: t * p.reach * px, wide: p.wide * px, push: push,
            light: p.light * p.amount * (1.0 - t) * smoothstep(0.0, 0.05, t), tint_level: p.tint_level * p.amount * fading, light_side: side(-35.0),
        } };
    }
    if feature == "warp" {
        let a = rad(p.angle);
        return #{ bypass: p.amount <= 0.0 || p.push <= 0.0, uniforms: #{
            light: p.light * p.amount, push: p.push * p.amount * px, size: p.size * px, way: [cos(a), sin(a)], flow: [ctx.time * p.speed + p.phase, ctx.time * p.speed * 0.37 - p.phase * 0.61],
        } };
    }
    if p.amount <= 0.0 { return #{ bypass: true }; }
    if feature == "glass" {
        let u = card(ctx, #{ place: "box", center_x: p.center_x, center_y: p.center_y, width: p.width, height: p.height, corner: p.corner, angle: p.angle });
        let s = p.frost * px * 0.5;
        u.bevel = p.bevel * px; u.push = p.push * p.amount * px; u.zoom = 1.0 + (p.zoom - 1.0) * p.amount; u.frost = smoothstep(0.0, 3.0, p.frost);
        u.rim = p.rim * px; u.shown = min(p.amount * 3.0, 1.0); u.from_side = side(p.light_from);
        u.rim_level = p.rim_level * p.amount; u.tint_level = p.tint_level * p.amount;
        let n = ceiling(clamp(s * 1.4, 1.0, 28.0)).to_int();
        return #{ uniforms: u, passes: #{ blur_x: #{ sigma: s, dir: [1.0, 0.0], taps: n, first: true }, blur_y: #{ sigma: s, dir: [0.0, 1.0], taps: n, first: false } } };
    }
    if feature == "defocus" {
        let s = p.radius * p.amount * px * 0.5;
        if s < 0.05 && p.dim <= 0.0 { return #{ bypass: true }; }
        let n = ceiling(clamp(s * 1.4, 1.0, 28.0)).to_int();
        return #{ uniforms: #{ share: smoothstep(0.0, 1.2, s), dim: p.dim * p.amount }, passes: #{ blur_x: #{ sigma: s, dir: [1.0, 0.0], taps: n, first: true }, blur_y: #{ sigma: s, dir: [0.0, 1.0], taps: n, first: false } } };
    }
    if feature == "screen" {
        let depth = p.depth * px;
        return #{ uniforms: #{
            band_y: p.band_y * ry, band: p.band * px, depth: depth, sharp: max(p.sharp * p.amount, 0.12) * px, blur: max(p.blur * p.amount, 0.12) * px,
            // A mesh finer than 2.6 pixels of this picture would turn into moire that is not in the export: widen it.
            pitch: max(p.pitch * px, 2.6), mesh: p.mesh * smoothstep(1.2, 2.4, p.pitch * px),
            lamp_at: [p.lamp_x * rx, p.lamp_y * ry], lamp_size: p.lamp_size * px, px: px,
            grain_step: if p.grain_rate <= 0.0 { 0 } else { floor(ctx.time * p.grain_rate + 0.001).to_int() },
        } };
    }
    if feature == "slit" {
        let a = rad(p.angle);
        let w = p.width_of * px; let h = p.height_of * px;
        return #{ bypass: p.line_at >= 1.0, uniforms: #{
            way: [cos(a), sin(a)], middle: [p.center_x * rx, p.center_y * ry], long_side: abs(cos(a)) * w + abs(sin(a)) * h,
            hold: p.amount, lane: max(p.lane * px, 0.5), px: px,
        } };
    }
    // dither, halftone, pixels: a front brings the effect in.
    let u = front_of(ctx, p, px);
    if feature == "dither" {
        // Dots keep whole pixels. A small preview draws them 2 pixels wide at least: coarser there, but no grey haze.
        let least = if ctx.quality == "preview" && p.dot >= 2.0 { 2.0 } else { 1.0 };
        u.dot_px = max(round(p.dot * px), least);
        return #{ uniforms: u };
    }
    u.middle = [p.center_x * rx, p.center_y * ry];
    if feature == "halftone" {
        u.cell = max(p.cell * px, 3.0); u.turn = [cos(rad(p.screen_angle)), sin(rad(p.screen_angle))];
        return #{ uniforms: u };
    }
    u.block = max(p.block * px, 1.0); u.gap = p.gap * px;
    #{ uniforms: u }
}
fn side(d) { [sin(rad(d)), -cos(rad(d))] }
fn front_of(ctx, p, px) {
    let a = rad(p.angle);
    let w = p.width_of * px; let h = p.height_of * px;
    let at = [p.center_x * ctx.resolution[0], p.center_y * ctx.resolution[1]];
    let long = if p.front == "point" {
        let dx = abs(p.from_x * ctx.resolution[0] - at[0]) + w * 0.5; let dy = abs(p.from_y * ctx.resolution[1] - at[1]) + h * 0.5;
        sqrt(dx * dx + dy * dy)
    } else { abs(cos(a)) * w + abs(sin(a)) * h };
    #{ front_way: [cos(a), sin(a)], front_long: long, front_soft: max(p.front_px * px, 1.0),
       front_from: if p.front == "point" { [p.from_x * ctx.resolution[0], p.from_y * ctx.resolution[1]] } else { at } }
}
