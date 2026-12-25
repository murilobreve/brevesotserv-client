// The hub of the hunts as a universe (rift.lua, universe.lua): a black hole, the
// floor of glass round it and the wormholes that leave its rim, each to a piece
// of the world that hangs far out in space, where it comes up over the broken edge
// and opens in the ground. The map has only what is solid, the ground of the
// pieces and who walks there, over one flat colour; wherever that shows, all this
// is drawn, in the screen's own pixels and not the map's (32 to a tile). Nothing
// blinks or shakes (the owner, 2026-12-24 and 25: "bem suave", "tem que ser limpo e
// nao tem que pesar a vista"): the stars and the light in the tubes go slowly, and
// the great hole is the one of rift.frag, as approved.
// rift.lua writes in front: DIM, the tiles of the frame, AFTER, those it has once
// one is out of here, HOLE, the tile of the hole's middle (all vec2), SIDE, the
// map's pixels to a tile, and CRISP where the map is drawn smooth; universe.lua:
// WATER, the fountain's middle and half its size, TEMPLE, where the temple's hole
// is, ORBITS, those of the hunts round the hole, TURN, how far south of where one lands the last bend of a wormhole ends and
// the middle of its well is, and how much of the tube opens to that, and the lists
// GATES, WAYS and PIECES, a call to each (one that a `#define` makes of it).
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
float angle(vec2 p) { return atan(0.0007 - p.x, p.y); }

// ---- the wormholes. t is how far along one is, 0 its gate and 1 where its last bend begins.
// from: the angle of its gate and how far it turns (1 is all round), from how far of
// the hole to how far; look: first, slim, long and all of universe.lua's curveOf; off:
// how far this is from it, round the hole
struct Way { vec4 from, look; float fade, off; vec3 tint; };
Way way;
vec3 glow, space_; // the light of all of them; what is behind the one that is here
float bend(float t, float first) { return t * (first * (1.0 - t) * (1.0 - t) + t * (3.0 - 2.0 * t)); }
float bending(float t, float first) { return (1.0 - t) * (first + (6.0 - 3.0 * first) * t); }
// half as wide as it is at t
float wide(float t, float slim) { float a = max(1.0 - t / slim, 0.0), b = max((t - 0.62) / 0.38, 0.0); return 0.58 + 0.44 * a * a + 0.22 * b * b; }
// how many of its own widths from the gate
float along(float t, vec4 look, float out_)
{
    float a = max(1.0 - t / look.y, 0.0), b = max((t - 0.62) / 0.38, 0.0);
    return look.z * (1.72 * t - 0.2467 * look.y * (1.0 - a * a * a) - 0.0595 * b * b * b) + (out_ - look.z) * 0.41667 * t * t * t;
}

// the one of the Linked Tasks, that comes to no piece, is lost from `fade` on
float lost(float t, float fade) { t = clamp((t - fade) * 10.0, 0.0, 1.0); return 1.0 - t * t * (3.0 - 2.0 * t); }

void W(vec4 from, vec4 look, float fade, vec3 tint, vec2 at)
{
    float t = (at.x - from.z) / (from.w - from.z);
    if (t > -0.06 && t < 1.01) {
        float here = clamp(t, 0.0, 1.0), off = abs(fract(at.y - from.x - from.y * bend(here, look.x)) - 0.5) * at.x * 2.0 * PI;
        if (off < 3.4) {
            glow += tint * exp(-max(off * 0.94 - wide(here, look.y), 0.0) * 2.6) * smoothstep(-0.06, 0.03, t) * (1.0 - smoothstep(-0.3, 0.3, at.x - from.w)) * lost(t, fade);
            if (off < way.off) way = Way(from, look, fade, off, tint);
        }
    }
}

// The tube over c, with what is `behind` its glass: how far this is from its middle
// line and to which side, half its width here, how many widths from its gate it is,
// of how many, and how much its rings are round (seen from above they bend to where
// the tube goes down)
vec3 tube(vec3 c, vec3 behind, float side, float R, float w, float last, float phase, float round_, vec3 tint, float begun)
{
    float s = side / R, edge = abs(side) - R;
    float run = fract(w / last * 1.5 + phase * 10.7 - u_Time * 0.10);
    run = 0.5 * run * run * run * run * (1.0 - smoothstep(0.80, 1.0, run));
    if (edge < 0.0) {
        float z = sqrt(max(0.0, 1.0 - s * s)), slope = sqrt(1.0 + round_ * round_ * s * s / max(1.0 - s * s, 0.02)), q = abs(s);
        float turn_ = degrees(asin(clamp(s, -1.0, 1.0)));
        float seam = (mod(turn_ + 15.0, 30.0) - 15.0) * 0.01745 * R * max(z, 0.10);
        const float RIB = 0.55;
        float u = w - round_ * z, v = w + round_ * z;
        float ring = (mod(u + RIB * 0.5, RIB) - RIB * 0.5) * R / slope, back = (mod(v + RIB * 0.5, RIB) - RIB * 0.5) * R / slope;
        float every = step(abs(mod(u + RIB * 2.0, RIB * 4.0) - RIB * 2.0), RIB * 0.5);
        float lit = 0.24 + 0.55 * q + 1.25 * run, near = clamp(R / 1.3, 0.35, 1.0);
        vec3 glass = behind * 0.55 + tint * (0.030 + 0.085 * s * s + 0.26 * s * s * s * s + run * (0.05 + 0.20 * s * s));
        glass += tint * (line(seam, 0.004) * 0.40 + exp(-abs(seam) * 13.0) * 0.09) * lit * near;
        glass += tint * (line(ring, 0.004 + 0.010 * every) * (0.45 + 0.36 * every) + exp(-abs(ring) * 9.0) * 0.11) * lit * near;
        glass += tint * line(back, 0.003) * 0.12 * q * near;
        float up = (s + 0.72) / 0.07, low = (s - 0.86) / 0.05;
        glass += vec3(0.80, 0.86, 1.0) * (exp(-up * up) * 0.10 + exp(-low * low) * 0.05);
        c = mix(c, glass, begun);
    }
    return mix(c, mix(tint, vec3(1.0), 0.45) * (0.80 + 0.5 * run), line(edge, 0.012) * begun);
}

vec3 ways(vec2 p, vec3 c)
{
    vec2 at_ = vec2(length(p), angle(p) / (2.0 * PI) + 0.5);
    way = Way(vec4(0.0), vec4(0.0), 1.0, 9.0, vec3(0.0)); glow = vec3(0.0);
#define W(a, b, c, d, e, f, g, h, i, x, y, z) W(vec4(a, b, c, d), vec4(e, f, g, h), i, vec3(x, y, z), at_);
    WAYS
#undef W
    c += glow * 0.15;
    space_ = c;
    float out_ = way.from.w - way.from.z, at = clamp((at_.x - way.from.z) / out_, 0.0, 1.0), turn = way.from.y * 2.0 * PI;
    float slant = at_.x * turn * bending(at, way.look.x) / out_;
    if (way.off > (wide(at, way.look.y) + 0.4) * sqrt(1.0 + slant * slant)) return c;
    // the nearest place of its middle
    vec2 d, e;
    for (int i = 0; i < 3; i++) {
        float a = way.from.x * 2.0 * PI + turn * bend(at, way.look.x), r = way.from.z + at * out_;
        vec2 u = vec2(-sin(a), cos(a));
        d = u * out_ + vec2(-u.y, u.x) * r * turn * bending(at, way.look.x);
        e = p - u * r;
        if (i < 2) at = clamp(at + dot(e, d) / dot(d, d), 0.0, 1.0);
    }
    float speed = length(d); d /= speed;
    float side = e.x * d.y - e.y * d.x, over = dot(e, d), R = wide(at, way.look.y);
    if (abs(side) > R + 0.05 || (at >= 1.0 && over > 0.12)) return c;
    // (it begins under its gate)
    float begun = smoothstep(-0.3, 0.6, over + at * speed) * lost(at, way.fade);
    // (its own light goes on behind it to its last bend, where that one's begins)
    vec3 behind = c + way.tint * 0.15 * smoothstep(-0.3, 0.3, at_.x - way.from.w);
    return tube(c, behind, side, R, along(at, way.look, out_) + over / R, way.look.w, way.from.x, 0.30 - 0.60 * smoothstep(0.40, 1.0, at), way.tint, begun);
}

// the piece whose ground this may be, and the last bend of its wormhole: its radius
// (less than 0 to the left), how far it turns, how many widths from the gate it
// begins, of how many
vec2 best; vec3 bestTint;
vec4 last_; float phase_;
vec2 far_; // how far it is (from a little to where its wormhole bends), and the next one: each by itself
float mine; // how much of a piece's light is here: none any more where the next one's begins
void P(vec2 p, vec2 at, vec4 bend_, float phase, vec3 tint)
{
    vec2 v = p - at - vec2(0.5 * sign(bend_.x), 2.0);
    float far = dot(v, v);
    if (far < far_.x) { far_ = vec2(far, far_.x); best = at; bestTint = tint; last_ = bend_; phase_ = phase; }
    else far_.y = min(far_.y, far);
}
void nearest(vec2 p)
{
    far_ = vec2(1.0e5);
#define P(x, y, a, b, c, d, e, r, g, b_) P(p, vec2(x, y), vec4(a, b, c, d), e, vec3(r, g, b_));
    PIECES
#undef P
    mine = smoothstep(0.0, 2.4, sqrt(far_.y) - sqrt(far_.x));
}

// that bend, and the tube up to the well, d from where one lands: every one ends as
// if it turned to the right (to the left it is the mirror of it)
vec3 bend_(vec2 d, vec3 c, float ground)
{
    float to = sign(last_.x), big = abs(last_.x), whole = big * last_.y + TURN.x - TURN.y, side, s, lit = 1.0;
    vec2 q = vec2(d.x * to, d.y), v = q - vec2(big, TURN.x);
    if (v.x < 0.0 && v.y < 0.0) { // straight, at last
        if (q.y < TURN.y || abs(q.x) > 2.5) return c;
        side = -q.x; s = whole - q.y + TURN.y; lit = smoothstep(TURN.y, TURN.y + 1.0, q.y);
    } else {
        side = length(v) - big;
        if (abs(side) > 3.4) return c;
        s = big * (last_.y - mod(atan(v.y, -v.x), 2.0 * PI)); lit = smoothstep(-0.3, 0.3, s);
        if (s < -0.3) return c;
    }
    float open = clamp((s - whole) / TURN.z + 1.0, 0.0, 1.0), R = 0.80 + 0.23 * open * open, edge = abs(side) - R;
    if (edge > 2.6) return c;
    // (what lies on the ground takes a little of the light round it)
    vec3 shade = vec3(1.0 - ground * (edge < 0.0 ? 0.55 : 0.40 * exp(-edge * 5.0)));
    vec3 light = bestTint * mine * exp(-max(edge, 0.0) * 2.6) * 0.15 * (1.0 - ground * 0.5) * lit;
    vec3 under = c * shade + light;
    if (s < 0.2) {
        // over the end of what came here, and as that: one tube
        if (edge < 0.03) under = c;
        light += space_;
    } else light = under;
    if (edge > 0.05 || s < 0.0) return under;
    return tube(under, light, side * to, R, last_.z + 1.25 * s - 0.2419 * open * open * open, last_.w, phase_, -0.30, bestTint, smoothstep(0.0, 0.10, s));
}

// an orbit on the glass: at `to` between the hole and the rim, its light going round at `speed`
vec3 orbit(float s, float g, float a, float to, float speed, float phase)
{
    float off = abs(s - to) / g;
    if (off > 0.6) return vec3(0.0);
    float x = fract((a - u_Time * speed) / (2.0 * PI) + phase), tail = x * x * x; tail *= tail * (1.0 - smoothstep(0.965, 1.0, x));
    return vec3(0.80, 0.74, 1.0) * (line(off, 0.006) * (0.20 + 0.62 * tail) + exp(-off * 9.0) * (0.03 + 0.16 * tail));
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
        glass += tint * (line(ring, 0.004) * 0.22 + exp(-abs(ring) * 11.0) * 0.040) * (0.62 + 0.38 * out_);
        glass += tint * (line(rib, 0.004) * 0.19 + exp(-abs(rib) * 11.0) * 0.036) * (0.58 + 0.42 * out_);
#define O(to, speed, phase) glass += orbit(s, g, a, to, speed, phase);
        ORBITS
#undef O
        float fall = smoothstep(2.0, 4.6, r);
        vec3 dark = vec3(6.0, 4.0, 11.0) / 255.0;
        glass = mix(dark, glass, fall) + vec3(20.0, 8.0, 44.0) / 255.0 * (1.0 - fall) * fall * 2.2;
        c = glass;
    }
    vec3 bright = mix(tint, vec3(1.0), 0.45);
    // (not through the words under the gates at its two sides)
    float clear = 1.0 - 0.92 * (1.0 - smoothstep(0.78, 0.98, abs(abs(p.x) - 8.5))) * (1.0 - smoothstep(0.16, 0.30, min(abs(p.y - 0.72), abs(p.y - 3.72))));
    c = mix(c, bright, line(edge, 0.016) * 0.9 * clear);
    c = mix(c, bright, line(edge + 0.22, 0.005) * 0.34 * clear);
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
const float WELL = 1.03;
vec3 well(vec2 d, vec3 tint)
{
    const float R = WELL;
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

bool front; // is this where the tube lies on the ground? Then it is drawn after that (main)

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
        c = theHole(p, c);
    } else {
        vec2 d = p - best, out_ = max(abs(d + vec2(0.0, 0.5)) - vec2(7.0, 2.8), 0.0);
        c += bestTint * mine * 0.085 * exp(-max(length(out_) - 2.6, 0.0) * 0.55);
        if (!front) c = bend_(d, c, 0.0);
        d.y -= TURN.y;
        if (dot(d, d) < 1.9) c = well(d, bestTint);
    }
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
        if (blank(raw.rgb)) {
            // from the temple he comes out under the great hole, and this is what he
            // sees there; from a hunt, the space his piece hangs in
            place(DIM);
            bool temple = distance(player, TEMPLE) < 8.0;
            vec2 p = (vec2(v_TexCoord.x, 1.0 - v_TexCoord.y) * frame - hole - player) * (DIM.x - 3.0) / (AFTER.x - 3.0) + vec2(0.0, 2.0);
            player = vec2(0.0, 2.0);
            nearest(p);
            front = false;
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
    if (dot(p, p) < 200.0) { best = vec2(99.0); bestTint = vec3(0.0); } else nearest(p);
    vec3 c = vec3(0.0), its = bestTint;
    vec2 landed = p - best, well_ = landed - vec2(0.0, TURN.y);
    front = abs(landed.x) < 1.9 && landed.y > TURN.y && landed.y < 6.5;
    float solid = smoothstep(0.30, 0.70, thing.a);
    if (thing.a < 0.999)
        c = universe(p);
    if (thing.a > 0.0) {
        vec3 ground = thing.a > 0.999 ? sharp(p) : thing.rgb / thing.a;
        // the well's light on the ground round it: less on what is bright by itself
        float lit = dot(ground, vec3(0.30, 0.59, 0.11));
        ground += (0.10 + ground) * its * 0.60 * (1.0 - 0.85 * smoothstep(0.25, 0.85, lit)) * exp(-max(length(well_) - 1.1, 0.0) * 2.2);
        c = mix(c, ground, solid);
    }
    if (front) {
        // the tube comes up over the edge, and the well's lip lies on it
        float lip = length(well_) - WELL;
        c = mix(c, bend_(landed, c, solid), smoothstep(0.0, THIN, lip));
        if (lip > 0.0) c = mix(c + its * exp(-lip * 8.0) * 0.16, mix(its, vec3(1.0), 0.36), line(lip, 0.020));
    }
    gl_FragColor = vec4(c, 1.0);
}
