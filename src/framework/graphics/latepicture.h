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

#include "declarations.h"

#include <atomic>
#include <memory>
#include <string>
#include <vector>

/// A picture of the browser game that nothing has drawn yet (Mythos).
///
/// The client's modules name some 900 pictures while they load, and the login
/// screen draws about 60 of them. In the browser TextureManager::getTexture
/// hands out a texture that only knows its size (it is in the package's table)
/// and the picture is read and decoded when something first draws it: a small
/// one right there, a larger one in the worker threads while the game goes on
/// drawing without it.
class LatePicture : public std::enable_shared_from_this<LatePicture>
{
public:
    /// The texture of a picture of the package, animated or not. nullptr when
    /// it is not one: the caller reads the file as always.
    static TexturePtr open(const std::string& file);

    /// Called on any thread by who is about to draw one of its textures: true
    /// when the pixels are here. Never waits. With spread (the game world,
    /// drawn again every frame) a few are decoded at a time, so a spell with
    /// many pictures costs no frame.
    bool load(bool spread);

    /// Waits for the pixels, for who needs them at once (fonts, shaders).
    void loadNow();

    /// The graphics card that had it is gone (contextloss.h): true when it is
    /// read again once something draws it.
    bool again();

    /// How many times something was drawn without its picture, so far.
    static uint32_t getMissed() { return s_missed.load(std::memory_order_relaxed); }

private:
    // Failed: not on the site any more, or not a picture. Nothing is drawn for it
    enum class State : uint8_t { Waiting, Loading, Done, Failed };

    bool decode(const std::string& bytes);
    bool fail(const char* why);

    std::string m_path;
    uint32_t m_pixels{ 0 };
    bool m_animated{ false };
    std::atomic<State> m_state{ State::Waiting };
    // one, or one for each frame
    std::vector<std::weak_ptr<Texture>> m_textures;

    static std::atomic<uint32_t> s_missed;
    static std::atomic<int> s_decoding;
};

#endif
