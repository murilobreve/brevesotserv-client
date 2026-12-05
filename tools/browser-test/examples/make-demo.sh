#!/usr/bin/env bash
# Builds the demo overlay out/demo-overlay from the CURRENT checkout, so it
# never carries a stale copy of a module:
#   - modules/game_journey/journey.lua with its window title changed to
#     "OVERLAY OK: titulo trocado" (a changed string in an existing module)
#   - modules/game_qa_banner (examples/game_qa_banner: a brand-new module, a
#     yellow label over the map) and interface.otmod listing it
# Then: node shot.js --overlay out/demo-overlay --out out/overlay.png
set -eu
source "$(dirname "$0")/../env.sh"
OUT="$BT_DIR/out/demo-overlay"
rm -rf "$OUT"; mkdir -p "$OUT/modules/game_journey"
SRC="$CLIENT_REPO/modules/game_journey/journey.lua"
grep -q "miniwindowTitle:setText(tr(\"Hunter's Journey\"))" "$SRC" || { echo "journey.lua no longer sets its title that way: adapt make-demo.sh"; exit 1; }
sed "s/miniwindowTitle:setText(tr(\"Hunter's Journey\"))/miniwindowTitle:setText('OVERLAY OK: titulo trocado')/" "$SRC" > "$OUT/modules/game_journey/journey.lua"
cp -r "$BT_DIR/examples/game_qa_banner" "$OUT/modules/"
"$BT_DIR/tools/add-to-interface.sh" "$OUT" game_qa_banner
echo "demo overlay: $OUT"
