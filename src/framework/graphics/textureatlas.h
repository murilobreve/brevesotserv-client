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

class AtlasRegion
{
public:
    uint32_t textureID;
    int16_t x;
    int16_t y;
    int16_t layer;
    int16_t width;
    int16_t height;
    uint16_t transformMatrixId;
    // another one when its layer grows (read by the thread that prepares the
    // drawing, changed by the one that draws)
    std::atomic<Texture*> atlas;
    std::atomic_bool enabled;

    bool isEnabled() const {
        return enabled.load(std::memory_order_relaxed);
    }

    AtlasRegion(uint32_t tid, int16_t x, int16_t y, int16_t layer,
                int16_t width, int16_t height, uint16_t transformId, Texture* atlas)
        : textureID(tid), x(x), y(y), layer(layer),
        width(width), height(height), transformMatrixId(transformId), atlas(atlas) {
    }
};

struct FreeRegion
{
    int x, y, width, height, layer;

    bool operator<(const FreeRegion& other) const {
        if (layer != other.layer) return layer < other.layer;
        if (width * height != other.width * other.height)
            return (width * height) < (other.width * other.height);
        return (y != other.y) ? (y < other.y) : (x < other.x);
    }

    // how far the first multiple of `grid` is from this region's corner
    int offsetX(int grid) const { return (grid - x % grid) % grid; }
    int offsetY(int grid) const { return (grid - y % grid) % grid; }

    bool canFit(int texWidth, int texHeight, int grid) const {
        return width >= offsetX(grid) + texWidth && height >= offsetY(grid) + texHeight;
    }
};

struct PairHash
{
    template <typename T1, typename T2>
    std::size_t operator()(const std::pair<T1, T2>& pair) const {
        auto hash = stdext::hash_int(pair.first);
        stdext::hash_combine(hash, stdext::hash_int(pair.second));
        return hash;
    }
};

enum AtlasFilter
{
    ATLAS_FILTER_NEAREST,
    ATLAS_FILTER_LINEAR,
    ATLAS_FILTER_COUNT
};

class TextureAtlas
{
public:
    TextureAtlas(Fw::TextureAtlasType type, int size, bool smoothSupport = false);

    void addTexture(const TexturePtr& texture);
    void removeTexture(uint32_t id, bool smooth);
    bool canAdd(const TexturePtr& texture) const;

    Size getSize() const { return m_size; }
    std::string getStats() const;

    void flush();

    /// Empty, on another graphics card (contextloss.h), and smaller: the one
    /// before it may have run out of memory. No texture may still know its region.
    void startAgain();

    auto getType() const { return m_type; }

private:
    // the region of a picture, by the number the graphics card gave it
    void keep(uint32_t textureId, std::unique_ptr<AtlasRegion> region);

    struct Layer
    {
        std::unique_ptr<FrameBuffer> framebuffer;
        Size size;
        std::vector<AtlasRegion*> textures;
    };
    void createNewLayer(bool smooth);
    // makes room for a texture that found none: a larger last layer, or a new one
    void makeRoom(bool smooth);
    // the largest a layer gets: the atlas's size, or a smaller one for smooth textures
    Size layerSize(bool smooth) const;
    void addFreeRegion(const FreeRegion& region, bool smooth) {
        m_filterGroups[smooth].freeRegions.insert(region);
        m_filterGroups[smooth].freeRegionsBySize[region.width * region.height].insert(region);
    }

    std::optional<FreeRegion> findBestRegion(int width, int height, int grid, bool smooth) {
        auto sizeIt = m_filterGroups[smooth].freeRegionsBySize.lower_bound(width * height);
        while (sizeIt != m_filterGroups[smooth].freeRegionsBySize.end()) {
            for (const auto& region : sizeIt->second) {
                if (region.canFit(width, height, grid)) {
                    return region;
                }
            }
            ++sizeIt;
        }
        return std::nullopt;
    }

    // takes width x height out of the region, at the first multiple of `grid`,
    // gives back what is left round it and returns where it is
    FreeRegion splitRegion(const FreeRegion& region, int width, int height, int grid, bool smooth) {
        m_filterGroups[smooth].freeRegions.erase(region);
        m_filterGroups[smooth].freeRegionsBySize[region.width * region.height].erase(region);

        auto insertRegion = [&](int x, int y, int w, int h) {
            if (w > 0 && h > 0)
                addFreeRegion({ x, y, w, h, region.layer }, smooth);
        };

        const int left = region.offsetX(grid), top = region.offsetY(grid);
        const FreeRegion used = { region.x + left, region.y + top, region.width - left, region.height - top, region.layer };

        insertRegion(region.x, region.y, region.width, top);
        insertRegion(region.x, used.y, left, used.height);
        insertRegion(used.x + width, used.y, used.width - width, height);
        insertRegion(used.x, used.y + height, width, used.height - height);
        insertRegion(used.x + width, used.y + height, used.width - width, used.height - height);

        return { used.x, used.y, width, height, region.layer };
    }

    Fw::TextureAtlasType m_type;
    Size m_size;

    struct
    {
        std::vector<Layer> layers;
        std::set<FreeRegion> freeRegions;
        std::map<int, std::set<FreeRegion>> freeRegionsBySize;
        phmap::flat_hash_map<std::pair<int, int>, std::vector<std::unique_ptr<AtlasRegion>>, PairHash> inactiveTextures;
        // a texture found no room: made in the next flush
        bool full{ false };
    } m_filterGroups[AtlasFilter::ATLAS_FILTER_COUNT];

    phmap::flat_hash_map<uint32_t, std::unique_ptr<AtlasRegion>> m_texturesCached;

    // the layers that grew: what was prepared to be drawn may still use them
    struct OldLayer
    {
        std::unique_ptr<FrameBuffer> framebuffer;
        Timer since;
    };
    std::vector<OldLayer> m_oldLayers;

    // regions no picture is put in again, but something may still read: those a
    // number that was used twice pushed out (keep), and
    // the regions of before startAgain: a widget that was not drawn since then
    // knows its picture moved by the address of the region, so none may be used
    // again for another
    std::vector<std::unique_ptr<AtlasRegion>> m_oldRegions;
};
