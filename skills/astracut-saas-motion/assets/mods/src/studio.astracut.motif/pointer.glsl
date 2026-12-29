float cover(float d, float unit) { return clamp(0.5 - d / unit, 0.0, 1.0); }
vec4 over(vec4 top, vec4 under) { float a = top.a + under.a * (1.0 - top.a); return vec4(a > 0.0 ? (top.rgb * top.a + under.rgb * under.a * (1.0 - top.a)) / a : top.rgb, a); }

uniform float px;
uniform float cam_x;
uniform float cam_y;
uniform float zoom;
uniform float x;
uniform float y;
uniform float size;
uniform float turn;
uniform float press;
uniform float ring;
uniform float ring_size;
uniform float line;
uniform float show;
uniform float shadow;
uniform vec4 fill;
uniform vec4 edge;
uniform vec4 ring_ink;

// Distance to the arrow: its tip at 0, one high, corners a little round.
float arrow(vec2 p) {
    vec2 v[7];
    v[0] = vec2(0.03, 0.045); v[1] = vec2(0.03, 0.845); v[2] = vec2(0.226, 0.665); v[3] = vec2(0.362, 0.965);
    v[4] = vec2(0.472, 0.915); v[5] = vec2(0.342, 0.625); v[6] = vec2(0.605, 0.61);
    float d = dot(p - v[0], p - v[0]);
    float s = 1.0;
    int j = 6;
    for (int i = 0; i < 7; i++) {
        vec2 e = v[j] - v[i];
        vec2 w = p - v[i];
        vec2 b = w - e * clamp(dot(w, e) / dot(e, e), 0.0, 1.0);
        d = min(d, dot(b, b));
        bvec3 c = bvec3(p.y >= v[i].y, p.y < v[j].y, e.x * w.y > e.y * w.x);
        if (all(c) || all(not(c))) { s = -s; }
        j = i;
    }
    return s * sqrt(d) - 0.022;
}

vec4 effect(vec2 uv) {
    vec2 w = (uv - 0.5) * resolution / px / zoom + vec2(cam_x, cam_y) - vec2(x, y);
    // One drawn pixel is the least an edge is soft.
    float unit = max(1.0, 1.0 / px) / zoom;
    float high = max(size, 1.0);
    vec4 o = vec4(0.0);
    if (ring > 0.0 && ring < 1.0) {
        // A click goes out from the tip and thins as it goes.
        float gone = 1.0 - (1.0 - ring) * (1.0 - ring);
        float thick = max(high * 0.09 * (1.0 - gone), unit);
        o = vec4(ring_ink.rgb, ring_ink.a * (1.0 - gone) * cover(abs(length(w) - ring_size * high * gone) - thick * 0.5, unit));
    }
    float c = cos(turn), s = sin(turn);
    vec2 q = vec2(c * w.x + s * w.y, -s * w.x + c * w.y);
    float k = high * (1.0 - 0.14 * press);
    if (shadow > 0.0) {
        vec2 fall = vec2(0.035, 0.07) * (1.0 - 0.6 * press);
        float t = arrow(q / k - fall) / 0.14 * 0.5 + 0.5;
        o = over(vec4(0.0, 0.0, 0.0, shadow * show * (1.0 - smoothstep(0.0, 1.0, t))), o);
    }
    float d = arrow(q / k) * k;
    if (line > 0.0) { o = over(vec4(edge.rgb, edge.a * show * cover(d - line, unit)), o); }
    return over(vec4(fill.rgb, fill.a * show * cover(d, unit)), o);
}
