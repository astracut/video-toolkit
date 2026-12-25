// Silk: overlapping folds. Each fold has one hard crease with the light just beside it, a body that fades into
// shade, and a length along the crease where it opens and closes. A window over the folds makes it a wipe.
uniform vec4 shade;
uniform vec4 body;
uniform vec4 ridge;
uniform vec2 along;        // direction of the creases
uniform float across;      // half the picture, measured across the creases
uniform float cloth;       // width of the cloth, same unit
uniform float lead;        // where its front edge is
uniform int folds;
uniform float wave;
uniform float crease;
uniform float spread;
uniform float gloss;
uniform float cover;
uniform float flow;
uniform float variation;
uniform float grain;
uniform int grain_step;
uniform float px;
//! include noise.glsl
float line_noise(float x, float k) {
    float i = floor(x);
    float f = x - i;
    f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    ivec2 c = ivec2(int(i), int(k));
    return mix(rnd(c, 5), rnd(c + ivec2(1, 0), 5), f);
}
vec4 effect(vec2 uv) {
    vec2 p = (uv - 0.5) * output_resolution / min(output_resolution.x, output_resolution.y);
    float u = dot(p, along);
    float v = dot(p, vec2(-along.y, along.x));
    float gap = cloth / float(folds);
    float aa = 1.2 / min(resolution.x, resolution.y);
    float edge = mix(gap * 0.22, aa, crease);
    float light = 0.0;     // body, 0..1
    float shine = 0.0;     // ridge, 0..1
    for (int i = 0; i < folds; i++) {
        float k = float(i) + variation * 17.0;
        // A crease is nearly straight; it leans and sags a little. The fold opens and closes along it.
        float lean = (rnd(ivec2(int(k), 4), 9) - 0.5) * 0.10 * u;
        float sag = line_noise(u * 0.42 + k * 3.7 + flow * 0.5, k) - 0.5 + 0.22 * (line_noise(u * 1.1 - flow * 0.35 + k * 1.9, k + 40.0) - 0.5);
        float at = lead - cloth + (float(i) + 0.30 + 0.40 * rnd(ivec2(int(k), 3), 9)) * gap + wave * (lean + 0.34 * sag);
        float d = v - at;
        float open = smoothstep(0.26, 0.60, line_noise(u * 0.75 + k * 5.3 - flow * 0.6, k + 80.0));
        float size = gap * spread * (0.35 + 1.5 * line_noise(u * 1.3 + k * 2.1 + flow * 0.4, k + 120.0));
        float over = smoothstep(-edge, edge, d) * mix(0.12, 1.0, open);
        float before = exp(min(d, 0.0) / (gap * 0.20)) * step(d, 0.0);
        light *= 1.0 - 0.85 * open * before;                          // the shade a crease throws in front of it
        shine *= 1.0 - 0.95 * open * before;
        float t = max(d, 0.0) / size;
        float b = open * (1.0 - smoothstep(0.08, 1.0, t)) * (0.70 + 0.30 * line_noise(u * 1.9 + k, k + 160.0));
        float r = open * open * (0.62 * exp(-t * 9.0) + 0.38 * exp(-t * 2.8)) * mix(0.30, 1.0, line_noise(u * 1.4 - k, k + 200.0));
        light = mix(light, b, over);
        shine = mix(shine, r, over);
    }
    float soft = gap * 0.9;
    float seen = smoothstep(lead + soft * 0.2, lead - soft, v) * smoothstep(lead - cloth - soft * 0.2, lead - cloth + soft, v);
    float r = clamp(shine * gloss, 0.0, 1.0) * seen;
    float b = clamp(light * 1.1, 0.0, 1.0) * seen;
    float wr = r;
    float wb = (1.0 - r) * b;
    float ws = (1.0 - r) * (1.0 - b) * cover * seen;
    float a = wr + wb + ws;
    if (a < 0.0005) { return vec4(shade.rgb, 0.0); }
    vec3 c = (ridge.rgb * wr + body.rgb * wb + shade.rgb * ws) / a;
    vec2 pixel = uv * resolution;
    c += grain * grain_weight(c * a) * grain_at(pixel, px, grain_step);
    return vec4(clamp(undither(c, pixel), 0.0, 1.0), a);
}
