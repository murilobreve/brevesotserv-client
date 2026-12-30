#!/usr/bin/env python3
"""Packs the browser client: what the site serves under /play.

    browser/pack.py [--fast] [--cache DIR] [--add DIR]... BUILD OUT

BUILD is the folder with the emscripten output (otclient.html, .js, .wasm),
OUT receives index.html, otclient.js, otclient.wasm and otclient.data.

otclient.data holds init.lua, config.ini, data/, modules/ and mods/ cut into
blocks, in the order a player needs them: first what the client reads until
its login screen (the scripts, the layouts, the fonts, a few pictures), then
what the first minutes in the game use, the other pictures and sounds, and the
other sprite sheets (browser/first-files.txt). browser/loader.js downloads
them in that order with range requests: the game opens after the first ones
and the rest comes while it is already running. A block is known by the hash
of its bytes, so after an update a browser downloads only the blocks that
changed. src/framework/platform/browserpackage.cpp reads them.

    8 bytes   "MYTHPACK"
    4 bytes   size of the list that follows
    list      JSON, the same one pasted in index.html (see build())
    blocks    one after the other

Block 0 is the table of files (see Package.table()) with the catalogs of the
sheets, which repeat their names. The scripts and layouts are compressed
together (LZMA2); pictures, sounds and sheets already are, and go as they are.

Two optional Python packages make it smaller, with the same pixels on screen:
pyoxipng (the pictures) and fonttools (the client draws 224 letters of each
font, the files bring thousands). Without them it only says so. --fast skips
every compression, for local tests; --cache keeps the optimised files between
runs; --add puts the files of another folder over the client's.

The way back: a build configured with -DWASM_SPLIT_PACKAGE=OFF has everything
in one package made by the linker, as it used to be. It is only copied.
"""
import argparse
import base64
import concurrent.futures
import hashlib
import json
import lzma
import os
import re
import shutil
import struct
import sys
import zipfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAGIC = b"MYTHPACK"
# how a block is stored
STORED, LZMA2 = 0, 1
# added to the above for a block of sprite sheets: it is only in the game's
# memory while it is in use, and the game goes on while one is coming
SHEETS = 2

# never read by the browser client: sources and notes (it opens .png, not .jpg)
SKIP_ENDS = (".psd", ".cpp", ".h", ".md", ".jpg", ".sublime-project", ".gitignore", ".gitkeep")
# Tibia's sound effects (99 MB): nothing in it plays them. The catalog and its
# .dat stay, so g_sounds.loadClientFiles still works
SKIP = re.compile(r"^data/sounds/[^/]+/sound-[^/]*\.ogg$")
# which sprites are in which sheet
CATALOG = re.compile(r"^data/things/[^/]+/catalog-content\.json$")
# compressed already
PACKED_ENDS = (".png", ".ogg", ".lzma", ".otmm")

TEXT_BLOCK = 768 * 1024
PICTURE_BLOCK = 512 * 1024
SHEET_BLOCK = 256 * 1024


def digest(data):
    return hashlib.sha256(data).digest()


def collect(roots):
    """{path in the package: file on the disk}; a later folder wins"""
    files = {}
    for root in roots:
        for top in ("init.lua", "config.ini", "otclientrc.lua", "data", "modules", "mods"):
            full = os.path.join(root, top)
            if os.path.isfile(full):
                files[top] = full
                continue
            for folder, folders, names in os.walk(full):
                folders.sort()
                for name in names:
                    path = os.path.relpath(os.path.join(folder, name), root).replace(os.sep, "/")
                    if not path.lower().endswith(SKIP_ENDS) and not SKIP.match(path):
                        files[path] = os.path.join(folder, name)
    return files


# -- pictures and fonts, smaller and with the same pixels --------------------


def png_chunks(data):
    at = 8
    while at + 8 <= len(data):
        size, kind = struct.unpack_from(">I4s", data, at)
        yield kind, data[at + 8 : at + 8 + size]
        at += 12 + size


def picture_info(data):
    """What the client knows of a picture before it reads it: 0 not one it can
    leave for later; 1, its width and height; or 2 (animated), its width,
    height, how many frames, how many times it plays (0 for ever) and the
    milliseconds of each frame, as png_load_apng() counts them."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return b"\0"
    width, height = struct.unpack_from(">II", data, 16)
    frames, plays, delays = 0, 0, []
    for kind, body in png_chunks(data):
        if kind == b"acTL":
            frames, plays = struct.unpack_from(">II", body)
        elif kind == b"fcTL":
            part, whole = struct.unpack_from(">HH", body, 20)
            delays.append(min(part * 1000 // (whole or 100), 0xFFFF))
    if max(width, height, plays) > 0xFFFF or (frames and (frames < 2 or frames != len(delays))):
        return b"\0"
    if not frames:
        return struct.pack("<BHH", 1, width, height)
    return struct.pack(f"<BHHHH{frames}H", 2, width, height, frames, plays, *delays)


def png_chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def optimise_animation(data, oxipng):
    """each frame of an animated PNG compressed again on its own"""
    chunks = list(png_chunks(data))
    header = chunks[0][1]
    colours = b"".join(png_chunk(k, b) for k, b in chunks if k in (b"PLTE", b"tRNS"))
    size = header[:8]
    options = dict(
        level=4,
        bit_depth_reduction=False,
        color_type_reduction=False,
        palette_reduction=False,
        grayscale_reduction=False,
        interlace=oxipng.Interlacing.Off,
        strip=oxipng.StripChunks.none(),
        force=True,
    )
    out = [data[:8]]
    sequence = 0
    frame = None

    def flush():
        nonlocal frame, sequence
        if frame is None:
            return
        kind, body = frame
        alone = data[:8] + png_chunk(b"IHDR", size + header[8:]) + colours + png_chunk(b"IDAT", body) + png_chunk(b"IEND", b"")
        smaller = b"".join(b for k, b in png_chunks(oxipng.optimize_from_memory(alone, **options)) if k == b"IDAT")
        if len(smaller) < len(body):
            body = smaller
        if kind == b"IDAT":
            out.append(png_chunk(b"IDAT", body))
        else:
            out.append(png_chunk(b"fdAT", struct.pack(">I", sequence) + body))
            sequence += 1
        frame = None

    for kind, body in chunks:
        if kind == b"IDAT":
            frame = (kind, (frame[1] if frame else b"") + body)
            continue
        if kind == b"fdAT":
            frame = (kind, (frame[1] if frame else b"") + body[4:])
            continue
        flush()
        if kind == b"fcTL":
            size = body[4:12]
            body = struct.pack(">I", sequence) + body[4:]
            sequence += 1
        out.append(png_chunk(kind, body))
    return b"".join(out)


def optimise_picture(data):
    import oxipng

    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return data
    if any(kind == b"acTL" for kind, _ in png_chunks(data)):
        return optimise_animation(data, oxipng)
    return oxipng.optimize_from_memory(data, level=4, strip=oxipng.StripChunks.safe(), optimize_alpha=False)


def optimise_font(data):
    """only the letters the client draws: 32 to 255 (ttfloader.cpp)"""
    import io

    from fontTools import subset, ttLib

    options = subset.Options(
        legacy_kern=True,
        notdef_outline=True,
        recalc_bounds=False,
        recalc_timestamp=False,
        hinting=True,
        drop_tables=["DSIG", "GSUB", "GPOS", "GDEF", "FFTM"],
    )
    font = ttLib.TTFont(io.BytesIO(data), recalcBBoxes=False, recalcTimestamp=False)
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=range(32, 256))
    subsetter.subset(font)
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()


# the kind of file: how, the pip package, its Python name
OPTIMISERS = {
    ".png": (optimise_picture, "pyoxipng", "oxipng"),
    ".ttf": (optimise_font, "fonttools", "fontTools"),
}


# part of the name of a kept result: another number when the way changes
RECIPE = b"1"


def optimise(job):
    path, kind, cache = job
    with open(path, "rb") as file:
        data = file.read()
    run = OPTIMISERS[kind][0]
    kept = None
    if cache:
        kept = os.path.join(cache, hashlib.sha256(RECIPE + data).hexdigest() + kind)
        if os.path.exists(kept):
            with open(kept, "rb") as file:
                return file.read()
    result = run(data)
    if len(result) >= len(data):
        result = data
    if kept:
        os.makedirs(cache, exist_ok=True)
        with open(f"{kept}.{os.getpid()}", "wb") as file:
            file.write(result)
        os.replace(f"{kept}.{os.getpid()}", kept)
    return result


def available(kind):
    _, package, module = OPTIMISERS[kind]
    try:
        __import__(module)
        return True
    except ImportError:
        print(f"::warning::{package} is not installed: the {kind} files go as they are, larger", file=sys.stderr)
        return False


def read_all(files, args):
    """{path: bytes}, the pictures and the fonts already optimised"""
    data = {}
    kinds = {path: os.path.splitext(path)[1].lower() for path in files}
    ready = {} if args.fast else {kind: available(kind) for kind in OPTIMISERS}
    jobs = [path for path in files if ready.get(kinds[path])]
    with concurrent.futures.ProcessPoolExecutor(args.jobs) as pool:
        work = [(files[path], kinds[path], args.cache) for path in jobs]
        data.update(zip(jobs, pool.map(optimise, work, chunksize=4)))
    for path, full in files.items():
        # Keep the weapon sheets in the same streaming blocks as loose sprites.
        # The native client mounts these files directly with PhysFS.
        if re.fullmatch(r"data/things/custom/weapons-\d{2}\.otpkg", path):
            with zipfile.ZipFile(full) as pack:
                for member in pack.infolist():
                    if not re.fullmatch(r"things/custom/sprites-dolls-[0-9a-f]{16}\.bmp\.lzma", member.filename):
                        raise ValueError(f"Unexpected weapon sheet in {path}: {member.filename}")
                    name = "data/" + member.filename
                    if name in data or name in files:
                        raise ValueError(f"Duplicate weapon sheet: {name}")
                    data[name] = pack.read(member)
        elif path not in data:
            with open(full, "rb") as file:
                data[path] = file.read()
    return data


# -- the blocks --------------------------------------------------------------


def cut(paths, data, size):
    """groups of about `size` bytes. Where a group ends depends on the names
    in it, not on what came before, so a file that enters, leaves or grows
    changes its own block and rarely the ones after it."""
    group, used = [], 0
    for path in paths:
        n = len(data[path])
        if group and used + n > size * 2:
            yield group
            group, used = [], 0
        group.append(path)
        used += n
        if used >= size / 2 and (used >= size * 3 / 2 or digest(path.encode())[0] < 40):
            yield group
            group, used = [], 0
    if group:
        yield group


def compress(raw):
    """the real size, then one LZMA2 stream whose window is the whole block
    (browserpackage.cpp counts on it)"""
    filters = [{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME, "dict_size": max(len(raw), 4096)}]
    return struct.pack("<I", len(raw)) + lzma.compress(raw, format=lzma.FORMAT_RAW, filters=filters)


def first_files():
    """browser/first-files.txt: {section: [paths]}"""
    sections, current = {}, None
    with open(os.path.join(ROOT, "browser", "first-files.txt"), encoding="utf-8") as file:
        for line in map(str.strip, file):
            if line.startswith("[") and line.endswith("]"):
                current = sections.setdefault(line[1:-1], [])
            elif line and not line.startswith("#"):
                current.append(line)
    return sections


def sheet_order(data):
    """{sheet: its place in the order of the sprites}, from the catalogs"""
    order = {}
    for path in sorted(filter(CATALOG.match, data)):
        sprites = [entry for entry in json.loads(data[path]) if entry.get("type") == "sprite"]
        for entry in sorted(sprites, key=lambda entry: entry["firstspriteid"]):
            order.setdefault(f"{os.path.dirname(path)}/{entry['file']}", len(order))
    return order


class Package:
    def __init__(self, data, fast):
        self.data = data
        self.fast = fast
        self.blocks = [None]  # block 0, the table, is made at the end
        self.place = {}
        self.stored = {}
        self.catalogs = []

    def add(self, paths, method=STORED, sheets=False):
        raw, at = [], 0
        for path in paths:
            content = self.data[path]
            # the same bytes twice are stored once
            place = self.stored.get(digest(content))
            if place is None:
                place = self.stored[digest(content)] = (len(self.blocks), at)
                raw.append(content)
                at += len(content)
            self.place[path] = place
        if not at:
            return
        raw = b"".join(raw)
        packed = raw
        if self.fast:
            method = STORED
        if method == LZMA2:
            packed = compress(raw)
            if len(packed) > len(raw) * 0.97:
                packed, method = raw, STORED
        self.blocks.append((packed, method + (SHEETS if sheets else 0), len(raw)))

    def table(self):
        """"MTBL", 1, how many blocks and for each its real size, how many files
        and for each its block, where it begins there, its size, its name and
        picture_info(); then the catalogs"""
        out = [struct.pack("<4sIII", b"MTBL", 1, len(self.blocks), 0)]
        for _, _, size in self.blocks[1:]:
            out.append(struct.pack("<I", size))
        paths = sorted([*self.place, *self.catalogs])
        out.append(struct.pack("<I", len(paths)))
        texts = {}
        for path in paths:
            name = path.encode("utf-8")
            texts[path] = struct.pack("<H", len(name)) + name + picture_info(self.data[path])
        end = sum(map(len, out)) + sum(12 + len(text) for text in texts.values())
        for path in self.catalogs:
            self.place[path] = (0, end)
            end += len(self.data[path])
        for path in paths:
            block, at = self.place[path]
            out.append(struct.pack("<III", block, at, len(self.data[path])) + texts[path])
        return b"".join(out + [self.data[path] for path in self.catalogs])


def lay_out(data, fast):
    """the blocks in the order they are downloaded, and how many of them the
    start needs"""
    package = Package(data, fast)
    first = first_files()
    left = dict.fromkeys(sorted(data))
    names = {path.lower(): path for path in data}

    def take(paths):
        paths = [path for path in paths if path in left]
        for path in paths:
            left.pop(path, None)
        return list(dict.fromkeys(paths))

    def section(name):
        """its paths; one that ends in / is the whole folder"""
        found = []
        for entry in first.get(name, []):
            if entry.endswith("/"):
                found += [path for path in left if path.startswith(entry)]
            elif entry.lower() in names:
                found.append(names[entry.lower()])
        return take(found)

    # the start: all the scripts, layouts and fonts, and the first pictures
    package.catalogs = take(list(filter(CATALOG.match, left)))
    texts = take([path for path in left if not path.lower().endswith(PACKED_ENDS)])
    big = [path for path in texts if len(data[path]) > TEXT_BLOCK]
    fonts = [path for path in texts if path.lower().endswith(".ttf") and path not in big]
    for path in big:
        package.add([path], LZMA2)
    package.add(fonts, LZMA2)
    for group in cut([path for path in texts if path not in big and path not in fonts], data, TEXT_BLOCK):
        package.add(group, LZMA2)
    for group in cut(section("start"), data, PICTURE_BLOCK):
        package.add(group)
    start = len(package.blocks)

    # the first minutes in the game: what it waits for, then the sheets of the
    # first places
    order = sheet_order(data)
    game = section("game")
    for group in cut([path for path in game if path not in order], data, PICTURE_BLOCK):
        package.add(group)
    for group in cut([path for path in game if path in order], data, SHEET_BLOCK):
        package.add(group, sheets=True)

    # the other pictures and sounds, at the end the ones few players ever see
    last = section("last")
    for group in cut(take([path for path in left if path not in order]), data, PICTURE_BLOCK):
        package.add(group)
    for group in cut(last, data, PICTURE_BLOCK):
        package.add(group)

    # the other sheets
    for group in cut(take(sorted(left, key=order.get)), data, SHEET_BLOCK):
        package.add(group, sheets=True)

    table = package.table()
    package.blocks[0] = (table, STORED, len(table)) if fast else (compress(table), LZMA2, len(table))
    return package.blocks, start


def in_one_piece(args):
    """Copies a build whose files the linker packed, if this is one."""
    with open(os.path.join(args.build, "otclient.js"), encoding="utf-8") as file:
        if "EM_PRELOAD_CACHE" not in file.read():
            return False
    os.makedirs(args.out, exist_ok=True)
    for name in ("otclient.html", "otclient.js", "otclient.wasm", "otclient.data"):
        shutil.copyfile(os.path.join(args.build, name), os.path.join(args.out, name.replace("otclient.html", "index.html")))
    print("built with WASM_SPLIT_PACKAGE=OFF: everything in one package, copied as it is")
    return True


def build(args):
    if in_one_piece(args):
        return
    files = collect([ROOT] + args.add)
    names = {}
    for path in files:
        # the client finds them in any case, as the browser's file system did
        if names.setdefault(path.lower(), path) != path:
            raise SystemExit(f"two files differ only in the case of their names: {names[path.lower()]} and {path}")

    blocks, start = lay_out(read_all(files, args), args.fast)

    os.makedirs(args.out, exist_ok=True)
    code = hashlib.sha256()
    for name in ("otclient.js", "otclient.wasm"):
        shutil.copyfile(os.path.join(args.build, name), os.path.join(args.out, name))
        with open(os.path.join(args.out, name), "rb") as file:
            code.update(file.read())
    listed = []
    for packed, method, _ in blocks:
        listed += [base64.urlsafe_b64encode(digest(packed)[:15]).decode(), len(packed), method]
    package = {
        "v": 1,
        # the page asks for otclient.js and .wasm with this in the address
        "code": code.hexdigest()[:12],
        # how many blocks open the game
        "start": start,
        # where block 0 begins in otclient.data
        "base": 0,
        # of each its hash, its size and how it is stored
        "blocks": listed,
    }
    while True:
        # (the list says where the blocks begin, so its own size has to settle)
        text = json.dumps(package, separators=(",", ":")).encode()
        if package["base"] == len(MAGIC) + 4 + len(text):
            break
        package["base"] = len(MAGIC) + 4 + len(text)
    with open(os.path.join(args.out, "otclient.data"), "wb") as file:
        file.write(MAGIC + struct.pack("<I", len(text)) + text)
        for packed, _, _ in blocks:
            file.write(packed)

    with open(os.path.join(args.build, "otclient.html"), encoding="utf-8") as file:
        page = file.read()
    # (emscripten minifies the page: the quotes may be gone)
    place = re.compile(r'(<script[^>]*id="?mythos-package"?[^>]*>)null(</script>)')
    if len(place.findall(page)) != 1:
        raise SystemExit("otclient.html has no place for the list of blocks (see browser/shell.html)")
    page = place.sub(lambda tag: tag.group(1) + text.decode() + tag.group(2), page)
    version = f"?v={package['code']}"
    page = re.sub(r'src="?otclient\.js"?', f'src="otclient.js{version}"', page)
    # both asked for as soon as the page begins to arrive
    page = page.replace(
        "</title>",
        f'</title><link rel="preload" href="otclient.js{version}" as="script">'
        f'<link rel="preload" href="otclient.wasm{version}" as="fetch" crossorigin="anonymous">',
        1,
    )
    with open(os.path.join(args.out, "index.html"), "w", encoding="utf-8") as file:
        file.write(page)

    def size(some):
        return sum(len(block[0]) for block in some) / 1e6

    print(
        f"{len(files)} files, {sum(map(os.path.getsize, files.values())) / 1e6:.1f} MB -> {size(blocks):.1f} MB in {len(blocks)} blocks: "
        f"{size(blocks[:start]):.2f} MB for the start, {size(b for b in blocks[start:] if b[1] < SHEETS):.1f} MB of other pictures and sounds, "
        f"{size(b for b in blocks if b[1] >= SHEETS):.1f} MB of sprite sheets"
    )


def main():
    parser = argparse.ArgumentParser(description="Packs the browser client (see the top of this file).")
    parser.add_argument("build")
    parser.add_argument("out")
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--cache")
    parser.add_argument("--add", action="append", default=[])
    parser.add_argument("--jobs", type=int, default=os.cpu_count())
    build(parser.parse_args())


if __name__ == "__main__":
    main()
