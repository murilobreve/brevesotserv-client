// Checks the network guard shot.js uses, with reserved names only
// (RFC 2606 .invalid, RFC 5737 TEST-NET-1): node tools/guardtest.js
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch({ args: ['--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost',
    '--proxy-server=http://127.0.0.1:9', '--proxy-bypass-list=127.0.0.1;localhost'] });
  const ctx = await browser.newContext();
  const seen = [];
  await ctx.route('**/*', (r) => { const h = new URL(r.request().url()).hostname;
    if (h === '127.0.0.1' || h === 'localhost') return r.continue(); seen.push(r.request().url()); return r.abort(); });
  const page = await ctx.newPage();
  await page.goto(`http://127.0.0.1:${process.env.WEB_PORT || 80}/__qa/ping`);
  const res = await page.evaluate(async () => {
    const out = {};
    for (const u of ['http://guard-test.invalid/x', 'http://192.0.2.1/x', 'https://192.0.2.1/x']) {
      try { await fetch(u, { mode: 'no-cors' }); out[u] = 'REACHED'; } catch (e) { out[u] = 'blocked: ' + e.message; }
    }
    out.ws = await new Promise((res) => { const w = new WebSocket('wss://192.0.2.1:7180/'); w.onopen = () => res('REACHED'); w.onerror = () => res('blocked (error event)'); setTimeout(() => res('no answer in 5 s'), 5000); });
    out.local = (await (await fetch('/__qa/ping')).json()).ok;
    return out;
  });
  console.log(JSON.stringify(res, null, 1));
  console.log('route-intercepted (logged as blocked):', seen);
  await browser.close();
})();
