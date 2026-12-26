// The still pictures the light mode lays where the shaders of modules/game_shaders
// draw a floor (the hub's universe, the events' room): made from those shaders, in
// headless Chromium. Run it again when one of them, universe.lua or horizon.lua
// changes; needs luajit, playwright and Pillow.
//
//   node tools/light-mode/stills.js [only this one, e.g. universe3]
'use strict';
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const ROOT = path.join(__dirname, '..', '..');
const MODULE = path.join(ROOT, 'modules', 'game_shaders');
const FINER = 4; // drawn so many times larger, and made smaller: its lines are thin
const COLOURS = 256;

// in the page: one of them, as the canvas's PNG
async function draw({ code, beyond, still, place, FINER }) {
  const side = still.detail * FINER, W = still.across * side, H = still.down * side;
  const gl = new OffscreenCanvas(16, 16).getContext('webgl2');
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

  // the map: nothing but its flat colour
  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([12, 8, 26, 255]));
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
  gl.activeTexture(gl.TEXTURE1);
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
  const picture = await createImageBitmap(await (await fetch(beyond)).blob(), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, picture);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);

  // (the frame's first tile is the one before the picture's: rift.frag)
  const at = (name) => gl.getUniformLocation(program, name);
  gl.uniform1i(at('u_Tex0'), 0);
  gl.uniform1i(at('u_Tex1'), 1);
  gl.uniform1f(at('u_Time'), 3);
  gl.uniform2f(at('u_MapGlobalCoord'), (place.x + still.x - 1) / still.down, -(place.y + still.y - 1) / still.down);
  gl.uniform2f(at('u_MapCenterCoord'), (still.player[0] - still.x + 0.5) / still.across, 1 - (still.player[1] - still.y + 0.5) / still.down);

  gl.bindFramebuffer(gl.FRAMEBUFFER, gl.createFramebuffer());
  gl.bindRenderbuffer(gl.RENDERBUFFER, gl.createRenderbuffer());
  gl.renderbufferStorage(gl.RENDERBUFFER, gl.RGBA8, W, H);
  gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, gl.renderbuffer || gl.getParameter(gl.RENDERBUFFER_BINDING));
  gl.viewport(0, 0, W, H);
  gl.enable(gl.SCISSOR_TEST);

  // a line of tiles at a time, or the browser takes it for one that hangs
  const w = W / FINER, h = H / FINER, out = new ImageData(w, h);
  const lines = new Uint8Array(W * side * 4), sum = new Float64Array(w * 3);
  for (let tile = 0; tile < still.down; ++tile) {
    gl.scissor(0, tile * side, W, side);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.readPixels(0, tile * side, W, side, gl.RGBA, gl.UNSIGNED_BYTE, lines);
    for (let row = 0; row < still.detail; ++row) {
      sum.fill(0);
      for (let y = 0; y < FINER; ++y) {
        const from = (row * FINER + y) * W * 4;
        for (let x = 0; x < W; ++x) for (let c = 0; c < 3; ++c) sum[Math.floor(x / FINER) * 3 + c] += lines[from + x * 4 + c];
      }
      const to = (h - 1 - (tile * still.detail + row)) * w * 4;
      for (let x = 0; x < w; ++x) {
        for (let c = 0; c < 3; ++c) out.data[to + x * 4 + c] = Math.round(sum[x * 3 + c] / (FINER * FINER));
        out.data[to + x * 4 + 3] = 255;
      }
    }
  }
  const canvas = new OffscreenCanvas(w, h);
  canvas.getContext('2d').putImageData(out, 0, 0);
  const bytes = new Uint8Array(await (await canvas.convertToBlob({ type: 'image/png' })).arrayBuffer());
  let text = '';
  for (let i = 0; i < bytes.length; i += 8192) text += String.fromCharCode(...bytes.subarray(i, i + 8192));
  return btoa(text);
}

(async () => {
  const places = JSON.parse(execFileSync('luajit', [path.join(__dirname, 'places.lua'), ROOT], { encoding: 'utf8' }));
  const work = fs.mkdtempSync(path.join(os.tmpdir(), 'light-mode-'));
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await browser.newPage();
  for (const place of places) {
    const source = fs.readFileSync(path.join(MODULE, place.source), 'utf8');
    const beyond = 'data:image/png;base64,' + fs.readFileSync(path.join(MODULE, place.beyond)).toString('base64');
    for (const still of place.stills) {
      const name = path.basename(still.picture);
      if (process.argv[2] && process.argv[2] !== name) continue;
      const size = `vec2(${still.across}.0, ${still.down}.0)`;
      const code = `#define DIM ${size}\n#define AFTER ${size}\n#define HOLE vec2(${place.x}.0, ${place.y}.0)\n#define SIDE 32.0\n${place.define}${source}`;
      const began = Date.now();
      const drawn = path.join(work, name + '.png'), file = path.join(MODULE, still.picture + '.png');
      fs.writeFileSync(drawn, Buffer.from(await page.evaluate(draw, { code, beyond, still, place: { x: place.x, y: place.y }, FINER }), 'base64'));
      fs.mkdirSync(path.dirname(file), { recursive: true });
      execFileSync('python3', ['-c', `
import sys
from PIL import Image
picture = Image.open(sys.argv[1]).convert("RGB")
colours = picture.quantize(${COLOURS}, method=Image.Quantize.MAXCOVERAGE, kmeans=3)
picture.quantize(palette=colours, dither=Image.Dither.FLOYDSTEINBERG).save(sys.argv[2], optimize=True)`, drawn, file]);
      console.log(`${name}: ${still.across * still.detail} x ${still.down * still.detail}, ${Math.round(fs.statSync(file).size / 1024)} KB (${Math.round(fs.statSync(drawn).size / 1024)} KB in all colours), ${((Date.now() - began) / 1000).toFixed(1)} s, ${drawn}`);
    }
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
