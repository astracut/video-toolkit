uniform float px;
uniform vec2 speed;
uniform vec2 middle;
uniform float grow;
uniform float spin;
uniform float open;
vec4 effect(vec2 uv) {
    vec2 p = (uv - 0.5) * resolution;
    vec2 r = p - middle;
    vec2 v = speed + r * grow + vec2(-r.y, r.x) * spin;       // px a frame at this place
    v *= 1.4;                                                 // the triangle is narrower than a box of the same length
    float len = length(v) * open;
    if (len < 1.0) { return source(uv); }
    int n = int(clamp(len * 0.75, 4.0, 48.0));
    vec4 sum = vec4(0.0);
    float all = 0.0;
    for (int i = 0; i < n; i++) {
        float s = (float(i) + 0.5) / float(n) - 0.5;
        vec4 c = source((p + v * open * s) / resolution + 0.5);
        float k = 1.0 - abs(s) * 2.0;
        sum += vec4(c.rgb * c.a, c.a) * k; all += k;
    }
    sum /= all;
    return vec4(sum.a > 0.0 ? sum.rgb / sum.a : sum.rgb, sum.a);
}
