#!/usr/bin/env bash
# Get the browser build (about 190 MB) with `gh api` (REST only).
#   tools/fetch-release.sh                 download the `navegador` release (built from main)
#   tools/fetch-release.sh --verify        download nothing: compare the local build
#                                          ($BROWSER_TEST_RELEASE) with the release's assets
#                                          (names, sizes, versao.txt) and say if it is current
#   tools/fetch-release.sh artifact ID     a branch build (artifact `navegador-teste`, kept 2 days;
#                                          list: gh api repos/murilobreve/brevesotserv-client/actions/artifacts)
# Downloads into a fresh directory, then swaps it in as $BROWSER_TEST_RELEASE.
# Nothing from the download is ever run. Restart the web server afterwards
# (down.sh; up.sh).
set -eu
source "$(dirname "$0")/../env.sh"
REPO=murilobreve/brevesotserv-client
DEST="$BROWSER_TEST_RELEASE"
FILES="index.html otclient.js otclient.wasm otclient.data versao.txt"

if [ "${1:-}" = --verify ]; then
  echo "local build: $DEST"
  ok=1
  while read -r id name size; do
    case " $FILES " in *" $name "*) ;; *) continue;; esac
    if [ ! -f "$DEST/$name" ]; then echo "  $name: missing locally (release: $size bytes)"; ok=0; continue; fi
    have=$(stat -c %s "$DEST/$name")
    if [ "$have" = "$size" ]; then echo "  $name: $size bytes, same size as the release"; else echo "  $name: local $have bytes, release $size bytes"; ok=0; fi
    if [ "$name" = versao.txt ]; then
      remote=$(gh api -H 'Accept: application/octet-stream' "repos/$REPO/releases/assets/$id" | tr -d '\n')
      echo "  versao.txt: local $(tr -d '\n' < "$DEST/versao.txt"), release $remote"
      [ "$remote" = "$(tr -d '\n' < "$DEST/versao.txt")" ] || ok=0
    fi
  done < <(gh api "repos/$REPO/releases/tags/navegador" --jq '.assets[] | "\(.id) \(.name) \(.size)"')
  if [ "$ok" = 1 ]; then echo "the local build is the current release"; else echo "the local build differs from the release: run tools/fetch-release.sh"; exit 1; fi
  exit 0
fi

mkdir -p "$(dirname "$DEST")"
NEW="$DEST.new"; rm -rf "$NEW"; mkdir -p "$NEW"
df -h "$(dirname "$DEST")" | tail -1
if [ "${1:-release}" = artifact ]; then
  ZIP="$(dirname "$DEST")/artifact.zip"
  gh api "repos/$REPO/actions/artifacts/$2/zip" > "$ZIP"
  python3 -I -c "import zipfile,sys; z=zipfile.ZipFile(sys.argv[1]); [z.extract(n, sys.argv[2]) for n in z.namelist() if n in sys.argv[3].split()]" "$ZIP" "$NEW" "$FILES"
  rm -f "$ZIP"
else
  gh api "repos/$REPO/releases/tags/navegador" --jq '.assets[] | "\(.id) \(.name)"' | while read -r id name; do
    case " $FILES " in *" $name "*)
      gh api -H 'Accept: application/octet-stream' "repos/$REPO/releases/assets/$id" > "$NEW/$name";;
    esac
  done
fi
for f in index.html otclient.js otclient.wasm otclient.data; do [ -s "$NEW/$f" ] || { echo "missing $f"; exit 1; }; done
rm -rf "$DEST.old"; [ -d "$DEST" ] && mv "$DEST" "$DEST.old"
mv "$NEW" "$DEST"; rm -rf "$DEST.old"
echo "build of commit $(cat "$DEST/versao.txt" 2>/dev/null)"; ls -la "$DEST"
