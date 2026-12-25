// "count" and "type-on": first the string of this frame (content), then where its letters go (glyphs).
fn is_digit(c) { c >= '0' && c <= '9' }
// The number written in a text: where it is, its value and how it is written.
fn read_number(text) {
    let c = []; for x in text.chars() { c.push(x); }
    let n = c.len(); let a = 0;
    while a < n && !is_digit(c[a]) { a += 1; }
    if a >= n { return (); }
    let b = a; let marks = [];
    while b < n {
        if is_digit(c[b]) { b += 1; continue; }
        let mark = c[b] == ',' || c[b] == '.' || c[b] == '\'' || c[b] == '\u2019';
        let gap = c[b] == ' ' || c[b] == '\u00a0' || c[b] == '\u202f';
        if !(mark || gap) || b + 1 >= n || !is_digit(c[b + 1]) { break; }
        if gap && (b + 3 >= n || !is_digit(c[b + 2]) || !is_digit(c[b + 3]) || (b + 4 < n && is_digit(c[b + 4]))) { break; }
        marks.push(b); b += 1;
    }
    let point = -1;                                                         // place of the decimal mark
    if marks.len() > 0 {
        let last = marks[marks.len() - 1];
        let same = 0; for m in marks { if c[m] == c[last] { same += 1; } }
        if (c[last] == ',' || c[last] == '.') && same == 1 && (c[last] == '.' || b - last != 4) { point = last; }
    }
    let group = "";
    for m in marks { if m != point { group = c[m].to_string(); } }
    let digits = ""; for i in a..b { if is_digit(c[i]) { digits += c[i]; } }
    let decimals = if point >= 0 { b - point - 1 } else { 0 };
    let minus = a > 0 && (c[a - 1] == '-' || c[a - 1] == '\u2212') && (a == 1 || c[a - 2] == ' ');
    let value = parse_float(digits) / (10.0 ** decimals);
    #{ from: if minus { a - 1 } else { a }, upto: b, value: if minus { -value } else { value }, decimals: decimals,
       group: group, point: if point >= 0 { c[point].to_string() } else { if group == "." { "," } else { "." } } }
}
fn whole_digits(value) { max(1, floor(abs(value) + 0.0000001).to_int().to_string().len()) }

fn content(feature, text, ctx, p) {
    let now = (ctx.local_frame + 1) * 60.0 / ctx.rate;
    let whole = ctx.duration * 60.0;
    if feature == "type-on" {
        let c = []; for x in text.chars() { c.push(x); }
        let n = c.len();
        let times = []; let at = p.start;
        for i in 0..n {                                                     // when each letter is struck
            times.push(at);
            at += p.step * (1.0 + 0.9 * p.uneven * (2.0 * random(ctx.seed, i) - 1.0));
            if c[i] == ' ' || c[i] == '\n' || c[i] == ',' || c[i] == '.' { at += p.pause; }
        }
        let done = if n > 0 { times[n - 1] } else { 0.0 };
        now *= max(1.0, (done + if ctx.phase == "combo" { 1.0 } else { 14.0 }) / max(whole, 1.0));
        let k = 0; while k < n && times[k] < now { k += 1; }
        let since = if k == 0 { now } else { now - times[k - 1] };          // frames since the last strike
        let struck = k;
        if ctx.phase == "out" { k = n - k; times = []; }
        // Never between a letter and its accent, joiner or skin tone.
        while k > 0 && k < n && ((c[k] >= '\u0300' && c[k] <= '\u036f') || c[k] == '\u200d' || c[k] == '\ufe0f' || c[k - 1] == '\u200d'
            || (c[k] >= '\U0001f3fb' && c[k] <= '\U0001f3ff')) { k += 1; }
        let sign = switch p.caret { "bar" => "|", "block" => "\u2588", "line" => "_", _ => "" };
        let out = ""; let source = []; let mark = -1;
        // Every line gets two carets, one in front and one at the hand or at its end. All but one are hidden, so the
        // line keeps its middle and the letters stand where the plain title has them.
        let i = 0;
        loop {
            let e = i; while e < n && c[e] != '\n' { e += 1; }
            if sign != "" { out += sign; source.push(-1); }
            let here = mark < 0 && k >= i && k <= e;
            for j in i..e {
                if here && j == k && sign != "" { mark = source.len(); out += sign; source.push(-1); }
                out += c[j]; source.push(j);
            }
            if sign != "" && !(here && k < e) { if here { mark = source.len(); } out += sign; source.push(-1); }
            if e >= n { break; }
            out += "\n"; source.push(-1);
            i = e + 1;
        }
        let alpha = 1.0;
        if (struck == 0 || struck >= n) && p.blink > 0.0 {                  // idle: 40 % on, 16 % out, 24 % off, 20 % in
            let b = (since / p.blink) % 1.0;
            alpha = 1.0 - smoothstep(0.40, 0.56, b) + smoothstep(0.80, 1.0, b);
        }
        if ctx.phase != "combo" { alpha *= 1.0 - smoothstep(whole - 10.0, whole - 1.0, (ctx.local_frame + 1) * 60.0 / ctx.rate); }
        this.source = source; this.mark = mark; this.alpha = alpha; this.now = now; this.times = times;
        this.typed = k;
        for j in 0..source.len() { if source[j] >= k { source[j] = -2; } }
        this.source = source;
        return out;
    }
    // count
    let own = p.source != "values";
    let r = if own { read_number(text) } else { #{ from: 0, upto: 0, value: p.to, decimals: p.decimals, group: ",", point: "." } };
    this.plain = true;
    if r == () { return (); }
    let group = r.group; let point = r.point;
    switch p.format {
        "comma" => { group = ","; point = "."; }
        "point" => { group = "."; point = ","; }
        "space" => { group = "\u202f"; point = ","; }
        "plain" => { group = ""; point = "."; }
    }
    let head = if own { text.sub_string(0, r.from) } else { p.prefix };
    let tail = if own { text.sub_string(r.upto) } else { p.suffix };
    let begin = p.from; let goal = r.value; let decimals = r.decimals;
    let settle = if ctx.phase == "in" && p.tabular { 14.0 } else { 0.0 };   // equal widths relax to the font's own widths
    let length = max(p.length, 1.0);
    now *= max(1.0, (p.start + length + settle) / max(whole, 1.0));
    if ctx.phase == "in" && now >= p.start + length + settle && own && p.format == "auto" { return (); }
    let t = saturate((now - p.start) / length);
    let kind = p.curve; let x1 = p.x1; let y1 = p.y1; let x2 = p.x2; let y2 = p.y2;
    let e = ease(kind, true, t, x1, y1, x2, y2);
    let unit = 10.0 ** decimals;
    let value = if t >= 1.0 { goal } else { begin + (goal - begin) * e };
    let steps = round(value * unit).to_int(); let aim = round(goal * unit).to_int();
    let below = begin < 0.0 || goal < 0.0;
    let places = max(whole_digits(begin), whole_digits(goal));
    let digits = abs(steps).to_string(); let size = places + decimals;
    while digits.len() < size { digits = "0" + digits; }
    let last_digits = abs(aim).to_string(); while last_digits.len() < size { last_digits = "0" + last_digits; }

    let cut = head.len(); while cut > 0 && head[cut - 1] != '\n' { cut -= 1; }
    let line_end = 0; while line_end < tail.len() && tail[line_end] != '\n' { line_end += 1; }
    if !p.tabular {                                                         // the font's own widths: just the string
        let i = 0; while i < places - 1 && digits[i] == '0' { i += 1; }
        let out = if steps < 0 { "-" } else { "" };
        while i < size {
            if i == places { out += point; }
            out += digits[i];
            if i < places - 1 && (places - 1 - i) % 3 == 0 && group != "" { out += group; }
            i += 1;
        }
        return head + out + tail;
    }
    let side = "0";
    let out = head.sub_string(0, cut) + side + head.sub_string(cut);
    let l0 = cut;
    let minus = -1; if below { minus = out.len(); out += "-"; }
    let start_of_number = out.len(); let first = -1; let last_first = -1; let relax = []; let i = 0;
    for d in digits.chars() {
        let left_of_point = places - i;                                     // digits from here to the decimal mark
        if i == places && decimals > 0 { out += point; relax.push(0.0); }
        else if i > 0 && left_of_point > 0 && left_of_point % 3 == 0 && group != "" { out += group; relax.push(0.0); }
        if first < 0 && (d != '0' || i >= places - 1) { first = out.len(); }
        if last_first < 0 && (last_digits[i] != '0' || i >= places - 1) { last_first = out.len(); }
        out += d;
        // From when on is this digit the final one? Find where the curve crosses it, then relax over 12 frames.
        let ready = 0.0;
        if settle > 0.0 && goal != begin {
            let weight = 10.0 ** (size - 1 - i);
            let floor_of = floor(abs(aim) / weight) * weight;
            let edge = if below { goal } else if goal > begin { (floor_of - 0.5) / unit } else { (floor_of + weight - 0.5) / unit };
            let want = saturate((edge - begin) / (goal - begin));
            let lo = 0.0; let hi = 1.0;
            if want > 0.0 { for step in 0..9 { let m = (lo + hi) / 2.0; if ease(kind, true, m, x1, y1, x2, y2) < want { lo = m; } else { hi = m; } } } else { hi = 0.0; }
            ready = smoothstep(0.0, 12.0, now - p.start - hi * length);
        }
        relax.push(ready);
        i += 1;
    }
    let end_of_number = out.len();
    out += tail.sub_string(0, line_end) + side;
    let l1 = out.len();
    out += tail.sub_string(line_end);
    this.plain = false;
    this.map = #{ l0: l0, l1: l1, minus: minus, below: steps < 0, a: start_of_number, b: end_of_number, first: first, last_first: last_first, relax: relax };
    out
}
fn hide_untyped(layout, p, source, mark, alpha, now, times) {
    let out = [];
    let trail = p.trail && times.len() > 0; let span = p.trail_frames;
    // Two carets make each line wider, which can move the title by a pixel: take that back.
    let c = if p.caret == "none" || layout.glyphs.len() == 0 { 0.0 } else { layout.glyphs[0].advance };
    let width = layout.size[0];
    let back = if c > 0.0 { drawn_off(width - 2.0 * c) - drawn_off(width) } else { 0.0 };
    let r = p.trail_color[0]; let g1 = p.trail_color[1]; let b = p.trail_color[2];
    for g in layout.glyphs {
        let c = layout.graphemes[g.grapheme].chars[0];
        if c == mark {
            let k = p.caret_size;
            let change = #{ glyph: g.index, opacity: alpha, scale: [k, k], offset: [back, 0.0] };
            if p.caret_tint { change.color = p.caret_color; }
            out.push(change);
            continue;
        }
        let from = source[c];
        if from < 0 { out.push(#{ glyph: g.index, opacity: 0.0 }); continue; }
        let w = if trail { 1.0 - (now - times[from]) / span } else { 0.0 };
        if w > 0.0 { out.push(#{ glyph: g.index, color: [r, g1, b, min(w, 1.0)], offset: [back, 0.0] }); }
        else if abs(back) > 0.001 { out.push(#{ glyph: g.index, offset: [back, 0.0] }); }
    }
    out
}
// The editor draws a title from a whole pixel that depends on its width. This is that place against the true middle,
// between -1.5 and -0.5 px, for a title that stands on a whole pixel.
fn drawn_off(width) { width / 2.0 - floor(ceiling(width + 2.0) / 2.0) }
// Equal digit widths and a fixed edge. `map` says which characters of this frame's string are what.
fn place_number(layout, p, map) {
    let list = [];                                                          // the glyphs of the number's own line
    for g in layout.glyphs {
        let c = layout.graphemes[g.grapheme].chars[0];
        if c >= map.l0 && c < map.l1 { list.push([g.index, c, g.x, g.advance, layout.graphemes[g.grapheme].text]); }
    }
    let n = list.len();
    if n < 3 { return []; }
    // A hidden zero stands on both sides: its width is the width of every digit.
    let slot = list[0][3]; let x0 = list[1][2]; let x1 = list[n - 2][2] + list[n - 2][3];
    let a = map.a; let b = map.b; let first = map.first; let last_first = map.last_first; let relax = map.relax;
    let extra = []; let sum = 0.0; let xa = -1.0; let xf = -1.0; let xl = -1.0; let hidden = 0.0; let last_hidden = 0.0;
    for g in list {
        let c = g[1]; let d = 0.0;
        if c >= a && c < b {
            if xa < 0.0 { xa = g[2]; }
            if c == first { xf = g[2]; hidden = sum; }
            if c == last_first { xl = g[2]; last_hidden = sum; }
            if g[4] >= "0" && g[4] <= "9" { d = (slot - g[3]) * (1.0 - relax[c - a]); }
        }
        extra.push(d); sum += d;
    }
    hidden += xf - xa; last_hidden += xl - xa;
    let minus_width = 0.0;                                                  // a minus sign that is not shown now
    if map.minus >= 0 && !map.below { for g in list { if g[1] == map.minus { minus_width = xa - g[2]; } } }
    let width = layout.size[0];
    let wide = x1 - x0 + sum; let middle = width / 2.0;
    let last_wide = wide - last_hidden - minus_width; let seen = wide - hidden - minus_width;
    let start = switch p.anchor {
        "center" => middle - seen / 2.0,
        "right" => middle + last_wide / 2.0 - seen,
        _ => middle - last_wide / 2.0
    };
    // The editor puts a title on whole pixels by its width, so the string of this frame can stand up to 1 px off.
    start += drawn_off(last_wide) * relax[relax.len() - 1] - (1.0 - relax[relax.len() - 1]) - drawn_off(width);
    let out = []; let before = 0.0;
    for i in 0..n {
        let g = list[i]; let c = g[1];
        if i == 0 || i == n - 1 || (c >= a && c < first) || (c == map.minus && !map.below) {
            out.push(#{ glyph: g[0], opacity: 0.0 });
            before += extra[i];
            continue;
        }
        let x = start + g[2] - x0 + before + extra[i] / 2.0;
        if c >= a { x -= hidden + minus_width; }
        before += extra[i];
        let move = x - g[2];
        if abs(move) > 0.001 { out.push(#{ glyph: g[0], offset: [move, 0.0] }); }
    }
    out
}
