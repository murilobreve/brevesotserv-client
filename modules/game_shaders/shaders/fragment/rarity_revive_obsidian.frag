// Rarity revive - Obsidian, waking: the corpse turns into dark facets of
// volcanic glass with violet light in the joints between them.
uniform float u_Time;
uniform sampler2D u_Tex0;
varying vec2 v_TexCoord;

float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
// the kit's three stops: shadow, material, light
vec3 ramp(float l, vec3 shadow, vec3 mid, vec3 light)
{
    return mix(mix(shadow, mid, smoothstep(0.0, 0.55, l)), light, smoothstep(0.55, 1.0, l));
}
// the red of eyes and mouth stays, so the monster keeps its face
float face(vec3 c) { return smoothstep(0.22, 0.45, c.r - max(c.g, c.b)); }
// the heart waking in the corpse: a double beat (lub-dub) a little faster
// than one a second
float heartbeat(float t)
{
    float f = fract(t * 1.25);
    float lub = (f - 0.08) / 0.08;
    float dub = (f - 0.32) / 0.09;
    return min(1.0, exp(-lub * lub) + 0.6 * exp(-dub * dub));
}
void main()
{
    // the server plays the revive twice as fast as this was drawn for (the
    // owner, 2026-12-03: 3.5 s, not 7): the beat and the breath keep their
    // count over the stage
    float clock = u_Time * 2.0;
    vec4 col = texture2D(u_Tex0, v_TexCoord);
    vec3 c = col.rgb;
    float l = luma(c);
    vec3 shadow = vec3(0.090, 0.090, 0.176);
    vec3 mid = vec3(0.561, 0.455, 0.847);
    vec3 light = vec3(0.612, 0.737, 0.922);
    float t = clamp(l * 1.1, 0.0, 1.0);
    float f = fract(t * 5.0);
    float joint = 1.0 - smoothstep(0.0, 0.12, min(f, 1.0 - f));
    vec3 result = ramp(floor(t * 5.0) / 5.0, shadow, mid * 0.6, light * 0.7);
    result = mix(result, mid, joint * 0.6 * (0.75 + 0.25 * sin(clock * 1.5)));
    // each beat the light runs through the joints and the facets catch it
    float beat = heartbeat(clock);
    result = mix(result, light, beat * (0.7 * joint + 0.25) * smoothstep(0.1, 0.6, l));
    result = mix(result, c, face(c) * 0.6);
    gl_FragColor = vec4(clamp(result, 0.0, 1.0), col.a);
}
