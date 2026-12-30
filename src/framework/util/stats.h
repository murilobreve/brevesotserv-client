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
 // tfs stats system made by BBarwik

#pragma once

#include <atomic>
#include <chrono>
#include <cstdint>
#include <list>
#include <mutex>
#include <set>
#include <string>
#include <unordered_map>

// NOT THREAD SAFE

enum StatsTypes
{
    STATS_FIRST = 0,
    STATS_GENERAL = STATS_FIRST,
    STATS_MAIN,
    STATS_RENDER,
    STATS_DISPATCHER,
    STATS_LUA,
    STATS_LUACALLBACK,
    STATS_PACKETS,
    STATS_LAST = STATS_PACKETS
};

struct Stat
{
    Stat(uint64_t _executionTime, const std::string& _description, const std::string& _extraDescription) :
        executionTime(_executionTime), description(_description), extraDescription(_extraDescription) {}
    uint64_t executionTime = 0;
    std::string description;
    std::string extraDescription;
};

struct StatsData
{
    StatsData(uint32_t _calls, uint64_t _executionTime, const std::string& _extraInfo) :
        calls(_calls), executionTime(_executionTime), extraInfo(_extraInfo) {}
    uint32_t calls = 0;
    uint64_t executionTime = 0;
    std::string extraInfo;
};

using StatsMap = std::unordered_map<std::string, StatsData>;
using StatsList = std::list<Stat*>;

class UIWidget;

class Stats
{
public:
    void add(int type, Stat* stats);

    std::string get(int type, int limit, bool pretty);
    void clear(int type);

    void clearAll();

    std::string getSlow(int type, int limit, unsigned int minTime, bool pretty);
    void clearSlow(int type);

    int types() { return STATS_LAST + 1; }

    int64_t getSleepTime() {
        return m_sleepTime;
    }
    void resetSleepTime() {
        m_sleepTime = 0;
    }

    int64_t m_sleepTime = 0;

    void addWidget(UIWidget* widget);
    void removeWidget(UIWidget* widget);
    std::string getWidgetsInfo(int limit, bool pretty);
    /// how many of each there are right now, for the memory line of the log
    std::string getAlive() const;
    int getAliveWidgets() const { return createdWidgets - destroyedWidgets; }
    /// the files that made most of the widgets there are now: "file:line count"
    std::string getWidgetSources(size_t limit) const;

    inline void addTexture() { createdTextures += 1; }
    inline void removeTexture() { destroyedTextures += 1; }

    inline void addThing() { createdThings += 1; }
    inline void removeThing() { destroyedThings += 1; }

    inline void addCreature() { createdCreatures += 1; }
    inline void removeCreature() { destroyedCreatures += 1; }

    inline void pause() { paused = true; }
    inline void resume() { paused = false; }

private:
    struct
    {
        StatsMap data;
        StatsList slow;
        int64_t start = 0;
    } stats[STATS_LAST + 1];

    std::set<UIWidget*> widgets;
    // (made and freed on several threads)
    std::atomic_int createdWidgets { 0 };
    std::atomic_int destroyedWidgets { 0 };
    std::atomic_int createdTextures { 0 };
    std::atomic_int destroyedTextures { 0 };
    std::atomic_int createdThings { 0 };
    std::atomic_int destroyedThings { 0 };
    std::atomic_int createdCreatures { 0 };
    std::atomic_int destroyedCreatures { 0 };
    std::atomic_bool paused { false };
    std::mutex m_mutex;
};

extern Stats g_stats;

class AutoStat
{
public:
    AutoStat(int type, const std::string& description, const std::string& extraDescription = "") :
        m_type(type), m_stat(new Stat(0, description, extraDescription)), m_timePoint(std::chrono::high_resolution_clock::now()) {}

    ~AutoStat() {
        m_stat->executionTime = std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::high_resolution_clock::now() - m_timePoint).count();
        m_stat->executionTime -= m_minusTime;
        g_stats.add(m_type, m_stat);
    }

    AutoStat(const AutoStat&) = delete;
    AutoStat& operator=(const AutoStat&) = delete;

private:
    int m_type;
    Stat* m_stat;

protected:
    uint64_t m_minusTime = 0;
    std::chrono::high_resolution_clock::time_point m_timePoint;
};
