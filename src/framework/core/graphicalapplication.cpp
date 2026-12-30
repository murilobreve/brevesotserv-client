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

#include "graphicalapplication.h"

#include "asyncdispatcher.h"
#include "clock.h"
#include "eventdispatcher.h"
#include "framework/graphics/declarations.h"
#include "garbagecollection.h"
#include "client/game.h"
#include "framework/graphics/drawpoolmanager.h"
#include "framework/graphics/graphics.h"
#include "framework/graphics/image.h"
#include "framework/graphics/particlemanager.h"
#include "framework/graphics/texturemanager.h"
#include "framework/input/mouse.h"
#include "framework/platform/win32videoloss.h"
#include "framework/ui/uimanager.h"
#include <framework/util/stats.h>

#ifdef FRAMEWORK_SOUND
#include <framework/sound/soundmanager.h>
#endif

#ifdef FRAMEWORK_VOICE
#include <framework/voice/voicemanager.h>
#endif

#ifdef __EMSCRIPTEN__
#include <emscripten/emscripten.h>
#endif
#include <framework/core/configmanager.h>
#include <framework/graphics/contextloss.h>
#include <framework/graphics/latepicture.h>
#include <framework/html/htmlmanager.h>
#include <framework/platform/browserpackage.h>
#include <framework/platform/platformwindow.h>

GraphicalApplication g_app;

// how many times a second the thread of the map goes round (events, network and
// the map's drawing): fewer in light mode, which has the processor for everything
static uint16_t mapThreadFps() { return SoftGL::on ? 200 : 500; }

#ifdef __EMSCRIPTEN__
// The light mode (graphics/softgl.h) draws with the processor, and on the computers
// it is for that is two cores for everything: the game, the network, the browser.
// So its pictures come at a steady pace, 30 a second, or fewer when they take so
// long that nothing would be left for the others; a quick computer gets 60. And
// none is made again while there is nothing new in it.
bool GraphicalApplication::beginSoftPicture()
{
    m_softFullRate = m_softPictureCost < (m_softFullRate ? 8.f : 5.f);
    const float period = m_softFullRate ? 1000.f / 60 : std::max(1000.f / 30, m_softPictureCost * 1.5f);
    const auto now = stdext::micros();
    const float since = (now - m_softPictureBegan) / 1000.f;

    // (the steps of the screen are not exact: a little early is on time)
    if (since < period - 4 || (since < 100 && !g_drawPool.hasNews()))
        return false;

    m_softPictureBegan = now;
    return true;
}

void GraphicalApplication::endSoftPicture()
{
    m_softPictureCost += ((stdext::micros() - m_softPictureBegan) / 1000.f - m_softPictureCost) * 0.1f;
}
#endif

void GraphicalApplication::init(std::vector<std::string>& args, ApplicationContext* context)
{
    Application::init(args, context);

    auto graphicalContext = static_cast<GraphicalApplicationContext*>(context);
    setDrawEvents(graphicalContext->getDrawEvents());

    // setup platform window
    g_window.init();
    g_window.hide();

    // set the window title color
    g_window.setTitleBarColor(Color::black);

    g_window.setOnResize([this](auto&& PH1) {
        if (!m_running) resize(PH1);
        else g_dispatcher.addEvent([&, PH1] { resize(PH1); });
    });

    g_window.setOnInputEvent([this](auto&& PH1) {
        if (!m_running) inputEvent(PH1);
        else g_dispatcher.addEvent([&, PH1] { inputEvent(PH1); });
    });

    g_window.setOnClose([this] { g_dispatcher.addEvent([this] { close(); }); });

    g_mouse.init();

    // initialize ui
    g_ui.init();

    // initialize graphics
    g_graphics.init();
    g_drawPool.init(graphicalContext->getSpriteSize());

    // fire first resize event
    resize(g_window.getSize());

#ifdef FRAMEWORK_SOUND
    // initialize sound
    g_sounds.init();
#endif

    m_mapProcessFrameCounter.init();
    m_graphicFrameCounter.init();
}

void GraphicalApplication::deinit()
{
    // hide the window because there is no render anymore
    g_window.hide();

    Application::deinit();
}

void GraphicalApplication::terminate()
{
#ifdef FRAMEWORK_VOICE
    // first: the voice engine raises Lua events and owns audio devices
    g_voice.terminate();
#endif

    // destroy particles
    g_particles.terminate();

    // destroy any remaining widget
    g_html.terminate();
    g_ui.terminate();

    Application::terminate();
    m_terminated = false;

#ifdef FRAMEWORK_SOUND
    // terminate sound
    g_sounds.terminate();
#endif

    g_mouse.terminate();

    // terminate graphics
    g_drawPool.terminate();
    g_graphics.terminate();
    g_window.terminate();

    m_terminated = true;
}

#ifdef __EMSCRIPTEN__
void GraphicalApplication::mainLoop() {
    if (m_stopping) {
        emscripten_cancel_main_loop();
        // The page reloads instead of running the desktop's exit (main.cpp),
        // which is what writes config.otml. The modules already keep their
        // state there as it changes (and saved on g_app.onExit, just run),
        // so write it now, then let IDBFS store the files before reloading:
        // a reload cuts a write still in progress. (The full deinit() hangs
        // here: its dispatcher shutdown never returns in the browser.)
        g_configs.saveSettings();
        // clang-format off
        MAIN_THREAD_EM_ASM({
            window.mythosLeaving = true;
            var done = false;
            var reload = function () {
                if (done) return;
                done = true;
                window.location.reload();
            };
            setTimeout(reload, 3000);
            try {
                FS.syncfs(false, reload);
            } catch (e) {
                reload();
            }
        });
        // clang-format on
        return;
    }

    // no graphics card for a moment: what this thread has to do needs one
    if (!ContextLoss::poll())
        return;

    mainPoll();

    if (!g_window.isVisible()) {
        stdext::millisleep(10);
        return;
    }

    const auto FPS = [this] {
        m_mapProcessFrameCounter.setTargetFps(g_window.vsyncEnabled() || getMaxFps() || getTargetFps() ? mapThreadFps() : 0u);
        return m_graphicFrameCounter.getFps();
    };

    if (SoftGL::on && !beginSoftPicture())
        return;

    {
        AutoStat s(STATS_RENDER, "DrawPool");
        g_drawPool.draw();
    }

    if (SoftGL::on) {
        AutoStat s(STATS_RENDER, "SwapBuffers");
        g_window.swapBuffers();
        endSoftPicture();
    }

    // The page takes its first screen away once the game's own is there
    // (shell.html): drawn with none of its pictures missing (the interface is
    // drawn ten times a second), or after three seconds of waiting for them.
    static bool shown = false;
    if (!shown && m_interfaceReady) {
        const auto now = stdext::millis();
        static const auto since = now;
        static auto lastMiss = now;
        static uint32_t missed = 0;
        static int frames = 0;
        if (const auto missedNow = LatePicture::getMissed(); missed != missedNow) {
            missed = missedNow;
            lastMiss = now;
        }
        shown = ++frames >= 3 && (now - lastMiss >= 150 || now - since >= 3000);
        if (shown) {
            // clang-format off
            MAIN_THREAD_ASYNC_EM_ASM({
                if (window.mythosShown) window.mythosShown();
            });
            // clang-format on
        }
    }

    if (m_graphicFrameCounter.update()) {
        g_dispatcher.addEvent([this, fps = FPS()] {
            g_lua.callGlobalField("g_app", "onFps", fps);
        });
    }
}
#endif

bool GraphicalApplication::canDrawMap() const {
    using enum DrawPoolType;

    if (!m_drawEvents->canDraw(MAP))
        return false;

    // FOREGROUND is here only because of attached widgets on the map (like tile widgets)
    static constexpr std::array<DrawPoolType, 5> types{ MAP, LIGHT, FOREGROUND_MAP, CREATURE_INFORMATION, FOREGROUND };

    for (DrawPoolType type : types) {
        if (g_drawPool.isDrawing(type))
            return false;
    }
    return true;
}

void GraphicalApplication::run()
{
    // run the first poll
    mainPoll();
    poll();

    // show window
    g_window.show();

    // run the second poll
    mainPoll();
    poll();

    g_lua.callGlobalField("g_app", "onRun");

#ifndef __EMSCRIPTEN__
    const auto FPS = [this] {
        m_mapProcessFrameCounter.setTargetFps(g_window.vsyncEnabled() || getMaxFps() || getTargetFps() ? mapThreadFps() : 0u);
        return m_graphicFrameCounter.getFps();
    };
#endif
    // THREAD - POOL & MAP
    const auto& mapThread = g_asyncDispatcher->submit_task([this] {
        BS::multi_future<void> tasks;

        g_luaThreadId = g_eventThreadId = stdext::getThreadId();
        while (!m_stopping) {
#ifdef __EMSCRIPTEN__
            ContextLoss::waitHere();
#endif
            poll();

#ifdef __EMSCRIPTEN__
            // the files still being downloaded leave room for the game's traffic
            g_browserPackage.setPlaying(g_game.isOnline());
#endif

            if (!g_window.isVisible()) {
                stdext::millisleep(10);
                continue;
            }

            if (g_game.isOnline()) {
                AutoStat s(STATS_RENDER, "DrawPreload");
                m_drawEvents->preLoad();
            }

            bool canDrawForeground = !g_drawPool.isDrawing(DrawPoolType::FOREGROUND) && m_drawEvents->canDraw(DrawPoolType::FOREGROUND);

            if (!g_game.isOnline() && canDrawForeground) {
                AutoStat s(STATS_RENDER, "DrawForegroundUI");
                g_ui.render(DrawPoolType::FOREGROUND);
#ifdef __EMSCRIPTEN__
                m_interfaceReady = true;
#endif
            } else if (canDrawMap()) {
                if (canDrawForeground) {
                    tasks.emplace_back(g_asyncDispatcher->submit_task([] {
                        AutoStat s(STATS_RENDER, "DrawForegroundUI");
                        g_ui.render(DrawPoolType::FOREGROUND);
                    }));
                }

                static constexpr std::array<DrawPoolType, 2> types{ DrawPoolType::LIGHT, DrawPoolType::FOREGROUND_MAP };
                for (const auto type : types) {
                    if (m_drawEvents->canDraw(type)) {
                        tasks.emplace_back(g_asyncDispatcher->submit_task([this, type] {
                            AutoStat s(STATS_RENDER, type == DrawPoolType::LIGHT ? "DrawLight" : "DrawForegroundMap");
                            m_drawEvents->draw(type);
                        }));
                    }
                }

                {
                    AutoStat s(STATS_RENDER, "DrawMap");
                    m_drawEvents->draw(DrawPoolType::MAP);
                }

                tasks.wait();
                tasks.clear();
            }

            m_mapProcessFrameCounter.update();
        }
    });

#ifdef __EMSCRIPTEN__
    m_running = true;
    emscripten_set_main_loop(([] { g_app.mainLoop(); }), 0, 1);
#else
    m_running = true;
    while (!m_stopping) {
        mainPoll();

        if (!g_window.isVisible()) {
            stdext::millisleep(10);
            continue;
        }

#ifdef WIN32
        // nothing to draw on: only until the game closes, to open again
        if (VideoLoss::isLost()) {
            stdext::millisleep(10);
            continue;
        }
#endif

        {
            AutoStat s(STATS_RENDER, "DrawPool");
            g_drawPool.draw();
        }

        // update screen pixels
        {
            AutoStat s(STATS_RENDER, "SwapBuffers");
            g_window.swapBuffers();
        }

        if (m_graphicFrameCounter.update()) {
            g_dispatcher.addEvent([this, fps = FPS()] {
                g_lua.callGlobalField("g_app", "onFps", fps);
            });
        }
    }
#endif
    mapThread.wait();

    m_running = false;
    m_stopping = false;

    g_luaThreadId = g_eventThreadId = -1;
}

void GraphicalApplication::poll()
{
    GarbageCollection::poll();

    Application::poll();

#ifdef FRAMEWORK_SOUND
    g_sounds.poll();
#endif

#ifdef FRAMEWORK_VOICE
    g_voice.poll();
#endif

    g_particles.poll();

    if (!g_window.isVisible()) {
        g_textDispatcher.poll();
    }
}
void GraphicalApplication::mainPoll()
{
    AutoStat s(STATS_MAIN, "MainPoll");
    {
        AutoStat s2(STATS_MAIN, "ClockUpdate");
        g_clock.update();
    }
    {
        AutoStat s2(STATS_MAIN, "DispatcherPoll");
        g_mainDispatcher.poll();
    }
    {
        AutoStat s2(STATS_MAIN, "WindowPoll");
        g_window.poll();
    }
    {
        AutoStat s2(STATS_MAIN, "TexturePoll");
        g_textures.poll();
    }
}

void GraphicalApplication::close()
{
    m_onInputEvent = true;
    Application::close();
    m_onInputEvent = false;
}

static constexpr bool USE_FRAMEBUFFER = false;
void GraphicalApplication::resize(const Size& size)
{
    const float scale = g_window.getDisplayDensity();
    g_graphics.resize(size);

    m_onInputEvent = true;
    g_ui.resize(size / scale);
    m_onInputEvent = false;

    g_mainDispatcher.addEvent([size, scale] {
        g_drawPool.get(DrawPoolType::FOREGROUND)->setFramebuffer(size / scale);
    });
}

void GraphicalApplication::inputEvent(const InputEvent& event)
{
    m_onInputEvent = true;
    // The event waited in the queue, the keys do not: on a slow frame the Ctrl
    // of a quick Ctrl+click was up again by now, and the click walked instead
    // of opening the menu. What was down with the event is what counts.
    g_window.setEventModifiers(event.keyboardModifiers);
    g_ui.inputEvent(event);
    g_window.setEventModifiers(-1);
    m_onInputEvent = false;
}

bool GraphicalApplication::isLoadingAsyncTexture() { return m_loadingAsyncTexture || (m_drawEvents && m_drawEvents->isLoadingAsyncTexture()); }
bool GraphicalApplication::isScaled() { return g_window.getDisplayDensity() != 1.f; }
void GraphicalApplication::setLoadingAsyncTexture(bool v) {
    if (m_drawEvents && m_drawEvents->isUsingProtobuf())
        v = true;
    else if (isEncrypted())
        v = false;

    m_loadingAsyncTexture = v;

    if (m_drawEvents)
        m_drawEvents->onLoadingAsyncTextureChanged(v);
}

void GraphicalApplication::doScreenshot(std::string file)
{
    if (file.empty()) {
        file = "screenshot.png";
    }

    g_mainDispatcher.addEvent([file] {
        auto resolution = g_graphics.getViewportSize();
        const int width = resolution.width();
        const int height = resolution.height();
        auto pixels = std::make_shared<std::vector<uint8_t>>(width * height * 4 * sizeof(GLubyte), 0);
        glReadPixels(0, 0, width, height, GL_RGBA, GL_UNSIGNED_BYTE, pixels->data());

        g_asyncDispatcher->detach_task([resolution, pixels, file] {
            try {
                Image image(resolution, 4, pixels->data());
                image.flipVertically();
                image.setOpacity(255);
                image.savePNG(file);
            } catch (stdext::exception& e) {
                g_logger.error(std::string("Can't do screenshot: ") + e.what());
            }
        });
    });
}

void GraphicalApplication::doMapScreenshot(std::string fileName)
{
    if (m_drawEvents) m_drawEvents->doMapScreenshot(fileName);
}

float GraphicalApplication::getHUDScale() const { return g_window.getDisplayDensity(); }
void GraphicalApplication::setHUDScale(const float v) {
    g_window.setDisplayDensity(v);
    resize(g_graphics.getViewportSize());
}
