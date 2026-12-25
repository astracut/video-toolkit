//#include _common.glsl
#define HALVES source
uniform vec2 at0;            // a point of the cut, pixels
uniform vec2 way;            // unit vector along the cut
uniform vec4 now;            // gap of the first half, gap of the second, slide, turn: at the end of the exposure
uniform vec4 was;            // the same at its start
uniform int taps;
uniform float shade;
uniform float light;
uniform vec4 light_color;
vec4 half_at(vec2 p, vec4 s, float side, out float seam) {
    vec2 n = vec2(way.y, -way.x) * side;                                    // out of the cut, into this half
    vec2 q = p - at0 - n * (side > 0.0 ? s.x : s.y) - way * s.z * side;
    float a = s.w * side, c = cos(a), z = sin(a);
    q = vec2(c * q.x + z * q.y, -z * q.x + c * q.y);
    seam = dot(q, n);
    float k = clamp(seam + 0.5, 0.0, 1.0);
    vec2 uv = (q + at0) / resolution;
    if (k <= 0.0) { return vec4(0.0); }                                     // past the frame the picture goes on (mirror or edge), so no strip opens at the sides
    vec4 t = pre(HALVES(uv));
    if (light > 0.0) { t.rgb += light_color.rgb * t.a * light * exp(-seam / (1.6 * px)) * min(length(s.xy) / (6.0 * px), 1.0) * (1.0 - t.rgb); }
    return t * k;
}
// The shadow a half throws past its cut edge: its own alpha along the seam, wider the farther away.
float shadow(vec2 p, vec4 s, float side) {
    vec2 n = vec2(way.y, -way.x) * side;
    vec2 q = p - at0 - n * (side > 0.0 ? s.x : s.y) - way * s.z * side;
    float a = s.w * side, c = cos(a), z = sin(a);
    q = vec2(c * q.x + z * q.y, -z * q.x + c * q.y);
    float d = -dot(q, n);
    if (d <= 0.0 || d > 260.0 * px) { return 0.0; }
    float sum = 0.0;
    for (int j = -3; j <= 3; j++) { sum += HALVES((q + n * (d + 2.0 * px) + way * float(j) * d * 0.35 + at0) / resolution).a; }
    return exp(-d / (46.0 * px)) * sum / 7.0 * min(length(s.xy) / (30.0 * px), 1.0);
}
// Both halves over the exposure. The result is premultiplied; `dark` is the shadow they throw on what lies below.
vec4 halves(vec2 p, out float dark) {
    vec4 sum = vec4(0.0);
    dark = 0.0;
    float jitter = taps > 1 ? rnd(p, int(frame)) : 0.5;
    for (int i = 0; i < taps; i++) {
        vec4 s = mix(was, now, (float(i) + jitter) / float(taps));
        float a, b;
        vec4 one = half_at(p, s, 1.0, a);
        vec4 two = half_at(p, s, -1.0, b);
        sum += one + two * (1.0 - one.a);
    }
    if (shade > 0.0) { vec4 s = mix(was, now, 0.5); dark = max(shadow(p, s, 1.0), shadow(p, s, -1.0)) * shade; }
    return sum / float(taps);
}
