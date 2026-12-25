//! include bluenoise.glsl
vec4 effect(vec2 uv) {
    uint table[1024] = TABLE;
    ivec2 p = clamp(ivec2(uv * 64.0), ivec2(0), ivec2(63));
    int i = p.y * 64 + p.x;
    uint v = (table[i / 4] >> uint(8 * (i - 4 * (i / 4)))) & 255u;
    return vec4(vec3(float(v) / 255.0), 1.0);
}
