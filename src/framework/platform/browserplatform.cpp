/*
 * Copyright (c) 2010-2016 OTClient <https://github.com/edubart/otclient>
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

#include "platform.h"
#include <cstdio>
#include <cstring>
#include <exception>
#include <fstream>
#include <typeinfo>
#include <unistd.h>
#include <client/spriteappearances.h>
#include <framework/stdext/stdext.h>
#include <framework/core/eventdispatcher.h>
#include <framework/platform/browserpackage.h>
#include <emscripten/heap.h>
#include <errno.h>

#include <sys/stat.h>

// PHYSFS asks for this as it closes a file it wrote, and what emscripten does
// then is to compare and store the whole of /user in the browser's disk, with the
// game waiting for it: file by file, 20 of them on entering the game. A disk that
// is full, or a browser that refuses, answered "i/o error" to each, and the
// setting just written was thrown away. The files stay in memory for the visit
// anyway, and the page stores them by itself a moment after they are closed
// (autoPersist in browser/shell.html) and once more before a reload (mainLoop).
extern "C" int fsync(int /*fd*/) { return 0; }

// All of the game's memory is taken: the browser gave it once and for all
// (askForMemory in browser/shell.html). What can be read again is given back, the
// decoded sprite sheets first, and whoever asked tries again: a slow moment for
// the player, where the game used to stop for good ("Aborted(OOM)"). Every
// allocation comes through here, also the libraries' and the page's own.
template<class F>
static void* allocate(const F& tryIt)
{
    void* memory = tryIt();
    // (tried again also when nothing was given back: another thread may have just
    // done it, or be about to be done with what it is using)
    for (int i = 0; !memory && i < 100; ++i) {
        if (!g_spriteAppearances.releaseAll() && !g_browserPackage.releaseAll()) {
            // not a sleep: a thread that sleeps also does what the others left
            // for it to do, and this one may hold any lock of the game
            const double until = emscripten_get_now() + 10;
            while (emscripten_get_now() < until);
        }
        memory = tryIt();
    }

    if (!memory) {
        // clang-format off
        EM_ASM({ abort("OOM"); });
        // clang-format on
    }
    return memory;
}

extern "C" {
    void* malloc(const size_t size) { return allocate([=] { return emscripten_builtin_malloc(size); }); }
    void* calloc(const size_t count, const size_t size) { return allocate([=] { return emscripten_builtin_calloc(count, size); }); }
    void* memalign(const size_t alignment, const size_t size) { return allocate([=] { return emscripten_builtin_memalign(alignment, size); }); }
    void* realloc(void* old, const size_t size)
    {
        if (size == 0) // (nothing is its answer then)
            return emscripten_builtin_realloc(old, size);
        return allocate([=] { return emscripten_builtin_realloc(old, size); });
    }
}

void Platform::init(std::vector<std::string>& args)
{
    processArgs(args);
    setDevice({ Browser, OsUnknown });

    // An exception that nobody caught ends the game without a word here (the
    // reports said "abort: unknown reason"): the log tells which one it was.
    std::set_terminate([] {
        std::string what = "no exception";
        if (const auto& current = std::current_exception()) {
            try {
                std::rethrow_exception(current);
            } catch (const std::exception& e) {
                what = std::string(typeid(e).name()) + ": " + e.what();
            } catch (...) {
                what = "unknown exception";
            }
        }
        fprintf(stderr, "terminated by %s\n", what.c_str());
        std::abort();
    });
}

void Platform::processArgs(std::vector<std::string>& /*args*/)
{
    //nothing todo, linux args are already utf8 encoded
}

bool Platform::spawnProcess(std::string process, const std::vector<std::string>& args)
{
    return false;
}

int Platform::getProcessId()
{
    return getpid();
}

bool Platform::isProcessRunning(const std::string_view /*name*/)
{
    return false;
}

bool Platform::killProcess(const std::string_view /*name*/)
{
    return false;
}

std::string Platform::getTempPath()
{
    return std::filesystem::temp_directory_path();
}

std::string Platform::getCurrentDir()
{
    return std::filesystem::current_path();
}

bool Platform::copyFile(std::string from, std::string to)
{
    return std::filesystem::copy_file(from, to);
}

bool Platform::fileExists(std::string file)
{
    return std::filesystem::exists(file);
}

bool Platform::removeFile(std::string file)
{
    return std::filesystem::remove(file);
}

ticks_t Platform::getFileModificationTime(std::string file)
{
    return 0;
}

bool Platform::openUrl(std::string url, bool now)
{
    // the site's pages (create an account, donations) in a new tab
    MAIN_THREAD_EM_ASM({ window.open(UTF8ToString($0), '_blank', 'noopener'); }, url.c_str());
    return true;
}

bool Platform::openDir(std::string path, bool now)
{
    return true;
}

std::string Platform::getCPUName()
{
    return std::string();
}

double Platform::getTotalSystemMemory()
{
    return 0;
}

double Platform::getMemoryUsage()
{
    return 0;
}

std::string Platform::getOSName()
{
    return "browser";
}

std::string Platform::traceback(const std::string_view where, int level, int maxDepth)
{
    return "";
}


#endif
