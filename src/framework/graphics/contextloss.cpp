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

#ifdef __EMSCRIPTEN__

#include "contextloss.h"

#include "drawpoolmanager.h"
#include "framebuffer.h"
#include "painter.h"
#include "shaderprogram.h"
#include "texture.h"

#include <client/minimap.h>
#include <client/satellitemap.h>
#include <client/thingtypemanager.h>
#include <framework/core/logger.h>
#include <framework/stdext/time.h>

#include <emscripten/em_asm.h>
#include <emscripten/html5_webgl.h>

// for how long the player looks at a picture that stands still, at most: then
// the page opens the game again (ms)
static constexpr int PATIENCE = 10 * 1000;

// a card taken away this many times in this time (ms) will be again: there the
// page opens the game again too
static constexpr int TOO_MANY = 7;
static constexpr int TOO_MANY_TIME = 3 * 60 * 1000;

// how long a phone keeps the game's pictures in the background (ms): less than
// that is somebody who only answered a message
static constexpr int KEPT_HIDDEN = 45 * 1000;

// how many times the browser said that it took the card (its event counts here)
static std::atomic<int> s_taken{ 0 };

// the thread that prepares the drawing is asked to wait (the number of the
// request, 0 for none), and the last request it waited for
static std::atomic<int> s_asked{ 0 };
static std::atomic<int> s_waiting{ 0 };

// of the thread that draws
static struct
{
    bool here{ false }; // the context lives in this thread
    bool away{ false };
    bool gaveUp{ false };
    bool resting{ false }; // it was the game that gave it back (setHidden)
    int taken{ 0 };
    int request{ 0 };
    ticks_t since{ 0 };
    ticks_t lastPoll{ 0 };
    ticks_t waited{ 0 };
    ticks_t firstTime{ 0 };
    int times{ 0 };
} s_state;

bool ContextLoss::isLost()
{
    // (without one on this thread the question would be answered with "lost")
    const auto context = emscripten_webgl_get_current_context();
    return context && emscripten_is_webgl_context_lost(context);
}

void ContextLoss::init()
{
    // clang-format off
    s_state.here = EM_ASM_INT({
        // (a browser that cannot draw in this thread has its context in the page's)
        if (typeof GLctx == "undefined" || !GLctx) return 0;
        // who does not say this gets no other card
        GLctx.canvas.addEventListener("webglcontextlost", function(event) {
            event.preventDefault();
            Atomics.add(HEAP32, $0 >> 2, 1);
        });
        // For setHidden, where it is worth it and known to work: Chrome and its
        // like in Android. (An iPhone stops the page before that, and WebKit's
        // own tests of a context given back in a worker fail there.)
        var agent = navigator.userAgent;
        if (agent.indexOf("Android") >= 0 && agent.indexOf("Chrome/") >= 0)
            Module["mythosContext"] = ({ loser: GLctx.getExtension("WEBGL_lose_context"), timer: 0 });
        return 1;
    }, &s_taken) != 0;
    // clang-format on
}

bool ContextLoss::poll()
{
    if (s_state.gaveUp)
        return false;

    if (!s_state.here) {
        // each question goes to the page's thread, and nothing is made again there
        const auto now = stdext::millis();
        if (now - s_state.lastPoll >= 1000) {
            s_state.lastPoll = now;
            if (isLost())
                giveUp();
        }
        return !s_state.gaveUp;
    }

    const bool lost = isLost();
    if (!s_state.away) {
        // (it may have come and gone while the page was in the background)
        if (!lost && s_state.taken == s_taken.load(std::memory_order_relaxed))
            return true;
        begin();
        if (s_state.gaveUp)
            return false;
    }

    // (a page in the background gets no frames: that time is not waiting)
    const auto now = stdext::millis();
    s_state.waited += std::min<ticks_t>(now - s_state.lastPoll, 250);
    s_state.lastPoll = now;

    if (!lost) {
        s_asked.store(s_state.request, std::memory_order_release);
        if (s_waiting.load(std::memory_order_acquire) == s_state.request) {
            s_state.taken = s_taken.load(std::memory_order_relaxed);
            makeAllAgain();
            s_state.away = s_state.resting = false;
            s_asked.store(0, std::memory_order_release);

            // clang-format off
            MAIN_THREAD_ASYNC_EM_ASM({
                if (window.mythosPictureAway) window.mythosPictureAway(false);
            });
            // clang-format on
            g_logger.info("The picture is back: {} ms without it, {} ms to make it again", now - s_state.since, stdext::millis() - now);
            return true;
        }
    }

    if (s_state.waited > PATIENCE)
        giveUp();
    return false;
}

void ContextLoss::begin()
{
    const auto now = stdext::millis();
    s_state.away = true;
    s_state.waited = 0;
    s_state.since = s_state.lastPoll = now;
    ++s_state.request;

    if (s_state.resting)
        return;

    g_logger.warning("The browser took the graphics card away (WebGL context lost)");
    // clang-format off
    MAIN_THREAD_ASYNC_EM_ASM({
        if (window.mythosPictureAway) window.mythosPictureAway(true);
    });
    // clang-format on

    if (s_state.times == 0 || now - s_state.firstTime > TOO_MANY_TIME) {
        s_state.firstTime = now;
        s_state.times = 0;
    }
    if (++s_state.times >= TOO_MANY)
        giveUp();
}

void ContextLoss::giveUp()
{
    s_state.gaveUp = true;
    s_asked.store(0, std::memory_order_release);
    g_logger.error("The graphics card did not come back: nothing is drawn any more");
    // clang-format off
    MAIN_THREAD_ASYNC_EM_ASM({
        if (window.mythosContextLost) window.mythosContextLost();
    });
    // clang-format on
}

void ContextLoss::waitHere()
{
    while (const int request = s_asked.load(std::memory_order_acquire)) {
        s_waiting.store(request, std::memory_order_release);
        stdext::millisleep(1);
    }
}

void ContextLoss::makeAllAgain()
{
    // clang-format off
    EM_ASM({
        // The numbers the game knows its objects by are never given again: what
        // it still deletes of the old ones is nothing.
        (["buffers", "programs", "shaders", "framebuffers", "renderbuffers", "textures", "vaos"]).forEach(function(kind) {
            GL[kind].fill(null);
        });
        // and emscripten's own: what it copies the vertices to, the extensions
        GL.generateTempBuffers(false, GL.currentContext);
        GL.currentContext.initExtensionsDone = false;
        GL.initExtensions(GL.currentContext);
        GLctx.currentProgram = null;
    });
    // clang-format on

    // blending is always enabled (Graphics::init)
    glEnable(GL_BLEND);

    // The atlases first: what goes with them is not made again. A card that ran
    // out of memory gets smaller ones.
    g_drawPool.startAgain(!s_state.resting);
    g_things.forgetTextures();
    g_minimap.forgetTextures();
    g_satelliteMap.forgetTextures();

    ShaderProgram::forgetAll();
    Texture::makeAllAgain();
    FrameBuffer::makeAllAgain();
    g_painter->startAgain();
}

void ContextLoss::setHidden(const bool hidden)
{
    // clang-format off
    EM_ASM({
        var context = Module["mythosContext"];
        if (!context || !context.loser) return;
        clearInterval(context.timer);
        if ($0) {
            context.timer = setTimeout(function() {
                if (GLctx.isContextLost()) return;
                HEAP8[$2] = 1;
                context.loser.loseContext();
            }, $1);
        } else if (HEAP8[$2]) {
            // (not taken yet while the browser has not said that it is gone)
            context.timer = setInterval(function() {
                if (GLctx.isContextLost()) context.loser.restoreContext();
                else clearInterval(context.timer);
            }, 50);
        }
    }, hidden, KEPT_HIDDEN, &s_state.resting);
    // clang-format on
}

#endif
