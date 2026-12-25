// A lit plate: one light that lifts a corner or makes a pool, the far side falls away, smoke, grain, no bands.
uniform vec4 base;
uniform vec4 lift;
uniform vec4 far_side;
uniform vec4 lift_2;
uniform vec2 spot;         // 0..1 across the picture
uniform vec2 spot_2;
uniform float reach;       // shares of the long side
uniform float reach_2;
uniform float light;
uniform float light_2;
uniform float fall;
uniform float smoke;
uniform float smoke_size;
uniform vec2 flow;
uniform float grain;
uniform int grain_step;
uniform float px;
//! include noise.glsl
float haze(vec2 p) {
    vec2 q = p + 0.35 * vec2(cell(p * 1.3 + flow, 51), cell(p * 1.3 - flow + 9.0, 52));
    return 0.62 * cell(q * 1.7 - flow * 0.7, 53) + 0.28 * cell(q * 3.7 + flow * 1.3, 54) + 0.10 * cell(q * 8.1 - flow, 55);
}
float pool(vec2 d, float size) {
    float t = length(d) / max(size, 0.001);
    return exp(-2.4 * t * t);
}
vec4 effect(vec2 uv) {
    vec2 side = output_resolution / max(output_resolution.x, output_resolution.y);
    vec2 p = uv * side;
    vec2 d = p - spot * side;
    float n = smoke > 0.0 ? haze(p / max(smoke_size, 0.02)) : 0.5;
    float l = pool(d * (1.0 + smoke * (n - 0.5) * 0.9), reach) * light * mix(1.0, 0.25 + 1.5 * n, smoke);
    float dark = fall * smoothstep(0.25, 1.05, length(d));
    vec3 c = mix(base.rgb, far_side.rgb, clamp(dark, 0.0, 1.0));
    c = mix(c, lift.rgb, clamp(l, 0.0, 1.5));
    if (light_2 > 0.0) { c = mix(c, lift_2.rgb, clamp(pool(p - spot_2 * side, reach_2) * light_2, 0.0, 1.0)); }
    vec2 at = uv * resolution;
    c += grain * grain_weight(c) * grain_at(at, px, grain_step);
    return vec4(clamp(undither(c, at), 0.0, 1.0), 1.0);
}
