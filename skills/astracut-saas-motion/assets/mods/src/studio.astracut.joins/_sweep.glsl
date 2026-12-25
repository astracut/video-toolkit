//#include _common.glsl
uniform vec2 way;            // unit vector of travel
uniform float line;          // where the middle of the light is along `way`, pixels
uniform float beam_size;
uniform float amount;
uniform float tail;          // the long tail dies out before the end
uniform vec4 color;
// Steep towards the old world, long towards the new one: light that is pulled along, not a bar. The worlds change
// under its brightest part, a little behind the middle.
float world(float d, float soft) { return 1.0 - smoothstep(-1.0, 1.0, (d + 0.32 * soft) / (0.62 * max(soft, 1.0))); }
float beam(float d) {
    float ahead = exp(-d * d / (beam_size * beam_size * 0.09));
    float behind = 0.76 * exp(-d * d / (beam_size * beam_size * 0.17)) + 0.24 * tail * exp(d / (beam_size * 0.62));
    return d > 0.0 ? ahead : behind;
}
