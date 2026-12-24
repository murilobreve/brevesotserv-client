// The hunts' hub, Thais round the black hole (rift.lua): the city as a
// simulation that is coming apart. The hole is a picture on the map, its light
// and its ring are drawn again here, in the screen's own pixels and not the
// map's (32 to a tile). What it does to the rest:
//  - a cold, faded light, as in a world behind the world; what is bright and
//    full of colour (the portals) keeps its own
//  - every nine seconds a ripple runs from the edge into the hole, bends what
//    it passes and leaves broken lines behind it for a moment
//  - here and there the houses wear thin and show the lines they are made of
//  - ash that drifts through the air
// And for a moment, on both sides, the way through the hole: the picture opens
// in a circle round the player, drawn a little into its edge (u_Opacity goes
// from 0 to 1 meanwhile, UIMap:setShader's fade).
// rift.lua writes in front: DIM, the tiles of the frame, HOLE, the tile of the
// hole's middle (both vec2), and SIDE, the map's pixels to a tile; CRISP where
// the map is drawn smooth (sharper here than the plain way); and one of these
// for the other places:
//  - TEMPLE, the other side, where there is nothing but the way through
//  - WORMHOLE (a float: its length), the straight way of the Linked Tasks. On
//    the map it is a flat drawing in six colours (tools/custom-assets/
//    draw_blackhole.py, tube); wherever one of them shows, the tunnel is drawn
//    here in the screen's pixels: a tube of glass and light in space, that goes
//    from blue by violet to red as the steps get harder, with light that runs
//    towards the next ones. HOLE is its first step
uniform sampler2D u_Tex0;
uniform sampler2D u_Tex1; // the temple, 8 x 8 tiles (images/temple.png), only where the great hole is
uniform float u_Time;
uniform float u_Opacity;
uniform vec2 u_MapCenterCoord; // the player, in the frame
uniform vec2 u_MapGlobalCoord;
varying vec2 v_TexCoord;

const float EVERY = 9.0;   // seconds from a ripple to the next
const float FROM = 54.0;   // tiles from the hole where it begins

vec2 hole;                 // the hole's middle in the frame, in tiles

// the way through: where p is seen from, and in `shade` how much light gets
// here (x) and the thin ring on the edge (y)
vec2 through(vec2 p, out vec2 shade)
{
    vec2 me = vec2(u_MapCenterCoord.x, 1.0 - u_MapCenterCoord.y) * DIM - hole;
    vec2 q = p - me;
    float t = u_Opacity, s = length(q);
    float mouth = 19.0 * t * t * (0.35 + 0.65 * t);
    float in_ = mouth - s, late = 1.0 - smoothstep(0.55, 1.0, t);
    shade = vec2(smoothstep(0.0, 0.9, in_), exp(-in_ * in_ * 160.0) * late);
    float drawn = exp(-max(in_, 0.0) * 0.55) * late;
    float a = drawn * 0.5;
    return me + mat2(cos(a), sin(a), -sin(a), cos(a)) * q * (1.0 - 0.45 * drawn);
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

vec3 pick(vec2 at)
{
    at = clamp(at, 0.002, 0.998);
    return texture2D(u_Tex0, vec2(at.x, 1.0 - at.y)).rgb;
}

// the city at p, tiles from the hole's middle
vec3 town(vec2 p) { return pick((p + hole) / DIM); }

// the same, sharper: Catmull-Rom, in five looks instead of sixteen
vec3 sharp(vec2 p)
{
#ifdef CRISP
    vec2 all_ = DIM * SIDE, at = (p + hole) * SIDE;
    vec2 mid = floor(at - 0.5) + 0.5, f = at - mid;
    vec2 w0 = f * (-0.5 + f * (1.0 - 0.5 * f)), w1 = 1.0 + f * f * (-2.5 + 1.5 * f);
    vec2 w2 = f * (0.5 + f * (2.0 - 1.5 * f)), w3 = f * f * (-0.5 + 0.5 * f), w12 = w1 + w2;
    vec2 a = (mid - 1.0) / all_, b = (mid + w2 / w12) / all_, c = (mid + 2.0) / all_;
    vec4 sum = vec4(pick(vec2(b.x, a.y)), 1.0) * w12.x * w0.y + vec4(pick(vec2(a.x, b.y)), 1.0) * w0.x * w12.y
             + vec4(pick(b), 1.0) * w12.x * w12.y + vec4(pick(vec2(c.x, b.y)), 1.0) * w3.x * w12.y + vec4(pick(vec2(b.x, c.y)), 1.0) * w12.x * w3.y;
    return clamp(sum.rgb / sum.a, 0.0, 1.0);
#else
    return town(p);
#endif
}

float light(vec3 c) { return dot(c, vec3(0.30, 0.59, 0.11)); }

float ash(vec2 p, float size, float seed)
{
    p += vec2(u_Time * 0.22 + 0.35 * sin(u_Time * 0.31 + p.y * 0.4), -u_Time * 0.30) + seed;
    vec2 cell = floor(p / size);
    vec2 in_ = p - (cell + 0.2 + 0.6 * vec2(hash(cell + seed), hash(cell - seed))) * size;
    float grain = 0.022 + 0.022 * hash(cell + 3.7);
    float alive = step(0.45, hash(cell + 9.1)) * (0.55 + 0.45 * sin(u_Time * (0.6 + hash(cell)) + seed + cell.x));
    return alive * (1.0 - smoothstep(grain * 0.7, grain * 1.4, length(in_)));
}

#ifdef WORMHOLE
const float THIN = 0.017; // a screen's pixel, in tiles

float line(float d, float wide) { return 1.0 - smoothstep(wide, wide + THIN, abs(d)); }

float key(vec3 c) // is it one of the six colours of the drawing?
{
    vec3 a = abs(c * 255.0 - vec3(12.0, 8.0, 26.0)), b = abs(c * 255.0 - vec3(58.0, 44.0, 124.0)), d = abs(c * 255.0 - vec3(170.0, 148.0, 250.0));
    vec3 e = abs(c * 255.0 - vec3(32.0, 27.0, 54.0)), f = abs(c * 255.0 - vec3(22.0, 18.0, 38.0)), g = abs(c * 255.0 - vec3(128.0, 106.0, 232.0));
    float near = min(min(max(a.r, max(a.g, a.b)), max(b.r, max(b.g, b.b))), min(max(d.r, max(d.g, d.b)), max(e.r, max(e.g, e.b))));
    near = min(near, min(max(f.r, max(f.g, f.b)), max(g.r, max(g.g, g.b))));
    return step(near, 1.6);
}

vec3 tintOf(float x)
{
    float way = clamp(x / WORMHOLE, 0.0, 1.0);
    return mix(mix(vec3(0.24, 0.62, 1.00), vec3(0.60, 0.42, 1.00), smoothstep(0.08, 0.50, way)), vec3(1.00, 0.27, 0.40), smoothstep(0.52, 0.95, way));
}

float stars(vec2 p, float size, float seed)
{
    vec2 cell = floor(p / size), at = fract(p / size) - 0.5;
    float h = hash(cell + seed), big = 0.012 + 0.030 * h * h;
    at -= 0.7 * (vec2(hash(cell + seed + 4.1), hash(cell - seed)) - 0.5);
    float d = length(at) * size;
    return step(0.42, hash(cell - 7.0 + seed)) * (1.0 - smoothstep(big, big + THIN * 1.6, d)) * (0.45 + 0.55 * sin(u_Time * (0.5 + h) + h * 40.0) * 0.5 + 0.3);
}

vec3 space(vec2 p, vec3 tint)
{
    vec2 far = p + vec2(u_Time * 0.10, 0.0);
    float cloud = noise(far * 0.16) * 0.6 + noise(far * 0.37 + 9.0) * 0.4;
    vec3 c = vec3(0.010, 0.008, 0.022) + mix(tint, vec3(0.35, 0.22, 0.80), 0.6) * 0.11 * cloud * cloud;
    return c + vec3(0.86, 0.88, 1.0) * (stars(far, 1.5, 3.0) * 0.55 + stars(p + vec2(u_Time * 0.28, 0.0), 2.6, 17.0) * 0.95);
}

// the light that runs along the tube, one wave after another: 0..1 at u
float wave(float u)
{
    float w = fract((u - u_Time * 5.0) / 15.0);
    return pow(w, 6.0) * (1.0 - smoothstep(0.86, 1.0, w));
}

vec3 tunnel(vec2 p)
{
    vec3 tint = tintOf(p.x);
    float past = max(max(-4.0 - p.x, p.x - WORMHOLE - 4.0), 0.0);
    float east = step(0.0, p.x);
    float radius = 4.6 + 2.7 * pow(past / 12.0, 2.6);
    float s = p.y / radius, side = abs(s);
    vec3 c = space(p, tint);
    float z = sqrt(max(0.0, 1.0 - s * s));
    float bulge = 0.30 * radius * z, u = p.x - bulge, back = p.x + bulge;
    // its two mouths: the near lip and the far one, an oval
    float lipNear = mix(-16.0 - u, u - WORMHOLE - 16.0, east), lipFar = mix(-16.0 - back, back - WORMHOLE - 16.0, east);
    float slope = sqrt(1.0 + 0.09 * s * s / max(1.0 - s * s, 0.02)); // how steep the rings are there
    float in_ = step(side, 1.0) * step(lipNear, 0.0);
    float edge = (abs(p.y) - radius);

    // the glow outside
    c += tint * exp(-max(edge, 0.0) * 2.1) * 0.34 * step(0.0, edge) * step(min(lipNear, lipFar), 0.0);

    if (in_ > 0.0) {
        float run = wave(u), turn = degrees(asin(clamp(s, -1.0, 1.0)));
        float rim = side * side * side * side;
        vec3 glass = space(p * (1.0 + 0.10 * side), tint) * 0.62 + tint * (0.025 + 0.075 * side * side + 0.24 * rim);
        // the lines along it and its rings; the rings go on over the way, behind one's back, fainter
        float along = (mod(turn + 7.5, 15.0) - 7.5) * 0.01745 * radius * max(z, 0.10);
        float ring = (mod(u + 1.0, 2.0) - 1.0) / slope, front = (mod(back + 1.0, 2.0) - 1.0) / slope;
        float every = step(abs(mod(u + 4.0, 8.0) - 4.0), 1.0);
        float lit = 0.20 + 0.55 * side + 1.25 * run;
        glass += tint * (line(along, 0.006) * 0.55 + exp(-abs(along) * 13.0) * 0.16) * lit;
        glass += tint * (line(ring, 0.008 + 0.010 * every) * (0.62 + 0.45 * every) + exp(-abs(ring) * 9.0) * 0.17) * lit;
        glass += tint * line(front, 0.005) * 0.10 * side;
        glass += tint * run * (0.05 + 0.20 * side * side);
        // the shine of the glass, above
        // (no pow: of a number below zero it is anything, by the card)
        float lower = (s + 0.80) / 0.045, upper = (s - 0.90) / 0.030;
        glass += vec3(0.80, 0.86, 1.0) * exp(-lower * lower) * 0.13;
        glass += vec3(0.80, 0.86, 1.0) * exp(-upper * upper) * 0.06;
        c = glass;
    }
    // the rim of the tube and the lips of the mouths
    vec3 bright = mix(tint, vec3(1.0), 0.45);
    c = mix(c, bright * (0.80 + 0.5 * wave(p.x)), line(edge, 0.016) * step(lipNear, 0.0));
    if (side < 1.0) {
        c = mix(c, bright, line(lipNear / slope, 0.022));
        c += bright * exp(-abs(lipNear) / slope * 5.0) * 0.30;
        c = mix(c, bright * 0.6, line(lipFar / slope, 0.012) * 0.7);
    }

    // the way through it: glass plates, a rail of light on each side
    vec2 out_ = vec2(max(-7.5 - p.x, p.x - WORMHOLE - 7.5), abs(p.y) - 2.5);
    float over = max(out_.x, out_.y);
    if (over < 0.0) {
        vec2 plate = abs(fract(p) - 0.5); // 0 on a seam
        vec2 inPlate = fract(p + 0.5);
        float seam = min(plate.x, plate.y);
        float run = wave(p.x);
        vec3 way = c * 0.42 + vec3(0.040, 0.036, 0.078) + tint * 0.018;
        way += vec3(0.75, 0.80, 1.0) * 0.022 * (1.0 - inPlate.y) * (1.0 - inPlate.x * 0.5);          // each plate catches the light above
        way += vec3(0.80, 0.86, 1.0) * 0.030 * smoothstep(0.55, 1.0, sin(p.x * 0.55 + p.y * 0.9 - u_Time * 0.35)); // a slow shine over all
        way *= 1.0 - 0.45 * line(seam, 0.010);
        way += tint * 0.10 * line(seam - 0.030, 0.004);
        way += tint * run * (0.035 + 0.10 * smoothstep(1.2, 2.5, abs(p.y)));
        // the light of the portals on it
        float stop = floor(p.x / 2.0 + 0.5), odd = mod(stop, 2.0);
        for (int i = -1; i <= 1; i++) {
            float n = stop + float(i);
            if (n > -0.5 && n < WORMHOLE / 2.0 + 0.5) {
                vec2 d = p - vec2(n * 2.0, mod(n, 2.0) < 0.5 ? -2.0 : 2.0);
                float step_ = n - floor(n / 11.0);
                vec3 own = mod(n, 11.0) > 9.5 ? vec3(0.60, 0.40, 1.0) : step_ < 26.5 ? vec3(0.30, 0.95, 0.30) : step_ < 53.5 ? vec3(0.62, 0.30, 1.0) : vec3(1.0, 0.24, 0.22);
                way += own * exp(-dot(d, d) * 1.5) * 0.36;
            }
        }
        c = way;
    }
    float rail = abs(over);
    float dash = 0.5 + 0.5 * sin((p.x - u_Time * 1.6) * 3.14159); // it runs forward too
    c = mix(c, bright * (0.62 + 0.38 * dash + 0.5 * wave(p.x)), line(rail, 0.018));
    c += tint * exp(-rail * 7.0) * (0.20 + 0.12 * dash + 0.4 * wave(p.x));
    return c;
}
#endif

void main()
{
    // tile x, y of the map is drawn at x - 1 - (the frame's first one)
    vec2 first = vec2(u_MapGlobalCoord.x, -u_MapGlobalCoord.y) * DIM.y;
    hole = HOLE - 0.5 - first;
    vec2 p = vec2(v_TexCoord.x, 1.0 - v_TexCoord.y) * DIM - hole;
    vec2 shade = vec2(1.0, 0.0);
    if (u_Opacity < 1.0)
        p = through(p, shade);
#if defined(TEMPLE)
    vec3 c = town(p);
#elif defined(WORMHOLE)
    // how much of this pixel is the drawing's, and what stands before it
    vec2 at = (p + hole) * SIDE - 0.5, first_ = floor(at), f = at - first_;
    vec4 thing = vec4(0.0);
    for (int i = 0; i < 4; i++) {
        vec2 corner = vec2(mod(float(i), 2.0), floor(float(i) / 2.0));
        vec3 one = pick((first_ + corner + 0.5) / (DIM * SIDE));
        vec2 w = mix(1.0 - f, f, corner);
        thing += vec4(one, 1.0) * w.x * w.y * (1.0 - key(one));
    }
    vec3 c = tunnel(p);
    if (abs(p.y) < 4.6 && p.x > -8.5 && p.x < WORMHOLE + 8.5)
        c = mix(c, thing.rgb / max(thing.a, 0.001), smoothstep(0.30, 0.70, thing.a));
#else
    float r = length(p);
    vec2 out_ = p / max(r, 0.001);
    float far = smoothstep(4.5, 7.0, r); // the hole's own place stays clean

    // the ripple
    float front = FROM * (1.0 - fract(u_Time / EVERY));
    float d = r - front;
    float ripple = exp(-d * d * 5.0);
    vec2 q = p + out_ * ripple * 0.17 * far;

    // behind it lines that jump, and far fewer at any other time
    float beat = floor(u_Time * 12.0);
    float behind = step(0.0, d) * exp(-d * 0.55);
    float torn = step(hash(vec2(floor(p.x / 3.0) + beat * 0.37, floor(p.y * 4.0) - beat)), (0.002 + 0.14 * behind) * far);
    q.x += torn * (hash(vec2(floor(p.y * 4.0), beat)) - 0.5) * 0.7;
    vec3 c = sharp(q);
    float split = (0.05 * ripple + 0.09 * torn) * far;
    if (split > 0.004) {
        c.r = town(q + vec2(split, 0.0)).r;
        c.b = town(q - vec2(split, 0.0)).b;
    }

    // what keeps its colour
    float top = max(c.r, max(c.g, c.b)), low = min(c.r, min(c.g, c.b));
    float own = smoothstep(0.38, 0.62, top - low) * smoothstep(0.45, 0.75, top);

    // the cold light
    float l = light(c);
    vec3 cold = mix(vec3(l), c, 0.50) * vec3(0.80, 0.86, 1.04);
    cold = mix(cold, cold * cold * 1.25, 0.35);
    c = mix(cold, c, max(own, 1.0 - far));

    // where the walls wear thin
    vec2 block = floor(p * 4.0) / 4.0;
    float thin = noise(block * 0.42 + vec2(u_Time * 0.05, -u_Time * 0.035)) + (hash(block + floor(u_Time * 3.0)) - 0.5) * 0.08;
    thin = step(0.90 - 0.10 * behind, thin) * smoothstep(8.0, 9.0, r) * (1.0 - own);
    // never where the player stands and looks
    vec2 me = vec2(u_MapCenterCoord.x, 1.0 - u_MapCenterCoord.y) * DIM - hole;
    thin *= step(2.5, length(block - me));
    if (thin > 0.0) {
        float edge = abs(l - light(town(q + vec2(0.07, 0.0)))) + abs(l - light(town(q + vec2(0.0, 0.07))));
        vec2 grid = abs(fract(p + 0.5) - 0.5);
        float line = 1.0 - smoothstep(0.02, 0.045, min(grid.x, grid.y));
        c = vec3(0.030, 0.022, 0.060) + c * 0.16 + vec3(0.62, 0.55, 1.0) * (edge * 1.1 + line * 0.16);
    }

    // the hole itself: a black circle, a thin ring of light and a fainter one,
    // a breath of violet that turns round it
    if (r < 2.0) {
        float around = atan(p.y, p.x), spin = u_Time * 0.9;
        float lean = 0.5 + 0.5 * cos(around - spin), arm = 0.5 + 0.5 * cos(2.0 * (around + 1.7 * log(max(r, 0.5)) - spin));
        float halo = pow(clamp((2.65 - r) / 1.35, 0.0, 1.0), 2.1) * (0.55 + 0.45 * arm) * (0.7 + 0.3 * lean);
        vec3 own_ = vec3(0.024, 0.016, 0.043) + vec3(0.47, 0.243, 0.804) * halo;
        float ring = (1.0 - smoothstep(0.028, 0.050, abs(r - 1.352))) * (0.74 + 0.26 * lean);
        float faint = (1.0 - smoothstep(0.008, 0.028, abs(r - 1.490))) * 0.42 * (0.72 + 0.28 * lean);
        own_ = mix(own_, vec3(0.965, 0.91, 1.0), max(ring, faint));
        own_ = mix(vec3(0.006, 0.004, 0.012), own_, smoothstep(1.300, 1.322, r));
        // deep in it the temple, where it leads: small, bent as by a lens, lost
        // in the black well before the ring; it gives way a little to who walks
        // round it, as what is behind a window
        if (r < 1.0) {
            vec2 there = p * (2.75 + 0.95 * r * r) * (1.0 + 0.015 * sin(u_Time * 0.55)) - clamp(me, -9.0, 9.0) * 0.05;
            there += out_ * 0.05 * sin(r * 11.0 - u_Time * 1.7);
            own_ = mix(own_, texture2D(u_Tex1, there / 8.0 + 0.5).rgb * 0.94, 1.0 - smoothstep(0.52, 1.0, r));
        }
        c = mix(own_, c, smoothstep(1.72, 2.0, r));
    }

    // the ripple's own faint light, and the ash
    c += vec3(0.30, 0.24, 0.52) * ripple * 0.30 * far;
    c += vec3(0.80, 0.84, 1.0) * (ash(p, 1.7, 0.0) * 0.55 + ash(p * 1.35, 2.3, 21.0) * 0.35) * smoothstep(1.6, 4.0, r);

#endif
    gl_FragColor = vec4(c * shade.x + vec3(0.90, 0.82, 1.0) * shade.y, 1.0);
}
