// Sizes are pixels of a picture that is `canvas` lines high, so drafts, exports and small groups agree.
fn frame(feature, ctx, p) {
    let px = ctx.resolution[1].to_float() / p.canvas;
    let u = #{ px: px, now: ctx.time };
    if feature == "voice" && p.level <= 0.0 { return #{ bypass: true }; }
    #{ uniforms: u }
}
