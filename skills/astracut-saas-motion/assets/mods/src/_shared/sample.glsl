// The picture between its pixels, at a place in pixels, with premultiplied alpha: no dark seam round cut-outs.
vec4 pm(vec2 at) {
    vec2 p = at - 0.5;
    vec2 i = floor(p);
    vec2 f = p - i;
    ivec2 c = ivec2(i);
    vec4 a = source_texel(c);
    vec4 b = source_texel(c + ivec2(1, 0));
    vec4 d = source_texel(c + ivec2(0, 1));
    vec4 e = source_texel(c + ivec2(1, 1));
    a.rgb *= a.a; b.rgb *= b.a; d.rgb *= d.a; e.rgb *= e.a;
    return mix(mix(a, b, f.x), mix(d, e, f.x), f.y);
}
vec4 straight(vec4 c) { return c.a > 0.0001 ? vec4(c.rgb / c.a, c.a) : vec4(0.0); }
