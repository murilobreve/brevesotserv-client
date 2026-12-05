#!/usr/bin/env node
// Run Lua in the client page that is open right now (shot.js --hold N, or a
// page you opened yourself at http://127.0.0.1/): node lua.js "return g_app.getFps()"
//   node lua.js -f file.lua      node lua.js --timeout 30 "<lua>"
const fs = require('fs'), http = require('http');
let code = '', timeout = 15;
const a = process.argv.slice(2);
for (let i = 0; i < a.length; i++) {
  if (a[i] === '-f') code = fs.readFileSync(a[++i], 'utf8');
  else if (a[i] === '--timeout') timeout = Number(a[++i]);
  else code = a[i];
}
if (!code) { console.error('usage: node lua.js "<lua>" | -f file.lua'); process.exit(2); }
const port = Number(process.env.WEB_PORT || 80);
const data = Buffer.from(JSON.stringify({ code, timeout }));
const req = http.request({ host: '127.0.0.1', port, path: '/__qa/eval', method: 'POST',
  headers: { 'Content-Type': 'application/json', 'Content-Length': data.length } }, (res) => {
  let b = ''; res.on('data', (c) => (b += c));
  res.on('end', () => { const r = JSON.parse(b); console.log(r.result); process.exit(r.ok ? 0 : 1); });
});
req.on('error', (e) => { console.error(e.message); process.exit(1); });
req.end(data);
