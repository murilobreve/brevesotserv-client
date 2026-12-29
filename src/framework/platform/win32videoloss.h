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

#ifdef WIN32

#include <string_view>

/// Windows can take the video card away from the game (Mythos): its driver
/// stopped and was started again, was updated, or the computer woke up. In the
/// browser everything is made again on the next card (graphics/contextloss.h);
/// here the game saves, closes and opens again by itself. It used to stand
/// still on its last picture, then show a raw message and crash.
namespace VideoLoss
{
    bool isLost();

    /// In the thread that draws, when Windows says the card is gone.
    void happened(std::string_view where);

    /// The end of a game that lost the card: opens the next one, or says why
    /// it does not (three times in ten minutes). Once, for whoever comes first:
    /// the usual way out, the watchdog or the crash handler.
    void finish();

#ifdef MYTHOS_TEST_VIDEO_LOSS
    /// Only in the test build: takes the card away on purpose.
    bool testTakesItAway();
#endif
}

#endif
