// The last touch, in the order a grade is done: color shift of the lens, bloom, vignette, grain.
uniform float bloom;
uniform vec4 bloom_tint;
uniform float shift;       // px at the corner
uniform float vignette;
uniform float vignette_size;
uniform float grain;
uniform int grain_step;
uniform float px;
//! include noise.glsl
vec4 effect(vec2 uv) {
    vec2 half_side = output_resolution * 0.5;
    vec2 out_by = (uv * output_resolution - half_side) / length(half_side);   // 1 at the corner
    vec4 c = source(uv);
    if (shift != 0.0) {
        vec2 d = out_by * (0.35 + 0.65 * dot(out_by, out_by)) * shift / output_resolution;
        c.r = source(uv - d).r;
        c.b = source(uv + d).b;
    }
    if (bloom > 0.0) {
        vec3 g = (near_glow(uv).rgb * 0.45 + wide_glow(uv).rgb * 0.55) * bloom_tint.rgb * bloom;
        c.rgb = 1.0 - (1.0 - c.rgb) * (1.0 - clamp(g, 0.0, 1.0));
    }
    if (vignette > 0.0) {
        float r = length(out_by);
        c.rgb *= 1.0 - vignette * smoothstep(vignette_size, vignette_size + 0.75, r);
    }
    vec2 at = uv * resolution;
    c.rgb += grain * grain_weight(c.rgb) * grain_at(at, px, grain_step);
    if (bloom > 0.0 || vignette > 0.0) { c.rgb = undither(c.rgb, at); }
    return vec4(clamp(c.rgb, 0.0, 1.0), c.a);
}
