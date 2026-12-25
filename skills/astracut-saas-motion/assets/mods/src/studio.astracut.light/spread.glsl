// Gaussian blur along one axis; every tap reads between two pixels.
uniform float sigma;       // pixels of this pass
uniform vec2 dir;
uniform int taps;
vec4 effect(vec2 uv) {
    vec3 sum = glow(uv).rgb;
    float total = 1.0;
    float gap = max(sigma * 3.0 / float(taps), 1.0);
    for (int i = 0; i < taps; i++) {
        float d = (float(i) + 1.0) * gap;
        float w = exp(-0.5 * d * d / max(sigma * sigma, 0.04));
        sum += (glow(uv + dir * d / resolution).rgb + glow(uv - dir * d / resolution).rgb) * w;
        total += 2.0 * w;
    }
    return vec4(sum / total, 1.0);
}
