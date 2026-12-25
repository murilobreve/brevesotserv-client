// The hub of the hunts as a universe (rift.lua, universe.lua): a black hole, the
// floor of glass round it and the wormholes that leave its rim, each to a piece
// of the world that hangs far out in space. The map has only what is solid, the
// ground of the pieces and who walks there, over one flat colour; wherever that
// shows, all this is drawn, in the screen's own pixels and not the map's (32 to a
// tile). Nothing blinks or shakes (the owner, 2026-12-24 and 25: "bem suave",
// "tem que ser limpo e nao tem que pesar a vista"): the stars and the light in
// the tubes go slowly, and the great hole is the one of rift.frag, as he approved it.
// rift.lua writes in front: DIM, the tiles of the frame, AFTER, those it has once
// one is out of here, HOLE, the tile of the hole's middle (all vec2), SIDE, the
// map's pixels to a tile, and CRISP where the map is drawn smooth; universe.lua:
// ORBIT, the oval the pieces hang on, WATER, the fountain's middle and half its
// size, TEMPLE, where the temple's hole is, and the lists GATES, WAYS and PIECES,
// a call to each (one that a `#define` makes of it).
// All in tiles from the hole's middle.
uniform sampler2D u_Tex0;
uniform sampler2D u_Tex1; // the temple, 8 x 8 tiles (images/temple.png)
uniform float u_Time;
uniform vec2 u_MapCenterCoord; // the player, in the frame
uniform vec2 u_MapGlobalCoord;
varying vec2 v_TexCoord;

const float PI = 3.14159265;
const float THIN = 0.020; // a pixel of the screen, in tiles
const vec4 OVAL = vec4(8.9, 5.25, 1.5, 2.7); // the glass: half its width and height, its middle's y, how full its corners are

vec2 frame; // how many tiles there are in the picture
vec2 hole; // the hole's middle in it, in tiles
vec2 player; // where he is

// the frame's place on the map, `now` the tiles the engine says it has
void place(vec2 now)
{
    // (tile x, y of the map is drawn at x - 1 - the frame's first one)
    frame = now;
    vec2 first = vec2(u_MapGlobalCoord.x, -u_MapGlobalCoord.y) * now.y + floor(now * 0.5) - floor(DIM * 0.5);
    hole = HOLE - 0.5 - first;
    player = vec2(u_MapCenterCoord.x, 1.0 - u_MapCenterCoord.y) * now - hole;
}
bool away() { return abs(player.x) > 92.0 || abs(player.y) > 64.0; }

vec3 pick(vec2 at)
{
    at = clamp(at, 0.002, 0.998);
    return texture2D(u_Tex0, vec2(at.x, 1.0 - at.y)).rgb;
}

// the ground at p, sharper than the engine draws it: Catmull-Rom (as in rift.frag)
vec3 sharp(vec2 p)
{
#ifdef CRISP
    vec2 all_ = frame * SIDE, at = (p + hole) * SIDE;
    vec2 mid = floor(at - 0.5) + 0.5, f = at - mid;
    vec2 w0 = f * (-0.5 + f * (1.0 - 0.5 * f)), w1 = 1.0 + f * f * (-2.5 + 1.5 * f);
    vec2 w2 = f * (0.5 + f * (2.0 - 1.5 * f)), w3 = f * f * (-0.5 + 0.5 * f), w12 = w1 + w2;
    vec2 a = (mid - 1.0) / all_, b = (mid + w2 / w12) / all_, c = (mid + 2.0) / all_;
    vec4 sum = vec4(pick(vec2(b.x, a.y)), 1.0) * w12.x * w0.y + vec4(pick(vec2(a.x, b.y)), 1.0) * w0.x * w12.y
             + vec4(pick(b), 1.0) * w12.x * w12.y + vec4(pick(vec2(c.x, b.y)), 1.0) * w3.x * w12.y + vec4(pick(vec2(b.x, c.y)), 1.0) * w12.x * w3.y;
    return clamp(sum.rgb / sum.a, 0.0, 1.0);
#else
    return pick((p + hole) / frame);
#endif
}

float hash(vec2 p)
{
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}

float noise(vec2 p)
{
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}
float line(float d, float wide) { return 1.0 - smoothstep(wide, wide + THIN, abs(d)); }

// the blue of the sea: the engine lays it under all of this floor, and it shows
// wherever a picture is still to come
bool sea(vec3 c)
{
    vec3 a = abs(c * 255.0 - vec3(39.0, 76.0, 165.0));
    return max(a.r, max(a.g, a.b)) < 0.6;
}

// Has the map nothing at this pixel (in tiles of the frame)? There it has its flat
// colour, or the sea's (on the first visit to a piece all its ground was blue for a
// moment). The water of the fountain has pixels of the same blue, but never the
// one that is asked for here.
float key(vec3 c, vec2 pixel)
{
    vec3 a = abs(c * 255.0 - vec3(12.0, 8.0, 26.0));
    vec2 dry = abs(pixel - hole - WATER.xy) - WATER.zw;
    bool none = sea(c);
    if (none && max(dry.x, dry.y) < 0.0)
        none = sea(pick((floor(pixel) + vec2(3.5, 23.5) / 32.0) / frame));
    return none ? 1.0 : step(max(a.r, max(a.g, a.b)), 1.6);
}

// Is there no picture at all? On the way in and out the view gets another size (it
// is as wide as it goes only here), and until the map is drawn again the engine
// shows a black one.
bool blank(vec3 c)
{
    if (c.r + c.g + c.b > 0.004) return false;
    c = pick(vec2(0.50)) + pick(vec2(0.49, 0.52)) + pick(vec2(0.52, 0.49)) + pick(vec2(0.47)) + pick(vec2(0.53));
    return c.r + c.g + c.b < 0.004;
}

float stars(vec2 p, float size, float seed)
{
    vec2 cell = floor(p / size), at = fract(p / size) - 0.5;
    float h = hash(cell + seed), big = 0.010 + 0.026 * h * h;
    at -= 0.7 * (vec2(hash(cell + seed + 4.1), hash(cell - seed)) - 0.5);
    float d = length(at) * size;
    return step(0.42, hash(cell - 7.0 + seed)) * (1.0 - smoothstep(big, big + THIN * 1.6, d)) * (0.40 + 0.35 * sin(u_Time * (0.5 + h) + h * 40.0) * 0.5 + 0.3);
}

vec3 space(vec2 p, vec2 me)
{
    // three depths: the further, the less it moves with who walks
    vec2 far = p - me * 0.82, mid = p - me * 0.60;
    float cloud = noise(far * 0.10 + 3.0) * 0.55 + noise(far * 0.23 + 9.0) * 0.30 + noise(far * 0.55) * 0.15;
    cloud = smoothstep(0.35, 0.85, cloud);
    vec3 c = vec3(0.011, 0.010, 0.026) + vec3(0.070, 0.060, 0.200) * cloud * sqrt(cloud) * 0.8;
    return c + vec3(0.86, 0.90, 1.0) * (stars(far, 1.3, 3.0) * 0.42 + stars(mid, 2.9, 17.0) * 0.80);
}

// the rim of the glass floor at that angle, and how it changes with it: an oval with full corners round 0, OVAL.z
vec2 rim(float a)
{
    vec2 u = vec2(-sin(a), cos(a)), v = vec2(-u.y, u.x), n;
    float r = 9.0;
    for (int i = 0; i < 4; i++) {
        vec2 q = (u * r - vec2(0.0, OVAL.z)) / OVAL.xy, m = max(abs(q), 0.0001);
        vec2 w = pow(m, vec2(OVAL.w - 1.0));
        n = w * sign(q) / OVAL.xy;
        r -= (dot(w, m) - 1.0) / (OVAL.w * dot(n, u));
    }
    return vec2(r, -r * dot(n, v) / dot(n, u));
}
float orbit(float a) { return ORBIT.x * ORBIT.y / length(vec2(ORBIT.y * sin(a), ORBIT.x * cos(a))); }
float bend(float t) { return 1.0 - (1.0 - t) * (1.0 - t); }
vec2 onWay(vec3 from, float t)
{
    float a = from.x + from.y * bend(t);
    return vec2(-sin(a), cos(a)) * mix(from.z, orbit(a), t);
}
float angle(vec2 p) { return atan(0.0007 - p.x, p.y); }

// half as wide as the way is at t (0 its gate, 1 its piece)
float wide(float t) { float a = max(1.0 - t / 0.42, 0.0), b = max((t - 0.62) / 0.38, 0.0); return 0.58 + 0.44 * a * a + 0.90 * b * b; }
// how many of its own widths from the gate
float along(float t, float length_)
{
    float a = max(1.0 - t / 0.42, 0.0), b = max((t - 0.62) / 0.38, 0.0);
    return length_ * (1.72 * t - 0.74 * 0.14 * (1.0 - a * a * a) - 1.05 * 0.1267 * b * b * b);
}

struct Way { vec3 from; float len, off; vec3 tint; }; // the angle it starts at, how far it turns, where it starts
Way way;
vec3 glow;
void W(vec3 from, float len, vec3 tint, vec4 at)
{
    float off = at.x - from.x - from.y * at.y;
    off = abs(mod(off + PI, 2.0 * PI) - PI);
    glow += tint * exp(-max(off * at.z - at.w, 0.0) * 2.6);
    if (off < way.off) way = Way(from, len, off, tint);
}

vec3 ways(vec2 p, vec3 c)
{
    float r = length(p), a = angle(p), r0 = mix(6.2, 8.8, abs(sin(a))), t = (r - r0) / (orbit(a) - r0);
    if (t < -0.10 || t > 1.04) return c;
    way = Way(vec3(0.0), 0.0, 9.0, vec3(0.0)); glow = vec3(0.0);
    float at = clamp(t, 0.0, 1.0);
    vec4 look = vec4(a, bend(at), r * 0.94, wide(at));
#define W(a, b, c, d, x, y, z) W(vec3(a, b, c), d, vec3(x, y, z), look);
    WAYS
#undef W
    // the nearest place of its middle
    vec2 m, d, e;
    for (int i = 0; i < 3; i++) {
        m = onWay(way.from, at);
        d = (onWay(way.from, at + 0.004) - m) / 0.004;
        e = p - m;
        at = clamp(at + dot(e, d) / dot(d, d), 0.0, 1.0);
    }
    m = onWay(way.from, at); e = p - m;
    float speed = length(d); d /= speed;
    float side = e.x * d.y - e.y * d.x, over = dot(e, d), R = wide(at), s = side / R;
    float edge = abs(side) - R;
    c += glow * 0.15 * smoothstep(-0.06, 0.03, t) * (1.0 - smoothstep(0.90, 1.0, t));
    vec3 tint = way.tint, bright = mix(tint, vec3(1.0), 0.45);
    float w = along(at, way.len) + over / R, last = along(1.0, way.len);
    // it begins under its gate
    float begun = smoothstep(-0.3, 0.6, over + at * speed) * (1.0 - smoothstep(0.92, 1.0, at)); // and is lost at its end (under its piece)
    float run = fract(w / last * 1.5 + way.from.x * 1.7 - u_Time * 0.10);
    run = 0.5 * run * run * run * run * (1.0 - smoothstep(0.80, 1.0, run));
    if (edge < 0.0) {
        float z = sqrt(max(0.0, 1.0 - s * s)), slope = sqrt(1.0 + 0.09 * s * s / max(1.0 - s * s, 0.02)), q = abs(s);
        float turn_ = degrees(asin(clamp(s, -1.0, 1.0)));
        float seam = (mod(turn_ + 15.0, 30.0) - 15.0) * 0.01745 * R * max(z, 0.10);
        const float RIB = 0.55;
        float u = w - 0.30 * z, v = w + 0.30 * z;
        float ring = (mod(u + RIB * 0.5, RIB) - RIB * 0.5) * R / slope, back = (mod(v + RIB * 0.5, RIB) - RIB * 0.5) * R / slope;
        float every = step(abs(mod(u + RIB * 2.0, RIB * 4.0) - RIB * 2.0), RIB * 0.5);
        float lit = 0.24 + 0.55 * q + 1.25 * run, near = clamp(R / 1.3, 0.35, 1.0);
        vec3 glass = c * 0.55 + tint * (0.030 + 0.085 * s * s + 0.26 * s * s * s * s + run * (0.05 + 0.20 * s * s));
        glass += tint * (line(seam, 0.004) * 0.50 + exp(-abs(seam) * 13.0) * 0.12) * lit * near;
        glass += tint * (line(ring, 0.004 + 0.010 * every) * (0.55 + 0.40 * every) + exp(-abs(ring) * 9.0) * 0.14) * lit * near;
        glass += tint * line(back, 0.003) * 0.12 * q * near;
        float up = (s + 0.72) / 0.07, low = (s - 0.86) / 0.05;
        glass += vec3(0.80, 0.86, 1.0) * (exp(-up * up) * 0.10 + exp(-low * low) * 0.05);
        c = mix(c, glass, begun);
    }
    c = mix(c, bright * (0.80 + 0.5 * run), line(edge, 0.012) * begun);
    return c;
}

// where the first three of the level (left) and of the tasks (right) stand: a
// ring of light, golden, silver or bronze, under the feet of each
vec3 champions(vec2 p, vec3 c)
{
    // (the game draws who stands on a tile a little up and to the left of it)
    vec2 q = vec2(abs(p.x + 0.16) - 4.0, p.y + 0.06);
    float first = length(q - vec2(0.0, -1.0)), second = length(q - vec2(1.0, 1.0)), third = length(q - vec2(0.0, 3.0));
    float d = min(first, min(second, third));
    if (d > 1.3) return c;
    vec3 tint = d == first ? vec3(1.0, 0.80, 0.36) : d == second ? vec3(0.80, 0.86, 1.0) : vec3(0.95, 0.55, 0.32);
    c += tint * (0.15 * exp(-max(d - 0.50, 0.0) * 5.0) + 0.10 * smoothstep(0.0, 0.50, d) * step(d, 0.50));
    c = mix(c, mix(tint, vec3(1.0), 0.25), line(d - 0.50, 0.012));
    return mix(c, tint, line(d - 0.58, 0.003) * 0.40);
}

// the glass floor: rings that are the hole's near it and the rim's far from it, ribs drawn into it
vec3 floor_(vec2 p, vec3 c, vec3 deep)
{
    float r = length(p), a = angle(p);
    vec2 on = rim(a);
    float R = on.x, dR = on.y;
    const float r0 = 1.35;
    float s = (r - r0) / (R - r0);
    float g = length(vec2(1.0, -s * dR / r)) / (R - r0);      // how fast s goes, by the tile
    float edge = (s - 1.0) / g;
    vec3 tint = mix(vec3(0.42, 0.40, 1.0), vec3(0.62, 0.42, 1.0), 0.5 + 0.5 * p.x / 9.0);
    // its light round it
    c += tint * exp(-max(edge, 0.0) * 2.3) * 0.16 * step(0.0, edge);
    if (edge < 0.0) {
        float t = clamp(1.0 - s, 0.0, 1.0);
        float ribs = 28.0, twist = a + 0.70 * t * t * t;
        float rib = (fract(twist / (2.0 * PI) * ribs) - 0.5) * 2.0 * PI / ribs * r;
        float n = 7.0, ring = (fract(pow(max(s, 0.0), 0.80) * n + 0.5) - 0.5) / n / g / 0.9;
        vec3 glass = deep * 0.42 + vec3(0.040, 0.038, 0.082) + tint * 0.020;
        glass += vec3(0.80, 0.86, 1.0) * 0.022 * smoothstep(0.55, 1.0, sin(p.x * 0.42 + p.y * 0.66 + 0.8 - u_Time * 0.12));
        float out_ = smoothstep(0.1, 1.0, s);
        glass += tint * (line(ring, 0.004) * 0.30 + exp(-abs(ring) * 11.0) * 0.055) * (0.62 + 0.38 * out_);
        glass += tint * (line(rib, 0.004) * 0.26 + exp(-abs(rib) * 11.0) * 0.050) * (0.58 + 0.42 * out_);
        float fall = smoothstep(2.0, 4.6, r);
        vec3 dark = vec3(6.0, 4.0, 11.0) / 255.0;
        glass = mix(dark, glass, fall) + vec3(20.0, 8.0, 44.0) / 255.0 * (1.0 - fall) * fall * 2.2;
        c = glass;
    }
    vec3 bright = mix(tint, vec3(1.0), 0.45);
    c = mix(c, bright, line(edge, 0.016) * 0.9);
    c = mix(c, bright, line(edge + 0.22, 0.005) * 0.34);
    c += tint * exp(-abs(edge) * 6.5) * 0.18 * step(edge, 0.0);
    return c;
}

// the mouth of a wormhole, seen from above: r tiles from its middle
vec3 mouth(vec2 d, float R, vec3 tint, vec3 c)
{
    float r = length(d), a = atan(d.y, d.x), edge = r - R;
    vec3 bright = mix(tint, vec3(1.0), 0.36);
    c += tint * exp(-max(edge, 0.0) * 5.0) * 0.24 * step(0.0, edge);
    if (edge < 0.0) {
        float x = r / R; // 1 at the lip
        float deep = -log(max(x, 0.02)) * 2.6; // the rings of the funnel, further down closer
        float ring = abs(fract(deep + u_Time * 0.10) - 0.5) - 0.5;
        float rib = abs(fract((a + 0.55 * deep) / (2.0 * PI) * 18.0) - 0.5) - 0.5;
        float gone = smoothstep(0.42, 1.0, x);
        vec3 in_ = vec3(0.008, 0.006, 0.018) + tint * (0.02 + 0.20 * gone * gone * gone);
        in_ += tint * (line(ring * r / 2.6, 0.005) * 0.55 + line(rib * r * 0.349, 0.004) * 0.38) * gone;
        c = in_;
    }
    c = mix(c, bright, line(edge, 0.018));
    c = mix(c, bright, line(edge - 0.085, 0.003) * 0.34);
    c += tint * exp(-abs(edge) * 9.0) * 0.16;
    return c;
}

vec2 best; vec3 bestTint;
void G(vec2 p, vec2 g, vec3 tint) { if (dot(p - g, p - g) < dot(p - best, p - best)) { best = g; bestTint = tint; } }

vec3 theHole(vec2 p, vec3 c)
{
    float r = length(p);
    if (r > 2.7) return c;
    vec2 out_ = p / max(r, 0.001);
    float around = atan(p.y, p.x), spin = u_Time * 0.9;
    float lean = 0.5 + 0.5 * cos(around - spin), arm = 0.5 + 0.5 * cos(2.0 * (around + 1.7 * log(max(r, 0.5)) - spin));
    float halo = pow(clamp((2.65 - r) / 1.35, 0.0, 1.0), 2.1) * (0.55 + 0.45 * arm) * (0.7 + 0.3 * lean);
    vec3 own_ = c + vec3(0.47, 0.243, 0.804) * halo;
    float ring = (1.0 - smoothstep(0.028, 0.050, abs(r - 1.352))) * (0.74 + 0.26 * lean);
    float faint = (1.0 - smoothstep(0.008, 0.028, abs(r - 1.490))) * 0.42 * (0.72 + 0.28 * lean);
    own_ = mix(own_, vec3(0.965, 0.91, 1.0), max(ring, faint));
    own_ = mix(vec3(0.006, 0.004, 0.012), own_, smoothstep(1.300, 1.322, r));
    if (r < 1.0) {
        vec2 there = p * (2.75 + 0.95 * r * r) * (1.0 + 0.015 * sin(u_Time * 0.55)) - clamp(player, -9.0, 9.0) * 0.05;
        there += out_ * 0.05 * sin(r * 11.0 - u_Time * 1.7);
        own_ = mix(own_, texture2D(u_Tex1, there / 8.0 + 0.5).rgb * 0.94, 1.0 - smoothstep(0.52, 1.0, r));
    }
    return own_;
}

// the well in a piece: the end of its wormhole seen from above, and deep in it the hole it comes from
vec3 well(vec2 d, vec3 tint)
{
    const float R = 1.03;
    float r = length(d), a = atan(d.y, d.x), x = r / R;
    vec3 bright = mix(tint, vec3(1.0), 0.36), c = vec3(0.010, 0.008, 0.022);
    float deep = -log(max(x, 0.02)) * 2.2, up = smoothstep(0.16, 1.0, x);
    float ring = abs(fract(deep + u_Time * 0.12) - 0.5) - 0.5, rib = abs(fract((a + 0.50 * deep) / (2.0 * PI) * 16.0) - 0.5) - 0.5;
    c += tint * (0.05 + 0.26 * up * up * up);
    c += tint * (line(ring * r / 2.2, 0.004) * 0.72 + line(rib * r * 0.3927, 0.003) * 0.50) * (0.25 + 0.75 * up);
    float far = clamp((0.62 - r) / 0.36, 0.0, 1.0);
    c = mix(c, vec3(0.010, 0.006, 0.020) + vec3(0.47, 0.243, 0.804) * far * far * 0.9, smoothstep(0.62, 0.40, r));
    c = mix(c, vec3(0.965, 0.91, 1.0), line(r - 0.262, 0.010));
    c = mix(vec3(0.006, 0.004, 0.012), c, smoothstep(0.236, 0.256, r));
    c = mix(c, bright, line(r - R, 0.020));
    return mix(c, vec3(0.010, 0.008, 0.022), smoothstep(R + 0.03, R + 0.06, r)) + tint * exp(-abs(r - R) * 8.0) * 0.16;
}

vec3 universe(vec2 p)
{
    vec3 deep = space(p, player), c = deep;
    c = ways(p, c);
    if (dot(p, p) < 200.0) {
        c = floor_(p, c, deep);
        best = vec2(99.0); bestTint = vec3(0.0);
#define G(x, y, r, g, b) G(p, vec2(x, y), vec3(r, g, b));
        GATES
#undef G
        if (dot(p - best, p - best) < 6.0) c = mouth(p - best, 0.93, bestTint, c);
        c = theHole(p, champions(p, c));
    } else {
        vec2 d = p - best, out_ = max(abs(d + vec2(0.0, 0.5)) - vec2(5.6, 2.8), 0.0);
        c += bestTint * 0.085 * exp(-max(length(out_) - 2.6, 0.0) * 0.55);
        d.y -= 2.0;
        if (dot(d, d) < 1.9) c = well(d, bestTint);
    }
    return c;
}

// the piece whose ground this may be
void nearest(vec2 p)
{
    best = vec2(99.0); bestTint = vec3(0.0);
#define P(x, y, r, g, b) G(p, vec2(x, y), vec3(r, g, b));
    PIECES
#undef P
}

void main()
{
    // For a picture or two after a teleport the map is still the one he comes
    // from: another place, which stays as it was, or this one, laid already in as
    // many tiles as the next has.
    place(DIM);
    if (away()) place(AFTER);
    if (away()) {
        vec4 raw = texture2D(u_Tex0, v_TexCoord);
        if (blank(raw.rgb)) {
            // from the temple he comes out under the great hole, and this is what he
            // sees there; from a hunt, the space his piece hangs in
            place(DIM);
            bool temple = distance(player, TEMPLE) < 8.0;
            vec2 p = (vec2(v_TexCoord.x, 1.0 - v_TexCoord.y) * frame - hole - player) * (DIM.x - 3.0) / (AFTER.x - 3.0) + vec2(0.0, 2.0);
            player = vec2(0.0, 2.0);
            nearest(p);
            gl_FragColor = vec4(temple ? universe(p) : space(p, player), 1.0);
            return;
        }
        // (the Linked Tasks' tunnel has its floor drawn in violet: here in the blue of its light)
        if (abs(player.y + 180.0) < 14.0 && abs(player.x) < 100.0 && raw.b > raw.r && raw.r > raw.g * 1.04)
            raw.rgb = raw.b > 0.3 ? raw.b * vec3(0.30, 0.78, 1.15) : raw.rgb * vec3(0.55, 0.70, 0.70);
        gl_FragColor = raw;
        return;
    }
    vec2 p = vec2(v_TexCoord.x, 1.0 - v_TexCoord.y) * frame - hole;
    // how much of this pixel is something on the map, and what
    vec2 at = (p + hole) * SIDE - 0.5, from = floor(at), f = at - from;
    vec4 thing = vec4(0.0);
    for (int i = 0; i < 4; i++) {
        vec2 corner = vec2(mod(float(i), 2.0), floor(float(i) / 2.0));
        vec2 pixel = (from + corner + 0.5) / SIDE;
        vec3 one = pick(pixel / frame);
        vec2 w = mix(1.0 - f, f, corner);
        thing += vec4(one, 1.0) * w.x * w.y * (1.0 - key(one, pixel));
    }
    if (thing.a > 0.0 && blank(thing.rgb)) thing = vec4(0.0);
    nearest(p);
    vec3 c = vec3(0.0), its = bestTint;
    vec2 well_ = p - best - vec2(0.0, 2.0);
    if (thing.a < 0.999)
        c = universe(p);
    if (thing.a > 0.0) {
        vec3 ground = thing.a > 0.999 ? sharp(p) : thing.rgb / thing.a;
        // the well's light on the ground round it: less on what is bright by itself
        float lit = dot(ground, vec3(0.30, 0.59, 0.11));
        ground += (0.10 + ground) * its * 0.60 * (1.0 - 0.85 * smoothstep(0.25, 0.85, lit)) * exp(-max(length(well_) - 1.1, 0.0) * 2.2);
        c = mix(c, ground, smoothstep(0.30, 0.70, thing.a));
    }
    gl_FragColor = vec4(c, 1.0);
}
