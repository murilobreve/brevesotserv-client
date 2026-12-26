/*
 * Copyright (c) 2010-2014 OTClient <https://github.com/edubart/otclient>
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

#ifdef __EMSCRIPTEN__

#include "platformwindow.h"
#include <emscripten/emscripten.h>
#include <emscripten/html5.h>
#include <emscripten/websocket.h>

class BrowserWindow : public PlatformWindow
{
    void internalInitGL();
    // light mode (graphics/softgl.h): the page's canvas without WebGL
    bool internalInitSoft();

public:
    BrowserWindow();

    bool isNumLockOn() override { return m_numLock; }
    bool isTouch() override { return m_usingTouch && m_touchTimer.ticksElapsed() < 1000; }
    void init() override;
    void terminate() override;

    void move(const Point& pos) override;
    void resize(const Size& size) override;
    void show() override;
    void hide() override;
    void maximize() override;
    void poll() override;
    void swapBuffers() override;
    void showMouse() override;
    void hideMouse() override;

    void setMouseCursor(int cursorId) override;
    void restoreMouseCursor() override;
    int loadMouseCursor(const std::string& file, const Point& hotSpot) override;

    void setTitle(const std::string_view title) override;
    void setMinimumSize(const Size& minimumSize) override;
    void setFullscreen(bool fullscreen) override;
    void setVerticalSync(bool enable) override;
    void setIcon(const std::string& iconFile) override;
    void setClipboardText(const std::string_view text) override;
    // what the page's paste event brought (UTF-8)
    void setPastedText(std::string_view text);
    void setRunning(bool running) { m_running = running; }

    void handleResizeCallback(const EmscriptenUiEvent* event);
    void handleMouseCallback(int eventType, const EmscriptenMouseEvent* event);
    void handleMouseWheelCallback(const EmscriptenWheelEvent* event);
    void handleMouseMotionCallback(const EmscriptenMouseEvent* event);
    void handleKeyboardCallback(int eventType, const EmscriptenKeyboardEvent* event);
    void handleFocusCallback(int eventType, const EmscriptenFocusEvent* event);
    // the page enters or leaves full screen by itself too (F11, Esc)
    void handleFullscreenChange(bool fullscreen) { m_fullscreen = fullscreen; }
    // a hidden tab is a minimized window: the game keeps talking to the
    // server but stops drawing, or the busy page gets frozen by the browser
    // (Chrome's energy saver) and the server logs the player out (no ping)
    void handleVisibilityChange(bool hidden);
    void handleTouchCallback(int eventType, const EmscriptenTouchEvent* event);
    // a button pressed or let go at `pos`, with the keys that were down
    void queueMouseButton(Fw::MouseButton button, bool press, const Point& pos, int modifiers);
    void updateTouchPosition(const EmscriptenTouchEvent* event);
    void processLongTouch();

    Size getDisplaySize() override;
    std::string getClipboardText() override;
    std::string getPlatformType() override;

    int getLightModeChoice() override { return m_lightModeChoice; }
    void setLightModeChoice(int choice) override;

protected:
    int internalLoadMouseCursor(const ImagePtr& image, const Point& hotSpot) override;
private:
    bool m_running;
    bool m_usingTouch = false;
    Timer m_touchTimer; // since the last touch
    double m_touchStart{ -1 }; // when the finger went down, in the page's time; -1 once it moved
    uint32_t m_buttonsDown{ 0 }; // pressed on the game (as the browser says it, ahead of the queue)
    bool m_mac = false;
    bool m_numLock = false; // as the last key of the numeric keypad told
    // on a Mac the commands are Cmd's (Cmd+C, Cmd+V): for the game it is Ctrl
    bool isCommand(const bool metaKey) const { return m_mac && metaKey; }
    int getModifiers(const EmscriptenMouseEvent* mouseEvent) const;
    bool m_ctrlClick = false; // macOS: Ctrl and the button are down, not a drag so far
    Point m_ctrlClickPos;
    Timer m_wheelTimer; // since the last step of the wheel
    double m_wheelNotches{ 0 }; // what is not a whole notch yet
    std::vector<std::pair<char const*, Fw::Key>> web_keymap;
    std::string m_clipboardText;
    int m_lightModeChoice = 0;
    std::vector<std::string> m_cursors;
};

extern BrowserWindow& g_browserWindow;

#endif
