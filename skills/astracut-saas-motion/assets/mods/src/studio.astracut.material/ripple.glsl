// One ring of water from a point. The picture bends under it; light catches the slopes. Still before and after.
uniform vec2 middle;       // px
uniform float flat_by;     // 1 seen from above, less: lying on a floor
uniform float ring;        // px, where the front is
uniform float wide;        // px, length of the wave train
uniform float crests;
uniform float push;        // px, already faded with the way gone
uniform float light;
uniform float split;
uniform float tint_level;
uniform vec2 light_side;
uniform vec4 tint;
//! include noise.glsl
//! include sample.glsl
vec4 effect(vec2 uv) {
    vec2 at = uv * resolution;
    vec2 g = (at - middle) * vec2(1.0, 1.0 / flat_by);
    float r = length(g);
    float x = (r - ring) / wide;
    if (x > 0.62 || x < -1.6) { return source(uv); }
    float body = x > 0.0 ? exp(-14.0 * x * x) : exp(-3.2 * x * x);
    body *= smoothstep(0.62, 0.35, x) * smoothstep(-1.6, -1.1, x) * smoothstep(0.0, wide * 0.25, r);
    float s = 2.0 * PI * crests * x;
    float slope = body * cos(s);
    vec2 way = g / max(r, 0.001) * vec2(1.0, flat_by);
    vec2 d = way * slope * push;
    vec4 c = pm(at - d);
    if (split > 0.0) {
        c.r = pm(at - d * (1.0 + split)).r;
        c.b = pm(at - d * (1.0 - split)).b;
    }
    c = straight(c);
    c.rgb = mix(c.rgb, tint.rgb, clamp(body * tint_level, 0.0, 1.0));
    float shine = slope * dot(way, light_side) * light;
    c.rgb = shine > 0.0 ? 1.0 - (1.0 - c.rgb) * (1.0 - min(shine, 1.0)) : c.rgb * (1.0 + max(shine, -1.0) * 0.6);
    return vec4(clamp(undither(c.rgb, at), 0.0, 1.0), c.a);
}
