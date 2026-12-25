uniform float band_y;      // px
uniform float band;        // px
uniform float depth;       // px over which the focus is lost
uniform float sharp;       // px
uniform float blur;        // px
float blur_at(float y) {
    float t = clamp((abs(y - band_y) - band * 0.5) / max(depth, 1.0), 0.0, 1.0);
    return max(mix(sharp, blur, t * (2.0 - t) * 0.5 + t * 0.5), 0.12);
}
float in_band(float y) { return 1.0 - smoothstep(0.35, 1.0, abs(y - band_y) / max(band * 0.5, 1.0)); }
