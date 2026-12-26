// What a place of rift.lua shows until its own shader is made (a slow card takes
// seconds, and the game goes on meanwhile): night where the map has nothing but
// the flat colours that the shader draws over, or it would all be blue.
uniform sampler2D u_Tex0;
varying vec2 v_TexCoord;

float is(vec3 c, vec3 flat_)
{
    vec3 a = abs(c * 255.0 - flat_);
    return step(max(a.r, max(a.g, a.b)), 6.0);
}

void main()
{
    vec3 c = texture2D(u_Tex0, v_TexCoord).rgb;
    float none = max(is(c, vec3(39.0, 76.0, 165.0)), max(is(c, vec3(12.0, 8.0, 26.0)), is(c, vec3(58.0, 44.0, 124.0))));
    gl_FragColor = vec4(mix(c, vec3(0.012, 0.010, 0.026), none), 1.0);
}
