// Tint -> own color, fade, halo. Letters at rest keep their exact pixels.
uniform float unit_frames;
uniform float fade;
uniform float tint_frames;
uniform float tint_amount;
uniform float ahead;
uniform float halo;
uniform float grain_step;
uniform vec4 tint_a;
uniform vec4 tint_b;
float rnd(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
vec4 effect(vec2 uv) {
    ivec2 p = ivec2(uv * resolution);
    vec4 c = ink_texel(p);
    vec4 s = source_texel(p);
    float h = clamp(glow(uv).r * halo, 0.0, 1.0);
    float q = c.a > 0.0 ? c.r : 0.0;
    if (q >= 0.999 && h <= 0.0) { return s; }
    vec4 o = own(uv);
    vec3 rest = o.a > 0.001 ? o.rgb / o.a : s.rgb;
    float f = q * unit_frames;
    float seen = fade <= 0.0 ? 1.0 : clamp(f / fade, 0.0, 1.0);
    seen = 1.0 - (1.0 - seen) * (1.0 - seen);
    float a = c.a * mix(ahead, 1.0, seen);
    float u = clamp(f / tint_frames, 0.0, 1.0);
    vec3 tone = u < 0.5 ? mix(tint_a.rgb, tint_b.rgb, smoothstep(0.0, 0.5, u)) : mix(tint_b.rgb, rest, smoothstep(0.5, 1.0, u));
    tone = mix(rest, tone, tint_amount);
    if (h > 0.0) { h = clamp(h + (rnd(vec2(p) + grain_step) - 0.5) / 255.0, 0.0, 1.0); }
    float alpha = a + h * (1.0 - a);
    return vec4(alpha > 0.0001 ? (tone * a + tint_b.rgb * h * (1.0 - a)) / alpha : tone, alpha);
}
