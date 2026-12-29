float box(vec2 p, vec2 b, float r) { r = min(r, min(b.x, b.y)); vec2 q = abs(p) - b + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }
float cover(float d, float unit) { return clamp(0.5 - d / unit, 0.0, 1.0); }
// What a line keeps of its ink when it is thinner than one drawn pixel.
float thin(float w, float unit) { return w < unit ? 4.0 * w * unit / ((w + unit) * (w + unit)) : 1.0; }
vec4 over(vec4 top, vec4 under) { float a = top.a + under.a * (1.0 - top.a); return vec4(a > 0.0 ? (top.rgb * top.a + under.rgb * under.a * (1.0 - top.a)) / a : top.rgb, a); }

uniform float px;
uniform float cam_x;
uniform float cam_y;
uniform float zoom;
uniform float x;
uniform float y;
uniform float width;
uniform float value;
uniform float line;
uniform float knob;
uniform float press;
uniform float show;
uniform vec4 color;
uniform vec4 track;
vec4 effect(vec2 uv) {
    vec2 w = (uv - 0.5) * resolution / px / zoom + vec2(cam_x, cam_y) - vec2(x, y);
    // One drawn pixel is the least an edge is soft: in a small preview thin edges would turn a dot into a square.
    float unit = max(1.0, 1.0 / px) / zoom;
    float L = width * 0.5;
    float right = mix(-L, L, show);
    float kx = mix(-L, L, value * show);
    float d0 = box(w - vec2((right - L) * 0.5, 0.0), vec2((right + L) * 0.5 + line * 0.5, line * 0.5), line);
    float d1 = box(w - vec2((kx - L) * 0.5, 0.0), vec2((kx + L) * 0.5 + line * 0.5, line * 0.5), line);
    float halo = length(w - vec2(kx, 0.0)) - knob * (1.0 + 0.9 * press);
    vec4 o = vec4(color.rgb, 0.22 * press * cover(halo, unit));
    o = over(vec4(track.rgb, track.a * cover(d0, unit) * thin(line, unit)), o);
    o = over(vec4(color.rgb, color.a * cover(d1, unit) * thin(line, unit)), o);
    o = over(vec4(color.rgb, cover(length(w - vec2(kx, 0.0)) - knob * min(1.0, show * 4.0), unit)), o);
    return o;
}
