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

#ifdef __EMSCRIPTEN__

#include "latepicture.h"

#include "animatedtexture.h"
#include "apngloader.h"
#include "drawpoolmanager.h"
#include "image.h"
#include "texture.h"

#include <framework/core/asyncdispatcher.h>
#include <framework/core/logger.h>
#include <framework/platform/browserpackage.h>
#include <framework/stdext/time.h>

// up to this many pixels a picture is decoded by who draws it (less than half
// a millisecond); a larger one in the worker threads
static constexpr uint32_t DRAWN_AT_ONCE = 128 * 128;

// how many the worker threads have at a time for the game world: they also
// draw the frame, which waits behind these
static constexpr int DECODED_TOGETHER = 3;

std::atomic<uint32_t> LatePicture::s_missed{ 0 };
std::atomic<int> LatePicture::s_decoding{ 0 };

TexturePtr LatePicture::open(const std::string& file)
{
    const auto& path = g_browserPackage.locate(file);
    const auto* info = g_browserPackage.picture(path);
    if (!info)
        return nullptr;

    const auto late = std::make_shared<LatePicture>();
    const Size size(info->width, info->height);
    late->m_path = path;
    late->m_animated = !info->delays.empty();
    late->m_pixels = size.area() * std::max<size_t>(info->delays.size(), 1);

    const auto makeTexture = [&] {
        const auto& texture = std::make_shared<Texture>();
        texture->setLate(late, size);
        late->m_textures.emplace_back(texture);
        return texture;
    };

    if (!late->m_animated)
        return makeTexture();

    std::vector<TexturePtr> frames;
    for (size_t i = 0; i < info->delays.size(); ++i)
        frames.emplace_back(makeTexture());

    const auto& texture = std::make_shared<AnimatedTexture>(size, std::move(frames), std::vector(info->delays), info->plays);
    texture->setLate(late, size);
    late->m_textures.emplace_back(texture);
    return texture;
}

bool LatePicture::load(const bool spread)
{
    if (spread && s_decoding.load(std::memory_order_relaxed) >= DECODED_TOGETHER)
        return false;

    auto waiting = State::Waiting;
    if (!m_state.compare_exchange_strong(waiting, State::Loading, std::memory_order_acq_rel)) {
        if (waiting == State::Loading)
            s_missed.fetch_add(1, std::memory_order_relaxed);
        return waiting == State::Done;
    }

    std::string bytes;
    switch (g_browserPackage.tryRead(m_path, bytes)) {
        case BrowserPackage::Read::Coming:
            m_state.store(State::Waiting, std::memory_order_release);
            s_missed.fetch_add(1, std::memory_order_relaxed);
            return false;

        case BrowserPackage::Read::Missing:
            return fail("no longer on the site");

        case BrowserPackage::Read::Ok:
            break;
    }

    if (m_pixels <= DRAWN_AT_ONCE && !spread)
        return decode(bytes);

    s_missed.fetch_add(1, std::memory_order_relaxed);
    s_decoding.fetch_add(1, std::memory_order_relaxed);
    g_asyncDispatcher->detach_task([self = shared_from_this(), bytes = std::move(bytes)] {
        if (self->decode(bytes))
            g_drawPool.repaint(DrawPoolType::FOREGROUND);
        s_decoding.fetch_sub(1, std::memory_order_relaxed);
    });
    return false;
}

void LatePicture::loadNow()
{
    auto waiting = State::Waiting;
    if (m_state.compare_exchange_strong(waiting, State::Loading, std::memory_order_acq_rel)) {
        std::string bytes;
        if (g_browserPackage.read(m_path, bytes))
            decode(bytes);
        else
            fail("no longer on the site");
        return;
    }

    // another thread is at it
    for (int i = 0; i < 5000 && m_state.load(std::memory_order_acquire) == State::Loading; ++i)
        stdext::millisleep(1);
}

bool LatePicture::again()
{
    auto done = State::Done;
    return m_state.compare_exchange_strong(done, State::Waiting, std::memory_order_acq_rel) || done == State::Waiting;
}

bool LatePicture::fail(const char* why)
{
    g_logger.error("Unable to load texture '{}': {}", m_path, why);
    m_state.store(State::Failed, std::memory_order_release);
    return false;
}

bool LatePicture::decode(const std::string& bytes)
{
    std::vector<ImagePtr> images;
    if (m_animated) {
        std::stringstream file(bytes);
        apng_data apng;
        if (load_apng(file, &apng) == 0) {
            const Size size(apng.width, apng.height);
            const auto frameSize = static_cast<size_t>(size.area()) * apng.bpp;
            for (uint32_t i = apng.first_frame; i < apng.last_frame; ++i)
                images.emplace_back(std::make_shared<Image>(size, apng.bpp, apng.pdata + i * frameSize));
            free_apng(&apng);
        }
    } else if (const auto& texture = m_textures[0].lock()) {
        const auto& image = std::make_shared<Image>(texture->getSize(), 4);
        if (load_png_into(bytes, image->getPixelData(), image->getWidth(), image->getHeight()))
            images.emplace_back(image);
    } else {
        return false; // nobody has it any more
    }

    if (images.empty())
        return fail("not a picture this client can read");

    for (size_t i = 0; i < m_textures.size(); ++i) {
        const auto& texture = m_textures[i].lock();
        if (!texture)
            continue;
        // (the last one of an animated picture is the whole of it)
        if (i < images.size() && !texture->isAnimatedTexture())
            texture->updateImage(images[i]);
        texture->setHere();
    }
    m_state.store(State::Done, std::memory_order_release);
    return true;
}

#endif
