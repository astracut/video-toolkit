//#include _sweep.glsl
uniform float glow;
uniform float feather;
vec4 effect(vec2 uv) {
    vec2 p = uv * resolution;
    float d = dot(p, way) - line;
    float k = world(d, feather);
    float l = clamp(beam(d) * amount, 0.0, 1.0);
    vec4 b = source(uv);
    b.rgb = clamp(b.rgb * (1.0 + glow * beam(d)), 0.0, 1.0);
    vec4 c = pre(b) * k;
    c = vec4(c.rgb + color.rgb * l * (1.0 - c.rgb), 1.0 - (1.0 - c.a) * (1.0 - l));
    c = straight(c);
    c.a += grain(p, 80.0 * k * (1.0 - k) + 120.0 * l).r;
    return clamp(c, 0.0, 1.0);
}
