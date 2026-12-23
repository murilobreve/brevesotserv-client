#!/usr/bin/env node
// Pictures of the client page that is open right now (shot.js --hold N):
//   node snap.js out/a.png            one picture
//   node snap.js out/a.png 10 200     ten, one every 200 ms (a-1.png ...)
const fs = require('fs'), path = require('path');
const [out, n, every] = process.argv.slice(2);
if (!out) { console.error('usage: node snap.js out.png [n] [every ms]'); process.exit(2); }
const order = path.join(__dirname, 'logs', 'snap.json');
fs.writeFileSync(order + '.tmp', JSON.stringify({ out: path.resolve(out), n: Number(n) || 1, every: Number(every) || 200 }));
fs.renameSync(order + '.tmp', order);
const end = Date.now() + 5000 + (Number(n) || 1) * ((Number(every) || 200) + 400);
const timer = setInterval(() => {
  if (!fs.existsSync(order)) { clearInterval(timer); console.log('ok'); process.exit(0); }
  if (Date.now() > end) { fs.unlinkSync(order); console.error('no page is held open (shot.js --hold N)'); process.exit(1); }
}, 50);
