// A printer's screen: ink dots whose size is the tone. Tiles of it open one by one where the front has come.
uniform float cell;        // px
uniform vec2 turn;         // cos, sin
uniform vec2 middle;       // px
uniform int form;          // 0 round, 1 line
uniform int part;          // 0 dots are the dark parts, 1 the light parts
uniform float contrast;
uniform float bright;
uniform float keep_color;
uniform float paper_level;
uniform vec4 ink;
uniform vec4 paper;
//! include front.glsl
vec4 effect(vec2 uv) {
    vec4 c = source(uv);
    vec2 at = uv * resolution;
    vec2 g = at - middle;
    vec2 q = vec2(turn.x * g.x + turn.y * g.y, -turn.y * g.x + turn.x * g.y) / cell;
    vec2 in_tile = fract(q) - 0.5;
    vec2 tile_mid = floor(q) + 0.5;
    vec2 mid = middle + vec2(turn.x * tile_mid.x - turn.y * tile_mid.y, turn.y * tile_mid.x + turn.x * tile_mid.y) * cell;
    float f = come(mid);
    if (f <= 0.0) { return c; }
    // Tone of the neighbourhood: nine taps, so small type does not tear the dots.
    vec4 sum = vec4(0.0);
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            vec4 s = source((at + vec2(float(x), float(y)) * cell * 0.33) / resolution);
            sum += vec4(s.rgb * s.a, s.a);
        }
    }
    sum /= 9.0;
    vec3 rgb = sum.rgb / max(sum.a, 0.001);
    float tone = clamp((dot(rgb, vec3(0.2126, 0.7152, 0.0722)) - 0.5) * contrast + 0.5 + bright, 0.0, 1.0);
    float k = part == 0 ? 1.0 - tone : tone;
    float s;
    if (form == 0) {
        s = 0.5 - 0.25 * (cos(2.0 * PI * q.x + PI) + cos(2.0 * PI * q.y + PI));
        k = k * (1.57 - 1.71 * k + 1.14 * k * k);
    } else { s = 2.0 * abs(in_tile.y); }
    vec2 slope = form == 0 ? vec2(sin(2.0 * PI * q.x), sin(2.0 * PI * q.y)) * 0.5 * PI : vec2(0.0, 2.0);
    float aa = max(length(slope), 0.35) / cell;                       // one pixel, in units of s
    float dot_on = clamp((k - s) / aa + 0.5, 0.0, 1.0) * smoothstep(0.0, 0.02, k);
    if (k >= 0.999) { dot_on = 1.0; }
    vec3 own = part == 0 ? rgb * 0.8 : rgb / max(max(rgb.r, max(rgb.g, rgb.b)), 0.02);
    vec4 tile = vec4(mix(ink.rgb, own, keep_color), dot_on);
    float a = tile.a + paper_level * (1.0 - tile.a);
    vec4 print = vec4((tile.rgb * tile.a + paper.rgb * paper_level * (1.0 - tile.a)) / max(a, 0.001), a * smoothstep(0.0, 0.5, sum.a));
    float open = clamp((f * 0.78 - length(in_tile)) * cell + 0.5, 0.0, 1.0);
    if (f >= 1.0) { open = 1.0; }
    float oa = mix(c.a, print.a, open);
    return vec4(mix(c.rgb * c.a, print.rgb * print.a, open) / max(oa, 0.0001), oa);
}
