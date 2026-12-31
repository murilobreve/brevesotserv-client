// A rare piece, worn on a paper doll figure or as its picture in the backpack
// (ICON 1), in the same materials (2026-12-22). The piece itself
// changes material: nothing around it, no outline, nothing that moves (the
// owner: "shaders internos mesmo, sem ser contorno... sem ficar mexendo").
//   Communis   its own colours, the shadows of its main material green,
//       faint enough for the item to be known by its own colours.
//   Rarus, Praeclarus   the main material goes to night blue or to black
//       violet, with veins of light in the colour of the THEME (0, of which
//       nothing is known: cyan and pink); the trims keep their own colours
//       (2026-12-31, the owner: one colour alone was ugly).
//   Legendarius   obsidian: the main material is black glass with a breath
//       of the THEME; its light starts in the theme and ends in gold. The
//       trims keep their own colours. (THEME 0: gold alone.)
//   Mythicus   the main material becomes the THEME's: 1 nebula, 2 galaxy,
//       3 phoenix, 4 regalia, 5 diamond, 6 aurora, 7 blood, 8 emerald,
//       9 storm, 0 prism (a perfect roll). The trims take the colours of
//       SECOND (0 gold).
// THEME comes from the item's best bonus and SECOND from its next one of
// another theme (the server's Rarity.itemLook).
//
// game_shaders puts the #defines before this source. On a figure it makes
// each variant the first time it is worn: GRADE 1..5, THEME and SECOND 0..9, and what
// game_paperdolls/equipment_shades.lua says of the layer (measured by
// tools/spriter/paperdoll_shades.py): MAIN0..5 the hue classes that are its
// main material, LOW and HIGH the levels its light runs between, GAIN, and
// SKIN 1 when a face or a hand is drawn in it.
//
// A picture's shader is named by the server and is there from the start, one
// for each grade and theme, its trims in gold (SECOND 0): it cannot know the
// item, so it looks at the picture itself (SIDE x SIDE texture reads) for
// what the table says of a layer. The lower grades have their own strength on it: it is
// seen larger and still.
//
// How strong the grade's colour is (2026-12-29, the owner: each grade its own
// colour, "quao forte essa cor depende da qualidade do item"): u_Strength, 0
// to 1, from how many bonuses the item has and how well they rolled (the
// server's Rarity.itemStrength). Communis has a breath of its
// colour and goes by its cube to all of it; Rarus and Praeclarus start at a
// third and go by its square, their veins with them. So most of what drops is
// light and the one in 50 or 100 is vivid (2026-12-31, the owner: "a media fica
// uma cor leve, mas uns itens muito bons... fica muito colorido"). The last two the same way, from 0.30 of
// their material (a weak Mythicus still has to look like one), and more vivid
// above 0.70. Below 0 (nobody said: the
// Wiki, an older server) they are as before that day.
//
// The drawing stays: every material follows the light and shade of the
// piece, and its ink is kept. Patterns are drawn in sprite pixels and repeat
// every 32: the atlas places sprites at multiples of 32, so they stay put
// while walking and run on from one piece to the next. One texture read.
uniform sampler2D u_Tex0;
uniform float u_Strength;
uniform highp mat3 u_TextureMatrix;
varying vec2 v_TexCoord;
const float CELL = 0.19634954;
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float wave(float x) { return 0.5 + 0.5 * sin(x); }
struct Ramp { vec3 a, b, c, d, e; };
vec3 at(Ramp r, float x) {
    x = clamp(x, 0.0, 1.0) * 4.0;
    vec3 c = mix(r.a, r.b, clamp(x, 0.0, 1.0)); c = mix(c, r.c, clamp(x - 1.0, 0.0, 1.0));
    c = mix(c, r.d, clamp(x - 2.0, 0.0, 1.0)); return mix(c, r.e, clamp(x - 3.0, 0.0, 1.0)) / 255.0;
}
#define VERDE Ramp(vec3(6,38,30),vec3(14,92,62),vec3(40,164,84),vec3(140,226,110),vec3(240,255,200))
#define OURO Ramp(vec3(66,20,6),vec3(152,64,10),vec3(228,138,20),vec3(255,210,72),vec3(255,252,208))
// the ramp of a theme: the details of a Mythicus piece, the low light of a Legendarius one
Ramp tema(int t) {
    if (t == 1) return Ramp(vec3(60,6,60),vec3(168,20,110),vec3(255,84,160),vec3(255,176,170),vec3(255,246,230));
    if (t == 2) return Ramp(vec3(18,14,90),vec3(48,60,190),vec3(110,110,250),vec3(160,200,255),vec3(244,248,255));
    if (t == 3) return Ramp(vec3(80,6,10),vec3(176,24,14),vec3(246,86,20),vec3(255,186,60),vec3(255,250,210));
    if (t == 4) return Ramp(vec3(80,56,20),vec3(176,132,60),vec3(236,204,130),vec3(255,240,200),vec3(255,255,250));
    if (t == 5) return Ramp(vec3(30,64,110),vec3(80,140,190),vec3(150,214,236),vec3(214,246,255),vec3(255,255,255));
    if (t == 6) return Ramp(vec3(6,60,70),vec3(14,140,130),vec3(50,226,180),vec3(160,255,220),vec3(240,255,250));
    if (t == 7) return Ramp(vec3(54,0,14),vec3(140,4,30),vec3(222,24,50),vec3(255,110,110),vec3(255,226,220));
    if (t == 8) return Ramp(vec3(4,48,26),vec3(10,116,56),vec3(40,196,90),vec3(150,240,120),vec3(244,255,206));
    if (t == 9) return Ramp(vec3(40,20,110),vec3(96,60,220),vec3(160,120,255),vec3(220,200,255),vec3(255,255,255));
    return OURO;
}
// the light in the veins of a Rarus or Praeclarus piece
vec3 veia(int t) {
    if (t == 1) return vec3(1.0,0.36,0.64);
    if (t == 2) return vec3(0.60,0.80,1.0);
    if (t == 3) return vec3(1.0,0.48,0.12);
    if (t == 4) return vec3(1.0,0.80,0.34);
    if (t == 5) return vec3(0.82,0.97,1.0);
    if (t == 6) return vec3(0.24,0.95,0.72);
    if (t == 7) return vec3(0.96,0.14,0.22);
    if (t == 8) return vec3(0.30,0.88,0.36);
    return vec3(0.74,0.50,1.0);
}
vec3 hsv(vec3 c) {
    float mx = max(c.r, max(c.g, c.b)), d = mx - min(c.r, min(c.g, c.b)), h = 0.0;
    if (d > 0.001) { if (mx == c.r) h = mod((c.g - c.b) / d, 6.0); else if (mx == c.g) h = (c.b - c.r) / d + 2.0; else h = (c.r - c.g) / d + 4.0; }
    return vec3(h * 60.0, d / max(mx, 0.001), mx);
}
int cls(vec3 q) {
    if (q.y < 0.30 || (q.y < 0.52 && (q.x < 50.0 || q.x > 345.0) && !(q.x > 38.0 && q.z > 0.85))) return 0;
    if (q.x < 18.0 || q.x >= 340.0) return 1; if (q.x < 68.0) return 2; if (q.x < 165.0) return 3; if (q.x < 250.0) return 4; return 5;
}
#ifndef ICON
#define ICON 0
#endif
#define SIDE 7
void main() {
    vec4 col = texture2D(u_Tex0, v_TexCoord); vec3 c = col.rgb; float l = lum(c); vec3 q = hsv(c); int z = cls(q);
    float ink = smoothstep(0.045, 0.13, l);
    vec2 px = abs(vec2(u_TextureMatrix[0][0], u_TextureMatrix[1][1])), at0 = floor(v_TexCoord / px), m = mod(at0, 32.0);
#if ICON
    vec2 m0 = at0 - m; bool skin = false;
    // an icon looks at itself: the hue class of this pixel is the main material when enough of SIDE x SIDE pixels of
    // the picture share it, and those say how light it is
    float all = 0.0, same = 0.0, sum = 0.0, high = 0.0, peak = 0.0;
    for (int y = 0; y < SIDE; y++) for (int x = 0; x < SIDE; x++) {
        vec4 p = texture2D(u_Tex0, (m0 + floor((vec2(float(x), float(y)) + 0.5) * (32.0 / float(SIDE))) + 0.5) * px); float v = lum(p.rgb);
        float on = step(0.5, p.a) * step(0.1, v), mine = cls(hsv(p.rgb)) == z ? on : 0.0;
        all += on; same += mine; sum += mine * v; high = max(high, mine * v); peak = max(peak, on * v);
    }
    bool body = same >= 0.22 * all || q.y < 0.50 || (q.y < 0.60 && q.z < 0.60);
    float low = 0.90 * sum / max(same, 1.0), bright = max(high * 1.02, low + 0.15), gain = clamp(0.85 / max(peak, 0.2), 1.0, 1.6);
#else
    bool body = (z == 0 && MAIN0 == 1) || (z == 1 && MAIN1 == 1) || (z == 2 && MAIN2 == 1) || (z == 3 && MAIN3 == 1) || (z == 4 && MAIN4 == 1) || (z == 5 && MAIN5 == 1);
    bool skin = SKIN == 1 && q.x > 14.0 && q.x < 40.0 && q.y > 0.20 && q.y < 0.60 && q.z > 0.62;
    float low = LOW, bright = HIGH, gain = GAIN;
#endif
    float x = pow(clamp(l * gain, 0.0, 1.0), 0.72), k = clamp((l - low) / (bright - low), 0.0, 1.0), top = smoothstep(0.86, 1.02, k);
    float u = (m.x + m.y) * CELL, w = (m.x - m.y) * CELL;
    vec3 glass = vec3(0.050, 0.046, 0.075) * (0.6 + 1.6 * smoothstep(0.05, low, l)), own = min(c * 1.10 + 0.01, 1.0), o;
#if GRADE < 4
#if GRADE == 1
    // green, the shadows of its main material
    float cover = (0.08 + 0.87 * u_Strength * u_Strength * u_Strength) * (1.0 - 0.45 * smoothstep(0.35, 1.0, k));
    float a = ICON == 1 ? 0.45 * (1.0 - smoothstep(0.0, 0.55, k)) : 0.32 * (1.0 - smoothstep(0.0, 0.45, k)); vec3 g = at(VERDE, 0.12 + 1.15 * l);
    o = mix(own, g, u_Strength < 0.0 ? a * (body ? 1.0 : 0.35) : cover * (body ? 1.0 : 0.50));
#else
    // the stone of the grade, night blue or black violet, and in it veins of light in the colour of THEME. With the
    // item's quality the veins spread and the stone takes the piece over; the weakest already shows both, faint
#if GRADE == 2
    vec3 deep = vec3(0.03,0.07,0.24), dim = vec3(0.08,0.26,0.78), lit = vec3(0.36,0.70,1.0), vein = vec3(0.30,0.92,1.0), shine = vec3(0.92,1.0,1.0);
#else
    vec3 deep = vec3(0.12,0.03,0.24), dim = vec3(0.38,0.12,0.72), lit = vec3(0.74,0.46,1.0), vein = vec3(1.0,0.44,0.92), shine = vec3(1.0,0.94,1.0);
#endif
#if THEME > 0
    vein = veia(THEME);
#endif
    // worn it is seen small, among other pieces: lighter, its veins wider
    float worn = ICON == 1 ? 0.0 : 1.0, P = u_Strength < 0.0 ? 0.85 : u_Strength, full = smoothstep(0.80, 1.0, P);
    float v = 1.0 - smoothstep(0.0, mix(0.16, 0.36, P) + 0.18 * worn, abs(sin(u * 1.5 + 1.6 * sin(w * 1.5) + 0.6 * sin(u * 3.0))));
    vec3 g = mix(deep * (0.55 + 0.45 * worn + 1.5 * smoothstep(0.05, 0.35, l)), mix(dim, lit, k), smoothstep(0.12 - 0.12 * worn, 0.75 - 0.20 * worn, k));
    g = mix(g, shine, max(top, 0.55 * worn * smoothstep(0.62, 0.95, k)));
    o = mix(own, g, (0.36 + 0.62 * P * P) * (body ? 1.0 : 0.12));
    if (body) o = mix(o, vein * (0.62 + 0.10 * worn + 0.55 * k + 0.15 * full), v * (0.45 + 0.55 * smoothstep(0.10, 0.75, P)) * (0.78 + 0.12 * worn) * smoothstep(0.06, 0.25, l) * (1.0 - 0.3 * top));
#endif
#elif GRADE == 4
    // black glass tinted with the theme; the light starts in the theme and always ends in gold
    float s = 0.20 + 0.42 * k + 0.26 * smoothstep(0.90, 1.0, k); Ramp te = tema(THEME);
    vec3 li = mix(at(te, s + 0.16), at(OURO, s), smoothstep(0.32, 0.68, k));
    o = body ? mix(glass * 0.7 + te.b / 255.0 * 0.15 * (0.35 + smoothstep(0.05, low, l)), li, smoothstep(0.04, 0.55, k)) : own;
#else
    vec3 det = at(tema(SECOND), 0.14 + 0.74 * x); float star = step(0.945, hash(m + 7.0)) * step(0.06, l) * 0.9; float dk = 0.55 + 1.5 * smoothstep(0.05, 0.35, l);
    float neb = wave(u + 1.7 * sin(w) + 0.8 * sin(2.0 * u));
#if THEME == 1
    // nebula
    vec3 sp = mix(vec3(0.07,0.05,0.24), vec3(0.42,0.05,0.38), neb) * dk, li = mix(vec3(1.0,0.30,0.62), vec3(1.0,0.62,0.50), wave(u + 1.0));
    li = mix(li, vec3(0.62,0.42,1.0), 0.65 * smoothstep(0.55, 1.0, wave(w * 2.0 - u))); li = mix(li, vec3(1.0,0.95,0.92), top);
    o = mix(sp, li, smoothstep(0.22, 0.80, k)); o = mix(o, vec3(1.0,0.97,0.90), star);
#elif THEME == 2
    // galaxy
    vec3 sp = mix(vec3(0.05,0.05,0.20), vec3(0.30,0.07,0.46), neb); sp = mix(sp, vec3(0.05,0.30,0.52), smoothstep(0.62, 1.0, wave(w * 2.0 - u))) * dk;
    vec3 li = mix(mix(vec3(0.72,0.36,0.98), vec3(0.40,0.78,1.0), wave(u)), vec3(1.0,0.95,1.0), top);
    o = mix(sp, li, smoothstep(0.30, 0.85, k)); o = mix(o, vec3(1.0,0.97,0.90), star);
#elif THEME == 3
    // phoenix
    float fl = 0.10 * sin(u * 2.0 + 1.3 * sin(w * 2.0)); Ramp fe = Ramp(vec3(26,4,14),vec3(120,6,30),vec3(236,44,20),vec3(255,176,40),vec3(255,250,214));
    o = at(fe, 0.06 + 0.86 * (0.42 * l / max(bright, 0.2) + 0.58 * k) + fl);
#elif THEME == 4
    // regalia: black glass, its light in pearl and rose
    vec3 li = mix(vec3(1.0,0.38,0.66), vec3(1.0,0.90,0.96), 0.35 + 0.65 * k); o = mix(glass + vec3(0.05,0.0,0.04), li, smoothstep(0.10, 0.70, k));
#elif THEME == 5
    // diamond
    vec2 f = floor(vec2(m.x + m.y, m.x - m.y + 32.0) / 4.0); float q1 = hash(mod(f, 8.0));
    vec3 pr = vec3(0.80,0.82,0.92) + vec3(0.20,0.17,0.10) * cos(q1 * 6.283 + vec3(0.0,2.1,4.2)); float br = 0.28 + 0.82 * x + (q1 - 0.5) * 0.22;
    o = mix(pr * br, vec3(1.0), smoothstep(0.90, 1.12, br)); o = mix(vec3(0.16,0.12,0.34), o, smoothstep(0.05, 0.32, l));
#elif THEME == 6
    // aurora
    float h = wave(u + 0.9 * sin(w)); vec3 li = h < 0.5 ? mix(vec3(0.10,0.96,0.70), vec3(0.30,0.60,1.0), h * 2.0) : mix(vec3(0.30,0.60,1.0), vec3(0.90,0.36,0.95), h * 2.0 - 1.0);
    o = mix(vec3(0.02,0.09,0.12) * dk + li * 0.12, li * (0.50 + 0.65 * k), smoothstep(0.02, 0.55, k)); o = mix(o, vec3(0.94,1.0,1.0), top * 0.75);
#elif THEME == 7
    // blood: black ruby, veins of red light
    float v = 1.0 - smoothstep(0.0, 0.30, abs(sin(u * 1.5 + 1.6 * sin(w * 1.5) + 0.6 * sin(u * 3.0)))); vec3 li = mix(vec3(0.62,0.02,0.10), vec3(1.0,0.16,0.20), k);
    o = mix(vec3(0.09,0.01,0.04) * dk, li, smoothstep(0.18, 0.75, k)); o = mix(o, vec3(1.0,0.22,0.18) * (0.55 + 0.6 * k), v * 0.75 * smoothstep(0.06, 0.25, l)); o = mix(o, vec3(1.0,0.86,0.82), top);
#elif THEME == 8
    // emerald: deep green crystal, lighter facets, gold-green light
    vec2 f = floor(vec2(m.x + m.y, m.x - m.y + 32.0) / 4.0); float q1 = hash(mod(f, 8.0) + 3.0);
    o = at(Ramp(vec3(2,26,22),vec3(4,82,52),vec3(16,168,88),vec3(120,240,130),vec3(246,255,210)), 0.08 + 0.80 * (0.45 * l / max(bright, 0.2) + 0.55 * k) + (q1 - 0.5) * 0.22); o = mix(o, vec3(1.0,1.0,0.86), top * 0.7);
#elif THEME == 9
    // storm: indigo night, a zigzag of white lightning every 16 pixels
    float zig = abs(mod(m.y, 8.0) - 4.0) - 2.0, bolt = abs(mod(m.x + m.y * 0.5 + zig * 1.5, 16.0) - 8.0); float v = bolt < 0.75 ? 1.0 : bolt < 1.75 ? 0.45 : 0.0;
    vec3 li = mix(vec3(0.26,0.16,0.80), vec3(0.62,0.50,1.0), k); o = mix(vec3(0.07,0.05,0.22) * dk, li, smoothstep(0.15, 0.80, k));
    o = mix(o, mix(vec3(0.45,0.90,1.0), vec3(1.0,1.0,0.90), step(0.7, v)), v * 0.95 * smoothstep(0.05, 0.18, l)); o = mix(o, vec3(1.0), top * 0.8);
#else
    // prism: a perfect roll, every colour in the light
    vec3 li = vec3(0.66,0.62,0.70) + vec3(0.42,0.40,0.36) * cos(u * 2.0 + w + k * 4.0 + vec3(0.0,2.1,4.2)); o = mix(glass, li * (0.55 + 0.65 * k), smoothstep(0.0, 0.40, k)); o = mix(o, vec3(1.0), max(top * 0.8, star));
#endif
    if (!body) o = mix(o, det, 0.92);
#endif
#if GRADE > 3
    float P = u_Strength < 0.0 ? 0.70 : u_Strength;
    float more = smoothstep(0.70, 1.0, P); o = mix(own, o, u_Strength < 0.0 ? 1.0 : 0.30 + 0.70 * P * P * P); o = mix(vec3(lum(o)), o, 1.0 + 0.55 * more) * (1.0 + 0.16 * more);
#endif
    if (skin) o = c;
    gl_FragColor = vec4(clamp(mix(c, o, ink), 0.0, 1.0), col.a);
}
