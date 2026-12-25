// Shared numbers. All times in this mod are frames at 60 fps; `now` counts the frame on screen as done, so the first
// frame already moves and the last frame of a phase is the rest state.
fn bez(t, x1, y1, x2, y2) {
    if t <= 0.0 { return 0.0; }
    if t >= 1.0 { return 1.0; }
    let lo = 0.0; let hi = 1.0; let s = t;
    for i in 0..12 {                                   // Newton steps held inside a bracket: also safe for x2 = 1
        let r = 1.0 - s;
        let x = 3.0 * x1 * s * r * r + 3.0 * x2 * s * s * r + s * s * s - t;
        if abs(x) < 0.00002 { break; }
        if x > 0.0 { hi = s; } else { lo = s; }
        let d = 3.0 * x1 * r * r + 6.0 * (x2 - x1) * s * r + 3.0 * (1.0 - x2) * s * s;
        let next = if d > 0.0001 { s - x / d } else { -1.0 };
        s = if next > lo && next < hi { next } else { (lo + hi) / 2.0 };
    }
    let r = 1.0 - s;
    3.0 * y1 * s * r * r + 3.0 * y2 * s * s * r + s * s * s
}
fn ease(kind, arriving, t, x1, y1, x2, y2) {
    switch kind {
        "auto" => if arriving { bez(t, 0.13, 1.0, 0.53, 0.98) } else { bez(t, 0.39, 0.04, 1.0, 0.07) },
        "long-tail" => bez(t, 0.13, 1.0, 0.53, 0.98),
        "soft-tail" => bez(t, 0.16, 0.96, 0.49, 0.95),
        "expo" => bez(t, 0.16, 1.0, 0.3, 1.0),
        "glide" => bez(t, 0.2, 0.0, 0.0, 1.0),
        "accelerate" => bez(t, 0.39, 0.04, 1.0, 0.07),
        "settle" => bez(t, 0.07, 0.17, 0.27, 1.0),
        "soft" => bez(t, 0.65, 0.0, 0.35, 1.0),
        "even" => bez(t, 0.25, 0.25, 0.45, 1.0),
        "custom" => bez(t, x1, y1, x2, y2),
        _ => saturate(t)
    }
}
fn rank_of(order, i, n) {
    let last = max(n - 1, 0).to_float();
    switch order {
        "reverse" => last - i,
        "center" => abs(i - last / 2.0) * 2.0,
        "edges" => last - abs(i - last / 2.0) * 2.0,
        _ => i.to_float()
    }
}
fn shuffled(seed, n) {
    let list = [];
    for i in 0..n { list.push(i.to_float()); }
    let i = n - 1;
    while i > 0 {
        let j = min((random(seed, i) * (i + 1)).to_int(), i);
        let keep = list[i]; list[i] = list[j]; list[j] = keep;
        i -= 1;
    }
    list
}
