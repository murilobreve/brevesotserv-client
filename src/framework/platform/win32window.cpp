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

#ifdef WIN32

#include "win32window.h"
#include <framework/core/eventdispatcher.h>
#include <framework/core/graphicalapplication.h>
#include <framework/util/stats.h>
#include <framework/graphics/graphics.h>
#include <framework/graphics/image.h>

#include <shellapi.h>
#include <timeapi.h>

 // Include for DWM API
#include <dwmapi.h>
#pragma comment(lib, "dwmapi.lib")

#define HSB_BIT_SET(p, n) (p[(n)/8] |= (128 >>((n)%8)))

constexpr auto WINDOW_NAME = "BASED_ON_TIBIA_GAME_ENGINE";

// DWM constants (these may not be defined in older Windows SDKs)
#ifndef DWMWA_CAPTION_COLOR
#define DWMWA_CAPTION_COLOR 35
#endif
#ifndef DWMWA_TEXT_COLOR
#define DWMWA_TEXT_COLOR 36
#endif

#ifdef OPENGL_ES
// ANGLE's own names (EGL/eglext_angle.h), in case the EGL headers lack them
#ifndef EGL_PLATFORM_ANGLE_ANGLE
#define EGL_PLATFORM_ANGLE_ANGLE 0x3202
#define EGL_PLATFORM_ANGLE_TYPE_ANGLE 0x3203
#define EGL_PLATFORM_ANGLE_DEVICE_TYPE_ANGLE 0x3209
#endif
#ifndef EGL_PLATFORM_ANGLE_TYPE_D3D11_ANGLE
#define EGL_PLATFORM_ANGLE_TYPE_D3D11_ANGLE 0x3208
#endif
#ifndef EGL_PLATFORM_ANGLE_DEVICE_TYPE_D3D_WARP_ANGLE
#define EGL_PLATFORM_ANGLE_DEVICE_TYPE_D3D_WARP_ANGLE 0x320B
#endif
#ifndef EGL_PLATFORM_ANGLE_TYPE_OPENGL_ANGLE
#define EGL_PLATFORM_ANGLE_TYPE_OPENGL_ANGLE 0x320D
#endif
#ifndef EGL_FEATURE_OVERRIDES_ENABLED_ANGLE
#define EGL_FEATURE_OVERRIDES_ENABLED_ANGLE 0x3466
#endif

namespace
{
    // Starts the OpenGL client, if it is in this folder or where its own
    // installer puts it (installer/mythos.iss): "Mythos DirectX.exe" -> "Mythos.exe"
    bool startOpenGLClient()
    {
        // inherited by what is started here: it never starts another one in turn
        constexpr auto guard = L"MYTHOS_OPENGL_FALLBACK";
        if (GetEnvironmentVariableW(guard, nullptr, 0) > 0)
            return false;

        wchar_t buffer[MAX_PATH]{};
        const DWORD length = GetModuleFileNameW(nullptr, buffer, MAX_PATH);
        if (length == 0 || length >= MAX_PATH)
            return false;

        const std::filesystem::path self(buffer);
        const std::wstring suffix = L" DirectX";
        auto name = self.stem().wstring();
        if (!name.ends_with(suffix))
            return false;
        name.resize(name.size() - suffix.size());

        const auto folder = self.parent_path();
        for (const auto& dir : { folder, folder.parent_path() / (name + L" OpenGL") }) {
            const auto exe = dir / (name + L".exe");
            std::error_code ec;
            if (!std::filesystem::is_regular_file(exe, ec))
                continue;

            SetEnvironmentVariableW(guard, L"1");
            // from its own folder: it looks for its files in the current one first
            if (reinterpret_cast<size_t>(ShellExecuteW(nullptr, L"open", exe.c_str(), nullptr, dir.c_str(), SW_SHOWNORMAL)) > 32)
                return true;
        }
        return false;
    }
}
#endif

// Where the player's choice about the light mode is kept (0: none was made). It is
// needed before the window, and config.otml is only read after it (init.lua).
constexpr auto LIGHT_MODE_KEY = L"Software\\Mythos";
constexpr auto LIGHT_MODE_VALUE = L"LightMode";

constexpr COLORREF DWMWINDOWCOLOR = RGB(0, 0, 0);
constexpr COLORREF DWMACCENTCOLOR = RGB(255, 255, 255);

WIN32Window::WIN32Window()
{
    m_window = nullptr;
    m_instance = nullptr;
    m_deviceContext = nullptr;
    m_cursor = nullptr;
    m_minimumSize = Size(600, 480);
    m_size = Size(600, 480);
    m_hidden = true;

#ifdef OPENGL_ES
    m_eglConfig = 0;
    m_eglContext = 0;
    m_eglDisplay = 0;
    m_eglSurface = 0;
#else
    m_wglContext = nullptr;
#endif

    m_keyMap[VK_ESCAPE] = Fw::KeyEscape;
    m_keyMap[VK_TAB] = Fw::KeyTab;
    m_keyMap[VK_RETURN] = Fw::KeyEnter;
    m_keyMap[VK_BACK] = Fw::KeyBackspace;
    m_keyMap[VK_SPACE] = Fw::KeySpace;

    m_keyMap[VK_PRIOR] = Fw::KeyPageUp;
    m_keyMap[VK_NEXT] = Fw::KeyPageDown;
    m_keyMap[VK_HOME] = Fw::KeyHome;
    m_keyMap[VK_END] = Fw::KeyEnd;
    m_keyMap[VK_INSERT] = Fw::KeyInsert;
    m_keyMap[VK_DELETE] = Fw::KeyDelete;

    m_keyMap[VK_UP] = Fw::KeyUp;
    m_keyMap[VK_DOWN] = Fw::KeyDown;
    m_keyMap[VK_LEFT] = Fw::KeyLeft;
    m_keyMap[VK_RIGHT] = Fw::KeyRight;

    m_keyMap[VK_NUMLOCK] = Fw::KeyNumLock;
    m_keyMap[VK_SCROLL] = Fw::KeyScrollLock;
    m_keyMap[VK_CAPITAL] = Fw::KeyCapsLock;
    m_keyMap[VK_SNAPSHOT] = Fw::KeyPrintScreen;
    m_keyMap[VK_PAUSE] = Fw::KeyPause;

    m_keyMap[VK_CONTROL] = Fw::KeyCtrl;
    m_keyMap[VK_LCONTROL] = Fw::KeyCtrl;
    m_keyMap[VK_RCONTROL] = Fw::KeyCtrl;
    m_keyMap[VK_SHIFT] = Fw::KeyShift;
    m_keyMap[VK_LSHIFT] = Fw::KeyShift;
    m_keyMap[VK_RSHIFT] = Fw::KeyShift;
    m_keyMap[VK_MENU] = Fw::KeyAlt;
    m_keyMap[VK_LMENU] = Fw::KeyAlt;
    m_keyMap[VK_RMENU] = Fw::KeyAlt;
    m_keyMap[VK_LWIN] = Fw::KeyMeta;
    m_keyMap[VK_RWIN] = Fw::KeyMeta;
    m_keyMap[VK_APPS] = Fw::KeyMenu;

    // ascii characters
    /*
    m_keyMap['!'] = Fw::KeyExclamation;
    m_keyMap['"'] = Fw::KeyQuote;
    m_keyMap['#'] = Fw::KeyNumberSign;
    m_keyMap['$'] = Fw::KeyDollar;
    m_keyMap['%'] = Fw::KeyPercent;
    m_keyMap['$'] = Fw::KeyAmpersand;
    m_keyMap['\''] = Fw::KeyApostrophe;
    m_keyMap['('] = Fw::KeyLeftParen;
    m_keyMap[')'] = Fw::KeyRightParen;
    m_keyMap['*'] = Fw::KeyAsterisk;
    m_keyMap['+'] = Fw::KeyPlus;
    m_keyMap['.'] = Fw::KeyComma;
    m_keyMap['-'] = Fw::KeyMinus;
    m_keyMap['.'] = Fw::KeyPeriod;
    m_keyMap['/'] = Fw::KeySlash;
    */

    m_keyMap['0'] = Fw::Key0;
    m_keyMap['1'] = Fw::Key1;
    m_keyMap['2'] = Fw::Key2;
    m_keyMap['3'] = Fw::Key3;
    m_keyMap['4'] = Fw::Key4;
    m_keyMap['5'] = Fw::Key5;
    m_keyMap['6'] = Fw::Key6;
    m_keyMap['7'] = Fw::Key7;
    m_keyMap['8'] = Fw::Key8;
    m_keyMap['9'] = Fw::Key9;

    /*
    m_keyMap[':'] = Fw::KeyColon;
    m_keyMap[';'] = Fw::KeySemicolon;
    m_keyMap['<'] = Fw::KeyLess;
    m_keyMap['='] = Fw::KeyEqual;
    m_keyMap['>'] = Fw::KeyGreater;
    m_keyMap['?'] = Fw::KeyQuestion;
    m_keyMap['@'] = Fw::KeyAtSign;
    */

    m_keyMap['A'] = Fw::KeyA;
    m_keyMap['B'] = Fw::KeyB;
    m_keyMap['C'] = Fw::KeyC;
    m_keyMap['D'] = Fw::KeyD;
    m_keyMap['E'] = Fw::KeyE;
    m_keyMap['F'] = Fw::KeyF;
    m_keyMap['G'] = Fw::KeyG;
    m_keyMap['H'] = Fw::KeyH;
    m_keyMap['I'] = Fw::KeyI;
    m_keyMap['J'] = Fw::KeyJ;
    m_keyMap['K'] = Fw::KeyK;
    m_keyMap['L'] = Fw::KeyL;
    m_keyMap['M'] = Fw::KeyM;
    m_keyMap['N'] = Fw::KeyN;
    m_keyMap['O'] = Fw::KeyO;
    m_keyMap['P'] = Fw::KeyP;
    m_keyMap['Q'] = Fw::KeyQ;
    m_keyMap['R'] = Fw::KeyR;
    m_keyMap['S'] = Fw::KeyS;
    m_keyMap['T'] = Fw::KeyT;
    m_keyMap['U'] = Fw::KeyU;
    m_keyMap['V'] = Fw::KeyV;
    m_keyMap['W'] = Fw::KeyW;
    m_keyMap['X'] = Fw::KeyX;
    m_keyMap['Y'] = Fw::KeyY;
    m_keyMap['Z'] = Fw::KeyZ;

    /*
    m_keyMap['['] = Fw::KeyLeftBracket;
    m_keyMap['\\'] = Fw::KeyBackslash;
    m_keyMap[']'] = Fw::KeyRightBracket;
    m_keyMap['^'] = Fw::KeyCaret;
    m_keyMap['_'] = Fw::KeyUnderscore;
    m_keyMap['`'] = Fw::KeyGrave;
    m_keyMap['{'] = Fw::KeyLeftCurly;
    m_keyMap['|'] = Fw::KeyBar;
    m_keyMap['}'] = Fw::KeyRightCurly;
    m_keyMap['~'] = Fw::KeyTilde;
    */

    // keypad
    /*
    m_keyMap[VK_ADD] = Fw::KeyPlus;
    m_keyMap[VK_SUBTRACT] = Fw::KeyMinus;
    m_keyMap[VK_DECIMAL] = Fw::KeyPeriod;
    m_keyMap[VK_DIVIDE] = Fw::KeySlash;
    m_keyMap[VK_MULTIPLY] = Fw::KeyAsterisk;
    */

    m_keyMap[VK_OEM_1] = Fw::KeySemicolon;
    m_keyMap[VK_OEM_2] = Fw::KeySlash;
    m_keyMap[VK_OEM_3] = Fw::KeyGrave;
    m_keyMap[VK_OEM_4] = Fw::KeyLeftBracket;
    m_keyMap[VK_OEM_5] = Fw::KeyBackslash;
    m_keyMap[VK_OEM_6] = Fw::KeyRightBracket;
    m_keyMap[VK_OEM_7] = Fw::KeyApostrophe;
    m_keyMap[VK_OEM_MINUS] = Fw::KeyMinus;
    m_keyMap[VK_OEM_PLUS] = Fw::KeyEqual;
    m_keyMap[VK_OEM_COMMA] = Fw::KeyComma;
    m_keyMap[VK_OEM_PERIOD] = Fw::KeyPeriod;

    m_keyMap[VK_F1] = Fw::KeyF1;
    m_keyMap[VK_F2] = Fw::KeyF2;
    m_keyMap[VK_F3] = Fw::KeyF3;
    m_keyMap[VK_F4] = Fw::KeyF4;
    m_keyMap[VK_F5] = Fw::KeyF5;
    m_keyMap[VK_F6] = Fw::KeyF6;
    m_keyMap[VK_F7] = Fw::KeyF7;
    m_keyMap[VK_F8] = Fw::KeyF8;
    m_keyMap[VK_F9] = Fw::KeyF9;
    m_keyMap[VK_F10] = Fw::KeyF10;
    m_keyMap[VK_F11] = Fw::KeyF11;
    m_keyMap[VK_F12] = Fw::KeyF12;
}

void WIN32Window::init()
{
    timeBeginPeriod(1);

    m_instance = GetModuleHandle(nullptr);

    internalCreateWindow();

    if (getLightModeChoice() == 1) {
        switchToLightMode("chosen in the settings");
        return;
    }

    internalCreateGLContext();
    internalRestoreGLContext();

    if (!SoftGL::on && getLightModeChoice() == 0 && isDrawnByProcessor())
        switchToLightMode("no video card to draw with");
}

void WIN32Window::terminate()
{
    SetCursor(nullptr);
    if (m_defaultCursor) {
        DestroyCursor(m_defaultCursor);
        m_defaultCursor = nullptr;
    }

    for (const auto& cursorState : m_cursors) {
        for (const HCURSOR& cursor : cursorState.cursors)
            DestroyCursor(cursor);
    }
    m_cursors.clear();

    internalDestroyGLContext();
    internalDestroyWindow();
    m_instance = nullptr;

    timeEndPeriod(1);
}

struct WindowProcProxy
{
    static LRESULT CALLBACK call(const HWND hWnd, const uint32_t uMsg, const WPARAM wParam, const LPARAM lParam)
    {
        auto* const ww = static_cast<WIN32Window*>(&g_window);
        return ww->windowProc(hWnd, uMsg, wParam, lParam);
    }
};

void WIN32Window::internalCreateWindow()
{
    m_defaultCursor = LoadCursor(nullptr, IDC_ARROW);
    WNDCLASSA wc;
    wc.style = CS_HREDRAW | CS_VREDRAW | CS_OWNDC;
    wc.lpfnWndProc = static_cast<WNDPROC>(WindowProcProxy::call);
    wc.cbClsExtra = 0;
    wc.cbWndExtra = 0;
    wc.hInstance = m_instance;
    wc.hIcon = LoadIcon(nullptr, IDI_WINLOGO);
    wc.hCursor = m_defaultCursor;
    wc.hbrBackground = static_cast<HBRUSH>(GetStockObject(WHITE_BRUSH));
    wc.lpszMenuName = nullptr;
    wc.lpszClassName = WINDOW_NAME;

    if (!RegisterClassA(&wc))
        g_logger.fatal("Failed to register the window class.");
    constexpr DWORD dwExStyle = WS_EX_APPWINDOW | WS_EX_WINDOWEDGE,
        dwStyle = WS_OVERLAPPEDWINDOW;

    // initialize in the center of the screen
    m_position = ((getDisplaySize() - m_size) / 2).toPoint();

    const auto& screenRect = adjustWindowRect(Rect(m_position, m_size));

    updateUnmaximizedCoords();
    m_window = CreateWindowExA(dwExStyle,
                               WINDOW_NAME,
                               nullptr,
                               dwStyle,
                               screenRect.left(),
                               screenRect.top(),
                               screenRect.width(),
                               screenRect.height(),
                               nullptr,
                               nullptr,
                               m_instance,
                               nullptr);

    if (!m_window)
        g_logger.fatal("Unable to create window");

    ShowWindow(m_window, SW_HIDE);

    m_deviceContext = GetDC(m_window);
    if (!m_deviceContext)
        g_logger.fatal("GetDC failed");
}

void WIN32Window::internalDestroyWindow()
{
    if (m_deviceContext) {
        if (!ReleaseDC(m_window, m_deviceContext))
            g_logger.error("Release device context failed.");
        m_deviceContext = nullptr;
    }

    if (m_window) {
        if (!DestroyWindow(m_window))
            g_logger.error("ERROR: Destroy window failed.");
        m_window = nullptr;
    }

    if (m_instance && !UnregisterClassA(WINDOW_NAME, m_instance))
        g_logger.error("UnregisterClassA failed: " + std::to_string(GetLastError()));
}

int WIN32Window::getLightModeChoice()
{
    // for who cannot get to the settings (a driver that closes the client)
    if (g_app.getStartupOptions().find("--light") != std::string::npos)
        return 1;

    DWORD choice = 0, size = sizeof(choice);
    if (RegGetValueW(HKEY_CURRENT_USER, LIGHT_MODE_KEY, LIGHT_MODE_VALUE, RRF_RT_REG_DWORD, nullptr, &choice, &size) != ERROR_SUCCESS || choice > 2)
        return 0;
    return static_cast<int>(choice);
}

void WIN32Window::setLightModeChoice(const int choice)
{
    const DWORD value = choice;
    if (RegSetKeyValueW(HKEY_CURRENT_USER, LIGHT_MODE_KEY, LIGHT_MODE_VALUE, REG_DWORD, &value, sizeof(value)) != ERROR_SUCCESS)
        g_logger.error("Could not keep the choice about the light mode");
}

// Windows' own OpenGL (1.1), Direct3D's processor (WARP) and the like: they imitate
// a video card, and take many times longer than the light mode for the same picture
bool WIN32Window::isDrawnByProcessor()
{
    const auto* renderer = reinterpret_cast<const char*>(glGetString(GL_RENDERER));
    const auto* version = reinterpret_cast<const char*>(glGetString(GL_VERSION));
    // (before OpenGL 2.0 there are no shaders, and the client could not even open)
    if (!renderer || !version || std::string_view(version).starts_with("1."))
        return true;

    for (const auto* name : { "GDI Generic", "Basic Render", "WARP", "SwiftShader", "llvmpipe", "softpipe" }) {
        if (std::string_view(renderer).find(name) != std::string_view::npos)
            return true;
    }
    return false;
}

void WIN32Window::switchToLightMode(const std::string& reason)
{
    // a window OpenGL or Direct3D drew on takes nothing from GDI any more
    internalDestroyGLContext();
    internalDestroyWindow();
    internalCreateWindow();

    SoftGL::on = true;
    SoftGL::resize(m_size.width(), m_size.height());

    // later, when init.lua has opened the log file
    g_dispatcher.addEvent([reason] { g_logger.info("Light mode, drawing without the video card: {}", reason); });
}

void WIN32Window::internalCreateGLContext()
{
#ifdef OPENGL_ES
    std::string failures;

    // One way of drawing, the usual config first and simpler ones after it
    // (none asks for depth or stencil, so only the colors can be lowered).
    // Leaves nothing behind when it fails.
    const auto tryDisplay = [&](const std::string_view name, const EGLDisplay display, const EGLint version) {
        const auto failed = [&](const std::string_view step) {
            const auto failure = fmt::format("{}, {}: 0x{:x}", name, step, static_cast<uint32_t>(eglGetError()));
            g_logger.warning("EGL: {}", failure);
            failures += failure + "\n";
        };

        m_eglDisplay = display;
        if (m_eglDisplay == EGL_NO_DISPLAY) {
            failed("display");
            return false;
        }

        if (!eglInitialize(m_eglDisplay, nullptr, nullptr)) {
            failed("initialize");
            internalDestroyGLContext();
            return false;
        }

        static constexpr EGLint colorSizes[][4] = { { 8, 8, 8, 8 }, { 8, 8, 8, 0 }, { 5, 6, 5, 0 } };
        for (const auto& [red, green, blue, alpha] : colorSizes) {
            const EGLint configList[] = {
                EGL_RENDERABLE_TYPE, version >= 3 ? EGL_OPENGL_ES3_BIT : EGL_OPENGL_ES2_BIT,
                EGL_RED_SIZE, red,
                EGL_GREEN_SIZE, green,
                EGL_BLUE_SIZE, blue,
                EGL_ALPHA_SIZE, alpha,
                EGL_NONE
            };
            const EGLint contextAttrList[] = {
                EGL_CONTEXT_CLIENT_VERSION, version,
                EGL_NONE
            };

            // finding none is a success with numConfig 0 (the error stays 0x3000)
            // that sets no config: the surface then failed with 12293, bad config
            EGLint numConfig = 0;
            if (!eglChooseConfig(m_eglDisplay, configList, &m_eglConfig, 1, &numConfig) || numConfig < 1) {
                failed(fmt::format("config {}{}{}{}", red, green, blue, alpha));
                continue;
            }

            m_eglSurface = eglCreateWindowSurface(m_eglDisplay, m_eglConfig, m_window, nullptr);
            if (m_eglSurface == EGL_NO_SURFACE) {
                failed("surface");
                continue;
            }

            m_eglContext = eglCreateContext(m_eglDisplay, m_eglConfig, EGL_NO_CONTEXT, contextAttrList);
            if (m_eglContext != EGL_NO_CONTEXT && eglMakeCurrent(m_eglDisplay, m_eglSurface, m_eglSurface, m_eglContext))
                return true;

            failed("context");
            if (m_eglContext != EGL_NO_CONTEXT) {
                eglDestroyContext(m_eglDisplay, m_eglContext);
                m_eglContext = EGL_NO_CONTEXT;
            }
            eglDestroySurface(m_eglDisplay, m_eglSurface);
            m_eglSurface = EGL_NO_SURFACE;
        }

        internalDestroyGLContext();
        return false;
    };

    if (tryDisplay("default", eglGetDisplay(m_deviceContext), 3))
        return;

    // Below Direct3D 10.1 ANGLE's default offers only ES 2 (and it is Direct3D 9
    // on a DirectX 9 card). The other ways to ES 3, fastest first; the OpenGL one
    // after WARP, as it asks the most of an old driver. ES 2 is the last: the
    // painter keeps to it, but on such a card some repeated textures may not show.
    // From WARP on they are only for who chose to never have the light mode.
    static const char* const es3OnD3D10[] = { "allowES3OnFL100", nullptr };
    const struct
    {
        const char* name;
        EGLAttrib type, option, value;
    } ways[] = {
        { "Direct3D 10.0", EGL_PLATFORM_ANGLE_TYPE_D3D11_ANGLE, EGL_FEATURE_OVERRIDES_ENABLED_ANGLE, reinterpret_cast<EGLAttrib>(es3OnD3D10) },
        { "WARP", EGL_PLATFORM_ANGLE_TYPE_D3D11_ANGLE, EGL_PLATFORM_ANGLE_DEVICE_TYPE_ANGLE, EGL_PLATFORM_ANGLE_DEVICE_TYPE_D3D_WARP_ANGLE },
        { "OpenGL", EGL_PLATFORM_ANGLE_TYPE_OPENGL_ANGLE, EGL_NONE, EGL_NONE },
    };

    // not the EXT one: its attributes are 32 bits and the option list is a pointer
    const auto getPlatformDisplay = reinterpret_cast<PFNEGLGETPLATFORMDISPLAYPROC>(eglGetProcAddress("eglGetPlatformDisplay"));
    std::string_view used;
    for (const auto& way : ways) {
        if (!getPlatformDisplay || (way.name == std::string_view("WARP") && getLightModeChoice() != 2))
            break;
        const EGLAttrib displayAttrList[] = { EGL_PLATFORM_ANGLE_TYPE_ANGLE, way.type, way.option, way.value, EGL_NONE };
        if (tryDisplay(way.name, getPlatformDisplay(EGL_PLATFORM_ANGLE_ANGLE, m_deviceContext, displayAttrList), 3)) {
            used = way.name;
            break;
        }
    }
    if (used.empty() && getLightModeChoice() != 2) {
        switchToLightMode("no way to draw with the video card:\n" + failures);
        return;
    }
    if (used.empty() && tryDisplay("ES 2", eglGetDisplay(m_deviceContext), 2))
        used = "ES 2";

    if (!used.empty()) {
        // later, when init.lua has opened the log file and the renderer is known
        // (its name tells the card and the shader model, i.e. the feature level)
        g_dispatcher.addEvent([used, failures] {
            g_logger.warning("EGL: drawing with the fallback '{}' on {}, after:\n{}", used, g_graphics.getRenderer(), failures);
        });

        // WARP draws on the processor: every pixel of the window, every frame
        if (used == "WARP") {
            MessageBoxW(m_window,
                        L"Sua placa de v\u00eddeo (ou o driver dela) n\u00e3o tem DirectX 10. O jogo vai abrir desenhando pelo processador, e pode ficar lento.\n"
                        L"Atualize o driver da placa de v\u00eddeo ou diminua a janela do jogo.\n\n"
                        L"Your video card (or its driver) has no DirectX 10. The game will draw on the processor and may be slow.\n"
                        L"Update the video card driver or make the game window smaller.",
                        L"Mythos", MB_OK | MB_ICONWARNING | MB_SETFOREGROUND);
        }
        return;
    }

    if (!startOpenGLClient()) {
        const auto message =
            L"Sua placa de v\u00eddeo (ou o driver dela) n\u00e3o suporta o jogo.\n"
            L"Atualize o driver da placa de v\u00eddeo (NVIDIA, AMD ou Intel) ou jogue pelo navegador:\n"
            L"https://mythosot.com.br/play/\n\n"
            L"Your video card (or its driver) does not support the game.\n"
            L"Update the video card driver (NVIDIA, AMD or Intel) or play in the browser:\n"
            L"https://mythosot.com.br/play/\n\n" + stdext::utf8_to_utf16(failures);
        MessageBoxW(m_window, message.c_str(), L"Mythos", MB_OK | MB_ICONERROR | MB_SETFOREGROUND);
    }

    // the same way out as g_logger.fatal, without its raw message
    exit(-1);
#else
    static PIXELFORMATDESCRIPTOR pfd = { sizeof(PIXELFORMATDESCRIPTOR),
                                         1,
                                         PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL | PFD_DOUBLEBUFFER,
                                         PFD_TYPE_RGBA,
                                         32,                         // Select Our Color Depth
                                         8, 0, 8, 0, 8, 0,           // Color Bits Ignored
                                         8,                          // Alpha Buffer Bits
                                         0,                          // Shift Bit Ignored
                                         0,                          // No Accumulation Buffer
                                         0, 0, 0, 0,                 // Accumulation Bits Ignored
                                         0,                          // Z-Buffer (Depth Buffer)
                                         0,                          // No Stencil Buffer
                                         0,                          // No Auxiliary Buffer
                                         PFD_MAIN_PLANE,             // Main Drawing Layer
                                         0,                          // Reserved
                                         0, 0, 0
    };                  // Layer Masks Ignored

    const auto failed = [this](const char* what) {
        if (getLightModeChoice() == 2)
            g_logger.fatal(what);
        switchToLightMode(what);
    };

    const uint32_t pixelFormat = ChoosePixelFormat(m_deviceContext, &pfd);
    if (!pixelFormat)
        return failed("Could not find a suitable pixel format");

    if (!SetPixelFormat(m_deviceContext, pixelFormat, &pfd))
        return failed("Could not set the pixel format");

    if ((m_wglContext = wglCreateContext(m_deviceContext)) == nullptr)
        return failed("Unable to create GL context");
#endif
}

void WIN32Window::internalDestroyGLContext()
{
#ifdef OPENGL_ES
    if (m_eglDisplay) {
        if (m_eglContext) {
            eglDestroyContext(m_eglDisplay, m_eglContext);
            m_eglContext = 0;
        }
        if (m_eglSurface) {
            eglDestroySurface(m_eglDisplay, m_eglSurface);
            m_eglSurface = 0;
        }
        eglTerminate(m_eglDisplay);
        m_eglDisplay = 0;
    }
#else
    if (m_wglContext) {
        if (!wglMakeCurrent(nullptr, nullptr))
            g_logger.error("Release of dc and rc failed.");
        if (!wglDeleteContext(m_wglContext))
            g_logger.error("Release rendering context failed.");
        m_wglContext = nullptr;
    }
#endif
}

void WIN32Window::internalRestoreGLContext() const
{
    if (SoftGL::on)
        return;
#ifdef OPENGL_ES
    if (!eglMakeCurrent(m_eglDisplay, m_eglSurface, m_eglSurface, m_eglContext))
        g_logger.fatal("Unable to make current EGL context");
#else
    if (!wglMakeCurrent(m_deviceContext, m_wglContext))
        g_logger.fatal("Unable to make current WGL context");
#endif
}

bool WIN32Window::isExtensionSupported(const char* ext)
{
#ifdef OPENGL_ES
    //TODO
    return false;
#else
    const auto wglGetExtensionsString = static_cast<const char* (__stdcall*)()>(getExtensionProcAddress("wglGetExtensionsStringEXT"));
    if (!wglGetExtensionsString)
        return false;

    const char* exts = wglGetExtensionsString();
    if (exts && strstr(exts, ext))
        return true;

    return false;
#endif
}

void* WIN32Window::getExtensionProcAddress(const char* ext)
{
#ifdef OPENGL_ES
    //TODO
    return NULL;
#else
    return (void*)wglGetProcAddress(ext);
#endif
}

void WIN32Window::move(const Point& pos)
{
    g_mainDispatcher.addEvent([&, pos] {
        const Rect clientRect(pos, getClientRect().size());
        const auto& windowRect = adjustWindowRect(clientRect);
        MoveWindow(m_window, windowRect.x(), windowRect.y(), windowRect.width(), windowRect.height(), TRUE);
        if (m_hidden)
            ShowWindow(m_window, SW_HIDE);
    });
}

void WIN32Window::resize(const Size& size)
{
    g_mainDispatcher.addEvent([&, size] {
        if (size.width() < m_minimumSize.width() || size.height() < m_minimumSize.height())
            return;
        const Rect clientRect(getClientRect().topLeft(), size);
        const auto& windowRect = adjustWindowRect(clientRect);
        MoveWindow(m_window, windowRect.x(), windowRect.y(), windowRect.width(), windowRect.height(), TRUE);
        if (m_hidden)
            ShowWindow(m_window, SW_HIDE);
    });
}

void WIN32Window::show()
{
    g_mainDispatcher.addEvent([this] {
        m_hidden = false;
        if (m_maximized)
            ShowWindow(m_window, SW_MAXIMIZE);
        else
            ShowWindow(m_window, SW_SHOW);
    });
}

void WIN32Window::hide()
{
    g_mainDispatcher.addEvent([this] {
        m_hidden = true;
        ShowWindow(m_window, SW_HIDE);
    });
}

void WIN32Window::maximize()
{
    g_mainDispatcher.addEvent([this] {
        if (!m_hidden)
            ShowWindow(m_window, SW_MAXIMIZE);
        else
            m_maximized = true;
    });
}

void WIN32Window::poll()
{
    AutoStat s(STATS_RENDER, "PollWindow");
    fireKeysPress();
    MSG msg;
    while (PeekMessage(&msg, nullptr, 0, 0, PM_REMOVE)) {
        TranslateMessage(&msg);
        DispatchMessage(&msg);
    }

    updateUnmaximizedCoords();
    updateCursor();
}

void WIN32Window::updateCursor()
{
    if (m_currentCursorId < 0 || m_currentCursorId >= static_cast<int>(m_cursors.size()))
        return;

    const auto& state = m_cursors[m_currentCursorId];
    if (state.cursors.size() <= 1)
        return;

    const int delay = state.delays[m_cursorFrame];
    if (m_cursorTimer.ticksElapsed() >= delay) {
        m_cursorTimer.restart();
        m_cursorFrame = (m_cursorFrame + 1) % state.cursors.size();
        m_cursor = state.cursors[m_cursorFrame];
        SetCursor(m_cursor);
    }
}

Fw::Key WIN32Window::retranslateVirtualKey(const WPARAM wParam, const LPARAM lParam)
{
    // ignore numpad keys when numlock is on
    if ((wParam >= VK_NUMPAD0 && wParam <= VK_NUMPAD9) || wParam == VK_SEPARATOR)
        return Fw::KeyUnknown;

    // lParam will have this state when receiving insert,end,down,etc presses from numpad
    if (!(((HIWORD(lParam) >> 8) & 0xFF) & 1)) {
        const bool numlockOn = GetKeyState(VK_NUMLOCK);
        // retranslate numpad keys
        switch (wParam) {
            case VK_INSERT:
                return numlockOn ? Fw::KeyUnknown : Fw::KeyNumpad0;
            case VK_END:
                return numlockOn ? Fw::KeyUnknown : Fw::KeyNumpad1;
            case VK_DOWN:
                return numlockOn ? Fw::KeyUnknown : Fw::KeyNumpad2;
            case VK_NEXT:
                return numlockOn ? Fw::KeyUnknown : Fw::KeyNumpad3;
            case VK_LEFT:
                return numlockOn ? Fw::KeyUnknown : Fw::KeyNumpad4;
            case VK_CLEAR:
                return numlockOn ? Fw::KeyUnknown : Fw::KeyNumpad5;
            case VK_RIGHT:
                return numlockOn ? Fw::KeyUnknown : Fw::KeyNumpad6;
            case VK_HOME:
                return numlockOn ? Fw::KeyUnknown : Fw::KeyNumpad7;
            case VK_UP:
                return numlockOn ? Fw::KeyUnknown : Fw::KeyNumpad8;
            case VK_PRIOR:
                return numlockOn ? Fw::KeyUnknown : Fw::KeyNumpad9;
        }
    }

    Fw::Key key = Fw::KeyUnknown;
    if (m_keyMap.contains(wParam))
        key = m_keyMap[wParam];

    // actually ignore modifier keys, their states are already stored in m_inputEvent.keyboardModifiers
#if defined(__APPLE__)
    if (key == Fw::KeyMeta || key == Fw::KeyCtrl || key == Fw::KeyShift)
        key = Fw::KeyUnknown;
#else
    if (key == Fw::KeyAlt || key == Fw::KeyCtrl || key == Fw::KeyShift || key == Fw::KeyMeta)
        key = Fw::KeyUnknown;
#endif

    return key;
}

#define IsKeyDown(a) (GetKeyState(a) & 0x80)

LRESULT WIN32Window::windowProc(const HWND hWnd, const uint32_t uMsg, const WPARAM wParam, const LPARAM lParam)
{
    m_inputEvent.keyboardModifiers = 0;
    if (IsKeyDown(VK_CONTROL)) {
        m_inputEvent.keyboardModifiers |= Fw::KeyboardCtrlModifier;
        m_inputEvent.keyboardModifiers |= Fw::KeyboardPrimaryModifier;
    }
    if (IsKeyDown(VK_SHIFT))
        m_inputEvent.keyboardModifiers |= Fw::KeyboardShiftModifier;
#if defined(__APPLE__)
    if (IsKeyDown(VK_LWIN))
        m_inputEvent.keyboardModifiers |= Fw::KeyboardAltModifier;
#else
    if (IsKeyDown(VK_MENU))
        m_inputEvent.keyboardModifiers |= Fw::KeyboardAltModifier;
#endif
    if (IsKeyDown(VK_LWIN) || IsKeyDown(VK_RWIN))
        m_inputEvent.keyboardModifiers |= Fw::KeyboardMetaModifier;

    bool signalKeyEvent = false;
    switch (uMsg) {
        case WM_SETCURSOR:
        {
            if (LOWORD(lParam) == HTCLIENT && m_cursor)
                SetCursor(m_cursor);
            else
                return DefWindowProc(hWnd, uMsg, wParam, lParam);
            break;
        }
        case WM_ACTIVATE:
        {
            m_focused = !(wParam == WA_INACTIVE);
            releaseAllKeys();
            break;
        }
        case WM_SETFOCUS:
        case WM_KILLFOCUS:
        {
            releaseAllKeys();
            break;
        }
        case WM_CHAR:
        {
            if (wParam >= 32 && wParam <= 255) {
                m_inputEvent.reset(Fw::KeyTextInputEvent);
                m_inputEvent.keyText = wParam;
                if (m_onInputEvent)
                    m_onInputEvent(m_inputEvent);
            }
            break;
        }
        case WM_CLOSE:
        {
            m_onClose();
            break;
        }
        case WM_KEYDOWN:
        {
            signalKeyEvent = true;
            processKeyDown(retranslateVirtualKey(wParam, lParam));
            break;
        }
        case WM_KEYUP:
        {
            signalKeyEvent = true;
            processKeyUp(retranslateVirtualKey(wParam, lParam));
            break;
        }
        case WM_SYSKEYUP:
        {
            signalKeyEvent = true;
            processKeyUp(retranslateVirtualKey(wParam, lParam));
            break;
        }
        case WM_SYSKEYDOWN:
        {
            if (wParam == VK_F4 && m_inputEvent.keyboardModifiers & Fw::KeyboardAltModifier)
                return DefWindowProc(hWnd, uMsg, wParam, lParam);

            signalKeyEvent = true;
            processKeyDown(retranslateVirtualKey(wParam, lParam));
            break;
        }
        case WM_LBUTTONDOWN:
        {
            SetCapture(m_window);
            m_inputEvent.reset(Fw::MousePressInputEvent);
            m_inputEvent.mouseButton = Fw::MouseLeftButton;
            m_mouseButtonStates |= 1 << Fw::MouseLeftButton;
            if (m_onInputEvent)
                m_onInputEvent(m_inputEvent);
            break;
        }
        case WM_LBUTTONUP:
        {
            SetCapture(nullptr);
            m_inputEvent.reset(Fw::MouseReleaseInputEvent);
            m_inputEvent.mouseButton = Fw::MouseLeftButton;
            g_dispatcher.addEvent([this] { m_mouseButtonStates &= ~(1 << Fw::MouseLeftButton); });
            if (m_onInputEvent)
                m_onInputEvent(m_inputEvent);
            break;
        }
        case WM_MBUTTONDOWN:
        {
            SetCapture(m_window);
            m_inputEvent.reset(Fw::MousePressInputEvent);
            m_inputEvent.mouseButton = Fw::MouseMidButton;
            m_mouseButtonStates |= 1 << Fw::MouseMidButton;
            if (m_onInputEvent)
                m_onInputEvent(m_inputEvent);
            break;
        }
        case WM_MBUTTONUP:
        {
            SetCapture(nullptr);
            m_inputEvent.reset(Fw::MouseReleaseInputEvent);
            m_inputEvent.mouseButton = Fw::MouseMidButton;
            g_dispatcher.addEvent([this] { m_mouseButtonStates &= ~(1 << Fw::MouseMidButton); });
            if (m_onInputEvent)
                m_onInputEvent(m_inputEvent);
            break;
        }
        case WM_RBUTTONDOWN:
        {
            SetCapture(m_window);
            m_inputEvent.reset(Fw::MousePressInputEvent);
            m_inputEvent.mouseButton = Fw::MouseRightButton;
            m_mouseButtonStates |= 1 << Fw::MouseRightButton;
            if (m_onInputEvent)
                m_onInputEvent(m_inputEvent);
            break;
        }
        case WM_RBUTTONUP:
        {
            SetCapture(nullptr);
            m_inputEvent.reset(Fw::MouseReleaseInputEvent);
            m_inputEvent.mouseButton = Fw::MouseRightButton;
            g_dispatcher.addEvent([this] { m_mouseButtonStates &= ~(1 << Fw::MouseRightButton); });
            if (m_onInputEvent)
                m_onInputEvent(m_inputEvent);
            break;
        }

        case WM_XBUTTONDOWN:
        {
            SetCapture(m_window);

            const uint32_t mouseButton = (Fw::MouseXButton - 1) + GET_XBUTTON_WPARAM(wParam);
            m_inputEvent.reset(Fw::MousePressInputEvent);
            m_inputEvent.mouseButton = static_cast<Fw::MouseButton>(mouseButton);
            m_mouseButtonStates |= 1 << mouseButton;
            if (m_onInputEvent)
                m_onInputEvent(m_inputEvent);

            break;
        }
        case WM_XBUTTONUP:
        {
            SetCapture(nullptr);

            const uint32_t mouseButton = (Fw::MouseXButton - 1) + GET_XBUTTON_WPARAM(wParam);
            m_inputEvent.reset(Fw::MouseReleaseInputEvent);
            m_inputEvent.mouseButton = static_cast<Fw::MouseButton>(mouseButton);
            g_dispatcher.addEvent([this, mouseButton] { m_mouseButtonStates &= ~(1 << mouseButton); });
            if (m_onInputEvent)
                m_onInputEvent(m_inputEvent);

            break;
        }

        case WM_MOUSEMOVE:
        {
            m_inputEvent.reset(Fw::MouseMoveInputEvent);

            Point newMousePos(LOWORD(lParam), HIWORD(lParam));
            if (newMousePos.x >= 32767)
                newMousePos.x = 0;
            else
                newMousePos.x = std::min<int32_t>(newMousePos.x, m_size.width());

            if (newMousePos.y >= 32767)
                newMousePos.y = 0;
            else
                newMousePos.y = std::min<int32_t>(newMousePos.y, m_size.height());

            newMousePos /= m_displayDensity;

            m_inputEvent.mouseMoved = newMousePos - m_inputEvent.mousePos;
            m_inputEvent.mousePos = newMousePos;
            if (m_onInputEvent)
                m_onInputEvent(m_inputEvent);
            break;
        }
        case WM_MOUSEWHEEL:
        {
            m_inputEvent.reset(Fw::MouseWheelInputEvent);
            m_inputEvent.mouseButton = Fw::MouseMidButton;
            m_inputEvent.wheelDirection = static_cast<short>(HIWORD(wParam)) > 0 ? Fw::MouseWheelUp : Fw::MouseWheelDown;
            if (m_onInputEvent)
                m_onInputEvent(m_inputEvent);
            break;
        }
        case WM_MOVE:
        {
            m_position.x = static_cast<short>(LOWORD(lParam));
            m_position.y = static_cast<short>(HIWORD(lParam));
            break;
        }
        case WM_GETMINMAXINFO:
        {
            auto* const pMMI = reinterpret_cast<LPMINMAXINFO>(lParam);
            const auto& adjustedRect = adjustWindowRect(Rect(0, 0, m_minimumSize));
            pMMI->ptMinTrackSize.x = adjustedRect.width();
            pMMI->ptMinTrackSize.y = adjustedRect.height();
            break;
        }
        case WM_SIZE:
        {
            bool forceResize = false;
            switch (wParam) {
                case SIZE_MAXIMIZED:
                    m_maximized = true;
                    m_visible = true;
                    forceResize = true;
                    break;
                case SIZE_RESTORED:
                    m_maximized = false;
                    m_visible = true;
                    forceResize = true;
                    break;
                case SIZE_MINIMIZED:
                    m_visible = false;
                    break;
            }

            if (m_visible && m_deviceContext)
                internalRestoreGLContext();

            auto size = Size(LOWORD(lParam), HIWORD(lParam));
            size.setWidth(std::max<int32_t>(std::min<int32_t>(size.width(), 7680), 32));
            size.setHeight(std::max<int32_t>(std::min<int32_t>(size.height(), 4320), 32));

            if (m_visible && (forceResize || m_size != size)) {
                m_size = size;
                if (SoftGL::on)
                    SoftGL::resize(size.width(), size.height());
                m_onResize(m_size);
            }

            break;
        }
        default:
            return DefWindowProc(hWnd, uMsg, wParam, lParam);
    }

    if (m_inputEvent.keyboardModifiers || signalKeyEvent) {
        for (auto& keyListener : m_keyListeners)
            keyListener(m_inputEvent);
    }

    return 0;
}

void WIN32Window::swapBuffers()
{
    if (SoftGL::on) {
        if (!SoftGL::takeTouched())
            return;
        // its lines go from the lowest up, as GDI's do, but its red is where GDI's blue is
        struct { BITMAPINFOHEADER header; DWORD red, green, blue; } info{};
        info.header.biSize = sizeof(info.header);
        info.header.biWidth = SoftGL::width();
        info.header.biHeight = SoftGL::height();
        info.header.biPlanes = 1;
        info.header.biBitCount = 32;
        info.header.biCompression = BI_BITFIELDS;
        info.red = 0x000000FF;
        info.green = 0x0000FF00;
        info.blue = 0x00FF0000;
        SetDIBitsToDevice(m_deviceContext, 0, 0, SoftGL::width(), SoftGL::height(), 0, 0, 0, SoftGL::height(),
                          SoftGL::picture(), reinterpret_cast<const BITMAPINFO*>(&info), DIB_RGB_COLORS);
        return;
    }
#ifdef OPENGL_ES
    eglSwapBuffers(m_eglDisplay, m_eglSurface);
#else
    SwapBuffers(m_deviceContext);
#endif
}

void WIN32Window::showMouse()
{
    ShowCursor(true);
}

void WIN32Window::hideMouse()
{
    ShowCursor(false);
}

void WIN32Window::displayFatalError(const std::string_view message)
{
    MessageBoxW(m_window, stdext::latin1_to_utf16(message).data(), L"FATAL ERROR", MB_OK | MB_ICONERROR);
}

int WIN32Window::internalLoadMouseCursor(const ImagePtr& image, const Point& hotSpot)
{
    CursorState cursorState;
    std::vector<Image::AnimationFrame> frames;

    if (image->isAnimated()) {
        frames = image->getAnimation();
    } else {
        frames.push_back({ image, 0 });
    }

    for (const auto& frame : frames) {
        const auto& img = frame.image;
        const int width = img->getWidth();
        const int height = img->getHeight();
        const int n = width * height;

        std::vector<uint32_t> iconData(n);
        for (int i = 0; i < n; ++i) {
            auto* const pixel = (uint8_t*)&iconData[i];
            pixel[2] = *(img->getPixelData() + (i * 4) + 0); // R
            pixel[1] = *(img->getPixelData() + (i * 4) + 1); // G
            pixel[0] = *(img->getPixelData() + (i * 4) + 2); // B
            pixel[3] = *(img->getPixelData() + (i * 4) + 3); // A
        }

        const HBITMAP hbmColor = CreateBitmap(width, height, 1, 32, &iconData[0]);
        const HBITMAP hbmMask = CreateBitmap(width, height, 1, 1, nullptr);

        ICONINFO ii;
        ii.fIcon = FALSE;
        ii.xHotspot = hotSpot.x;
        ii.yHotspot = hotSpot.y;
        ii.hbmMask = hbmMask;
        ii.hbmColor = hbmColor;

        const HCURSOR cursor = static_cast<HCURSOR>(CreateIconIndirect(&ii));
        DeleteObject(hbmMask);
        DeleteObject(hbmColor);

        if (!cursor) {
            g_logger.error("Failed to create colored cursor");
            return -1;
        }

        cursorState.cursors.push_back(cursor);
        cursorState.delays.push_back(frame.delay);
    }

    m_cursors.push_back(cursorState);
    return m_cursors.size() - 1;
}

void WIN32Window::setMouseCursor(int cursorId)
{
    g_mainDispatcher.addEvent([&, cursorId] {
        if (cursorId >= static_cast<int>(m_cursors.size()) || cursorId < 0)
            return;

        m_currentCursorId = cursorId;
        m_cursorFrame = 0;
        m_cursor = m_cursors[cursorId].cursors[0];
        
        if (m_cursors[cursorId].cursors.size() > 1) {
            m_cursorTimer.restart();
        }
        
        SetCursor(m_cursor);
        ShowCursor(true);
    });
}

void WIN32Window::restoreMouseCursor()
{
    g_mainDispatcher.addEvent([this] {
        if (m_cursor) {
            m_cursor = nullptr;
            SetCursor(m_defaultCursor);
            ShowCursor(true);
        }
    });
}

void WIN32Window::setSystemCursor(const std::string& cursorName)
{
    g_mainDispatcher.addEvent([this, cursorName] {
        LPCTSTR cursorId = IDC_ARROW;
        
        if (cursorName == "arrow" || cursorName == "default") {
            cursorId = IDC_ARROW;
        } else if (cursorName == "horizontal" || cursorName == "sizewe") {
            cursorId = IDC_SIZEWE;  // Horizontal resize cursor (↔)
        } else if (cursorName == "vertical" || cursorName == "sizens") {
            cursorId = IDC_SIZENS;  // Vertical resize cursor (↕)
        } else if (cursorName == "diagonal1" || cursorName == "sizenwse") {
            cursorId = IDC_SIZENWSE;  // Diagonal resize cursor (↖↘)
        } else if (cursorName == "diagonal2" || cursorName == "sizenesw") {
            cursorId = IDC_SIZENESW;  // Diagonal resize cursor (↗↙)
        } else if (cursorName == "move" || cursorName == "sizeall") {
            cursorId = IDC_SIZEALL;  // Move cursor (four-directional arrows)
        } else if (cursorName == "text" || cursorName == "ibeam" || cursorName == "textselect") {
            cursorId = IDC_IBEAM;   // Text cursor/Text Select
        } else if (cursorName == "hand" || cursorName == "pointer" || cursorName == "link" || cursorName == "linkselect") {
            cursorId = IDC_HAND;    // Hand/pointer cursor/Link Select
        } else if (cursorName == "cross" || cursorName == "precision" || cursorName == "precisionselect") {
            cursorId = IDC_CROSS;   // Crosshair cursor/Precision Select
        } else if (cursorName == "wait" || cursorName == "hourglass") {
            cursorId = IDC_WAIT;    // Wait/hourglass cursor
        } else if (cursorName == "no" || cursorName == "forbidden" || cursorName == "unavailable") {
            cursorId = IDC_NO;      // No/prohibited cursor
        } else if (cursorName == "help") {
            cursorId = IDC_HELP;    // Help cursor (arrow with question mark)
        } else if (cursorName == "appstarting") {
            cursorId = IDC_APPSTARTING;  // App starting cursor (arrow with hourglass)
        } else if (cursorName == "uparrow") {
            cursorId = IDC_UPARROW;  // Vertical arrow cursor
        }
        
        const HCURSOR systemCursor = LoadCursor(nullptr, cursorId);
        if (systemCursor) {
            m_cursor = systemCursor;
            SetCursor(systemCursor);
            ShowCursor(true);
        }
    });
}

void WIN32Window::setTitle(const std::string_view title)
{
    g_mainDispatcher.addEvent([&, title = std::string{ title }] {
        SetWindowTextW(m_window, stdext::latin1_to_utf16(title).data());
    });
}

void WIN32Window::setMinimumSize(const Size& minimumSize)
{
    g_mainDispatcher.addEvent([&, minimumSize] {
        m_minimumSize = minimumSize;
    });
}

void WIN32Window::setFullscreen(bool fullscreen)
{
    static WINDOWPLACEMENT wpPrev;

    if (m_fullscreen == fullscreen)
        return;

    m_fullscreen = fullscreen;
    wpPrev.length = sizeof(wpPrev);

    g_mainDispatcher.addEvent([this, fullscreen] {
        const DWORD dwStyle = GetWindowLong(m_window, GWL_STYLE);

        if (fullscreen) {
            const auto& size = getDisplaySize();
            GetWindowPlacement(m_window, &wpPrev);
            SetWindowLong(m_window, GWL_STYLE, (dwStyle & ~WS_OVERLAPPEDWINDOW) | WS_POPUP | WS_EX_TOPMOST);
            SetWindowPos(m_window, HWND_TOPMOST, 0, 0, size.width(), size.height(), SWP_FRAMECHANGED);
        } else {
            SetWindowLong(m_window, GWL_STYLE, (dwStyle & ~(WS_POPUP | WS_EX_TOPMOST)) | WS_OVERLAPPEDWINDOW);
            SetWindowPlacement(m_window, &wpPrev);
            SetWindowPos(m_window, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_FRAMECHANGED);
        }
    });
}

void WIN32Window::setVerticalSync(bool enable)
{
    m_vsync = enable;

    g_mainDispatcher.addEvent([this, enable] {
        if (SoftGL::on)
            return;
#ifdef OPENGL_ES
        eglSwapInterval(m_eglDisplay, enable);
#else
        if (!isExtensionSupported("WGL_EXT_swap_control"))
            return;

        const auto wglSwapInterval = static_cast<BOOL(__stdcall*)(int)>(getExtensionProcAddress("wglSwapIntervalEXT"));
        if (!wglSwapInterval)
            return;

        wglSwapInterval(enable);
#endif
    });
}

void WIN32Window::setIcon(const std::string& file)
{
    g_mainDispatcher.addEvent([&, file] {
        // the exe's own icon has a hand-drawn image for every size; scaling the
        // 256 px png down to the 16 px title bar icon turns it into a smudge
        const HINSTANCE module = GetModuleHandle(nullptr);
        const auto smallIcon = static_cast<HICON>(LoadImageW(module, L"IDI_ICON1", IMAGE_ICON,
            GetSystemMetrics(SM_CXSMICON), GetSystemMetrics(SM_CYSMICON), LR_DEFAULTCOLOR));
        const auto bigIcon = static_cast<HICON>(LoadImageW(module, L"IDI_ICON1", IMAGE_ICON,
            GetSystemMetrics(SM_CXICON), GetSystemMetrics(SM_CYICON), LR_DEFAULTCOLOR));
        if (smallIcon && bigIcon) {
            SendMessage(m_window, WM_SETICON, ICON_SMALL, (LPARAM)smallIcon);
            SendMessage(m_window, WM_SETICON, ICON_BIG, (LPARAM)bigIcon);
            return;
        }

        const auto& image = Image::load(file);

        if (!image) {
            g_logger.traceError("unable to load icon file {}", file);
            return;
        }

        if (image->getBpp() != 4) {
            g_logger.error("The app icon must have 4 channels");
            return;
        }

        const int n = image->getWidth() * image->getHeight();
        std::vector<uint32_t > iconData(n);
        for (int i = 0; i < n; ++i) {
            auto* const pixel = (uint8_t*)&iconData[i];
            pixel[2] = *(image->getPixelData() + (i * 4) + 0);
            pixel[1] = *(image->getPixelData() + (i * 4) + 1);
            pixel[0] = *(image->getPixelData() + (i * 4) + 2);
            pixel[3] = *(image->getPixelData() + (i * 4) + 3);
        }

        const HBITMAP hbmColor = CreateBitmap(image->getWidth(), image->getHeight(), 1, 32, &iconData[0]);
        const HDC screenDC = GetDC(nullptr);
        const HBITMAP hbmMask = CreateCompatibleBitmap(screenDC, image->getWidth(), image->getHeight());
        ReleaseDC(nullptr, screenDC);

        ICONINFO ii;
        ii.fIcon = TRUE;
        ii.hbmColor = hbmColor;
        ii.hbmMask = hbmMask;
        ii.xHotspot = 0;
        ii.yHotspot = 0;

        HICON icon = CreateIconIndirect(&ii);
        DeleteObject(hbmMask);
        DeleteObject(hbmColor);

        SendMessage(m_window, WM_SETICON, ICON_SMALL, (LPARAM)icon);
        SendMessage(m_window, WM_SETICON, ICON_BIG, (LPARAM)icon);
    });
}

void WIN32Window::setClipboardText(const std::string_view text)
{
    g_mainDispatcher.addEvent([&, text = std::string{ text }] {
        if (!OpenClipboard(m_window))
            return;

        const HGLOBAL hglb = GlobalAlloc(GMEM_MOVEABLE, (text.length() + 1) * sizeof(WCHAR));
        if (!hglb)
            return;

        const std::wstring wtext = stdext::latin1_to_utf16(text);

        auto* lpwstr = static_cast<LPWSTR>(GlobalLock(hglb));
        memcpy(lpwstr, &wtext[0], wtext.length() * sizeof(WCHAR));
        lpwstr[text.length()] = static_cast<WCHAR>(0);
        GlobalUnlock(hglb);

        EmptyClipboard();
        SetClipboardData(CF_UNICODETEXT, hglb);
        CloseClipboard();
    });
}

void WIN32Window::setTitleBarColor(const Color& color)
{
    g_mainDispatcher.addEvent([this, color] {
        if (!m_window) {
            g_logger.warning("Window not created yet, cannot set title bar color");
            return;
        }

        // Convert Color to COLORREF (BGR format)
        // Color uses RGBA format, Windows expects BGR
        const COLORREF dwmColor = RGB(
            static_cast<BYTE>(color.r() * 255),
            static_cast<BYTE>(color.g() * 255),
            static_cast<BYTE>(color.b() * 255)
        );

        // Set the caption (title bar) color using DWM
        HRESULT hr = DwmSetWindowAttribute(
            m_window,
            DWMWA_CAPTION_COLOR,
            &dwmColor,
            sizeof(dwmColor)
        );

        if (FAILED(hr)) {
            // DWM might not be available or the feature might not be supported
            // This is normal on older Windows versions
            g_logger.debug("Failed to set title bar color: HRESULT = 0x{:08X}", static_cast<uint32_t>(hr));
        } else {
            g_logger.debug("Successfully set title bar color to RGB({}, {}, {})",
                static_cast<int>(color.r() * 255),
                static_cast<int>(color.g() * 255),
                static_cast<int>(color.b() * 255)
            );
        }
    });
}

Size WIN32Window::getDisplaySize()
{
    return { GetSystemMetrics(SM_CXSCREEN), GetSystemMetrics(SM_CYSCREEN) };
}

std::string WIN32Window::getClipboardText()
{
    std::string text;

    if (!OpenClipboard(m_window))
        return text;

    const HGLOBAL hglb = GetClipboardData(CF_UNICODETEXT);
    if (hglb) {
        const auto* const lpwstr = static_cast<LPWSTR>(GlobalLock(hglb));
        if (lpwstr) {
            text = stdext::utf16_to_latin1(lpwstr);
            GlobalUnlock(hglb);
        }
    }
    CloseClipboard();
    return text;
}

std::string WIN32Window::getPlatformType()
{
#ifndef OPENGL_ES
    return "WIN32-WGL";
#else
    return "WIN32-EGL";
#endif
}

Rect WIN32Window::getClientRect() const
{
    if (m_window) {
        RECT clientRect = { 0,0,0,0 };
        GetClientRect(m_window, &clientRect);
        return Rect(Point(clientRect.left, clientRect.top), Point(clientRect.right, clientRect.bottom));
    }
    return Rect(m_position, m_size);
}

Rect WIN32Window::getWindowRect()
{
    if (m_window) {
        RECT windowRect = { 0,0,0,0 };
        GetWindowRect(m_window, &windowRect);
        return Rect(Point(windowRect.left, windowRect.top), Point(windowRect.right, windowRect.bottom));
    }
    return adjustWindowRect(getClientRect());
}

Rect WIN32Window::adjustWindowRect(const Rect& clientRect) const
{
    Rect rect;
    DWORD dwStyle;
    DWORD dwExStyle;
    RECT windowRect = { clientRect.left(), clientRect.top(), clientRect.right(), clientRect.bottom() };
    if (m_window) {
        dwStyle = GetWindowLong(m_window, GWL_STYLE);
        dwExStyle = GetWindowLong(m_window, GWL_EXSTYLE);
    } else {
        dwStyle = WS_OVERLAPPEDWINDOW;
        dwExStyle = WS_EX_APPWINDOW | WS_EX_WINDOWEDGE;
    }
    if (AdjustWindowRectEx(&windowRect, dwStyle, FALSE, dwExStyle) != 0) {
        rect = Rect(Point(windowRect.left, windowRect.top), Point(windowRect.right, windowRect.bottom));
    } else {
        g_logger.traceError("AdjustWindowRectEx failed");
        rect = Rect(0, 0, m_minimumSize);
    }
    return rect;
}

#endif
