// "rise" and "ink-wave". The editor makes room around a title for the SUM of all letter offsets, so a letter that is
// not visible gets no offset, and the sum has a limit (a 4K export would refuse the picture otherwise).
fn glyphs(feature, layout, ctx, p) {
    if feature == "count" { return if this.plain == false { place_number(layout, p, this.map) } else { [] }; }
    if feature == "type-on" { return if this.source == () { [] } else { hide_untyped(layout, p, this.source, this.mark, this.alpha, this.now, this.times) }; }
    let whole = ctx.duration * 60.0;
    let now = (ctx.local_frame + 1) * 60.0 / ctx.rate;
    let leaving = ctx.phase == "out";
    let ink = feature == "ink-wave";
    let mode = p.unit; let em = layout.font_size;

    let unit_of = []; let left = []; let right = []; let line_of = []; let base = [];
    let last_grapheme = -9; let last_line = -1;
    for g in layout.glyphs {
        let line = layout.graphemes[g.grapheme].line;
        // A space has no glyph: a gap in the count starts a word, so "fast," stays one unit.
        let fresh = mode == "letter" || line != last_line || (mode == "word" && g.grapheme != last_grapheme + 1);
        if fresh { left.push(g.x); right.push(g.x + g.advance); line_of.push(line); base.push(g.y); }
        else { right[right.len() - 1] = g.x + g.advance; }
        unit_of.push(left.len() - 1);
        last_grapheme = g.grapheme; last_line = line;
    }
    let n = left.len();
    if n == 0 { return []; }

    let begins = []; let end = 0.0;
    let i = 0; let row = 0;
    while i < n {
        let j = n;
        if p.by_line { j = i; while j < n && line_of[j] == line_of[i] { j += 1; } }
        let mixed = if p.order == "random" { shuffled(ctx.seed + row, j - i) } else { [] };
        for k in 0..(j - i) {
            let rank = if p.order == "random" { mixed[k] } else { rank_of(p.order, k, j - i) };
            let at = p.start + row * p.line_delay + rank * p.stagger;
            begins.push(at); end = max(end, at);
        }
        i = j; row += 1;
    }
    let length = max(p.length, 1.0);
    // Always finishes inside the phase: when the units need longer, everything runs faster.
    let pace = max(1.0, (end + length) / max(whole, 1.0));
    now *= pace;

    let way = p.angle * PI() / 180.0;
    let far = if leaving { p.distance * em } else { -p.distance * em };     // arrives from behind, leaves ahead
    let dx = sin(way) * far; let dy = -cos(way) * far;
    let grow = p.scale; let turn = if ink { 0.0 } else { p.turn };
    let grouped = mode != "letter" && (grow != 1.0 || turn != 0.0);
    let kind = p.curve; let x1 = p.x1; let y1 = p.y1; let x2 = p.x2; let y2 = p.y2;
    let fade = p.fade; let tint = !ink && p.tint; let ahead = ink && p.ahead > 0.0;

    // One value per unit, then one change per letter.
    let far_of = []; let seen = []; let tone = [];
    for u in 0..n {
        let since = now - begins[u];
        let t = saturate(since / length);
        let e = ease(kind, !leaving, t, x1, y1, x2, y2);
        far_of.push(if leaving { e } else { 1.0 - e });
        if ink {
            let q = if leaving { 1.0 - t } else { t };                     // 0 = away, 1 = at rest
            seen.push(if q >= 1.0 { 1.0 } else if q <= 0.0 && !ahead { 0.0 } else { 0.1 + 0.4 * q });
        } else if leaving {
            // The exit is gone at 80 % of its way: letters fade while they are fastest.
            let gone = if t >= 1.0 { 1.0 } else if fade <= 0.0 { 0.0 } else { smoothstep(length * 0.8 - fade, length * 0.8, since) };
            seen.push(1.0 - gone);
        } else {
            let f = if since <= 0.0 { 0.0 } else if fade <= 0.0 { 1.0 } else { saturate(since / fade) };
            seen.push(1.0 - (1.0 - f) * (1.0 - f));
        }
        if tint { let w = saturate(since / p.tint_frames); tone.push(if leaving { w } else { 1.0 - w }); }
    }
    let out = []; let reach = 0.0;
    for g in layout.glyphs {
        let u = unit_of[g.index];
        let f = far_of[u]; let o = seen[u];
        if o <= 0.002 { out.push(#{ glyph: g.index, opacity: 0.0 }); continue; }
        if f == 0.0 && o >= 1.0 && (!tint || tone[u] <= 0.0) { continue; }
        let k = 1.0 + (grow - 1.0) * f;
        let ox = dx * f; let oy = dy * f;
        if grouped {                                                       // a word turns and grows about its own middle
            let mx = (left[u] + right[u]) / 2.0;
            let cx = g.x + g.advance / 2.0 - mx;
            let a = turn * f * PI() / 180.0;
            ox += cx * k * cos(a) - cx; oy += cx * k * sin(a);
        }
        reach += max(abs(ox), abs(oy));
        let change = #{ glyph: g.index, offset: [ox, oy], scale: [k, k], rotation: turn * f, opacity: o };
        if tint && tone[u] > 0.0 { change.color = [p.tint_color[0], p.tint_color[1], p.tint_color[2], tone[u]]; }
        out.push(change);
    }
    let room = 1500.0 * min(ctx.resolution[0], ctx.resolution[1]) / 1080.0;
    if reach > room {
        let cut = room / reach;
        for i in 0..out.len() {
            if out[i].offset != () { out[i].offset = [out[i].offset[0] * cut, out[i].offset[1] * cut]; }
        }
    }
    out
}
// The passes of "ink-wave". Lengths are pixels of a 1080-line picture.
fn frame(feature, ctx, p) {
    let px = min(ctx.resolution[0], ctx.resolution[1]) / 1080.0;
    let sigma = p.blur * px;
    let stride = max(1.0, (sigma * 3.0 - 12.5) / 28.0);
    let spread = max(1.6, sigma * 0.3);                                    // quarter-size pixels
    let halo = max(p.halo_size * px * 0.25 * 0.45, 0.6);
    #{ passes: #{
        bx: #{ sigma: sigma, stride: stride, dir: [1.0, 0.0], rate: p.length / p.blur_frames },
        by: #{ sigma: sigma, stride: stride, dir: [0.0, 1.0], rate: p.length / p.blur_frames },
        tx: #{ spread: spread, dir: [1.0, 0.0], first: true },
        ty: #{ spread: spread, dir: [0.0, 1.0], first: false },
        hx: #{ sigma: halo, dir: [1.0, 0.0], first: true, on: p.halo > 0.0 },
        hy: #{ sigma: halo, dir: [0.0, 1.0], first: false, on: p.halo > 0.0 },
        paint: #{ unit_frames: p.length, fade: p.fade, tint_frames: p.tint_frames, grain_step: ctx.local_frame.to_float() },
    } }
}
