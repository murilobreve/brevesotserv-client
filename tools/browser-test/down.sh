#!/usr/bin/env bash
# Stop what up.sh / bots.sh started (and only that). MariaDB is left running
# (other engineers use it). A canary that up.sh reused is not touched.
source "$(dirname "$0")/env.sh"
E="$BT_DIR"
for name in bots serve bridge canary; do
  f="$E/logs/$name.pid"
  [ -f "$f" ] || continue
  pid=$(cat "$f")
  if kill -0 "$pid" 2>/dev/null; then
    echo "stopping $name (pid $pid)"
    kill "$pid"
    for i in $(seq 30); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
    kill -0 "$pid" 2>/dev/null && { echo "  $name still up after 30 s: kill -9"; kill -9 "$pid"; }
  fi
  rm -f "$f"
done
pkill -f "$E/tools/shot.js" 2>/dev/null
echo "down"
