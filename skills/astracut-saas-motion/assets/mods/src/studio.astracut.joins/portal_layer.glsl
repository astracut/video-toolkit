//#include _portal.glsl
uniform vec2 middle;
uniform float inner;
vec4 effect(vec2 uv) {
    vec2 at = uv * resolution;
    float d = away(at - mid);
    float k = inside(d);
    vec4 c = pre(source(about(uv, middle, inner))) * k;
    float l = clamp(lit(at - mid, d), 0.0, 1.0);
    c = vec4(c.rgb + rim_color.rgb * l * (1.0 - c.rgb), 1.0 - (1.0 - c.a) * (1.0 - l));
    c = straight(c);
    c.rgb += grain(at, 80.0 * k * (1.0 - k) + 80.0 * l);
    return clamp(c, 0.0, 1.0);
}
