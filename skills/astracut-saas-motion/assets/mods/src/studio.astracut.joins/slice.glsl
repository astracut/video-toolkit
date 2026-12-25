//#include _slice_from.glsl
uniform float inner;
vec4 effect(vec2 uv) {
    vec2 p = uv * resolution;
    float dark;
    vec4 top = halves(p, dark);
    vec4 low = pre(to(about(uv, at0 / resolution, inner)));
    low.rgb *= 1.0 - dark;
    return straight(top + low * (1.0 - top.a));
}
