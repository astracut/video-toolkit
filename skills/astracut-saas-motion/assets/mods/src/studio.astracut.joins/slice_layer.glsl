//#include _slice_source.glsl
vec4 effect(vec2 uv) {
    float dark;
    vec4 top = halves(uv * resolution, dark);
    return straight(vec4(top.rgb, top.a + dark * (1.0 - top.a)));
}
