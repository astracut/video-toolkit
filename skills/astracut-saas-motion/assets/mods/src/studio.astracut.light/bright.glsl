// What the bloom is made of, at a quarter of the size: four taps cover the 4x4 pixels, so thin lines do not flicker.
uniform int bloom_from;    // 0 highlights, 1 blue channel, 2 everything
uniform float threshold;
vec3 part(vec3 c) {
    if (bloom_from == 1) { return c * c.b; }
    if (bloom_from == 2) { return c; }
    float v = max(c.r, max(c.g, c.b));
    float knee = 0.12;
    float s = clamp(v - threshold + knee, 0.0, 2.0 * knee);
    float over = max(s * s / (4.0 * knee), v - threshold);
    return c * over / max(v, 0.001);
}
vec4 effect(vec2 uv) {
    vec2 o = 1.0 / source_size;
    vec4 a = source(uv + vec2(-o.x, -o.y));
    vec4 b = source(uv + vec2(o.x, -o.y));
    vec4 c = source(uv + vec2(-o.x, o.y));
    vec4 d = source(uv + vec2(o.x, o.y));
    return vec4((part(a.rgb) * a.a + part(b.rgb) * b.a + part(c.rgb) * c.a + part(d.rgb) * d.a) * 0.25, 1.0);
}
