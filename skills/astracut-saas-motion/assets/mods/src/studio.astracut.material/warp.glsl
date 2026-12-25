// Liquid: the picture is carried along a slow swirl without sources or sinks, so shapes flow and never tear.
uniform float push;        // px
uniform float size;        // px
uniform vec2 way;          // direction the stretch follows
uniform float stretch;
uniform float fine;
uniform float split;
uniform float light;       // folds that turn away from the light darken, the others brighten
uniform vec2 flow;
uniform float variation;
//! include noise.glsl
//! include sample.glsl
float field(vec2 p) {
    int k = 300 + int(variation);
    return cell(p + flow, k) + 0.45 * fine * cell(p * 2.17 - flow * 1.3 + 7.0, k + 1);
}
vec2 shift(vec2 at) {
    vec2 p = at / size;
    p = vec2(dot(p, way) / stretch, dot(p, vec2(-way.y, way.x)));
    float e = 0.02;
    float gx = (field(p + vec2(e, 0.0)) - field(p - vec2(e, 0.0))) / (2.0 * e);
    float gy = (field(p + vec2(0.0, e)) - field(p - vec2(0.0, e))) / (2.0 * e);
    vec2 v = vec2(gy, -gx / stretch) * 0.72;                          // about -1..1
    return (way * v.x + vec2(-way.y, way.x) * v.y) * push;
}
vec4 effect(vec2 uv) {
    vec2 at = uv * resolution;
    vec4 sum = vec4(0.0);
    for (int i = 0; i < 4; i++) {
        // Four samples in the pixel keep thin strokes whole where the liquid squeezes them.
        vec2 o = vec2(i < 2 ? -0.125 : 0.375, i == 0 || i == 3 ? 0.375 : -0.125) * (i == 0 || i == 2 ? 1.0 : -1.0);
        vec2 p = at + o;
        vec2 d = shift(p);
        vec4 c = pm(p + d);
        if (split > 0.0) {
            vec4 r = pm(p + d * (1.0 + split));
            vec4 b = pm(p + d * (1.0 - split));
            c = vec4(r.r, c.g, b.b, max(c.a, max(r.a, b.a)));
        }
        sum += c;
    }
    vec4 o = straight(sum * 0.25);
    if (light > 0.0) {
        vec2 v = shift(at) / max(push, 0.001);
        float k = clamp(dot(v, vec2(-0.5, -0.866)) * 1.5, -1.0, 1.0) * light;
        o.rgb = k > 0.0 ? mix(o.rgb, vec3(1.0), k * 0.55) : o.rgb * (1.0 + k * 0.62);
    }
    return o;
}
