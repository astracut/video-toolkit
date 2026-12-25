//#include _sweep.glsl
uniform float glow;
uniform float feather;
vec4 effect(vec2 uv) {
    vec2 p = uv * resolution;
    float d = dot(p, way) - line;
    float k = world(d, feather);
    float l = beam(d);
    vec4 c = straight(mix(pre(from(uv)), pre(to(uv)), k));
    c.rgb *= 1.0 + glow * l;                                                // the pictures are lit by the light before it covers them
    c.rgb = screen(clamp(c.rgb, 0.0, 1.0), color.rgb * l * amount) + grain(p, 80.0 * k * (1.0 - k) + 120.0 * l);
    return clamp(c, 0.0, 1.0);
}
