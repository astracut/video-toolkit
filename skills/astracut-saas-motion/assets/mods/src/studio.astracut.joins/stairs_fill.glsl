//#include _stairs.glsl
vec4 effect(vec2 uv) {
    vec4 c;
    vec2 k = stairs(uv, c);
    return vec4(c.rgb, c.a * (1.0 - k.x) * (1.0 - k.y));
}
