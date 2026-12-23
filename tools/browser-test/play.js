#!/usr/bin/env node
// Plays, as a person would, in a page that shot.js holds open (--hold S --cdp PORT):
//   node play.js PORT click 640,300  rclick 10,10  move 300,200  wheel 640,300,-3
//                     key Enter  key Control+KeyB  type "hello"  wait 1.5  shot out/a.png
// Steps run in order; keys are Playwright's names (ArrowUp, F1, Escape, Shift+...).
// "hold ArrowLeft,2" keeps a key down for 2 seconds. Local only: it refuses any
// page that is not http://127.0.0.1.
const { chromium } = require('playwright');
(async () => {
  const [port, ...steps] = process.argv.slice(2);
  if (!/^\d+$/.test(port || '') || !steps.length) { console.error('usage: node play.js PORT <step> <value> ...'); process.exit(2); }
  const browser = await chromium.connectOverCDP(`http://127.0.0.1:${port}`);
  const page = browser.contexts()[0].pages()[0];
  if (!/^http:\/\/127\.0\.0\.1(:\d+)?\//.test(page.url())) throw new Error('not the local page: ' + page.url());
  // (a second connection drops shot.js's screen size)
  await page.setViewportSize({ width: 1280, height: 800 });
  const sleep = (s) => new Promise((r) => setTimeout(r, s * 1000));
  const at = (v) => v.split(',').map(Number);
  for (let i = 0; i < steps.length; i += 2) {
    const [what, v = ''] = [steps[i], steps[i + 1]];
    if (what === 'click' || what === 'rclick' || what === 'dclick') {
      const [x, y] = at(v);
      await page.mouse.move(x, y); await sleep(0.15);
      const button = what === 'rclick' ? 'right' : 'left';
      for (let n = 0; n < (what === 'dclick' ? 2 : 1); n++) { await page.mouse.down({ button }); await sleep(0.06); await page.mouse.up({ button }); await sleep(0.06); }
    } else if (what === 'move') { const [x, y] = at(v); await page.mouse.move(x, y, { steps: 4 }); }
    else if (what === 'wheel') { const [x, y, n] = at(v); await page.mouse.move(x, y); for (let k = 0; k < Math.abs(n); k++) { await page.mouse.wheel(0, 100 * Math.sign(n)); await sleep(0.05); } }
    else if (what === 'key') await page.keyboard.press(v, { delay: 60 });
    else if (what === 'hold') { const [k, s] = v.split(','); await page.keyboard.down(k); await sleep(Number(s)); await page.keyboard.up(k); }
    else if (what === 'type') await page.keyboard.type(v, { delay: 30 });
    else if (what === 'wait') await sleep(Number(v));
    else if (what === 'shot') { await sleep(0.4); await page.screenshot({ path: v }); console.log(v); }
    else throw new Error('unknown step ' + what);
    await sleep(0.12);
  }
  process.exit(0);
})().catch((e) => { console.error(e.message); process.exit(1); });
