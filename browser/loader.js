// The game's files, brought in blocks (browser/pack.py makes them).
//
// Pasted in index.html at build time (cmake/PasteScript.cmake), so the first
// blocks are asked for while the page itself is still arriving. The game opens
// after them (scripts, layouts, fonts, a few pictures) and the rest comes in
// the order of the file while it is already running. What the game wants and
// is not here yet jumps the queue (ask, called by browserpackage.cpp).
//
// Every block is kept in this site's IndexedDB under the hash of its bytes:
// the next visit downloads nothing, and after an update only the blocks that
// changed. Without IndexedDB (or with the disk full) the game plays all the
// same, downloading again each time.
//
// No three braces in a row, no closing script tag and no line that starts with
// a hash sign: emscripten reads the page as a template.
(function () {
  "use strict";
  var list = null;
  try {
    list = JSON.parse(document.getElementById("mythos-package").textContent);
  } catch (e) {}
  // a build with everything in one piece (WASM_SPLIT_PACKAGE=OFF), or a
  // browser the game does not run in: shell.html goes on without this
  if (!list || !list.blocks || !self.crossOriginIsolated || typeof SharedArrayBuffer === "undefined") return;

  var FILE = "otclient.data";
  var HEAD = 12; // "MYTHPACK" and the size of the list
  // a request that brings nothing for this long is dropped and made again
  var SILENCE_MS = 20000;

  var blocks = [];
  var at = list.base;
  for (var i = 0; i < list.blocks.length; i += 3) {
    blocks.push({
      hash: list.blocks[i],
      size: list.blocks[i + 1],
      method: list.blocks[i + 2] & 1,
      // sprite sheets: the game keeps them only while it uses them, and asks
      // again
      sheets: list.blocks[i + 2] > 1,
      at: at,
      stored: false, // in this browser
      here: false, // arrived in this visit, from the disk or from the site
      wanted: false, // the game waits for it
      busy: false, // being read or downloaded for the game
      coming: false, // in the request running now: about to arrive
      gone: false, // no longer in the site's file
      part: null, // the first bytes of one whose download was cut, how many
      got: 0,
    });
    at += list.blocks[i + 1];
  }

  var db = null;
  var ready = false; // the game's memory is there
  var early = []; // blocks that arrived before it
  var urgent = []; // wanted and not here: downloaded ahead of the rest
  var urgentRunning = 0;
  var speed = 0; // bytes per second, of the last requests
  var arriving = 0; // bytes here of the start's next block
  var wakeUp = null;
  var updates = 0; // times the site's file was not the one of the list
  var doubt = false; // it has not what the start needs: its list is read first
  var useful = 0; // blocks that arrived right, or part of one that is kept

  var startBytes = 0;
  for (var s = 0; s < list.start; s++) startBytes += blocks[s].size;

  var data = (window.mythosData = {
    code: list.code,
    // the start, of 1: what the bar shows
    progress: 0,
    // everything the start needs is here
    started: false,
    // the player is in the game world: the download leaves room for it
    playing: false,
    // a few numbers for the tests and the reports
    stats: { downloaded: 0, stored: 0, read: 0, requests: 0, asked: 0, late: 0 },
    onprogress: null,
    onstarted: null,
    // "" when it goes well, or what to tell the player
    ontrouble: null,
    ask: ask,
    open: open,
  });

  function sleep(ms) {
    return new Promise(function (done) {
      setTimeout(done, ms);
    });
  }

  // -- the game's memory ------------------------------------------------------

  // called once emscripten's memory exists, before the game starts
  function open() {
    Module._mythos_data_open(blocks.length, !!window.mythosTrace);
    ready = true;
    var waiting = early;
    early = [];
    waiting.forEach(function (one) {
      give(one[0], one[1]);
    });
  }

  function give(index, bytes) {
    var block = blocks[index];
    block.wanted = false;
    if (!ready) {
      early.push([index, bytes]);
      return;
    }
    var where = Module._malloc(block.size || 1);
    if (!where) {
      console.error("[package] no memory for a block of " + block.size + " bytes");
      return;
    }
    HEAPU8.set(bytes, where);
    Module._mythos_data_block(index, where, block.size, block.method, block.sheets);
    if (block.stored) Module._mythos_data_stored(index);
  }

  // a block is here, from the disk or from the site
  function arrived(index, bytes) {
    var block = blocks[index];
    var first = !block.here;
    block.here = true;
    if (block.wanted || (first && !block.sheets)) give(index, bytes);
    if (first && index < list.start) progress();
  }

  function progress() {
    var here = arriving;
    var all = true;
    for (var i = 0; i < list.start; i++) {
      if (blocks[i].here) here += blocks[i].size;
      else all = false;
    }
    data.progress = startBytes ? here / startBytes : 1;
    if (data.onprogress) data.onprogress(data.progress);
    if (all && !data.started) {
      data.started = true;
      if (data.onstarted) data.onstarted();
    }
  }

  // the game wants a block that it does not have (any of its threads may be
  // waiting for it)
  function ask(index) {
    var block = blocks[index];
    data.stats.asked++;
    block.wanted = true;
    if (block.gone) return gone(index);
    if (block.busy || block.coming) return;
    if (block.stored) readStored([index]);
    else {
      data.stats.late++;
      urgent.push(index);
      soon();
    }
  }

  function gone(index) {
    blocks[index].gone = true;
    if (ready) Module._mythos_data_gone(index);
  }

  // -- what this browser keeps -------------------------------------------------

  function openStore() {
    return new Promise(function (done) {
      // (a database that never answers must not hold the game)
      setTimeout(done, 3000);
      try {
        var request = indexedDB.open("mythos-data", 1);
        request.onupgradeneeded = function () {
          request.result.createObjectStore("blocks");
        };
        request.onsuccess = function () {
          db = request.result;
          db.onversionchange = function () {
            db.close();
            db = null;
          };
          done();
        };
        request.onerror = request.onblocked = function () {
          done();
        };
      } catch (e) {
        done();
      }
    });
  }

  function transaction(mode) {
    return db.transaction("blocks", mode, { durability: "relaxed" });
  }

  // which blocks are here already; the ones no longer in the list go away
  function readKeys() {
    return new Promise(function (done) {
      if (!db) return done();
      setTimeout(done, 3000);
      try {
        var request = transaction("readonly").objectStore("blocks").getAllKeys();
        request.onerror = function () {
          done();
        };
        request.onsuccess = function () {
          var keys = new Set(request.result);
          blocks.forEach(function (block) {
            block.stored = keys.delete(block.hash);
          });
          if (keys.size) dropOld(Array.from(keys));
          done();
        };
      } catch (e) {
        done();
      }
    });
  }

  // blocks of an older version. Not while another tab plays: it may still
  // read them (every page with the game open holds the lock, shared)
  function dropOld(keys) {
    var drop = function () {
      try {
        var store = transaction("readwrite").objectStore("blocks");
        keys.forEach(function (key) {
          store.delete(key);
        });
      } catch (e) {}
    };
    if (!navigator.locks) return drop();
    navigator.locks
      .request("mythos-data", { ifAvailable: true }, function (lock) {
        if (lock) drop();
      })
      .catch(function () {});
  }

  function store(index, bytes) {
    var block = blocks[index];
    if (!db || block.stored) return;
    try {
      var tx = transaction("readwrite");
      tx.objectStore("blocks").put(bytes.buffer, block.hash);
      tx.oncomplete = function () {
        block.stored = true;
        data.stats.stored += block.size;
        if (ready) Module._mythos_data_stored(index);
      };
      // the disk is full, or the browser lets no site store this much
      tx.onabort = function () {
        data.stats.full = true;
      };
    } catch (e) {}
  }

  // from this browser's disk to the game, all in one go. The ones that are
  // not there after all (the browser cleaned up) are downloaded
  function readStored(indexes) {
    return new Promise(function (done) {
      var left = indexes.length;
      var timer = null;
      // (a disk that stopped answering counts as an empty one)
      var alive = function () {
        clearTimeout(timer);
        if (left) timer = setTimeout(giveUp, 10000);
      };
      var giveUp = function () {
        db = null;
        indexes.forEach(function (index) {
          end(index);
        });
      };
      var end = function (index, value) {
        var block = blocks[index];
        if (!block.busy) return;
        block.busy = false;
        if (value && value.byteLength === block.size) {
          data.stats.read += block.size;
          arrived(index, new Uint8Array(value));
        } else {
          block.stored = false;
          if (block.wanted) {
            urgent.push(index);
            soon();
          }
        }
        left--;
        alive();
        if (!left) done();
      };
      if (!left) return done();
      indexes.forEach(function (index) {
        blocks[index].busy = true;
      });
      alive();
      var some = null;
      try {
        some = transaction("readonly").objectStore("blocks");
      } catch (e) {}
      indexes.forEach(function (index) {
        if (!some) return end(index);
        var request = some.get(blocks[index].hash);
        request.onsuccess = function () {
          end(index, request.result);
        };
        request.onerror = function () {
          end(index);
        };
      });
    });
  }

  // -- the site ----------------------------------------------------------------

  async function hashOf(bytes) {
    var hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)).subarray(0, 15);
    return btoa(String.fromCharCode.apply(null, hash)).replace(/\+/g, "-").replace(/\//g, "_");
  }

  // bytes from..to (included) of the file; the answer and what silences it
  async function request(from, to, priority) {
    var control = new AbortController();
    var timer = null;
    var alive = function () {
      clearTimeout(timer);
      timer = setTimeout(function () {
        control.abort();
      }, SILENCE_MS);
    };
    alive();
    data.stats.requests++;
    var answer;
    try {
      // (no-store: these pieces have their own store, a second copy in the
      // browser's cache would only take disk)
      answer = await fetch(FILE, {
        cache: "no-store",
        priority: priority,
        signal: control.signal,
        headers: { Range: "bytes=" + from + "-" + to },
      });
    } catch (e) {
      clearTimeout(timer);
      throw e;
    }
    if (answer.status !== 206 && answer.status !== 200) {
      clearTimeout(timer);
      control.abort();
      throw new Error("HTTP " + answer.status);
    }
    return {
      // a server or a proxy that does not know about ranges sends it all
      skip: answer.status === 200 ? from : 0,
      whole: answer.status === 200,
      reader: answer.body.getReader(),
      alive: alive,
      stop: function () {
        clearTimeout(timer);
        control.abort();
      },
    };
  }

  // downloads the blocks first..last, which are neighbours in the file, each
  // one handed over as soon as it is complete
  async function download(first, last, background) {
    var began = performance.now();
    var bytes = 0;
    var index = first;
    // what an earlier try left of the first one
    var part = blocks[first].part;
    var got = part ? blocks[first].got : 0;
    blocks[first].part = null;
    var checks = [];
    var answer = null;
    var had = got;
    try {
      // (the blocks may be elsewhere in the file now: `bring` looks again)
      if (doubt) return void (await readList());
      answer = await request(
        blocks[first].at + got,
        blocks[last].at + blocks[last].size - 1,
        background && data.started ? "low" : "high"
      );
      // the whole file is coming: everything it has is useful
      if (answer.whole && background) last = blocks.length - 1;
      var skip = answer.skip;
      while (index <= last) {
        var piece = await answer.reader.read();
        if (piece.done) throw new Error("the answer was cut short");
        answer.alive();
        var chunk = piece.value;
        bytes += chunk.length;
        data.stats.downloaded += chunk.length;
        if (skip) {
          var out = Math.min(skip, chunk.length);
          skip -= out;
          chunk = chunk.subarray(out);
        }
        while (chunk.length && index <= last) {
          var size = blocks[index].size;
          if (!part) part = new Uint8Array(size);
          var take = Math.min(chunk.length, size - got);
          part.set(chunk.subarray(0, take), got);
          got += take;
          chunk = chunk.subarray(take);
          if (got === size) {
            if (missing(index) || blocks[index].wanted) checks.push(check(index, part));
            part = null;
            got = 0;
            index++;
          }
        }
        if (!data.started && background) {
          arriving = got;
          progress();
        }
      }
      // (read to its end, so the connection serves the next one)
      if (!answer.whole) while (!(await answer.reader.read()).done);
    } finally {
      if (answer) answer.stop();
      if (part && index <= last) {
        blocks[index].part = part;
        blocks[index].got = got;
        if (index > first || got > had) useful++;
      }
      var seconds = (performance.now() - began) / 1000;
      if (bytes > 100000 && seconds > 0.05) speed = speed ? speed * 0.6 + (bytes / seconds) * 0.4 : bytes / seconds;
    }
    var fine = await Promise.all(checks);
    if (fine.indexOf(false) >= 0) await readList();
  }

  // a block just downloaded: the bytes must be the ones of the list
  async function check(index, bytes) {
    if ((await hashOf(bytes)) !== blocks[index].hash) return false;
    useful++;
    arrived(index, bytes);
    store(index, bytes);
    return true;
  }

  // The bytes are not the ones this page expects: the site published a new
  // version meanwhile. Most blocks are the same in it, only elsewhere in the
  // file. Before the game opens the page simply starts over with the new one.
  async function readList() {
    var answer = await fetch(FILE, { cache: "no-store", headers: { Range: "bytes=0-" + (list.base - 1 + 65536) } });
    if (!answer.ok) throw new Error("HTTP " + answer.status);
    var reader = answer.body.getReader();
    var head = new Uint8Array(0);
    var size = HEAD;
    while (head.length < size) {
      var piece = await reader.read();
      if (piece.done) break;
      var both = new Uint8Array(head.length + piece.value.length);
      both.set(head);
      both.set(piece.value, head.length);
      head = both;
      if (head.length < HEAD) continue;
      if (String.fromCharCode.apply(null, head.subarray(0, 8)) !== "MYTHPACK") break;
      size = HEAD + new DataView(head.buffer).getUint32(8, true);
    }
    reader.cancel().catch(function () {});
    var now = null;
    try {
      now = JSON.parse(new TextDecoder().decode(head.subarray(HEAD, size)));
    } catch (e) {}
    var same = now && now.base === list.base && now.blocks.join() === list.blocks.join();
    if (same && !doubt) throw new Error("the bytes arrived damaged");
    if (!same && !data.started && startOver(now ? now.code + now.base : "another format")) return new Promise(function () {});
    if (!now) now = { base: 0, blocks: [] };
    var places = new Map();
    var at = now.base;
    for (var i = 0; i < now.blocks.length; i += 3) {
      places.set(now.blocks[i], at);
      at += now.blocks[i + 1];
    }
    var lacks = function (block) {
      return !block.stored && !block.here && !places.has(block.hash);
    };
    // the game does not open without its start: the site is asked again, only
    // for its list, until it has it
    doubt = !data.started && blocks.slice(0, list.start).some(lacks);
    blocks.forEach(function (block, index) {
      block.part = null;
      if (places.has(block.hash)) block.at = places.get(block.hash);
      else if (!doubt && lacks(block)) gone(index);
    });
    if (doubt || (!same && ++updates > 3)) throw new Error("the site has another version");
  }

  // once for each version, or a page kept by a proxy would reload forever
  function startOver(version) {
    try {
      if (sessionStorage.getItem("mythos-data-reload") === version) return false;
      sessionStorage.setItem("mythos-data-reload", version);
    } catch (e) {
      return false;
    }
    window.mythosLeaving = true;
    location.reload();
    return true;
  }

  // tries until it works: a cut connection goes on from the byte it stopped at
  async function insist(work) {
    var had = useful;
    for (var tries = 1; ; tries++) {
      try {
        await work();
        if (tries > 1) trouble("");
        return;
      } catch (e) {
        // a line that falls often but brings something each time
        if (useful > had) tries = 1;
        had = useful;
        console.warn("[package] " + ((e && e.message) || e) + ", again (" + tries + ")");
        if (tries > 1 || !navigator.onLine) trouble(navigator.onLine ? "site" : "offline");
        await Promise.race([
          sleep(Math.min(500 * tries * tries, 10000)),
          new Promise(function (done) {
            addEventListener("online", done, { once: true });
          }),
        ]);
      }
    }
  }

  function trouble(what) {
    if (data.ontrouble) data.ontrouble(what);
  }

  function missing(index) {
    var block = blocks[index];
    return !block.stored && !block.here && !block.gone;
  }

  // what the game waits for: neighbours in one request, a few at a time
  function soon() {
    if (soon.timer) return;
    soon.timer = setTimeout(function () {
      soon.timer = 0;
      runUrgent();
    }, 8);
  }

  function runUrgent() {
    // (each once: the same block twice, at an end of the package, looked for a neighbour that does not exist)
    urgent = urgent.filter(function (index, at) {
      return blocks[index].wanted && !blocks[index].busy && !blocks[index].gone && urgent.indexOf(index) === at;
    });
    urgent.sort(function (a, b) {
      return a - b;
    });
    while (urgent.length && urgentRunning < 4) {
      var first = urgent.shift();
      var last = first;
      var size = blocks[first].size;
      // (a small gap costs less than one more request)
      while (urgent.length && urgent[0] - last <= 2 && !blocks[last + 1].coming && !blocks[urgent[0] - 1].coming && size < 2000000) {
        last = urgent.shift();
        size = blocks[last].at + blocks[last].size - blocks[first].at;
      }
      for (var i = first; i <= last; i++) blocks[i].busy = true;
      urgentRunning++;
      bringUrgent(first, last);
    }
    if (!urgent.length && !urgentRunning && wakeUp) wakeUp();
  }

  async function bringUrgent(first, last) {
    await bring(first, last, needed, false);
    for (var i = first; i <= last; i++) blocks[i].busy = false;
    urgentRunning--;
    runUrgent();
  }

  function needed(index) {
    return !blocks[index].gone && (blocks[index].wanted || missing(index));
  }

  // the blocks first..last that `test` says are lacking, neighbours together,
  // until none is
  function bring(first, last, test, background) {
    return insist(async function () {
      for (;;) {
        while (first <= last && !test(first)) first++;
        if (first > last) return;
        var to = first;
        while (to < last && test(to + 1) && blocks[to + 1].at === blocks[to].at + blocks[to].size) to++;
        await download(first, to, background);
      }
    });
  }

  // The sheets are downloaded ahead only to be kept, so not when nothing can
  // be kept, and not over a line paid by the megabyte: there, as the game
  // wants them.
  function later(index) {
    var line = navigator.connection || {};
    return blocks[index].sheets && (!db || data.stats.full || line.saveData || line.type === "cellular");
  }

  // everything else, in the order of the file
  async function bringAll() {
    for (var next = 0; next < blocks.length; ) {
      if (!missing(next) || blocks[next].busy || later(next)) {
        next++;
        continue;
      }
      // what the game waits for goes first, with the line to itself
      if (data.started && (urgent.length || urgentRunning)) {
        await new Promise(function (done) {
          wakeUp = done;
        });
        wakeUp = null;
        continue;
      }
      // until the start in one long request; then in pieces of about a second,
      // smaller and with a pause in between while the player is in the game
      var most = !data.started ? Infinity : data.playing ? 384 * 1024 : Math.min(Math.max(speed, 512 * 1024), 8 * 1024 * 1024);
      var last = next;
      var size = blocks[next].size;
      for (var end = data.started ? blocks.length : list.start; last + 1 < end; last++) {
        var block = blocks[last + 1];
        size += block.size;
        if (!missing(last + 1) || block.busy || later(last + 1) || block.at !== blocks[last].at + blocks[last].size || size > most) break;
      }
      var began = performance.now();
      for (var i = next; i <= last; i++) blocks[i].coming = true;
      await bring(next, last, missing, true);
      for (i = next; i <= last; i++) {
        blocks[i].coming = false;
        if (blocks[i].wanted && !blocks[i].busy) urgent.push(i);
      }
      if (urgent.length) soon();
      if (data.playing) await sleep(Math.min((performance.now() - began) * 1.5, 5000));
      next = last + 1;
    }
  }

  // the pictures the game keeps, from this browser's disk to its memory ahead
  // of its asking, a little at a time
  async function readAhead() {
    for (var next = 0; next < blocks.length; ) {
      var some = [];
      var size = 0;
      for (; next < blocks.length && size < 1500000; next++) {
        var block = blocks[next];
        if (block.sheets || !block.stored || block.here || block.busy) continue;
        some.push(next);
        size += block.size;
      }
      await readStored(some);
      if (next > list.start) await sleep(30);
    }
  }

  (async function () {
    if (navigator.locks) {
      // held for as long as the page is open (see dropOld)
      var hold = function () {
        navigator.locks
          .request("mythos-data", { mode: "shared" }, function () {
            return new Promise(function () {});
          })
          .catch(function () {});
      };
      setTimeout(hold, 5000);
    }
    await openStore();
    await readKeys();
    // the start from the disk, then what is missing from the site
    var here = [];
    for (var i = 0; i < list.start; i++) if (blocks[i].stored) here.push(i);
    await readStored(here);
    progress();
    readAhead();
    // the package of older versions, in one piece (182 MB): its room is for
    // these blocks now
    try {
      indexedDB.deleteDatabase("EM_PRELOAD_CACHE");
    } catch (e) {}
    await bringAll();
    data.complete = true;
  })();
})();
