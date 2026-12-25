uniform float px; uniform float now;
uniform float cam_x; uniform float cam_y; uniform float zoom;
uniform float x; uniform float y; uniform float count; uniform float pitch; uniform float width; uniform float height; uniform float rough; uniform float take;
uniform float front; uniform float band; uniform float kick; uniform float upto; uniform float tremble;
uniform float stand; uniform float floor_y; uniform float even; uniform float people; uniform float body; uniform float tall; uniform float hop; uniform float beat; uniform float arms; uniform float dance;
uniform float first; uniform float ring_x; uniform float ring_y; uniform float ring_r; uniform vec4 over_ink;
uniform float rim; uniform float light_x; uniform float light_y; uniform float lit; uniform float level;
uniform vec4 ink; uniform vec4 dull; uniform vec4 glow;
float h1(float n) { return fract(sin(n * 127.1 + 11.7) * 43758.5453); }
float box(vec2 p, vec2 b, float r) { r = min(r, min(b.x, b.y)); vec2 q = abs(p) - b + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }
float meld(float a, float b, float k) { float h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0); return mix(b, a, h) - k * h * (1.0 - h); }
float voice(float i) {
    float s = take * 7.31;
    float phrase = 0.5 + 0.5 * pow(abs(sin(i * 0.19 + s)), 0.7);
    float syll = 0.25 + 0.75 * pow(abs(sin(i * 0.62 + s * 1.7 + 1.1 * sin(i * 0.23 + s))), 1.2);
    return clamp(phrase * syll * (0.72 + 0.5 * h1(i + take * 31.0)), 0.08, 1.0);
}
float figure(vec2 w, float n) {
    float mid = x + n * pitch;
    float r = h1(n * 3.7 + take * 13.0), r2 = h1(n * 9.1 + take * 5.0);
    float m = smoothstep(front - band, front + band, mid);                  // 1 = still a mumble
    float v = voice(n);
    float mumble = rough * (0.35 + 0.65 * v * (1.0 + tremble * 0.8 * sin(now * (17.0 + 11.0 * r) + n * 1.7)));
    float edge = (mid - front) / band;
    float jump = kick * exp(-edge * edge * 1.4);
    float h = height * mix(mix(v, 0.62 + 0.38 * r, even) * (1.0 + jump), mumble, m);
    h *= 1.0 + dance * (0.35 * sin(6.28318 * (beat + r)) + 0.35 * sin(6.28318 * (beat * 0.5 + r2 * 2.0)));
    h *= smoothstep(upto + pitch * 0.5, upto - pitch * 2.5, mid);
    if (h < 1.0) { return 1e4; }
    h = max(h, width);
    h = mix(h, tall * (0.86 + 0.28 * r), people);
    float up = hop * abs(sin(3.14159 * (beat + 0.16 * r2))) * (0.55 + 0.45 * r) * people;
    float st = clamp(stand * 1.7 - 0.7 * h1(n * 2.3 + take), 0.0, 1.0);          // they come down one by one
    float top = mix(y - h * 0.5, floor_y - h, st) - up;
    float end = mix(y + h * 0.5, floor_y, st) + people * tall * 1.6;
    float sx = (r - 0.5) * people * pitch * 0.22;
    vec2 q = w - vec2(mid + sx, 0.0);
    float wide = mix(width, body * (0.92 + 0.16 * r2), people);
    float head = mix(width * 0.5, body * 0.29, people);
    float neck = people * body * 0.02;
    float shoulder = mix(top, top + 2.0 * head + neck, people);
    vec2 lean = q - vec2((r - 0.5) * people * body * 0.12, top + head); lean.y *= mix(1.0, 0.86, people);
    float a = length(lean) - head * mix(1.0, 0.9, people);
    float b = box(q - vec2(0.0, (shoulder + end) * 0.5), vec2(wide, max(end - shoulder, wide * 0.5)) * 0.5, wide * mix(0.5, 0.36, people));
    float d = min(a, b);
    if (people > 0.02) {                                                    // the neck joins head and shoulders
        float c = box(q - vec2((r - 0.5) * body * 0.06, shoulder - body * 0.02), vec2(body * 0.105, body * 0.2) * people, body * 0.09);
        d = mix(d, meld(meld(a, c, body * 0.05), b, body * 0.16), people);
    }
    if (arms > 0.0 && people > 0.5) {
        float pick = h1(n * 5.3 + take * 3.0);
        if (pick < arms) {                                                  // a raised arm, or two
            float up2 = (0.55 + 0.45 * smoothstep(0.0, 1.0, abs(sin(3.14159 * (beat * 0.5 + r))))) * smoothstep(0.5, 1.0, people);
            float side = r2 > 0.5 ? 1.0 : -1.0, t = body * 0.105;
            for (int i = 0; i < 2; i++) {
                if (i == 1 && pick > arms * 0.4) { break; }
                vec2 s0 = vec2(side * (wide * 0.5 - t * 1.4), shoulder + wide * 0.36), e0 = s0 + vec2(side * body * 0.2, -body * 0.42 * up2), h0 = e0 + vec2(-side * body * (0.05 + 0.1 * r), -body * 0.95 * up2);
                vec2 pa = q - s0, ba = e0 - s0; float k = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0); d = min(d, length(pa - ba * k) - t);
                pa = q - e0; ba = h0 - e0; k = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0); d = min(d, min(length(pa - ba * k) - t * (0.95 - 0.25 * k), length((q - h0) * vec2(1.0, 0.8)) - t * 1.12));
                side = -side;
            }
        }
    }
    return d;
}
float near(vec2 w) {
    float n = floor((w.x - x) / pitch + 0.5), d = 1e4;
    for (int i = -1; i <= 1; i++) { float k = n + float(i); if (k >= first - 0.5 && k < first + count - 0.5) { d = min(d, figure(w, k)); } }
    return d;
}
vec4 effect(vec2 uv) {
    vec2 w = (uv - 0.5) * resolution / px / zoom + vec2(cam_x, cam_y);
    float unit = 1.0 / (zoom * px);
    if (w.x < x + (first - 1.6) * pitch - body || w.x > x + (first + count + 0.6) * pitch + body) { return vec4(ink.rgb, 0.0); }
    float d = near(w);
    float a = clamp(0.5 - d / unit, 0.0, 1.0);
    if (a <= 0.0) { return vec4(ink.rgb, 0.0); }
    float m = smoothstep(front - band, front + band, floor((w.x - x) / pitch + 0.5) * pitch + x);
    vec4 c = mix(ink, dull, m);
    if (ring_r > 0.0) { c = mix(c, over_ink, clamp(0.5 - (length(w - vec2(ring_x, ring_y)) - ring_r) / unit, 0.0, 1.0)); }
    if (lit > 0.0 && rim > 0.0) {
        float e = max(unit, 0.5);
        vec2 g = vec2(near(w + vec2(e, 0.0)) - near(w - vec2(e, 0.0)), near(w + vec2(0.0, e)) - near(w - vec2(0.0, e)));
        vec2 to = normalize(vec2(light_x, light_y) - w);
        float face = smoothstep(0.15, 0.6, dot(normalize(g + 1e-5), to));
        c.rgb = mix(c.rgb, glow.rgb, lit * face * smoothstep(-rim, -rim * 0.45, d));
    }
    return vec4(c.rgb, c.a * a * level);
}
