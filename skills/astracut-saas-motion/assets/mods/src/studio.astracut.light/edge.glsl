// Light on a stretch of a card's outline: a hot core on the edge and a halo that falls off outside.
//! include card.glsl
uniform float place_at;    // laps, 0 = top middle, clockwise
uniform float share;       // lit share of the outline
uniform float skew;        // 0 even, 1 a head with a tail
uniform int lights;
uniform float core;        // px
uniform float halo;        // px, where it is gone
uniform float halo_level;
uniform float inside;
uniform float rest;
uniform float amount;
uniform vec4 hot;
uniform vec4 cool;
//! include noise.glsl
//! include light.glsl
float quarter() { return half_box.x + half_box.y - 2.0 * corner + corner * PI * 0.5; }
// Outline length from the top middle, clockwise, to the outline point nearest p.
float round_to(vec2 p) {
    vec2 s = half_box - corner;
    vec2 a = abs(p);
    vec2 q = a - s;
    float arc = corner * PI * 0.5;
    float l;
    if (q.x > 0.0 && q.y > 0.0) { l = s.x + corner * atan(q.x, q.y); }
    else if (q.x > q.y) { l = s.x + arc + s.y - min(a.y, s.y); }
    else { l = min(a.x, s.x); }
    float k = quarter();
    if (p.x >= 0.0) { return p.y < 0.0 ? l : 2.0 * k - l; }
    return p.y >= 0.0 ? 2.0 * k + l : 4.0 * k - l;
}
float glow_at(float where_at, float lap) {
    float best = 0.0;
    float ahead = max(share * (1.0 - skew) * 0.5 * lap, halo * 0.55 + core * 2.0);
    float behind = max(share * (1.0 + skew) * 0.5 * lap, halo * 0.55 + core * 2.0);
    for (int i = 0; i < lights; i++) {
        float r = fract(place_at + float(i) / float(lights) - where_at / lap + 0.5) - 0.5;
        // The seam opposite the light must not show: a long tail may reach over half the outline.
        if (skew > 0.0 && r < -ahead / lap) { r += 1.0; }
        float t = r > 0.0 ? r * lap / behind : -r * lap / ahead;
        if (t >= 1.0) { continue; }
        float w = (1.0 - t * t) * (1.0 - t * t);
        if (r > 0.0) { w = mix(w, exp(-3.2 * t) * (1.0 - t) * (1.0 + t * 2.0), skew); }
        best = max(best, w);
    }
    return best;
}
float falloff(float d) {
    float x = d / max(halo, 0.01);
    if (x >= 1.0) { return 0.0; }
    float end = 1.0 - x * x;
    return (0.62 * exp(-x * 11.0) + 0.38 * exp(-x * 3.4)) * end * end;
}
vec4 effect(vec2 uv) {
    vec4 c = source(uv);
    vec2 at = uv * resolution;
    vec3 q = on_card(at);
    vec2 p = q.xy;
    float d = box(p);
    vec2 gx = dFdx(p);
    vec2 gy = dFdy(p);
    float pixel = clamp(max(length(gx), length(gy)), 0.0001, 64.0);     // one picture pixel, on the card
    if (q.z <= 0.0 || d > halo + core || -d > halo + core) { return c; }
    float lap = 4.0 * quarter();
    float level = glow_at(round_to(p), lap);
    float around = level * falloff(max(abs(d) - core * 0.5, 0.0));
    if (d < 0.0) {
        // Inside, every side of the card can be near: take the strongest, so no crease runs in from the corners.
        vec2 s = half_box - corner;
        vec2 on = clamp(p, -s, s);
        vec2 e = vec2(half_box.x, half_box.y);
        around = max(around, glow_at(round_to(vec2(on.x, -e.y)), lap) * falloff(length(p - vec2(on.x, -e.y))));
        around = max(around, glow_at(round_to(vec2(on.x, e.y)), lap) * falloff(length(p - vec2(on.x, e.y))));
        around = max(around, glow_at(round_to(vec2(e.x, on.y)), lap) * falloff(length(p - vec2(e.x, on.y))));
        around = max(around, glow_at(round_to(vec2(-e.x, on.y)), lap) * falloff(length(p - vec2(-e.x, on.y))));
        around *= inside;
    }
    float wide = max(core, pixel);
    float stroke = (1.0 - smoothstep(wide * 0.5 - pixel * 0.5, wide * 0.5 + pixel * 0.5, abs(d))) * core / wide;
    // The core is hottest in the middle of the lit stretch; the thin ends keep the halo color.
    vec3 light = cool.rgb * around * halo_level + mix(cool.rgb, hot.rgb, smoothstep(0.05, 0.6, level)) * stroke * smoothstep(0.0, 0.45, level);
    light = max(light, cool.rgb * stroke * rest);
    vec4 o = lit(c, light * amount);
    return vec4(clamp(undither(o.rgb, at), 0.0, 1.0), o.a);
}
