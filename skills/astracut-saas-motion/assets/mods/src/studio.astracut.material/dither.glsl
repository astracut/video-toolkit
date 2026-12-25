// Square dots on a fixed grid, on or off by a blue-noise threshold: even spacing, no clumps, no grey dots.
uniform float dot_px;      // whole pixels of this picture
uniform int look;          // 0 dissolve, 1 one-bit
uniform float density;
uniform float contrast;
uniform float bright;
uniform float keep_color;
uniform float paper_level;
uniform vec4 ink;
uniform vec4 paper;
//! include front.glsl
float threshold(ivec2 id) { return (tile_texel(id - 64 * ivec2(floor(vec2(id) / 64.0))).r * 255.0 + 0.5) / 256.0; }
vec4 effect(vec2 uv) {
    vec4 c = source(uv);
    vec2 at = uv * resolution;
    vec2 cell = floor(at / dot_px);
    vec2 mid = (cell + 0.5) * dot_px;
    float f = come(mid);
    if (f <= 0.0) { return c; }
    ivec2 id = ivec2(cell);
    if (look == 0) {
        bool stays = threshold(id) >= f;
        return stays ? c : vec4(paper.rgb, c.a * paper_level);
    }
    if (threshold(id + ivec2(31, 17)) >= f) { return c; }
    vec2 o = vec2(0.25, -0.25) * dot_px;
    vec4 a = source((mid + o.xx) / resolution);
    vec4 b = source((mid + o.xy) / resolution);
    vec4 d = source((mid + o.yx) / resolution);
    vec4 e = source((mid + o.yy) / resolution);
    float alpha = (a.a + b.a + d.a + e.a) * 0.25;
    vec3 rgb = (a.rgb * a.a + b.rgb * b.a + d.rgb * d.a + e.rgb * e.a) * 0.25 / max(alpha, 0.001);
    float tone = clamp((dot(rgb, vec3(0.2126, 0.7152, 0.0722)) - 0.5) * contrast + 0.5 + bright, 0.0, 1.0) * density;
    bool on = tone * alpha > threshold(id);
    vec3 own = rgb / max(max(rgb.r, max(rgb.g, rgb.b)), 0.02);
    return on ? vec4(mix(ink.rgb, own, keep_color), 1.0) : vec4(paper.rgb, paper_level * step(0.5, alpha));
}
