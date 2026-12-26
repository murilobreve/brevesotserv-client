# Browser-client test environment (local only)

> **This never contacts production, and it must never be pointed at it.** Everything runs on 127.0.0.1: the page, `login.php`, the WebSocket bridge, the game server, and a local test database. The scripts refuse a database host other than 127.0.0.1/localhost. The browser is fenced off from every other host (see "Network guard"). Do not change any of that to reach mythosot.com.br or its server.

Use it to **see** a UI change in the real browser client before shipping it. It runs the real browser build of the Mythos client (OTClient compiled to WebAssembly) in headless Chromium against the local Canary server. It logs a character in and takes screenshots. Lua modules come from the client checkout, so you see your changes without recompiling the WebAssembly binary.

Everything is on 127.0.0.1, and nothing reaches production (see "Network guard").

```
cd tools/browser-test
node shot.js --wait 8 --out out/mine.png    # the first run also does ./setup.sh (see below)
```

That writes `out/mine.png` (the whole 1280x800 screen) and `out/mine-crop2x.png` (360x260 around your character, enlarged 2x with nearest-neighbour).

## First run

`./setup.sh` runs automatically from `up.sh` and `shot.js`, and is idempotent. It:
- checks the tools: node with the `playwright` package and its Chromium, python3, openssl, mysql, ss, curl. It also checks for a built `canary` and the bridge `tools/deploy/ponte-navegador.py` in the server repo.
- makes a self-signed certificate for the bridge in `certs/`.
- downloads the release build into `downloads/release/` with `tools/fetch-release.sh` (about 160 MB, needs `gh`), unless `$BROWSER_TEST_RELEASE` already holds one.
- starts MariaDB if it is not running and loads `test-accounts.sql` into the **local** database. That creates the accounts `bot41@test.com` and `bot42@test.com` (password `bot12345`) with the characters "Bot 41a" and "Bot 42a" if they are missing.

Downloads, certificates, logs and screenshots stay out of git (`.gitignore`).

### Settings (`env.sh`, all overridable from the environment)

| Variable | Default | What it is |
|---|---|---|
| `CLIENT_REPO` | two levels above this directory | The checkout whose modules are overlaid. |
| `SERVER_REPO` | `../brevesotserv` next to the client checkout | Holds `canary`, `config.lua`, `tools/deploy/ponte-navegador.py` and `tools/qa/bot.py`. |
| `BROWSER_TEST_RELEASE` | `downloads/release` | Directory holding a release build. Point it at an existing one to skip the download. |
| `WEB_PORT` | 80 | The page and `login.php`. |
| `GAME_PORT` | 7172 | Canary's game port. A canary already listening there is reused. |
| `BUDDY_HTTP` | 9991 | The buddy bot's control port. |
| `DB_HOST` / `DB_PORT` / `DB_NAME` / `DB_USER` / `DB_PASS` | 127.0.0.1 / 3306 / canary / canary / testpass123 | The local test database. Any host but 127.0.0.1/localhost is refused. |

The bridge port is fixed at 7180 because the client always connects to `wss://<page host>:7180` (`init.lua`, `Services.browserGamePort`).

## What is where

| Piece | What it is |
|---|---|
| `downloads/release/` | The `navegador` release: index.html, otclient.js/.wasm/.data (148 MB), versao.txt. It is an untrusted download: only served, never run outside the browser. Not in git. |
| `tools/serve.py` | Web server on **http://127.0.0.1:80**. It serves the build with COOP/COEP headers, a stand-in `/login.php` that answers from the local MariaDB, and the overlay and Lua endpoints (`/__qa/...`). |
| `$SERVER_REPO/tools/deploy/ponte-navegador.py` | The real WebSocket-to-TCP bridge, run unchanged. It listens on wss://127.0.0.1:7180 (with the self-signed cert in `certs/`) and connects to `GAME_PORT`. |
| `$SERVER_REPO/canary` | The game server, started from the server repo with its own `config.lua`. Its log goes to `logs/canary.log`. |
| `hook/mods/qa_hook/` | A mod added to every test page through the overlay. It polls `/__qa/cmd` and runs the Lua it gets. It does nothing unless the page origin is `http://127.0.0.1[:port]`. It is **not** part of the game's package (see "Nothing here ships"). |
| `env.sh`, `setup.sh`, `test-accounts.sql` | Settings, first-run setup, and the two test characters. |
| `shot.js` | The driver: log in, run Lua, take screenshots, log out. |
| `lua.js` | Runs Lua in a page that is open right now. |
| `play.js` | Plays by mouse and keyboard in a held page (`--cdp PORT`): click, key, type, shot. |
| `sess.sh` | A held page of its own for one character (own web and CDP ports), so several can play at once. |
| `first-files.js` | Writes `browser/first-files.txt` for `shot.js --first-files`. |
| `buddy.sh` | Puts a second character next to yours, as a protocol bot. |
| `up.sh` / `down.sh` | Start or reuse everything, and stop what this environment started. |
| `examples/` | `game_qa_banner`, a tiny new module, and `make-demo.sh`, which builds the demo overlay from the current checkout. |
| `tools/fetch-release.sh` | Downloads the build. `--verify` compares the local build with the release (sizes, versao.txt) without downloading. |
| `tools/guardtest.js` | Checks the network guard. |
| `tools/add-to-interface.sh` | Lists a new module in an overlay copy of `interface.otmod`. |

## Commands

```
./up.sh                     # MariaDB, canary (10 to 20 s to boot), bridge, web. Reuses whatever already listens on 7172 / 7180 / 80.
node shot.js [options]      # runs ./up.sh itself unless --no-up
./down.sh                   # stops web, bridge, buddy bot, and the canary only if up.sh started it. MariaDB stays up.
```

### shot.js options

| Option | Default | Meaning |
|---|---|---|
| `--char NAME` | `Bot 41a` | Character to play. The account is looked up in the local DB. |
| `--account EMAIL` / `--password P` | DB lookup / `bot12345` | Login credentials. |
| `--wait S` | 8 | Seconds in game before the first screenshot. |
| `--shots N --every S` | 1, 5 | Take N screenshots, S seconds apart. Files are `out-1.png`, `out-2.png` and so on. |
| `--out PATH` | `out/shot.png` | Full-screen PNG. The crop is written as `<name>-crop2x.png`. |
| `--eval "<lua>"` (repeatable), `--eval-file f.lua` | | Lua run in the client once in game, before the wait. Its `return` value is printed (tables as JSON). |
| `--before-login-eval "<lua>"` | | Lua run at the login screen, e.g. to set `g_settings`. |
| `--overlay DIR` (repeatable) | | Extra files on top of the package (see below). |
| `--no-repo` | | Plain release: leave out the checkout's changes. |
| `--buddy "Bot 42a"` | | Second character on the tile east of yours. `--keep-buddy` leaves it online. |
| `--lang pt\|en\|es\|de\|pl` | `pt` | Answers the first-start language window. |
| `--login-screen` | | Stop at the login screen and screenshot it. |
| `--keep-popups` | | Keep the first-login popups. Otherwise the news window, the "A barra Mythos" tour, the corner notice and the callouts over the Mythos bar (such as NOVAS RATES) are closed. Use it if your feature is one of them. |
| `--no-crop`, `--crop-size 360x260`, `--size 1280x800` | | Crop and viewport size. |
| `--cdp PORT` | | Open Chromium's debugging port on 127.0.0.1 so `play.js` can drive the held page. |
| `--hold S` | | Keep the page open S seconds after the screenshots, so `node lua.js` can poke it and `node snap.js out.png [n] [every ms]` can photograph it. |
| `--first-files` | | Rewrites `browser/first-files.txt` (what the package brings first) from the files this run read. See "The package". |
| `--light-mode off\|auto\|on` | `off` | The light mode (`src/framework/graphics/softgl.h`): the client draws with the processor, without WebGL. `auto` is what a player gets: this browser has no video card, so it is on. |
| `--cores 0,1`, `--no-card` | | A weak computer: the browser runs on these cores only, and puts the page together without a video card. Start it with `CHROMIUM_WEBGL_RENDERER=swiftshader` for the WebGL players without a card get. |
| `--browser-flag --x` (repeatable) | | One more flag for Chromium, e.g. `--disable-3d-apis` (no WebGL at all). |
| `--verbose` | | Print every client console line. They are also in `logs/client-console.log`. |
| `--timeout S` | 300 | Global deadline. |

Exit code 0 means the screenshots were written. When a step fails, the message names it and `<out>-failed.png` shows the screen at that moment.

## Seeing your changed modules (no WebAssembly rebuild)

How it works: `otclient.data` has the files in blocks (see "The package"), and `browserpackage.cpp` reads `/mythos-overlay` when it opens it: a file there takes the place of the one with the same path, and the ones named in `/mythos-overlay/.removed` are left out. A player's page never has that folder.

The web server injects `/__qa/overlay.js` before `otclient.js`. It adds a `Module.preRun` step that writes the overlay files there with `FS.writeFile`, and the list of packed files that the checkout no longer has. Only after that does `main()` start, so the client never sees the packed versions. No file in `otclient.data` or `otclient.js` changes. A build from before the blocks still works: its files are written over the unpacked ones.

The overlay is recomputed on every page load, from three sources (later ones win):

1. **The client checkout** (`$CLIENT_REPO`): every file in `modules/`, `data/`, `mods/`, `init.lua` and `config.ini` that differs from the packed copy or is not packed. What the build leaves out (`.ogg`, `.psd`, `.jpg`...) is skipped. **Just edit the repo and run shot.js again.** A clean checkout of the build's commit (`versao.txt`) gives an empty overlay. The build's pictures and fonts are smaller copies, so those are compared with that commit instead: when the checkout does not have it (`git fetch`), all of them go in the overlay and the page takes some seconds more.
2. **`--overlay DIR`**: DIR mirrors the package root, so `DIR/modules/game_x/x.lua` becomes `/modules/game_x/x.lua`. Use it for experiments outside the repo.
3. The `qa_hook` mod.

To see what the next page will receive: `curl -s http://127.0.0.1/__qa/overlay.list` (add `?overlay=/abs/dir` to include a directory). The page console also prints `[qa-overlay] deleted N, wrote M files: ...`.

**A new game module** loads only if it is listed under `load-later` in `modules/game_interface/interface.otmod`:
- In the repo, add it to the repo's interface.otmod. That file then differs and joins the overlay.
- In an overlay directory, run `tools/add-to-interface.sh DIR game_x`. It copies the repo's current interface.otmod into DIR with `game_x` added.

Demo:

```
examples/make-demo.sh                                   # writes out/demo-overlay from the current checkout
node shot.js --overlay out/demo-overlay --out out/overlay.png
```

The demo overlay holds the checkout's `game_journey/journey.lua` with its window title changed to "OVERLAY OK: titulo trocado". It also adds `game_qa_banner`, a yellow label over the map, listed in a copy of `interface.otmod`. It is generated each time, never committed, so it never carries a stale copy of a module.

Limit: the overlay changes Lua, OTUI, images and data only. **Lua that calls C++ newer than the build will fail.** `up.sh` warns when the checkout is ahead of `versao.txt`. To get a newer build, `tools/fetch-release.sh` downloads the current `navegador` release. `tools/fetch-release.sh artifact <id>` downloads a branch build's `navegador-teste` artifact; that path is untested. Triggering a build is not done from here.

## The package

`browser/pack.py` (see its first lines) cuts the files into blocks and `browser/loader.js`, pasted in index.html, brings them with range requests: the game opens after the first 9 MB, the rest comes while it runs, and every block is kept in the browser's IndexedDB (`mythos-data`) by its hash, so an update brings only the blocks that changed. To try a build of your own:

```
python3 ../../browser/pack.py --fast BUILD/bin /tmp/my-release   # --fast: nothing is compressed, some seconds
BROWSER_TEST_RELEASE=/tmp/my-release ./up.sh                     # after ./down.sh
```

`python3 -I tools/pkgtable.py DIR` lists the files of a build. In the page, `JSON.stringify(mythosData.stats)` says how much came from the site (`downloaded`), from the disk (`read`), and how many blocks the game asked for before they were here (`late`).

- **What the game does while a file is missing.** A picture is not drawn until it arrives (a window opens without it for a moment), a creature or an item appears when its sheet is here, a sound waits. Only a script, a layout or a font holds the game, and those are all in the start.
- **`browser/first-files.txt`** says which pictures and sheets come first. It is about speed only. When the login screen or the first minutes changed a lot, `node shot.js --first-files` writes it again (a character that stands where new ones start gives the best list).
- **Pictures are decoded when something first draws them** (`src/framework/graphics/latepicture.h`), so `g_textures.preload` does nothing in the browser.

## Running Lua in the client

- During a run: `--eval "<lua>"`, e.g. `--eval "modules.game_textmessage.displayGameMessage('oi') return g_app.getFps()"`.
- Interactively: `node shot.js --hold 600 &`, then, while it holds, `node lua.js "return g_game.getLocalPlayer():getPosition().x"` or `node lua.js -f test.lua`.

The code runs inside the game, in global scope (`loadstring` + `pcall`). Sandboxed modules are reachable as `modules.<name>`, and errors come back with a traceback. Each result takes about 0.3 s; the hook polls every 250 ms.

## Two characters on screen

```
node shot.js --char "Bot 41a" --buddy "Bot 42a" --out out/two.png
```

`buddy.sh` starts `tools/qa/bot.py` from the server repo for that one character. Its control port is 127.0.0.1:9991 and its control file is `logs/bots.control`, so it does not collide with a bot.py another engineer runs on 9990. It then teleports the bot with the server's local `/qaeval` talkaction: one tile east of where your character will appear, facing west. This happens before your character logs in, so the `/qaeval` line the bot says is not on your screen.

By hand:

```
./buddy.sh "Bot 42a" "Bot 41a"       # next to an online character
./buddy.sh "Bot 42a" 823,1335,7      # onto a tile
./buddy.sh --say "hello"
./buddy.sh --cmd "/turn?dir=s"       # any bot.py command (bot= is added); see bot.py's docstring
./buddy.sh --stop
```

The buddy must be a `Bot NNa` or `Bot NNb` character, because that is bot.py's naming and `/qaeval` only accepts names that match `Bot %d%d`.

**Characters.** `test-accounts.sql` creates **Bot 41a** and **Bot 42a**: level 50 knights at 822,1335,7. They exist so these runs do not take Bot 01a or Bot 02a, which other people's bots use. Two Canary instances may share this database, so never play the same character on both at once.

## Timing and frame rate

- From nothing running to the screenshot (canary boot included): about 43 s. Canary was online about 10 s after start here.
- Each run with the servers up:
  - page, package and overlay: 3 s
  - client start: 8 s
  - language window: 5 s
  - login and entering the game: 4 s
  - In game about 22 s after start. A run with one screenshot finishes in about 30 to 35 s.
- Rendering is software WebGL (SwiftShader, 4 cores). The client reports `g_app.getFps()` of **13 to 26 fps in game at 1280x800**, typically 17 to 19. One `page.screenshot` takes about 100 ms.
- A screenshot every 1 to 2 s is realistic. Animations are captured as they are, so there is no frame-exact timing; use several `--shots` to catch an effect.
- Every run uses a fresh browser profile. The client's settings (`/user` IndexedDB) and the kept blocks (`mythos-data`) start empty, so the language window and first-login popups appear each time; shot.js handles them.

## Network guard

The client takes every host from the page's origin (`init.lua`: `g_platform.getBrowserOrigin()`), so the page at http://127.0.0.1 uses:
- `http://127.0.0.1/login.php` for login and the status, event and boosted requests;
- `wss://127.0.0.1:7180` for the game. The release build always uses wss.

`mythosot.com.br` appears in the packaged Lua only in otmod `website:` lines and in a voice-rules link (opened on click). The voice relay URL comes from the server, and the local server has none set (`/etc/mythos/voz.url` does not exist).

shot.js adds three layers on top:
1. `--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost`: no other name resolves.
2. `--proxy-server=http://127.0.0.1:9` with a bypass only for 127.0.0.1 and localhost: IP literals and WebSockets to anywhere else go to a dead port.
3. A Playwright `context.route` that allows only 127.0.0.1 and localhost. It also sees requests from the game's worker threads, such as login.php. Anything else is aborted and logged to `logs/blocked.log`. Non-local WebSockets are logged there too.

Each run ends with "no request to a non-local host was attempted" or with the list of what was blocked. `node tools/guardtest.js` checks these layers using reserved addresses only (`.invalid`, 192.0.2.1).

## Known limits

- The login is a stand-in (`serve.py`, `login()`), not MyAAC: it checks sha1(password) and lists the account's characters. Other `/plugins/brevesot/*.php` endpoints answer 404 (vip-status, patches: harmless) or are stubbed (crash.php is logged to `logs/crash-reports.log`; `/?mv=1` returns `{}`).
- Sounds: Tibia's `.ogg` effects are not in the package, so a few "unable to open /data/sounds/..." errors in the console are normal.
- A character created by `setup.sh` gets a one-time server message ("[Marco do level 50] ...") over the map on its first login. Later runs do not.
- The crop assumes your character is at the centre of the map widget, which it is unless the camera is detached.
- Port 80 is used so the client's status requests, which ignore the port, reach the same server. Set `WEB_PORT=8780` for another port; login still works, status requests do not.
- The release is fetched whole (about 160 MB).
- The server must have the local QA talkaction `/qaeval` (`data/scripts/talkactions/zz_qa_eval_tmp.lua`, git-excluded) for `--buddy` to move the bot. Without it the buddy logs in where it last stood.

## Nothing here ships

The game's packages take only fixed paths:
- the browser build: `init.lua`, `config.ini`, `data`, `mods` and `modules` (`collect()` in `browser/pack.py`, used by `.github/workflows/navegador.yml`);
- the Windows package: `tools/empacotar-cliente.ps1` copies `data`, `modules`, `mods`, `init.lua`, `config.ini`, `servidor.ini` and `cacert.pem` next to the exe. `montar-instalador.ps1` and `publicar-atualizacao.ps1` take that folder.

`tools/` is in none of them, so the `qa_hook` mod lives at `tools/browser-test/hook/mods/qa_hook`, never in the repo's `mods/`. The release's file table (`tools/pkgtable.py`) lists only `/data`, `/modules`, `/mods`, `/init.lua` and `/config.ini`, with nothing named `qa_hook`.

## Stopping everything

```
./down.sh            # stops web, bridge, buddy bot, and canary if up.sh started it (it logs players out on SIGTERM)
```

shot.js itself always logs the character out (`g_game.safeLogout`) and closes Chromium, including on Ctrl-C or SIGTERM. MariaDB is left running, because other people use it.
