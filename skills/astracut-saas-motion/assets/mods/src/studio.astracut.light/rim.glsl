// A still neon rim: a thin line and two glows, one tight and one wide, brighter on the side the light comes from.
//! include card.glsl
uniform float line;
uniform float tight;       // px
uniform float wide_glow;   // px
uniform float tight_level;
uniform float wide_level;
uniform float inside;
uniform float uneven;
uniform vec2 from_side;
uniform float amount;
uniform vec4 rim;
uniform vec4 glow;
//! include noise.glsl
//! include light.glsl
vec4 effect(vec2 uv) {
    vec4 c = source(uv);
    vec2 at = uv * resolution;
    vec3 q = on_card(at);
    vec2 p = q.xy;
    float d = box(p);
    vec2 gx = dFdx(p);
    vec2 gy = dFdy(p);
    float pixel = clamp(max(length(gx), length(gy)), 0.0001, 64.0);
    float reach = max(tight, wide_glow) * 5.5 + line;
    if (q.z <= 0.0 || d > reach || (d < -line - pixel * 2.0 && inside <= 0.0)) { return c; }
    // The side is read from the place on the card, not from the edge direction, so the light turns the corners softly.
    vec2 n = p / half_box;
    n = n / max(length(n), 0.0001);
    float lit_side = 0.5 + 0.5 * dot(n, from_side);
    float level = mix(1.0, 0.04 + 1.1 * lit_side * lit_side, uneven);
    float w = max(line, pixel);
    float stroke = (1.0 - smoothstep(w * 0.5 - pixel * 0.5, w * 0.5 + pixel * 0.5, abs(d))) * line / w;
    float out_by = max(abs(d) - line * 0.5, 0.0);
    float end = clamp(1.0 - out_by / reach, 0.0, 1.0);
    float around = (tight_level * exp(-out_by / max(tight, 0.01)) + wide_level * exp(-out_by / max(wide_glow, 0.01))) * smoothstep(0.0, 0.35, end);
    if (d < 0.0) { around *= inside; }
    vec4 o = lit(c, (glow.rgb * around + rim.rgb * stroke) * level * amount);
    return vec4(clamp(undither(o.rgb, at), 0.0, 1.0), o.a);
}
