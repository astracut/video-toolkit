// One stroke that can be a line, a smile, a sine wave, a voice or an easing curve, and anything between: every
// shape is a height added along the same line, so keyed heights morph without a cut.
uniform vec2 middle;       // px
uniform vec2 along;        // direction of the line
uniform float span;        // px
uniform float thick;       // px
uniform float pinch;
uniform float bend;        // px, sag of the arc
uniform float height;      // px, sine
uniform float waves;
uniform float phase;
uniform float taper;
uniform float voice;       // px, continuous voice line
uniform float detail;
uniform float bars;        // 0 line .. 1 bars
uniform float bar_height;  // px
uniform float pitch;       // px
uniform float bar_width;   // px
uniform float scroll;      // px
uniform float beat;        // time in changes of the voice
uniform float variation;
uniform float rise;        // px, easing curve
uniform float ease[65];
uniform vec4 grip;         // the two control points, 0..1
uniform float handles;
uniform float trim_start;
uniform float trim_end;
uniform float tail;
uniform float glow;        // px
uniform float glow_level;
uniform float reach;       // px, half the tallest shape
uniform int ends;          // 0 round, 1 diamond, 2 square
uniform float start_size;  // px
uniform float end_size;    // px
uniform float hollow;      // px, 0 is solid
uniform float amount;
uniform vec4 ink;
uniform vec4 ink_end;
uniform vec4 point_ink;
uniform float gradient;
//! include noise.glsl
float line_noise(float x, int k) {
    float i = floor(x);
    float f = x - i;
    f = f * f * (3.0 - 2.0 * f);
    return mix(rnd(ivec2(int(i), k), 5), rnd(ivec2(int(i) + 1, k), 5), f);
}
float eased(float t) {
    float x = clamp(t, 0.0, 1.0) * 64.0;
    int i = int(min(floor(x), 63.0));
    float f = x - float(i);
    float b = ease[i];
    float c = ease[i + 1];
    float a = i > 0 ? ease[i - 1] : 2.0 * b - c;
    float d = i < 63 ? ease[i + 2] : 2.0 * c - b;
    return b + 0.5 * f * (c - a + f * (2.0 * a - 5.0 * b + 4.0 * c - d + f * (3.0 * (b - c) + d - a)));
}
float ends_low(float t) {
    float e = clamp(4.0 * t * (1.0 - t), 0.0, 1.0);
    return mix(1.0, e * e * (3.0 - 2.0 * e), taper);
}
// Speech in small: phrases, syllables, and a value per beat.
float loud(float k) {
    int v = int(variation);
    float phrase = smoothstep(0.22, 0.62, line_noise(k * 0.075, v + 31));
    float syllable = 0.35 + 0.65 * line_noise(k * 0.33, v + 32);
    float n = floor(beat);
    float f = beat - n;
    f = f * f * (3.0 - 2.0 * f);
    ivec2 at = ivec2(int(floor(k + 0.5)), v);
    float quick = mix(rnd(at, int(n) + 60), rnd(at, int(n) + 61), f);
    return mix(0.10, 1.0, phrase) * syllable * (0.30 + 0.70 * quick);
}
float curve(float x) {
    float t = x / span + 0.5;
    float y = 0.0;
    if (bend != 0.0) {
        float b = abs(bend);
        float r = (0.25 * span * span + b * b) / (2.0 * b);
        y += sign(bend) * (0.5 * b - x * x / (r + sqrt(max(r * r - x * x, 0.0))));
    }
    float low = ends_low(t);
    if (height != 0.0) { y -= height * low * sin(2.0 * PI * (waves * t + phase)); }
    if (voice != 0.0) {
        float s = (x + scroll) / span * detail;
        int v = int(variation);
        float n = sin(2.0 * PI * s + 3.0 * line_noise(s * 0.7, v + 41)) * (0.30 + 0.70 * line_noise(s * 0.9 + beat * 0.5, v + 42))
                + 0.55 * sin(2.0 * PI * s * 2.37 + 1.0) * line_noise(s * 1.3 - beat * 0.4, v + 43)
                + 0.30 * sin(2.0 * PI * s * 4.9 + 2.0) * line_noise(s * 1.9 + beat * 0.6, v + 44);
        y -= voice * low * 0.72 * n * (0.25 + 0.75 * smoothstep(0.2, 0.7, line_noise(s * 0.31 + beat * 0.2, v + 45)));
    }
    if (rise != 0.0) { y += rise * (0.5 - eased(t)); }
    return y;
}
float to_segment(vec2 p, vec2 a, vec2 b) {
    vec2 d = b - a;
    float l = dot(d, d);
    return length(p - a - d * (l > 0.0 ? clamp(dot(p - a, d) / l, 0.0, 1.0) : 0.0));
}
// Nearest place of the curve between x0 and x1: distance and where.
vec2 to_curve(vec2 p, float x0, float x1, float wide, int steps) {
    float a = clamp(p.x - wide, x0, x1);
    float b = clamp(p.x + wide, x0, x1);
    float gap = (b - a) / float(steps);
    vec2 last = vec2(a, curve(a));
    float best = 1e9;
    float at = a;
    for (int i = 1; i <= steps; i++) {
        float x = a + gap * float(i);
        vec2 q = vec2(x, curve(x));
        float d = to_segment(p, last, q);
        if (d < best) { best = d; at = x - gap * 0.5; }
        last = q;
    }
    if (gap > 0.6) {
        // Again, finer, round the nearest piece.
        float a2 = max(at - gap, x0);
        float b2 = min(at + gap, x1);
        float g2 = (b2 - a2) / 10.0;
        last = vec2(a2, curve(a2));
        best = 1e9;
        for (int i = 1; i <= 10; i++) {
            float x = a2 + g2 * float(i);
            vec2 q = vec2(x, curve(x));
            float d = to_segment(p, last, q);
            if (d < best) { best = d; at = x - g2 * 0.5; }
            last = q;
        }
    }
    return vec2(best, at);
}
float radius_at(float x) {
    float t = clamp(x / span + 0.5, 0.0, 1.0);
    return thick * 0.5 * mix(1.0, sqrt(max(4.0 * t * (1.0 - t), 0.0)), pinch);
}
float mark(vec2 p, float size) {
    vec2 a = abs(p);
    if (ends == 1) { return (a.x + a.y - size * 0.5) * 0.70711; }
    if (ends == 2) { return max(a.x, a.y) - size * 0.5; }
    return length(p) - size * 0.5;
}
float covered(float d) { return clamp(0.5 - d, 0.0, 1.0); }
// Ink over ink, both with straight alpha.
vec4 over(vec4 top, vec4 below) {
    float a = top.a + below.a * (1.0 - top.a);
    return a > 0.0001 ? vec4((top.rgb * top.a + below.rgb * below.a * (1.0 - top.a)) / a, a) : vec4(top.rgb, 0.0);
}
vec4 effect(vec2 uv) {
    vec2 g = uv * resolution - middle;
    vec2 p = vec2(dot(g, along), dot(g, vec2(-along.y, along.x)));
    float x0 = (min(trim_start, trim_end) - 0.5) * span;
    float x1 = (max(trim_start, trim_end) - 0.5) * span;
    float big = max(max(thick, bar_width * bars), max(max(start_size, end_size), handles > 0.0 ? thick * 6.0 : 0.0));
    float room = big + glow + 2.0;
    vec4 none = vec4(ink.rgb, 0.0);
    if ((x1 - x0 <= 0.0 && max(start_size, end_size) <= 0.0) || abs(p.y) > reach + room || p.x < x0 - room || p.x > x1 + room) {
        if (handles <= 0.0 || abs(p.y) > reach + room + abs(rise) * 2.0 || abs(p.x) > span + room) { return none; }
    }
    float d = 1e9;
    float where_at = p.x;
    if (x1 > x0) {
        if (bars <= 0.0) {
            vec2 n = to_curve(p, x0, x1, thick * 0.5 + glow + 1.5, glow > 0.0 ? 20 : 12);
            where_at = n.y;
            d = n.x - radius_at(n.y);
        } else {
            float first = floor((p.x + scroll) / pitch + 0.5);
            float half_gap = pitch * 0.5 * (1.0 - bars) * (1.0 + 0.02 * (1.0 - bars));
            for (int i = -2; i <= 2; i++) {
                float k = first + float(i);
                float x = k * pitch - scroll;
                // A bar grows in and out at the ends of the stroke while it scrolls.
                float there = clamp(min(x - x0, x1 - x) / pitch + 0.5, 0.0, 1.0);
                if (bars < 1.0) {
                    float a = clamp(x - half_gap, x0, x1);
                    float b = clamp(x + half_gap, x0, x1);
                    if (b > a) {
                        vec2 n = to_curve(p, a, b, pitch * 2.0, 6);
                        float e = n.x - mix(radius_at(n.y), min(radius_at(n.y), bar_width * 0.5), bars);
                        if (e < d) { d = e; where_at = n.y; }
                    }
                }
                if (there > 0.0) {
                    float t = x / span + 0.5;
                    float r = mix(radius_at(x), bar_width * 0.5, bars) * there;
                    float tall = max(bar_height * bars * there * loud(k) * ends_low(t) - r, 0.0);
                    float y = curve(clamp(x, x0, x1));
                    float e = to_segment(p, vec2(x, y - tall), vec2(x, y + tall)) - r;
                    if (e < d) { d = e; where_at = x; }
                }
            }
        }
    }
    float t = clamp(where_at / span + 0.5, 0.0, 1.0);
    float done = clamp((where_at - x0) / max(x1 - x0, 0.001), 0.0, 1.0);
    float back = trim_end < trim_start ? 1.0 - done : done;
    float fade = mix(1.0, back * back * (3.0 - 2.0 * back), tail);
    float thin = clamp(2.0 * radius_at(where_at), 0.0, 1.0);          // under one pixel a stroke gets fainter, not thinner
    vec4 tone = mix(ink, mix(ink, ink_end, smoothstep(0.0, 1.0, t)), gradient);
    float a = covered(d + 0.5 * (thin - 1.0) * step(thin, 0.999)) * mix(1.0, thin, step(thin, 0.999)) * fade;
    if (glow > 0.0) {
        float x = max(d, 0.0) / glow;
        float halo = (0.55 * exp(-9.0 * x) + 0.45 * exp(-3.2 * x)) * clamp(1.0 - x * x, 0.0, 1.0) * glow_level * fade;
        a = a + halo * (1.0 - a);
    }
    vec4 o = vec4(tone.rgb, a * tone.a);
    // End points, and the handles of the easing curve.
    float xs = (trim_start - 0.5) * span;
    float xe = (trim_end - 0.5) * span;
    vec2 from_at = vec2(xs, curve(xs));
    vec2 to_at = vec2(xe, curve(xe));
    if (handles > 0.0) {
        vec2 c0 = vec2(-0.5 * span, curve(-0.5 * span));
        vec2 c1 = vec2(0.5 * span, curve(0.5 * span));
        vec2 h0 = c0 + vec2(grip.x * span, -grip.y * rise) * handles;
        vec2 h1 = c1 - vec2((1.0 - grip.z) * span, -(1.0 - grip.w) * rise) * handles;
        float fine = max(thick * 0.28, 1.0);
        float l = min(to_segment(p, c0, h0), to_segment(p, c1, h1)) - fine * 0.5;
        o = over(o, vec4(point_ink.rgb, covered(l) * 0.55 * handles));
        float size = max(thick * 2.6, 8.0 * fine) * handles;
        float m = min(mark(p - h0, size), mark(p - h1, size));
        o = over(vec4(point_ink.rgb, covered(m)), o);
    }
    for (int i = 0; i < 2; i++) {
        float size = i == 0 ? start_size : end_size;
        if (size <= 0.0) { continue; }
        float m = mark(p - (i == 0 ? from_at : to_at), size);
        float hole = hollow > 0.0 ? covered(m + hollow) : 0.0;
        o = over(vec4(point_ink.rgb, covered(m) * min(size, 1.0)), o);
        o.a *= 1.0 - hole;
    }
    vec2 at = uv * resolution;
    float shown = o.a * amount;
    if (glow > 0.0 && shown < 0.98) { shown = clamp(shown + bell(ivec2(at), 11) / 255.0, 0.0, 1.0); }
    return vec4(o.rgb, shown);
}
