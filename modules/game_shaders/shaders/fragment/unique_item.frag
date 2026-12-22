// Unique items, "Reliquias Estranhas" (2026-12-21).
// One source for every unique item's shader, "Unique - <key>": shaders.lua
// puts "#define STYLE n" and the piece's three tones and accent before it
// (registerUniqueItemShaders, from modules/gamelib/uniqueitems.lua). The
// server picks the name from the item's unique key (Rarity.itemShaderName).
// With "#define DOLL 1" it is the same piece worn on a paper doll figure.
//
// A rarity grade enriches an item and leaves its colours alone
// (rarity_doll.frag). A unique is the opposite, the owner's words: "itens
// que mudariam o sprite mesmo, um shader mais esquisito, deixaria bem mais
// diferente o item". So this one REPAINTS: the piece is redrawn in three
// tones of its own (TONE_LOW, TONE_MID, TONE_HIGH, by the sprite's shading,
// so the drawing and its volume stay), its outline burns in ACCENT, and each
// piece has one strange thing happening to it, its STYLE:
//   1 EMBER    the dark seams glow like coals and breathe, heat climbs the
//              piece in waves, sparks leave upwards
//   2 VOID     a hole in the shape of the piece: a night sky inside its
//              outline, stars that blink, and of the drawing only its
//              lightest lines
//   3 PRISM    cut crystal: the shading breaks into flat facets and a full
//              spectrum turns through them
//   4 BLOOD    a heart: two beats and a rest, the whole piece flushing with
//              each; drops run down it
//   5 SPECTRE  half there: bands of it thin out as they rise, and now and
//              then it nearly goes
//   6 VENOM    it seethes: bubbles swell and burst over it, the highlights
//              drip
//   7 GLITCH   rows of it slip sideways, its colours come apart, blocks of
//              it flip
//   8 STORM    dark metal; a bolt of lightning crosses it and lights
//              everything for an instant
//
// Drawn in SPRITE pixels and in blocks of 32 (the atlas places sprites at
// multiples of 32, so a pattern stays put from one walking frame to the
// next). At the border of the sprite's rect a neighbour can be another
// sprite: a few edge pixels then stay unlit. u_Time wraps at 600 s: every
// period divides it. Texture reads: the pixel, eight around it for
// the outline, and two more in GLITCH. No new uniforms.
#ifndef STYLE
#define STYLE 1
#endif
#ifndef TONE_LOW
#define TONE_LOW vec3(0.10, 0.02, 0.02)
#endif
#ifndef TONE_MID
#define TONE_MID vec3(0.62, 0.14, 0.06)
#endif
#ifndef TONE_HIGH
#define TONE_HIGH vec3(1.00, 0.72, 0.30)
#endif
#ifndef ACCENT
#define ACCENT vec3(1.00, 0.45, 0.10)
#endif
#ifndef DOLL
#define DOLL 0
#endif
// How strong the strange thing is on the FIGURE (the "... - Doll" variants):
// the repaint stays whole, what moves is this much of itself.
#ifndef DOLL_STRENGTH
#define DOLL_STRENGTH 0.6
#endif
uniform sampler2D u_Tex0;
uniform float u_Time;
uniform vec2 u_Resolution;
// the size of one texel is its scale; same declaration as the vertex shader
uniform highp mat3 u_TextureMatrix;
varying vec2 v_TexCoord;
const float TAU = 6.28318530718;
const float CELL = 0.19634954085; // TAU / 32: one turn every 32 sprite pixels
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
float wave(float x) { return 0.5 + 0.5 * sin(x); }
float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
// the piece's own three tones, by how light the sprite is there
vec3 tones(float l) {
    return l < 0.5 ? mix(TONE_LOW, TONE_MID, l * 2.0) : mix(TONE_MID, TONE_HIGH, l * 2.0 - 2.0 * 0.5);
}
vec3 spectrum(float x) { return 0.5 + 0.5 * cos(x + vec3(0.0, 2.094, 4.189)); }
void main() {
    vec2 px = abs(vec2(u_TextureMatrix[0][0], u_TextureMatrix[1][1]));
    // the sprite pixel, and where it is in its block of 32 x 32
    vec2 q = floor(v_TexCoord / px);
    vec2 m = mod(q, 32.0);
    float t = mod(u_Time, 600.0);
#if DOLL
    float K = clamp(float(DOLL_STRENGTH), 0.0, 1.0);
#else
    float K = 1.0;
#endif
    vec2 uv = v_TexCoord;
#if STYLE == 7
    // GLITCH: twice every 3 s a few rows slip one or two pixels sideways
    // (never out of the block of 32: the atlas has another sprite there)
    float slipTime = floor(t * 4.0);
    float slipOn = step(0.72, hash(vec2(slipTime, 3.0))) * K;
    float band = floor(m.y / 3.0);
    float slip = floor(hash(vec2(band, slipTime)) * 5.0) - 2.0;
    slip *= slipOn * step(0.55, hash(vec2(band + 9.0, slipTime)));
    float sx = clamp(m.x + slip, 0.0, 31.0) - m.x;
    uv.x += sx * px.x;
#endif
    vec4 col = texture2D(u_Tex0, uv);
    vec3 src = col.rgb;
    float l = lum(src);
    // the sprite's shading, stretched: most items sit in the middle of the range
    float s = smoothstep(0.06, 0.82, l);
    float hi = smoothstep(0.55, 0.95, l);
    float ink = smoothstep(0.05, 0.22, l);

    // the outline (edge) and the ring just inside it
    float r1 = texture2D(u_Tex0, uv + vec2(px.x, 0.0)).a;
    float l1 = texture2D(u_Tex0, uv - vec2(px.x, 0.0)).a;
    float d1 = texture2D(u_Tex0, uv + vec2(0.0, px.y)).a;
    float u1 = texture2D(u_Tex0, uv - vec2(0.0, px.y)).a;
    float r2 = texture2D(u_Tex0, uv + vec2(2.0 * px.x, 0.0)).a;
    float l2 = texture2D(u_Tex0, uv - vec2(2.0 * px.x, 0.0)).a;
    float d2 = texture2D(u_Tex0, uv + vec2(0.0, 2.0 * px.y)).a;
    float u2 = texture2D(u_Tex0, uv - vec2(0.0, 2.0 * px.y)).a;
    float edge = 1.0 - min(min(r1, l1), min(d1, u1));
    float ring = (1.0 - min(min(r2, l2), min(d2, u2))) * (1.0 - edge);
    // a blade or a strap three pixels wide is all ring: leave it the tones
    ring *= 1.0 - 0.85 * max((1.0 - l2) * (1.0 - r2), (1.0 - u2) * (1.0 - d2));

    float alpha = col.a;
    vec3 c;
    vec3 edgeCol = ACCENT;
    float edgeAmp = 0.92;
    float ringAmp = 0.45;

#if STYLE == 1
    // EMBER
    // (the shading pushed down: a piece that is all light, a golden blade, would be one flat glow)
    float se = s * s * (0.55 + 0.45 * s);
    c = tones(se);
    // coals in the seams: the darkest drawn lines, breathing, each stretch at its own pace
    float seam = (1.0 - smoothstep(0.10, 0.34, l)) * col.a;
    float coal = 0.55 + 0.45 * wave(t * TAU / 3.0 + hash(floor(m / 4.0)) * TAU);
    c = mix(c, mix(ACCENT, vec3(1.0, 0.95, 0.70), 0.35 * coal), seam * (0.55 + 0.45 * K * coal));
    // heat climbing: wavering bands that rise
    float sway = sin(m.y * CELL * 3.0 + t * TAU / 4.0) * 1.5;
    float heat = wave((m.y * 1.5 + (m.x + sway) * 0.5) * CELL * 2.0 + t * TAU / 2.0);
    c += ACCENT * pow(heat, 4.0) * (0.16 + 0.34 * se) * K * ink;
    // sparks: one in a block of 8, leaving upwards
    vec2 sc = floor(m / 8.0);
    float sh = hash(sc + 1.3);
    float life = fract(t / 1.5 + sh);
    vec2 sp = vec2(floor(fract(sh * 13.0) * 8.0), mod(floor(fract(sh * 29.0) * 8.0) - floor(life * 9.0), 8.0));
    vec2 sd = abs(mod(m, 8.0) - sp);
    float spark = step(sd.x + sd.y, 0.5) * step(0.45, fract(sh * 5.0)) * sin(life * 3.14159265);
    c = mix(c, vec3(1.0, 0.92, 0.60), spark * K);
    edgeCol = mix(ACCENT, vec3(1.0, 0.90, 0.55), 0.35 * coal);
#elif STYLE == 2
    // VOID
    // the piece is a hole in the shape of itself: a night sky inside its outline, and of its
    // drawing only the lightest lines are left, as if scratched on glass
    vec3 night = mix(TONE_LOW * 0.45, TONE_LOW * 1.5 + TONE_MID * 0.30, wave((m.x - m.y) * CELL + t * TAU / 12.0));
    // a slow cloud of the accent drifting through it
    night += ACCENT * 0.20 * pow(wave((m.x * 0.6 + m.y) * CELL * 2.0 - t * TAU / 8.0), 3.0);
    float st = hash(m + 17.0);
    float blink = pow(wave(t * TAU / 3.0 + st * TAU * 7.0), 6.0);
    float star = step(0.88, st) * (0.25 + 0.75 * mix(1.0, blink, K));
    night += mix(TONE_HIGH, vec3(1.0), 0.6) * star;
    c = night;
    // the drawing: its shading as a faint relief, its highlights as lines of light
    c += TONE_MID * 0.30 * smoothstep(0.35, 0.80, s);
    c = mix(c, TONE_HIGH, smoothstep(0.62, 0.95, s) * 0.85);
    // the darkest ink of the sprite stays darker than the sky, so the shape still reads
    c *= 0.45 + 0.55 * ink;
    edgeCol = mix(ACCENT, vec3(1.0), 0.20 + 0.30 * wave(t * TAU / 4.0));
    ringAmp = 0.18;
#elif STYLE == 3
    // PRISM
    // facets: the shading in four flat steps, each step's place in the block turns the spectrum
    float step4 = floor(s * 4.0 + 0.5) / 4.0;
    float facet = floor((m.x * 0.7 + m.y) / 4.0) + floor((m.x - m.y * 0.6) / 5.0) * 3.0;
    vec3 rain = spectrum(facet * 1.7 + step4 * 5.0 + t * TAU / 6.0 * mix(0.4, 1.0, K));
    c = mix(tones(step4), rain, 0.62);
    c = mix(c, c * (0.45 + 0.9 * step4), 0.8);
    // the cut edges of the facets catch the light
    float cut = step(0.5, abs(floor(s * 4.0 + 0.5) - floor(smoothstep(0.06, 0.82, lum(texture2D(u_Tex0, uv + vec2(px.x, px.y)).rgb)) * 4.0 + 0.5)));
    c = mix(c, vec3(1.0), cut * 0.38 * ink);
    c = mix(c, vec3(1.0), hi * 0.35);
    edgeCol = spectrum((m.x + m.y) * CELL * 2.0 - t * TAU / 3.0);
    edgeCol = mix(edgeCol, vec3(1.0), 0.35);
    ringAmp = 0.25;
#elif STYLE == 4
    // BLOOD
    c = tones(s * (0.6 + 0.4 * s));
    // two beats and a rest, every 1.5 s
    float ph = fract(t / 1.5);
    float beat = exp(-pow((ph - 0.08) * 14.0, 2.0)) + 0.7 * exp(-pow((ph - 0.30) * 14.0, 2.0));
    beat *= K;
    c = mix(c, mix(c, TONE_HIGH, 0.55) + ACCENT * 0.25, beat * (0.35 + 0.45 * s));
    // drops: some columns run, a bright head and a trail behind it
    float colh = hash(vec2(m.x, 7.0));
    float run = fract(m.y / 32.0 - t / 4.0 + colh);
    float drop = step(0.62, colh) * (pow(run, 10.0) * 0.9 + step(0.975, run));
    c = mix(c, mix(TONE_HIGH, vec3(1.0), 0.35), drop * 0.70 * ink * K);
    // the dark keeps a wet shine
    c += TONE_MID * 0.35 * (1.0 - s) * hi;
    edgeCol = mix(TONE_LOW * 1.6, ACCENT, 0.45 + 0.55 * clamp(beat, 0.0, 1.0));
#elif STYLE == 5
    // SPECTRE
    c = tones(s);
    c = mix(c, vec3(lum(c)), 0.25);
    // bands thin out as they rise
    float bandS = wave(m.y * CELL * 4.0 + t * TAU / 2.0);
    float thin = 0.50 + 0.30 * bandS;
    // and every 5 s it nearly goes, twice in a row
    float ph5 = fract(t / 5.0);
    float gone = max(exp(-pow((ph5 - 0.50) * 28.0, 2.0)), exp(-pow((ph5 - 0.58) * 28.0, 2.0)));
    alpha = col.a * mix(1.0, thin * (1.0 - 0.72 * gone), 0.25 + 0.75 * K);
    // a scan line of light climbing it
    float scan = pow(wave(m.y * CELL - t * TAU / 4.0), 24.0);
    c = mix(c, mix(ACCENT, vec3(1.0), 0.5), scan * 0.75 * K);
    c += ACCENT * 0.18 * bandS;
    edgeCol = mix(ACCENT, vec3(1.0), 0.55);
    edgeAmp = 1.0;
    ringAmp = 0.70;
    // the outline does not fade with the rest: a shape of light around something half there
    alpha = mix(alpha, col.a, edge * 0.85);
#elif STYLE == 6
    // VENOM
    c = tones(s * (0.45 + 0.55 * s));
    // bubbles: one in a block of 8 swells for 2 s and bursts
    vec2 bc = floor(m / 8.0);
    float bh = hash(bc + 5.1);
    float grow = fract(t / 2.0 + bh);
    vec2 centre = floor(vec2(fract(bh * 13.0), fract(bh * 29.0)) * 6.0) + 1.0;
    float dist = length(mod(m, 8.0) - centre);
    float radius = 0.4 + 2.6 * grow;
    float shell = (1.0 - smoothstep(0.0, 0.9, abs(dist - radius))) * (1.0 - grow * grow);
    float inside = step(dist, radius) * (1.0 - grow);
    float on = step(0.35, fract(bh * 7.0)) * K * ink;
    c = mix(c, TONE_HIGH, shell * 0.75 * on);
    c = mix(c, mix(c, ACCENT, 0.5), inside * 0.45 * on);
    // the highlights drip: they slide down a pixel or two and back
    float sag = wave(m.x * CELL * 5.0 + t * TAU / 3.0);
    c = mix(c, ACCENT, hi * 0.55 * (0.55 + 0.45 * sag));
    // a sick sheen crossing it
    c += ACCENT * 0.20 * pow(wave((m.x - m.y) * CELL * 2.0 + t * TAU / 5.0), 5.0) * K * ink;
    edgeCol = mix(TONE_LOW, ACCENT, 0.80);
#elif STYLE == 7
    // GLITCH
    c = tones(s);
    // the colours come apart: red from a pixel to the left, blue from one to the right
    float split = (1.0 + slipOn) * K;
    float lr = lum(texture2D(u_Tex0, uv - vec2(split * px.x * step(1.0, m.x), 0.0)).rgb);
    float lb = lum(texture2D(u_Tex0, uv + vec2(split * px.x * step(m.x, 30.0), 0.0)).rgb);
    vec3 apart = vec3(tones(smoothstep(0.06, 0.82, lr)).r, c.g, tones(smoothstep(0.06, 0.82, lb)).b);
    c = mix(c, apart, 0.85);
    c += ACCENT * 0.30 * abs(lr - lb) * 4.0 * K;
    // blocks of it flip to their negative for a quarter of a second
    vec2 blk = floor(m / 8.0);
    float flip = step(0.86, hash(blk + floor(t * 4.0) * 0.37)) * K;
    c = mix(c, 1.0 - c, flip * 0.85);
    // scan lines
    c *= 0.86 + 0.14 * step(1.0, mod(m.y, 2.0));
    edgeCol = mix(ACCENT, TONE_HIGH, step(0.5, hash(vec2(floor(m.y / 2.0), slipTime))));
    ringAmp = 0.20;
#else
    // STORM
    c = tones(s);
    // the bolt: every 3 s a jagged line comes down the block, its path new each time
    float strike = floor(t / 3.0);
    float ph3 = fract(t / 3.0);
    float path = 16.0 + (hash(vec2(strike, 1.0)) - 0.5) * 14.0;
    // it walks sideways row by row
    float jag = 0.0;
    jag += (hash(vec2(floor(m.y / 4.0), strike)) - 0.5) * 9.0;
    jag += (hash(vec2(floor(m.y / 2.0) + 40.0, strike)) - 0.5) * 3.0;
    float bx = abs(m.x - (path + jag));
    float live = (exp(-pow((ph3 - 0.06) * 20.0, 2.0)) + 0.6 * exp(-pow((ph3 - 0.16) * 26.0, 2.0))) * K;
    float bolt = (1.0 - smoothstep(0.0, 1.2, bx)) + 0.35 * (1.0 - smoothstep(0.0, 3.5, bx));
    c = mix(c, vec3(1.0), clamp(bolt, 0.0, 1.0) * live * ink);
    // and everything is lit for that instant
    c = mix(c, c * 1.9 + ACCENT * 0.25, live * 0.55);
    // between strikes a charge creeps over the highlights
    c += ACCENT * 0.35 * hi * wave((m.x + m.y) * CELL * 3.0 - t * TAU / 1.5) * K;
    edgeCol = mix(ACCENT * 0.75, vec3(1.0), clamp(live, 0.0, 1.0));
#endif

    // the outline burns in the accent; the ring inside it takes a little of it
    c = mix(c, edgeCol, edge * edgeAmp * col.a);
    c = mix(c, mix(c, edgeCol, 0.75), ring * ringAmp * (0.6 + 0.4 * ink));
    gl_FragColor = vec4(clamp(c, 0.0, 1.0), alpha);
}
