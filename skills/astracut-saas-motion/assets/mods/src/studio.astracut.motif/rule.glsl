float box(vec2 p, vec2 b, float r) { r = min(r, min(b.x, b.y)); vec2 q = abs(p) - b + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }
float cover(float d, float unit) { return clamp(0.5 - d / unit, 0.0, 1.0); }
// What a line keeps of its ink when it is thinner than one drawn pixel.
float thin(float w, float unit) { return w < unit ? 4.0 * w * unit / ((w + unit) * (w + unit)) : 1.0; }
vec4 over(vec4 top, vec4 under) { float a = top.a + under.a * (1.0 - top.a); return vec4(a > 0.0 ? (top.rgb * top.a + under.rgb * under.a * (1.0 - top.a)) / a : top.rgb, a); }

uniform float px;
uniform float cam_x;
uniform float cam_y;
uniform float zoom;
uniform float x0;
uniform float x1;
uniform float y0;
uniform float y1;
uniform float step_x;
uniform float step_y;
uniform float width;
uniform int every;
uniform float short_by;
uniform float show;
uniform float level;
uniform vec4 ink;
vec4 effect(vec2 uv) {
    vec2 w = (uv - 0.5) * resolution / px / zoom + vec2(cam_x, cam_y);
    // One drawn pixel is the least an edge is soft: in a small preview thin edges would turn a dot into a square.
    float unit = max(1.0, 1.0 / px) / zoom;
    float d = 1e6;
    if (step_x > 0.0) {
        float n = floor((w.x - x0) / step_x + 0.5);
        float gx = x0 + n * step_x;
        float big = mod(n, float(every)) == 0.0 ? 1.0 : short_by;
        float len = (y1 - y0) * big * show;
        if (gx >= x0 - 1.0 && gx <= x1 + 1.0) { d = box(w - vec2(gx, y1 - len * 0.5), vec2(width, len) * 0.5, width * 0.5); }
    }
    if (step_y > 0.0) {
        float gy = y0 + floor((w.y - y0) / step_y + 0.5) * step_y;
        if (gy >= y0 - 1.0 && gy <= y1 + 1.0) { float len = (x1 - x0) * show; d = min(d, box(w - vec2(x0 + len * 0.5, gy), vec2(len, width) * 0.5, width * 0.5)); }
    }
    return vec4(ink.rgb, ink.a * level * cover(d, unit) * thin(width, unit) * step(0.0001, show));
}
