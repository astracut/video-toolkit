// First half of the focus blur; its size depends on the height in the picture.
//! include focus.glsl
vec4 effect(vec2 uv) {
    float s = blur_at(uv.y * resolution.y);
    vec4 sum = vec4(0.0);
    float total = 0.0;
    for (int i = -8; i <= 8; i++) {
        float x = float(i) * max(s * 0.34, 0.2);
        float w = exp(-0.5 * x * x / (s * s));
        vec4 c = source(uv + vec2(x / resolution.x, 0.0));
        sum += vec4(c.rgb * c.a, c.a) * w;
        total += w;
    }
    return sum / total;
}
