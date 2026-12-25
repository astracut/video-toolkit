// Separable blur in which every sample spreads by the radius of the letter it belongs to (red = progress).
uniform float sigma;
uniform float stride;
uniform float rate;
uniform vec2 dir;
vec2 tap(ivec2 at, float d, float span) {
    vec4 c = ink_texel(at);
    if (c.a <= 0.0) { return vec2(0.0); }
    float left = max(1.0 - c.r * rate, 0.0);
    if (c.r >= 1.0) { left = 0.0; }
    float s = max(sigma * left * left, 0.15);
    float q = exp(-0.5 / (s * s));
    float area = s < 0.9 ? 1.0 + 2.0 * (q + q * q * q * q) : s * 2.50662827;
    return vec2(c.r, 1.0) * (c.a * span * exp(-0.5 * d * d / (s * s)) / area);
}
vec4 effect(vec2 uv) {
    ivec2 p = ivec2(uv * resolution);
    if (sigma < 0.05) { return ink_texel(p); }
    ivec2 one = ivec2(dir);
    vec2 sum = vec2(0.0);
    for (int i = -12; i <= 12; i++) { sum += tap(p + one * i, float(i), 1.0); }
    if (sigma > 3.4) {
        for (int i = 0; i < 28; i++) {
            float d = 12.5 + (float(i) + 0.5) * stride;
            ivec2 o = one * int(d);
            sum += tap(p + o, d, stride) + tap(p - o, d, stride);
        }
    }
    if (sum.y <= 0.0001) { return vec4(0.0); }
    return vec4(sum.x / sum.y, 0.0, 0.0, min(sum.y, 1.0));
}
