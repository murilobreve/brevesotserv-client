// The light mode runs no shader: the engine recolours the picture with twelve numbers
// (softColors in src/framework/graphics/softgl.cpp). This measures them, for the shaders
// that say something (a monster's tier, an item's grade, a unique item, a silhouette):
// each is run on real sprites at many instants, and the numbers are those that come
// nearest. Writes modules/game_shaders/softcolors.lua. Run it again when one of the
// shaders changes; needs luajit, playwright, Pillow and protoc.
//
//   node tools/light-mode/colours.js [folder: also pictures to compare, sprite / shader / numbers]
'use strict';
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const ROOT = path.join(__dirname, '..', '..');
const MODULE = path.join(ROOT, 'modules', 'game_shaders');
const MONSTERS = [34, 55, 121, 25, 21, 35, 39, 33, 18, 7, 8, 2, 4, 22, 27, 30, 38, 48, 57, 65];
const ITEMS = [3271, 3280, 3071, 3288, 3296, 3360, 3366, 3364, 3369, 3370, 3371, 3420, 3079, 3554, 3567, 3281, 3295, 3388, 3389, 3391, 3392, 3398, 3414, 3428];

// in the page: the shader's own picture of the sheet, the mean of `times`
function measure({ code, sheet, times }) {
  const { width, height } = sheet;
  const canvas = new OffscreenCanvas(width, height);
  const gl = canvas.getContext('webgl2', { alpha: true, premultipliedAlpha: false });
  const make = (type, text) => {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, text);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader));
    return shader;
  };
  const program = gl.createProgram();
  gl.attachShader(program, make(gl.VERTEX_SHADER, 'attribute vec2 at; varying vec2 v_TexCoord; void main() { v_TexCoord = at * 0.5 + 0.5; gl_Position = vec4(at, 0.0, 1.0); }'));
  gl.attachShader(program, make(gl.FRAGMENT_SHADER, 'precision highp float;\n' + code));
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(gl.getAttribLocation(program, 'at'));
  gl.vertexAttribPointer(gl.getAttribLocation(program, 'at'), 2, gl.FLOAT, false, 0, 0);
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
  const pixels = Uint8Array.from(atob(sheet.pixels), (c) => c.charCodeAt(0));
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  gl.viewport(0, 0, width, height);
  const at = (name) => gl.getUniformLocation(program, name);
  gl.uniform1i(at('u_Tex0'), 0);
  // (rarity_doll.frag: the light mode does not know how good an item is: a roll above the middle, a Mythicus in all of its material)
  gl.uniform1f(at('u_Strength'), 0.7);
  gl.uniform2f(at('u_Resolution'), width, height);
  gl.uniformMatrix3fv(at('u_TextureMatrix'), false, [1 / width, 0, 0, 0, 1 / height, 0, 0, 0, 1]);
  const sum = new Array(width * height * 3).fill(0), read = new Uint8Array(width * height * 4);
  for (const time of times) {
    gl.uniform1f(at('u_Time'), time);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.readPixels(0, 0, width, height, gl.RGBA, gl.UNSIGNED_BYTE, read);
    for (let i = 0; i < width * height; ++i) for (let c = 0; c < 3; ++c) sum[i * 3 + c] += read[i * 4 + c] / times.length;
  }
  gl.getExtension('WEBGL_lose_context').loseContext();
  return sum.map((value) => Math.round(value * 10) / 10);
}

// least squares: red, green and blue, each from red, green, blue and 1
function fit(from, to) {
  const rows = [];
  const inside = [0, 1, 2, 3].map(() => [0, 0, 0, 0]), beside = [0, 1, 2].map(() => [0, 0, 0, 0]);
  for (let i = 0; i < from.length / 4; ++i) {
    if (from[i * 4 + 3] < 128) continue;
    const x = [from[i * 4] / 255, from[i * 4 + 1] / 255, from[i * 4 + 2] / 255, 1];
    for (let a = 0; a < 4; ++a) {
      for (let b = 0; b < 4; ++b) inside[a][b] += x[a] * x[b];
      for (let c = 0; c < 3; ++c) beside[c][a] += x[a] * to[i * 3 + c] / 255;
    }
  }
  // (a sheet of one colour alone has no single answer: keep it from running away)
  const trace = inside[3][3];
  for (let a = 0; a < 3; ++a) inside[a][a] += trace * 1e-3;
  for (let c = 0; c < 3; ++c) {
    const m = inside.map((row, i) => [...row, beside[c][i]]);
    for (let a = 0; a < 4; ++a) {
      let best = a;
      for (let b = a + 1; b < 4; ++b) if (Math.abs(m[b][a]) > Math.abs(m[best][a])) best = b;
      [m[a], m[best]] = [m[best], m[a]];
      for (let b = 0; b < 4; ++b) {
        if (b === a) continue;
        const k = m[b][a] / m[a][a];
        for (let d = a; d < 5; ++d) m[b][d] -= k * m[a][d];
      }
    }
    for (let a = 0; a < 4; ++a) rows.push(m[a][4] / m[a][a]);
  }
  return rows;
}

(async () => {
  const shaders = JSON.parse(execFileSync('luajit', [path.join(__dirname, 'shaders.lua'), ROOT], { encoding: 'utf8', maxBuffer: 1 << 26 }));
  const work = fs.mkdtempSync(path.join(os.tmpdir(), 'light-mode-'));
  const lists = { monsters: { outfits: MONSTERS }, items: { items: ITEMS } };
  for (const one of shaders) if (one.item) lists['item ' + one.item] = { items: [one.item] };
  fs.writeFileSync(path.join(work, 'lists.json'), JSON.stringify(lists));
  execFileSync('python3', [path.join(__dirname, 'samples.py'), ROOT, work, path.join(work, 'sheets.json')], { stdio: 'inherit' });
  const sheets = JSON.parse(fs.readFileSync(path.join(work, 'sheets.json'), 'utf8'));
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await browser.newPage();
  const times = Array.from({ length: 24 }, (_, i) => 1 + i * 1.37);
  const lines = [];
  for (const one of shaders) {
    const name = one.item ? 'item ' + one.item : one.kind;
    const sheet = sheets[name], from = Buffer.from(sheet.pixels, 'base64');
    const to = await page.evaluate(measure, { code: one.code, sheet, times: /u_Time/.test(one.code) ? times : [1] });
    const numbers = fit(from, to);
    let wrong = 0, plain = 0, count = 0;
    const show = process.argv[2] && Buffer.alloc(sheet.width * sheet.height * 3 * 4);
    for (let i = 0; i < from.length / 4; ++i) {
      if (from[i * 4 + 3] < 128) continue;
      const x = [from[i * 4], from[i * 4 + 1], from[i * 4 + 2], 255];
      for (let c = 0; c < 3; ++c) {
        const made = Math.min(255, Math.max(0, x.reduce((all, v, a) => all + v * numbers[c * 4 + a], 0)));
        wrong += Math.abs(made - to[i * 3 + c]);
        plain += Math.abs(x[c] - to[i * 3 + c]);
        if (show) [x[c], to[i * 3 + c], made].forEach((value, row) => { show[(row * sheet.width * sheet.height + i) * 4 + c] = Math.round(value); });
      }
      if (show) [0, 1, 2].forEach((row) => { show[(row * sheet.width * sheet.height + i) * 4 + 3] = 255; });
      count += 3;
    }
    console.log(`${one.name}: off by ${(wrong / count).toFixed(1)} of 255 (the plain sprite: ${(plain / count).toFixed(1)})`);
    if (show) {
      fs.mkdirSync(process.argv[2], { recursive: true });
      const raw = path.join(work, 'show.raw');
      fs.writeFileSync(raw, show);
      execFileSync('python3', ['-c', 'import sys\nfrom PIL import Image\nImage.frombytes("RGBA", (int(sys.argv[2]), int(sys.argv[3])), open(sys.argv[1], "rb").read()).save(sys.argv[4])', raw, sheet.width, sheet.height * 3, path.join(process.argv[2], one.name + '.png')]);
    }
    lines.push(`    ['${one.name}'] = '${numbers.map((n) => (Math.round(n * 1000) / 1000 || 0)).join(' ')}',`);
  }
  await browser.close();
  fs.writeFileSync(path.join(MODULE, 'softcolors.lua'), `-- WRITTEN BY tools/light-mode/colours.js: run it again, never change this file.
-- What the light mode does in the place of these shaders, which it does not run: red,
-- green and blue, each from the picture's red, green, blue and a number added.
SOFT_COLORS = {\n${lines.join('\n')}\n}\n`);
})().catch((e) => { console.error(e); process.exit(1); });
