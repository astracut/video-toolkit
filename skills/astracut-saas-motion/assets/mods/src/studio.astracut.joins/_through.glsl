//#include _common.glsl
uniform vec2 middle;         // pixels
uniform vec4 now;            // scale, slide x, slide y, roll: at the end of the exposure
uniform vec4 was;
uniform int taps;
uniform int edges;
vec2 lens(vec2 p, vec4 s) {
    vec2 q = p - middle - s.yz;
    float c = cos(s.w), z = sin(s.w);
    return (vec2(c * q.x + z * q.y, -z * q.x + c * q.y) / max(s.x, 0.001) + middle) / resolution;
}
vec2 fold(vec2 uv, out float seen) {
    seen = 1.0;
    if (edges == 0) { return 1.0 - abs(1.0 - mod(uv, 2.0)); }
    if (edges == 2) { vec2 d = (0.5 - abs(uv - 0.5)) * resolution + 0.5; seen = clamp(min(d.x, d.y), 0.0, 1.0); }
    return clamp(uv, 0.0, 1.0);
}
