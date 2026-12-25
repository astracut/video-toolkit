//#include _wave.glsl
// Over what lies below the tint can only cover, not multiply: on white it is the tint, on dark tiles it stays weaker.
vec4 effect(vec2 uv) {
    vec2 p = uv * resolution;
    vec2 d = p - mid;
    float r = length(d);
    float k1 = ring(reach1, r) * tint_amount;
    float k2 = ring(reach2, r);
    vec2 bend = push == 0.0 ? vec2(0.0) : d / max(r, 1.0) * push * 4.0 * k2 * (1.0 - k2) / resolution;
    vec4 b = pre(source(uv - bend)) * k2;
    float t = k1 * (1.0 - k2) * 0.55;
    vec4 c = straight(b + vec4(tint.rgb * t, t) * (1.0 - b.a));
    c.a += grain(p, 80.0 * k1 * (1.0 - k1) + 80.0 * k2 * (1.0 - k2)).r;
    return clamp(c, 0.0, 1.0);
}
