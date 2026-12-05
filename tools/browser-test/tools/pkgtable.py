#!/usr/bin/env python3
"""Read the Emscripten file-package table out of otclient.js.
usage: pkgtable.py otclient.js  -> prints JSON {files:[{filename,start,end}], remote_package_size, package_uuid}"""
import sys, re, json
def load(js_path):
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
    obj = s[i:j+1]
    js = re.sub(r'([{,])([A-Za-z_][A-Za-z0-9_]*):', r'\1"\2":', obj)
    t = json.loads(js)
    for f in t['files']:
        f['start'] = int(f['start']); f['end'] = int(f['end'])
    t['remote_package_size'] = int(t['remote_package_size'])
    return t, i, j+1
if __name__ == '__main__':
    t, a, b = load(sys.argv[1])
    json.dump(t, sys.stdout)
