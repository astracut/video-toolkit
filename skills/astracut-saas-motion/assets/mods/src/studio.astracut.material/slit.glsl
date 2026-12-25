// Slit scan: up to a line the picture is whole, past it the line itself is pulled on to the edge in long streaks.
uniform vec2 way;          // the streaks run this way
uniform vec2 middle;       // px
uniform float long_side;   // px along the way
uniform float line_at;     // 0..1
uniform float hold;        // 0 untouched, 1 fully pulled
uniform float lane;        // px
uniform float uneven;
uniform float hard;
uniform float fade;
uniform float shine;
uniform float variation;
uniform float px;
uniform vec4 shine_ink;
//! include noise.glsl
//! include sample.glsl
float lane_noise(float x) {
    float i = floor(x);
    float f = x - i;
    ivec2 c = ivec2(int(i), 400 + int(variation));
    float a = rnd(c, 1);
    float b = rnd(c + ivec2(1, 0), 1);
    return mix(mix(a, b, f * f * (3.0 - 2.0 * f)), a, step(0.5, hard));
}
vec4 effect(vec2 uv) {
    vec2 at = uv * resolution;
    vec2 g = at - middle;
    float a = dot(g, way) / long_side + 0.5;
    float x = dot(g, vec2(-way.y, way.x));
    float n = 0.86 * lane_noise(x / lane) + 0.14 * lane_noise(x / lane * 2.7 + 40.0);
    float cut = line_at * (1.0 + uneven) - uneven * n;
    float past = a - cut;
    if (past <= 0.0) { return source(uv); }
    // The first px past the line still move with the picture, so the streaks grow out of it without a seam.
    float ease = 6.0 * px / long_side;
    float back = past * hold - ease * hold * (1.0 - exp(-past / ease)) ;
    vec2 p = at - way * back * long_side;
    vec4 c = straight(pm(p));
    float along = clamp(past / max(1.0 - cut, 0.001), 0.0, 1.0);
    c.a *= 1.0 - fade * hold * along * along * (3.0 - 2.0 * along);
    float s = exp(-past * long_side / (9.0 * px)) * shine * hold * smoothstep(1.0, 0.97, line_at);
    c.rgb = 1.0 - (1.0 - c.rgb) * (1.0 - shine_ink.rgb * clamp(s, 0.0, 1.0));
    return c;
}
