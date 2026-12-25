//#include _common.glsl
uniform float at;            // frames since the first band starts
uniform float leave;         // frames until the bands leave
uniform float band_time;
uniform float band_step;
uniform int bands;
uniform int way;
uniform bool flip;
uniform vec4 color1;
uniform vec4 color2;
uniform vec4 color3;
uniform vec4 color4;
uniform vec4 color5;
uniform vec4 color6;
uniform vec4 color7;
uniform vec4 color8;
vec4 tone(int i) {
    if (i == 0) { return color1; }
    if (i == 1) { return color2; }
    if (i == 2) { return color3; }
    if (i == 3) { return color4; }
    if (i == 4) { return color5; }
    if (i == 5) { return color6; }
    if (i == 6) { return color7; }
    return color8;
}
// x: 1 where the old picture shows, y: 1 where the new one shows; color: the band here.
vec2 stairs(vec2 uv, out vec4 color) {
    vec2 q = way < 2 ? uv : uv.yx;                                          // q.x runs with the bands, q.y across them
    float side = way < 2 ? resolution.x : resolution.y;
    if (way == 1 || way == 3) { q.x = 1.0 - q.x; }
    int i = clamp(int(floor(q.y * float(bands))), 0, bands - 1);
    // Fewer or more bands than colors: the same ramp, sampled evenly.
    float s = float(i) * 7.0 / float(max(bands - 1, 1));
    color = mix(tone(int(floor(s))), tone(min(int(floor(s)) + 1, 7)), fract(s));
    if (flip) { i = bands - 1 - i; }
    float a = clamp((at - band_step * float(i)) / band_time, 0.0, 1.0);
    float b = clamp((at - leave - band_step * float(bands - 1 - i)) / band_time, 0.0, 1.0);
    float head = 1.0 - pow(1.0 - a, 4.0);
    float tail = b * b * b * b;
    return vec2(clamp((q.x - head) * side + 0.5, 0.0, 1.0), clamp((tail - q.x) * side + 0.5, 0.0, 1.0));
}
