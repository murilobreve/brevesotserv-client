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
#include <framework/stdext/stdext.h>
#include <framework/core/eventdispatcher.h>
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
