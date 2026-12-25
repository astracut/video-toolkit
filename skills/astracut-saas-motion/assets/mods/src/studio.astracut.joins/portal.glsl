//#include _portal.glsl
uniform vec2 middle;         // 0..1
uniform float inner;
uniform float outer;
vec4 effect(vec2 uv) {
    vec2 at = uv * resolution;
    float d = away(at - mid);
    float k = inside(d);
    vec4 old = pre(from(about(uv, middle, outer)));
    vec4 new = pre(to(about(uv, middle, inner)));
    vec4 c = straight(mix(old, new, k));
    float l = lit(at - mid, d);
    c.rgb = screen(c.rgb, rim_color.rgb * l);
    c.rgb += grain(at, 80.0 * k * (1.0 - k) + 80.0 * l);
    return vec4(clamp(c.rgb, 0.0, 1.0), c.a);
}
