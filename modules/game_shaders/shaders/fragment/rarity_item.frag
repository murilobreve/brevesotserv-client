// Rarity items, "Reliquias Vivas" v2 (2026-12-02).
// One source for the 40 item shaders "Rarity - <Grade> - <Element>":
// shaders.lua puts "#define GRADE n" and "#define ELEMENT n" before it and
// registers each variant (registerRarityItemShaders). The server picks the
// name from the item's grade and its first element tag (Rarity.itemShaderName).
// A piece worn on a paper doll figure has its own source since 2026-12-22,
// rarity_doll.frag; the DOLL variant below ("#define DOLL 1") is what it was
// before and is no longer registered.
//
// Rarity enriches the item, it does not repaint it: the item keeps its own
// colours (a golden helmet stays gold, a red shield red), a little richer at
// each grade. The grade is said by its edge and its light:
//   1 JADE      a green outline, the ring of pixels inside it lit green,
//               breathing every 5 s.
//   2 SAPPHIRE  blue outline and ring; a thin reflection crosses it every 5 s.
//   3 AMETHYST  violet outline and ring, breathing; a reflection every 4 s.
//   4 SOLAR     the outline turns from ink to a lit sunset gold, the ring and
//     GOLD      the highlights take a warm gold light; a broad shine sweeps it
//               every 4 s (the metal brightens in its own hue, a thin white
//               streak at its heart) and four-pointed glints flare and fade.
//   5 LIVING    a lit outline of opal fire (rose, violet, sea green) that
//     OPAL      flows along the edge; opal play on the highlights, following
//               the shading; a band of opal light rises through it every 3 s;
//               glints. No white wash: the item's colours stay under it.
// Up to grade 3 the outline stays dark (the item still stands out on grass
// and sand); from grade 4 it is light. The element (ELEMENT 1..7: fire,
// earth, energy, ice, holy, death, physical) colours the lit ring and sends
// small motes of light through the item, each element moving its own way
// (fire and holy rise, death sinks, ice twinkles in place, energy jumps,
// earth creeps, physical slides); more of them at higher grades.
//
// On the figure (DOLL) it is quieter, by one number, DOLL_STRENGTH below.
// The owner, 2026-12-03, after playing with it and showing friends: "it's
// nice, only sometimes it is very, VERY strong... or give some options".
// On a figure the six pieces touch: six lit outlines became a tangle of
// coloured lines with no silhouette, and from grade 4 the whole character
// glowed; the shine, the rising band, the glints and the motes of six layers,
// each at its own time, washed it white every few seconds while walking.
// He was shown four strengths side by side (hoje 1.0, medio 0.8, suave 0.55,
// discreto 0.25) and chose medio, 2026-12-03: "bota no medio". So at the
// default 0.8 a worn piece keeps its design with a little less of each:
//   - the outline from grade 4 is still mostly lit (it turns to dark ink
//     tinted with the grade as the number falls, fully near 0.25); the ring
//     inside it a little thinner;
//   - the moving lights (shine, rising band) at about two thirds of their
//     strength (they fall with the square of the number) and at half pace,
//     every period doubled (below 0.95); the ring breathes less;
//   - glints in fewer places, a little smaller and softer; motes fewer and
//     fainter (none of grades 1 and 2 at low strength);
//   - a little less saturation added, of the grade's light on the
//     highlights, of warm light (gold) and of opal play (Mythicus).
// At 1.0 the figure is exactly as it was on 2026-12-02. Inventory icons and
// items on the floor (DOLL 0) do not read it and are unchanged.
//
// Everything is drawn in SPRITE pixels (v_TexCoord over the texel size), not
// screen pixels: the same in the map's two options ("Antialiasing" draws the
// map at 1 px per sprite pixel, "Smooth Retro" at 2), crisp pixel art, and it
// moves with a walking figure instead of swimming across it. Patterns repeat
// every 32 texels: the map's atlas places its sprites (32 or 64 px) at
// multiples of 32, so a pattern stays put from one walking frame to the next
// and runs on across the layers of one figure. A sprite's place in the atlas
// is unknown, so nothing is centred on the sprite.
// Nine texture reads: the pixel and eight around it for the outline and the
// ring. At the border of the sprite's rect a neighbour can be another sprite
// of the atlas: a few edge pixels then stay unlit, nothing else. Alpha is
// kept; the darkest ink is kept out of the light. All time periods divide
// 600 s, where u_Time wraps. The client supplies precision headers; no new
// uniforms (u_TextureMatrix is the vertex shader's, read for the texel size).
#ifndef GRADE
#define GRADE 5
#endif
#ifndef ELEMENT
#define ELEMENT 0
#endif
#ifndef DOLL
#define DOLL 0
#endif
// How strong the rarity is on the FIGURE (the "... - Doll" variants only;
// inventory icons and items on the floor never read it). 1.0 is the figure as
// it was on 2026-12-02 ("hoje"); 0.8 is a little calmer ("medio", the
// default: the owner's choice, 2026-12-03, "bota no medio"); 0.55 calmer
// still ("suave"); 0.25 leaves almost only the tinted edge and a rare glint
// ("discreto"). Any number from 0.0 to 1.0 works. game_shaders reads the
// number on the next line for game_paperdolls' pool of light under the feet
// (smaller and fainter with it): keep it a plain number.
#ifndef DOLL_STRENGTH
#define DOLL_STRENGTH 0.8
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
vec3 overlay(vec3 a, vec3 b) {
    return mix(2.0 * a * b, 1.0 - 2.0 * (1.0 - a) * (1.0 - b), step(0.5, a));
}
// opal fire: rose, violet, sea green and back (never the full rainbow)
vec3 opal(float x) { return vec3(0.62, 0.58, 0.88) + vec3(0.38, 0.34, 0.14) * cos(x + vec3(0.0, 2.3, 4.2)); }
void main() {
    vec4 col = texture2D(u_Tex0, v_TexCoord);
    vec2 px = abs(vec2(u_TextureMatrix[0][0], u_TextureMatrix[1][1]));
    // the sprite pixel, and where it is in its block of 32 x 32
    vec2 q = floor(v_TexCoord / px);
    vec2 m = mod(q, 32.0);
    float t = mod(u_Time, 600.0);
    vec3 c = col.rgb;
    float l = lum(c);
    float ink = smoothstep(0.07, 0.28, l);
    float hi = smoothstep(0.42, 0.92, l);
    float metal = 0.35 + 0.65 * smoothstep(0.12, 0.55, l);
    float gr = float(GRADE);
#if DOLL
    // the figure: K the strength above; the moving lights fall faster than the edge (K * K), the outline is lit
    // only near full strength (dark ink tinted with the grade below), and below full strength the lights move at
    // half pace (every period doubled, still dividing 600 s)
    float K = clamp(float(DOLL_STRENGTH), 0.0, 1.0);
    float motion = K * K;
    float lit = 1.0 - smoothstep(0.0, 0.9, 1.0 - K);
    float tt = K < 0.95 ? t * 0.5 : t;
#else
    float K = 1.0; float motion = 1.0; float lit = 1.0; float tt = t;
#endif

    // the outline (edge) and the ring just inside it, lit from the top left
    float r1 = texture2D(u_Tex0, v_TexCoord + vec2(px.x, 0.0)).a;
    float l1 = texture2D(u_Tex0, v_TexCoord - vec2(px.x, 0.0)).a;
    float d1 = texture2D(u_Tex0, v_TexCoord + vec2(0.0, px.y)).a;
    float u1 = texture2D(u_Tex0, v_TexCoord - vec2(0.0, px.y)).a;
    float r2 = texture2D(u_Tex0, v_TexCoord + vec2(2.0 * px.x, 0.0)).a;
    float l2 = texture2D(u_Tex0, v_TexCoord - vec2(2.0 * px.x, 0.0)).a;
    float d2 = texture2D(u_Tex0, v_TexCoord + vec2(0.0, 2.0 * px.y)).a;
    float u2 = texture2D(u_Tex0, v_TexCoord - vec2(0.0, 2.0 * px.y)).a;
    float edge = 1.0 - min(min(r1, l1), min(d1, u1));
    float ring = (1.0 - min(min(r2, l2), min(d2, u2))) * (1.0 - edge);
    ring *= 0.45 + 0.55 * clamp((1.0 - u2) + 0.8 * (1.0 - l2) + 0.55 * (1.0 - r2) + 0.40 * (1.0 - d2), 0.0, 1.0);
    // a blade or a strap three pixels wide is all ring: leave it its own colour
    ring *= 1.0 - 0.85 * max((1.0 - l2) * (1.0 - r2), (1.0 - u2) * (1.0 - d2));
#if DOLL
    // a worn piece is narrow: a full ring would repaint it
    ring *= 0.7 * (1.0 - 0.2 * (1.0 - K));
#endif

    vec3 gem;
    float richness;   // saturation and contrast added to the item's own colours
    float gleam;      // how much its highlights take the grade's light
    float outV;       // how bright the outline is (dark ink up to grade 3, light from 4)
    float rimLight;   // the lit ring inside the outline
    float sheenAmp; float sheenPeriod; float sheenSharp;
    float glintAmp;
    float breath = 1.0;
#if GRADE == 1
    // JADE: a green edge that breathes
    gem = vec3(0.36, 0.90, 0.52);
    richness = 0.10; gleam = 0.20; outV = 0.46; rimLight = 0.72;
    sheenAmp = 0.0; sheenPeriod = 5.0; sheenSharp = 10.0; glintAmp = 0.0;
    breath = 0.65 + 0.35 * wave(tt * TAU / 5.0);
#elif GRADE == 2
    // SAPPHIRE: a blue edge, a thin reflection every 5 s
    gem = vec3(0.32, 0.62, 1.00);
    richness = 0.16; gleam = 0.28; outV = 0.50; rimLight = 0.80;
    sheenAmp = 0.45; sheenPeriod = 5.0; sheenSharp = 12.0; glintAmp = 0.0;
#elif GRADE == 3
    // AMETHYST: a violet edge that breathes, a reflection every 4 s
    gem = vec3(0.74, 0.46, 1.00);
    richness = 0.22; gleam = 0.36; outV = 0.56; rimLight = 0.86;
    sheenAmp = 0.60; sheenPeriod = 4.0; sheenSharp = 10.0; glintAmp = 0.0;
    breath = 0.75 + 0.25 * wave(tt * TAU / 4.0 + 1.5);
#elif GRADE == 4
    // SOLAR GOLD: a lit gold edge, a broad warm shine and glints
    gem = vec3(1.00, 0.76, 0.28);
    richness = 0.24; gleam = 0.40; outV = 0.88; rimLight = 0.85;
    sheenAmp = 0.80; sheenPeriod = 4.0; sheenSharp = 5.0; glintAmp = 1.0;
#else
    // LIVING OPAL: a lit edge of opal fire, a band of light rising, glints
    gem = opal((m.x + m.y) * CELL + l * 2.0 - t * TAU / 8.0);
    richness = 0.30; gleam = 0.45; outV = 0.80; rimLight = 1.0;
    sheenAmp = 0.0; sheenPeriod = 4.0; sheenSharp = 8.0; glintAmp = 1.0;
#endif
#if DOLL
    // on the figure: less added colour, a steadier ring, a darker outline, fewer and softer lights
    richness *= 1.0 - 0.65 * (1.0 - K);
    gleam *= 1.0 - 0.55 * (1.0 - K);
    breath += (1.0 - breath) * (1.0 - motion);
    outV += (0.34 - outV) * (1.0 - lit);
    sheenAmp *= motion;
    glintAmp *= 1.0 - 0.4 * (1.0 - K);
#endif
    vec3 edgeCol = gem;
#if GRADE == 4
    // the edge burns a deeper, sunset gold than the light, so it reads on golden items too
    edgeCol = vec3(1.0, 0.56, 0.14);
    vec3 shine = mix(gem, vec3(1.0), 0.25);
#else
    vec3 shine = mix(gem, vec3(1.0), 0.45);
#endif

    // the element's own colour: the ring's light and the motes
    vec3 element = gem;
#if ELEMENT == 1
    element = vec3(1.0, 0.45, 0.10);
#elif ELEMENT == 2
    element = vec3(0.50, 0.90, 0.20);
#elif ELEMENT == 3
    element = vec3(0.80, 0.55, 1.0);
#elif ELEMENT == 4
    element = vec3(0.40, 0.90, 1.0);
#elif ELEMENT == 5
    element = vec3(1.0, 0.92, 0.50);
#elif ELEMENT == 6
    element = vec3(0.50, 0.18, 0.62);
#elif ELEMENT == 7
    element = vec3(0.86, 0.88, 0.92);
#endif

    // the item's own colours, richer
    vec3 rich = clamp(mix(vec3(l), c, 1.0 + richness), 0.0, 1.0);
    rich = mix(rich, rich * rich * (3.0 - 2.0 * rich), richness);
    c = mix(c, rich, ink);
#if GRADE == 4
    // warm light over the piece, the metal's own hue kept
    c = mix(c, c * vec3(1.08, 1.0, 0.86), 0.30 * (1.0 - 0.4 * (1.0 - K)) * ink);
#elif GRADE == 5
    // opal: a play of colour on the highlights, following the shading
    vec3 fire = opal(l * 6.0 + (m.x - m.y) * CELL + tt * TAU / 10.0);
    c = mix(c, overlay(c, fire), (0.18 + 0.40 * hi) * (1.0 - 0.55 * (1.0 - K)) * ink);
#endif
    // highlights take the grade's light
    c = mix(c, max(c, shine), gleam * hi);

    // the travelling reflection: the metal brightens in its own hue, a thin white streak at its heart
    float sweep = wave((m.x + m.y) * CELL - tt * TAU / sheenPeriod);
    float glow = pow(sweep, sheenSharp) * sheenAmp * metal * ink;
    c = c + (c + 0.12) * glow * 0.9;
    c = mix(c, vec3(1.0, 0.99, 0.94), pow(sweep, sheenSharp * 12.0) * sheenAmp * 0.85 * metal * ink);
#if GRADE == 5
    // the band of opal light rising through the piece
    float rise = wave((m.y + 0.35 * m.x) * CELL + tt * TAU / 3.0);
    vec3 bandCol = opal((m.x - m.y) * CELL * 2.0 + tt * TAU / 6.0);
    c += (1.0 - c) * bandCol * pow(rise, 6.0) * 0.55 * motion * ink;
    c = mix(c, mix(bandCol, vec3(1.0), 0.55), pow(rise, 40.0) * 0.85 * motion * ink);
#endif

    // glints: a few points of light flare and fade, each at its own time
    if (glintAmp > 0.0) {
        vec2 cell = floor(m / 8.0);
        float h = hash(cell);
        vec2 centre = floor(vec2(fract(h * 17.0), fract(h * 31.0)) * 6.0) + 1.0;
        vec2 dd = abs(mod(m, 8.0) - centre);
        // a four-pointed star; its arms grow as it flares
        float pulse = pow(wave(tt * TAU / 4.0 + h * TAU * 5.0), 10.0) * step(0.40 + 0.45 * (1.0 - K), fract(h * 7.0));
        float reach = 1.0 + (3.2 - 1.6 * (1.0 - K)) * pulse;
        float star = (dd.x < 0.5 || dd.y < 0.5) ? clamp(1.0 - (dd.x + dd.y) / reach, 0.0, 1.0) : 0.0;
        star = max(star, (dd.x < 1.5 && dd.y < 1.5) ? 0.25 * pulse : 0.0);
        c = mix(c, vec3(1.0, 0.98, 0.92), star * pulse * glintAmp * ink * (0.5 + 0.5 * metal));
    }

    // the outline takes the gem's colour; the ring inside it the light (the element's, if any)
    c = mix(c, edgeCol * outV + c * 0.25, edge * 0.9 * col.a);
#if ELEMENT == 0
    vec3 ringCol = gem;
#else
    vec3 ringCol = mix(gem, element, 0.9);
#endif
    c = mix(c, clamp(ringCol * (0.72 + 0.40 * l), 0.0, 1.0), ring * rimLight * breath * (0.55 + 0.45 * ink));

    // motes of the element: one in a block of 8 x 8, drifting its own way
#if ELEMENT != 0
    vec2 mc = floor(m / 8.0);
    float mh = hash(mc + 3.7);
    vec2 home = floor(vec2(fract(mh * 13.0), fract(mh * 29.0)) * 8.0);
    float life = fract(tt / 2.0 + mh);         // each mote lives 2 s (4 s on a calmer figure)
    vec2 pos = home;
#if ELEMENT == 1 || ELEMENT == 5
    pos.y = mod(home.y - life * 8.0, 8.0);      // fire and holy rise
#elif ELEMENT == 6
    pos.y = mod(home.y + life * 4.0, 8.0);      // death sinks, slowly
#elif ELEMENT == 2
    pos.x = mod(home.x + floor(life * 3.0), 8.0); // earth creeps
#elif ELEMENT == 3
    pos = floor(vec2(fract(mh * 13.0 + floor(tt * 2.0) * 0.37), fract(mh * 29.0 + floor(tt * 2.0) * 0.61)) * 8.0); // energy jumps
#elif ELEMENT == 7
    pos.x = mod(home.x + life * 8.0, 8.0);      // physical: a spark slides
#endif
    vec2 md = abs(mod(m, 8.0) - floor(pos));
    md = min(md, 8.0 - md); // the block wraps
    // a small cross of light, its core white-hot
    float mote = (md.x + md.y < 0.5) ? 1.0 : ((md.x < 0.5 || md.y < 0.5) && md.x + md.y < 1.5 ? 0.55 : 0.0);
    float fade = sin(life * 3.14159265);
    // fewer on a calmer figure, none of grades 1 and 2 at low strength
    float show = step(0.55 - 0.07 * gr + (0.71 - 0.04 * gr) * (1.0 - motion), fract(mh * 5.0));
    vec3 moteCol = mix(element, vec3(1.0), 0.45 * step(0.9, mote));
    c = mix(c, moteCol, mote * fade * show * (0.60 + 0.08 * gr) * (1.0 - 0.5 * (1.0 - K)) * smoothstep(0.03, 0.12, l));
#endif
    gl_FragColor = vec4(clamp(c, 0.0, 1.0), col.a);
}
