float box(vec2 p, vec2 b, float r) { r = min(r, min(b.x, b.y)); vec2 q = abs(p) - b + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }
float cover(float d, float unit) { return clamp(0.5 - d / unit, 0.0, 1.0); }
// What a line keeps of its ink when it is thinner than one drawn pixel.
float thin(float w, float unit) { return w < unit ? 4.0 * w * unit / ((w + unit) * (w + unit)) : 1.0; }
vec4 over(vec4 top, vec4 under) { float a = top.a + under.a * (1.0 - top.a); return vec4(a > 0.0 ? (top.rgb * top.a + under.rgb * under.a * (1.0 - top.a)) / a : top.rgb, a); }

uniform float px;
uniform float cam_x;
uniform float cam_y;
uniform float zoom;
uniform float x;
uniform float y;
uniform float width;
uniform float height;
uniform float radius;
uniform float turn;
uniform float line;
uniform float soft;
uniform vec4 fill;
uniform vec4 edge;
uniform float light;
uniform float depth;
uniform float shadow;
uniform float shadow_size;
uniform float shadow_x;
uniform float shadow_y;
uniform vec4 shadow_ink;
vec4 effect(vec2 uv) {
    vec2 w = (uv - 0.5) * resolution / px / zoom + vec2(cam_x, cam_y) - vec2(x, y);
    // One drawn pixel is the least an edge is soft: in a small preview thin edges would turn a dot into a square.
    float drawn = 1.0 / px / zoom;
    float edge_px = max(soft / zoom, drawn);
    float c = cos(turn), s = sin(turn);
    w = vec2(c * w.x + s * w.y, -s * w.x + c * w.y);
    float d = box(w, vec2(width, height) * 0.5, radius);
    float a = fill.a * cover(d, edge_px) * thin(min(width, height), drawn);
    vec4 o = vec4(fill.rgb, a);
    vec2 h = max(vec2(width, height) * 0.5, vec2(1.0));
    // The key light stands at the upper left and stays there while the card turns.
    vec2 to_light = vec2(-c * 0.5 - s * 0.866, s * 0.5 - c * 0.866);
    if (light > 0.0) {
        float broad = smoothstep(-1.25, 1.25, dot(w / h, to_light));
        vec2 e = vec2(1.0, 0.0);
        vec2 n = vec2(box(w + e.xy, h, radius) - box(w - e.xy, h, radius), box(w + e.yx, h, radius) - box(w - e.yx, h, radius)) * 0.5;
        float lit = smoothstep(-3.5 - soft / zoom, -0.5, d) * max(dot(n, to_light), 0.0);
        float bright = dot(fill.rgb, vec3(0.299, 0.587, 0.114));
        vec3 k = fill.rgb * (1.0 - light * 0.2 * (1.0 - broad));
        k = mix(k, vec3(1.0), light * broad * broad * mix(0.11, 0.2, bright));
        k = mix(k, vec3(1.0), light * lit * mix(0.3, 0.7, bright));
        o.rgb = k;
    }
    if (depth > 0.0) {
        // Its thickness shows below the lower edge.
        vec2 v = vec2(s, c) * depth;
        float t = box(w - v * 0.5, h + abs(v) * 0.5, radius);
        o = over(o, vec4(fill.rgb * 0.55, fill.a * cover(t, edge_px)));
    }
    if (shadow > 0.0) {
        vec2 v = vec2(c * shadow_x + s * (shadow_y + depth), -s * shadow_x + c * (shadow_y + depth));
        float t = box(w - v, h, radius + shadow_size * 0.5) / max(shadow_size, 0.5 * edge_px);
        float k = 1.0 - smoothstep(-1.0, 1.0, t);
        o = over(o, vec4(shadow_ink.rgb, shadow_ink.a * shadow * k));
    }
    if (line > 0.0) { o = over(vec4(edge.rgb, edge.a * cover(abs(d + line * 0.5) - line * 0.5, edge_px) * thin(line, drawn)), o); }
    return o;
}
