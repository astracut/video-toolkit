// A photograph of a display: black is lifted, white is dull, only a band is in focus, and there the pixel mesh shows.
//! include focus.glsl
uniform float amount;
uniform vec4 black;
uniform vec4 white;
uniform float mesh;
uniform float pitch;       // px
uniform float lamp;
uniform vec2 lamp_at;      // px
uniform float lamp_size;   // px
uniform vec4 lamp_ink;
uniform float grain;
uniform int grain_step;
uniform float px;
//! include noise.glsl
float grating(vec2 at, float step_px, float turn, float shift_by) {
    return cos(2.0 * PI * (dot(at, vec2(cos(turn), sin(turn))) / step_px + shift_by));
}
vec4 effect(vec2 uv) {
    vec4 was = source(uv);
    vec2 at = uv * resolution;
    float s = blur_at(at.y);
    vec4 sum = vec4(0.0);
    float total = 0.0;
    for (int i = -8; i <= 8; i++) {
        float y = float(i) * max(s * 0.34, 0.2);
        float w = exp(-0.5 * y * y / (s * s));
        sum += side(uv + vec2(0.0, y / resolution.y)) * w;
        total += w;
    }
    sum /= total;
    vec3 c = sum.rgb / max(sum.a, 0.0001);
    c = black.rgb + c * (white.rgb - black.rgb);
    float l = lamp * exp(-2.2 * dot(at - lamp_at, at - lamp_at) / (lamp_size * lamp_size));
    c = mix(c, max(c, lamp_ink.rgb), clamp(l, 0.0, 1.0));
    float w = in_band(at.y) * mesh;
    if (w > 0.0) {
        vec3 m = vec3(0.0);
        for (int k = 0; k < 3; k++) {
            float o = float(k) / 3.0;
            m[k] = 0.42 * grating(at, pitch, 0.349, o) + 0.36 * grating(at, pitch * 0.857, 1.902, o * 2.0) + 0.30 * grating(at, pitch * 1.143, 2.740, o);
        }
        c *= 1.0 + w * 0.17 * m;
        c.gb *= 1.0 - 0.045 * w;
    }
    c += grain * grain_weight(c) * grain_at(at, px, grain_step);
    c = clamp(undither(c, at), 0.0, 1.0);
    float a = mix(was.a, sum.a, amount);
    return vec4(mix(was.rgb * was.a, c * sum.a, amount) / max(a, 0.0001), a);
}
