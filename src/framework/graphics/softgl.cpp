/*
 * Copyright (c) 2010-2026 OTClient <https://github.com/edubart/otclient>
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in
 * all copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
 * THE SOFTWARE.
 */

#include "glutil.h"
#include "softgl.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

// A pixel is a uint32_t with R in its lowest byte and A in its highest, as the
// images are in memory. Several of its colours are worked on at once, each in 16
// bits of a wider number, so no instruction newer than the computers this is for
// is needed (nor, in the browser, WebAssembly's SIMD, which some of them lack).

bool SoftGL::on = false;

namespace
{
constexpr int MAX_SIDE = 8192;
constexpr int UNITS = 4;
// a number given back waits behind so many others before it is given again: the
// painter remembers the last one it used and does not look at what it is
constexpr size_t NUMBERS_WAIT = 1024;
constexpr uint32_t COLOUR = 0x00FFFFFF, ALPHA = 0xFF000000, RED_BLUE = 0x00FF00FF;

struct Level
{
    int w{ 0 }, h{ 0 };
    uint32_t* px{ nullptr };
};

size_t held = 0;

void drop(Level& level)
{
    held -= static_cast<size_t>(level.w) * level.h * 4;
    std::free(level.px);
    level = {};
}

void make(Level& level, const int w, const int h, const bool empty)
{
    if (level.w != w || level.h != h || !level.px) {
        drop(level);
        if (w <= 0 || h <= 0)
            return;
        const auto pixels = static_cast<size_t>(w) * h;
        level.px = static_cast<uint32_t*>(empty ? std::calloc(pixels, 4) : std::malloc(pixels * 4));
        if (!level.px)
            return;
        level.w = w;
        level.h = h;
        held += pixels * 4;
    } else if (empty)
        std::memset(level.px, 0, static_cast<size_t>(w) * h * 4);
}

struct Picture
{
    Level whole;
    std::vector<Level> smaller; // a half, a quarter, ... (generateMipmap)
    bool smooth{ true }; // GL_LINEAR
    bool mipmapped{ false }; // its filter looks at `smaller`
    bool repeat{ true };

    void dropSmaller()
    {
        for (auto& level : smaller)
            drop(level);
        smaller.clear();
    }
};

// things by number, as OpenGL gives them out: 0 is none
template<class T>
struct Numbered
{
    std::vector<T*> all{ nullptr };
    std::deque<uint32_t> free;

    uint32_t add()
    {
        uint32_t id;
        if (free.size() > NUMBERS_WAIT) {
            id = free.front();
            free.pop_front();
        } else {
            id = static_cast<uint32_t>(all.size());
            all.emplace_back(nullptr);
        }
        all[id] = new T;
        return id;
    }

    T* get(const uint32_t id) const { return id < all.size() ? all[id] : nullptr; }

    void remove(const uint32_t id)
    {
        if (id == 0 || !get(id))
            return;
        delete all[id];
        all[id] = nullptr;
        free.emplace_back(id);
    }
};

struct Frame { uint32_t texture{ 0 }; };
struct Source { bool fragment{ false }; std::string text; };

enum class Paint : uint8_t
{
    PICTURE, // the texture's pixel, times the colour
    COLOUR, // the colour alone
    REPLACE, // the colour wherever the texture has something
};

// A shader of the modules may say, in a comment, what the light mode does in its
// place; of one that says nothing, the picture is drawn as it is.
//   softColors: the colours it makes, twelve numbers: red, green and blue, each from
// the picture's red, green, blue and a number added (1 is the whole colour).
//   softGround: for the map, where a shader draws the floor of a place and the map has
// one flat colour. There a picture of that floor, made before, is laid (u_Tex1).
// Eight numbers: the flat colour (0 to 255 each), how many of the map's pixels a tile
// has, and which tiles the picture has: the first one's x and y, how many each way.
struct Ground { float red{ 0 }, green{ 0 }, blue{ 0 }, tile{ 0 }, x{ 0 }, y{ 0 }, across{ 0 }, down{ 0 }; };

struct Program
{
    Paint paint{ Paint::PICTURE };
    bool faded{ true }; // it looks at the opacity
    bool recoloured{ false };
    float recolour[12]{}; // r, g, b from r, g, b, 1
    bool grounded{ false };
    Ground ground;
    std::vector<uint32_t> sources;

    float transform[9]{}, projection[9]{}, texture[9]{};
    float colour[4]{ 1.f, 1.f, 1.f, 1.f };
    float opacity{ 1.f };
    float mapPlace[2]{};
};

enum Location { TRANSFORM, PROJECTION, TEXTURE, COLOR_, OPACITY, MAP_PLACE, LOCATIONS };
constexpr std::string_view LOCATION_NAMES[LOCATIONS] = { "u_TransformMatrix", "u_ProjectionMatrix", "u_TextureMatrix", "u_Color", "u_Opacity", "u_MapGlobalCoord" };

struct Area
{
    int left{ 0 }, bottom{ 0 }, right{ 0 }, top{ 0 }; // the last two are out of it

    void cut(const Area& with)
    {
        left = std::max(left, with.left);
        bottom = std::max(bottom, with.bottom);
        right = std::min(right, with.right);
        top = std::min(top, with.top);
    }
    bool empty() const { return left >= right || bottom >= top; }
};

struct Blend
{
    bool on{ false };
    GLenum srcColour{ GL_ONE }, dstColour{ GL_ZERO }, srcAlpha{ GL_ONE }, dstAlpha{ GL_ZERO };
    GLenum equation{ GL_FUNC_ADD };

    bool is(const GLenum sc, const GLenum dc, const GLenum sa, const GLenum da) const { return srcColour == sc && dstColour == dc && srcAlpha == sa && dstAlpha == da; }
};

struct Array
{
    bool on{ false };
    const float* values{ nullptr };
};

Numbered<Picture> textures;
Numbered<Frame> frames;
Numbered<Program> programs;
Numbered<Source> shaders;

Level window;
bool touched = false;

uint32_t bound[UNITS]{};
uint32_t unit = 0;
uint32_t boundFrame = 0;
Program* program = nullptr;
Array arrays[2];
Blend blend;
bool scissorOn = false, alphaOn = true;
Area scissorArea, viewportArea;
uint32_t emptyColour = 0;
float lineWide = 1.f;

Picture* boundPicture() { return textures.get(bound[unit]); }

// The window shows no alpha: its picture keeps the whole one it was made with
bool writesAlpha() { return alphaOn && boundFrame != 0; }

Level* target()
{
    if (boundFrame == 0) {
        touched = true;
        return &window;
    }
    const auto* frame = frames.get(boundFrame);
    auto* picture = frame ? textures.get(frame->texture) : nullptr;
    return picture ? &picture->whole : nullptr;
}

// ------------------------------------------------- one line of pixels

uint32_t whole(const float value) { return static_cast<uint32_t>(std::clamp(value, 0.f, 1.f) * 255.f + 0.5f); }
uint32_t pack(const uint32_t r, const uint32_t g, const uint32_t b, const uint32_t a) { return r | g << 8 | b << 16 | a << 24; }

uint32_t by255(const uint32_t value) // of a product of two bytes
{
    const uint32_t t = value + 128;
    return (t + (t >> 8)) >> 8;
}

// a colour over another, by its alpha (glBlendFuncSeparate(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_ONE, GL_ONE))
template<bool WITH_ALPHA>
inline uint32_t over(const uint32_t d, const uint32_t s)
{
    const uint32_t a = s >> 24, rest = 255 - a;
    uint32_t rb = (s & RED_BLUE) * a + (d & RED_BLUE) * rest + 0x00800080;
    rb = ((rb + ((rb >> 8) & RED_BLUE)) >> 8) & RED_BLUE;
    uint32_t g = ((s >> 8) & 0xFF) * a + ((d >> 8) & 0xFF) * rest + 128;
    g = ((g + (g >> 8)) >> 8) & 0xFF;
    const uint32_t alpha = WITH_ALPHA ? std::min(a + (d >> 24), 255u) << 24 : d & ALPHA;
    return rb | g << 8 | alpha;
}

// what most pixels are of: nothing, or whole
template<bool WITH_ALPHA>
void overLine(uint32_t* __restrict d, const uint32_t* __restrict s, const int n)
{
    constexpr uint64_t ALPHAS = 0xFF000000FF000000ull;
    int i = 0;
    for (; i + 1 < n; i += 2) {
        uint64_t two;
        std::memcpy(&two, s + i, 8);
        const uint64_t alphas = two & ALPHAS;
        if (alphas == 0)
            continue;
        if (alphas == ALPHAS) {
            if constexpr (!WITH_ALPHA) {
                uint64_t under;
                std::memcpy(&under, d + i, 8);
                two = (two & ~ALPHAS) | (under & ALPHAS);
            }
            std::memcpy(d + i, &two, 8);
            continue;
        }
        d[i] = over<WITH_ALPHA>(d[i], s[i]);
        d[i + 1] = over<WITH_ALPHA>(d[i + 1], s[i + 1]);
    }
    if (i < n)
        d[i] = over<WITH_ALPHA>(d[i], s[i]);
}

template<bool WITH_ALPHA>
void copyLine(uint32_t* __restrict d, const uint32_t* __restrict s, const int n)
{
    if constexpr (WITH_ALPHA)
        std::memcpy(d, s, static_cast<size_t>(n) * 4);
    else for (int i = 0; i < n; ++i)
        d[i] = (s[i] & COLOUR) | (d[i] & ALPHA);
}

uint32_t factor(const GLenum how, const int shift, const uint32_t s, const uint32_t d)
{
    switch (how) {
        case GL_ONE: return 255;
        case GL_SRC_COLOR: return s >> shift & 0xFF;
        case GL_ONE_MINUS_SRC_COLOR: return 255 - (s >> shift & 0xFF);
        case GL_DST_COLOR: return d >> shift & 0xFF;
        case GL_ONE_MINUS_DST_COLOR: return 255 - (d >> shift & 0xFF);
        case GL_SRC_ALPHA: return s >> 24;
        case GL_ONE_MINUS_SRC_ALPHA: return 255 - (s >> 24);
        case GL_DST_ALPHA: return d >> 24;
        case GL_ONE_MINUS_DST_ALPHA: return 255 - (d >> 24);
        default: return 0;
    }
}

uint32_t join(const uint32_t s, const uint32_t d, const uint32_t fs, const uint32_t fd)
{
    switch (blend.equation) {
        case GL_MAX: return std::max(s, d);
        case GL_MIN: return std::min(s, d);
        case GL_FUNC_SUBTRACT: return by255(static_cast<uint32_t>(std::max<int>(0, static_cast<int>(s * fs) - static_cast<int>(d * fd))));
        case GL_FUNC_REVERSE_SUBTRACT: return by255(static_cast<uint32_t>(std::max<int>(0, static_cast<int>(d * fd) - static_cast<int>(s * fs))));
        default: return std::min(by255(std::min(s * fs + d * fd, 65025u)), 255u);
    }
}

// any of the other ways to lay one over the other (outfit masks, lights, glows)
void joinLine(uint32_t* __restrict d, const uint32_t* __restrict s, const int n)
{
    const bool alphas = writesAlpha();
    // an empty pixel leaves what is there
    const bool skips = blend.equation == GL_FUNC_ADD && (blend.dstColour == GL_ONE || blend.dstColour == GL_ONE_MINUS_SRC_ALPHA || blend.dstColour == GL_ONE_MINUS_SRC_COLOR)
        && (blend.dstAlpha == GL_ONE || blend.dstAlpha == GL_ONE_MINUS_SRC_ALPHA || blend.dstAlpha == GL_ONE_MINUS_SRC_COLOR);
    for (int i = 0; i < n; ++i) {
        const uint32_t from = s[i], under = d[i];
        if (from == 0 && skips)
            continue;
        uint32_t out = 0;
        for (int shift = 0; shift < 24; shift += 8)
            out |= join(from >> shift & 0xFF, under >> shift & 0xFF, factor(blend.srcColour, shift, from, under), factor(blend.dstColour, shift, from, under)) << shift;
        if (alphas)
            out |= join(from >> 24, under >> 24, factor(blend.srcAlpha, 24, from, under), factor(blend.dstAlpha, 24, from, under)) << 24;
        else
            out |= under & ALPHA;
        d[i] = out;
    }
}

// The colours of the outfits and the light over the map (glBlendFunc(GL_DST_COLOR,
// GL_ONE_MINUS_SRC_ALPHA)): what is there times the source. Its alpha stays as it is.
void multiplyLine(uint32_t* __restrict d, const uint32_t* __restrict s, const int n)
{
    for (int i = 0; i < n; ++i) {
        const uint32_t by = s[i], under = d[i];
        if (by == 0 || by == 0xFFFFFFFF)
            continue;
        const uint32_t rest = 255 - (by >> 24);
        const auto part = [&](const int shift) { return by255(std::min((under >> shift & 0xFF) * ((by >> shift & 0xFF) + rest), 65025u)); };
        d[i] = pack(part(0), part(8), part(16), under >> 24);
    }
}

using Line = void (*)(uint32_t* __restrict, const uint32_t* __restrict, int);
const Line COPY = copyLine<true>, COPY_COLOURS = copyLine<false>, OVER = overLine<true>, OVER_COLOURS = overLine<false>;

Line lineFor()
{
    const bool alphas = writesAlpha();
    if (!blend.on || (blend.equation == GL_FUNC_ADD && blend.is(GL_ONE, GL_ZERO, GL_ONE, GL_ZERO)))
        return alphas ? COPY : COPY_COLOURS;
    if (blend.equation == GL_FUNC_ADD && blend.is(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_ONE, GL_ONE))
        return alphas ? OVER : OVER_COLOURS;
    if (blend.equation == GL_FUNC_ADD && blend.is(GL_DST_COLOR, GL_ONE_MINUS_SRC_ALPHA, GL_DST_COLOR, GL_ONE_MINUS_SRC_ALPHA))
        return multiplyLine;
    return joinLine;
}

// ------------------------------------------------- the colour of a source

struct Shade
{
    enum How : uint8_t { NONE, FADE, TINT, REPLACE, RECOLOUR } how{ NONE };
    uint32_t r{ 0 }, g{ 0 }, b{ 0 }, a{ 0 }; // 65536 is 1
    uint32_t colour{ 0 }; // for a rectangle of one colour
    int32_t m[12]{};
};

Shade shadeFor(const Program& by)
{
    Shade shade;
    const float opacity = by.faded ? by.opacity : 1.f;
    const float alpha = by.colour[3] * opacity;
    shade.colour = pack(whole(by.colour[0]), whole(by.colour[1]), whole(by.colour[2]), whole(alpha));
    if (by.paint == Paint::REPLACE) {
        shade.how = Shade::REPLACE;
        return shade;
    }
    const auto times = [](const float value) { return static_cast<uint32_t>(std::clamp(value, 0.f, 1.f) * 65536.f + 0.5f); };
    shade.r = times(by.colour[0]);
    shade.g = times(by.colour[1]);
    shade.b = times(by.colour[2]);
    shade.a = times(alpha);
    if (by.recoloured) {
        shade.how = Shade::RECOLOUR;
        for (int row = 0; row < 3; ++row) {
            for (int i = 0; i < 4; ++i)
                shade.m[row * 4 + i] = static_cast<int32_t>(std::lround(by.recolour[row * 4 + i] * by.colour[row] * (i == 3 ? 255.f : 1.f) * 4096.f));
        }
    } else if (shade.r < 65536 || shade.g < 65536 || shade.b < 65536)
        shade.how = Shade::TINT;
    else if (shade.a < 65536)
        shade.how = Shade::FADE;
    return shade;
}

void shadeLine(uint32_t* __restrict out, const uint32_t* __restrict s, const int n, const Shade& shade)
{
    constexpr uint32_t HALF = 32768;
    switch (shade.how) {
        case Shade::FADE:
            for (int i = 0; i < n; ++i)
                out[i] = (s[i] & COLOUR) | ((s[i] >> 24) * shade.a + HALF) >> 16 << 24;
            break;
        case Shade::TINT:
            for (int i = 0; i < n; ++i) {
                const uint32_t p = s[i];
                out[i] = p == 0 ? 0 : pack(((p & 0xFF) * shade.r + HALF) >> 16, ((p >> 8 & 0xFF) * shade.g + HALF) >> 16, ((p >> 16 & 0xFF) * shade.b + HALF) >> 16, ((p >> 24) * shade.a + HALF) >> 16);
            }
            break;
        case Shade::REPLACE:
            for (int i = 0; i < n; ++i)
                out[i] = s[i] >> 24 > 2 ? shade.colour : 0; // (a > 0.01 in its source)
            break;
        case Shade::RECOLOUR:
            for (int i = 0; i < n; ++i) {
                const uint32_t p = s[i];
                if (p >> 24 == 0) {
                    out[i] = 0;
                    continue;
                }
                const auto r = static_cast<int32_t>(p & 0xFF), g = static_cast<int32_t>(p >> 8 & 0xFF), b = static_cast<int32_t>(p >> 16 & 0xFF);
                const auto row = [&](const int32_t* m) { return static_cast<uint32_t>(std::clamp((r * m[0] + g * m[1] + b * m[2] + m[3] + 2048) >> 12, 0, 255)); };
                out[i] = pack(row(shade.m), row(shade.m + 4), row(shade.m + 8), ((p >> 24) * shade.a + HALF) >> 16);
            }
            break;
        default:
            std::memcpy(out, s, static_cast<size_t>(n) * 4);
    }
}

// ------------------------------------------------- reading a picture

int within(const int i, const int size, const bool repeat)
{
    if (i >= 0 && i < size)
        return i;
    if (!repeat)
        return i < 0 ? 0 : size - 1;
    const int rest = i % size;
    return rest < 0 ? rest + size : rest;
}

// `part` of 256 of the way from one to the other, all four colours at once
uint32_t between(const uint32_t from, const uint32_t to, const uint32_t part)
{
    const uint32_t rest = 256 - part;
    const uint32_t rb = ((from & RED_BLUE) * rest + (to & RED_BLUE) * part + 0x00800080) >> 8 & RED_BLUE;
    const uint32_t ga = (from >> 8 & RED_BLUE) * rest + (to >> 8 & RED_BLUE) * part + 0x00800080;
    return rb | (ga & 0xFF00FF00);
}

void betweenLines(uint32_t* __restrict out, const uint32_t* __restrict from, const uint32_t* __restrict to, const int n, const uint32_t part)
{
    constexpr uint64_t EVEN = 0x00FF00FF00FF00FFull, HALF = 0x0080008000800080ull;
    const uint64_t rest = 256 - part;
    int i = 0;
    for (; i + 1 < n; i += 2) {
        uint64_t a, b;
        std::memcpy(&a, from + i, 8);
        std::memcpy(&b, to + i, 8);
        const uint64_t low = ((a & EVEN) * rest + (b & EVEN) * part + HALF) >> 8 & EVEN;
        const uint64_t high = ((a >> 8 & EVEN) * rest + (b >> 8 & EVEN) * part + HALF) & ~EVEN;
        a = low | high;
        std::memcpy(out + i, &a, 8);
    }
    if (i < n)
        out[i] = between(from[i], to[i], part);
}

// The lines of an upright rectangle, read from a picture that may be made larger
// or smaller. Its tables are kept from one rectangle to the next: no memory is
// asked for while drawing.
class Reader
{
public:
    // u and v: where the first pixel's middle is in the picture (in its pixels);
    // du and dv: how far from there to the next one
    void begin(const Level& level, const bool smooth, const bool repeat, const double u, const double v, const double du, const double dv, const int n)
    {
        m_level = level;
        m_repeat = repeat;
        m_v = smooth ? v - 0.5 : v;
        m_dv = dv;
        m_n = n;
        m_have[0] = m_have[1] = -1;

        const double at = smooth ? u - 0.5 : u, last = at + du * (n - 1);
        m_first = static_cast<int>(std::floor(smooth ? at + 1.0 / 512 : at));
        // each pixel of it once: nothing to work out, the line is read where it is
        m_straight = std::abs(du - 1.0) * n < 1.0 / 128 && m_first >= 0 && m_first + n <= level.w && (!smooth || std::abs(at - m_first) < 1.0 / 128);
        // (and no pixel lies between two lines)
        const double line = m_v - std::floor(m_v + 1.0 / 512);
        m_smooth = smooth && !(m_straight && std::abs(std::abs(dv) - 1.0) * level.h < 1.0 / 128 && std::abs(line) < 1.0 / 128);
        if (smooth && !m_smooth)
            m_v += 0.5;
        if (m_straight)
            return;

        if (m_left.size() < static_cast<size_t>(n)) {
            m_left.resize(n);
            m_right.resize(n);
            m_part.resize(n);
        }
        if (static_cast<size_t>(n) > m_out.size()) {
            m_out.resize(n);
            m_wide[0].resize(n);
            m_wide[1].resize(n);
        }
        const bool inside = std::min(at, last) >= 0 && std::max(at, last) + 1 < level.w;
        for (int i = 0; i < n; ++i) {
            const double here = at + du * i;
            int from = static_cast<int>(std::floor(here));
            if (smooth) {
                auto part = static_cast<uint32_t>((here - from) * 256 + 0.5);
                if (part == 256) {
                    part = 0;
                    ++from;
                }
                m_part[i] = static_cast<uint16_t>(part);
                m_right[i] = inside && from + 1 < level.w ? from + 1 : within(from + 1, level.w, repeat);
            }
            m_left[i] = inside ? from : within(from, level.w, repeat);
        }
    }

    const uint32_t* line(const int y)
    {
        const double at = m_v + m_dv * y;
        if (!m_smooth)
            return wide(static_cast<int>(std::floor(at)), false);

        int from = static_cast<int>(std::floor(at));
        auto part = static_cast<uint32_t>((at - from) * 256 + 0.5);
        if (part == 256) {
            part = 0;
            ++from;
        }
        const uint32_t* above = wide(from, true);
        if (part == 0)
            return above;
        const uint32_t* below = wide(from + 1, true);
        if (m_out.size() < static_cast<size_t>(m_n))
            m_out.resize(m_n);
        betweenLines(m_out.data(), above, below, m_n, part);
        return m_out.data();
    }

private:
    // a line of the picture as wide as the rectangle; the last two are remembered
    const uint32_t* wide(const int which, const bool smooth)
    {
        const int y = within(which, m_level.h, m_repeat);
        const uint32_t* from = m_level.px + static_cast<size_t>(y) * m_level.w;
        if (m_straight)
            return from + m_first;

        const int slot = y & 1;
        auto* out = m_wide[slot].data();
        if (m_have[slot] == y)
            return out;
        m_have[slot] = y;
        const int32_t* left = m_left.data();
        if (smooth) {
            const int32_t* right = m_right.data();
            const uint16_t* part = m_part.data();
            for (int i = 0; i < m_n; ++i)
                out[i] = between(from[left[i]], from[right[i]], part[i]);
        } else for (int i = 0; i < m_n; ++i)
            out[i] = from[left[i]];
        return out;
    }

    Level m_level;
    bool m_repeat{ false }, m_smooth{ false }, m_straight{ false };
    double m_v{ 0 }, m_dv{ 0 };
    int m_n{ 0 }, m_first{ 0 };
    int m_have[2]{ -1, -1 };
    std::vector<int32_t> m_left, m_right;
    std::vector<uint16_t> m_part;
    std::vector<uint32_t> m_out, m_wide[2];
};

// the floor a module's shader would have drawn (`Ground`), wherever the map has the flat colour
void layGround(Level& map, const Program& by, const Picture* picture)
{
    const auto& ground = by.ground;
    if (!picture || !picture->whole.px || ground.tile <= 0)
        return;
    const auto& from = picture->whole;
    // The map's picture begins with the tile after the one its shaders are told
    // (rift.frag). Where the floor's first pixel is on it, and which part of it is there:
    const int left = static_cast<int>(std::lround((ground.x - 1) * ground.tile - by.mapPlace[0] * map.h));
    const int top = static_cast<int>(std::lround((ground.y - 1) * ground.tile + by.mapPlace[1] * map.h));
    const int x = std::max(left, 0), y = std::max(top, 0);
    const int right = std::min(left + static_cast<int>(ground.across * ground.tile), map.w), bottom = std::min(top + static_cast<int>(ground.down * ground.tile), map.h);
    if (x >= right || y >= bottom)
        return;

    const uint32_t flat = pack(static_cast<uint32_t>(ground.red), static_cast<uint32_t>(ground.green), static_cast<uint32_t>(ground.blue), 0);
    const double du = from.w / (static_cast<double>(ground.across) * ground.tile), dv = from.h / (static_cast<double>(ground.down) * ground.tile);
    static Reader reader;
    reader.begin(from, true, false, (x - left + 0.5) * du, (y - top + 0.5) * dv, du, dv, right - x);
    for (int row = y; row < bottom; ++row) {
        uint32_t* d = map.px + static_cast<size_t>(map.h - 1 - row) * map.w + x; // (its highest line is the last one)
        const uint32_t* s = nullptr;
        for (int i = 0; i < right - x; ++i) {
            if ((d[i] & COLOUR) != flat)
                continue;
            if (!s)
                s = reader.line(row - y);
            d[i] = (s[i] & COLOUR) | (d[i] & ALPHA);
        }
    }
}

// ------------------------------------------------- drawing

struct Corner { double x, y, u, v; };

// what a call of drawArrays draws with
struct Pen
{
    Level* to{ nullptr };
    Area area;
    const Picture* picture{ nullptr }; // null: one colour
    Shade shade;
    Line line{ nullptr };

    void lay(const int x, const int y, const uint32_t* s, const int n)
    {
        uint32_t* d = to->px + static_cast<size_t>(y) * to->w + x;
        if (picture && shade.how != Shade::NONE) {
            shadeLine(scratch(n), s, n, shade);
            s = scratch(n);
        }
        line(d, s, n);
    }

    static uint32_t* scratch(const int n)
    {
        static std::vector<uint32_t> one;
        if (one.size() < static_cast<size_t>(n))
            one.resize(std::max(n, 2048));
        return one.data();
    }

    void rectangle(Corner a, Corner b);
    void triangle(const Corner& a, const Corner& b, const Corner& c);
};

int firstPixel(const double edge) { return static_cast<int>(std::ceil(edge - 0.5)); }

// how much smaller than itself a picture is drawn: from which of its halves
int levelFor(const Picture& picture, const double scale, double& part)
{
    part = 0;
    if (!picture.mipmapped || picture.smaller.empty() || scale <= 1.0)
        return 0;
    const double level = std::log2(scale);
    const int from = std::min<int>(static_cast<int>(level), static_cast<int>(picture.smaller.size()));
    if (picture.smooth)
        part = from < static_cast<int>(picture.smaller.size()) ? level - from : 0;
    return from;
}

const Level& levelOf(const Picture& picture, const int which) { return which == 0 ? picture.whole : picture.smaller[which - 1]; }

void Pen::rectangle(Corner a, Corner b)
{
    if (a.x > b.x) {
        std::swap(a.x, b.x);
        std::swap(a.u, b.u);
    }
    if (a.y > b.y) {
        std::swap(a.y, b.y);
        std::swap(a.v, b.v);
    }
    Area here{ firstPixel(a.x), firstPixel(a.y), firstPixel(b.x), firstPixel(b.y) };
    here.cut(area);
    if (here.empty())
        return;
    const int n = here.right - here.left;

    if (!picture) {
        const uint32_t colour = shade.colour, alpha = colour >> 24;
        const bool lays = line == OVER || line == OVER_COLOURS;
        if (lays && alpha == 0)
            return;
        const bool fills = line == COPY || line == COPY_COLOURS || (lays && alpha == 255);
        const bool keeps = line == COPY_COLOURS || line == OVER_COLOURS;
        uint32_t* row = scratch(n);
        if (!fills || keeps)
            std::fill_n(row, n, colour);
        for (int y = here.bottom; y < here.top; ++y) {
            uint32_t* d = to->px + static_cast<size_t>(y) * to->w + here.left;
            if (fills && !keeps)
                std::fill_n(d, n, colour);
            else
                line(d, row, n);
        }
        return;
    }

    const double du = (b.u - a.u) / (b.x - a.x), dv = (b.v - a.v) / (b.y - a.y);
    const double u = a.u + (here.left + 0.5 - a.x) * du, v = a.v + (here.bottom + 0.5 - a.y) * dv;
    double part;
    const int level = levelFor(*picture, std::max(std::abs(du), std::abs(dv)), part);

    static Reader reader, smaller;
    const auto read = [&](Reader& with, const int which) {
        const auto& from = levelOf(*picture, which);
        const double w = static_cast<double>(from.w) / picture->whole.w, h = static_cast<double>(from.h) / picture->whole.h;
        with.begin(from, picture->smooth, picture->repeat, u * w, v * h, du * w, dv * h, n);
    };
    read(reader, level);
    if (part * 256 >= 1) {
        static std::vector<uint32_t> mixed;
        if (mixed.size() < static_cast<size_t>(n))
            mixed.resize(n);
        read(smaller, level + 1);
        for (int y = here.bottom; y < here.top; ++y) {
            betweenLines(mixed.data(), reader.line(y - here.bottom), smaller.line(y - here.bottom), n, static_cast<uint32_t>(part * 256));
            lay(here.left, y, mixed.data(), n);
        }
        return;
    }
    for (int y = here.bottom; y < here.top; ++y)
        lay(here.left, y, reader.line(y - here.bottom), n);
}

// (a triangle's corners are in parts of a pixel)
constexpr int64_t ONE = 256;
int64_t inParts(const double value) { return static_cast<int64_t>(std::lround(std::clamp(value, -30000.0, 30000.0) * static_cast<double>(ONE))); }

// Anything that is not an upright rectangle: what is turned, the slices of the
// round clocks. A pixel is of the triangle its middle is in; on an edge between
// two, of one of them only.
void Pen::triangle(const Corner& a, const Corner& second, const Corner& third)
{
    int64_t x[3] = { inParts(a.x), inParts(second.x), inParts(third.x) }, y[3] = { inParts(a.y), inParts(second.y), inParts(third.y) };
    const int64_t twice = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]);
    if (twice == 0)
        return;
    if (twice < 0) {
        std::swap(x[1], x[2]);
        std::swap(y[1], y[2]);
    }

    Area here{ static_cast<int>(std::min({ x[0], x[1], x[2] }) / ONE) - 1, static_cast<int>(std::min({ y[0], y[1], y[2] }) / ONE) - 1,
               static_cast<int>(std::max({ x[0], x[1], x[2] }) / ONE) + 2, static_cast<int>(std::max({ y[0], y[1], y[2] }) / ONE) + 2 };
    here.cut(area);
    if (here.empty())
        return;

    double ux = 0, uy = 0, vx = 0, vy = 0;
    const Level* from = nullptr;
    double w = 1, h = 1;
    if (picture) {
        const double bx = second.x - a.x, by = second.y - a.y, cx = third.x - a.x, cy = third.y - a.y, whole = bx * cy - cx * by;
        if (whole == 0)
            return;
        ux = ((second.u - a.u) * cy - (third.u - a.u) * by) / whole;
        uy = ((third.u - a.u) * bx - (second.u - a.u) * cx) / whole;
        vx = ((second.v - a.v) * cy - (third.v - a.v) * by) / whole;
        vy = ((third.v - a.v) * bx - (second.v - a.v) * cx) / whole;
        double part;
        const int level = levelFor(*picture, std::max(std::hypot(ux, vx), std::hypot(uy, vy)), part);
        from = &levelOf(*picture, level);
        w = static_cast<double>(from->w) / picture->whole.w;
        h = static_cast<double>(from->h) / picture->whole.h;
    }

    static std::vector<uint32_t> read;
    if (read.size() < static_cast<size_t>(here.right - here.left))
        read.resize(std::max(here.right - here.left, 2048));
    if (!picture)
        std::fill_n(read.data(), here.right - here.left, shade.colour);

    for (int row = here.bottom; row < here.top; ++row) {
        const int64_t middle = row * ONE + ONE / 2;
        int64_t left = here.left, right = here.right - 1;
        for (int i = 0; i < 3; ++i) {
            const int next = (i + 1) % 3;
            const int64_t ex = x[next] - x[i], ey = y[next] - y[i];
            // inside where ex * (middle - y) - ey * (px - x) > 0, or 0 on its left and upper edges
            const int64_t edge = ex * (middle - y[i]) + ey * (x[i] - ONE / 2) - (ey < 0 || (ey == 0 && ex < 0) ? 0 : 1);
            const int64_t step = -ey * ONE;
            if (step == 0) {
                if (edge < 0)
                    right = left - 1;
            } else if (step > 0) { // from which pixel on
                const int64_t need = -edge;
                left = std::max(left, need > 0 ? (need + step - 1) / step : need / step);
            } else // up to which one
                right = std::min(right, edge >= 0 ? edge / -step : -((-edge - step - 1) / -step));
        }
        if (left > right)
            continue;
        const int n = static_cast<int>(right - left + 1);
        if (picture) {
            const double px = left + 0.5 - a.x, py = row + 0.5 - a.y, half = picture->smooth ? 0.5 : 0;
            double u = (a.u + px * ux + py * uy) * w - half, v = (a.v + px * vx + py * vy) * h - half;
            const double du = ux * w, dv = vx * h;
            for (int i = 0; i < n; ++i, u += du, v += dv) {
                const int s = static_cast<int>(std::floor(u)), t = static_cast<int>(std::floor(v));
                const auto* line = from->px + static_cast<size_t>(within(t, from->h, picture->repeat)) * from->w;
                const int s0 = within(s, from->w, picture->repeat);
                if (!picture->smooth) {
                    read[i] = line[s0];
                    continue;
                }
                const auto* below = from->px + static_cast<size_t>(within(t + 1, from->h, picture->repeat)) * from->w;
                const int s1 = within(s + 1, from->w, picture->repeat);
                const auto along = static_cast<uint32_t>((u - s) * 256), down = static_cast<uint32_t>((v - t) * 256);
                read[i] = between(between(line[s0], line[s1], along), between(below[s0], below[s1], along), down);
            }
        }
        lay(static_cast<int>(left), row, read.data(), n);
    }
}

// Where a program puts the arrays' numbers: in the pixels of what is drawn on, and of the picture
struct Places
{
    double x[3], y[3], u[3], v[3];

    Places(const Program& by, const Picture* picture)
    {
        const auto& t = by.transform;
        const auto& p = by.projection;
        const double halfW = (viewportArea.right - viewportArea.left) * 0.5, halfH = (viewportArea.top - viewportArea.bottom) * 0.5;
        for (int i = 0; i < 3; ++i) { // (their numbers go down the columns)
            const double tx = t[i * 3], ty = t[i * 3 + 1], tz = t[i * 3 + 2];
            x[i] = (p[0] * tx + p[3] * ty + p[6] * tz) * halfW + (i == 2 ? halfW + viewportArea.left : 0);
            y[i] = (p[1] * tx + p[4] * ty + p[7] * tz) * halfH + (i == 2 ? halfH + viewportArea.bottom : 0);
            u[i] = picture ? static_cast<double>(by.texture[i * 3]) * picture->whole.w : 0;
            v[i] = picture ? static_cast<double>(by.texture[i * 3 + 1]) * picture->whole.h : 0;
        }
    }

    bool upright() const { return x[1] == 0 && y[0] == 0; }

    Corner corner(const float* at, const float* in) const
    {
        Corner c{ x[0] * at[0] + x[1] * at[1] + x[2], y[0] * at[0] + y[1] * at[1] + y[2], 0, 0 };
        if (in) {
            c.u = u[0] * in[0] + u[1] * in[1] + u[2];
            c.v = v[0] * in[0] + v[1] * in[1] + v[2];
        }
        return c;
    }
};

// the two triangles CoordsBuffer makes of a rectangle, in its order
bool isRectangle(const float* p)
{
    return p[1] == p[3] && p[0] == p[4] && p[6] == p[4] && p[7] == p[5] && p[8] == p[2] && p[9] == p[3] && p[10] == p[2] && p[11] == p[5];
}

// so many numbers after `name`; false: there are not
bool readNumbers(const std::string& text, const std::string_view name, float* values, const int count)
{
    const auto at = text.find(name);
    if (at == std::string::npos)
        return false;
    const char* p = text.c_str() + at + name.size();
    for (int i = 0; i < count; ++i) {
        // (not strtof: it goes by the computer's decimal separator)
        while (*p == ' ' || *p == ',')
            ++p;
        const bool less = *p == '-';
        if (less)
            ++p;
        double number = 0, digit = 1;
        bool after = false, any = false;
        for (; (*p >= '0' && *p <= '9') || (*p == '.' && !after); ++p) {
            if (*p == '.') {
                after = true;
                continue;
            }
            any = true;
            number = number * 10 + (*p - '0');
            if (after)
                digit *= 10;
        }
        if (!any)
            return false;
        values[i] = static_cast<float>((less ? -number : number) / digit);
    }
    return true;
}
}

// ------------------------------------------------- the window's picture

void SoftGL::resize(const int width, const int height)
{
    if (window.w == width && window.h == height)
        return;
    make(window, std::clamp(width, 1, MAX_SIDE), std::clamp(height, 1, MAX_SIDE), false);
    if (window.px)
        std::fill_n(window.px, static_cast<size_t>(window.w) * window.h, ALPHA);
    touched = true;
}

const uint32_t* SoftGL::picture() { return window.px; }
int SoftGL::width() { return window.w; }
int SoftGL::height() { return window.h; }
size_t SoftGL::memory() { return held; }

bool SoftGL::takeTouched()
{
    const bool was = touched;
    touched = false;
    return was;
}

// ------------------------------------------------- OpenGL

void SoftGL::drawArrays(const uint32_t mode, const int first, const int count)
{
    if (!program || !arrays[0].on || !arrays[0].values || count < 2)
        return;

    static Pen pen;
    pen.to = target();
    if (!pen.to || !pen.to->px)
        return;
    pen.area = viewportArea;
    pen.area.cut({ 0, 0, pen.to->w, pen.to->h });
    if (scissorOn)
        pen.area.cut(scissorArea);
    if (pen.area.empty())
        return;

    pen.picture = nullptr;
    if (program->paint != Paint::COLOUR && arrays[1].on) {
        auto* picture = textures.get(bound[0]);
        if (!picture || !picture->whole.px || &picture->whole == pen.to)
            return;
        if (program->grounded)
            layGround(picture->whole, *program, textures.get(bound[1]));
        pen.picture = picture;
    }
    pen.shade = shadeFor(*program);
    if (pen.shade.a == 0 && blend.on && pen.picture && blend.srcColour == GL_SRC_ALPHA)
        return;
    pen.line = lineFor();

    const Places places(*program, pen.picture);
    const float* at = arrays[0].values + static_cast<size_t>(first) * 2;
    const float* in = pen.picture ? arrays[1].values + static_cast<size_t>(first) * 2 : nullptr;
    const auto corner = [&](const int i) { return places.corner(at + i * 2, in ? in + i * 2 : nullptr); };

    if (mode == GL_LINE_STRIP) {
        for (int i = 0; i + 1 < count; ++i) {
            const auto a = corner(i), b = corner(i + 1);
            const double long_ = std::hypot(b.x - a.x, b.y - a.y);
            if (long_ == 0)
                continue;
            const double sx = -(b.y - a.y) / long_ * lineWide / 2, sy = (b.x - a.x) / long_ * lineWide / 2;
            const Corner one{ a.x + sx, a.y + sy, 0, 0 }, two{ a.x - sx, a.y - sy, 0, 0 }, three{ b.x + sx, b.y + sy, 0, 0 }, four{ b.x - sx, b.y - sy, 0, 0 };
            pen.triangle(one, two, three);
            pen.triangle(three, two, four);
        }
        return;
    }

    const bool upright = places.upright();
    if (mode == GL_TRIANGLE_STRIP) {
        if (count == 6 && upright && isRectangle(at) && (!in || isRectangle(in))) {
            pen.rectangle(corner(0), corner(5));
            return;
        }
        for (int i = 0; i + 2 < count; ++i)
            pen.triangle(corner(i), corner(i + 1), corner(i + 2));
        return;
    }

    for (int i = 0; i + 2 < count;) {
        if (i + 5 < count && upright && isRectangle(at + i * 2) && (!in || isRectangle(in + i * 2))) {
            pen.rectangle(corner(i), corner(i + 5));
            i += 6;
        } else {
            pen.triangle(corner(i), corner(i + 1), corner(i + 2));
            i += 3;
        }
    }
}

void SoftGL::clear(uint32_t)
{
    const auto* to = target();
    if (!to || !to->px)
        return;
    Area area{ 0, 0, to->w, to->h };
    if (scissorOn)
        area.cut(scissorArea);
    if (area.empty())
        return;
    for (int y = area.bottom; y < area.top; ++y) {
        uint32_t* d = to->px + static_cast<size_t>(y) * to->w;
        if (writesAlpha())
            std::fill(d + area.left, d + area.right, emptyColour);
        else for (int x = area.left; x < area.right; ++x)
            d[x] = (emptyColour & COLOUR) | (d[x] & ALPHA);
    }
}

void SoftGL::clearColor(const float r, const float g, const float b, const float a) { emptyColour = pack(whole(r), whole(g), whole(b), whole(a)); }
void SoftGL::colorMask(uint8_t, uint8_t, uint8_t, const uint8_t a) { alphaOn = a != 0; }
void SoftGL::lineWidth(const float width) { lineWide = width; }

void SoftGL::enable(const uint32_t what)
{
    if (what == GL_BLEND) blend.on = true;
    else if (what == GL_SCISSOR_TEST) scissorOn = true;
}

void SoftGL::disable(const uint32_t what)
{
    if (what == GL_BLEND) blend.on = false;
    else if (what == GL_SCISSOR_TEST) scissorOn = false;
}

void SoftGL::blendEquation(const uint32_t mode) { blend.equation = mode; }
void SoftGL::blendFunc(const uint32_t src, const uint32_t dst) { blendFuncSeparate(src, dst, src, dst); }
void SoftGL::blendFuncSeparate(const uint32_t srcColor, const uint32_t dstColor, const uint32_t srcAlpha, const uint32_t dstAlpha)
{
    blend.srcColour = srcColor;
    blend.dstColour = dstColor;
    blend.srcAlpha = srcAlpha;
    blend.dstAlpha = dstAlpha;
}

void SoftGL::scissor(const int x, const int y, const int width, const int height) { scissorArea = { x, y, x + width, y + height }; }
void SoftGL::viewport(const int x, const int y, const int width, const int height) { viewportArea = { x, y, x + width, y + height }; }

void SoftGL::activeTexture(const uint32_t which) { unit = std::min<uint32_t>(which - GL_TEXTURE0, UNITS - 1); }
void SoftGL::bindTexture(uint32_t, const uint32_t id) { bound[unit] = id; }

void SoftGL::genTextures(const int count, uint32_t* ids)
{
    for (int i = 0; i < count; ++i)
        ids[i] = textures.add();
}

void SoftGL::deleteTextures(const int count, const uint32_t* ids)
{
    for (int i = 0; i < count; ++i) {
        if (auto* picture = textures.get(ids[i])) {
            drop(picture->whole);
            picture->dropSmaller();
            textures.remove(ids[i]);
        }
    }
}

void SoftGL::texImage2D(uint32_t, const int level, int, const int width, const int height, int, const uint32_t format, uint32_t, const void* pixels)
{
    auto* picture = boundPicture();
    if (!picture || width > MAX_SIDE || height > MAX_SIDE)
        return;

    Level* to = &picture->whole;
    if (level == 0)
        picture->dropSmaller();
    else {
        if (picture->smaller.size() < static_cast<size_t>(level))
            picture->smaller.resize(level);
        to = &picture->smaller[level - 1];
    }
    make(*to, width, height, !pixels);
    if (!pixels || !to->px)
        return;

    const auto n = static_cast<size_t>(width) * height;
    const auto* from = static_cast<const uint8_t*>(pixels);
    switch (format) {
        case GL_RGB:
            for (size_t i = 0; i < n; ++i, from += 3)
                to->px[i] = pack(from[0], from[1], from[2], 255);
            break;
        case GL_LUMINANCE_ALPHA:
            for (size_t i = 0; i < n; ++i, from += 2)
                to->px[i] = pack(from[0], from[0], from[0], from[1]);
            break;
        case GL_LUMINANCE:
            for (size_t i = 0; i < n; ++i, ++from)
                to->px[i] = pack(from[0], from[0], from[0], 255);
            break;
        default:
            std::memcpy(to->px, from, n * 4);
    }
}

void SoftGL::generateMipmap(uint32_t)
{
    auto* picture = boundPicture();
    if (!picture || !picture->whole.px)
        return;
    picture->dropSmaller();
    size_t levels = 0;
    for (int side = std::max(picture->whole.w, picture->whole.h); side > 1; side /= 2)
        ++levels;
    picture->smaller.resize(levels);
    const Level* from = &picture->whole;
    for (auto& level : picture->smaller) {
        make(level, std::max(1, from->w / 2), std::max(1, from->h / 2), false);
        if (!level.px)
            break;
        for (int y = 0; y < level.h; ++y) {
            const auto* one = from->px + static_cast<size_t>(std::min(y * 2, from->h - 1)) * from->w;
            const auto* two = from->px + static_cast<size_t>(std::min(y * 2 + 1, from->h - 1)) * from->w;
            auto* out = level.px + static_cast<size_t>(y) * level.w;
            for (int x = 0; x < level.w; ++x) {
                const int a = std::min(x * 2, from->w - 1), b = std::min(x * 2 + 1, from->w - 1);
                const uint32_t rb = (one[a] & RED_BLUE) + (one[b] & RED_BLUE) + (two[a] & RED_BLUE) + (two[b] & RED_BLUE) + 0x00020002;
                const uint32_t ga = (one[a] >> 8 & RED_BLUE) + (one[b] >> 8 & RED_BLUE) + (two[a] >> 8 & RED_BLUE) + (two[b] >> 8 & RED_BLUE) + 0x00020002;
                out[x] = (rb >> 2 & RED_BLUE) | (ga >> 2 & RED_BLUE) << 8;
            }
        }
        from = &level;
    }
}

void SoftGL::texParameteri(uint32_t, const uint32_t what, const int value)
{
    auto* picture = boundPicture();
    if (!picture)
        return;
    if (what == GL_TEXTURE_MIN_FILTER) {
        picture->mipmapped = value != GL_NEAREST && value != GL_LINEAR;
    } else if (what == GL_TEXTURE_MAG_FILTER)
        picture->smooth = value == GL_LINEAR;
    else if (what == GL_TEXTURE_WRAP_S)
        picture->repeat = value == GL_REPEAT;
}

void SoftGL::genFramebuffers(const int count, uint32_t* ids)
{
    for (int i = 0; i < count; ++i)
        ids[i] = frames.add();
}

void SoftGL::deleteFramebuffers(const int count, const uint32_t* ids)
{
    for (int i = 0; i < count; ++i)
        frames.remove(ids[i]);
}

void SoftGL::bindFramebuffer(uint32_t, const uint32_t id) { boundFrame = id; }
uint32_t SoftGL::checkFramebufferStatus(uint32_t) { return GL_FRAMEBUFFER_COMPLETE; }

void SoftGL::framebufferTexture2D(uint32_t, uint32_t, uint32_t, const uint32_t texture, int)
{
    if (auto* frame = frames.get(boundFrame))
        frame->texture = texture;
}

void SoftGL::readPixels(const int x, const int y, const int width, const int height, uint32_t, uint32_t, void* pixels)
{
    const auto* from = target();
    auto* out = static_cast<uint32_t*>(pixels);
    for (int row = 0; row < height; ++row, out += width) {
        for (int column = 0; column < width; ++column) {
            const int fx = x + column, fy = y + row;
            const bool in = from && from->px && fx >= 0 && fy >= 0 && fx < from->w && fy < from->h;
            out[column] = in ? from->px[static_cast<size_t>(fy) * from->w + fx] : 0;
        }
    }
}

uint32_t SoftGL::createShader(const uint32_t type)
{
    const auto id = shaders.add();
    shaders.get(id)->fragment = type == GL_FRAGMENT_SHADER;
    return id;
}

void SoftGL::shaderSource(const uint32_t shader, const int count, const char* const* text, const int* length)
{
    auto* source = shaders.get(shader);
    if (!source)
        return;
    source->text.clear();
    for (int i = 0; i < count; ++i)
        length && length[i] >= 0 ? source->text.append(text[i], length[i]) : source->text.append(text[i]);
}

void SoftGL::compileShader(uint32_t) {}
void SoftGL::deleteShader(const uint32_t shader) { shaders.remove(shader); }
void SoftGL::getShaderiv(uint32_t, const uint32_t what, int* value) { *value = what == GL_COMPILE_STATUS ? GL_TRUE : 0; }
void SoftGL::getShaderInfoLog(uint32_t, const int size, int* length, char* text)
{
    if (length) *length = 0;
    if (size > 0) *text = 0;
}

uint32_t SoftGL::createProgram() { return programs.add(); }

void SoftGL::deleteProgram(const uint32_t id)
{
    if (program && program == programs.get(id))
        program = nullptr;
    programs.remove(id);
}

void SoftGL::attachShader(const uint32_t id, const uint32_t shader)
{
    if (auto* to = programs.get(id))
        to->sources.emplace_back(shader);
}

void SoftGL::detachShader(const uint32_t id, const uint32_t shader)
{
    if (auto* from = programs.get(id))
        std::erase(from->sources, shader);
}

void SoftGL::linkProgram(const uint32_t id)
{
    auto* made = programs.get(id);
    if (!made)
        return;
    for (const auto shader : made->sources) {
        const auto* source = shaders.get(shader);
        if (!source || !source->fragment)
            continue;
        const auto& text = source->text;
        if (text.find("texture2D") == std::string::npos)
            made->paint = Paint::COLOUR;
        else if (text.find("a > 0.01") != std::string::npos && text.find("return u_Color;") != std::string::npos)
            made->paint = Paint::REPLACE;
        else
            made->paint = Paint::PICTURE;
        // (the painter's lines have none, and it never sets it there)
        made->faded = text.find("u_Opacity") != std::string::npos;
        made->recoloured = readNumbers(text, "softColors:", made->recolour, 12);
        float n[8];
        made->grounded = readNumbers(text, "softGround:", n, 8);
        if (made->grounded)
            made->ground = { n[0], n[1], n[2], n[3], n[4], n[5], n[6], n[7] };
    }
}

void SoftGL::bindAttribLocation(uint32_t, uint32_t, const char*) {}
int SoftGL::getAttribLocation(uint32_t, const char* name) { return std::string_view(name) == "a_TexCoord" ? 1 : 0; }
void SoftGL::getProgramiv(uint32_t, const uint32_t what, int* value) { *value = what == GL_INFO_LOG_LENGTH ? 0 : GL_TRUE; }
void SoftGL::getProgramInfoLog(const uint32_t, const int size, int* length, char* text) { getShaderInfoLog(0, size, length, text); }
void SoftGL::useProgram(const uint32_t id) { program = programs.get(id); }

int SoftGL::getUniformLocation(uint32_t, const char* name)
{
    for (int i = 0; i < LOCATIONS; ++i) {
        if (LOCATION_NAMES[i] == name)
            return i;
    }
    return -1;
}

void SoftGL::uniform1f(const int location, const float x)
{
    if (program && location == OPACITY)
        program->opacity = x;
}

void SoftGL::uniform2f(const int location, const float x, const float y)
{
    if (program && location == MAP_PLACE) {
        program->mapPlace[0] = x;
        program->mapPlace[1] = y;
    }
}

void SoftGL::uniform4f(const int location, const float x, const float y, const float z, const float w)
{
    if (program && location == COLOR_) {
        program->colour[0] = x;
        program->colour[1] = y;
        program->colour[2] = z;
        program->colour[3] = w;
    }
}

void SoftGL::uniformMatrix3fv(const int location, int, uint8_t, const float* values)
{
    if (!program || location < TRANSFORM || location > TEXTURE)
        return;
    std::memcpy(location == TRANSFORM ? program->transform : location == PROJECTION ? program->projection : program->texture, values, sizeof(program->transform));
}

// only shaders of the modules have these
void SoftGL::uniform1i(int, int) {}
void SoftGL::uniform3f(int, float, float, float) {}
void SoftGL::uniformMatrix2fv(int, int, uint8_t, const float*) {}
void SoftGL::vertexAttrib1f(uint32_t, float) {}
void SoftGL::vertexAttrib2f(uint32_t, float, float) {}
void SoftGL::vertexAttrib3f(uint32_t, float, float, float) {}

void SoftGL::enableVertexAttribArray(const uint32_t index) { if (index < 2) arrays[index].on = true; }
void SoftGL::disableVertexAttribArray(const uint32_t index) { if (index < 2) arrays[index].on = false; }
void SoftGL::vertexAttribPointer(const uint32_t index, int, uint32_t, uint8_t, int, const void* values)
{
    if (index < 2)
        arrays[index].values = static_cast<const float*>(values);
}

void SoftGL::getIntegerv(const uint32_t what, int* value)
{
    if (what == GL_MAX_TEXTURE_SIZE) *value = MAX_SIDE;
    else if (what == GL_ALPHA_BITS) *value = 8;
    else *value = 0;
}

const uint8_t* SoftGL::getString(const uint32_t what)
{
    const char* text = what == GL_VENDOR ? "Mythos" : what == GL_RENDERER ? "Processor (light mode)" : what == GL_VERSION ? "OpenGL ES 2.0 (light mode)" : "";
    return reinterpret_cast<const uint8_t*>(text);
}
