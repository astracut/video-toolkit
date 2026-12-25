// Gaussian blur along one axis at half the size, premultiplied.
uniform float sigma;
uniform vec2 dir;
uniform int taps;
uniform bool first;
vec4 read(vec2 uv) { vec4 c = pic(uv); return first ? vec4(c.rgb * c.a, c.a) : c; }
vec4 effect(vec2 uv) {
    vec4 sum = read(uv);
    float total = 1.0;
    float gap = max(sigma * 2.8 / float(taps), 1.0);
    for (int i = 0; i < taps; i++) {
        float d = (float(i) + 1.0) * gap;
        float w = exp(-0.5 * d * d / max(sigma * sigma, 0.04));
        sum += (read(uv + dir * d / resolution) + read(uv - dir * d / resolution)) * w;
        total += 2.0 * w;
    }
    return sum / total;
}
