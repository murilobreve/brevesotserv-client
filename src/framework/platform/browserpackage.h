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

#include <atomic>
#include <cstdint>
#include <memory>
#include <mutex>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

struct PHYSFS_Io;

/// The game's files in the browser (Mythos).
///
/// They come in blocks (browser/pack.py makes them, browser/loader.js brings
/// them): first what the start reads, the rest while the player is already in
/// the login screen or in the game. The page's thread puts each block straight
/// into this memory and every thread reads from here. The page's file system
/// (one call to the page's thread per open, read or look) is left for the
/// player's settings only.
///
/// PhysFS sees an archive with the folders of the package, so the rest of the
/// client reads its files as always. A file whose block is not here yet makes
/// the thread that reads it wait, as a slow disk would; isHere() and tryRead()
/// are for who can do something else meanwhile (sounds, sprite sheets).
class BrowserPackage
{
public:
    enum class Read
    {
        Ok,
        // its block is on the way: ask again on the next frame
        Coming,
        Missing
    };

    /// What the list of files says of a picture, without reading it.
    struct Picture
    {
        uint16_t width{ 0 };
        uint16_t height{ 0 };
        // of an animated one: how many times it plays (0 for ever) and the
        // milliseconds of each frame
        uint16_t plays{ 0 };
        std::vector<uint16_t> delays;
    };

    /// true once the page said it brings the files in blocks. False in a build
    /// with WASM_SPLIT_PACKAGE off: the files are in the page's file system.
    bool isOpen();

    /// Puts a folder of the package ("/data") in PhysFS's search path.
    /// False when the package has no such folder.
    bool mount(const std::string& folder, bool pushFront);
    bool unmount(const std::string& folder);

    /// Where a path of the search path ("/images/ui/x.png") is in the package
    /// ("data/images/ui/x.png"), which is what everything below takes. Empty
    /// when it is not there.
    std::string locate(std::string_view path);

    bool contains(std::string_view path) { return isOpen() && find(path) >= 0; }
    /// 0 when the package has no such file.
    uint32_t size(std::string_view path);
    /// Waits for the page when the file is not here yet, as PhysFS does.
    bool read(std::string_view path, std::string& out);

    /// Never waits: true when the file can be read without waiting for the
    /// page. False also asks the page for it, ahead of the rest.
    bool isHere(std::string_view path);

    /// Never waits (sprite sheets and pictures, on any thread).
    Read tryRead(std::string_view path, std::string& out);

    /// nullptr when the package has no such picture.
    const Picture* picture(std::string_view path);

    /// While the player is in the game world the page downloads what is left
    /// slowly, so the game's own traffic is not held.
    void setPlaying(bool playing);

    /// Gives back what has not been used for a while (unpacked scripts, sheets,
    /// pictures).
    void freeUnused();
    /// All of that at once, also what is in use, when the game's memory is over
    /// (browserplatform.cpp): false when there was nothing. Asks for no memory
    /// itself.
    bool releaseAll();

    /// Called on the page's thread before the game starts: how many blocks
    /// the package has. With trace, each file is named in window.mythosTrace
    /// the first time it is read (tools/browser-test/first-files.js makes
    /// browser/first-files.txt from it).
    void open(uint32_t blocks, bool trace);
    /// Called on the page's thread: a block arrived. The memory (malloc) is
    /// kept or freed here. A temporary one (sprite sheets) only stays while it
    /// is in use.
    void onBlock(uint32_t index, uint8_t* bytes, uint32_t size, uint32_t method, bool temporary);
    /// Called on the page's thread: the browser's disk has this block, so one
    /// nobody uses for a while need not stay here too: it comes back in a few
    /// milliseconds.
    void onBlockStored(uint32_t index);
    /// Called on the page's thread: the site no longer has this block (a new
    /// version was published while the page was open).
    void onBlockGone(uint32_t index);

private:
    struct Block
    {
        enum State : uint32_t { Absent, Here, Gone };

        // waited on (futex) by who reads a file that is still coming
        std::atomic<uint32_t> state{ Absent };
        std::atomic<bool> asked{ false };
        std::atomic<bool> stored{ false };
        uint32_t rawSize{ 0 };

        // under m_blocksMutex
        uint32_t method{ 0 };
        bool temporary{ false };
        std::shared_ptr<const uint8_t> packed;
        uint32_t packedSize{ 0 };
        std::shared_ptr<const uint8_t> raw;
        int64_t lastUse{ 0 };

        // one thread unpacks, the others wait for it
        std::mutex unpackMutex;
    };

    struct File
    {
        std::string name; // as packed, no slash at the start
        uint32_t block{ 0 };
        uint32_t offset{ 0 };
        uint32_t size{ 0 };
        std::unique_ptr<const Picture> picture;
        bool traced{ false };
    };

    struct Folder
    {
        // the names in it, files and folders
        std::vector<std::string> names;
    };

    bool readTable();
    void addFile(File&& file);
    void readOverlay();
    void ask(uint32_t index);
    static void forget(Block& block);
    void trace(const File& file);
    std::shared_ptr<const uint8_t> bytes(uint32_t index, bool wait);
    std::shared_ptr<const uint8_t> unpack(Block& block) const;
    int64_t find(std::string_view path) const;
    const Folder* findFolder(std::string_view path) const;

    // a path of the package as its key: lower case (the page's file system
    // ignored the case too), no slash at the start or at the end
    static std::string key(std::string_view path);

    std::unique_ptr<Block[]> m_blocks;
    std::atomic<uint32_t> m_blockCount{ 0 };
    std::mutex m_blocksMutex;

    std::vector<File> m_files;
    std::unordered_map<std::string, uint32_t> m_fileByKey;
    std::unordered_map<std::string, Folder> m_folders;
    // the folders in PhysFS's search path, in its order
    std::vector<std::string> m_mounts;
    std::mutex m_mountsMutex;
    std::once_flag m_opened;
    bool m_open{ false };
    bool m_playing{ false };
    bool m_trace{ false };

    friend struct BrowserPackageArchive;
};

extern BrowserPackage g_browserPackage;

#endif
