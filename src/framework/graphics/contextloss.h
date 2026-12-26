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

#pragma once

#ifdef __EMSCRIPTEN__

#include <framework/stdext/storage.h>
#include <framework/util/spinlock.h>

/// The browser can take the graphics card away from the game (Mythos): the
/// video driver was restarted, its memory ran out, the computer woke up, a
/// phone wanted room. A moment later it gives another one with nothing on it:
/// no picture, no shader, no surface. The game goes on meanwhile (the network
/// and the scripts are in other threads), and everything is made again there
/// from what it came from: a picture from its file, a thing from its sprites.
/// Where no card comes, the page says so and opens the game again.
class ContextLoss
{
public:
    /// In the thread that draws, once it has its context.
    static void init();

    /// In the thread that draws, before each frame: false while there is
    /// nothing to draw on.
    static bool poll();

    /// In the thread that prepares the drawing, between two frames: waits here
    /// while everything is made again.
    static void waitHere();

    /// The page went to the background, or came back. A phone closes first what
    /// takes the most there, so after a while the game gives its pictures back,
    /// and coming back is as if the browser had taken them.
    static void setHidden(bool hidden);

    /// Asks the browser. What is created on a lost context does not exist, and
    /// linking a shader program that does not exist stopped the whole game.
    static bool isLost();

private:
    static void begin();
    static void makeAllAgain();
    static void giveUp();
};

/// Everything of a kind that exists, for who has to make it again.
template<class T>
class AliveList
{
public:
    void add(T* object) {
        SpinLock::Guard lock(m_lock);
        m_objects.insert(object);
    }

    void remove(T* object) {
        SpinLock::Guard lock(m_lock);
        m_objects.erase(object);
    }

    /// (action cannot create or destroy one of them)
    template<class F>
    void forEach(const F& action) {
        SpinLock::Guard lock(m_lock);
        for (auto* object : m_objects)
            action(object);
    }

private:
    SpinLock m_lock;
    stdext::set<T*> m_objects;
};

#endif
