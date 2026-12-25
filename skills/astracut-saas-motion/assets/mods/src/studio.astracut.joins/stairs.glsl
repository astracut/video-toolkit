//#include _stairs.glsl
vec4 effect(vec2 uv) {
    vec4 c;
    vec2 k = stairs(uv, c);
    vec4 r = mix(pre(c), pre(from(uv)), k.x);
    return straight(mix(r, pre(to(uv)), k.y));
}
