uniform float px;
uint mixbits(uint v) {
    v = v * 747796405u + 2891336453u;
    v = ((v >> ((v >> 28u) + 4u)) ^ v) * 277803737u;
    return (v >> 22u) ^ v;
}
float rnd(vec2 p, int k) { ivec2 i = ivec2(floor(p)); return float(mixbits(uint(i.x) + mixbits(uint(i.y) + mixbits(uint(k))))) / 4294967295.0; }
// One 8-bit step of triangular noise: soft fronts over flat colors do not band. Off where nothing is mixed.
vec3 grain(vec2 at, float where) {
    float n = rnd(at, int(frame) * 2 + 1) + rnd(at, int(frame) * 2 + 2) - 1.0;
    return vec3(n * clamp(where, 0.0, 1.0) / 255.0);
}
vec4 pre(vec4 c) { return vec4(c.rgb * c.a, c.a); }
vec4 straight(vec4 c) { return c.a > 0.00001 ? vec4(c.rgb / c.a, c.a) : vec4(0.0); }
vec3 screen(vec3 a, vec3 b) { return 1.0 - (1.0 - a) * (1.0 - clamp(b, 0.0, 1.0)); }
vec2 about(vec2 uv, vec2 middle, float scale) { return (uv - middle) / max(scale, 0.0001) + middle; }
