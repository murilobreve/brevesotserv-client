#!/usr/bin/env bash
# Start (or reuse) everything the browser client needs, all on 127.0.0.1:
#   MariaDB, the game server (canary, game port $GAME_PORT), the WebSocket->TCP
#   bridge (wss on 7180), the web server (http://127.0.0.1:$WEB_PORT/).
# Runs setup.sh first (certificate, release build, test characters).
# Idempotent: what already listens is reused. Only what this script started is
# recorded in logs/*.pid and stopped by down.sh. Settings: env.sh.
set -u
source "$(dirname "$0")/env.sh"
E="$BT_DIR"
"$E/setup.sh" || exit 1
listening() { ss -ltn "sport = :$1" | grep -q LISTEN; }
# the pid of what listens on a port (the real process, not a setsid/nohup wrapper)
portpid() { ss -ltnpH "sport = :$1" | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2; }

if listening "$GAME_PORT"; then
  echo "game server: reusing what listens on $GAME_PORT (pid $(portpid "$GAME_PORT"))"
else
  echo "game server: starting $SERVER_REPO/canary (about 20 s)"
  # setsid -f: detached at once, so nothing here keeps a terminal or pipe open
  (cd "$SERVER_REPO" && exec setsid -f ./canary > "$E/logs/canary.log" 2>&1 < /dev/null)
  for i in $(seq 120); do listening "$GAME_PORT" && grep -q "server online" "$E/logs/canary.log" && break; sleep 1; done
  listening "$GAME_PORT" || { echo "canary did not open $GAME_PORT; see $E/logs/canary.log"; exit 1; }
  portpid "$GAME_PORT" > "$E/logs/canary.pid"
fi

if listening "$BRIDGE_PORT"; then
  echo "bridge: reusing what listens on $BRIDGE_PORT"
else
  echo "bridge: starting ponte-navegador.py wss://127.0.0.1:$BRIDGE_PORT -> 127.0.0.1:$GAME_PORT"
  (exec setsid -f python3 -I "$SERVER_REPO/tools/deploy/ponte-navegador.py" --cert "$E/certs/cert.pem" --key "$E/certs/key.pem" \
     --listen "$BRIDGE_PORT" --game "127.0.0.1:$GAME_PORT" > "$E/logs/bridge.log" 2>&1 < /dev/null)
  STARTED_BRIDGE=1
fi

if listening "$WEB_PORT"; then
  echo "web: reusing what listens on $WEB_PORT"
else
  echo "web: starting http://127.0.0.1:$WEB_PORT/"
  (exec setsid -f python3 -I "$E/tools/serve.py" --port "$WEB_PORT" --repo "$CLIENT_REPO" --release "$BROWSER_TEST_RELEASE" --game-port "$GAME_PORT" \
     > "$E/logs/serve.log" 2>&1 < /dev/null)
  STARTED_WEB=1
fi
for i in $(seq 40); do listening "$BRIDGE_PORT" && listening "$WEB_PORT" && break; sleep 0.5; done
listening "$BRIDGE_PORT" || { echo "bridge did not start:"; tail -5 "$E/logs/bridge.log"; exit 1; }
listening "$WEB_PORT" || { echo "web server did not start:"; tail -5 "$E/logs/serve.log"; exit 1; }
[ -n "${STARTED_BRIDGE:-}" ] && portpid "$BRIDGE_PORT" > "$E/logs/bridge.pid"
[ -n "${STARTED_WEB:-}" ] && portpid "$WEB_PORT" > "$E/logs/serve.pid"
BUILT=$(cut -c1-12 "$BROWSER_TEST_RELEASE/versao.txt" 2>/dev/null)
HEAD=$(git -C "$CLIENT_REPO" rev-parse HEAD 2>/dev/null | cut -c1-12)
if [ -n "$BUILT" ] && [ "$BUILT" != "$HEAD" ]; then
  echo "note: the WebAssembly build is of commit $BUILT, the client checkout is at $HEAD: Lua that needs C++ newer than $BUILT will not work (tools/fetch-release.sh gets a newer build)"
fi
echo "up: http://127.0.0.1:$WEB_PORT/  (logs in $E/logs, game log $E/logs/canary.log when started here)"
