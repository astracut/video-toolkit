// One band of light that crosses the target once. Before and after it, the picture can be dimmer: a light that
// reveals. With both at 1 the picture is untouched before the first frame and after the last.
uniform vec2 toward;       // travel direction
uniform vec2 middle;       // px
uniform float at_band;     // px from the middle of the target, along the travel
uniform float width;
uniform float soft;
uniform float amount;
uniform float before;
uniform float after;
uniform float spare_dark;
uniform vec4 tint;
//! include noise.glsl
vec4 effect(vec2 uv) {
    vec4 c = source(uv);
    vec2 at = uv * resolution;
    float d = dot(at - middle, toward) - at_band;
    float x = max(abs(d) - width * 0.5, 0.0) / max(soft, 0.5);
    float band = exp(-2.6 * x * x) * smoothstep(1.6, 1.1, x);
    float level = mix(before, after, 1.0 - smoothstep(-width * 0.5, width * 0.5 + soft * 0.8, d));
    level = mix(level, 1.0, band);
    float lum = dot(c.rgb, vec3(0.2126, 0.7152, 0.0722));
    float k = clamp(band * amount * mix(1.0, smoothstep(0.02, 0.5, lum), spare_dark) * tint.a, 0.0, 1.0);
    vec3 rgb = mix(c.rgb, max(c.rgb, tint.rgb), k);
    if (k > 0.0) { rgb = undither(rgb, at); }
    return vec4(clamp(rgb, 0.0, 1.0), c.a * level);
}
