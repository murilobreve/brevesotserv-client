"""Stops a build in which a function the Lua code calls came out with no address.

    python3 browser/check_bindings.py build/otclient.wasm

On 2026-12-27 the linker wrote 0 where the address of Tile::getItems goes: the
build was fine to the eye, and the game closed ("null function") the first
time a module listed the items of a tile. This reads each binding out of the
program (its name, the name's length, the function's address) and compares the
ones without an address with the names the sources bind.
"""
import os
import re
import sys

NUMBER = rb'[\x80-\xff]*[\x00-\x7f]'
# local[a] = name, local[b] = 0 (the pointer's offset), local[b'] = address
BINDING = re.compile(rb'\x20(?P<l>' + NUMBER + rb')\x41(?P<name>' + NUMBER + rb')\x36\x02' + NUMBER
                     + rb'\x20(?P=l)\x41\x00\x36\x02' + NUMBER + rb'\x20(?P=l)\x41(?P<address>' + NUMBER + rb')\x36\x02', re.S)
IN_SOURCE = re.compile(r'bind(?:ClassMember|Singleton)Function(?:<\w+>)?\(\s*(?:"g_\w+",\s*)?"(\w+)",\s*(?:static_cast<[^&]*>\(\s*)?&')


def number(data, at):
    value = shift = 0
    while True:
        byte = data[at]
        at += 1
        value |= (byte & 127) << shift
        shift += 7
        if byte < 128:
            return value, at


def sections(data):
    found, at = {}, 8
    while at < len(data):
        kind = data[at]
        size, at = number(data, at + 1)
        found.setdefault(kind, (at, size))
        at += size
    return found


def main():
    data = open(sys.argv[1], 'rb').read()
    parts = sections(data)
    # the first piece of data is the constant one, at address 1024
    _, at = number(data, parts[11][0])
    kind, at = number(data, at)
    if kind != 1:
        sys.exit('check_bindings: the data is laid out in another way, look at this script')
    size, at = number(data, at)
    texts = data[at:at + size]
    code = data[parts[10][0]:sum(parts[10])]

    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
    names = set()
    for folder, _, files in os.walk(src):
        for name in files:
            if name.endswith('.cpp'):
                names.update(IN_SOURCE.findall(open(os.path.join(folder, name), encoding='latin1').read()))

    seen, lost = set(), set()
    for match in BINDING.finditer(code):
        start = number(match['name'], 0)[0] - 1024
        if not 0 <= start < size:
            continue
        name = texts[start:texts.index(b'\0', start)].decode('latin1')
        if name in names:
            seen.add(name)
            if match['address'] == b'\0':
                lost.add(name)
    print(f'check_bindings: {len(seen)} of {len(names)} bindings read')
    if len(seen) < len(names) * .6:
        sys.exit('check_bindings: too few of them, look at this script')
    if lost:
        sys.exit('check_bindings: without an address, the game would close on them: ' + ', '.join(sorted(lost)))


main()
