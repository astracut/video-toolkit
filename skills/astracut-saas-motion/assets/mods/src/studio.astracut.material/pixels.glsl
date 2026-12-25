// Mosaic in steps: blocks double in size, never between sizes. Blocks can close at different times.
uniform float block;       // px, the largest
uniform int steps;
uniform float scatter;
uniform float gap;         // px
uniform float round_by;    // 0 square .. 1 disc
uniform float gap_level;
uniform vec4 gap_ink;
uniform vec2 middle;
uniform float variation;
//! include noise.glsl
//! include front.glsl
//! include sample.glsl
vec4 effect(vec2 uv) {
    vec2 at = uv * resolution;
    vec2 q = (at - middle) / block;
    vec2 big = floor(q);
    float f = come(middle + (big + 0.5) * block);
    f = clamp(f * (1.0 + scatter) - scatter * rnd(ivec2(big), 71 + int(variation)), 0.0, 1.0);
    int n = int(ceil(f * float(steps) - 0.001));
    if (n <= 0) { return source(uv); }
    float size = block / exp2(float(steps - n));
    vec2 id = floor((at - middle) / size);
    vec2 from = middle + id * size;
    vec4 sum = vec4(0.0);
    for (int y = 0; y < 4; y++) {
        for (int x = 0; x < 4; x++) {
            vec4 s = source((from + (vec2(float(x), float(y)) + 0.5) * size * 0.25) / resolution);
            sum += vec4(s.rgb * s.a, s.a);
        }
    }
    vec4 c = straight(sum / 16.0);
    if (gap <= 0.0 && round_by <= 0.0) { return c; }
    float side = max(size - gap * size / block, 1.0) * 0.5;
    float r = side * round_by;
    vec2 d = abs(at - from - size * 0.5) - side + r;
    float e = length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - r;
    float on = clamp(0.5 - e, 0.0, 1.0);
    float a = c.a * mix(gap_level, 1.0, on);
    return vec4(mix(gap_ink.rgb * gap_level, c.rgb, on) / max(mix(gap_level, 1.0, on), 0.001), a);
}
