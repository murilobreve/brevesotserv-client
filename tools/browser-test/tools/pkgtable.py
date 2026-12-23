#!/usr/bin/env python3
"""The files of a browser build: their names and their bytes' hashes.
usage: pkgtable.py RELEASE_DIR  -> prints JSON {files:[{filename, sha1}]}

Reads both packages: today's, in blocks (browser/pack.py), and the one of
older builds, one file after the other with its table inside otclient.js.
Paths start with a slash, as in the client."""
import hashlib, json, lzma, os, re, struct, sys


def old_table(js_path):
    s = open(js_path, encoding='utf-8', errors='replace').read()
    i = s.find('{files:[{filename:')
    if i < 0:
        i = s.find('{"files":[')
    if i < 0:
        raise SystemExit('file table not found')
    # scan to matching brace
    depth = 0; j = i; inq = False
    while True:
        c = s[j]
        if inq:
            if c == '\\': j += 1
            elif c == '"': inq = False
        elif c == '"': inq = True
        elif c == '{': depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0: break
        j += 1
    t = json.loads(re.sub(r'([{,])([A-Za-z_][A-Za-z0-9_]*):', r'\1"\2":', s[i:j + 1]))
    return [(f['filename'], int(f['start']), int(f['end'])) for f in t['files']]


def unpack(packed, method):
    if not method & 1:
        return packed
    size, = struct.unpack_from('<I', packed)
    return lzma.decompress(packed[4:], format=lzma.FORMAT_RAW,
                           filters=[{'id': lzma.FILTER_LZMA2, 'dict_size': max(size, 4096)}])


def new_files(data):
    """yield (name, bytes) from an otclient.data in blocks"""
    size, = struct.unpack_from('<I', data, 8)
    package = json.loads(data[12:12 + size])
    at, blocks = package['base'], []
    for i in range(0, len(package['blocks']), 3):
        blocks.append((at, package['blocks'][i + 1], package['blocks'][i + 2]))
        at += package['blocks'][i + 1]
    raw = {}

    def block(n):
        if n not in raw:
            a, length, method = blocks[n]
            raw[n] = unpack(data[a:a + length], method)
        return raw[n]

    table = block(0)
    count, = struct.unpack_from('<I', table, 8)
    at = 12 + 4 * count
    files, = struct.unpack_from('<I', table, at)
    at += 4
    for _ in range(files):
        n, offset, length, name_size = struct.unpack_from('<IIIH', table, at)
        at += 14
        name = table[at:at + name_size].decode()
        at += name_size
        kind = table[at]
        at += 1 if not kind else 5 if kind == 1 else 9 + 2 * struct.unpack_from('<H', table, at + 5)[0]
        yield name, block(n)[offset:offset + length]


def load(release):
    """{path in the client: sha1 of its bytes in the build}, and True for a
    build in blocks. Its pictures and fonts are smaller copies of the ones in
    the repository (browser/pack.py --fast keeps them as they are)."""
    with open(os.path.join(release, 'otclient.data'), 'rb') as f:
        data = f.read()
    if data[:8] == b'MYTHPACK':
        return {'/' + name: hashlib.sha1(b).digest() for name, b in new_files(data)}, True
    return {name: hashlib.sha1(data[a:b]).digest() for name, a, b in old_table(os.path.join(release, 'otclient.js'))}, False


if __name__ == '__main__':
    files, _ = load(sys.argv[1])
    json.dump({'files': [{'filename': n, 'sha1': h.hex()} for n, h in files.items()]}, sys.stdout)
