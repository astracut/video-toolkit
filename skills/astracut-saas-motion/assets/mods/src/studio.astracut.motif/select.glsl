uniform float px;
uniform vec4 area;
uniform vec4 a;
uniform vec4 b;
vec4 effect(vec2 uv) {
    vec4 c = source(uv);
    vec2 p = (uv - 0.5) * resolution / px;
    vec2 lo = clamp(p - area.xy + 0.5, 0.0, 1.0);
    vec2 hi = clamp(area.zw - p + 0.5, 0.0, 1.0);
    float k = lo.x * lo.y * hi.x * hi.y;
    // Text of colour a on nothing becomes text of colour b on a plate of colour a.
    vec4 sel = vec4(mix(a.rgb, b.rgb, c.a), 1.0);
    float m = c.a + k * (1.0 - c.a);
    return vec4(mix(c.rgb, sel.rgb, k), m);
}
