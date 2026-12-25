// The events' room (rift.lua, horizon.lua): a black hole with its disc of light,
// and at its edge, the event horizon, where time stands still, a deck of dark
// glass. In the glass a portal to each game, a hole with the game itself seen in
// it, and a ring for each champion. The map has one flat colour and who walks
// there; all the rest is drawn here, in the screen's own pixels. Nothing blinks or
// shakes: the disc turns slowly, the stars go a little with who walks, and round
// the portal of the event that opens next a ring closes as the hour goes.
// rift.lua writes in front: DIM, the tiles of the frame, AFTER, those it has once
// one is out of here, HOLE, the tile of the middle (all vec2), SIDE, the map's
// pixels to a tile, and CRISP where the map is drawn smooth; horizon.lua: ARRIVAL,
// HOME, the black hole for who stands in the middle, FOLLOWS, how much of a step
// it goes along, and the lists PORTALS (where, and its cell in the picture), STANDS
// (where, and which place) and TURNS (the portals of the hour's events, the next one
// first), a call to each; GONE, the seconds of the hour that were gone when this
// was made, COUNT, how many TURNS there are.
// All in tiles from the middle.
uniform sampler2D u_Tex0;
uniform sampler2D u_Tex1; // the games and the temple, 4 x 2 cells (images/events.png)
uniform float u_Time;
uniform vec2 u_MapCenterCoord; // the player, in the frame
uniform vec2 u_MapGlobalCoord;
varying vec2 v_TexCoord;

const float PI = 3.14159265;
const float THIN = 0.020; // a pixel of the screen, in tiles
// The hole: its Schwarzschild radius in tiles, and from how high its disc is seen,
// nearly from its edge (the cosine and the sine of 81 degrees)
const float RG = 0.62, CI = 0.1564, SI = 0.9877;
// the deck: two ovals (their middle, half their width and height), as in the
// server's tools/mapper/horizon.py, which has the pier too
const vec4 OUTER = vec4(0.0, -3.2, 10.8, 8.35), INNER = vec4(0.0, -3.95, 6.0, 3.95);
const float GATE = 1.30; // the radius of a portal
const float OPEN = 120.0; // seconds an event waits for players (the server's registerSeconds)
const vec3 WARM = vec3(1.0, 0.66, 0.32), PALE = vec3(1.0, 0.90, 0.74);

vec2 frame; // how many tiles there are in the picture
vec2 hole; // the middle in it, in tiles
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
bool away() { return abs(player.x) > 40.0 || abs(player.y) > 30.0; }

vec3 pick(vec2 at)
{
    at = clamp(at, 0.002, 0.998);
    return texture2D(u_Tex0, vec2(at.x, 1.0 - at.y)).rgb;
}

// who stands at p, sharper than the engine draws him: Catmull-Rom (as in rift.frag)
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

// Has the map nothing at this pixel? There it has its flat colour, or the sea's:
// what the engine shows on this floor until the pictures of a place are loaded.
float key(vec3 c)
{
    vec3 a = abs(c * 255.0 - vec3(39.0, 76.0, 165.0)), b = abs(c * 255.0 - vec3(12.0, 8.0, 26.0));
    return max(a.r, max(a.g, a.b)) < 0.6 ? 1.0 : step(max(b.r, max(b.g, b.b)), 1.6);
}

// Is there no picture at all? On the way in and out the view gets another size, and
// until the map is drawn again the engine shows a black one (as in universe.frag).
bool blank(vec3 c)
{
    if (c.r + c.g + c.b > 0.004) return false;
    c = pick(vec2(0.50)) + pick(vec2(0.49, 0.52)) + pick(vec2(0.52, 0.49)) + pick(vec2(0.47)) + pick(vec2(0.53));
    return c.r + c.g + c.b < 0.004;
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

// a place seen from here: `at` from the middle of its cell in the picture, -0.5 to 0.5
vec3 look(vec2 cell, vec2 at)
{
    return texture2D(u_Tex1, (cell + clamp(at, -0.49, 0.49) + 0.5) / vec2(4.0, 2.0)).rgb;
}

// ------------------------------------------------------------- space

float stars(vec2 p, float size, float seed)
{
    vec2 cell = floor(p / size), at = fract(p / size) - 0.5;
    float h = hash(cell + seed), big = 0.010 + 0.022 * h * h;
    at -= 0.7 * (vec2(hash(cell + seed + 4.1), hash(cell - seed)) - 0.5);
    float d = length(at) * size;
    return step(0.42, hash(cell - 7.0 + seed)) * (1.0 - smoothstep(big, big + THIN * 1.6, d)) * (0.55 + 0.25 * sin(u_Time * (0.5 + h) + h * 40.0));
}

vec3 space(vec2 p)
{
    float cloud = smoothstep(0.35, 0.95, noise(p * 0.11 + 3.0) * 0.6 + noise(p * 0.27 + 9.0) * 0.4);
    return vec3(0.0095, 0.0110, 0.0200) + vec3(0.022, 0.030, 0.060) * cloud + vec3(0.92, 0.94, 1.0) * (stars(p, 1.3, 3.0) * 0.30 + stars(p * 1.07 + 5.0, 2.9, 17.0) * 0.62);
}

// ------------------------------------------------------------- the black hole

// the light of its disc, r times its radius from it: rings that turn slowly,
// brighter on the side that comes to us
vec3 fire(float r, float turn, float side)
{
    float t = u_Time * 0.10;
    vec2 round_ = vec2(cos(turn - t), sin(turn - t));
    float grain = noise(vec2(r * 3.1, 7.0) + round_ * 1.1) * 0.55 + noise(vec2(r * 8.5, 31.0) + round_ * 1.7) * 0.30 + noise(vec2(r * 21.0, 3.0) + round_ * 2.3) * 0.15;
    float shape = smoothstep(2.75, 3.35, r) * pow(3.0 / r, 2.1) * (1.0 - smoothstep(8.0, 15.0, r));
    float g = sqrt(max(1.0 - 1.5 / r, 0.05)) / (1.0 + sqrt(0.5 / (r * r * r)) * side * SI);
    float heat = clamp((r - 3.0) / 7.0, 0.0, 1.0);
    vec3 tint = mix(vec3(1.0, 0.83, 0.58), vec3(1.0, 0.56, 0.22), smoothstep(0.0, 0.35, heat));
    tint = mix(tint, vec3(0.72, 0.27, 0.085), smoothstep(0.25, 1.0, heat));
    return tint * shape * (0.35 + 1.15 * grain) * g * g * 1.75;
}

// The hole at p as a real one would look: where the light that comes to this
// pixel left the disc, bent on its way (Beloborodov, 2002). So the far side of the
// disc stands over it like an arch, and the near side passes in front.
vec3 great(vec2 p, vec3 behind)
{
    vec2 q = p / RG;
    float b = length(q);
    vec2 u = q / max(b, 0.0001);
    float up = -u.y, en = SI * up, L = 1.0 / sqrt(en * en + CI * CI), c = -en * L, s = CI * L;
    float k = (1.0 - c) / (2.0 * (1.0 + c)), far = b * b / (s * s), r = far / (sqrt(k * k + far) + k);
    vec3 light = fire(r, atan(r * (c * SI - s * up * CI), r * s * u.x), q.x);
    // its shadow, the light that went round it more than once, and deep in it the temple
    float shadow = smoothstep(2.57, 2.62, b), lean = 1.0 - 0.32 * u.x;
    float ring = exp(-pow((b - 2.655) / 0.040, 2.0)) * 0.80 + exp(-max(b - 2.62, 0.0) * 9.0) * 0.26 * step(2.62, b);
    ring *= mix(0.16, 1.0, smoothstep(-0.30, 0.10, up)); // (under the disc hardly: there it looked like a line left over)
    vec2 in_ = q - vec2(0.0, -0.45);
    vec3 home = look(vec2(0.0), in_ * (1.35 + 0.16 * dot(in_, in_)) / 6.6) * (1.0 - smoothstep(0.55, 1.75, length(in_))) * 0.62;
    vec3 col = behind * shadow + home * (1.0 - shadow) + vec3(1.0, 0.80, 0.52) * ring * lean * shadow;
    // (what is in front hides what is behind)
    float solid = clamp(dot(light, vec3(0.62)) * mix(1.0, 2.4, smoothstep(0.02, 0.10, -up)), 0.0, 0.96);
    return col * (1.0 - solid) + light;
}

// ------------------------------------------------------------- the deck

float oval(vec2 p, vec4 o)
{
    vec2 d = p - o.xy;
    float k = length(d / o.zw);
    return (k - 1.0) * k / max(length(d / (o.zw * o.zw)), 0.0001);
}

float both(float a, float b, float k)
{
    float h = max(k - abs(a - b), 0.0) / k;
    return max(a, b) + h * h * k * 0.25;
}

// how far its edge is, less than nothing on it
float deck(vec2 p)
{
    float d = both(oval(p, OUTER), -oval(p, INNER), 0.3);
    d = both(d, -6.15 - p.y + 0.16 * abs(p.x), 2.4); // its two ends
    vec2 q = abs(p + vec2(0.0, 0.4)) - vec2(0.42, 1.60); // the pier, which opens softly where it leaves the deck
    float pier = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - 0.34;
    return -both(-d, -pier, 1.1);
}

vec3 hall(vec2 p, vec3 deep)
{
    float d = deck(p);
    if (d > 2.6) return deep;
    vec2 h = p - vec2(0.0, -3.55);
    float near = exp(-max(length(h * vec2(0.62, 1.0)) - 2.6, 0.0) * 0.36); // how much of the hole's light comes here
    vec3 c = deep + WARM * 0.13 * near * exp(-max(d, 0.0) * 2.6) * step(0.0, d);
    // how thick the glass is, seen from the south
    float below = deck(p - vec2(0.0, 0.26));
    if (d > 0.0 && below < 0.0) {
        c = deep * 0.30 + vec3(0.030, 0.024, 0.021) + WARM * 0.035 * near;
        c = mix(c, WARM, line(below, 0.006) * (0.10 + 0.34 * near));
    }
    if (d < 0.0) {
        vec3 glass = deep * 0.36 + vec3(0.017, 0.018, 0.024) + WARM * 0.085 * near * near;
        glass += vec3(0.80, 0.86, 1.0) * 0.011 * smoothstep(0.35, 1.0, sin(p.x * 0.33 + p.y * 0.52 + 1.1));
        // orbits drawn in it
        float k = length(h / vec2(8.4, 6.38)), o = (fract((k - 1.0) * 5.0 + 0.5) - 0.5) / 5.0 * 7.34;
        c = glass + WARM * (line(o, 0.002) * 0.13 + exp(-abs(o) * 12.0) * 0.012) * (0.35 + 0.65 * near) * smoothstep(0.0, 0.5, -d);
    }
    c = mix(c, mix(WARM, PALE, near), line(d, 0.010) * (0.26 + 0.70 * near) * (1.0 - (1.0 - smoothstep(-2.0, -0.7, p.y)) * (1.0 - smoothstep(1.0, 1.6, abs(p.x)))));
    return c + WARM * exp(-abs(d) * 7.0) * 0.14 * near * step(d, 0.0);
}

// A portal, d from its middle: a hole in the glass with its game deep in it. The
// one that opens next has a second ring, `part` of it closed; the one that is open
// now has it whole, and more light.
vec3 gate(vec2 d, vec3 c, vec2 cell, float next, float open, float part)
{
    float r = length(d), edge = r - GATE;
    if (edge > 1.6) return c;
    c += WARM * exp(-max(edge, 0.0) * 4.2) * (0.10 + 0.20 * open) * step(0.0, edge);
    if (edge < 0.0) {
        vec3 seen = look(cell, d * (1.75 + 0.30 * r * r) / 5.2);
        c = mix(vec3(0.006, 0.005, 0.008), seen * 0.96, 1.0 - smoothstep(0.62, 1.16, r)) + WARM * exp(edge * 9.0) * (0.16 + 0.24 * open);
    }
    c = mix(c, PALE, line(edge, 0.016) * (0.62 + 0.38 * open));
    if (next + open > 0.0) {
        float turn = fract(atan(d.x, -d.y) / (2.0 * PI)), done = max(open, smoothstep(0.0, 0.004, part - turn));
        c = mix(c, PALE, line(edge - 0.115, 0.020) * done);
        c = mix(c, WARM, line(edge - 0.115, 0.004) * 0.45 * (1.0 - done));
        c += WARM * exp(-abs(edge - 0.115) * 10.0) * 0.30 * done;
    }
    return c;
}

// where a champion stands: gold, silver, bronze
vec3 stand(vec2 d, vec3 c, float which)
{
    float r = length(d + vec2(0.16, -0.06));
    if (r > 1.4) return c;
    vec3 tint = which < 1.5 ? vec3(1.0, 0.80, 0.36) : which < 2.5 ? vec3(0.80, 0.86, 1.0) : vec3(0.95, 0.55, 0.32);
    c += tint * (0.16 * exp(-max(r - 0.47, 0.0) * 5.0) + 0.11 * smoothstep(0.0, 0.47, r) * step(r, 0.47));
    c = mix(c, mix(tint, vec3(1.0), 0.25), line(r - 0.47, 0.012));
    return mix(c, tint, line(r - 0.55, 0.003) * 0.40);
}

vec3 room(vec2 p)
{
    vec2 q = p - player * FOLLOWS - HOME;
    // (the stars near the hole stand further from it than they are)
    vec3 c = great(q, space(q * (1.0 - 3.8 * RG * RG / max(dot(q, q), 0.3)) + player * 0.12));
    c = hall(p, 1.0 - exp(-c * 1.25));
    vec2 next = vec2(99.0), open = vec2(99.0);
    float part = 0.0;
#ifdef TURNS
    float now = (GONE + u_Time) / 3600.0, turn = mod(floor(now), COUNT), last = mod(turn + COUNT - 1.0, COUNT);
    part = fract(now);
#define T(n, x, y) if (abs(turn - n) < 0.5) next = vec2(x, y); if (abs(last - n) < 0.5 && part * 3600.0 < OPEN) open = vec2(x, y);
    TURNS
#undef T
#endif
#define P(x, y, column, row) c = gate(p - vec2(x, y), c, vec2(column, row), step(distance(next, vec2(x, y)), 0.1), step(distance(open, vec2(x, y)), 0.1), part);
    PORTALS
#undef P
#define S(x, y, which) c = stand(p - vec2(x, y), c, which);
    STANDS
#undef S
    return c;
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
        if (blank(raw.rgb)) { // (what he sees from the pier)
            place(DIM);
            vec2 p = (vec2(v_TexCoord.x, 1.0 - v_TexCoord.y) * frame - hole - player) * (DIM.x - 3.0) / (AFTER.x - 3.0) + ARRIVAL;
            player = ARRIVAL;
            raw = vec4(room(p), 1.0);
        }
        gl_FragColor = raw;
        return;
    }
    vec2 p = vec2(v_TexCoord.x, 1.0 - v_TexCoord.y) * frame - hole;
    // how much of this pixel is somebody or something on the map, and what
    vec2 at = (p + hole) * SIDE - 0.5, from = floor(at), f = at - from;
    vec4 thing = vec4(0.0);
    for (int i = 0; i < 4; i++) {
        vec2 corner = vec2(mod(float(i), 2.0), floor(float(i) / 2.0));
        vec3 one = pick((from + corner + 0.5) / SIDE / frame);
        vec2 w = mix(1.0 - f, f, corner);
        thing += vec4(one, 1.0) * w.x * w.y * (1.0 - key(one));
    }
    if (thing.a > 0.0 && blank(thing.rgb)) thing = vec4(0.0);
    vec3 c = vec3(0.0);
    if (thing.a < 0.999) c = room(p);
    if (thing.a > 0.0) c = mix(c, thing.a > 0.999 ? sharp(p) : thing.rgb / thing.a, smoothstep(0.30, 0.70, thing.a));
    gl_FragColor = vec4(c, 1.0);
}
