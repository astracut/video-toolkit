// Pixel parameters are for a picture whose short side is 1080: the same look in a small preview, in 4K and upright.
fn unit(ctx) { min(ctx.resolution[0], ctx.resolution[1]).to_float() / 1080.0 }
fn rad(d) { d * PI() / 180.0 }
fn bez(t, x1, y1, x2, y2) {
    if t <= 0.0 { return 0.0; }
    if t >= 1.0 { return 1.0; }
    let s = t;
    for i in 0..8 {
        let r = 1.0 - s;
        let x = 3.0 * x1 * s * r * r + 3.0 * x2 * s * s * r + s * s * s - t;
        let d = 3.0 * x1 * r * r + 6.0 * (x2 - x1) * s * r + 3.0 * (1.0 - x2) * s * s;
        if abs(d) < 0.0001 { break; }
        s = clamp(s - x / d, 0.0, 1.0);
    }
    let r = 1.0 - s;
    3.0 * y1 * s * r * r + 3.0 * y2 * s * s * r + s * s * s
}
// Picture pixel -> card pixel, as three rows. "box": centre, size and turn. "corners": the four corners on the
// picture (a tilted card), width and height being the card's own size.
fn card(ctx, p) {
    let px = unit(ctx);
    let rx = ctx.resolution[0].to_float(); let ry = ctx.resolution[1].to_float();
    let w = max(p.width, 1.0) * px; let h = max(p.height, 1.0) * px;
    let out = #{ half_box: [w * 0.5, h * 0.5], corner: min(p.corner, min(p.width, p.height) * 0.5) * px, px: px };
    if p.place == "corners" {
        let x0 = p.tl_x * rx; let y0 = p.tl_y * ry; let x1 = p.tr_x * rx; let y1 = p.tr_y * ry;
        let x2 = p.br_x * rx; let y2 = p.br_y * ry; let x3 = p.bl_x * rx; let y3 = p.bl_y * ry;
        let sx = x0 - x1 + x2 - x3; let sy = y0 - y1 + y2 - y3;
        let dx1 = x1 - x2; let dy1 = y1 - y2; let dx2 = x3 - x2; let dy2 = y3 - y2;
        let det = dx1 * dy2 - dx2 * dy1;
        if abs(det) > 0.001 {
            let g = (sx * dy2 - dx2 * sy) / det; let k = (dx1 * sy - sx * dy1) / det;
            let a = x1 - x0 + g * x1; let b = x3 - x0 + k * x3; let c = x0;
            let d = y1 - y0 + g * y1; let e = y3 - y0 + k * y3; let f = y0;
            let all = a * (e - f * k) - b * (d - f * g) + c * (d * k - e * g);
            if abs(all) > 0.001 {
                let u = [(e - f * k) / all, (c * k - b) / all, (b * f - c * e) / all];
                let v = [(f * g - d) / all, (a - c * g) / all, (c * d - a * f) / all];
                let z = [(d * k - e * g) / all, (b * g - a * k) / all, (a * e - b * d) / all];
                out.card_x = [(u[0] - 0.5 * z[0]) * w, (u[1] - 0.5 * z[1]) * w, (u[2] - 0.5 * z[2]) * w];
                out.card_y = [(v[0] - 0.5 * z[0]) * h, (v[1] - 0.5 * z[1]) * h, (v[2] - 0.5 * z[2]) * h];
                out.card_w = z;
                return out;
            }
        }
    }
    let c = cos(rad(p.angle)); let s = sin(rad(p.angle));
    let mx = p.center_x * rx; let my = p.center_y * ry;
    out.card_x = [c, s, -c * mx - s * my];
    out.card_y = [-s, c, s * mx - c * my];
    out.card_w = [0.0, 0.0, 1.0];
    out
}
