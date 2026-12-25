//#include _sweep.glsl
vec4 effect(vec2 uv) {
    vec2 p = uv * resolution;
    float l = clamp(beam(dot(p, way) - line) * amount, 0.0, 1.0);
    return vec4(color.rgb, clamp(l + grain(p, 120.0 * l).r, 0.0, 1.0));
}
