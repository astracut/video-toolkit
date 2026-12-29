// Pixel parameters are for a picture of `canvas` lines, so drafts, exports and small groups agree.
fn frame(feature, ctx, p) {
    let px = ctx.resolution[1].to_float() / p.canvas;
    let u = #{ px: px };
    if feature == "card" || feature == "pointer" { u.turn = p.angle * PI() / 180.0; }
    if feature == "stroke" { u.turn_a = p.turn_a * PI() / 180.0; u.turn_b = p.turn_b * PI() / 180.0; }
    if feature == "slice" {
        if p.gap == 0.0 && p.shift == 0.0 && p.spin == 0.0 { return #{ bypass: true }; }
        u.x = p.x * px; u.y = p.y * px; u.gap = p.gap * px; u.shift = p.shift * px;
        u.turn = p.angle * PI() / 180.0; u.spin = p.spin * PI() / 180.0;
    }
    if feature == "camera-blur" {
        let v = (abs(p.speed_x) + abs(p.speed_y) + abs(p.grow) * 700.0 + abs(p.spin) * 12.0) * p.shutter / 360.0;
        if v < 1.0 { return #{ bypass: true }; }
        u.speed = [p.speed_x * px, p.speed_y * px]; u.middle = [p.mid_x * px, p.mid_y * px];
        u.grow = p.grow; u.spin = p.spin * PI() / 180.0; u.open = p.shutter / 360.0;
    }
    if feature == "select" {
        if p.right <= p.left { return #{ bypass: true }; }
        u.area = [p.left, p.top, p.right, p.bottom];
    }
    #{ uniforms: u }
}
