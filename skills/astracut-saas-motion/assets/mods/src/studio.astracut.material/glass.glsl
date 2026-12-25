// A plate of glass over the picture: it bends light near its edge, can be frosted, and has an uneven rim.
//! include card.glsl
uniform float bevel;       // px
uniform float push;        // px, already with the amount
uniform float zoom;
uniform float split;
uniform float frost;       // 0..1, how much of the blurred picture
uniform float tint_level;
uniform float rim;         // px
uniform float rim_level;
uniform float uneven;
uniform float shown;
uniform vec2 from_side;
uniform vec4 tint;
uniform vec4 rim_ink;
//! include noise.glsl
//! include sample.glsl
vec4 look(vec2 at) {
    vec4 sharp = pm(at);
    if (frost <= 0.0) { return sharp; }
    return mix(sharp, soft(at / resolution), frost);
}
vec4 effect(vec2 uv) {
    vec4 c = source(uv);
    vec2 at = uv * resolution;
    vec2 p = on_card(at).xy;
    float d = box(p);
    if (d > rim + 1.0) { return c; }
    // Which way is out, softened so that the bend turns the corners without a kink.
    vec2 q = abs(p) - half_box + max(corner, bevel);
    vec2 n = max(q, 0.0);
    n = length(n) > 0.0001 ? normalize(n) : outward(p) * sign(outward(p));
    n *= vec2(p.x < 0.0 ? -1.0 : 1.0, p.y < 0.0 ? -1.0 : 1.0);
    vec2 n_pic = vec2(card_x.x * n.x + card_y.x * n.y, card_x.y * n.x + card_y.y * n.y);
    float k = clamp(1.0 + d / max(bevel, 0.5), 0.0, 1.0);
    float lens = k * k * (1.5 * k - 0.5 * k * k);
    vec2 mid_pic = at - vec2(card_x.x * p.x + card_y.x * p.y, card_x.y * p.x + card_y.y * p.y);
    vec2 base = mid_pic + (at - mid_pic) / zoom;
    vec2 bent = -n_pic * lens * push;
    vec4 g = look(base + bent);
    if (split > 0.0 && lens > 0.0) {
        g.r = look(base + bent * (1.0 + split)).r;
        g.b = look(base + bent * (1.0 - split)).b;
    }
    g = straight(g);
    g.rgb = mix(g.rgb, tint.rgb, tint_level);
    vec2 side = p / half_box;
    float lit_side = 0.5 + 0.5 * dot(side / max(length(side), 0.0001), from_side);
    float level = mix(1.0, 0.12 + 0.88 * lit_side * lit_side, uneven);
    float line = clamp(rim * 0.5 - abs(d + rim * 0.5) + 0.5, 0.0, 1.0) * min(rim, 1.0);
    float inner = exp(d / max(bevel * 0.35, 1.0)) * 0.16;
    g.rgb = 1.0 - (1.0 - g.rgb) * (1.0 - rim_ink.rgb * clamp((line + inner) * level * rim_level, 0.0, 1.0));
    float cover = clamp(0.5 - d, 0.0, 1.0) * shown;
    float a = mix(c.a, g.a, cover);
    vec3 rgb = mix(c.rgb * c.a, g.rgb * g.a, cover) / max(a, 0.0001);
    return vec4(clamp(undither(rgb, at), 0.0, 1.0), a);
}
