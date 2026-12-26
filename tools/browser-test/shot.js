#!/usr/bin/env node
// Drive the real browser client (WebAssembly build) in headless Chromium
// against the LOCAL game server and take screenshots. See README.md.
//
//   node shot.js [--char "Bot 41a"] [--account bot41@test.com] [--password bot12345]
//                [--wait 8] [--out out/shot.png] [--shots 1] [--every 5]
//                [--eval "<lua>"]... [--eval-file f.lua]... [--before-login-eval "<lua>"]
//                [--overlay DIR]... [--no-repo] [--lang pt|en|es|de|pl]
//                [--login-screen] [--keep-popups] [--size 1280x800] [--no-crop] [--crop-size 360x260]
//                [--buddy "Bot 42a"] [--keep-buddy] [--hold SECONDS] [--cdp PORT] [--no-up] [--timeout 300] [--verbose]
//                [--first-files]   (rewrites browser/first-files.txt from what this run read)
//                [--light-mode off|auto|on]   (the client drawing without the card; off unless asked)
//                [--cores 0,1] [--no-card] [--browser-flag --x]...   (a weak computer: these cores only, no video card)
//
// Exit code 0 = screenshots written; non-zero = a step failed (the message says which).
'use strict';
const { chromium } = require('playwright');
const { execFileSync, spawn } = require('child_process');
const fs = require('fs');
const path = require('path');
const http = require('http');

const ENV = __dirname;
const WEB = Number(process.env.WEB_PORT || 80);
const ORIGIN = `http://127.0.0.1${WEB === 80 ? '' : ':' + WEB}`;

// While --hold keeps the page open, `node snap.js out.png [n] [every ms]`
// writes logs/snap.json and this takes the pictures.
async function hold(page) {
  const order = path.join(ENV, 'logs', 'snap.json');
  const end = Date.now() + A.hold * 1000;
  while (Date.now() < end) {
    if (!fs.existsSync(order)) { await sleep(60); continue; }
    const { out, n, every } = JSON.parse(fs.readFileSync(order, 'utf8'));
    for (let i = 1; i <= n; i++) {
      const at = Date.now();
      await page.screenshot({ path: n > 1 ? out.replace(/\.png$/, `-${i}.png`) : out });
      await sleep(Math.max(0, every - (Date.now() - at)));
    }
    fs.unlinkSync(order);
  }
}

// ------------------------------------------------------------------ args
function parseArgs(argv) {
  const a = { char: 'Bot 41a', account: '', password: 'bot12345', wait: 8, out: path.join(ENV, 'out', 'shot.png'),
    shots: 1, every: 5, evals: [], preEvals: [], overlay: [], repo: true, lang: 'pt', loginScreen: false,
    size: '1280x800', crop: true, cropSize: '360x260', buddy: '', keepBuddy: false, up: true, timeout: 300, verbose: false, hold: 0, cdp: 0, keepPopups: false, firstFiles: false, light: 'off', cores: '', noCard: false, flags: [] };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i], v = () => argv[++i];
    switch (k) {
      case '--char': a.char = v(); break;
      case '--account': a.account = v(); break;
      case '--password': a.password = v(); break;
      case '--wait': a.wait = Number(v()); break;
      case '--out': a.out = path.resolve(v()); break;
      case '--shots': a.shots = Number(v()); break;
      case '--every': a.every = Number(v()); break;
      case '--eval': a.evals.push(v()); break;
      case '--eval-file': a.evals.push(fs.readFileSync(v(), 'utf8')); break;
      case '--before-login-eval': a.preEvals.push(v()); break;
      case '--overlay': a.overlay.push(path.resolve(v())); break;
      case '--no-repo': a.repo = false; break;
      case '--lang': a.lang = v(); break;
      case '--login-screen': a.loginScreen = true; break;
      case '--size': a.size = v(); break;
      case '--no-crop': a.crop = false; break;
      case '--crop-size': a.cropSize = v(); break;
      case '--buddy': a.buddy = v(); break;
      case '--keep-buddy': a.keepBuddy = true; break;
      case '--no-up': a.up = false; break;
      case '--timeout': a.timeout = Number(v()); break;
      case '--keep-popups': a.keepPopups = true; break;
      case '--first-files': a.firstFiles = true; a.lang = 'en'; break;
      case '--hold': a.hold = Number(v()); break;
      case '--cdp': a.cdp = Number(v()); break; // a DevTools port for play.js
      case '--light-mode': a.light = v(); break;
      case '--cores': a.cores = v(); break;
      case '--no-card': a.noCard = true; break;
      case '--browser-flag': a.flags.push(v()); break;
      case '--verbose': case '-v': a.verbose = true; break;
      case '--help': case '-h':
        console.log(fs.readFileSync(__filename, 'utf8').split('\n').slice(1, 15).join('\n').replace(/^\/\/ ?/gm, ''));
        process.exit(0);
      default: console.error('unknown argument ' + k); process.exit(2);
    }
  }
  return a;
}
const A = parseArgs(process.argv);
const [VW, VH] = A.size.split('x').map(Number);
const [CW, CH] = A.cropSize.split('x').map(Number);
const T0 = Date.now();
const log = (...m) => console.log(`[${((Date.now() - T0) / 1000).toFixed(1).padStart(6)}s]`, ...m);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const BLOCKED_LOG = path.join(ENV, 'logs', 'blocked.log');
const blocked = [];
const localPaths = new Set();

// ------------------------------------------------------------------ helpers
function post(p, body, timeoutMs) {
  return new Promise((resolve, reject) => {
    const data = Buffer.from(JSON.stringify(body));
    const req = http.request({ host: '127.0.0.1', port: WEB, path: p, method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Content-Length': data.length }, timeout: timeoutMs },
    (res) => { let b = ''; res.on('data', (c) => (b += c)); res.on('end', () => { try { resolve(JSON.parse(b)); } catch (e) { reject(new Error(b)); } }); });
    req.on('error', reject);
    req.on('timeout', () => req.destroy(new Error('timeout')));
    req.end(data);
  });
}
// run Lua inside the client (through the qa_hook mod); returns {ok, result}
async function lua(code, timeout = 15) {
  return post('/__qa/eval', { code, timeout }, (timeout + 5) * 1000);
}
async function luaOk(code, timeout) {
  const r = await lua(code, timeout);
  if (!r.ok) throw new Error('Lua failed: ' + r.result + '\n--- code:\n' + code);
  return r.result;
}
async function until(what, fn, seconds, stepMs = 1000) {
  const end = Date.now() + seconds * 1000;
  let last;
  while (Date.now() < end) {
    try { last = await fn(); if (last) return last; } catch (e) { last = e.message; }
    await sleep(stepMs);
  }
  throw new Error(`timed out (${seconds}s) waiting for ${what}; last: ${String(last).slice(0, 300)}`);
}
function mysql(sql) {
  const e = process.env;
  const host = e.DB_HOST || '127.0.0.1';
  if (host !== '127.0.0.1' && host !== 'localhost') throw new Error(`refusing: DB_HOST=${host} is not 127.0.0.1/localhost`);
  return execFileSync('mysql', [`-h${host}`, `-P${e.DB_PORT || 3306}`, `-u${e.DB_USER || 'canary'}`, `-p${e.DB_PASS || 'testpass123'}`,
    e.DB_NAME || 'canary', '-N', '-B', '-e', sql], { encoding: 'utf8' }).trim();
}
// hides what a first login shows over the map (news window, the corner
// notice, the chip at its bottom left); --keep-popups skips it
const CALM_LUA = `
  local bp = modules.game_brevespanel
  if bp then pcall(bp.hideNews) pcall(bp.hideNotice) end
  local n = 0
  local function walk(w) for _, c in ipairs(w:getChildren()) do
    local s = c:getStyleName()
    if s == 'BrevesCallout' then
      local b = c:recursiveGetChildById('closeButton')
      if b and b.onClick then pcall(b.onClick, b) else c:hide() end
      n = n + 1
    else walk(c) end
  end end
  walk(rootWidget) return n`;
const luaStr = (s) => JSON.stringify(String(s)); // JSON string literal is a valid Lua string for plain text

async function upscale2x(browser, pngPath, outPath) {
  // nearest-neighbour 2x in a blank local page (no network)
  const ctx = await browser.newContext({ viewport: { width: 100, height: 100 } });
  const pg = await ctx.newPage();
  const b64 = fs.readFileSync(pngPath).toString('base64');
  const out = await pg.evaluate(async (src) => {
    const img = new Image(); img.src = src; await img.decode();
    const c = document.createElement('canvas'); c.width = img.width * 2; c.height = img.height * 2;
    const g = c.getContext('2d'); g.imageSmoothingEnabled = false; g.drawImage(img, 0, 0, c.width, c.height);
    return c.toDataURL('image/png');
  }, 'data:image/png;base64,' + b64);
  fs.writeFileSync(outPath, Buffer.from(out.split(',')[1], 'base64'));
  await ctx.close();
}

// ------------------------------------------------------------------ main
(async () => {
  fs.mkdirSync(path.dirname(A.out), { recursive: true });
  fs.mkdirSync(path.join(ENV, 'logs'), { recursive: true });
  if (A.up) execFileSync(path.join(ENV, 'up.sh'), { stdio: 'inherit' });

  // the account: given, or the one that owns the character in the local database
  let account = A.account;
  if (!A.loginScreen && !account) {
    account = mysql(`SELECT a.email FROM accounts a JOIN players p ON p.account_id=a.id WHERE p.name='${A.char.replace(/'/g, '')}'`);
    if (!account) throw new Error(`character "${A.char}" not found in the local database`);
  }

  // the browser is born on these cores only (it inherits them), so the page and
  // SwiftShader count that many; the servers started above keep all of them
  if (A.cores) execFileSync('taskset', ['-a', '-p', '-c', A.cores, String(process.pid)]);
  // --no-card: only the game's WebGL is drawn by SwiftShader, and the page is put
  // together by the browser's software path, as on a computer with no video card
  const graphics = [...(A.noCard ? ['--disable-gpu', '--enable-unsafe-swiftshader']
    : ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']), ...A.flags];
  const browser = await chromium.launch({
    args: [...(A.cdp ? [`--remote-debugging-port=${A.cdp}`] : []), ...graphics,
      '--ignore-certificate-errors',
      // nothing but this machine: every other host name resolves to nothing,
      // and anything else (an IP literal, a WebSocket) goes to a dead proxy
      '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost',
      '--proxy-server=http://127.0.0.1:9', '--proxy-bypass-list=127.0.0.1;localhost',
      '--window-size=1280,800', '--no-first-run', '--disable-background-networking', '--disable-component-update', '--disable-sync',
      '--disable-default-apps', '--disable-domain-reliability', '--metrics-recording-only'],
  });
  let page;
  let cleaned = false;
  async function cleanup() {
    if (cleaned) return; cleaned = true;
    try {
      if (page && !A.loginScreen) {
        await lua('if g_game.isOnline() then g_game.safeLogout() end return true', 5).catch(() => {});
        await sleep(1500);
      }
    } catch (e) {}
    await browser.close().catch(() => {});
    if (blocked.length) log(`BLOCKED ${blocked.length} request(s) to non-local hosts (see ${BLOCKED_LOG})`);
    else log('no request to a non-local host was attempted');
    if (A.verbose) log('local requests seen by the route guard:', [...localPaths].filter((p) => !p.includes('__qa/cmd') && !p.includes('__qa/result')).join(', '));
  }
  for (const sig of ['SIGINT', 'SIGTERM']) process.on(sig, async () => { log('got ' + sig + ': logging out and closing'); await cleanup(); process.exit(130); });
  const watchdog = setTimeout(async () => { log(`global timeout ${A.timeout}s`); await cleanup(); process.exit(3); }, A.timeout * 1000);

  try {
    const ctx = await browser.newContext({ viewport: { width: VW, height: VH }, ignoreHTTPSErrors: true });
    // second safety net: only 127.0.0.1 / localhost; anything else is logged and aborted
    await ctx.route('**/*', (route) => {
      const url = route.request().url();
      let host = '';
      try { host = new URL(url).hostname; } catch (e) {}
      if (host === '127.0.0.1' || host === 'localhost' || url.startsWith('data:') || url.startsWith('blob:')) {
        localPaths.add(route.request().method() + ' ' + url.replace(/^https?:\/\/[^/]+/, '').replace(/\?.*/, ''));
        return route.continue();
      }
      blocked.push(url);
      fs.appendFileSync(BLOCKED_LOG, `${new Date().toISOString()} ${route.request().method()} ${url}\n`);
      log('BLOCKED non-local request:', url);
      return route.abort('blockedbyclient');
    });
    page = await ctx.newPage();
    page.on('websocket', (ws) => {
      const u = new URL(ws.url());
      if (u.hostname !== '127.0.0.1' && u.hostname !== 'localhost') {
        blocked.push(ws.url());
        fs.appendFileSync(BLOCKED_LOG, `${new Date().toISOString()} WEBSOCKET ${ws.url()}\n`);
        log('NON-LOCAL WEBSOCKET attempted (no route: the proxy/DNS rules refuse it):', ws.url());
      } else if (A.verbose) log('websocket', ws.url());
    });
    const clientLog = fs.createWriteStream(path.join(ENV, 'logs', 'client-console.log'));
    page.on('console', (m) => {
      const t = m.text();
      if (/^status: Downloading data|^monitor run deps/.test(t)) return;
      // eslint-disable-next-line no-control-regex
      const clean = t.replace(/\x1b\[[0-9;]*m/g, '');
      clientLog.write(clean + '\n');
      if (A.verbose || /error|warning|Lua|qa-overlay|qa_hook/i.test(clean)) log('[client]', clean.slice(0, 400));
    });
    page.on('pageerror', (e) => log('[pageerror]', e.message));
    // the client names every file of the package it reads (browserpackage.cpp)
    if (A.firstFiles) await page.addInitScript(() => { window.mythosTrace = []; });
    // this browser has no video card: by itself the page would open the game in
    // its light mode, which is not what most players see
    await page.addInitScript((choice) => {
      try { if (localStorage.getItem('mythos-light-mode') === null) localStorage.setItem('mythos-light-mode', choice); } catch (e) {}
    }, { auto: 0, on: 1 }[A.light] ?? 2);

    const q = new URLSearchParams();
    if (!A.repo) q.set('repo', '0');
    if (A.overlay.length) q.set('overlay', A.overlay.join(','));
    const url = `${ORIGIN}/index.html${q.toString() ? '?' + q : ''}`;
    log('open', url);
    await page.goto(url);
    await page.waitForSelector('#splash.ready', { timeout: 180000 });
    log('package loaded; overlay files written:', await page.evaluate(() => window.__qaOverlayApplied));
    await page.evaluate(() => { try { closeSlowNotice(); } catch (e) {} startGame(); });

    await until('the client (qa_hook answering)', async () => (await lua('return 1', 3)).ok, 120, 500);
    log('client running');

    // language: the first start asks; pick it (this reloads the modules)
    // language: the first start shows the language window; pick one (a
    // language other than the current one reloads every module)
    const LW = `local w = modules.client_locales.localesWindow return w ~= nil and not w:isDestroyed()`;
    const hasWindow = await until('the language window', async () => (await lua(LW, 3)).result === 'true', 8, 500).catch(() => false);
    if (hasWindow) {
      const cur = await luaOk(`return tostring(g_settings.get('locale'))`);
      await lua(`scheduleEvent(function() modules.client_locales.selectFirstLocale(${luaStr(A.lang)}) end, 50) return true`);
      await sleep(1500);
      if (cur !== A.lang) await sleep(3000);
      await until('the login window after choosing the language', async () => (await lua(`return EnterGame ~= nil and rootWidget:recursiveGetChildById('accountNameTextEdit') ~= nil and (modules.client_locales.localesWindow == nil or modules.client_locales.localesWindow:isDestroyed())`, 3)).result === 'true', 90, 1000);
      log('language set:', A.lang);
    }
    // first-login popups come from the fresh browser profile: off unless --keep-popups
    if (!A.keepPopups) await lua(`g_settings.set('breves_news_version', 1000000) g_settings.set('mythos_menu_opened', true) return true`);
    for (const code of A.preEvals) log('before-login eval ->', JSON.stringify(await lua(code, 30)));
    if (A.firstFiles) await sleep(3000);
    const startFiles = A.firstFiles ? await page.evaluate(() => window.mythosTrace.slice()) : [];

    if (A.loginScreen) {
      await sleep(A.wait * 1000);
      await page.screenshot({ path: A.out });
      log('login screen ->', A.out);
      if (A.hold) { log(`holding the page open ${A.hold}s (node lua.js "<lua>" works now)`); await hold(page); }
      return;
    }

    // the buddy goes first, onto the tile east of where the character will
    // appear (so its /qaeval line is said before the character is there)
    let buddy = null;
    if (A.buddy) {
      const [x, y, z] = mysql(`SELECT posx, posy, posz FROM players WHERE name='${A.char.replace(/'/g, '')}'`).split(/\s+/).map(Number);
      buddy = await startBuddy(A.buddy, `${x + 1},${y},${z}`);
    }

    // log in: fill the login window and press its button (EnterGame.doLogin)
    await luaOk(`
      local a = rootWidget:recursiveGetChildById('accountNameTextEdit')
      local p = rootWidget:recursiveGetChildById('accountPasswordTextEdit')
      a:setText(${luaStr(account)}) p:setText(${luaStr(A.password)})
      EnterGame.doLogin() return true`);
    log('login sent for', account);
    await until('the character list', async () => {
      const r = await lua(`if G.characters and #G.characters > 0 then local n = {} for _, c in ipairs(G.characters) do n[#n+1] = c.name end return table.concat(n, ', ') end
        local m = rootWidget:recursiveGetChildById('messageBox') or nil return nil`, 3);
      return r.ok && r.result !== 'nil' ? r.result : false;
    }, 60, 1000).then((names) => log('characters:', names));
    await luaOk(`return CharacterList.loginAs(${luaStr(A.char)})`);
    const pos = await until('the game (online, the local player on the map)', async () => {
      const r = await lua(`local p = g_game.isOnline() and g_game.getLocalPlayer() local q = p and p:getPosition() if q and q.x ~= 65535 then return q.x .. ',' .. q.y .. ',' .. q.z end return false`, 3);
      return r.ok && r.result !== 'false' ? r.result : false;
    }, 90, 1000);
    log(`in game as ${A.char} at ${pos}`);

    if (!A.keepPopups) {
      await sleep(2500);
      const n = await luaOk(CALM_LUA).catch((e) => e.message);
      if (A.verbose) log('popups hidden:', n);
    }

    if (A.firstFiles) {
      // a square of steps, for the sheets around, and the usual windows
      for (let i = 0; i < 60; i++) { await lua(`g_game.walk(${['North', 'East', 'South', 'West'][Math.floor(i / 15)]}) return true`, 5); await sleep(150); }
      for (const w of ['game_battle.show', 'game_skills.show', 'game_viplist.show', 'game_brevespanel.toggle']) { await lua(`pcall(modules.${w}) return true`, 5); await sleep(700); }
      await sleep(2000);
      const all = await page.evaluate(() => window.mythosTrace.slice());
      const file = require('./first-files.js').write({ start: startFiles, game: all.slice(startFiles.length) });
      log(`${startFiles.length} files read until the login screen, ${all.length - startFiles.length} after it -> ${file}`);
    }

    for (const code of A.evals) {
      const r = await lua(code, 30);
      log('eval ->', r.ok ? 'ok' : 'ERROR', String(r.result).slice(0, 2000));
    }

    await sleep(A.wait * 1000);
    const ext = path.extname(A.out) || '.png';
    const base = A.out.slice(0, A.out.length - ext.length);
    for (let i = 1; i <= A.shots; i++) {
      const suffix = A.shots > 1 ? `-${i}` : '';
      const full = `${base}${suffix}${ext}`;
      if (!A.keepPopups) {
        const r = await lua(CALM_LUA, 5).catch((e) => ({ ok: false, result: e.message }));
        if (A.verbose || !r.ok) log('popups closed before the shot:', r.ok ? r.result : 'ERROR ' + r.result);
        await sleep(400);
      }
      const ts = Date.now();
      await page.screenshot({ path: full });
      const shotMs = Date.now() - ts;
      const fps = await luaOk('return g_app.getFps()').catch(() => '?');
      let msg = `shot ${i}/${A.shots} -> ${full}  (client fps ${fps}, screenshot took ${shotMs} ms)`;
      if (A.crop) {
        // the local player stands at the centre of the map widget
        const r = JSON.parse(await luaOk(`local m = modules.game_interface.getMapPanel() local r = m:getRect() return json.encode({x=r.x, y=r.y, w=r.width, h=r.height})`));
        const cx = r.x + r.w / 2, cy = r.y + r.h / 2;
        const clip = { x: Math.max(0, Math.round(cx - CW / 2)), y: Math.max(0, Math.round(cy - CH / 2)), width: CW, height: CH };
        clip.width = Math.min(clip.width, VW - clip.x); clip.height = Math.min(clip.height, VH - clip.y);
        const tmp = `${base}${suffix}-crop1x${ext}`;
        await page.screenshot({ path: tmp, clip });
        const crop = `${base}${suffix}-crop2x${ext}`;
        await upscale2x(browser, tmp, crop);
        fs.unlinkSync(tmp);
        msg += `, crop 2x -> ${crop}`;
      }
      log(msg);
      if (i < A.shots) await sleep(A.every * 1000);
    }
    if (A.hold) { log(`holding the page open ${A.hold}s (node lua.js "<lua>" works now)`); await hold(page); }
    if (buddy && !A.keepBuddy) await buddy.stop();
  } catch (e) {
    log('FAILED:', e.message);
    try { if (page) await page.screenshot({ path: A.out.replace(/(\.png)?$/, '-failed.png') }); log('screen at failure ->', A.out.replace(/(\.png)?$/, '-failed.png')); } catch (e2) {}
    process.exitCode = 1;
  } finally {
    clearTimeout(watchdog);
    await cleanup();
  }
})();

// ------------------------------------------------------------------ buddy (a second character next to yours)
async function startBuddy(name, nextTo) {
  const res = await new Promise((resolve) => {
    const p = spawn(path.join(ENV, 'buddy.sh'), [name, nextTo], { stdio: ['ignore', 'pipe', 'pipe'] });
    let out = '';
    p.stdout.on('data', (d) => (out += d)); p.stderr.on('data', (d) => (out += d));
    p.on('exit', (code) => resolve({ code, out }));
  });
  log('buddy:', res.out.trim().split('\n').slice(-3).join(' | '));
  if (res.code !== 0) throw new Error('buddy.sh failed');
  return { stop: async () => { try { execFileSync(path.join(ENV, 'buddy.sh'), ['--stop']); } catch (e) {} } };
}
