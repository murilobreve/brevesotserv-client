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

#include "drawpoolmanager.h"

#include "graphics.h"
#include "painter.h"
#include "textureatlas.h"
#include <framework/core/configmanager.h>

#ifdef __EMSCRIPTEN__
#include <emscripten/heap.h>
#endif

thread_local static uint8_t CURRENT_POOL = static_cast<uint8_t>(DrawPoolType::LAST);

void resetSelectedPool() {
    CURRENT_POOL = static_cast<uint8_t>(DrawPoolType::LAST);
}

DrawPoolManager g_drawPool;

void DrawPoolManager::init(const uint16_t spriteSize)
{
    if (spriteSize != 0)
        m_spriteSize = spriteSize;

    // (int: some cards take textures of 32768, which came out negative, and the
    // map had no atlas on them)
    int mapAtlasSize = g_configs.getPublicConfig().graphics.mapAtlasSize;
    int foregroundAtlasSize = g_configs.getPublicConfig().graphics.foregroundAtlasSize;

    // The light mode (softgl.h) has no use for them: to change the picture it draws
    // from costs it nothing, and they are of the computer's own memory there
    if (SoftGL::on)
        mapAtlasSize = foregroundAtlasSize = -1;

    if (mapAtlasSize == 0)
        mapAtlasSize = g_graphics.getMaxTextureSize();

    if (foregroundAtlasSize == 0)
        foregroundAtlasSize = g_graphics.getMaxTextureSize();

#ifdef __EMSCRIPTEN__
    // (browser) a phone or an old computer, where the page asked for less memory
    // (browser/shell.html): a layer of 4096 is 64 MB of video memory, the next
    // size is 256. A second one is made when it is full.
    if (emscripten_get_heap_size() < 1500u << 20)
        mapAtlasSize = std::min(mapAtlasSize, 4096);
#endif

    auto atlasMap = mapAtlasSize > 0 ? std::make_shared<TextureAtlas>(Fw::TextureAtlasType::MAP, mapAtlasSize) : nullptr;
    auto atlasForeground = foregroundAtlasSize > 0 ? std::make_shared<TextureAtlas>(Fw::TextureAtlasType::FOREGROUND, foregroundAtlasSize, true) : nullptr;

    // Create Pools
    for (int8_t i = -1; ++i < static_cast<uint8_t>(DrawPoolType::LAST);) {
        auto pool = m_pools[i] = DrawPool::create(static_cast<DrawPoolType>(i));

        switch (static_cast<DrawPoolType>(i)) {
            case DrawPoolType::MAP:
                pool->m_atlas = atlasMap;
                break;

            case DrawPoolType::FOREGROUND:
            case DrawPoolType::FOREGROUND_MAP:
            case DrawPoolType::CREATURE_INFORMATION:
                pool->m_atlas = atlasForeground;
                break;

            default: break;
        }
    }
}

void DrawPoolManager::terminate() const
{
    // Destroy Pools
    for (int_fast8_t i = -1; ++i < static_cast<uint8_t>(DrawPoolType::LAST);) {
        delete m_pools[i];
    }
}

DrawPoolType DrawPoolManager::getCurrentType() const { return static_cast<DrawPoolType>(CURRENT_POOL); }
bool DrawPoolManager::isValid() const { return CURRENT_POOL < static_cast<uint8_t>(DrawPoolType::LAST); }
DrawPool* DrawPoolManager::getCurrentPool() const { return m_pools[CURRENT_POOL]; }
void DrawPoolManager::select(DrawPoolType type) { CURRENT_POOL = static_cast<uint8_t>(type); }
bool DrawPoolManager::isPreDrawing() const { return CURRENT_POOL != static_cast<uint8_t>(DrawPoolType::LAST); }
bool DrawPoolManager::shaderNeedFramebuffer() const { return getCurrentPool()->getCurrentState().shaderProgram && getCurrentPool()->getCurrentState().shaderProgram->useFramebuffer(); }

void DrawPoolManager::draw()
{
    if (m_size != g_graphics.getViewportSize()) {
        m_size = g_graphics.getViewportSize();
        m_transformMatrix = g_painter->getTransformMatrix(m_size);
        g_painter->setResolution(m_size, m_transformMatrix);
    }

    // While the panel of the map changes its size, the hole of the interface and the
    // map do not always match for a moment: what was between them kept the pictures
    // of before, one over the other.
    if (m_mapPlaceTimer.ticksElapsed() < 1000) {
        g_painter->resetState();
        g_painter->clear(Color::black);
    }

    for (int8_t i = -1; ++i < static_cast<uint8_t>(DrawPoolType::LAST);) {
        drawPool(static_cast<DrawPoolType>(i));
    }
}

void DrawPoolManager::drawObject(DrawPool* pool, const DrawPool::DrawObject& obj)
{
    if (obj.action) {
        obj.action();
    } else if (obj.coords) {
        obj.state.execute(pool);
        g_painter->drawCoords(*obj.coords, DrawMode::TRIANGLES);
    }
}

void DrawPoolManager::addTexturedCoordsBuffer(const TexturePtr& texture, const CoordsBufferPtr& coords, const Color& color) const
{
    getCurrentPool()->add(color, texture, DrawPool::DrawMethod{}, coords);
}

void DrawPoolManager::addTexturedRect(const Rect& dest, const TexturePtr& texture, const Rect& src, const Color& color) const
{
    if (dest.isEmpty() || src.isEmpty()) {
        getCurrentPool()->resetOnlyOnceParameters();
        return;
    }

    getCurrentPool()->add(color, texture, DrawPool::DrawMethod{
        .type = DrawPool::DrawMethodType::RECT,
        .dest = dest, .src = src
    });
}

void DrawPoolManager::addUpsideDownTexturedRect(const Rect& dest, const TexturePtr& texture, const Rect& src, const Color& color) const
{
    if (dest.isEmpty() || src.isEmpty()) {
        getCurrentPool()->resetOnlyOnceParameters();
        return;
    }

    getCurrentPool()->add(color, texture, DrawPool::DrawMethod{ .type = DrawPool::DrawMethodType::UPSIDEDOWN_RECT, .dest =
                              dest,
                              .src = src
                          });
}

void DrawPoolManager::addTexturedRepeatedRect(const Rect& dest, const TexturePtr& texture, const Rect& src, const Color& color) const
{
    if (dest.isEmpty() || src.isEmpty()) {
        getCurrentPool()->resetOnlyOnceParameters();
        return;
    }

    getCurrentPool()->add(color, texture, DrawPool::DrawMethod{ .type = DrawPool::DrawMethodType::REPEATED_RECT, .dest =
                              dest,
                              .src = src
                          });
}

void DrawPoolManager::addFilledRect(const Rect& dest, const Color& color) const
{
    if (dest.isEmpty()) {
        getCurrentPool()->resetOnlyOnceParameters();
        return;
    }

    getCurrentPool()->add(color, nullptr, DrawPool::DrawMethod{ .type = DrawPool::DrawMethodType::RECT, .dest = dest });
}

void DrawPoolManager::addFilledTriangle(const Point& a, const Point& b, const Point& c, const Color& color) const
{
    if (a == b || a == c || b == c) {
        getCurrentPool()->resetOnlyOnceParameters();
        return;
    }

    getCurrentPool()->add(color, nullptr, DrawPool::DrawMethod{
            .type = DrawPool::DrawMethodType::TRIANGLE,
            .a = a,
            .b = b,
            .c = c
     });
}

void DrawPoolManager::addBoundingRect(const Rect& dest, const Color& color, const uint16_t innerLineWidth) const
{
    if (dest.isEmpty() || innerLineWidth == 0) {
        getCurrentPool()->resetOnlyOnceParameters();
        return;
    }

    getCurrentPool()->add(color, nullptr, DrawPool::DrawMethod{
        .type = DrawPool::DrawMethodType::BOUNDING_RECT,
        .dest = dest,
        .intValue = innerLineWidth
    });
}

void DrawPoolManager::preDraw(const DrawPoolType type, const std::function<void()>& f, const std::function<void()>& beforeRelease, const Rect& dest, const Rect& src, const Color& colorClear)
{
    select(type);
    const auto pool = getCurrentPool();

    pool->resetState();

    if (f) f();

    if (beforeRelease)
        beforeRelease();

    if (pool->hasFrameBuffer()) {
        // Where it goes on the screen is part of the picture: with nothing moving on
        // the map, a new size of its panel was not a change, and the old picture
        // stayed with the old size inside the new hole of the interface.
        size_t place = dest.isValid() ? dest.hash() : 0;
        if (src.isValid())
            stdext::hash_union(place, src.hash());

        addAction([this, type, pool, dest, src, colorClear] {
            if (type == DrawPoolType::MAP && m_mapPlace != dest) {
                m_mapPlace = dest;
                m_mapPlaceTimer.restart();
            }
            pool->m_framebuffer->prepare(dest, src, colorClear);
        }, place);
    }

    pool->release();

    resetSelectedPool();
}

void DrawPoolManager::drawObjects(DrawPool* pool) {
    const auto hasFramebuffer = pool->hasFrameBuffer();

    const auto shouldRepaint = pool->shouldRepaint();
    if (!shouldRepaint && hasFramebuffer)
        return;

    if (hasFramebuffer)
        pool->m_framebuffer->bind();

    if (shouldRepaint) {
        SpinLock::Guard guard(pool->m_threadLock);
        pool->m_objectsDraw[0].swap(pool->m_objectsDraw[1]);
        pool->m_shouldRepaint.store(false, std::memory_order_relaxed);
    }

    for (auto& obj : pool->m_objectsDraw[1]) {
        drawObject(pool, obj);
    }

    if (hasFramebuffer) {
        pool->m_framebuffer->release();
    }

    if (pool->m_atlas)
        pool->m_atlas->flush();
}

void DrawPoolManager::drawPool(const DrawPoolType type) {
    const auto pool = get(type);

    if (!pool->isEnabled())
        return;

    drawObjects(pool);

    if (pool->hasFrameBuffer()) {
        g_painter->resetState();

        if (pool->m_beforeDraw) pool->m_beforeDraw();
        pool->m_framebuffer->draw();
        if (pool->m_afterDraw) pool->m_afterDraw();
    }
}

void DrawPoolManager::drawToSize(const int size, const Rect& dest, const bool sharp, const std::function<void(int times)>& draw, const uint8_t flipDirection) const {
    static constexpr int MOST_TIMES = 4;

    const int times = sharp && dest.width() > size ? std::min<int>((dest.width() + size - 1) / size, MOST_TIMES) : 1;
    const float scaleFactor = getScaleFactor();

    bindFrameBuffer(size * times);
    if (times > 1) setScaleFactor(scaleFactor * times);
    draw(times);
    if (times > 1) setScaleFactor(scaleFactor);
    releaseFrameBuffer(dest, flipDirection);
}

void DrawPoolManager::startAgain() const
{
    // (the other pools share the one of the windows)
    for (const auto type : { DrawPoolType::MAP, DrawPoolType::FOREGROUND }) {
        if (const auto& atlas = get(type)->m_atlas)
            atlas->startAgain();
    }
    for (auto* pool : m_pools)
        pool->startAgain();
}

void DrawPoolManager::removeTextureFromAtlas(uint32_t id, bool smooth) {
    for (auto pool : m_pools) {
        if (pool->m_atlas)
            pool->m_atlas->removeTexture(id, smooth);
    }
}

std::string DrawPoolManager::getAtlasStats() const
{
#ifdef __EMSCRIPTEN__
    if (SoftGL::on)
        return fmt::format("light mode, {} MB of pictures", SoftGL::memory() >> 20);
#endif

    std::stringstream ss;
    const auto* mapAtlas = get(DrawPoolType::MAP)->getAtlas();
    const auto* fgAtlas = get(DrawPoolType::FOREGROUND)->getAtlas();

    ss << "map=" << (mapAtlas ? mapAtlas->getStats() : "disabled");
    ss << " | fg=" << (fgAtlas ? fgAtlas->getStats() : "disabled");
    return ss.str();
}