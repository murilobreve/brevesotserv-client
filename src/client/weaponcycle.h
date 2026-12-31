#pragma once

#include <algorithm>
#include <array>
#include <iterator>
#include <cstdint>
#include <string_view>
#include <vector>
#include <utility>
#include <cstddef>

// A page holds 16 independent records, addressed by the low four bits of
// the equipment look. Each record owns a small RGBA atlas. Entries in the
// pose table are ordered by effect, body step, rider flag and direction.
namespace WeaponCycle {
struct Cell {
    uint16_t u{}, v{};
    uint8_t x{}, y{}, width{}, height{};
};

class Sequence {
    struct Interval {
        uint32_t end;
        uint8_t effect;
    };
    std::vector<Interval> intervals;
    std::vector<Cell> cells;
    uint32_t period{0};
    bool revisedAxe{false};

    static int northGripRow(const uint16_t look, const int pose, const bool mounted)
    {
        const bool glove = (look >= 4326 && look <= 4328) || look == 4332 || look == 4342 ||
                           look == 4343 || (look >= 4347 && look <= 4350) || look == 4352;
        const bool compact = look == 3974 || (look >= 4419 && look <= 4421) || look == 4423 ||
                             look == 4425 || look == 4426 || look == 4429 || look == 4461 || look == 4462;
        if (mounted) {
            const bool monk = (look >= 4324 && look <= 4335) || look == 4338 ||
                              (look >= 4342 && look <= 4350) || look == 4353 || look == 4354;
            if (glove) return 22;
            if (monk) return 25;
            return compact ? 24 : 34;
        }

        static constexpr int hand[9] = { 45, 48, 46, 43, 44, 45, 45, 45, 47 };
        static constexpr uint16_t raised[] = {
            3935, 3952, 3953, 3955, 3992, 4000, 4037, 4039, 4066, 4088, 4089, 4090,
            4118, 4119, 4120, 4148, 4149, 4150, 4166, 4175, 4182, 4196, 4206, 4210,
            4218, 4227, 4228, 4254, 4255, 4272, 4282, 4283, 4284, 4436, 4456
        };
        if (glove) return hand[pose] - 3;
        const bool highGrip = compact || std::binary_search(std::begin(raised), std::end(raised), look);
        return hand[pose] - (highGrip ? 1 : 0);
    }

    // The lower end of a wide blade can reach the shirt beside the hand.
    // Paired weapons need a wider grip than the standard pose.
    static int northGripLeft(const uint16_t look, const int pose, const bool mounted, const int row)
    {
        // Keep the rider's helmet clear even on raised, paired weapons.
        if (mounted)
            return row == 34 ? 42 : 38;
        if ((look >= 4324 && look <= 4335) || look == 4338 ||
            (look >= 4342 && look <= 4350) || (look >= 4352 && look <= 4354))
            return 48;
        static constexpr int wrist[9] = { 53, 53, 52, 51, 52, 53, 52, 51, 52 };
        return wrist[pose];
    }

public:
    // In the north view, draw the blade and the portion left of the wrist
    // behind the body. Only the hand and its grip go above the outfit.
    static std::array<Cell, 3> northParts(const Cell cell, const uint16_t look, const unsigned step, const bool mounted)
    {
        if (step >= 9)
            return {};
        const int row = northGripRow(look, step, mounted);
        const int left = northGripLeft(look, step, mounted, row);
        const int dx = std::clamp<int>(left - cell.x, 0, cell.width);
        const int dy = std::clamp<int>(row - cell.y, 0, cell.height);
        Cell blade = cell, side = cell;
        blade.height = static_cast<uint8_t>(dy);
        side.v += dy;
        side.y += dy;
        side.height -= dy;
        Cell hand = side;
        side.width = static_cast<uint8_t>(dx);
        hand.u += dx;
        hand.x += dx;
        hand.width -= dx;
        return { blade, side, hand };
    }

    bool isRevisedAxe() const { return revisedAxe; }
    uint32_t duration() const { return period; }

    // Decode only a complete record for this look. A missing, mismatched or
    // incomplete cycle must leave the standard outfit renderer in charge.
    std::string_view decode(const uint16_t look, std::string_view data)
    {
        *this = Sequence{};
        if (data.size() < 12 || data.substr(0, 4) != "WPN1")
            return {};
        const auto* p = reinterpret_cast<const uint8_t*>(data.data());
        const auto word = [p](const size_t i) { return unsigned(p[i]) + (unsigned(p[i + 1]) << 8); };
        const unsigned effects = p[6], count = word(8), poses = word(10);
        if (word(4) != look || !effects || effects > 64 || !count || count > 1024 || poses != effects * 72)
            return {};
        const size_t offset = 12 + count * 3 + poses * 8;
        if (data.size() < offset + 33 || data.substr(offset, 8) != "\x89PNG\r\n\x1a\n" ||
            data.substr(offset + 12, 4) != "IHDR")
            return {};
        const auto dimension = [p](const size_t i) {
            return p[i] || p[i + 1] ? 0u : unsigned(p[i + 2]) * 256 + p[i + 3];
        };
        const unsigned width = dimension(offset + 16), height = dimension(offset + 20);
        if (!width || !height || width > 1024 || height > 1024 || p[offset + 24] != 8 || p[offset + 25] != 6)
            return {};

        Sequence result;
        result.revisedAxe = p[7] == 1;
        result.intervals.reserve(count);
        result.cells.reserve(poses);
        size_t pos = 12;
        for (unsigned i = 0; i < count; ++i, pos += 3) {
            const unsigned ms = word(pos + 1);
            if (!ms || p[pos] >= effects)
                return {};
            result.period += ms;
            result.intervals.push_back({result.period, p[pos]});
        }
        for (unsigned i = 0; i < poses; ++i, pos += 8) {
            const Cell cell{uint16_t(word(pos + 4)), uint16_t(word(pos + 6)), p[pos], p[pos+1], p[pos+2], p[pos+3]};
            if (cell.x + cell.width > 64 || cell.y + cell.height > 64 ||
                unsigned(cell.u) + cell.width > width || unsigned(cell.v) + cell.height > height)
                return {};
            result.cells.push_back(cell);
        }
        *this = std::move(result);
        return data.substr(offset);
    }

    Cell sample(uint64_t elapsed, unsigned step, bool mounted, unsigned direction) const
    {
        if (!period || direction >= 4 || step >= 9)
            return {};
        const auto tick = static_cast<uint32_t>(elapsed % period);
        const auto it = std::upper_bound(intervals.begin(), intervals.end(), tick,
            [](uint32_t t, const Interval& interval) { return t < interval.end; });
        return cells[it->effect * 72 + step * 8 + (mounted ? 4 : 0) + direction];
    }
};
} // namespace WeaponCycle
