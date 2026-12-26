/*
 * Copyright (c) 2024 OTArchive <https://otarchive.com>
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

#ifdef __EMSCRIPTEN__

#include <framework/core/application.h>
#include "browserwindow.h"
#include <framework/core/eventdispatcher.h>
#include <framework/core/configmanager.h>
#include <framework/core/logger.h>
#include <framework/core/resourcemanager.h>
#include <framework/util/crypt.h>
#include "framework/core/graphicalapplication.h"

#include <emscripten/em_js.h>

BrowserWindow& g_browserWindow = (BrowserWindow&)g_window;

stdext::map<char, Fw::Key> m_keyMapStr;
EmscriptenWebGLContextAttributes attr;

BrowserWindow::BrowserWindow() {
    m_vsync = true;
    m_minimumSize = Size(600, 480);
    m_size = Size(1280, 720);
    m_running = false;
    web_keymap.push_back({ "Backspace", Fw::KeyBackspace });
    web_keymap.push_back({ "Tab", Fw::KeyTab });
    web_keymap.push_back({ "Enter", Fw::KeyEnter });
    web_keymap.push_back({ "NumpadEnter", Fw::KeyEnter });
    web_keymap.push_back({ "ShiftLeft", Fw::KeyShift });
    web_keymap.push_back({ "ShiftRight", Fw::KeyShift });
    web_keymap.push_back({ "ControlLeft", Fw::KeyCtrl });
    web_keymap.push_back({ "ControlRight", Fw::KeyCtrl });
    web_keymap.push_back({ "AltLeft", Fw::KeyAlt });
    web_keymap.push_back({ "AltRight", Fw::KeyAlt });
    web_keymap.push_back({ "Pause", Fw::KeyPause });
    web_keymap.push_back({ "CapsLock", Fw::KeyCapsLock });
    web_keymap.push_back({ "Escape", Fw::KeyEscape });
    web_keymap.push_back({ "Space", Fw::KeySpace });
    web_keymap.push_back({ "PageUp", Fw::KeyPageUp });
    web_keymap.push_back({ "PageDown", Fw::KeyPageDown });
    web_keymap.push_back({ "End", Fw::KeyEnd });
    web_keymap.push_back({ "Home", Fw::KeyHome });
    web_keymap.push_back({ "ArrowLeft", Fw::KeyLeft });
    web_keymap.push_back({ "ArrowUp", Fw::KeyUp });
    web_keymap.push_back({ "ArrowRight", Fw::KeyRight });
    web_keymap.push_back({ "ArrowDown", Fw::KeyDown });
    web_keymap.push_back({ "PrintScreen", Fw::KeyPrintScreen });
    web_keymap.push_back({ "Insert", Fw::KeyInsert });
    web_keymap.push_back({ "Delete", Fw::KeyDelete });
    web_keymap.push_back({ "Digit0", Fw::Key0 });
    web_keymap.push_back({ "Digit1", Fw::Key1 });
    web_keymap.push_back({ "Digit2", Fw::Key2 });
    web_keymap.push_back({ "Digit3", Fw::Key3 });
    web_keymap.push_back({ "Digit4", Fw::Key4 });
    web_keymap.push_back({ "Digit5", Fw::Key5 });
    web_keymap.push_back({ "Digit6", Fw::Key6 });
    web_keymap.push_back({ "Digit7", Fw::Key7 });
    web_keymap.push_back({ "Digit8", Fw::Key8 });
    web_keymap.push_back({ "Digit9", Fw::Key9 });
    web_keymap.push_back({ "KeyA", Fw::KeyA });
    web_keymap.push_back({ "KeyB", Fw::KeyB });
    web_keymap.push_back({ "KeyC", Fw::KeyC });
    web_keymap.push_back({ "KeyD", Fw::KeyD });
    web_keymap.push_back({ "KeyE", Fw::KeyE });
    web_keymap.push_back({ "KeyF", Fw::KeyF });
    web_keymap.push_back({ "KeyG", Fw::KeyG });
    web_keymap.push_back({ "KeyH", Fw::KeyH });
    web_keymap.push_back({ "KeyI", Fw::KeyI });
    web_keymap.push_back({ "KeyJ", Fw::KeyJ });
    web_keymap.push_back({ "KeyK", Fw::KeyK });
    web_keymap.push_back({ "KeyL", Fw::KeyL });
    web_keymap.push_back({ "KeyM", Fw::KeyM });
    web_keymap.push_back({ "KeyN", Fw::KeyN });
    web_keymap.push_back({ "KeyO", Fw::KeyO });
    web_keymap.push_back({ "KeyP", Fw::KeyP });
    web_keymap.push_back({ "KeyQ", Fw::KeyQ });
    web_keymap.push_back({ "KeyR", Fw::KeyR });
    web_keymap.push_back({ "KeyS", Fw::KeyS });
    web_keymap.push_back({ "KeyT", Fw::KeyT });
    web_keymap.push_back({ "KeyU", Fw::KeyU });
    web_keymap.push_back({ "KeyV", Fw::KeyV });
    web_keymap.push_back({ "KeyW", Fw::KeyW });
    web_keymap.push_back({ "KeyX", Fw::KeyX });
    web_keymap.push_back({ "KeyY", Fw::KeyY });
    web_keymap.push_back({ "KeyZ", Fw::KeyZ });
    web_keymap.push_back({ "MetaLeft", Fw::KeyMeta });
    web_keymap.push_back({ "MetaRight", Fw::KeyMeta });
    web_keymap.push_back({ "Numpad1", Fw::KeyNumpad1 });
    web_keymap.push_back({ "Numpad2", Fw::KeyNumpad2 });
    web_keymap.push_back({ "Numpad3", Fw::KeyNumpad3 });
    web_keymap.push_back({ "Numpad4", Fw::KeyNumpad4 });
    web_keymap.push_back({ "Numpad5", Fw::KeyNumpad5 });
    web_keymap.push_back({ "Numpad6", Fw::KeyNumpad6 });
    web_keymap.push_back({ "Numpad7", Fw::KeyNumpad7 });
    web_keymap.push_back({ "Numpad8", Fw::KeyNumpad8 });
    web_keymap.push_back({ "Numpad9", Fw::KeyNumpad9 });
    web_keymap.push_back({ "Numpad0", Fw::KeyNumpad0 });
    web_keymap.push_back({ "NumpadMultiply", Fw::KeyAsterisk });
    web_keymap.push_back({ "NumpadAdd", Fw::KeyPlus });
    web_keymap.push_back({ "NumpadSubtract", Fw::KeyMinus });
    web_keymap.push_back({ "NumpadDecimal", Fw::KeyPeriod });
    web_keymap.push_back({ "NumpadDivide", Fw::KeySlash });
    web_keymap.push_back({ "F1", Fw::KeyF1 });
    web_keymap.push_back({ "F2", Fw::KeyF2 });
    web_keymap.push_back({ "F3", Fw::KeyF3 });
    web_keymap.push_back({ "F4", Fw::KeyF4 });
    web_keymap.push_back({ "F5", Fw::KeyF5 });
    web_keymap.push_back({ "F6", Fw::KeyF6 });
    web_keymap.push_back({ "F7", Fw::KeyF7 });
    web_keymap.push_back({ "F8", Fw::KeyF8 });
    web_keymap.push_back({ "F9", Fw::KeyF9 });
    web_keymap.push_back({ "F10", Fw::KeyF10 });
    web_keymap.push_back({ "F11", Fw::KeyF11 });
    web_keymap.push_back({ "F12", Fw::KeyF12 });
    web_keymap.push_back({ "NumLock", Fw::KeyNumLock });
    web_keymap.push_back({ "ScrollLock", Fw::KeyScrollLock });
    web_keymap.push_back({ "Semicolon", Fw::KeySemicolon });
    web_keymap.push_back({ "Equal", Fw::KeyEqual });
    web_keymap.push_back({ "Comma", Fw::KeyComma });
    web_keymap.push_back({ "Minus", Fw::KeyMinus });
    web_keymap.push_back({ "Period", Fw::KeyPeriod });
    web_keymap.push_back({ "Slash", Fw::KeySlash });
    // the ABNT2 keyboard's own keys: / beside the right Shift, \ beside the left one
    web_keymap.push_back({ "IntlRo", Fw::KeySlash });
    web_keymap.push_back({ "Backquote", Fw::KeyGrave });
    web_keymap.push_back({ "BracketLeft", Fw::KeyLeftBracket });
    web_keymap.push_back({ "Backslash", Fw::KeyBackslash });
    web_keymap.push_back({ "IntlBackslash", Fw::KeyBackslash });
    web_keymap.push_back({ "BracketRight", Fw::KeyRightBracket });
    web_keymap.push_back({ "Quote", Fw::KeyQuote });
    web_keymap.push_back({ 0, Fw::KeyUnknown });
}

void BrowserWindow::terminate() {
    emscripten_set_mouseup_callback("#canvas", this, EM_TRUE, nullptr);
    emscripten_set_mousedown_callback("#canvas", this, EM_TRUE, nullptr);
    emscripten_set_wheel_callback("#canvas", this, EM_TRUE, nullptr);
    emscripten_set_mousemove_callback("#canvas", this, EM_TRUE, nullptr);
    emscripten_set_keydown_callback("#canvas", this, EM_TRUE, nullptr);
    emscripten_set_keyup_callback("#canvas", this, EM_TRUE, nullptr);
    emscripten_set_keypress_callback("#canvas", this, EM_TRUE, nullptr);
    emscripten_set_resize_callback(EMSCRIPTEN_EVENT_TARGET_WINDOW, this, EM_TRUE, nullptr);
    emscripten_set_focus_callback(EMSCRIPTEN_EVENT_TARGET_WINDOW, this, EM_TRUE, nullptr);
    emscripten_set_blur_callback(EMSCRIPTEN_EVENT_TARGET_WINDOW, this, EM_TRUE, nullptr);
    emscripten_set_fullscreenchange_callback(EMSCRIPTEN_EVENT_TARGET_DOCUMENT, this, EM_TRUE, nullptr);
    emscripten_set_visibilitychange_callback(this, EM_TRUE, nullptr);
    emscripten_set_touchend_callback("#canvas", this, EM_TRUE, nullptr);
    emscripten_set_touchstart_callback("#canvas", this, EM_TRUE, nullptr);
    emscripten_set_touchmove_callback("#canvas", this, EM_TRUE, nullptr);
    if (!SoftGL::on) {
        EMSCRIPTEN_WEBGL_CONTEXT_HANDLE ctx = emscripten_webgl_get_current_context();
        emscripten_webgl_destroy_context(ctx);
    }

    m_visible = false;
    m_running = false;
}

void BrowserWindow::internalInitGL() {
    double w, h;
    emscripten_get_element_css_size("#canvas", &w, &h);
    m_size = Size(int(w), int(h));
    emscripten_set_canvas_element_size("#canvas", int(w), int(h));

    // the page looked at the browser's video card and at what the player chose (shell.html)
    // clang-format off
    const int light = MAIN_THREAD_EM_ASM_INT({
        return (window.mythosLight ? 4 : 0) + (window.mythosLightChoice || 0);
    });
    // clang-format on
    m_lightModeChoice = light & 3;
    if (light & 4 && internalInitSoft())
        return;

    EmscriptenWebGLContextAttributes attr;
    emscripten_webgl_init_context_attributes(&attr);
    attr.majorVersion = 2;
    attr.renderViaOffscreenBackBuffer = attr.explicitSwapControl = attr.alpha = attr.depth = attr.stencil = attr.antialias = attr.preserveDrawingBuffer = attr.failIfMajorPerformanceCaveat = 0;
    // laptops with two GPUs: the dedicated one
    attr.powerPreference = EM_WEBGL_POWER_PREFERENCE_HIGH_PERFORMANCE;
    EMSCRIPTEN_WEBGL_CONTEXT_HANDLE ctx = emscripten_webgl_create_context("#canvas", &attr);
    // The page asks for one before the game opens (shell.html), but the browser
    // can still refuse this one: without it the first GL call stopped the game
    // with an error nobody understood. The page says it, and nothing goes on.
    if (ctx <= 0 || emscripten_webgl_make_context_current(ctx) != EMSCRIPTEN_RESULT_SUCCESS) {
        if (internalInitSoft())
            return;
        // clang-format off
        MAIN_THREAD_EM_ASM({
            if (window.mythosNoGraphics) window.mythosNoGraphics();
        });
        // clang-format on
        emscripten_exit_with_live_runtime();
    }

    glViewport(0, 0, int(w), int(h));
}

// (what the pieces of JavaScript below use of emscripten's own)
EM_JS_DEPS(mythosLightMode, "$findCanvasEventTarget");

bool BrowserWindow::internalInitSoft() {
    // this thread has the canvas (OFFSCREENCANVAS_SUPPORT); if WebGL took it, there is no other context
    // clang-format off
    const int got = EM_ASM_INT({
        var canvas = findCanvasEventTarget("#canvas");
        var context = null;
        try {
            // (kept in memory, where it is made: no round trip for a card that is not there)
            context = canvas.offscreenCanvas.getContext("2d", ({ alpha: false, willReadFrequently: true }));
        } catch (e) {}
        if (!context) return 0;
        Module["mythosPaper"] = ({ context: context });
        return 1;
    });
    // clang-format on
    if (!got)
        return false;

    SoftGL::on = true;
    SoftGL::resize(m_size.width(), m_size.height());
    glViewport(0, 0, m_size.width(), m_size.height());
    return true;
}

void BrowserWindow::poll() {
    if (!g_app.isRunning())
        return;


    if (!m_running) {
        // the page may have been opened in a background tab
        EmscriptenVisibilityChangeEvent visibility;
        m_visible = emscripten_get_visibility_status(&visibility) != EMSCRIPTEN_RESULT_SUCCESS || !visibility.hidden;

        // clang-format off
        m_mac = MAIN_THREAD_EM_ASM_INT({ return /^Mac/.test(navigator.platform) ? 1 : 0; });
        // clang-format on

        // (the whole page: a button may be let go outside the game)
        emscripten_set_mouseup_callback(EMSCRIPTEN_EVENT_TARGET_WINDOW, this, EM_TRUE, ([](int eventType, const EmscriptenMouseEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleMouseCallback(eventType, event);
            return EM_TRUE;
        }));
        emscripten_set_mousedown_callback("#canvas", this, EM_TRUE, ([](int eventType, const EmscriptenMouseEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleMouseCallback(eventType, event);
            return EM_TRUE;
        }));
        emscripten_set_wheel_callback("#canvas", this, EM_TRUE, ([](int eventType, const EmscriptenWheelEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleMouseWheelCallback(event);
            return EM_TRUE;
        }));
        emscripten_set_mousemove_callback("#canvas", this, EM_TRUE, ([](int eventType, const EmscriptenMouseEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleMouseMotionCallback(event);
            return EM_TRUE;
        }));
        emscripten_set_keydown_callback(EMSCRIPTEN_EVENT_TARGET_WINDOW, this, EM_TRUE, ([](int eventType, const EmscriptenKeyboardEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleKeyboardCallback(eventType, event);
            return EM_TRUE;
        }));
        emscripten_set_keyup_callback(EMSCRIPTEN_EVENT_TARGET_WINDOW, this, EM_TRUE, ([](int eventType, const EmscriptenKeyboardEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleKeyboardCallback(eventType, event);
            return EM_TRUE;
        }));
        emscripten_set_keypress_callback(EMSCRIPTEN_EVENT_TARGET_WINDOW, this, EM_TRUE, ([](int eventType, const EmscriptenKeyboardEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleKeyboardCallback(eventType, event);
            return EM_TRUE;
        }));
        emscripten_set_resize_callback(EMSCRIPTEN_EVENT_TARGET_WINDOW, this, EM_TRUE, ([](int eventType, const EmscriptenUiEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleResizeCallback(event);
            return EM_TRUE;
        }));
        emscripten_set_focus_callback(EMSCRIPTEN_EVENT_TARGET_WINDOW, this, EM_TRUE, ([](int eventType, const EmscriptenFocusEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleFocusCallback(eventType, event);
            return EM_TRUE;
        }));
        emscripten_set_blur_callback(EMSCRIPTEN_EVENT_TARGET_WINDOW, this, EM_TRUE, ([](int eventType, const EmscriptenFocusEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleFocusCallback(eventType, event);
            return EM_TRUE;
        }));
        emscripten_set_fullscreenchange_callback(EMSCRIPTEN_EVENT_TARGET_DOCUMENT, this, EM_TRUE, ([](int eventType, const EmscriptenFullscreenChangeEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleFullscreenChange(event->isFullscreen);
            return EM_FALSE;
        }));
        emscripten_set_visibilitychange_callback(this, EM_TRUE, ([](int /*eventType*/, const EmscriptenVisibilityChangeEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleVisibilityChange(event->hidden);
            return EM_FALSE;
        }));
        emscripten_set_touchend_callback("#canvas", this, EM_TRUE, ([](int eventType, const EmscriptenTouchEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleTouchCallback(eventType, event);
            return EM_TRUE;
        }));
        emscripten_set_touchstart_callback("#canvas", this, EM_TRUE, ([](int eventType, const EmscriptenTouchEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleTouchCallback(eventType, event);
            return EM_TRUE;
        }));
        emscripten_set_touchmove_callback("#canvas", this, EM_TRUE, ([](int eventType, const EmscriptenTouchEvent* event, void* userData) -> EM_BOOL {
            static_cast<BrowserWindow*>(userData)->handleTouchCallback(eventType, event);
            return EM_TRUE;
        }));

        // clang-format off
        MAIN_THREAD_ASYNC_EM_ASM({
            document.addEventListener("paste", function(event){
                Module["ccall"]("paste_return", "number",["string", "number"],[event.clipboardData.getData("text/plain"), $0]);
            });
        }, this);
        MAIN_THREAD_ASYNC_EM_ASM({
            if (navigator && "virtualKeyboard" in navigator && (/iphone|ipod|ipad|android/i).test(navigator.userAgent)) {
                navigator.virtualKeyboard.overlaysContent = true;
                const textInput = document.getElementById("title-text");
                const DOM_VK_BACK_SPACE = 8;
                const DOM_VK_RETURN = 13;
                const DOM_ANDROID_CODE = 229; //https://stackoverflow.com/questions/36753548/keycode-on-android-is-always-229
                textInput.addEventListener("input", function(ev) {
                    textInput.innerHTML = "";
                    ev.preventDefault();
                    ev.stopPropagation();
                });
                textInput.addEventListener("keydown", function(ev) {
                    if (ev.which === DOM_VK_BACK_SPACE) {
                        const options = {
                            code: 'Backspace',
                            key : 'Backspace',
                            keyCode : DOM_VK_BACK_SPACE,
                            which : DOM_VK_BACK_SPACE
                        };
                        window.dispatchEvent(new KeyboardEvent('keydown', options));
                        window.dispatchEvent(new KeyboardEvent('keyup', options));
                        ev.preventDefault();
                        ev.stopPropagation();
                    }
                    if (ev.which === DOM_VK_RETURN) {
                        const options = {
                            charCode: DOM_VK_RETURN,
                            code : 'Enter',
                            key : 'Enter',
                            keyCode : DOM_VK_RETURN,
                            which : DOM_VK_RETURN
                        };
                        window.dispatchEvent(new KeyboardEvent('keydown', options));
                        window.dispatchEvent(new KeyboardEvent('keypress', options));
                        window.dispatchEvent(new KeyboardEvent('keyup', options));
                        ev.preventDefault();
                        ev.stopPropagation();
                    }
                    if (ev.which === DOM_ANDROID_CODE) {
                        ev.preventDefault();
                        ev.stopPropagation();
                    }
                });
                textInput.addEventListener("keyup", function(ev) {
                    if (ev.which === DOM_VK_BACK_SPACE || ev.which === DOM_VK_RETURN || ev.which === DOM_ANDROID_CODE) {
                        ev.preventDefault();
                        ev.stopPropagation();
                    }
                });
            }
        });
        // clang-format on

        m_onResize(m_size);
        m_running = true;
    }

    // The browser can take the graphics context away: the video driver was
    // restarted, the video memory ran out, the computer woke up from sleep.
    // Every drawing call is ignored from then on, with no error, and the
    // game sat there frozen or black. Nothing can be drawn again without
    // loading it all anew, so the page says what happened and offers to
    // reload (shell.html). Asked once a second, on the thread of the context.
    if (!m_contextLost && m_contextTimer.ticksElapsed() >= 1000) {
        m_contextTimer.restart();
        // (with no context on this thread the question would answer "lost")
        const EMSCRIPTEN_WEBGL_CONTEXT_HANDLE context = emscripten_webgl_get_current_context();
        if (context && emscripten_is_webgl_context_lost(context)) {
            m_contextLost = true;
            g_logger.error("The browser took the graphics context away (WebGL context lost): nothing is drawn any more");
            // clang-format off
            MAIN_THREAD_ASYNC_EM_ASM({
                if (window.mythosContextLost) window.mythosContextLost();
            });
            // clang-format on
        }
    }

    fireKeysPress();
}

extern "C" {
    //Called from javascript
    EMSCRIPTEN_KEEPALIVE inline int paste_return(char const* paste_data, void* callback_data) {
        static_cast<BrowserWindow*>(callback_data)->setPastedText(paste_data ? paste_data : "");
        return 1;
    }
}

// what the Ctrl key is among the modifiers (PlatformWindow::processKeyDown)
static constexpr int CTRL = Fw::KeyboardCtrlModifier | Fw::KeyboardPrimaryModifier;

int BrowserWindow::getModifiers(const EmscriptenMouseEvent* mouseEvent) const {
    int modifiers = Fw::KeyboardNoModifier;
    if (mouseEvent->ctrlKey || isCommand(mouseEvent->metaKey)) modifiers |= CTRL;
    if (mouseEvent->altKey) modifiers |= Fw::KeyboardAltModifier;
    if (mouseEvent->shiftKey) modifiers |= Fw::KeyboardShiftModifier;
    if (mouseEvent->metaKey && !m_mac) modifiers |= Fw::KeyboardMetaModifier;
    return modifiers;
}

// Every pointer event waits in the same queue and carries the place where it
// happened. A press that waited while the moves after it did not was handled
// where the pointer had got to: on a slow frame, dragging an item took the one
// beside it, or the ground of the map. The event itself is only valid during
// the callback, so what is needed of it is copied, with the keys that were
// down. (The queue runs on another thread than the keys, that write in
// m_inputEvent too: there only the pointer's place is touched.)
void BrowserWindow::handleMouseCallback(int eventType, const EmscriptenMouseEvent* mouseEvent) {
    // the browser may send a touch as a mouse too, right behind it (the mouse
    // of a computer that has a touch screen as well is no touch)
    if (m_usingTouch && m_touchTimer.ticksElapsed() < 1000)
        return;

    static constexpr Fw::MouseButton BUTTONS[] = { Fw::MouseLeftButton, Fw::MouseMidButton, Fw::MouseRightButton };
    if (mouseEvent->button >= std::size(BUTTONS))
        return;

    const auto button = BUTTONS[mouseEvent->button];
    const bool press = eventType == EMSCRIPTEN_EVENT_MOUSEDOWN;
    const Point mousePos(mouseEvent->clientX / m_displayDensity, mouseEvent->clientY / m_displayDensity);

    // A button let go outside the game (over the page's border, another
    // window) never came: it stayed down, a drag went on by itself and the
    // next right click did nothing. What was not pressed here is not ours.
    const uint32_t bit = 1u << button;
    if (!press && !(m_buttonsDown & bit))
        return;
    m_buttonsDown = press ? m_buttonsDown | bit : m_buttonsDown & ~bit;

    const int modifiers = getModifiers(mouseEvent);

    // On a Mac, Ctrl+click is the right click, in every program; the browser
    // sends it as the left button. With the pointer moving meanwhile it is a
    // drag of the left button (handleMouseMotionCallback).
    if (m_mac && button == Fw::MouseLeftButton) {
        const bool click = m_ctrlClick && !press;
        m_ctrlClick = press && mouseEvent->ctrlKey && modifiers == CTRL;
        if (m_ctrlClick) {
            m_ctrlClickPos = mousePos;
            return;
        }
        if (click) {
            queueMouseButton(Fw::MouseRightButton, true, m_ctrlClickPos, CTRL);
            queueMouseButton(Fw::MouseRightButton, false, mousePos, CTRL);
            return;
        }
    }

    queueMouseButton(button, press, mousePos, modifiers);
}

void BrowserWindow::queueMouseButton(const Fw::MouseButton button, const bool press, const Point& pos, const int modifiers) {
    g_dispatcher.addEvent([this, button, press, pos, modifiers] {
        if (press)
            m_mouseButtonStates |= 1u << button;
        else
            g_dispatcher.addEvent([this, button] { m_mouseButtonStates &= ~(1u << button); });

        InputEvent event;
        event.type = press ? Fw::MousePressInputEvent : Fw::MouseReleaseInputEvent;
        event.mouseButton = button;
        event.mousePos = m_inputEvent.mousePos = pos;
        event.keyboardModifiers = modifiers;
        if (m_onInputEvent)
            m_onInputEvent(event);
    });
}

// A mouse sends one event per notch of its wheel, a trackpad dozens of small
// ones per touch of two fingers. Each counted as a notch, and a list ran away
// to its end. The first of a touch still is one (the wheel of a Mac, turned
// slowly, sends 4 pixels), and after it every WHEEL_NOTCH pixels.
void BrowserWindow::handleMouseWheelCallback(const EmscriptenWheelEvent* wheelEvent) {
    static constexpr double WHEEL_NOTCH = 30;

    // (with Shift the browser turns the wheel sideways)
    const double delta = wheelEvent->deltaY != 0 ? wheelEvent->deltaY : wheelEvent->mouse.shiftKey ? wheelEvent->deltaX : 0;
    if (delta == 0)
        return;

    if (m_wheelTimer.ticksElapsed() > 200 || m_wheelNotches * delta < 0)
        m_wheelNotches = delta > 0 ? 1 : -1;
    else
        m_wheelNotches += wheelEvent->deltaMode == DOM_DELTA_PIXEL ? delta / WHEEL_NOTCH : delta;
    m_wheelTimer.restart();
    if (std::abs(m_wheelNotches) < 1)
        return;
    m_wheelNotches = 0;

    g_dispatcher.addEvent([this, delta, modifiers = getModifiers(&wheelEvent->mouse)] {
        InputEvent event;
        event.type = Fw::MouseWheelInputEvent;
        event.wheelDirection = delta > 0 ? Fw::MouseWheelDown : Fw::MouseWheelUp;
        event.mouseButton = Fw::MouseMidButton;
        event.mousePos = m_inputEvent.mousePos;
        event.keyboardModifiers = modifiers;
        if (m_onInputEvent)
            m_onInputEvent(event);
    });
}


void BrowserWindow::handleResizeCallback(const EmscriptenUiEvent* event) {
    double w, h;
    emscripten_get_element_css_size("#canvas", &w, &h);
    if (m_size.width() != int(w) || m_size.height() != int(h)) {
        emscripten_set_canvas_element_size("#canvas", int(w), int(h));
        if (SoftGL::on)
            SoftGL::resize(int(w), int(h));
        glViewport(0, 0, int(w), int(h));
        m_size = Size(int(w), int(h));
        m_onResize(m_size);
    }
}

void BrowserWindow::handleMouseMotionCallback(const EmscriptenMouseEvent* mouseEvent) {
    const Point newMousePos(mouseEvent->clientX / m_displayDensity, mouseEvent->clientY / m_displayDensity);
    if (m_ctrlClick && newMousePos.distanceFrom(m_ctrlClickPos) >= 4) { // (as far as a drag, UIManager)
        m_ctrlClick = false;
        queueMouseButton(Fw::MouseLeftButton, true, m_ctrlClickPos, CTRL);
    }
    g_dispatcher.addEvent([this, newMousePos, modifiers = getModifiers(mouseEvent)] {
        InputEvent event;
        event.type = Fw::MouseMoveInputEvent;
        event.mouseMoved = newMousePos - m_inputEvent.mousePos;
        event.mousePos = m_inputEvent.mousePos = newMousePos;
        event.keyboardModifiers = modifiers;
        if (m_onInputEvent)
            m_onInputEvent(event);
    });
}

void BrowserWindow::handleTouchCallback(int eventType, const EmscriptenTouchEvent* event) {
    m_usingTouch = true;
    m_touchTimer.restart();
    if (event->touches->screenX != 0 && event->touches->screenY != 0 && event->touches->clientX != 0 && event->touches->clientY != 0 && event->touches->targetX != 0 && event->touches->targetY != 0) {
        updateTouchPosition(event);

        // A long touch is the right button. How long is what the page says: the
        // events wait in the queue, and on a slow frame a tap to walk was a long
        // one, that used what was on the ground.
        const bool longTouch = eventType == EMSCRIPTEN_EVENT_TOUCHEND && m_touchStart >= 0 && event->timestamp - m_touchStart >= 200;
        m_touchStart = eventType == EMSCRIPTEN_EVENT_TOUCHSTART ? event->timestamp : -1;
        if (eventType == EMSCRIPTEN_EVENT_TOUCHMOVE)
            return;

        const Point newMousePos(event->touches->targetX / m_displayDensity, event->touches->targetY / m_displayDensity);
        g_dispatcher.addEvent([this, eventType, newMousePos, longTouch] {
            m_inputEvent.reset();
            m_inputEvent.mousePos = newMousePos;
            m_inputEvent.mouseButton = Fw::MouseLeftButton;
            if (eventType == EMSCRIPTEN_EVENT_TOUCHSTART) {
                m_inputEvent.type = Fw::MousePressInputEvent;
                m_mouseButtonStates |= 1 << Fw::MouseLeftButton;
            } else if (eventType == EMSCRIPTEN_EVENT_TOUCHEND) {
                m_inputEvent.type = Fw::MouseReleaseInputEvent;
                g_dispatcher.addEvent([this] { m_mouseButtonStates &= ~(1 << Fw::MouseLeftButton); });
                if (longTouch)
                    processLongTouch();
            }
            if (m_inputEvent.type != Fw::NoInputEvent && m_onInputEvent)
                m_onInputEvent(m_inputEvent);
        });
    }
}

void BrowserWindow::updateTouchPosition(const EmscriptenTouchEvent* event) {
    const Point newMousePos(event->touches->targetX / m_displayDensity, event->touches->targetY / m_displayDensity);
    g_dispatcher.addEvent([this, newMousePos] {
        m_inputEvent.reset();
        m_inputEvent.mouseMoved = newMousePos - m_inputEvent.mousePos;
        m_inputEvent.mousePos = newMousePos;
        m_inputEvent.type = Fw::MouseMoveInputEvent;
        if (m_onInputEvent)
            m_onInputEvent(m_inputEvent);
    });
}

void BrowserWindow::processLongTouch() {
    g_dispatcher.addEvent([this] {
        m_inputEvent.reset();
        m_inputEvent.mouseButton = Fw::MouseRightButton;
        m_inputEvent.type = Fw::MousePressInputEvent;
        if (m_onInputEvent)
            m_onInputEvent(m_inputEvent);
    });
    g_dispatcher.addEvent([this] {
        m_inputEvent.reset();
        m_inputEvent.mouseButton = Fw::MouseRightButton;
        m_inputEvent.type = Fw::MouseReleaseInputEvent;
        if (m_onInputEvent)
            m_onInputEvent(m_inputEvent);
    });
}

size_t number_of_characters_in_utf8_string(const char* str) {
    if (!str) return 0;
    size_t num_chars = 0;
    while (*str) {
        if ((*str++ & 0xC0) != 0x80) ++num_chars; // Skip all continuation bytes
    }
    return num_chars;
}

bool  string_eq(const char* a, const char* b) {
    if (a == nullptr || b == nullptr) return false;
    return std::strcmp(a, b) == 0;
}

void BrowserWindow::handleKeyboardCallback(int eventType, const EmscriptenKeyboardEvent* keyboardEvent) {
    // A key let go while the browser had something of its own open (Ctrl+W and
    // "stay on the page") never comes: Ctrl stayed down and the arrows only
    // turned the character. Each key says which of these are down.
    const bool command = isCommand(keyboardEvent->metaKey);
    if (eventType == EMSCRIPTEN_EVENT_KEYDOWN) {
        if (!keyboardEvent->ctrlKey && !command) processKeyUp(Fw::KeyCtrl);
        if (!keyboardEvent->altKey) processKeyUp(Fw::KeyAlt);
        if (!keyboardEvent->shiftKey) processKeyUp(Fw::KeyShift);
        if (!keyboardEvent->metaKey) processKeyUp(Fw::KeyMeta);
    }
    if (eventType == EMSCRIPTEN_EVENT_KEYPRESS) {
        if (m_onInputEvent && keyboardEvent->key[0] && number_of_characters_in_utf8_string(keyboardEvent->key) == 1) {
            // the browser gives the letter in UTF-8 ("á" is C3 A1); the client
            // works in Latin-1, as the desktop types it (WM_CHAR): the fonts
            // draw one glyph per byte, and the server and the other players
            // saw "Ã¡". A letter Latin-1 does not have is dropped, as there.
            const auto text = stdext::utf8_to_latin1(keyboardEvent->key);
            if (!text.empty()) {
                m_inputEvent.reset(Fw::KeyTextInputEvent);
                m_inputEvent.keyText = text;
                m_onInputEvent(m_inputEvent);
            }
        }
    }
    if (!keyboardEvent->repeat || eventType == EMSCRIPTEN_EVENT_KEYDOWN) {
        Fw::Key keyCode = Fw::KeyUnknown;
        for (size_t i = 0; i < web_keymap.size(); i++) {
            if (string_eq(web_keymap[i].first, keyboardEvent->code)) {
                keyCode = web_keymap[i].second;
                break;
            }
        }
        if (isCommand(keyCode == Fw::KeyMeta)) {
            // macOS never tells that a key pressed with it went up: that key
            // stayed down, and the character walked on by itself
            if (eventType == EMSCRIPTEN_EVENT_KEYUP)
                releaseAllKeys();
            keyCode = Fw::KeyCtrl;
        }
        if (eventType == EMSCRIPTEN_EVENT_KEYDOWN)
            processKeyDown(keyCode);
        else if (eventType == EMSCRIPTEN_EVENT_KEYUP)
            processKeyUp(keyCode);
    }
}

void BrowserWindow::handleVisibilityChange(bool hidden) {
    m_visible = !hidden;
    // A tab going to the background is often the last chance before it is
    // closed or reloaded: the page never runs the client's exit, which is
    // what saves the settings on the desktop. Write config.otml now (runs on
    // the game thread, between frames); IDBFS (autoPersist) stores it.
    if (hidden)
        g_configs.saveSettings();
}

void BrowserWindow::handleFocusCallback(int eventType, const EmscriptenFocusEvent* event) {
    releaseAllKeys();
    if (eventType == EMSCRIPTEN_EVENT_FOCUS) {
        m_focused = true;
    } else if (eventType == EMSCRIPTEN_EVENT_BLUR) {
        m_focused = false;
    }
}

void BrowserWindow::swapBuffers() {
    // emscripten_webgl_commit_frame(); // removed to improve performance (reduce CPU overhead)

    // Light mode: the picture is in the memory the game's threads share, which the
    // canvas does not take. It is copied to one of the canvas's own on the way, the
    // highest line first (it is the last one in memory, as in OpenGL).
    if (!SoftGL::on || !SoftGL::takeTouched())
        return;
    // clang-format off
    EM_ASM({
        var paper = Module["mythosPaper"];
        if (!paper.image || paper.image.width !== $1 || paper.image.height !== $2) {
            paper.image = paper.context.createImageData($1, $2);
            paper.pixels = new Uint32Array(paper.image.data.buffer);
        }
        for (var y = 0; y < $2; ++y) {
            var from = ($0 >>> 2) + ($2 - 1 - y) * $1;
            paper.pixels.set(HEAPU32.subarray(from, from + $1), y * $1);
        }
        paper.context.putImageData(paper.image, 0, 0);
    }, SoftGL::picture(), SoftGL::width(), SoftGL::height());
    // clang-format on
}

void BrowserWindow::setLightModeChoice(const int choice) {
    m_lightModeChoice = choice;
    // clang-format off
    MAIN_THREAD_ASYNC_EM_ASM({
        if (window.mythosKeepLight) window.mythosKeepLight($0);
    }, choice);
    // clang-format on
}

void BrowserWindow::setVerticalSync(bool /*enable*/) {
    // the browser always draws in step with the screen (requestAnimationFrame);
    // reporting it keeps the map thread paced as with vsync on the desktop
    m_vsync = true;
}

std::string BrowserWindow::getClipboardText() {
    return m_clipboardText;
}

// the page's clipboard is UTF-8 and the client's text Latin-1, as on the
// desktop (WIN32Window converts the same way)
void BrowserWindow::setPastedText(const std::string_view text) {
    m_clipboardText = stdext::utf8_to_latin1(text);
}

void BrowserWindow::setClipboardText(const std::string_view text) {
    m_clipboardText = std::string(text);
    const std::string content = stdext::latin1_to_utf8(text);
    // clang-format off
    MAIN_THREAD_EM_ASM({
        navigator.clipboard.writeText(UTF8ToString($0));
    }, content.c_str());
    // clang-format on
}

Size BrowserWindow::getDisplaySize() {
    return m_size;
}

std::string BrowserWindow::getPlatformType() {
    return "BROWSER-WEBGL";
}

void BrowserWindow::init() {
    internalInitGL();
}

int BrowserWindow::loadMouseCursor(const std::string& file, const Point& hotSpot)
{
    const auto& path = g_resources.guessFilePath(file, "png");
    std::stringstream fin;
    g_resources.readFileStream(path, fin);
    std::string base64Image = g_crypt.base64Encode(fin.str());
    std::string cursor = "url(data:image/png;base64," + base64Image + ") " + std::to_string(hotSpot.x) + " " + std::to_string(hotSpot.y) + ", auto";

    m_cursors.push_back(cursor);
    return m_cursors.size() - 1;
}

void BrowserWindow::setMouseCursor(int cursorId) {
    if (cursorId >= (int)m_cursors.size() || cursorId < 0)
        return;
    // clang-format off
    MAIN_THREAD_ASYNC_EM_ASM({
        document.body.style.cursor = UTF8ToString($0);
    }, m_cursors[cursorId].c_str());
    // clang-format on
}

void BrowserWindow::restoreMouseCursor() {
    // clang-format off
    MAIN_THREAD_ASYNC_EM_ASM(
        document.body.style.cursor = "";
        );
    // clang-format on
}

/* Does not apply to Browser */
void BrowserWindow::resize(const Size& size) {}

void BrowserWindow::show() {}

void BrowserWindow::hide() {}

void BrowserWindow::maximize() {}

void BrowserWindow::move(const Point& pos) {}

void BrowserWindow::showMouse() {}

void BrowserWindow::hideMouse() {}

int BrowserWindow::internalLoadMouseCursor(const ImagePtr& image, const Point& hotSpot) { return 0; }

void BrowserWindow::setTitle(const std::string_view title) {}

void BrowserWindow::setMinimumSize(const Size& minimumSize) {}

void BrowserWindow::setFullscreen(bool fullscreen) {
    m_fullscreen = fullscreen;
    // the browser only allows it right after a click or key press, which is
    // when the option or Ctrl+Shift+F asks for it
    MAIN_THREAD_ASYNC_EM_ASM({
        if ($0) {
            if (!document.fullscreenElement && document.documentElement.requestFullscreen)
                document.documentElement.requestFullscreen().catch(function() {});
        } else if (document.fullscreenElement) {
            document.exitFullscreen().catch(function() {});
        }
    }, fullscreen);
}

void BrowserWindow::setIcon(const std::string& iconFile) {}


#endif // __EMSCRIPTEN__
