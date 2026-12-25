// A monster seen deep in a hole of the hunts' hub (tplabels.lua, which puts
// the two numbers in front of this text). The engine draws a UICreature in a
// picture of 64 x 64 pixels: this one draws it smaller round the middle of that
// picture, smooth, a little cold, and cut in a circle.
//   RADIUS  of the circle, in pixels of the picture
//   ZOOM    how many pixels of the monster go in one of the picture
varying highp vec2 v_TexCoord;
uniform highp mat3 u_TextureMatrix;
uniform sampler2D u_Tex0;

void main()
{
    vec2 away = gl_FragCoord.xy - 32.0;
    float far = length(away);
    if (far >= RADIUS)
        discard;
    vec2 texel = abs(vec2(u_TextureMatrix[0][0], u_TextureMatrix[1][1]));
    vec2 at = v_TexCoord + away * (ZOOM - 1.0) * texel;
    vec2 part = texel * ZOOM / 3.0;
    // nine looks for each pixel: a monster this small would be all grain
    vec3 body = vec3(0.0);
    float solid = 0.0;
    for (int x = -1; x <= 1; x++) {
        for (int y = -1; y <= 1; y++) {
            vec2 spot = at + vec2(float(x), float(y)) * part;
            if (spot.x > 0.0 && spot.y > 0.0 && spot.x < 1.0 && spot.y < 1.0) {
                vec4 one = texture2D(u_Tex0, spot);
                float here = min(one.a, 1.0);
                body += one.rgb * here;
                solid += here;
            }
        }
    }
    // a thin pale edge round it, by which a dark one stands off the black
    float edge = 0.0;
    for (int i = 0; i < 8; i++) {
        float turn = float(i) * 0.7854;
        vec2 spot = at + vec2(cos(turn), sin(turn)) * texel * ZOOM * 1.15;
        if (spot.x > 0.0 && spot.y > 0.0 && spot.x < 1.0 && spot.y < 1.0)
            edge = max(edge, texture2D(u_Tex0, spot).a);
    }
    if (solid < 0.05) {
        if (edge < 0.05)
            discard;
        gl_FragColor = vec4(0.62, 0.68, 0.82, min(edge, 1.0) * 0.42 * (1.0 - smoothstep(RADIUS - 3.0, RADIUS, far)));
        return;
    }
    // (the dark ones lighter, the darker the more: all round them is black)
    body /= solid;
    float dark = 1.0 - smoothstep(0.10, 0.36, dot(body, vec3(0.3, 0.59, 0.11)));
    body = pow(body, vec3(0.82 - 0.24 * dark));
    float light = dot(body, vec3(0.3, 0.59, 0.11));
    body = mix(body, light * vec3(0.76, 0.92, 1.24), 0.18) * 1.04;
    gl_FragColor = vec4(body, solid / 9.0 * (1.0 - smoothstep(RADIUS - 3.0, RADIUS, far)));
}
