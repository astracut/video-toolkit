//#include _wave.glsl
vec4 effect(vec2 uv) {
    vec2 p = uv * resolution;
    vec2 d = p - mid;
    float r = length(d);
    float k1 = ring(reach1, r) * tint_amount;
    float k2 = ring(reach2, r);
    vec2 bend = push == 0.0 ? vec2(0.0) : d / max(r, 1.0) * push * 4.0 * k2 * (1.0 - k2) / resolution;
    vec4 a = pre(from(uv - bend));
    vec4 b = pre(to(uv - bend));
    a.rgb *= mix(vec3(1.0), tint.rgb, k1);
    vec4 c = straight(mix(a, b, k2));
    c.rgb += grain(p, 80.0 * k1 * (1.0 - k1) + 80.0 * k2 * (1.0 - k2));
    return clamp(c, 0.0, 1.0);
}
