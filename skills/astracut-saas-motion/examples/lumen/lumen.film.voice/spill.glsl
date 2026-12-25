uniform float px; uniform float now;
uniform float cam_x; uniform float cam_y; uniform float zoom;
uniform float x; uniform float y; uniform float width; uniform float height; uniform float reach; uniform float down; uniform float amount;
uniform vec4 color;
float h2(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec4 effect(vec2 uv) {
    vec2 w = (uv - 0.5) * resolution / px / zoom + vec2(cam_x, cam_y) - vec2(x, y);
    vec2 q = max(abs(w) - vec2(width, height) * 0.5, 0.0);
    q.y *= w.y > 0.0 ? 1.0 - 0.45 * down : 1.0 + 0.5 * down;
    float d = length(q) / reach;
    float l = amount * (0.62 * exp(-2.6 * d) + 0.38 * exp(-0.9 * d * d));
    vec2 at = uv * resolution; 
    l += (h2(at) + h2(at + 51.0) - 1.0) / 95.0 * smoothstep(0.0, 0.02, l);
    return vec4(color.rgb, color.a * clamp(l, 0.0, 1.0));
}
