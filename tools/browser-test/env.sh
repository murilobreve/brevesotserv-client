# Settings shared by the scripts of tools/browser-test (sourced, not run).
# Every value can be overridden from the environment; the defaults fit a
# container where the two repositories are siblings.
BT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLIENT_REPO="${CLIENT_REPO:-$(cd "$BT_DIR/../.." && pwd)}"
SERVER_REPO="${SERVER_REPO:-$(cd "$CLIENT_REPO/.." && pwd)/brevesotserv}"
# the release build (index.html, otclient.js/.wasm/.data, versao.txt): set it to
# a directory that already holds one to skip the 190 MB download
BROWSER_TEST_RELEASE="${BROWSER_TEST_RELEASE:-$BT_DIR/downloads/release}"
WEB_PORT="${WEB_PORT:-80}"          # the page and its login.php (80: the client's status requests ignore the port)
GAME_PORT="${GAME_PORT:-7172}"      # canary's game port
BUDDY_HTTP="${BUDDY_HTTP:-9991}"    # control port of the buddy bot
# The bridge port is not a setting: the browser client always connects to
# wss://<page host>:7180 (init.lua, Services.browserGamePort).
BRIDGE_PORT=7180
# the LOCAL test database only (the values of the server's config.lua)
DB_HOST="${DB_HOST:-127.0.0.1}"
DB_PORT="${DB_PORT:-3306}"
DB_NAME="${DB_NAME:-canary}"
DB_USER="${DB_USER:-canary}"
DB_PASS="${DB_PASS:-testpass123}"
export BT_DIR CLIENT_REPO SERVER_REPO BROWSER_TEST_RELEASE WEB_PORT GAME_PORT BUDDY_HTTP BRIDGE_PORT DB_HOST DB_PORT DB_NAME DB_USER DB_PASS

bt_require_local_db() {
  case "$DB_HOST" in
    127.0.0.1|localhost) ;;
    *) echo "refusing: DB_HOST=$DB_HOST is not 127.0.0.1/localhost (this environment only ever touches a local test database)" >&2; exit 2 ;;
  esac
}
bt_mysql() { bt_require_local_db; mysql -h"$DB_HOST" -P"$DB_PORT" -u"$DB_USER" -p"$DB_PASS" "$DB_NAME" "$@"; }
