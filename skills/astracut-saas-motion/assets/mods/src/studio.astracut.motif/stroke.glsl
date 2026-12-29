float box(vec2 p, vec2 b, float r) { r = min(r, min(b.x, b.y)); vec2 q = abs(p) - b + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }
float cover(float d, float unit) { return clamp(0.5 - d / unit, 0.0, 1.0); }
// What a line keeps of its ink when it is thinner than one drawn pixel.
float thin(float w, float unit) { return w < unit ? 4.0 * w * unit / ((w + unit) * (w + unit)) : 1.0; }
vec4 over(vec4 top, vec4 under) { float a = top.a + under.a * (1.0 - top.a); return vec4(a > 0.0 ? (top.rgb * top.a + under.rgb * under.a * (1.0 - top.a)) / a : top.rgb, a); }

uniform float px;
uniform float cam_x;
uniform float cam_y;
uniform float zoom;
uniform float ax;
uniform float ay;
uniform float c1x;
uniform float c1y;
uniform float c2x;
uniform float c2y;
uniform float bx;
uniform float by;
uniform float width;
uniform float from;
uniform float upto;
uniform float head_a;
uniform float head_b;
uniform float turn_a;
uniform float turn_b;
uniform float rim;
uniform vec4 paper;
uniform vec4 ink;
vec2 cubic(vec2 a, vec2 b, vec2 c, vec2 d, float t) { float m = 1.0 - t; return m*m*m*a + 3.0*m*m*t*b + 3.0*m*t*t*c + t*t*t*d; }
float seg(vec2 p, vec2 a, vec2 b) { vec2 e = b - a; float l = dot(e, e); float h = l > 0.0 ? clamp(dot(p - a, e) / l, 0.0, 1.0) : 0.0; return length(p - a - e * h); }
float key(vec2 p, float h, float a) { float c = cos(a), s = sin(a); p = vec2(c * p.x + s * p.y, -s * p.x + c * p.y); return box(p, vec2(h), h * 0.24); }
vec4 effect(vec2 uv) {
    vec2 p = (uv - 0.5) * resolution / px / zoom + vec2(cam_x, cam_y);
    // One drawn pixel is the least an edge is soft: in a small preview thin edges would turn a dot into a square.
    float unit = max(1.0, 1.0 / px) / zoom;
    vec2 A = vec2(ax, ay), C = vec2(c1x, c1y), D = vec2(c2x, c2y), B = vec2(bx, by);
    float d = 1e6;
    if (upto > from) {
        vec2 a = cubic(A, C, D, B, from);
        for (int i = 1; i <= 64; i++) {
            vec2 b = cubic(A, C, D, B, mix(from, upto, float(i) / 64.0));
            d = min(d, seg(p, a, b)); a = b;
        }
        d -= width * 0.5;
    }
    float heads = 1e6;
    if (head_a > 0.0) { heads = min(heads, key(p - A, head_a, turn_a)); }
    if (head_b > 0.0) { heads = min(heads, key(p - B, head_b, turn_b)); }
    vec4 o = vec4(ink.rgb, ink.a * max(cover(d, unit) * thin(width, unit), cover(heads, unit)));
    d = min(d, heads);
    return rim > 0.0 ? over(o, vec4(paper.rgb, paper.a * cover(d - rim, unit))) : o;
}
