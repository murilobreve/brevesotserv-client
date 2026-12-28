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

#include "carskins.h"

#include "outfit.h"
#include <framework/core/clock.h>
#include <framework/graphics/image.h>
#include <framework/graphics/texture.h>

#ifndef USE_PRECOMPILED_HEADERS
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstring>
#endif

CarSkins g_carSkins;

namespace {
    constexpr int CAR_COLUMNS = 8; // roof on: N E S W, roof open: N E S W (only the open ones are drawn)
    constexpr int CAR_ROWS = 9;
    enum : int { CAR_ROW_FIXED, CAR_ROW_WEIGHTS, CAR_ROW_RIM, CAR_ROW_FRONT, CAR_ROW_STICKERS, CAR_ROW_WALL = CAR_ROW_STICKERS + 4 };

    std::array<uint8_t, 3> readCarColour(const std::string& hex)
    {
        const auto value = static_cast<uint32_t>(std::strtoul(hex.c_str(), nullptr, 16));
        return { static_cast<uint8_t>(value >> 16 & 0xFF), static_cast<uint8_t>(value >> 8 & 0xFF), static_cast<uint8_t>(value & 0xFF) };
    }

    CarSkins::Ramp readCarRamp(const std::vector<std::string>& stops)
    {
        CarSkins::Ramp ramp{};
        if (stops.empty())
            return ramp;

        const int last = static_cast<int>(stops.size()) - 1;
        for (int i = 0; i < 256; ++i) {
            const float at = i / 255.f * last;
            const int low = std::min<int>(static_cast<int>(at), last);
            const auto a = readCarColour(stops[low]);
            const auto b = readCarColour(stops[std::min<int>(low + 1, last)]);
            for (int c = 0; c < 3; ++c)
                ramp[i][c] = static_cast<uint8_t>(std::lround(a[c] + (b[c] - a[c]) * (at - low)));
        }
        return ramp;
    }
}

void CarSkins::dress(const uint8_t* sheet, const int column, const Dress& with, uint8_t* whole, uint8_t* front)
{
    static constexpr int STRIDE = CAR_COLUMNS * CELL * 4;
    const auto row = [&](const int index, const int y) { return sheet + (index * CELL + y) * STRIDE + column * CELL * 4; };

    for (int y = 0; y < CELL; ++y) {
        const uint8_t* fixed = row(CAR_ROW_FIXED, y);
        const uint8_t* weights = row(CAR_ROW_WEIGHTS, y);
        const uint8_t* rims = row(CAR_ROW_RIM, y);
        const uint8_t* extra = row(CAR_ROW_FRONT, y);
        const uint8_t* stickers = with.design > 0 && with.sticker ? row(CAR_ROW_STICKERS + (with.design - 1) / 3, y) + (with.design - 1) % 3 : nullptr;
        const uint8_t* walls = with.wall ? row(CAR_ROW_WALL, y) : nullptr;

        for (int x = 0; x < CELL; ++x, whole += 4, front += front ? 4 : 0) {
            const int at = x * 4;
            if (fixed[at + 3] < 128) {
                // the ground: only the neon shines there
                const uint8_t glow = with.neon ? extra[at + 1] : 0;
                for (int c = 0; c < 3; ++c)
                    whole[c] = glow ? with.neon[c] : 0;
                whole[3] = static_cast<uint8_t>(std::lround(glow * .8f));
                if (front)
                    std::memset(front, 0, 4);
                continue;
            }

            const float paint = weights[at] / 255.f;
            const float rim = weights[at + 2] / 255.f;
            const float rest = std::clamp(1.f - paint - rim, 0.f, 1.f);
            const float sticker = stickers ? stickers[at] / 255.f : 0.f;
            const float dark = 1.f - .75f * (extra[at + 2] / 255.f);
            const float wall = walls ? walls[at] / 255.f * (1.f - extra[at + 2] / 255.f) : 0.f;

            for (int c = 0; c < 3; ++c) {
                float body = with.paint ? (*with.paint)[weights[at + 1]][c] : 0.f;
                if (sticker > 0.f)
                    body += ((*with.sticker)[weights[at + 1]][c] - body) * sticker;

                float value = rest * fixed[at + c] + paint * body + rim * (with.rim ? (*with.rim)[rims[at + with.spin]][c] : 0.f);
                if (wall > 0.f)
                    value = value * (1.f - wall) + with.wall[c] * wall * .92f;
                whole[c] = static_cast<uint8_t>(std::lround(std::clamp(value * dark, 0.f, 255.f)));
            }
            whole[3] = 255;

            if (front) {
                if (extra[at] >= 128)
                    std::memcpy(front, whole, 4);
                else
                    std::memset(front, 0, 4);
            }
        }
    }
}

void CarSkins::setCar(const uint16_t mount, const std::string& file, const uint8_t paint, const uint8_t sticker, const uint8_t wheels, const uint8_t neon)
{
    std::scoped_lock lock(m_mutex);
    auto& car = m_cars[mount];
    car = {};
    car.file = file;
    car.paint = paint;
    car.sticker = sticker;
    car.wheels = wheels;
    car.neon = neon;
    forgetLooks();
}

void CarSkins::setPaint(const uint8_t id, const std::vector<std::string>& stops)
{
    std::scoped_lock lock(m_mutex);
    m_paints[id] = readCarRamp(stops);
    forgetLooks();
}

void CarSkins::setStickerColour(const uint8_t id, const std::vector<std::string>& stops)
{
    std::scoped_lock lock(m_mutex);
    m_stickerColours[id] = readCarRamp(stops);
    forgetLooks();
}

void CarSkins::setWheels(const uint8_t id, const std::vector<std::string>& stops, const std::string& wall)
{
    std::scoped_lock lock(m_mutex);
    m_wheels[id] = { readCarRamp(stops), readCarColour(wall), !wall.empty() };
    forgetLooks();
}

void CarSkins::setNeon(const uint8_t id, const std::string& colour)
{
    std::scoped_lock lock(m_mutex);
    m_neons[id] = readCarColour(colour);
    forgetLooks();
}

void CarSkins::clear()
{
    std::scoped_lock lock(m_mutex);
    m_cars.clear();
    m_paints.clear();
    m_stickerColours.clear();
    m_wheels.clear();
    m_neons.clear();
    forgetLooks();
}

bool CarSkins::isCar(const uint16_t mount) const
{
    if (mount == 0)
        return false;

    std::scoped_lock lock(m_mutex);
    const auto it = m_cars.find(mount);
    return it != m_cars.end() && !it->second.failed;
}

void CarSkins::seat(const uint8_t* sheet, const int column, int& legsTop, int& legsEnd)
{
    // where the boots of every outfit are, facing north and facing south (tools/cars/legs.py)
    static constexpr int TOP_NORTH = 53, TOP_SOUTH = 49, BOOT = 17;
    legsTop = legsEnd = -1;

    const int facing = column & 3;
    if (facing != 0 && facing != 2)
        return;

    // where the door ends, in most of those rows: a step or a wheel sticks out of it, and he would
    // be drawn over them
    const int top = facing == 0 ? TOP_NORTH : TOP_SOUTH;
    std::array<int, BOOT> ends;
    for (int y = 0; y < BOOT; ++y) {
        const uint8_t* door = sheet + ((CAR_ROW_FRONT * CELL + top + y) * CAR_COLUMNS + column) * CELL * 4;
        int x = CELL;
        while (x > 0 && door[(x - 1) * 4] < 128)
            --x;
        ends[y] = x;
    }
    std::nth_element(ends.begin(), ends.begin() + BOOT / 2, ends.end());

    // no door: not a car as we know them, its rider is left whole
    if (ends[BOOT / 2] > 0) {
        legsTop = top;
        legsEnd = ends[BOOT / 2];
    }
}

void CarSkins::tidy(const ticks_t now)
{
    // a car's parts are 2.6 MB: they stay only while someone is being painted
    static constexpr ticks_t EVERY = 5000, KEEP_SHEET = 20000, KEEP_LOOK = 60000;
    if (now - m_tidied < EVERY)
        return;

    m_tidied = now;
    std::erase_if(m_looks, [&](const auto& it) { return now - it.second.used > KEEP_LOOK; });
    for (auto& [mount, car] : m_cars) {
        if (car.sheet && now - car.used > KEEP_SHEET)
            car.sheet = nullptr;
    }
}

CarSkins::Look CarSkins::getLook(const Outfit& outfit, const int direction, const int spin)
{
    std::scoped_lock lock(m_mutex);

    const auto carIt = m_cars.find(outfit.getMount());
    if (carIt == m_cars.end() || carIt->second.failed)
        return {};

    auto& car = carIt->second;
    const auto now = g_clock.millis();
    tidy(now);

    const uint8_t paint = m_paints.contains(outfit.getMountHead()) ? outfit.getMountHead() : car.paint;
    const uint8_t sticker = outfit.getMountBody() > 0 ? outfit.getMountBody() : car.sticker;
    uint8_t wheels = outfit.getMountLegs() & 0x0F;
    if (!m_wheels.contains(wheels))
        wheels = car.wheels;
    const uint8_t neon = outfit.getMountLegs() > 0x0F ? outfit.getMountLegs() >> 4 : car.neon;
    const int facing = std::max<int>(direction, 0) & 3;
    const int column = 4 + facing;
    const int turn = std::clamp<int>(spin, 0, SPINS - 1);

    const uint64_t key = static_cast<uint64_t>(outfit.getMount()) << 40 | static_cast<uint64_t>(paint) << 32 | static_cast<uint64_t>(sticker) << 24 |
        static_cast<uint64_t>(wheels) << 16 | static_cast<uint64_t>(neon) << 8 | static_cast<uint64_t>(column) << 2 | static_cast<uint64_t>(turn);
    if (const auto it = m_looks.find(key); it != m_looks.end()) {
        it->second.used = now;
        return it->second.look;
    }

    if (!car.sheet) {
        car.sheet = Image::load(car.file);
        if (!car.sheet || car.sheet->getBpp() != 4 || car.sheet->getWidth() != CAR_COLUMNS * CELL || car.sheet->getHeight() != CAR_ROWS * CELL) {
            // drawn as the mount of the sprites then
            g_logger.error("CarSkins: '{}' is not the picture of a car", car.file);
            car.sheet = nullptr;
            car.failed = true;
            return {};
        }
    }
    car.used = now;

    Dress with;
    if (const auto it = m_paints.find(paint); it != m_paints.end())
        with.paint = &it->second;
    if (sticker > 1) {
        const int number = sticker - 2;
        if (const auto it = m_stickerColours.find(static_cast<uint8_t>(number % STICKER_COLOURS)); it != m_stickerColours.end() && number / STICKER_COLOURS < 12) {
            with.design = number / STICKER_COLOURS + 1;
            with.sticker = &it->second;
        }
    }
    if (const auto it = m_wheels.find(wheels); it != m_wheels.end()) {
        with.rim = &it->second.rim;
        if (it->second.hasWall)
            with.wall = it->second.wall.data();
    }
    if (const auto it = m_neons.find(neon); it != m_neons.end())
        with.neon = it->second.data();
    with.spin = turn;

    const auto& whole = std::make_shared<Image>(Size(CELL));
    const auto& front = std::make_shared<Image>(Size(CELL));
    dress(car.sheet->getPixelData(), column, with, whole->getPixelData(), front->getPixelData());

    const auto makeTexture = [](const ImagePtr& image) -> TexturePtr {
        image->setTransparentPixel(true);
        const auto& texture = std::make_shared<Texture>(image);
#ifdef __EMSCRIPTEN__
        texture->keepImage();
#endif
        texture->allowAtlasCache();
        return texture;
    };

    auto& kept = m_looks[key];
    kept.look.whole = makeTexture(whole);
    kept.look.front = makeTexture(front);
    seat(car.sheet->getPixelData(), column, kept.look.legsTop, kept.look.legsEnd);
    kept.used = now;
    return kept.look;
}
