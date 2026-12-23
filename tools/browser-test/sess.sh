#!/usr/bin/env bash
# sess.sh PORT "Char" SECONDS: a held page of its own (own web port, own CDP port 93PP)
cd "$(dirname "$0")"; P=$1; CLIENT=${CLIENT:-$(cd ../.. && pwd)}
ss -ltn "sport = :$P" | grep -q LISTEN || (exec setsid -f python3 -I tools/serve.py --port "$P" --repo "$CLIENT" --release "$PWD/downloads/release" --game-port 7172 > "logs/serve-$P.log" 2>&1 < /dev/null)
sleep 1
WEB_PORT=$P setsid -f node shot.js --no-up --keep-popups --char "$2" --cdp "93$P" --hold "$3" --timeout $(( $3 + 200 )) --wait 1 --no-crop --out "out/s$P.png" > "logs/sess-$P.log" 2>&1 < /dev/null
for i in $(seq 50); do grep -q "holding the page\|FAILED" "logs/sess-$P.log" && break; sleep 1; done; tail -1 "logs/sess-$P.log"
