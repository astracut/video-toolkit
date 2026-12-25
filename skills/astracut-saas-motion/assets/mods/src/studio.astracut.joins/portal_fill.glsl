//#include _portal.glsl
uniform vec4 fill;
vec4 effect(vec2 uv) {
    vec2 at = uv * resolution;
    float d = away(at - mid);
    float k = inside(d) * fill.a;
    float l = clamp(lit(at - mid, d), 0.0, 1.0);
    vec4 c = vec4(fill.rgb * k + rim_color.rgb * l * (1.0 - fill.rgb * k), 1.0 - (1.0 - k) * (1.0 - l));
    c = straight(c);
    c.a += grain(at, 80.0 * k * (1.0 - k)).r;
    return clamp(c, 0.0, 1.0);
}
