// The sharp picture gives way to the soft one, so a small blur is not a half-size picture.
uniform float share;
uniform float dim;
vec4 effect(vec2 uv) {
    vec4 a = source(uv);
    a.rgb *= a.a;
    vec4 c = mix(a, soft(uv), share);
    return vec4(c.a > 0.0001 ? c.rgb / c.a * (1.0 - dim) : vec3(0.0), c.a);
}
