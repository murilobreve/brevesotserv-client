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

#include "garbagecollection.h"

#include "client/const.h"
#include "client/thingtype.h"
#include "client/thingtypemanager.h"
#include "framework/graphics/declarations.h"
#include "framework/graphics/texture.h"
#include "framework/graphics/texturemanager.h"
#include "framework/graphics/animatedtexture.h"
#include "framework/luaengine/luainterface.h"
#include "framework/util/stats.h"

constexpr uint32_t LUA_TIME = 15 * 60 * 1000; // 15min
constexpr uint32_t WIDGET_TIME = 2 * 1000; // 2sec
constexpr int WIDGET_GROWTH = 15000;
constexpr uint32_t TEXTURE_TIME = 30 * 60 * 1000; // 30min
constexpr uint32_t THINGTYPE_TIME = 2 * 1000; // 2seg

Timer lua_timer, widget_timer, texture_timer, drawpool_timer, thingtype_timer;

void GarbageCollection::poll() {
    if (canCheck(thingtype_timer, THINGTYPE_TIME))
        thingType();

    if (canCheck(texture_timer, TEXTURE_TIME))
        texture();

    if (canCheck(lua_timer, LUA_TIME))
        lua();

    if (canCheck(widget_timer, WIDGET_TIME))
        widgets();
}

// A destroyed widget the scripts touched stays in memory, with its item and
// its 6 KB, until the scripts' collector runs. That one only looks at the
// memory of the scripts, which hardly grows: one game stopped with 226,000
// widgets in 1500 MB and 42 MB of scripts (2026-12-30). So it also runs when
// many widgets were made since the last time.
void GarbageCollection::widgets() {
    static int afterLast = 0;

    const int alive = g_stats.getAliveWidgets();
    afterLast = std::min<int>(afterLast, alive);
    if (alive - afterLast < WIDGET_GROWTH)
        return;

    lua();
    lua_timer.restart();
    afterLast = g_stats.getAliveWidgets();
}

void GarbageCollection::lua() {
    g_lua.collectGarbage();
}

void GarbageCollection::texture(const uint32_t idleTime) {
    // the thread that draws goes through these lists too
    std::unique_lock lock(g_textures.m_mutex);
    std::erase_if(g_textures.m_textures, [idleTime](const auto& item) {
        const auto& [key, tex] = item;
        // an animated one is in the list of the animated too: asked for by
        // one alone it was never freed, with all of its frames
        return tex.use_count() == (tex->isAnimatedTexture() ? 2 : 1) && tex->m_lastTimeUsage.ticksElapsed() > idleTime;
    });

    // (its own type: as a TexturePtr each one was a copy made for the call, which
    // counted as someone using it. None ever left this list, and the next time the
    // effect showed up its picture was made again: 5000 in 90 minutes, 2026-12-31)
    std::erase_if(g_textures.m_animatedTextures, [idleTime](const AnimatedTexturePtr& tex) {
        return tex.use_count() == 1 && tex->m_lastTimeUsage.ticksElapsed() > idleTime;
    });
}

void GarbageCollection::thingType() {
    static constexpr uint16_t
        IDLE_TIME = 60 * 1000, // Maximum time it can be idle, default 60 seconds.
        AMOUNT_PER_CHECK = 500; // maximum number of objects to be checked.

    static uint8_t category{ ThingLastCategory };
    static size_t index = 0;

    if (category == ThingLastCategory)
        category = ThingCategoryItem;

    const auto& thingTypes = g_things.m_thingTypes[category];
    const size_t limit = std::min<size_t>(index + AMOUNT_PER_CHECK, thingTypes.size());

    while (index < limit) {
        auto& thing = thingTypes[index];
        // the time first: a thing in use may be loading on another thread
        if (thing->getLastTimeUsage().ticksElapsed() > IDLE_TIME && thing->hasTexture()) {
            thing->unload();
        }
        ++index;
    }

    if (limit == thingTypes.size()) {
        index = 0;
        ++category;
    }
}