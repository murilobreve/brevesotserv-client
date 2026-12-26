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

#include "browserpackage.h"

#include <algorithm>
#include <climits>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <sstream>

#include <emscripten/emscripten.h>
#include <emscripten/threading.h>
#include <lzma.h>
#include <physfs.h>

#include <framework/core/logger.h>
#include <framework/stdext/time.h>

// the blocks that are only in memory while in use (sprite sheets): this many
// bytes of them stay, the ones used longest ago go first
#ifndef BROWSER_PACKAGE_TEMPORARY_BYTES
#define BROWSER_PACKAGE_TEMPORARY_BYTES (24 * 1024 * 1024)
#endif
// how long the unpacked copy of a compressed block (scripts, layouts) stays
// after its last file was read
#ifndef BROWSER_PACKAGE_RAW_MS
#define BROWSER_PACKAGE_RAW_MS 20000
#endif
// how long the pictures and sounds stay (42 MB, most of them of windows nobody
// has open) after the last one was read, when the browser's disk has them too
#ifndef BROWSER_PACKAGE_IDLE_MS
#define BROWSER_PACKAGE_IDLE_MS (3 * 60 * 1000)
#endif

BrowserPackage g_browserPackage;

namespace
{
    constexpr const char* ARCHIVE_EXTENSION = "mythospack";
    // files the local tests put in place of the package's, and in .removed the
    // ones they take out (tools/browser-test). A player's page never has it
    constexpr const char* OVERLAY_DIR = "/mythos-overlay";

    // how a block is stored
    constexpr uint32_t METHOD_STORED = 0;
    constexpr uint32_t METHOD_LZMA2 = 1; // the real size in 4 bytes, then the stream

    constexpr uint32_t TABLE_MAGIC = 0x4C42544D; // "MTBL"

    // reads the package's table, checking its size
    struct TableReader
    {
        const uint8_t* at;
        const uint8_t* end;
        bool ok{ true };

        bool has(const size_t n) { ok = ok && static_cast<size_t>(end - at) >= n; return ok; }
        uint8_t u8() { return has(1) ? *at++ : 0; }
        uint16_t u16() { const uint16_t low = u8(); return low | u8() << 8; }
        uint32_t u32() { const uint32_t low = u16(); return low | static_cast<uint32_t>(u16()) << 16; }
        std::string text(const size_t n)
        {
            if (!has(n))
                return {};
            std::string s(reinterpret_cast<const char*>(at), n);
            at += n;
            return s;
        }
    };

    std::shared_ptr<const uint8_t> own(uint8_t* bytes)
    {
        return { bytes, [](const uint8_t* p) { std::free(const_cast<uint8_t*>(p)); } };
    }
}

// what PhysFS calls: a read-only archive over one folder of the package
struct BrowserPackageArchive
{
    std::string root;

    struct Stream
    {
        PHYSFS_Io io;
        const BrowserPackage::File* file;
        PHYSFS_uint64 at;
    };

    std::string path(const char* name) const
    {
        if (root.empty())
            return BrowserPackage::key(name);
        return *name ? BrowserPackage::key(root + "/" + name) : root;
    }

    static PHYSFS_Io* newStream(const BrowserPackage::File* file, const PHYSFS_uint64 at = 0)
    {
        auto* stream = new Stream{};
        stream->file = file;
        stream->at = at;
        auto& io = stream->io;
        io.version = 0;
        io.opaque = stream;
        io.read = [](PHYSFS_Io* self, void* buffer, const PHYSFS_uint64 len) -> PHYSFS_sint64 {
            auto* s = static_cast<Stream*>(self->opaque);
            if (!s->file)
                return -1;
            const auto n = std::min<PHYSFS_uint64>(len, s->file->size - s->at);
            if (n == 0)
                return 0;
            const auto bytes = g_browserPackage.bytes(s->file->block, true);
            if (!bytes) {
                PHYSFS_setErrorCode(PHYSFS_ERR_IO);
                return -1;
            }
            std::memcpy(buffer, bytes.get() + s->file->offset + s->at, n);
            s->at += n;
            g_browserPackage.trace(*s->file);
            return static_cast<PHYSFS_sint64>(n);
        };
        io.seek = [](PHYSFS_Io* self, const PHYSFS_uint64 offset) -> int {
            auto* s = static_cast<Stream*>(self->opaque);
            // (PhysFS rewinds the archive itself, which is no file, before opening it)
            if (offset > (s->file ? s->file->size : 0)) {
                PHYSFS_setErrorCode(PHYSFS_ERR_PAST_EOF);
                return 0;
            }
            s->at = offset;
            return 1;
        };
        io.tell = [](PHYSFS_Io* self) { return static_cast<PHYSFS_sint64>(static_cast<Stream*>(self->opaque)->at); };
        io.length = [](PHYSFS_Io* self) -> PHYSFS_sint64 {
            const auto* s = static_cast<Stream*>(self->opaque);
            return s->file ? s->file->size : 0;
        };
        io.duplicate = [](PHYSFS_Io* self) { return newStream(static_cast<Stream*>(self->opaque)->file); };
        io.destroy = [](PHYSFS_Io* self) { delete static_cast<Stream*>(self->opaque); };
        return &io;
    }

    static PHYSFS_Archiver archiver()
    {
        PHYSFS_Archiver a{};
        a.version = 0;
        a.info = { ARCHIVE_EXTENSION, "Mythos browser package", "Mythos", "", 0 };
        a.openArchive = [](PHYSFS_Io* io, const char* name, const int forWrite, int* claimed) -> void* {
            const std::string_view file = name;
            const std::string end = std::string(".") + ARCHIVE_EXTENSION;
            if (!file.ends_with(end))
                return nullptr;
            *claimed = 1;
            if (forWrite) {
                PHYSFS_setErrorCode(PHYSFS_ERR_READ_ONLY);
                return nullptr;
            }
            io->destroy(io);
            return new BrowserPackageArchive{ BrowserPackage::key(file.substr(0, file.size() - end.size())) };
        };
        a.closeArchive = [](void* self) { delete static_cast<BrowserPackageArchive*>(self); };
        a.enumerate = [](void* self, const char* dir, const PHYSFS_EnumerateCallback callback, const char* origDir, void* data) {
            const auto* folder = g_browserPackage.findFolder(static_cast<BrowserPackageArchive*>(self)->path(dir));
            if (!folder) {
                PHYSFS_setErrorCode(PHYSFS_ERR_NOT_FOUND);
                return PHYSFS_ENUM_ERROR;
            }
            for (const auto& name : folder->names) {
                const auto result = callback(data, origDir, name.c_str());
                if (result == PHYSFS_ENUM_ERROR)
                    PHYSFS_setErrorCode(PHYSFS_ERR_APP_CALLBACK);
                if (result != PHYSFS_ENUM_OK)
                    return result;
            }
            return PHYSFS_ENUM_OK;
        };
        a.openRead = [](void* self, const char* name) -> PHYSFS_Io* {
            const auto path = static_cast<BrowserPackageArchive*>(self)->path(name);
            const auto file = g_browserPackage.find(path);
            if (file < 0) {
                PHYSFS_setErrorCode(g_browserPackage.findFolder(path) ? PHYSFS_ERR_NOT_A_FILE : PHYSFS_ERR_NOT_FOUND);
                return nullptr;
            }
            return newStream(&g_browserPackage.m_files[file]);
        };
        a.openWrite = a.openAppend = [](void*, const char*) -> PHYSFS_Io* {
            PHYSFS_setErrorCode(PHYSFS_ERR_READ_ONLY);
            return nullptr;
        };
        a.remove = a.mkdir = [](void*, const char*) {
            PHYSFS_setErrorCode(PHYSFS_ERR_READ_ONLY);
            return 0;
        };
        a.stat = [](void* self, const char* name, PHYSFS_Stat* stat) {
            const auto path = static_cast<BrowserPackageArchive*>(self)->path(name);
            const auto file = g_browserPackage.find(path);
            const bool isFolder = file < 0 && g_browserPackage.findFolder(path);
            if (file < 0 && !isFolder) {
                PHYSFS_setErrorCode(PHYSFS_ERR_NOT_FOUND);
                return 0;
            }
            stat->filesize = isFolder ? 0 : g_browserPackage.m_files[file].size;
            stat->filetype = isFolder ? PHYSFS_FILETYPE_DIRECTORY : PHYSFS_FILETYPE_REGULAR;
            stat->modtime = stat->createtime = stat->accesstime = 0;
            stat->readonly = 1;
            return 1;
        };
        return a;
    }
};

// -- called by the page (browser/loader.js), on its own thread --------------

extern "C" EMSCRIPTEN_KEEPALIVE void mythos_data_block(const uint32_t index, uint8_t* bytes, const uint32_t size, const uint32_t method, const bool temporary)
{
    g_browserPackage.onBlock(index, bytes, size, method, temporary);
}

extern "C" EMSCRIPTEN_KEEPALIVE void mythos_data_stored(const uint32_t index) { g_browserPackage.onBlockStored(index); }

extern "C" EMSCRIPTEN_KEEPALIVE void mythos_data_gone(const uint32_t index) { g_browserPackage.onBlockGone(index); }

// how many blocks the package has, before the game starts
extern "C" EMSCRIPTEN_KEEPALIVE void mythos_data_open(const uint32_t blocks, const bool trace) { g_browserPackage.open(blocks, trace); }

void BrowserPackage::open(const uint32_t blocks, const bool trace)
{
    m_trace = trace;
    // (one more, for readOverlay)
    m_blocks = std::make_unique<Block[]>(blocks + 1);
    m_blockCount.store(blocks + 1, std::memory_order_release);
}

void BrowserPackage::onBlock(const uint32_t index, uint8_t* bytes, const uint32_t size, const uint32_t method, const bool temporary)
{
    if (index >= m_blockCount) {
        std::free(bytes);
        return;
    }

    auto& block = m_blocks[index];
    {
        std::scoped_lock lock(m_blocksMutex);
        if (block.packed) {
            std::free(bytes);
        } else {
            block.packed = own(bytes);
            block.packedSize = size;
            block.method = method;
            block.temporary = temporary;
            block.lastUse = stdext::millis();
            if (method == METHOD_STORED) {
                block.raw = block.packed;
                block.rawSize = size;
            }
        }
        block.state.store(Block::Here, std::memory_order_release);
    }
    emscripten_futex_wake(&block.state, INT_MAX);
}

void BrowserPackage::onBlockStored(const uint32_t index)
{
    if (index < m_blockCount)
        m_blocks[index].stored = true;
}

void BrowserPackage::onBlockGone(const uint32_t index)
{
    if (index >= m_blockCount)
        return;
    auto& block = m_blocks[index];
    uint32_t absent = Block::Absent;
    block.state.compare_exchange_strong(absent, Block::Gone);
    emscripten_futex_wake(&block.state, INT_MAX);
}

// ---------------------------------------------------------------------------

std::string BrowserPackage::key(std::string_view path)
{
    while (path.starts_with('/'))
        path.remove_prefix(1);
    while (path.ends_with('/'))
        path.remove_suffix(1);

    std::string result(path);
    for (auto& c : result) {
        if (c >= 'A' && c <= 'Z')
            c += 'a' - 'A';
    }
    return result;
}

bool BrowserPackage::isOpen()
{
    if (m_blockCount.load(std::memory_order_acquire) == 0)
        return false;

    std::call_once(m_opened, [this] { m_open = readTable(); });
    return m_open;
}

bool BrowserPackage::readTable()
{
    const auto table = bytes(0, true);
    if (!table) {
        g_logger.error("[package] the list of files did not arrive");
        return false;
    }

    TableReader in{ table.get(), table.get() + m_blocks[0].rawSize };
    if (in.u32() != TABLE_MAGIC || in.u32() != 1) {
        g_logger.error("[package] the list of files is not one this client can read");
        return false;
    }

    const uint32_t blocks = in.u32();
    if (blocks + 1 != m_blockCount) {
        g_logger.error("[package] the list of files has {} blocks, the page {}", blocks, m_blockCount - 1);
        return false;
    }
    for (uint32_t i = 0; i < blocks && in.ok; ++i) {
        const uint32_t rawSize = in.u32();
        // (this one is being read: its size is known)
        if (i > 0)
            m_blocks[i].rawSize = rawSize;
    }

    const uint32_t files = in.u32();
    m_files.reserve(files);
    m_fileByKey.reserve(files);
    m_folders[""];
    for (uint32_t i = 0; i < files && in.ok; ++i) {
        File file;
        file.block = in.u32();
        file.offset = in.u32();
        file.size = in.u32();
        file.name = in.text(in.u16());
        if (const uint8_t kind = in.u8(); kind != 0) {
            auto picture = std::make_unique<Picture>();
            picture->width = in.u16();
            picture->height = in.u16();
            if (kind == 2) {
                picture->delays.resize(in.u16());
                picture->plays = in.u16();
                for (auto& delay : picture->delays)
                    delay = in.u16();
            }
            file.picture = std::move(picture);
        }
        if (!in.ok || file.block >= blocks || (file.size > 0 && file.offset + file.size > m_blocks[file.block].rawSize)) {
            in.ok = false;
            break;
        }
        addFile(std::move(file));
    }

    if (!in.ok) {
        g_logger.error("[package] the list of files is cut short");
        return false;
    }

    readOverlay();

    static const auto archiver = BrowserPackageArchive::archiver();
    if (!PHYSFS_registerArchiver(&archiver)) {
        g_logger.error("[package] {}", PHYSFS_getErrorByCode(PHYSFS_getLastErrorCode()));
        return false;
    }
    return true;
}

void BrowserPackage::addFile(File&& file)
{
    const auto& path = key(file.name);
    if (const auto it = m_fileByKey.find(path); it != m_fileByKey.end()) {
        m_files[it->second] = std::move(file);
        return;
    }

    // the folders it is in, each listed in the one above
    std::string_view name = file.name;
    while (true) {
        const auto slash = name.rfind('/');
        const auto folder = slash == std::string_view::npos ? std::string_view{} : name.substr(0, slash);
        const auto [it, isNew] = m_folders.try_emplace(key(folder));
        it->second.names.emplace_back(name.substr(slash == std::string_view::npos ? 0 : slash + 1));
        // (the root was made before the first file: never new)
        if (!isNew)
            break;
        name = folder;
    }

    m_fileByKey.emplace(path, m_files.size());
    m_files.emplace_back(std::move(file));
}

void BrowserPackage::readOverlay()
{
    std::error_code ec;
    if (!std::filesystem::is_directory(OVERLAY_DIR, ec))
        return;

    std::string contents;
    const uint32_t index = m_blockCount - 1;
    for (const auto& entry : std::filesystem::recursive_directory_iterator(OVERLAY_DIR, ec)) {
        if (!entry.is_regular_file(ec))
            continue;
        const auto& path = entry.path().generic_string();
        std::ifstream in(path, std::ios::binary);
        const std::string bytes(std::istreambuf_iterator<char>(in), {});
        const auto& name = path.substr(std::strlen(OVERLAY_DIR) + 1);
        if (name == ".removed") {
            std::istringstream lines(bytes);
            for (std::string line; std::getline(lines, line);)
                m_fileByKey.erase(key(line));
            continue;
        }
        File file;
        file.name = name;
        file.block = index;
        file.offset = contents.size();
        file.size = bytes.size();
        addFile(std::move(file));
        contents += bytes;
    }

    auto* memory = static_cast<uint8_t*>(std::malloc(contents.size() + 1));
    std::memcpy(memory, contents.data(), contents.size());
    onBlock(index, memory, contents.size(), METHOD_STORED, false);
}

bool BrowserPackage::mount(const std::string& folder, const bool pushFront)
{
    if (!isOpen() || !findFolder(folder))
        return false;

    auto* io = BrowserPackageArchive::newStream(nullptr);
    if (!PHYSFS_mountIo(io, (folder + "." + ARCHIVE_EXTENSION).c_str(), nullptr, pushFront ? 0 : 1)) {
        g_logger.error("[package] unable to open '{}': {}", folder, PHYSFS_getErrorByCode(PHYSFS_getLastErrorCode()));
        io->destroy(io);
        return false;
    }
    std::scoped_lock lock(m_mountsMutex);
    m_mounts.insert(pushFront ? m_mounts.begin() : m_mounts.end(), key(folder));
    return true;
}

bool BrowserPackage::unmount(const std::string& folder)
{
    if (!isOpen() || !PHYSFS_unmount((folder + "." + ARCHIVE_EXTENSION).c_str()))
        return false;
    std::scoped_lock lock(m_mountsMutex);
    std::erase(m_mounts, key(folder));
    return true;
}

std::string BrowserPackage::locate(const std::string_view path)
{
    if (!isOpen())
        return {};

    const auto& file = key(path);
    std::scoped_lock lock(m_mountsMutex);
    for (const auto& folder : m_mounts) {
        if (const auto it = m_fileByKey.find(folder.empty() ? file : folder + "/" + file); it != m_fileByKey.end())
            return m_files[it->second].name;
    }
    return {};
}

uint32_t BrowserPackage::size(const std::string_view path)
{
    const auto file = isOpen() ? find(path) : -1;
    return file < 0 ? 0 : m_files[file].size;
}

bool BrowserPackage::read(const std::string_view path, std::string& out)
{
    const auto index = isOpen() ? find(path) : -1;
    if (index < 0)
        return false;

    const auto& file = m_files[index];
    if (file.size == 0) {
        out.clear();
        return true;
    }
    const auto data = bytes(file.block, true);
    if (!data)
        return false;
    out.assign(reinterpret_cast<const char*>(data.get()) + file.offset, file.size);
    trace(file);
    return true;
}

const BrowserPackage::Picture* BrowserPackage::picture(const std::string_view path)
{
    const auto file = isOpen() ? find(path) : -1;
    return file < 0 ? nullptr : m_files[file].picture.get();
}

int64_t BrowserPackage::find(const std::string_view path) const
{
    const auto it = m_fileByKey.find(key(path));
    return it == m_fileByKey.end() ? -1 : static_cast<int64_t>(it->second);
}

const BrowserPackage::Folder* BrowserPackage::findFolder(const std::string_view path) const
{
    const auto it = m_folders.find(key(path));
    return it == m_folders.end() ? nullptr : &it->second;
}

void BrowserPackage::ask(const uint32_t index)
{
    if (m_blocks[index].asked.exchange(true))
        return;
    // clang-format off
    MAIN_THREAD_ASYNC_EM_ASM({ window.mythosData.ask($0); }, index);
    // clang-format on
}

void BrowserPackage::trace(const File& file)
{
    if (!m_trace || file.traced)
        return;
    const_cast<File&>(file).traced = true;
    // (the names never move: the table is only written before the first read)
    // clang-format off
    MAIN_THREAD_ASYNC_EM_ASM({ window.mythosTrace.push(UTF8ToString($0)); }, file.name.c_str());
    // clang-format on
}

void BrowserPackage::setPlaying(const bool playing)
{
    if (m_playing == playing)
        return;
    m_playing = playing;
    // clang-format off
    MAIN_THREAD_ASYNC_EM_ASM({ if (window.mythosData) window.mythosData.playing = !!$0; }, playing);
    // clang-format on
}

std::shared_ptr<const uint8_t> BrowserPackage::unpack(Block& block) const
{
    const auto* in = block.packed.get();
    if (block.packedSize < 5)
        return nullptr;

    const uint32_t size = in[0] | in[1] << 8 | in[2] << 16 | static_cast<uint32_t>(in[3]) << 24;
    auto* out = static_cast<uint8_t*>(std::malloc(std::max<uint32_t>(size, 1)));
    if (!out)
        return nullptr;

    lzma_options_lzma options{};
    // the whole block is one window: what pack.py compressed it with
    options.dict_size = std::max<uint32_t>(size, LZMA_DICT_SIZE_MIN);
    const lzma_filter filters[2] = { { LZMA_FILTER_LZMA2, &options }, { LZMA_VLI_UNKNOWN, nullptr } };
    size_t inAt = 4, outAt = 0;
    const auto result = lzma_raw_buffer_decode(filters, nullptr, in, &inAt, block.packedSize, out, &outAt, size);
    if (result != LZMA_OK || outAt != size) {
        g_logger.error("[package] a block does not unpack: {} ({} of {} bytes)", static_cast<int>(result), outAt, size);
        std::free(out);
        return nullptr;
    }
    block.rawSize = size;
    return own(out);
}

std::shared_ptr<const uint8_t> BrowserPackage::bytes(const uint32_t index, const bool wait)
{
    if (index >= m_blockCount)
        return nullptr;

    auto& block = m_blocks[index];
    // the page's thread brings the blocks: it can never wait for one
    const bool canWait = wait && !emscripten_is_main_browser_thread();
    int seconds = 0;

    while (true) {
        const auto state = block.state.load(std::memory_order_acquire);
        if (state == Block::Gone)
            return nullptr;

        if (state == Block::Absent) {
            ask(index);
            if (!canWait)
                return nullptr;
            // (asked again now and then: the page ignores it while the block
            // is on its way, and it may have had no memory to hand it over)
            if (++seconds % 5 == 0)
                block.asked = false;
            emscripten_futex_wait(&block.state, Block::Absent, 1000);
            continue;
        }

        {
            std::scoped_lock lock(m_blocksMutex);
            block.lastUse = stdext::millis();
            if (block.raw)
                return block.raw;
            if (!block.packed)
                continue; // freed in the meantime
        }

        std::scoped_lock unpacking(block.unpackMutex);
        {
            std::scoped_lock lock(m_blocksMutex);
            if (block.raw)
                return block.raw;
        }
        const auto& raw = unpack(block);
        if (raw) {
            std::scoped_lock lock(m_blocksMutex);
            block.raw = raw;
        }
        return raw;
    }
}

bool BrowserPackage::isHere(const std::string_view path)
{
    if (!isOpen())
        return true;

    const auto file = find(path);
    if (file < 0 || m_files[file].size == 0)
        return true;

    const auto index = m_files[file].block;
    if (m_blocks[index].state.load(std::memory_order_acquire) != Block::Absent)
        return true;
    ask(index);
    return false;
}

BrowserPackage::Read BrowserPackage::tryRead(const std::string_view path, std::string& out)
{
    const auto index = find(path);
    if (index < 0)
        return Read::Missing;

    const auto& file = m_files[index];
    auto& block = m_blocks[file.block];
    if (block.state.load(std::memory_order_acquire) == Block::Gone)
        return Read::Missing;

    const auto& data = bytes(file.block, false);
    if (!data)
        return block.state.load(std::memory_order_acquire) == Block::Absent ? Read::Coming : Read::Missing;

    out.assign(reinterpret_cast<const char*>(data.get()) + file.offset, file.size);
    trace(file);
    if (block.temporary)
        freeUnused();
    return Read::Ok;
}

void BrowserPackage::freeUnused()
{
    const auto now = stdext::millis();
    std::scoped_lock lock(m_blocksMutex);

    std::vector<Block*> temporary;
    size_t used = 0;
    for (uint32_t i = 0; i < m_blockCount; ++i) {
        auto& block = m_blocks[i];
        if (!block.packed)
            continue;
        if (block.temporary) {
            temporary.emplace_back(&block);
            used += block.packedSize;
        } else if (block.method != METHOD_STORED) {
            if (block.raw && now - block.lastUse > BROWSER_PACKAGE_RAW_MS)
                block.raw = nullptr;
        } else if (block.stored && now - block.lastUse > BROWSER_PACKAGE_IDLE_MS) {
            forget(block);
        }
    }
    if (used <= BROWSER_PACKAGE_TEMPORARY_BYTES)
        return;

    // whoever is copying from one right now keeps its own reference to it
    std::ranges::sort(temporary, {}, &Block::lastUse);
    for (auto* block : temporary) {
        if (used <= BROWSER_PACKAGE_TEMPORARY_BYTES)
            break;
        used -= block->packedSize;
        forget(*block);
    }
}

bool BrowserPackage::releaseAll()
{
    // (the one that asks for memory may be the very thread that has it)
    std::unique_lock lock(m_blocksMutex, std::try_to_lock);
    if (!lock.owns_lock())
        return false;

    bool any = false;
    for (uint32_t i = 0; i < m_blockCount; ++i) {
        auto& block = m_blocks[i];
        if (!block.packed)
            continue;
        if (block.temporary || (block.method == METHOD_STORED && block.stored)) {
            forget(block);
            any = true;
        } else if (block.method != METHOD_STORED && block.raw) {
            block.raw = nullptr;
            any = true;
        }
    }
    return any;
}

// who reads it next asks the page for it again. Under m_blocksMutex
void BrowserPackage::forget(Block& block)
{
    block.state.store(Block::Absent, std::memory_order_release);
    block.asked = false;
    block.raw = nullptr;
    block.packed = nullptr;
}

#endif
