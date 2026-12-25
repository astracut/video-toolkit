// Quarter-size light around the letters that are arriving now.
uniform float sigma;
uniform vec2 dir;
uniform bool first;
uniform bool on;
vec4 effect(vec2 uv) {
    if (!on) { return vec4(0.0); }
    float sum = 0.0;
    float gap = max(sigma * 3.0 / 20.0, 1.0);
    for (int i = -20; i <= 20; i++) {
        float d = float(i) * gap;
        vec2 at = uv + dir * d / resolution;
        float w = exp(-0.5 * d * d / (sigma * sigma)) * gap / (sigma * 2.50662827);
        if (first) {
            vec2 h = 1.0 / ink_size;
            for (int k = 0; k < 4; k++) {
                vec4 c = ink(at + h * (vec2(float(k % 2), float(k / 2)) * 2.0 - 1.0));
                sum += 0.25 * w * c.a * smoothstep(0.0, 0.2, c.r) * (1.0 - smoothstep(0.3, 1.0, c.r));
            }
        } else { sum += w * ink(at).r; }
    }
    return vec4(sum, sum, sum, 1.0);
}
