//#include _common.glsl
uniform vec2 mid;            // pixels of this pass
uniform int form;
uniform float size;          // radius, half width of the box
uniform float ratio;
uniform float corner;
uniform float turn;
uniform float feather;
uniform float rim;
uniform float rim_width;
uniform vec2 rim_way;
uniform vec4 rim_color;
uniform bool close;
// Every shape is a function that grows evenly with distance; its slope turns the value into pixels.
float gauge(vec2 p) {
    vec2 v = abs(p);
    if (form == 2) { vec2 q = v / size; q = sqrt(q * q + 0.0006) - 0.0245; return (max(q.x, 0.0) + max(q.y, 0.0)) * size; }
    if (form == 3) { vec2 q = v / size; q = sqrt(q * q + 0.0009) - 0.03 + 0.000001; return pow(pow(q.x, 0.56) + pow(q.y, 0.56), 1.0 / 0.56) * size; }
    if (form == 4) { vec2 q = v / size; q *= q; return pow(dot(q, q), 0.25) * size; }
    return length(p);
}
float box(vec2 p) {
    vec2 h = ratio >= 1.0 ? vec2(size, size / ratio) : vec2(size * ratio, size);
    float r = min(corner, min(h.x, h.y));
    vec2 q = abs(p) - h + r;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}
float away(vec2 p) {         // signed distance in pixels, negative inside
    float c = cos(turn), s = sin(turn);
    p = vec2(c * p.x + s * p.y, -s * p.x + c * p.y);
    if (size <= 0.01) { return 1.0e5; }
    if (form == 1) { return box(p); }
    if (form == 0) { return length(p) - size; }
    float g = gauge(p);
    float e = max(size * 0.002, 0.5);
    vec2 slope = vec2(gauge(p + vec2(e, 0.0)) - gauge(p - vec2(e, 0.0)), gauge(p + vec2(0.0, e)) - gauge(p - vec2(0.0, e))) / (2.0 * e);
    return (g - size) / max(length(slope), 0.35);
}
float inside(float d) { float h = max(feather * 0.62, 0.5); float k = 1.0 - smoothstep(-h, h, d); return close ? 1.0 - k : k; }
// A lit edge, not an even halo: strongest where the outline faces the light.
float lit(vec2 p, float d) {
    if (rim <= 0.0 || abs(d) > rim_width * 14.0) { return 0.0; }
    vec2 n = normalize(vec2(away(p + vec2(1.0, 0.0)) - away(p - vec2(1.0, 0.0)), away(p + vec2(0.0, 1.0)) - away(p - vec2(0.0, 1.0))) + 0.00001);
    float face = clamp(dot(n, rim_way) * 0.5 + 0.5, 0.0, 1.0);
    float line = exp(-d * d / (rim_width * rim_width * 0.36));
    return rim * (line + 0.22 * exp(-abs(d) / (rim_width * 3.2))) * (0.08 + 0.92 * face * face * face);
}
