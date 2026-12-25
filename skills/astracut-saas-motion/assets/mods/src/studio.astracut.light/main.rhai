// AstraCut Light: numbers for the shaders. Sizes in px of a 1080 picture become pixels of this pass here.
fn frame(feature, ctx, p) {
    let px = unit(ctx);
    if feature == "canvas" {
        let turn = 2.0 * PI() * ctx.time / max(p.period, 0.5);
        let d = p.drift;
        return #{ uniforms: #{
            spot: [p.light_x + d * sin(turn), p.light_y + d * 0.7 * sin(turn * 0.73 + 1.1) - d * 0.7 * sin(1.1)],
            spot_2: [p.x_2 - d * 0.8 * sin(turn * 0.81), p.y_2 + d * 0.6 * sin(turn * 0.67)],
            flow: [ctx.time * p.smoke_speed, ctx.time * p.smoke_speed * 0.41],
            light_2: if p.second { p.level_2 } else { 0.0 },
            grain_step: grain_step(ctx, p), px: px,
        } };
    }
    if feature == "silk" {
        let a = rad(p.angle);
        let long = max(ctx.resolution[0], ctx.resolution[1]).to_float() / min(ctx.resolution[0], ctx.resolution[1]);
        let w = if ctx.resolution[0] >= ctx.resolution[1] { long } else { 1.0 };
        let h = if ctx.resolution[0] >= ctx.resolution[1] { 1.0 } else { long };
        let half = 0.5 * (abs(sin(a)) * w + abs(cos(a)) * h);
        let cloth = max(p.width, 0.05) * 2.0 * half;
        let gap = cloth / p.folds;
        let from = -half - gap;                       // travel 0 and 1: the cloth is fully outside the picture
        let to = half + cloth + gap;
        return #{ bypass: p.travel <= 0.0 || p.travel >= 1.0, uniforms: #{
            along: [cos(a), sin(a)], across: half, cloth: cloth, lead: from + (to - from) * p.travel,
            flow: ctx.time * p.speed + p.phase, grain_step: grain_step(ctx, p), px: px,
        } };
    }
    if feature == "edge" {
        let u = card(ctx, p);
        u.place_at = p.position + ctx.time * p.speed;
        u.core = p.core * px; u.halo = max(p.halo, 0.5) * px;
        return #{ bypass: p.amount <= 0.0, uniforms: u };
    }
    if feature == "rim" {
        let u = card(ctx, p);
        u.line = p.line * px; u.tight = p.tight * px; u.wide_glow = p.wide * px;
        u.from_side = [sin(rad(p.light_from)), -cos(rad(p.light_from))];
        return #{ bypass: p.amount <= 0.0, uniforms: u };
    }
    if feature == "sheen" {
        let a = rad(p.angle);
        let t = [cos(a), sin(a)];
        let half = 0.5 * (abs(t[0]) * p.width_of + abs(t[1]) * p.height_of);
        let reach = p.band * 0.5 + p.soft * 1.6;      // at 0 and 1 the band has fully left the target
        let still = p.amount <= 0.0 && p.before >= 1.0 && p.after >= 1.0;
        return #{ bypass: still || (p.position <= 0.0 && p.before >= 1.0) || (p.position >= 1.0 && p.after >= 1.0), uniforms: #{
            toward: t, middle: [p.center_x * ctx.resolution[0], p.center_y * ctx.resolution[1]],
            at_band: (-half - reach + 2.0 * (half + reach) * p.position) * px,
            width: p.band * px, soft: p.soft * px,
            // On a whole picture the band is seen outside the target too: it fades in and out there, it does not pop.
            amount: p.amount * smoothstep(0.0, 0.08, p.position) * (1.0 - smoothstep(0.92, 1.0, p.position)),
        } };
    }
    // finish
    let small = ctx.quality == "preview";
    let size = p.bloom_size * px;
    let near = size * 0.25 * 0.22; let far = size * 0.125 * 0.62;
    let off = p.bloom <= 0.0 && p.grain <= 0.0 && p.shift == 0.0 && p.vignette <= 0.0;
    #{ bypass: off, passes: #{
        near_x: #{ sigma: near, dir: [1.0, 0.0], taps: taps(near, small) }, near_y: #{ sigma: near, dir: [0.0, 1.0], taps: taps(near, small) },
        far_x: #{ sigma: far, dir: [1.0, 0.0], taps: taps(far, small) }, far_y: #{ sigma: far, dir: [0.0, 1.0], taps: taps(far, small) },
        main: #{ shift: p.shift * px, px: px, grain_step: grain_step(ctx, p) },
    } }
}
fn taps(sigma, small) {
    let n = ceiling(clamp(sigma * (if small { 1.6 } else { 3.0 }), 2.0, if small { 10.0 } else { 32.0 }));
    n.to_int()
}
fn grain_step(ctx, p) { if p.grain_rate <= 0.0 { 0 } else { floor(ctx.time * p.grain_rate + 0.001).to_int() } }
