uniform float px;
uniform float cam_x;
uniform float cam_y;
uniform float zoom;

float box(vec2 p, vec2 b, float r) { r = min(r, min(b.x, b.y)); vec2 q = abs(p) - b + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }
// An eye is a dash when it is shut and an ellipse on its way to the full circle.
float eye(vec2 p, vec2 b, float open) {
    vec2 q = p + 1e-4;
    float k = length(q / b);
    float e = k * (k - 1.0) / max(length(q / (b * b)), 1e-6);
    return mix(box(p, b, b.x), e, smoothstep(0.15, 0.4, open));
}
float cover(float d, float unit) { return clamp(0.5 - d / unit, 0.0, 1.0); }
vec4 over(vec4 top, vec4 under) { float a = top.a + under.a * (1.0 - top.a); return vec4(a > 0.0 ? (top.rgb * top.a + under.rgb * under.a * (1.0 - top.a)) / a : top.rgb, a); }

uniform float x;
uniform float y;
uniform float size;
uniform float open;
uniform float look_x;
uniform float look_y;
uniform float draw;
uniform float smile;
uniform float melt;
uniform float bar_x;
uniform float bar_y;
uniform float bar_w;
uniform float bar_h;
uniform float bar_r;
uniform float tile_w;
uniform float tile_h;
uniform float tile_r;
uniform vec4 ink;
uniform vec4 paper;
vec2 cubic(vec2 a, vec2 b, vec2 c, vec2 d, float t) { float m = 1.0 - t; return m*m*m*a + 3.0*m*m*t*b + 3.0*m*t*t*c + t*t*t*d; }
float seg(vec2 p, vec2 a, vec2 b) { vec2 e = b - a; float l = dot(e, e); float h = l > 0.0 ? clamp(dot(p - a, e) / l, 0.0, 1.0) : 0.0; return length(p - a - e * h); }
vec4 effect(vec2 uv) {
    vec2 w = (uv - 0.5) * resolution / px / zoom + vec2(cam_x, cam_y);
    // One drawn pixel is the least an edge is soft: in a small preview thin edges would turn a dot into a square.
    float unit = max(1.0, 1.0 / px) / zoom;
    vec2 f = (w - vec2(x, y)) / size + 80.0;           // logo units, 160 to a side
    float fu = unit / size;
    vec4 col = vec4(ink.rgb, 0.0);
    float inside = 1.0;
    if (tile_w > 0.0) { inside = cover(box(w - vec2(x, y), vec2(tile_w, tile_h) * 0.5, tile_r), unit); col = vec4(paper.rgb, paper.a * inside); }
    vec2 look = vec2(look_x, look_y);
    vec2 er = vec2(13.4, max(13.4 * open, 2.6));
    float e1 = eye(f - vec2(28.3, 76.0) - look, er, open);
    float e2 = eye(f - vec2(132.5, 62.0) - look, er, open);
    float k = cover(min(e1, e2), fu);
    // The mouth: two cubics that straighten into the middle line of the bar.
    if (draw > 0.0) {
        vec2 o = look * 0.55;
        vec2 L = (vec2(bar_x - bar_w * 0.5 + bar_h * 0.5, bar_y) - vec2(x, y)) / size + 80.0;
        vec2 R = (vec2(bar_x + bar_w * 0.5 - bar_h * 0.5, bar_y) - vec2(x, y)) / size + 80.0;
        vec2 q[7];
        q[0] = vec2(66.0, 101.0); q[1] = vec2(68.0, 101.0 + 9.0 * smile); q[2] = vec2(85.0, 100.0 + 11.0 * smile); q[3] = vec2(89.0, 99.0);
        q[4] = vec2(92.0, 98.5 + 7.0 * smile); q[5] = vec2(109.0, 96.0 + 10.0 * smile); q[6] = vec2(111.5, 94.0);
        for (int i = 0; i < 7; i++) { q[i] = mix(q[i] + o, mix(L, R, float(i) / 6.0), melt); }
        float half_w = mix(5.9, bar_h * 0.5 / size, melt);
        float d = 1e6;
        vec2 a = q[0];
        float upto = draw * 2.0;
        for (int i = 1; i <= 56; i++) {
            float t = min(float(i) / 28.0, upto);
            vec2 b = t <= 1.0 ? cubic(q[0], q[1], q[2], q[3], t) : cubic(q[3], q[4], q[5], q[6], t - 1.0);
            d = min(d, seg(f, a, b)); a = b;
            if (float(i) / 28.0 >= upto) { break; }
        }
        d -= half_w * smoothstep(0.0, 0.07, draw);
        if (melt > 0.0) {
            float b = box(w - vec2(bar_x, bar_y), vec2(bar_w, bar_h) * 0.5, bar_r) / size;
            d = mix(d, b, smoothstep(0.55, 1.0, melt));
        }
        k = max(k, cover(d, fu));
    }
    return over(vec4(ink.rgb, ink.a * k * inside), col);
}
