// The text's own color spread past its edges at quarter size, so a blurred letter keeps its fill, gradients included.
uniform float spread;
uniform vec2 dir;
uniform bool first;
vec4 effect(vec2 uv) {
    ivec2 p = ivec2(uv * resolution);
    vec4 sum = vec4(0.0);
    for (int i = -10; i <= 10; i++) {
        float d = float(i) * max(spread / 3.4, 1.0);
        ivec2 q = p + ivec2(dir * d);
        float w = exp(-0.5 * d * d / (spread * spread));
        if (first) {
            for (int k = 0; k < 4; k++) {
                vec4 c = ink_texel(q * 4 + ivec2(k, (k * 2 + 1) % 4));
                sum += vec4(c.rgb * c.a, c.a) * w;
            }
        } else { sum += ink_texel(q) * w; }
    }
    if (first) { return sum * 0.1; }
    return sum.a > 0.0002 ? vec4(sum.rgb / sum.a, 1.0) : vec4(0.0);
}
