fn frame(feature, ctx, params) {
    let t = ctx.local_frame.to_float() / max(1.0, (ctx.duration_frames - 1).to_float());
    if feature == "exclude" {
        let p = if ctx.duration_frames < 3 { 1.0 } else { saturate(t / params.draw) };
        return #{ uniforms: #{ drawPhase: p } };
    }
    let level = 1.0;
    if ctx.duration_frames > 2 && params.fade > 0.0 {
        level = smoothstep(0.0, params.fade, min(t,1.0-t));
    }
    if feature == "lantern" {
        let opening = 1.0 - smoothstep(0.0,0.42,t);
        return #{ uniforms: #{ level: level, opening: opening } };
    }
    #{ uniforms: #{ level: level } }
}
