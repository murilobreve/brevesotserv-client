#!/usr/bin/env bash
# First run (idempotent; up.sh calls it): checks the tools, makes the
# self-signed certificate for the bridge, fetches the release build if there
# is none, and creates the two test characters in the LOCAL database.
set -eu
source "$(dirname "$0")/env.sh"
cd "$BT_DIR"
mkdir -p logs out certs downloads /tmp/qa

missing=0
for t in node python3 openssl mysql ss curl; do command -v "$t" >/dev/null || { echo "missing tool: $t"; missing=1; }; done
node -e "require('playwright')" 2>/dev/null || { echo "missing: the node package playwright (with its Chromium)"; missing=1; }
[ -x "$SERVER_REPO/canary" ] || { echo "missing: $SERVER_REPO/canary (build the server, or set SERVER_REPO)"; missing=1; }
[ -f "$SERVER_REPO/tools/deploy/ponte-navegador.py" ] || { echo "missing: $SERVER_REPO/tools/deploy/ponte-navegador.py"; missing=1; }
[ "$missing" = 0 ] || exit 1

if [ ! -s certs/cert.pem ]; then
  echo "certificate: making a self-signed one for 127.0.0.1"
  openssl req -x509 -newkey rsa:2048 -nodes -keyout certs/key.pem -out certs/cert.pem -days 3650 \
    -subj "/CN=127.0.0.1" -addext "subjectAltName=IP:127.0.0.1,DNS:localhost" 2>/dev/null
fi

if [ ! -s "$BROWSER_TEST_RELEASE/otclient.data" ]; then
  echo "release: none in $BROWSER_TEST_RELEASE, downloading (about 190 MB)"
  "$BT_DIR/tools/fetch-release.sh"
fi

bt_require_local_db
if ! pgrep -x mariadbd >/dev/null; then
  echo "starting MariaDB"
  (exec setsid -f mysqld_safe --user=mysql > /tmp/qa/mysqld.out 2>&1 < /dev/null)
  for i in $(seq 30); do bt_mysql -e "SELECT 1" >/dev/null 2>&1 && break; sleep 1; done
fi
bt_mysql -N -B < "$BT_DIR/test-accounts.sql" 2>&1 | grep -v "^mysql: \[Warning\]" | sed 's/^/test character: /'
