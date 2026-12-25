// Light on a picture: screen, with its own alpha where the picture is transparent.
vec4 lit(vec4 c, vec3 light) {
    vec3 l = clamp(light, 0.0, 1.0);
    vec3 rgb = 1.0 - (1.0 - c.rgb * c.a) * (1.0 - l);
    float a = c.a + max(l.r, max(l.g, l.b)) * (1.0 - c.a);
    return a > 0.0001 ? vec4(rgb / a, a) : c;
}
