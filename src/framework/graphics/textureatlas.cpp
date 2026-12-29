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

#include "framebuffer.h"
#include "textureatlas.h"

#include "painter.h"
#include <framework/core/configmanager.h>

 // Extra padding around smooth textures to avoid sampling artifacts (in pixels)
static constexpr uint8_t SMOOTH_PADDING = 2;

// Limit texture size based on atlas size (Default: 35%)
static constexpr float MAX_ATLAS_TEXTURE_COVERAGE = 0.35f;

// Minimum texture size (including padding) to be cached in the atlas
// With SMOOTH_PADDING = 2 this results in 8 (4 + 2*2)
static constexpr int MIN_PADDED_ATLAS_TEXTURE_SIZE = 4 + SMOOTH_PADDING * 2;

// Side of a layer of smooth textures (in pixels). A layer of the atlas's full
// size is 256 MB of video memory at 8192x8192, and the map atlas kept one for
// its few smooth textures (the same set from the login on, measured: six
// layers of this size, 96 MB, with the drawing time unchanged). More layers
// are made when they are needed.
static constexpr int SMOOTH_LAYER_SIZE = 2048;

// Side of a sprite (in pixels). The shaders of the rare items
// (modules/game_shaders, rarity_doll.frag) find the sprite a pixel belongs to
// by counting in multiples of it. The atlas of the windows also holds pictures
// of any size, which pushed the sprites after them off that count: an item came
// out in four pieces, each painted by a different neighbour. So what is made of
// whole sprites always starts at a multiple of it.
static constexpr int SPRITE_GRID = 32;

// Side of a new layer (in pixels). It doubles when it is full, up to the atlas's
// size: that whole from the start was 256 MB of video memory on the login screen
// already, more than some phones give a page, and most visits fill a quarter.
static constexpr int FIRST_LAYER_SIZE = 2048;

// Largest texture (its area, in pixels) that is copied to the atlas of the map.
// It saves changing textures between things drawn one after the other, and an
// outfit of a player is changed all the same: each part of it has a colour. So
// their 2 MB for each step are not kept twice.
static constexpr int MAX_MAP_TEXTURE_AREA = 512 * 512;

// Side of the largest layer after the browser took the graphics card away.
static constexpr int SMALLER_SIZE = 4096;

// How long the picture of a layer stays after a larger one took its place.
static constexpr int OLD_LAYER_MS = 5000;

Size TextureAtlas::layerSize(bool smooth) const {
    if (!smooth)
        return m_size;
    return { std::min<int>(m_size.width(), SMOOTH_LAYER_SIZE), std::min<int>(m_size.height(), SMOOTH_LAYER_SIZE) };
}

TextureAtlas::TextureAtlas(Fw::TextureAtlasType type, int size, bool smoothSupport) :
    m_type(type),
    m_size(std::min<int>(size, g_configs.getPublicConfig().graphics.maxAtlasSize)) {
    // getStats goes through them on another thread: they never move
    for (auto& group : m_filterGroups)
        group.layers.reserve(64);

    createNewLayer(false);
    if (smoothSupport)
        createNewLayer(true);
}

void TextureAtlas::removeTexture(uint32_t id, bool smooth) {
    auto it = m_texturesCached.find(id);
    if (it == m_texturesCached.end()) {
        return;
    }

    it->second->enabled = false;

    auto sizeKey = std::make_pair(it->second->width, it->second->height);
    m_filterGroups[smooth].inactiveTextures.try_emplace(sizeKey, std::vector<std::unique_ptr<AtlasRegion>>())
        .first->second.emplace_back(std::move(it->second));
    m_texturesCached.erase(it);
}

void TextureAtlas::keep(const uint32_t textureId, std::unique_ptr<AtlasRegion> region) {
    // The card gives the number of a deleted picture to a new one. If the old
    // one is still here, emplace would refuse the new region and free it, with
    // the picture already pointing to it: the next thing drawn with it read
    // freed memory and the game closed. Neither is ever freed.
    auto& kept = m_texturesCached[textureId];
    if (kept) {
        kept->enabled = false;
        for (auto& group : m_filterGroups)
            for (auto& layer : group.layers)
                std::erase(layer.textures, kept.get());
        m_oldRegions.emplace_back(std::move(kept));
    }
    kept = std::move(region);
}

bool TextureAtlas::canAdd(const TexturePtr& texture) const {
    const auto textureWidth = texture->getWidth();
    const auto textureHeight = texture->getHeight();

    const int padding = texture->isSmooth() ? SMOOTH_PADDING : 0;
    const int paddedWidth = textureWidth + padding * 2;
    const int paddedHeight = textureHeight + padding * 2;

    const Size size = layerSize(texture->isSmooth());

    if (paddedWidth <= 0 || paddedHeight <= 0 ||
        paddedWidth > size.width() || paddedHeight > size.height()) {
        return false; // don't cache
    }

    if (paddedWidth < MIN_PADDED_ATLAS_TEXTURE_SIZE ||
        paddedHeight < MIN_PADDED_ATLAS_TEXTURE_SIZE) {
        return false; // too small for atlas
    }

    if (m_type == Fw::TextureAtlasType::MAP && paddedWidth * paddedHeight > MAX_MAP_TEXTURE_AREA)
        return false;

    const int64_t atlasPixelArea = static_cast<int64_t>(size.width()) * size.height();
    const int64_t maxTextureArea = static_cast<int64_t>(atlasPixelArea * MAX_ATLAS_TEXTURE_COVERAGE);

    // Maximum texture area relative to the atlas
    return static_cast<int64_t>(paddedWidth) * paddedHeight <= maxTextureArea;
}

void TextureAtlas::addTexture(const TexturePtr& texture) {
    if (!canAdd(texture))
        return;

    const auto textureId = texture->getId();
    const auto textureWidth = texture->getWidth();
    const auto textureHeight = texture->getHeight();

    auto& filterGroup = m_filterGroups[texture->isSmooth()];

    const auto sizeKey = std::make_pair(textureWidth, textureHeight);
    if (auto it = filterGroup.inactiveTextures.find(sizeKey);
        it != filterGroup.inactiveTextures.end()) {
        auto& pool = it->second;
        if (!pool.empty()) {
            auto regionInfo = std::move(pool.back());
            pool.pop_back();

            regionInfo->textureID = textureId;
            regionInfo->transformMatrixId = texture->getTransformMatrixId();
            texture->m_atlas[m_type] = regionInfo.get();

            filterGroup.layers[regionInfo->layer].textures.emplace_back(regionInfo.get());
            keep(textureId, std::move(regionInfo));
            return;
        }
    }

    const int padding = texture->isSmooth() ? SMOOTH_PADDING : 0;
    const int paddedWidth = textureWidth + padding * 2;
    const int paddedHeight = textureHeight + padding * 2;

    const bool sprites = padding == 0 && textureWidth % SPRITE_GRID == 0 && textureHeight % SPRITE_GRID == 0;
    const int grid = sprites ? SPRITE_GRID : 1;

    auto bestRegion = findBestRegion(paddedWidth, paddedHeight, grid, texture->isSmooth());
    if (!bestRegion) {
        // drawn from its own picture this time: there is room after the flush
        filterGroup.full = true;
        return;
    }

    const FreeRegion region = splitRegion(*bestRegion, paddedWidth, paddedHeight, grid, texture->isSmooth());

    auto regionInfo = std::make_unique<AtlasRegion>(
        textureId,
        region.x + padding,
        region.y + padding,
        region.layer,
        static_cast<int16_t>(textureWidth),
        static_cast<int16_t>(textureHeight),
        texture->getTransformMatrixId(),
        m_filterGroups[texture->isSmooth()].layers[region.layer].framebuffer->getTexture().get()
    );

    texture->m_atlas[m_type] = regionInfo.get();
    filterGroup.layers[region.layer].textures.emplace_back(regionInfo.get());
    keep(textureId, std::move(regionInfo));
}

static std::unique_ptr<FrameBuffer> createLayerFrameBuffer(const Size& size, const bool smooth) {
    auto fbo = std::make_unique<FrameBuffer>();
    fbo->setAutoClear(false);
    fbo->setAutoResetState(true);
    fbo->setSmooth(smooth);
    fbo->resize(size);
    return fbo;
}

void TextureAtlas::createNewLayer(bool smooth) {
    auto& layers = m_filterGroups[smooth].layers;
    const Size most = layerSize(smooth);
    const Size size = { std::min<int>(most.width(), FIRST_LAYER_SIZE), std::min<int>(most.height(), FIRST_LAYER_SIZE) };

    addFreeRegion({ 0, 0, size.width(), size.height(), static_cast<int>(layers.size()) }, smooth);
    layers.emplace_back(createLayerFrameBuffer(size, smooth), size);
}

void TextureAtlas::makeRoom(bool smooth) {
    auto& group = m_filterGroups[smooth];
    group.full = false;

    // only the last one can still grow
    const Size most = layerSize(smooth);
    if (group.layers.empty() || group.layers.back().size.width() >= most.width() || group.layers.back().size.height() >= most.height()) {
        createNewLayer(smooth);
        return;
    }

    auto& layer = group.layers.back();
    const int index = group.layers.size() - 1;
    const Size old = layer.size;
    const Size size = { std::min<int>(most.width(), old.width() * 2), std::min<int>(most.height(), old.height() * 2) };
    auto larger = createLayerFrameBuffer(size, smooth);
    const auto& oldTexture = layer.framebuffer->getTexture();
    const auto& newTexture = larger->getTexture();

    // what it had goes to the same corner, so nothing in it changes place (the
    // first line of a picture is the last one for OpenGL)
    layer.framebuffer->bind();
    glBindTexture(GL_TEXTURE_2D, newTexture->getId());
    glCopyTexSubImage2D(GL_TEXTURE_2D, 0, 0, size.height() - old.height(), 0, 0, old.width(), old.height());
    layer.framebuffer->release();

    const auto move = [&](const std::unique_ptr<AtlasRegion>& region) {
        if (region->atlas == oldTexture.get())
            region->atlas = newTexture.get();
    };
    for (const auto& [id, region] : m_texturesCached)
        move(region);
    for (const auto& [areaSize, regions] : group.inactiveTextures)
        for (const auto& region : regions)
            move(region);

    if (size.width() > old.width())
        addFreeRegion({ old.width(), 0, size.width() - old.width(), old.height(), index }, smooth);
    if (size.height() > old.height())
        addFreeRegion({ 0, old.height(), size.width(), size.height() - old.height(), index }, smooth);

    m_oldLayers.emplace_back(std::move(layer.framebuffer), Timer{});
    layer.framebuffer = std::move(larger);
    layer.size = size;
}

void TextureAtlas::flush() {
    static CoordsBuffer buffer;

    if (!m_oldLayers.empty()) {
        std::erase_if(m_oldLayers, [](const OldLayer& layer) { return layer.since.ticksElapsed() > OLD_LAYER_MS; });
    }

    for (auto i = -1; ++i < AtlasFilter::ATLAS_FILTER_COUNT;) {
        auto& group = m_filterGroups[i];

        if (group.full) {
            makeRoom(i == AtlasFilter::ATLAS_FILTER_LINEAR);
            // (textures were bound behind the painter's back)
            g_painter->resetTexture();
        }

        const int pad = i == AtlasFilter::ATLAS_FILTER_LINEAR ? SMOOTH_PADDING : 0;

        for (auto& layer : group.layers) {
            if (!layer.textures.empty()) {
                layer.framebuffer->bind();
                glDisable(GL_BLEND);
                for (const auto& texture : layer.textures) {
                    const int x = texture->x;
                    const int y = texture->y;
                    const int w = texture->width;
                    const int h = texture->height;

                    const Rect dest = { x - pad, y - pad, Size{ w + pad * 2, h + pad * 2 } };

                    g_painter->clearRect(Color::alpha, dest);

                    if (pad > 0) {
                        buffer.clear();
                        buffer.addRect(dest, { -pad, -pad, w + pad * 2, h + pad * 2 });
                        g_painter->setTexture(texture->textureID, texture->transformMatrixId);
                        g_painter->drawCoords(buffer, DrawMode::TRIANGLE_STRIP);
                    }

                    buffer.clear();
                    buffer.addRect({ x, y, Size{ w, h } }, { 0, 0, w, h });
                    g_painter->setTexture(texture->textureID, texture->transformMatrixId);
                    g_painter->drawCoords(buffer, DrawMode::TRIANGLE_STRIP);

                    texture->enabled.store(true, std::memory_order_relaxed);
                }
                glEnable(GL_BLEND);
                layer.textures.clear();
                layer.framebuffer->release();
            }
        }
    }
}

void TextureAtlas::startAgain()
{
    const auto putAway = [this](std::unique_ptr<AtlasRegion>& region) {
        region->enabled = false;
        m_oldRegions.emplace_back(std::move(region));
    };

    for (auto& [id, region] : m_texturesCached)
        putAway(region);
    m_texturesCached.clear();

    // (the first layer of each is made when something finds no room)
    for (auto& group : m_filterGroups) {
        for (auto& [size, regions] : group.inactiveTextures)
            for (auto& region : regions)
                putAway(region);
        group.inactiveTextures.clear();
        group.freeRegions.clear();
        group.freeRegionsBySize.clear();
        group.layers.clear();
        group.full = false;
    }
    m_oldLayers.clear();

    m_size = { std::min<int>(m_size.width(), SMALLER_SIZE), std::min<int>(m_size.height(), SMALLER_SIZE) };
}

std::string TextureAtlas::getStats() const
{
    std::stringstream ss;
    ss << "size=" << m_size.width() << "x" << m_size.height()
        << " cached=" << m_texturesCached.size();

    for (int i = 0; i < ATLAS_FILTER_COUNT; ++i) {
        const auto& group = m_filterGroups[i];
        size_t textures = 0;
        size_t pixels = 0;
        for (const auto& layer : group.layers) {
            textures += layer.textures.size();
            pixels += layer.size.area();
        }
        ss << " | " << (i == ATLAS_FILTER_LINEAR ? "linear" : "nearest")
            << ":layers=" << group.layers.size()
            << " video=" << (pixels * 4 >> 20) << "MB"
            << " textures=" << textures
            << " free=" << group.freeRegions.size()
            << " inactive=" << group.inactiveTextures.size();
    }

    return ss.str();
}
