fn frame(feature, ctx, params) {
    let t = ctx.local_frame.to_float() / max(1.0, (ctx.duration_frames - 1).to_float());
    if feature == "recall" {
        let ramp = smoothstep(params.hold, min(1.0,params.hold+params.restore), t);
        return #{ uniforms: #{ desaturate: params.mono * (1.0-ramp) } };
    }
    if feature == "blackout" {
        let cover = params.dim;
        if ctx.duration_frames > 2 && params.fade > 0.0 {
            cover *= smoothstep(0.0, params.fade, min(t,1.0-t));
        }
        return #{ uniforms: #{ cover: cover } };
    }
    if feature == "burst" {
        let v = 1.0-t;
        return #{ uniforms: #{ level: v*v*v } };
    }
    let tick = ctx.local_frame.to_float();
    if feature == "bars" { return #{ uniforms: #{ tick: tick } }; }
    #{ uniforms: #{ tick: tick, phase: 0.15 + t*1.68 } }
}
