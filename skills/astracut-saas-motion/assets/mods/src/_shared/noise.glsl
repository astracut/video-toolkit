uint mixbits(uint x) {
    x = x * 747796405u + 2891336453u;
    x = ((x >> ((x >> 28u) + 4u)) ^ x) * 277803737u;
    return (x >> 22u) ^ x;
}
float rnd(ivec2 p, int k) {
    return float(mixbits(uint(p.x) + mixbits(uint(p.y) + mixbits(uint(k))))) / 4294967295.0;
}
// Smooth value noise, 0..1.
float cell(vec2 p, int k) {
    vec2 i = floor(p);
    vec2 f = p - i;
    ivec2 c = ivec2(i);
    f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    return mix(mix(rnd(c, k), rnd(c + ivec2(1, 0), k), f.x),
               mix(rnd(c + ivec2(0, 1), k), rnd(c + ivec2(1, 1), k), f.x), f.y);
}
float bell(ivec2 p, int k) { return rnd(p, k) + rnd(p, k + 7919) - 1.0; }
// Film grain, about -1..1. One grain is one pixel of a 1080-line picture: soft at 4K, averaged in a small preview.
float grain_at(vec2 at, float px, int k) {
    if (px <= 1.0) { return bell(ivec2(at), k) * max(px, 0.35); }
    vec2 p = at / px - 0.5;
    vec2 i = floor(p);
    vec2 f = p - i;
    ivec2 c = ivec2(i);
    float n = mix(mix(bell(c, k), bell(c + ivec2(1, 0), k), f.x),
                  mix(bell(c + ivec2(0, 1), k), bell(c + ivec2(1, 1), k), f.x), f.y);
    vec2 w = f * f + (1.0 - f) * (1.0 - f);
    return n / sqrt(w.x * w.y);
}
// Film sits in the light: more than half of it stays in black, where slow gradients band first.
float grain_weight(vec3 c) {
    float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
    return mix(0.55, 1.0, smoothstep(0.0, 0.16, l) * (1.0 - 0.6 * smoothstep(0.75, 1.0, l)));
}
// Half a step of an 8-bit picture each way: no bands in slow gradients.
vec3 undither(vec3 c, vec2 at) {
    ivec2 p = ivec2(at);
    return c + vec3(bell(p, 11), bell(p, 23), bell(p, 37)) / 255.0;
}
