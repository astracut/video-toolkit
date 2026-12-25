fn cubic(t, a, b) {
    let v = 1.0 - t;
    3.0*v*v*t*a + 3.0*v*t*t*b + t*t*t
}

// Normalized samples at 3.203, 3.704, 4.171 and 4.671 seconds.
// Cubic handles preserve the angular velocity at the two interior joins.
fn card_turn(t) {
    if t < 0.34128 { return 0.06389 * cubic(t / 0.34128, 0.0, 0.22); }
    if t < 0.65940 { return 0.06389 + 0.45 * cubic((t - 0.34128) / 0.31812, 0.103, 0.666); }
    0.51389 + 0.48611 * cubic((t - 0.65940) / 0.34060, 0.332, 0.72)
}

fn frame(feature, ctx, params) {
    let t = ctx.local_frame.to_float() / max(1.0, (ctx.duration_frames - 1).to_float());
    if feature == "roll" {
        return #{ uniforms: #{ turn: 0.04706 + 0.95294 * t } };
    }
    if feature == "card" {
        return #{ bypass: t <= 0.0, uniforms: #{ turn: card_turn(t) } };
    }

    let amount = 0.0;
    if feature == "pullback" {
        amount = 1.0 - cubic(saturate((t - params.hold) / (1.0 - params.hold)), 0.10, 1.0);
    } else {
        let total = max(1.0, params.enter + params.leave);
        amount = cubic(saturate(t * total / params.enter), 0.68, 1.0);
        if params.leave > 0.0 {
            amount = min(amount, cubic(saturate((1.0-t)*total / params.leave), 0.06, 0.94));
        }
    }
    #{ bypass: amount <= 0.0, uniforms: #{ scaleFactor: 1.0 + (params.zoom - 1.0)*amount, falloff: params.dim * amount } }
}
