uniform float px;
uniform float x;
uniform float y;
uniform float turn;
uniform float gap;
uniform float shift;
uniform float spin;
vec4 side(vec2 p, float s, vec2 n, vec2 t, vec2 c) {
    vec2 q = p - (n * gap * 0.5 - t * shift * 0.5) * s;
    float a = -spin * s;
    vec2 r = q - c;
    r = vec2(cos(a) * r.x - sin(a) * r.y, sin(a) * r.x + cos(a) * r.y);
    q = r + c;
    float d = dot(r, n) * s;
    vec4 v = source(q / resolution + 0.5);
    vec2 b = abs(q / resolution);
    v.a *= clamp(d + 0.5, 0.0, 1.0) * step(max(b.x, b.y), 0.5);
    return v;
}
vec4 effect(vec2 uv) {
    if (gap == 0.0 && shift == 0.0 && spin == 0.0) { return source(uv); }
    vec2 p = (uv - 0.5) * resolution;
    vec2 n = vec2(cos(turn), sin(turn));
    vec2 t = vec2(-n.y, n.x);
    vec2 c = vec2(x, y);
    vec4 a = side(p, -1.0, n, t, c);
    vec4 b = side(p, 1.0, n, t, c);
    float k = a.a + b.a * (1.0 - a.a);
    return vec4(k > 0.0 ? (a.rgb * a.a + b.rgb * b.a * (1.0 - a.a)) / k : a.rgb, k);
}
