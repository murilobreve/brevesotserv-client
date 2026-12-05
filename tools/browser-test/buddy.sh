#!/usr/bin/env bash
# Put a second character (a protocol bot, tools/qa/bot.py) in the game and
# teleport it next to another one (with the server's local QA talkaction
# /qaeval, which only Bot NNx characters may use).
#   buddy.sh "Bot 42a" "Bot 41a"     log Bot 42a in, put it east of Bot 41a (who is online)
#   buddy.sh "Bot 42a" 823,1335,7    log Bot 42a in, put it on that tile (shot.js does this
#                                    before your character logs in, so the /qaeval line
#                                    the bot says is not on your screen)
#   buddy.sh --say "hello"           make the buddy talk
#   buddy.sh --cmd "/turn?dir=s"     any bot.py control command (bot=<buddy> is added)
#   buddy.sh --stop                  log it out and stop the bot process
# Control port 127.0.0.1:${BUDDY_HTTP:-9991} (bot.py's own default 9990 is left to others).
set -u
source "$(dirname "$0")/env.sh"
E="$BT_DIR"
HTTP="$BUDDY_HTTP"
PIDF="$E/logs/bots.pid"
NAMEF="$E/logs/bots.name"
ctl() { curl -s --max-time 20 --get "http://127.0.0.1:$HTTP$1" "${@:2}"; }
alive() { [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; }

case "${1:-}" in
  --stop)
    if alive; then ctl /stop >/dev/null; for i in $(seq 15); do alive || break; sleep 1; done; alive && kill "$(cat "$PIDF")"; fi
    rm -f "$PIDF"; echo "buddy stopped"; exit 0 ;;
  --say)
    ctl /say --data-urlencode "bot=$(cat "$NAMEF")" --data-urlencode "text=$2"; echo; exit 0 ;;
  --cmd)
    path="${2%%\?*}"; query=""; [[ "$2" == *\?* ]] && query="${2#*\?}"
    curl -s --max-time 30 "http://127.0.0.1:$HTTP$path?bot=$(python3 -c 'import sys,urllib.parse;print(urllib.parse.quote(sys.argv[1]))' "$(cat "$NAMEF")")${query:+&$query}"; echo; exit 0 ;;
esac

NAME="${1:-Bot 42a}"; NEXT_TO="${2:-Bot 41a}"
if [[ ! "$NAME" =~ ^Bot\ ([0-9][0-9])([ab])$ ]]; then echo "the buddy must be a 'Bot NNa' / 'Bot NNb' character (bot.py's naming)"; exit 2; fi
N=$((10#${BASH_REMATCH[1]})); K=$(( 2*N - 1 )); [ "${BASH_REMATCH[2]}" = b ] && K=$(( 2*N ))
if alive && [ "$(cat "$NAMEF" 2>/dev/null)" != "$NAME" ]; then "$0" --stop; fi
if ! alive; then
  echo "$NAME" > "$NAMEF"
  (exec setsid -f python3 -I "$SERVER_REPO/tools/qa/bot.py" --count 1 --start "$K" --port "$GAME_PORT" --http "$HTTP" \
     --control-file "$E/logs/bots.control" --anti-idle 120 > "$E/logs/bots.log" 2>&1 < /dev/null)
  for i in $(seq 20); do ss -ltn "sport = :$HTTP" | grep -q LISTEN && break; sleep 0.5; done
  ss -ltnpH "sport = :$HTTP" | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2 > "$PIDF"
fi
for i in $(seq 40); do
  ctl /status 2>/dev/null | grep -q '"online"' && break; sleep 1
done
ctl /status | head -c 400; echo
if [[ "$NEXT_TO" =~ ^([0-9]+),([0-9]+),([0-9]+)$ ]]; then
  LUA="local player = ... player:teleportTo(Position(${BASH_REMATCH[1]}, ${BASH_REMATCH[2]}, ${BASH_REMATCH[3]}), true) player:setDirection(DIRECTION_WEST) return 'moved to $NEXT_TO'"
else
  # one tile east of the other character, facing west
  LUA="local player = ... local t = Player('$NEXT_TO') if not t then return 'no $NEXT_TO online' end local p = t:getPosition() player:teleportTo(Position(p.x + 1, p.y, p.z), true) player:setDirection(DIRECTION_WEST) return 'moved next to $NEXT_TO'"
fi
ctl /say --data-urlencode "bot=$NAME" --data-urlencode "text=/qaeval $LUA"; echo
sleep 1
# the answer is in the log of the game server that listens on the game port
GPID=$(ss -ltnpH "sport = :$GAME_PORT" | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2)
GLOG=$(readlink "/proc/$GPID/fd/1" 2>/dev/null)
[ -n "$GLOG" ] && grep "QAEVAL" "$GLOG" | tail -1
