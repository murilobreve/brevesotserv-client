/*
 * Copyright (c) 2022 Nekiro <https://github.com/nekiro>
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

#include "spriteappearances.h"

#include <nlohmann/json_fwd.hpp>
#include "lzma.h"
#include "gameconfig.h"
#include "framework/core/filestream.h"
#include "framework/core/resourcemanager.h"
#include "framework/graphics/image.h"
#include "framework/core/eventdispatcher.h"

#ifdef __EMSCRIPTEN__
#include <emscripten/heap.h>
#include <malloc.h>
#include "map.h"
#include "framework/core/garbagecollection.h"
#include "framework/graphics/drawpoolmanager.h"
#include "framework/luaengine/luainterface.h"
#include "framework/platform/browserpackage.h"
#include "framework/util/stats.h"

// the memory line goes to the log at least once every this many checks (10 s each)
#ifndef MEMORY_LOG_EVERY
#define MEMORY_LOG_EVERY 6
#endif
#endif

 // warnings related to protobuf
    // https://android.googlesource.com/platform/external/protobuf/+/brillo-m9-dev/vsprojects/readme.txt

// how many decoded sheets stay in memory (576 KB each; the client has about
// 4,900, 2.7 GB if all were decoded). The least recently used ones are freed
// and decoded again when they come back on screen.
#ifndef MAX_LOADED_SHEETS
#ifdef __EMSCRIPTEN__
// the browser has a fixed heap: walking through enough places ran it out and
// the game stopped. 400 sheets are about 230 MB, far more than a screen needs.
#define MAX_LOADED_SHEETS 400
#else
// the desktop kept every sheet: the Wiki, the Market and a few hunts left
// 1 to 2 GB of them, never freed, on PCs with 4 GB. 800 are about 450 MB.
#define MAX_LOADED_SHEETS 800
#endif
#endif

// a sheet whose file is missing or broken is read again once after
// SHEET_FIRST_RETRY_MS (an antivirus may hold the file for a moment), its
// sprites waiting as if loading; then only every SHEET_RETRY_MS, drawn blank
// meanwhile, so a frame that draws its sprites does not go to the disk each time
#ifndef SHEET_FIRST_RETRY_MS
#define SHEET_FIRST_RETRY_MS 2000
#endif
#ifndef SHEET_RETRY_MS
#define SHEET_RETRY_MS 60000
#endif

using json = nlohmann::json;

SpriteAppearances g_spriteAppearances;

void SpriteAppearances::init()
{
    // in tibia 12.81 there is currently 3482 sheets
    m_sheets.reserve(4000);

#ifdef __EMSCRIPTEN__
    // the page asks for less memory where the browser gives less (browser/
    // shell.html): the sheets take the same share of it, below this size
    static constexpr size_t WHOLE_HEAP_MB = 1500;
    setMaxLoadedSheets(MAX_LOADED_SHEETS * std::min<size_t>(emscripten_get_heap_size() >> 20, WHOLE_HEAP_MB) / WHOLE_HEAP_MB);
#else
    setMaxLoadedSheets(MAX_LOADED_SHEETS);
#endif

#ifdef __EMSCRIPTEN__
    // once a minute, in the log (and so in crash reports): how much memory
    // is in use. Past 80% the cache gives half of its sheets back.
    g_dispatcher.cycleEvent([this] {
        g_browserPackage.freeUnused();
        const auto info = mallinfo();
        const size_t heap = emscripten_get_heap_size();
        const size_t used = info.uordblks;
        if (used > heap / 10 * 8) {
            releaseSheets(m_maxLoadedSheets / 2);
            // and the pictures nobody used in the last minute (25 otherwise)
            GarbageCollection::texture(60 * 1000);
        }
        // nearly full for half a minute: the player hears it, and again every
        // five minutes, while there is time to stop somewhere safe
        // (crashreport.lua). At the end of it the game stops (2026-12-29,
        // after eight hours open)
        static int fullChecks = 0;
        fullChecks = used > heap / 100 * 92 ? fullChecks + 1 : 0;
        if (fullChecks == 2)
            g_lua.collectGarbage();
        else if (fullChecks % 30 == 3)
            g_lua.callGlobalField("g_app", "onMemoryFull");
        // once a minute, or at once when it jumped by 64 MB since the last line
        static int checks = 0;
        static size_t lastLogged = 0;
        if (++checks % MEMORY_LOG_EVERY != 0 && used < lastLogged + (64 << 20))
            return;
        lastLogged = used;
        // what else lives in that memory: tiles, creatures, the atlases and
        // the scripts, so a report shows which one grew (and how far it all
        // got between two lines)
        g_logger.info("[memory] {} MB of {} MB in use, {} at most, {} sprite sheets decoded, {} tiles, {} creatures | {}",
                      used >> 20, heap >> 20, static_cast<size_t>(info.usmblks) >> 20, m_loadedSheets.load(), g_map.getTiles().size(), g_map.getCreatures().size(), g_drawPool.getAtlasStats());
        g_logger.info("[memory] {}, {} MB of pictures, {} MB of the package", g_stats.getAlive(), ImageBytes::total() >> 20, g_browserPackage.heldBytes() >> 20);
        // (about 10000 in game: far more means a window that never stops
        // making them, and this line says which)
        if (g_stats.getAliveWidgets() > 40000)
            g_logger.info("[memory] widgets made by {}", g_stats.getWidgetSources(8));
        g_lua.runBuffer("g_logger.info(string.format('[memory] scripts %.0f MB', collectgarbage('count') / 1024))", "memory");
    }, 10000);
#endif
}

std::shared_ptr<uint8_t[]> SpriteAppearances::getSheetData(const SpriteSheetPtr& sheet) const
{
    std::scoped_lock lock(m_sheetDataMutex);
    return sheet->data;
}

void SpriteAppearances::releaseSheets(const size_t keep) const
{
    std::scoped_lock lock(m_sheetDataMutex);
    if (m_loadedSheets <= keep)
        return;

    std::vector<SpriteSheet*> loaded;
    loaded.reserve(m_loadedSheets);
    for (const auto& sheet : m_sheets) {
        if (sheet->data)
            loaded.emplace_back(sheet.get());
    }
    if (loaded.size() <= keep)
        return;

    // the oldest first; a sprite being copied right now keeps its own
    // reference to the pixels (getSheetData), so freeing here is safe
    std::ranges::sort(loaded, {}, [](const SpriteSheet* sheet) { return sheet->lastUse.load(); });
    for (size_t i = 0, n = loaded.size() - keep; i < n; ++i) {
        loaded[i]->data.reset();
        loaded[i]->m_loadingState.store(SpriteLoadState::NONE, std::memory_order_release);
    }
    m_loadedSheets = keep;
}

void SpriteAppearances::terminate()
{
    unload();
}

Size SpriteSheet::getSpriteSize() const
{    
    // this array includes all possible combinations within 384x384 sheet
    // if you intend to change that, you will also have to modify the assets editor
    // CHANGING THIS MAY BREAK READING EXISTING SPRITESHEETS

    // tile sizes in spritesheets, see SpriteLayout for array key definitions
    static const std::array<Size, 36> sizes = {
        Size(32,32),  // 0
        Size(32,64),  // 1
        Size(64,32),  // 2
        Size(64,64),  // 3
        Size(32,96),  // 4
        Size(32,128), // 5
        Size(32,192), // 6
        Size(32,384), // 7
        Size(64,96),  // 8
        Size(64,128), // 9
        Size(64,192), // 10
        Size(64,384), // 11
        Size(96,32),  // 12
        Size(96,64),  // 13
        Size(96,96),  // 14
        Size(96,128), // 15
        Size(96,192), // 16
        Size(96,384), // 17
        Size(128,32),  // 18
        Size(128,64),  // 19
        Size(128,96),  // 20
        Size(128,128), // 21
        Size(128,192), // 22
        Size(128,384), // 23
        Size(192,32),  // 24
        Size(192,64),  // 25
        Size(192,96),  // 26
        Size(192,128), // 27
        Size(192,192), // 28
        Size(192,384), // 29
        Size(384,32),  // 30
        Size(384,64),  // 31
        Size(384,96),  // 32
        Size(384,128), // 33
        Size(384,192), // 34
        Size(384,384)  // 35
    };

    const size_t idx = static_cast<size_t>(spriteLayout);
    if (idx < sizes.size())
        return sizes[idx];

    return sizes[0];
}

int SpriteSheet::getSpritesPerSheet() const
{
    const Size& size = getSpriteSize();
    const int spritesPerColumn = SpriteSheet::SIZE / size.height();

    return getColumns() * spritesPerColumn;
}

#ifdef __EMSCRIPTEN__
std::string SpriteAppearances::getSheetPath(const SpriteSheetPtr& sheet) const
{
    return sheet->file.starts_with('/') ? sheet->file : fmt::format("{}{}", getPath(), sheet->file);
}

bool SpriteAppearances::isSheetHere(const int spriteId)
{
    const auto& sheet = getSheetBySpriteId(spriteId, false);
    return !sheet || sheet->m_loadingState != SpriteLoadState::NONE || g_browserPackage.isHere(getSheetPath(sheet));
}
#endif

bool SpriteAppearances::loadSpriteSheet(const SpriteSheetPtr& sheet) const
{
    const auto state = sheet->m_loadingState.load(std::memory_order_acquire);
    if (state == SpriteLoadState::LOADING)
        return false;

    if (state == SpriteLoadState::FAILED && stdext::millis() < sheet->retryAt.load())
        return false;

    if (getSheetData(sheet))
        return true;

    const auto previous = sheet->m_loadingState.exchange(SpriteLoadState::LOADING, std::memory_order_acq_rel);
    if (previous == SpriteLoadState::LOADING)
        return false;

    // a missing or broken file used to leave the sheet LOADING for good: its
    // sprites stayed invisible with no line in the log. Now it is logged
    // once, read again after SHEET_FIRST_RETRY_MS and then every SHEET_RETRY_MS.
    const auto fail = [&](const std::string& reason) {
        const bool first = previous != SpriteLoadState::FAILED;
        sheet->failedAgain = !first;
        sheet->retryAt = stdext::millis() + (first ? SHEET_FIRST_RETRY_MS : SHEET_RETRY_MS);
        sheet->m_loadingState.store(SpriteLoadState::FAILED, std::memory_order_release);
        if (first)
            g_logger.error("Failed to load single sprite sheet '{}': {}", sheet->file, reason);
        return false;
    };

    try {
#ifdef __EMSCRIPTEN__
        // (browser) straight from the package. One the page is still bringing
        // is asked for again on the next frame
        const auto& path = getSheetPath(sheet);
        std::string contents;
        const auto read = g_browserPackage.tryRead(path, contents);
        if (read == BrowserPackage::Read::Coming) {
            sheet->m_loadingState.store(SpriteLoadState::NONE, std::memory_order_release);
            return false;
        }
        if (read != BrowserPackage::Read::Ok && !g_resources.fileExists(path))
            return fail(fmt::format("file not found ({})", path));

        const auto& fin = read == BrowserPackage::Read::Ok ? std::make_shared<FileStream>(path, contents) : g_resources.openFile(path);
#else
        // custom sheets (ThingTypeManager::loadCustomAppearances) carry a full path
        const auto& path = sheet->file.starts_with('/') ? sheet->file : fmt::format("{}{}", g_spriteAppearances.getPath(), sheet->file);
        if (!g_resources.fileExists(path))
            return fail(fmt::format("file not found ({})", path));

        const auto& fin = g_resources.openFile(path);
#endif
        fin->cache(true);

        thread_local static std::array<uint8_t, LZMA_UNCOMPRESSED_SIZE> decompressBuffer;

        /*
           CIP's header, always 32 (0x20) bytes.
           Header format:
           [0x00, X):          A variable number of NULL (0x00) bytes. The amount of pad-bytes can vary depending on how many
                               bytes the "7-bit integer encoded LZMA file size" take.
           [X, X + 0x05):      The constant byte sequence [0x70 0x0A 0xFA 0x80 0x24]
           [X + 0x05, 0x20]:   LZMA file size (Note: excluding the 32 bytes of this header) encoded as a 7-bit integer
       */

        while (fin->getU8() == 0x00);
        fin->skip(4);
        while ((fin->getU8() & 0x80) == 0x80);

        const uint8_t lclppb = fin->getU8();

        lzma_options_lzma options{};
        options.lc = lclppb % 9;

        const int remainder = lclppb / 9;
        options.lp = remainder % 5;
        options.pb = remainder / 5;

        uint32_t dictionarySize = 0;
        for (uint8_t i = 0; i < 4; ++i) {
            dictionarySize += fin->getU8() << (i * 8);
        }

        // (it says 16 or 32 MB, and each thread that decodes one asked for that
        // much: a dozen threads at once, on entering a new place, took a third
        // of a phone's memory. It never looks back further than what it wrote.)
        options.dict_size = std::min<uint32_t>(dictionarySize, 1 << 20);
        static_assert(LZMA_UNCOMPRESSED_SIZE <= 1 << 20);

        fin->skip(8); // cip compressed size

        lzma_stream stream = LZMA_STREAM_INIT;

        const lzma_filter filters[2] = {
            lzma_filter{LZMA_FILTER_LZMA1, &options},
            lzma_filter{LZMA_VLI_UNKNOWN, nullptr}
        };

        lzma_ret ret = lzma_raw_decoder(&stream, filters);
        if (ret != LZMA_OK) {
            throw stdext::exception(fmt::format("failed to initialize lzma raw decoder result: {}", ret));
        }

        stream.next_in = &fin->m_data[fin->tell()];
        stream.avail_in = fin->size() - fin->tell();
        stream.next_out = decompressBuffer.data();
        stream.avail_out = decompressBuffer.size();

        const auto result = lzma_code(&stream, LZMA_RUN);
        lzma_end(&stream);

        if (result != LZMA_STREAM_END)
            throw stdext::exception("LZMA decompression failed");

        // pixel offset
        const uint8_t* bmpOffsetPtr = decompressBuffer.data() + 10;
        const uint32_t bmpDataOffset =
            bmpOffsetPtr[0] |
            (bmpOffsetPtr[1] << 8) |
            (bmpOffsetPtr[2] << 16) |
            (bmpOffsetPtr[3] << 24);

        // validate offset
        if (bmpDataOffset + BYTES_IN_SPRITE_SHEET > LZMA_UNCOMPRESSED_SIZE)
            throw stdext::exception("sprite sheet image offset out of bounds");

        uint8_t* bufferStart = decompressBuffer.data() + bmpDataOffset;

        // swap BGR ? RGB and fix magenta
        for (int i = 0; i < BYTES_IN_SPRITE_SHEET; i += 4) {
            std::swap(bufferStart[i], bufferStart[i + 2]); // B <-> R

            const uint32_t rgb = bufferStart[i] | (bufferStart[i + 1] << 8) | (bufferStart[i + 2] << 16);
            if (rgb == 0xFF00FF) {
                bufferStart[i + 0] = 0x00;
                bufferStart[i + 1] = 0x00;
                bufferStart[i + 2] = 0x00;
                bufferStart[i + 3] = 0x00;
            }
        }

        // vertical flip
        constexpr int halfHeight = SpriteSheet::SIZE / 2;
        uint8_t tempLine[SPRITE_SHEET_WIDTH_BYTES];
        for (int y = 0; y < halfHeight; ++y) {
            uint8_t* top = bufferStart + y * SPRITE_SHEET_WIDTH_BYTES;
            uint8_t* bottom = bufferStart + (SpriteSheet::SIZE - 1 - y) * SPRITE_SHEET_WIDTH_BYTES;

            std::memcpy(tempLine, top, SPRITE_SHEET_WIDTH_BYTES);
            std::memcpy(top, bottom, SPRITE_SHEET_WIDTH_BYTES);
            std::memcpy(bottom, tempLine, SPRITE_SHEET_WIDTH_BYTES);
        }

        std::shared_ptr<uint8_t[]> data(new uint8_t[BYTES_IN_SPRITE_SHEET]);
        std::memcpy(data.get(), bufferStart, BYTES_IN_SPRITE_SHEET);

        sheet->lastUse = stdext::millis();
        {
            std::scoped_lock lock(m_sheetDataMutex);
            sheet->data = std::move(data);
            ++m_loadedSheets;
        }
        sheet->m_loadingState.store(SpriteLoadState::LOADED, std::memory_order_release);

        // a tenth below the limit, so a full cache does not sort on every load
        if (m_maxLoadedSheets > 0 && m_loadedSheets > m_maxLoadedSheets)
            releaseSheets(m_maxLoadedSheets - m_maxLoadedSheets / 10);
        return true;
    } catch (const std::exception& e) {
        return fail(e.what());
    }
}

void SpriteAppearances::unload()
{
    m_spritesCount = 0;
    m_sheets.clear();
    m_loadedSheets = 0;
}

SpriteSheetPtr SpriteAppearances::getSheetBySpriteId(const int id, bool& isLoading, const bool load /* = true */)
{
    if (id == 0) {
        return nullptr;
    }

    // find sheet
    const auto sheetIt = std::ranges::find_if(m_sheets, [=](const SpriteSheetPtr& sheet) {
        return id >= sheet->firstId && id <= sheet->lastId;
    });

    if (sheetIt == m_sheets.end())
        return nullptr;

    const auto& sheet = *sheetIt;

    if (load && !loadSpriteSheet(sheet)) {
        // only a sheet whose retry failed too is final (its sprites are drawn
        // blank); any other state means it waits for that retry, or another
        // thread is loading or has just loaded or freed it: tried again next frame
        isLoading = sheet->m_loadingState != SpriteLoadState::FAILED || !sheet->failedAgain;
        return nullptr;
    }

    return sheet;
}

ImagePtr SpriteAppearances::getSpriteImage(const int id, bool& isLoading)
{
    try {
        const auto& sheet = getSheetBySpriteId(id, isLoading, true);
        if (!sheet) {
            return nullptr;
        }

        sheet->lastUse = stdext::millis();
        const auto data = getSheetData(sheet);
        if (!data) {
            // freed by a full cache in the meantime: loaded again next time
            isLoading = true;
            return nullptr;
        }

        const Size& size = sheet->getSpriteSize();

        const auto& image = std::make_shared<Image>(size);
        uint8_t* pixelData = image->getPixelData();

        const int spriteOffset = id - sheet->firstId;
        const int allColumns = sheet->getColumns();
        const int spritesPerSheet = sheet->getSpritesPerSheet();

        if (spriteOffset < 0 || spriteOffset >= spritesPerSheet) {
            g_logger.error("Sprite id {} is out of bounds for sheet {} (offset {}, max {})", id, sheet->file, spriteOffset, spritesPerSheet);
            return nullptr;
        }
        const int spriteRow = std::floor(static_cast<float>(spriteOffset) / static_cast<float>(allColumns));
        const int spriteColumn = spriteOffset % allColumns;

        const int spriteWidthBytes = size.width() * 4;

        for (int height = size.height() * spriteRow, offset = 0; height < size.height() + (spriteRow * size.height()); height++, offset++) {
            std::memcpy(&pixelData[offset * spriteWidthBytes], &data[(height * SPRITE_SHEET_WIDTH_BYTES) + (spriteColumn * spriteWidthBytes)], spriteWidthBytes);
        }

        if (!image->hasTransparentPixel()) {
            // The image must be more than 4 pixels transparent to be considered transparent.
            uint8_t cntTrans = 0;
            const auto& buf = image->getPixels();
            for (size_t i = 3, n = buf.size(); i < n; i += 4) {
                if (buf[i] == 0x00 && ++cntTrans > 4) {
                    image->setTransparentPixel(true);
                    break;
                }
            }
        }

        return image;
    } catch (const stdext::exception& e) {
        g_logger.error("Failed to get sprite id {}: {}", id, e.what());
        return nullptr;
    }
}

void SpriteAppearances::saveSpriteToFile(const int id, const std::string& file)
{
    if (const auto& sprite = getSpriteImage(id)) {
        sprite->savePNG(file);
    }
}

void SpriteAppearances::saveSheetToFileBySprite(const int id, const std::string& file)
{
    if (const auto& sheet = getSheetBySpriteId(id)) {
        saveSheetToFile(sheet, file);
    }
}

void SpriteAppearances::saveSheetToFile(const SpriteSheetPtr& sheet, const std::string& file)
{
    const auto data = getSheetData(sheet);
    if (!data)
        return;
    Image image({ SpriteSheet::SIZE }, 4, data.get());
    image.savePNG(file);
}