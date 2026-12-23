#!/usr/bin/env node
// Writes browser/first-files.txt: what a player of the browser game needs
// first, for browser/pack.py. shot.js --first-files makes the lists from what
// a run of the game really read.
'use strict';
const fs = require('fs');
const path = require('path');

const REPO = path.resolve(__dirname, '..', '..');
const FILE = path.join(REPO, 'browser', 'first-files.txt');
// pictures, sounds, sheets and the minimap: the scripts, layouts and fonts
// always go first
const LISTED = /\.(png|ogg|lzma|otmm)$/i;

// the files as lines: one folder instead of all its files
function lines(files) {
  const wanted = new Set(files.filter((f) => LISTED.test(f) && fs.existsSync(path.join(REPO, f))));
  const out = [];
  // true when everything in the folder is wanted
  const walk = (folder) => {
    const mine = [];
    let all = true;
    for (const entry of fs.readdirSync(path.join(REPO, folder), { withFileTypes: true }).sort((a, b) => (a.name < b.name ? -1 : 1))) {
      const name = `${folder}/${entry.name}`;
      if (entry.isDirectory()) {
        const inside = walk(name);
        mine.push(...inside.lines);
        all = all && inside.all;
      } else if (LISTED.test(entry.name)) {
        if (wanted.has(name)) mine.push(name);
        else all = false;
      }
    }
    return { all, lines: all && mine.length > 1 ? [`${folder}/`] : mine };
  };
  for (const top of ['data', 'modules', 'mods']) if (fs.existsSync(path.join(REPO, top))) out.push(...walk(top).lines);
  return out;
}

// the other sections, and the comments, stay
function write(sections) {
  const text = fs.readFileSync(FILE, 'utf8').split('\n');
  const out = [];
  for (let i = 0; i < text.length; i++) {
    out.push(text[i]);
    const name = (text[i].match(/^\[(.+)\]$/) || [])[1];
    if (!sections[name]) continue;
    while (i + 1 < text.length && text[i + 1].trim() && !text[i + 1].startsWith('#')) i++;
    out.push(...lines(sections[name]));
  }
  fs.writeFileSync(FILE, out.join('\n'));
  return FILE;
}

module.exports = { write };
