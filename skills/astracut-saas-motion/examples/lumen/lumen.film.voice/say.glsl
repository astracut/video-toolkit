uniform float px; uniform float now;
uniform float front; uniform float band; uniform float upto; uniform float blur; uniform float sway; uniform float dim; uniform float tint; uniform float time_scale;
uniform vec4 dull; uniform vec4 over_ink; uniform float ring_x; uniform float ring_y; uniform float ring_r;
vec4 effect(vec2 uv) {
    vec2 at = (uv - 0.5) * resolution / px;
    float t = now * time_scale;
    float m = smoothstep(front - band, front + band, at.x);
    float said = smoothstep(upto + 30.0, upto - 70.0, at.x);
    if (said <= 0.0) { return vec4(0.0); }
    vec2 off = vec2(0.55 * sin(at.y * 0.021 + t * 3.1), sin(at.x * 0.013 - t * 4.3) + 0.4 * sin(at.x * 0.031 + t * 2.2)) * sway * m * px;
    vec2 p = uv * resolution + off;
    float r = blur * m * px;
    vec4 sum = vec4(0.0); float all = 0.0;
    int n = r < 0.4 ? 1 : 40;
    for (int i = 0; i < n; i++) {
        float k = sqrt((float(i) + 0.5) / float(n)), a = float(i) * 2.399963;
        vec2 q = n == 1 ? p : p + vec2(cos(a), sin(a)) * k * r * 1.7;
        vec4 c = source(q / resolution); float g = n == 1 ? 1.0 : exp(-1.6 * k * k);
        sum += vec4(c.rgb * c.a, c.a) * g; all += g;
    }
    sum /= all;
    vec3 rgb = sum.a > 0.0 ? sum.rgb / sum.a : sum.rgb;
    rgb = mix(rgb, dull.rgb, m * tint);
    if (ring_r > 0.0) { rgb = mix(rgb, over_ink.rgb, clamp(0.5 - (length(at - vec2(ring_x, ring_y)) - ring_r) * px, 0.0, 1.0)); }
    return vec4(rgb, sum.a * mix(1.0, dim, m) * said);
}
