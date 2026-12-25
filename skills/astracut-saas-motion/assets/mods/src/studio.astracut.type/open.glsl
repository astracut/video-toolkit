// glyphs() wrote each letter's progress q into its opacity: 0.1 + 0.4 q while it moves, 1 at rest. The largest alpha
// within 2 px is that code, alpha / code is the letter's own coverage. Anything above 0.55 is at rest, so thin strokes
// that never reach full coverage are not taken for a moving letter.
vec4 effect(vec2 uv) {
    ivec2 p = ivec2(uv * resolution);
    float a = ink_texel(p).a;
    if (a <= 0.0) { return vec4(0.0); }
    float m = a;
    for (int y = -2; y <= 2; y++) {
        for (int x = -2; x <= 2; x++) { m = max(m, ink_texel(p + ivec2(x, y)).a); }
    }
    if (m > 0.55) { return vec4(1.0, 0.0, 0.0, a); }
    return vec4(clamp((m - 0.1) / 0.4, 0.0, 1.0), 0.0, 0.0, min(a / m, 1.0));
}
