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

#pragma once

#include "declarations.h"
#include <framework/core/timer.h>
#include <framework/graphics/declarations.h>
#include <framework/util/point.h>

#ifndef USE_PRECOMPILED_HEADERS
#include <array>
#include <mutex>
#include <string>
#include <unordered_map>
#include <vector>
#endif

class Outfit;

/// The cars of the workshop (Mythos): mounts the player paints.
///
/// A car is one picture in data/cars with its parts apart (tools/cars bakes
/// it): how much of each pixel is paint, rim or neither, how light it is, and
/// where each sticker goes. The four mount colour bytes of the outfit say how
/// this car is dressed, and here the picture everyone sees is put together,
/// once for each look. modules/game_cars tells which mounts are cars and what
/// each number means:
///   head: the paint, 0 for the car's own
///   body: the sticker, 0 for the car's own, 1 for none, else
///         2 + (design - 1) * STICKER_COLOURS + colour
///   legs: the wheels (low half, 0 for the car's own) and the neon (high half)
///   feet: 1 (the roof): every car is open and its driver is seen in it
class CarSkins
{
public:
    static constexpr int CELL = 96; // a car's canvas; the rider's 64 x 64 frame is in its middle
    static constexpr int RIDER = 16; // where that frame starts
    static constexpr int DROP = 5; // the driver sits lower than who rides a horse
    static constexpr int STICKER_COLOURS = 14;
    static constexpr int SPINS = 3; // how many pictures of a turning wheel

    struct Look
    {
        TexturePtr whole; // the car
        TexturePtr front; // what of it is before the driver
        /// Seen from the front or from behind, a rider's boot hangs outside of the car: from the row
        /// legsTop of the canvas down, nothing of him is drawn past the column legsEnd. -1: he fits.
        int legsTop{ -1 };
        int legsEnd{ -1 };
        explicit operator bool() const { return whole != nullptr; }
    };

    using Ramp = std::array<std::array<uint8_t, 3>, 256>;

    void setCar(uint16_t mount, const std::string& file, uint8_t paint, uint8_t sticker, uint8_t wheels, uint8_t neon);
    /// stops: colours "rrggbb" from the darkest to the lightest, evenly spaced
    void setPaint(uint8_t id, const std::vector<std::string>& stops);
    void setStickerColour(uint8_t id, const std::vector<std::string>& stops);
    /// wall: the colour of the tyre's side, empty for plain rubber
    void setWheels(uint8_t id, const std::vector<std::string>& stops, const std::string& wall);
    void setNeon(uint8_t id, const std::string& colour);
    void clear();

    bool isCar(uint16_t mount) const;
    /// spin: 0 for a car that stands still
    Look getLook(const Outfit& outfit, int direction, int spin);

    /// The sums, apart from the rest of the client (tools/cars has the same in
    /// Python and compares both). sheet: the car's picture, column: roof and
    /// direction. whole and front are CELL x CELL x 4, front may be null.
    struct Dress
    {
        const Ramp* paint{ nullptr };
        const Ramp* sticker{ nullptr };
        int design{ 0 }; // 1 to 12, 0 for none
        const Ramp* rim{ nullptr };
        const uint8_t* wall{ nullptr };
        const uint8_t* neon{ nullptr };
        int spin{ 0 };
    };
    /// how far to the right the driver's legs may be seen (see Look)
    static void seat(const uint8_t* sheet, int column, int& legsTop, int& legsEnd);
    static void dress(const uint8_t* sheet, int column, const Dress& with, uint8_t* whole, uint8_t* front);

private:
    struct Car
    {
        std::string file;
        uint8_t paint{ 1 }, sticker{ 1 }, wheels{ 1 }, neon{ 0 };
        ImagePtr sheet;
        ticks_t used{ 0 };
        bool failed{ false };
    };
    struct Wheels
    {
        Ramp rim{};
        std::array<uint8_t, 3> wall{};
        bool hasWall{ false };
    };
    struct Kept
    {
        Look look;
        ticks_t used{ 0 };
    };

    void forgetLooks() { m_looks.clear(); }
    void tidy(ticks_t now);

    std::unordered_map<uint16_t, Car> m_cars;
    std::unordered_map<uint8_t, Ramp> m_paints, m_stickerColours;
    std::unordered_map<uint8_t, Wheels> m_wheels;
    std::unordered_map<uint8_t, std::array<uint8_t, 3>> m_neons;
    std::unordered_map<uint64_t, Kept> m_looks;
    ticks_t m_tidied{ 0 };

    // the map and the windows are prepared in threads of their own
    mutable std::mutex m_mutex;
};

extern CarSkins g_carSkins;
