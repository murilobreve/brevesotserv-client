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

#include "win32videoloss.h"

#include <framework/core/eventdispatcher.h>
#include <framework/core/graphicalapplication.h>
#include <framework/core/resourcemanager.h>
#include <framework/platform/platform.h>

#include <windows.h>
#ifdef MYTHOS_TEST_VIDEO_LOSS
#include <EGL/egl.h>
#include <framework/graphics/glutil.h>
#endif

#include <atomic>
#include <cstdio>
#include <ctime>
#include <thread>

namespace VideoLoss { namespace
{
    // "<how many>:<when the last one was>", inherited by the game opened here.
    // crashreport.lua reads it too, to tell the player what happened
    constexpr auto COUNT_VARIABLE = L"MYTHOS_VIDEO_LOST";
    constexpr int MAX_RESTARTS = 3;
    constexpr long long RESTARTS_WINDOW = 10 * 60;

    // the usual way out takes about a second
    constexpr DWORD CLOSING_TIME = 8000;

    std::atomic_bool lost{ false };
    std::atomic_bool finished{ false };
    std::atomic_bool givingUp{ false };
    std::string binary;
    std::vector<std::string> arguments;

    int countThisOne()
    {
        const long long now = std::time(nullptr);
        int count = 0;
        long long last = 0;
        wchar_t text[64]{};
        const DWORD length = GetEnvironmentVariableW(COUNT_VARIABLE, text, 64);
        if (length == 0 || length >= 64 || swscanf_s(text, L"%d:%lld", &count, &last) != 2 || now - last > RESTARTS_WINDOW)
            count = 0;
        ++count;
        SetEnvironmentVariableW(COUNT_VARIABLE, (std::to_wstring(count) + L":" + std::to_wstring(now)).c_str());
        return count;
    }
} }

bool VideoLoss::isLost() { return lost; }

void VideoLoss::happened(const std::string_view where)
{
    if (lost.exchange(true))
        return;

    const int count = countThisOne();
    givingUp = count > MAX_RESTARTS;
    binary = g_resources.getBinaryPath();
    arguments = g_app.getStartupArgs();

    // crashreport.lua looks for these words in the log of the last session
    g_logger.error("[video card lost] {}, number {}: {}", where, count, givingUp ? "closing" : "opening again");

    // something may never end without the card: the next game opens anyway
    std::thread([] {
        Sleep(CLOSING_TIME);
        const bool closing = finished;
        VideoLoss::finish();
        if (closing) {
            if (givingUp)
                return; // the player is reading the message
            Sleep(CLOSING_TIME);
        }
        TerminateProcess(GetCurrentProcess(), 0);
    }).detach();

    // in the thread of the scripts, as the close button does
    g_dispatcher.addEvent([] { g_app.exit(); });
}

void VideoLoss::finish()
{
    if (finished.exchange(true))
        return;

    if (!givingUp) {
        g_platform.spawnProcess(binary, arguments);
        return;
    }

    MessageBoxW(nullptr,
                L"A placa de v\u00eddeo parou de responder v\u00e1rias vezes seguidas, e o jogo fechou.\n"
                L"Atualize o driver da placa de v\u00eddeo (NVIDIA, AMD ou Intel) e reinicie o computador. "
                L"Enquanto isso, d\u00e1 para jogar pelo navegador:\n"
                L"https://mythosot.com.br/play/\n\n"
                L"The video card stopped answering several times in a row, and the game closed.\n"
                L"Update the video card driver (NVIDIA, AMD or Intel) and restart the computer. "
                L"Meanwhile you can play in the browser:\n"
                L"https://mythosot.com.br/play/",
                L"Mythos", MB_OK | MB_ICONWARNING | MB_SETFOREGROUND);
}

#ifdef MYTHOS_TEST_VIDEO_LOSS
// MYTHOS_TEST_VIDEO_LOSS=<way>:<seconds>. The context is really lost each time
// (every GL call does nothing and answers 0 from there on). swap: the frame is
// said to fail, as with a card Windows took; draw: the game finds it by itself;
// hang: the scripts never answer again; crash: the thread that draws crashes.
bool VideoLoss::testTakesItAway()
{
    static const ULONGLONG since = GetTickCount64();
    static char way[16] = "";
    static int seconds = [] {
        char text[64]{};
        int value = 0;
        if (GetEnvironmentVariableA("MYTHOS_TEST_VIDEO_LOSS", text, 64) > 0)
            sscanf_s(text, "%15[a-z]:%d", way, static_cast<unsigned>(sizeof(way)), &value);
        return value;
    }();
    static bool taken = false;
    if (seconds <= 0 || GetTickCount64() - since < seconds * 1000ull)
        return false;

    const std::string_view how = way;
    if (!taken) {
        taken = true;
        using RequestExtension = void(__stdcall*)(const char*);
        using LoseContext = void(__stdcall*)(unsigned int, unsigned int);
        if (const auto request = reinterpret_cast<RequestExtension>(eglGetProcAddress("glRequestExtensionANGLE")))
            request("GL_CHROMIUM_lose_context");
        const auto lose = reinterpret_cast<LoseContext>(eglGetProcAddress("glLoseContextCHROMIUM"));
        if (lose)
            lose(0x8253, 0x8254); // guilty, innocent
        g_logger.info("[test] way {}, context taken away: {}, a new program is {}", how, lose != nullptr, glCreateProgram());
        if (how == "hang")
            g_dispatcher.addEvent([] { Sleep(INFINITE); });
        if (how == "crash") {
            happened("test");
            volatile int zero = 0;
            volatile int crash = 1 / zero;
            (void)crash;
        }
    }
    return how != "draw";
}
#endif

#endif
