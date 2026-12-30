// The window's colour at its edge, `t` of the way along: the median of five samples 4 px apart, so a letter that touches the
// edge does not streak through the join while a toolbar's boundary stays sharp.
vec3 edgeColor(sampler2D strip, float side, float t, float texel, vec3 base) {
    vec3 v[5];
    for (int i = 0; i < 5; i++) {
        float at = clamp(t + float(i - 2) * 4.0 * texel, 0.5 * texel, 1.0 - 0.5 * texel);
        vec4 s = texture(strip, side > 0.5 ? vec2(0.5, at) : vec2(at, 0.5));
        v[i] = s.rgb + base * (1.0 - s.a);
    }
    for (int i = 0; i < 4; i++)
        for (int j = 0; j < 4 - i; j++) {
            vec3 lo = min(v[j], v[j + 1]);
            v[j + 1] = max(v[j], v[j + 1]);
            v[j] = lo;
        }
    return v[2];
}
