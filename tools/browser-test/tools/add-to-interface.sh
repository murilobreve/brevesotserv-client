#!/usr/bin/env bash
# Write OVERLAY_DIR/modules/game_interface/interface.otmod = the client repo's
# current one with the given modules added to its load-later list (a new game
# module loads only when it is listed there).
#   tools/add-to-interface.sh OVERLAY_DIR game_x [game_y ...]
set -eu
OUT="$1"; shift
source "$(dirname "$0")/../env.sh"
REPO="$CLIENT_REPO"
mkdir -p "$OUT/modules/game_interface"
python3 -I - "$REPO/modules/game_interface/interface.otmod" "$OUT/modules/game_interface/interface.otmod" "$@" <<'PY'
import sys
src, dst, mods = sys.argv[1], sys.argv[2], sys.argv[3:]
lines = open(src, encoding='utf-8').read().split('\n')
i = next(k for k, l in enumerate(lines) if l.strip().startswith('load-later:'))
j = i + 1
while j < len(lines) and lines[j].strip().startswith('- '):
    j += 1
have = {l.strip()[2:].strip() for l in lines[i + 1:j]}
indent = lines[i + 1][:len(lines[i + 1]) - len(lines[i + 1].lstrip())] if j > i + 1 else '    '
add = [indent + '- ' + m for m in mods if m not in have]
lines[j:j] = add
open(dst, 'w', encoding='utf-8').write('\n'.join(lines))
print('added', [m for m in mods if m not in have], '->', dst)
PY
