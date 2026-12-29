float box(vec2 p, vec2 b, float r) { r = min(r, min(b.x, b.y)); vec2 q = abs(p) - b + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }
float cover(float d, float unit) { return clamp(0.5 - d / unit, 0.0, 1.0); }
vec4 over(vec4 top, vec4 under) { float a = top.a + under.a * (1.0 - top.a); return vec4(a > 0.0 ? (top.rgb * top.a + under.rgb * under.a * (1.0 - top.a)) / a : top.rgb, a); }

uniform float px;
uniform float cam_x;
uniform float cam_y;
uniform float zoom;
uniform float x0;
uniform float x1;
uniform float y;
uniform float pitch;
uniform float width;
uniform float height;
uniform float grow;
uniform float edge;
uniform float head;
uniform float rest;
uniform float kick;
uniform float beat;
uniform float smear;
uniform vec4 color;
float h1(float n) { return fract(sin(n * 127.1 + 11.7) * 43758.5453); }
float level(float i) {
    float phrase = 0.45 + 0.55 * pow(abs(sin(i * 0.071 + 0.6)), 0.8);
    float syll = 0.35 + 0.65 * pow(abs(sin(i * 0.37 + 1.3 * sin(i * 0.05))), 1.3);
    return clamp(phrase * syll * (0.7 + 0.5 * h1(i)), 0.06, 1.0);
}
vec4 effect(vec2 uv) {
    vec2 w = (uv - 0.5) * resolution / px / zoom + vec2(cam_x, cam_y);
    // One drawn pixel is the least an edge is soft: in a small preview thin edges would turn a dot into a square.
    float unit = max(1.0, 1.0 / px) / zoom;
    float n = floor((w.x - x0) / pitch);
    float mid = x0 + (n + 0.5) * pitch;
    if (mid < x0 || mid > x1) { return vec4(color.rgb, 0.0); }
    float g = clamp((edge - mid) / 260.0 + 1.0, 0.0, 1.0) * grow;
    g = 1.0 - pow(1.0 - g, 3.0);
    float near = exp(-pow((mid - head) / (pitch * 7.0), 2.0));
    float a = level(n) * (1.0 + kick * near * (0.55 + 0.45 * sin(beat * 2.0 * PI + n * 0.9)));
    float h = max(width, height * a * g);
    float d = box(w - vec2(mid, y), vec2(width, h) * 0.5, width * 0.5);
    float lit = mix(rest, 1.0, max(smoothstep(pitch, -pitch, mid - head), near * kick));
    float bars = cover(d, unit);
    if (smear > 0.0) {
        float s = (w.x - mid) / pitch;
        float beside = level(n + (s < 0.0 ? -1.0 : 1.0));
        float hb = max(width, height * mix(a, beside, abs(s)) * g);
        bars = mix(bars, cover(abs(w.y - y) - hb * 0.5, unit) * width / pitch, smear);
    }
    return vec4(color.rgb, color.a * bars * lit * step(0.001, g));
}
