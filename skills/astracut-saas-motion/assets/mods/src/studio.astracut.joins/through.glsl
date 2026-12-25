//#include _through.glsl
uniform bool second;
vec4 effect(vec2 uv) {
    vec2 p = uv * resolution;
    vec4 sum = vec4(0.0);
    float jitter = taps > 1 ? rnd(p, int(frame)) : 0.5;
    for (int i = 0; i < taps; i++) {
        float seen;
        vec2 q = fold(lens(p, mix(was, now, (float(i) + jitter) / float(taps))), seen);
        sum += pre(second ? to(q) : from(q)) * seen;
    }
    return straight(sum / float(taps));
}
