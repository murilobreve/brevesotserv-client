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

#include "paperdoll.h"
#include "animator.h"
#include "thingtype.h"

#include <framework/graphics/paintershaderprogram.h>
#include <framework/graphics/shadermanager.h>
#include <framework/core/clock.h>
#include <framework/graphics/drawpoolmanager.h>

#include "weaponcycle.h"
#include "gameconfig.h"
#include <framework/core/asyncdispatcher.h>
#include <framework/core/filestream.h>
#include <framework/core/resourcemanager.h>
#include <framework/graphics/image.h>
#include <framework/graphics/texture.h>
#include <atomic>
#include <mutex>
#include <unordered_map>

// Clones of the same equipped look share one atlas. Only worn weapons keep
// textures alive, and the ordinary sprite remains available while loading.
struct PaperdollWeapon
{
    WeaponCycle::Sequence sequence;
    TexturePtr texture;
    std::atomic_bool ready{false};

    static std::shared_ptr<PaperdollWeapon> acquire(const uint16_t look)
    {
        static std::mutex mutex;
        static std::unordered_map<uint16_t, std::weak_ptr<PaperdollWeapon>> cache;
        std::shared_ptr<PaperdollWeapon> result;
        {
            const std::lock_guard<std::mutex> guard(mutex);
            auto& entry = cache[look];
            if (auto existing = entry.lock())
                return existing;
            result = std::make_shared<PaperdollWeapon>();
            entry = result;
        }
        if (g_asyncDispatcher)
            g_asyncDispatcher->detach_task([result, look] { result->load(look); });
        else
            result->load(look);
        return result;
    }

    void load(const uint16_t look)
    {
        try {
            const auto path = std::string("/things/custom/weapon-cycles/") + std::to_string(look / 16) + ".otpkg";
            if (!g_resources.fileExists(path))
                return;
            const auto file = g_resources.openFile(path);
            const uint32_t size = file->size();
            if (size < 128)
                return;
            file->seek((look % 16) * 8);
            const uint32_t offset = file->getU32();
            const uint32_t length = file->getU32();
            if (offset < 128 || offset > size || !length || length > size - offset || length > 2 * 1024 * 1024)
                return;
            file->seek(offset);
            std::string record(length, '\0');
            if (file->read(record.data(), 1, length) != static_cast<int>(length))
                return;
            const auto png = sequence.decode(look, record);
            if (png.empty())
                return;
            const auto image = Image::loadPNG(png.data(), png.size());
            if (!image)
                return;
            texture = std::make_shared<Texture>(image, false, false);
            ready.store(true, std::memory_order_release);
        } catch (const std::exception& ex) {
            g_logger.warning("Could not load weapon cycle {}: {}", look, ex.what());
        }
    }

    void draw(ThingType* thing, const Point& point, const Color& color, const WeaponCycle::Cell& cell) const
    {
        if (cell.width == 0 || cell.height == 0) {
            g_drawPool.resetOnlyOnceParameters();
            return;
        }
        const auto scale = g_drawPool.getScaleFactor();
        const Rect source(Point(cell.u, cell.v), Size(cell.width, cell.height));
        const Point offset = Point(cell.x, cell.y) - thing->getDisplacement() -
            (thing->getSize().toPoint() - Point(1)) * g_gameConfig.getSpriteSize();
        const Rect target(point + offset * scale, source.size() * scale);
        const auto tint = thing->getOpacity() < 1.f ? Color(color, thing->getOpacity()) : color;
        if (g_drawPool.shaderNeedFramebuffer())
            thing->drawWithFrameBuffer(texture, target, source, tint);
        else
            g_drawPool.addTexturedRect(target, texture, source, tint);
    }
};

PaperdollPtr Paperdoll::clone()
{
    auto obj = std::make_shared<Paperdoll>();
    *(obj.get()) = *this;
    if (!obj->m_weaponCycle && m_priority == 6 && m_onlyAddon && (m_addons & 1u) &&
        m_useMountPattern && m_thingId >= 3724 && m_thingId <= 4463)
        obj->m_weaponCycle = PaperdollWeapon::acquire(m_thingId);

    return obj;
}

void Paperdoll::draw(const Point& dest, uint16_t animationPhase, bool mount, bool isOnTop, bool drawThings, const Color& color, LightView* lightView) {
    if (!m_thingType)
        return;

    if (mount && !m_showOnMount)
        return;

    const auto& dirControl = m_offsetDirections[mount][m_direction];
    const bool cycle = drawThings && m_weaponCycle && m_onlyAddon && (m_addons & 1u) && m_priority == 6 &&
                       m_useMountPattern && m_weaponCycle->ready.load(std::memory_order_acquire);
    const bool splitNorth = cycle && dirControl.onTop && m_direction == Otc::North &&
                            !m_weaponCycle->sequence.isRevisedAxe();
    if (dirControl.onTop != isOnTop && !splitNorth)
        return;

    if (!m_useMountPattern)
        mount = false;

    if (!m_canDrawOnUI && g_drawPool.getCurrentType() == DrawPoolType::FOREGROUND)
        return;

    if (m_shader) g_drawPool.setShaderProgram(m_shader, true, nullptr, m_shaderStrength);
    if (m_opacity < 100) g_drawPool.setOpacity(getOpacity(), true);

    const auto& point = dest - (dirControl.offset * g_drawPool.getScaleFactor());
    const int animation = animationPhase == 0 ? getCurrentAnimationPhase() : animationPhase;

    const auto oldScaleFactor = g_drawPool.getScaleFactor();

    // The parent scale already includes the creature's size. Keep the layer
    // anchored to the body and apply only its relative size adjustment.
    g_drawPool.setScaleFactor(oldScaleFactor * m_sizeFactor);

    if (cycle) {
        // The item effect follows wall time, independently of the nine body
        // poses. A change of direction, walking or mounting never restarts it.
        const auto cell = m_weaponCycle->sequence.sample(g_clock.millis(), animationPhase % 9,
                                                        mount, static_cast<unsigned>(m_direction));
        if (splitNorth) {
            const auto parts = WeaponCycle::Sequence::northParts(cell, m_thingId, animationPhase % 9, mount);
            if (isOnTop) {
                m_weaponCycle->draw(m_thingType, point, color, parts[2]);
            } else {
                m_weaponCycle->draw(m_thingType, point, color, parts[0]);
                if (parts[1].width && parts[1].height) {
                    if (m_shader) g_drawPool.setShaderProgram(m_shader, true, nullptr, m_shaderStrength);
                    if (m_opacity < 100) g_drawPool.setOpacity(getOpacity(), true);
                    m_weaponCycle->draw(m_thingType, point, color, parts[1]);
                }
            }
        } else {
            m_weaponCycle->draw(m_thingType, point, color, cell);
        }
    } else if (!drawThings) {
        m_thingType->draw(point, 0, m_direction, 0, 0, animation, color, false, lightView);
    } else {
        if (!m_onlyAddon)
            m_thingType->draw(point, 0, m_direction, 0, 0, animation, color, drawThings, lightView);

        for (int yPattern = 0; yPattern < m_thingType->getNumPatternY(); ++yPattern) {
            if (yPattern == 0 && m_onlyAddon)
                continue;

            // continue if we dont have this addon
            if (yPattern > 0 && !(m_addons & (1 << (yPattern - 1))))
                continue;

            if (m_shader)
                g_drawPool.setShaderProgram(m_shader, true, nullptr, m_shaderStrength);

            m_thingType->draw(point, 0, m_direction, yPattern, static_cast<uint8_t>(mount), animation, color);

            if (m_thingType->getLayers() > 1) {
                g_drawPool.setCompositionMode(CompositionMode::MULTIPLY);
                m_thingType->draw(point, SpriteMaskYellow, m_direction, yPattern, static_cast<uint8_t>(mount), animation, getHeadColor());
                m_thingType->draw(point, SpriteMaskRed, m_direction, yPattern, static_cast<uint8_t>(mount), animation, getBodyColor());
                m_thingType->draw(point, SpriteMaskGreen, m_direction, yPattern, static_cast<uint8_t>(mount), animation, getLegsColor());
                m_thingType->draw(point, SpriteMaskBlue, m_direction, yPattern, static_cast<uint8_t>(mount), animation, getFeetColor());
                g_drawPool.resetCompositionMode();
            }
        }
    }

    g_drawPool.setScaleFactor(oldScaleFactor);
}

void Paperdoll::drawLight(const Point& dest, bool mount, LightView* lightView) {
    if (!lightView) return;

    const auto& dirControl = m_offsetDirections[mount][m_direction];
    draw(dest, 0, mount, dirControl.onTop, false, Color::white, lightView);
}

int Paperdoll::getCurrentAnimationPhase()
{
    if (!m_thingType)
        return 0;

    const auto* animator = m_thingType->getIdleAnimator();
    if (!animator && m_thingType->isAnimateAlways())
        animator = m_thingType->getAnimator();

    if (animator)
        return animator->getPhaseAt(m_animationTimer, getSpeed());

    if (m_thingType->isCreature() && m_thingType->isAnimateAlways()) {
        const int animationPhases = m_thingType->getAnimationPhases();
        const float speed = getSpeed();
        if (animationPhases <= 0 || speed <= 0.f) return 0;

        const int ticksPerFrame = std::max<int>(1, static_cast<int>(std::round((1000.0 / animationPhases) / speed)));
        const long long animationPeriod = static_cast<long long>(ticksPerFrame) * animationPhases;
        if (animationPeriod <= 0) return 0;

        return static_cast<int>((g_clock.millis() % animationPeriod) / ticksPerFrame);
    }

    return 0;
}

void Paperdoll::setShader(const std::string_view name) { m_shader = g_shaders.getShader(name); }

void Paperdoll::reset() {
    m_weaponCycle.reset();
    m_onlyAddon = false;
    m_canDrawOnUI = true;

    m_addons = 0;
    m_sizeFactor = 1.f;
    for (auto& pattern : m_offsetDirections)
        pattern.fill(DirControl());
}

void Paperdoll::setOnTop(bool onTop) {
    for (auto& pattern : m_offsetDirections)
        for (auto& control : pattern)
            control.onTop = onTop;
}

void Paperdoll::setOffset(int16_t x, int16_t y) {
    for (auto& control : m_offsetDirections[0])
        control.offset = { x, y };
}

void Paperdoll::setOnTopByDir(Otc::Direction direction, bool onTop) {
    m_offsetDirections[0][direction].onTop = onTop;
}

void Paperdoll::setMountOffset(int16_t x, int16_t y) {
    for (auto& control : m_offsetDirections[1])
        control.offset = { x, y };
}

void Paperdoll::setMountOnTopByDir(Otc::Direction direction, bool onTop) {
    m_offsetDirections[1][direction].onTop = onTop;
}
