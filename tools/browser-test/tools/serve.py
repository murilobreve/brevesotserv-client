#!/usr/bin/env python3
"""Local web server for the browser client (test environment only).

Serves the downloaded release build with the COOP/COEP headers it needs, a
stand-in /login.php that answers from the local MariaDB, and the QA endpoints:

  /__qa/overlay.js    injected before otclient.js: writes the overlay files
                      into the client's virtual filesystem before main() runs
                      (a build in blocks reads them from /mythos-overlay, an
                      older one has them written over its unpacked files)
  /__qa/overlay.json  the overlay's file table (recomputed on every page load)
  /__qa/overlay.bin   the overlay's bytes
  /__qa/cmd           (Lua hook polls) next Lua snippet to run, or empty
  /__qa/result        (Lua hook posts) the result of a snippet
  /__qa/eval          (shot.js posts Lua) queue it and wait for the result

The overlay (later wins):
  1. --repo: every file of <repo>/{modules,data,mods}, init.lua, config.ini
     that differs from the packed one or is not packed (SKIPPED ones aside).
     The build holds smaller copies of the pictures and fonts:
     those are compared with the commit in its versao.txt
  2. --overlay DIR (repeatable): DIR mirrors the package root
     (DIR/modules/game_x/x.lua -> /modules/game_x/x.lua)
  3. the env's hook mod (/mods/qa_hook), unless --no-hook

Everything binds to 127.0.0.1. Nothing here talks to any other host.
"""
import argparse
import hashlib
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pkgtable  # noqa: E402

ARGS = None
PACKED = {}          # filename -> sha1 of its bytes in the build
IN_BLOCKS = False    # the build has the files in blocks (browser/pack.py)
COMMIT = {}          # filename -> git's hash of it in the build's commit
# what the build leaves out (SKIP_ENDS in browser/pack.py, and the sounds)
SKIPPED = ('.ogg', '.psd', '.cpp', '.h', '.md', '.jpg', '.sublime-project', '.gitignore', '.gitkeep')
OVERLAYS = {}  # token -> {'files', 'blob'}
TOKEN_SEQ = [0]
OVERLAY_LOCK = threading.RLock()
CMDS = queue.Queue()
RESULTS = {}
RESULTS_COND = threading.Condition()
CMD_SEQ = [0]
LOG = None


def log(*a):
    line = time.strftime('%H:%M:%S ') + ' '.join(str(x) for x in a)
    print(line, flush=True)


def load_packed():
    global IN_BLOCKS
    files, IN_BLOCKS = pkgtable.load(ARGS.release)
    PACKED.update(files)
    log('packed files:', len(PACKED))
    if not IN_BLOCKS or not ARGS.repo:
        return
    try:
        with open(os.path.join(ARGS.release, 'versao.txt')) as f:
            commit = f.read().strip()
        tree = subprocess.run(['git', '-C', ARGS.repo, 'ls-tree', '-r', '-z', commit + '^{commit}'],
                              capture_output=True, text=True, check=True).stdout
        for line in filter(None, tree.split('\0')):
            meta, path = line.split('\t', 1)
            COMMIT['/' + path] = meta.split()[2]
    except (OSError, subprocess.CalledProcessError):
        log("the build's commit is not in the checkout: every picture goes in the overlay (slower)")


def same_as_packed(vpath, real):
    """is the checkout's file the one the build was made from?"""
    if vpath not in PACKED:
        return False
    with open(real, 'rb') as f:
        data = f.read()
    return hashlib.sha1(data).digest() == PACKED[vpath] or (
        vpath.lower().endswith(('.png', '.ttf'))
        and hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest() == COMMIT.get(vpath))


def walk_tree(root, prefix=''):
    """yield (virtual path, real path) for every file under root"""
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if not x.startswith('.')]
        for fn in files:
            real = os.path.join(d, fn)
            rel = os.path.relpath(real, root).replace(os.sep, '/')
            yield prefix + '/' + rel, real


def build_overlay(repo=True, extra=(), token='default'):
    chosen = {}  # vpath -> real path
    deleted = []
    if ARGS.repo and repo:
        # packed files the checkout no longer has are removed from the page's filesystem
        for vpath in PACKED:
            if not os.path.exists(os.path.join(ARGS.repo, vpath.lstrip('/'))):
                deleted.append(vpath)
        cands = []
        for top in ('modules', 'data', 'mods'):
            p = os.path.join(ARGS.repo, top)
            if os.path.isdir(p):
                cands.extend(walk_tree(p, '/' + top))
        for fn in ('init.lua', 'config.ini'):
            p = os.path.join(ARGS.repo, fn)
            if os.path.isfile(p):
                cands.append(('/' + fn, p))
        for vpath, real in cands:
            if not vpath.lower().endswith(SKIPPED) and not same_as_packed(vpath, real):
                chosen[vpath] = real
    for d in list(ARGS.overlay or []) + list(extra):
        if not os.path.isdir(d):
            log('overlay directory not found:', d)
            continue
        for vpath, real in walk_tree(d):
            chosen[vpath] = real
    if not ARGS.no_hook:
        for vpath, real in walk_tree(os.path.join(ARGS.env, 'hook')):
            chosen[vpath] = real
    files, parts, off = [], [], 0
    for vpath in sorted(chosen):
        with open(chosen[vpath], 'rb') as f:
            b = f.read()
        files.append({'path': vpath, 'start': off, 'end': off + len(b),
                      'new': vpath not in PACKED, 'src': chosen[vpath]})
        parts.append(b)
        off += len(b)
    with OVERLAY_LOCK:
        OVERLAYS[token] = {'files': files, 'blob': b''.join(parts), 'deleted': deleted}
        while len(OVERLAYS) > 8:
            OVERLAYS.pop(next(iter(OVERLAYS)))
    log('overlay %s: %d deleted; %d files (%d new, %d replaced): %s' % (token, len(deleted),
        len(files), sum(1 for f in files if f['new']), sum(1 for f in files if not f['new']),
        ', '.join(f['path'] for f in files[:12]) + (' ...' if len(files) > 12 else '')))


OVERLAY_JS = r"""
// QA test environment: put the overlay files into the client's filesystem
// before the client's main() starts. A build with its files in blocks looks
// in /mythos-overlay first (and in its .removed for the ones to leave out);
// an older one has them written over its own, once otclient.data is unpacked.
(function () {
  var blocks = !!window.mythosData;
  var root = blocks ? '/mythos-overlay' : '';
  var pending = Promise.all([
    fetch('/__qa/overlay.json?t=' + window.__qaToken, {cache: 'no-store'}).then(function (r) { return r.json(); }),
    fetch('/__qa/overlay.bin?t=' + window.__qaToken, {cache: 'no-store'}).then(function (r) { return r.arrayBuffer(); })
  ]);
  var PKG = 'datafile_bin/otclient.data';
  Module.preRun = Module.preRun || [];
  Module.preRun.push(function () {
    var pkgDone = blocks, ov = null, applied = false;
    addRunDependency('qa-overlay');
    function apply() {
      if (applied || !pkgDone || !ov) return;
      applied = true;
      var table = ov[0], bytes = new Uint8Array(ov[1]), n = 0;
      table.files.forEach(function (f) {
        var path = root + f.path;
        var dir = path.substring(0, path.lastIndexOf('/')) || '/';
        try { FS.mkdirTree(dir); } catch (e) {}
        try { FS.unlink(path); } catch (e) {}
        FS.writeFile(path, bytes.subarray(f.start, f.end));
        n++;
      });
      if (blocks) {
        FS.mkdirTree(root);
        FS.writeFile(root + '/.removed', (table.deleted || []).join('\n'));
      } else {
        (table.deleted || []).forEach(function (p) { try { FS.unlink(p); } catch (e) {} });
      }
      console.log('[qa-overlay] deleted ' + (table.deleted || []).length + ', wrote ' + n + ' files: ' + table.files.map(function (f) { return f.path; }).join(' '));
      window.__qaOverlayApplied = n;
      removeRunDependency('qa-overlay');
    }
    var orig = Module['removeRunDependency'];
    Module['removeRunDependency'] = function (id) {
      var r = orig.apply(this, arguments);
      if (id === PKG) { pkgDone = true; apply(); }
      return r;
    };
    pending.then(function (v) { ov = v; apply(); }, function (e) {
      console.error('[qa-overlay] failed: ' + e); ov = [{files: []}, new ArrayBuffer(0)]; apply();
    });
  });
})();
"""

VOCATIONS = {0: 'None', 1: 'Sorcerer', 2: 'Druid', 3: 'Paladin', 4: 'Knight', 5: 'Master Sorcerer',
             6: 'Elder Druid', 7: 'Royal Paladin', 8: 'Elite Knight', 9: 'Monk', 10: 'Exalted Monk'}
SAFE = re.compile(r'^[A-Za-z0-9@._+ -]{1,64}$')


def mysql(sql):
    out = subprocess.run(['mysql', '-h' + ARGS.db_host, '-P' + str(ARGS.db_port), '-u' + ARGS.db_user, '-p' + ARGS.db_pass, ARGS.db,
                          '-B', '--raw', '-e', sql], capture_output=True, text=True, timeout=10)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip())
    lines = out.stdout.splitlines()
    if not lines:
        return []
    cols = lines[0].split('\t')
    return [dict(zip(cols, l.split('\t'))) for l in lines[1:]]


def login(body):
    t = body.get('type')
    if t != 'login':
        # cacheinfo, eventschedule, boostedcreature, news...: harmless empty answers
        if t == 'cacheinfo':
            return {'playersonline': 0, 'twitchstreams': 0, 'twitchviewer': 0,
                    'gamingyoutubestreams': 0, 'gamingyoutubeviewer': 0}
        if t == 'eventschedule':
            return {'eventlist': [], 'lastupdatetimestamp': int(time.time())}
        if t == 'boostedcreature':
            return {'boostedcreature': False}
        return {}
    who = body.get('email') or body.get('accountname') or ''
    pw = body.get('password') or ''
    if not SAFE.match(who):
        return {'errorCode': 3, 'errorMessage': 'Account name or password is not correct.'}
    acc = mysql("SELECT id, name, email, password, premdays FROM accounts WHERE email='%s' OR name='%s' LIMIT 1" % (who, who))
    if not acc or acc[0]['password'] != hashlib.sha1(pw.encode()).hexdigest():
        return {'errorCode': 3, 'errorMessage': 'Account name or password is not correct.'}
    a = acc[0]
    chars = mysql("SELECT name, level, vocation, looktype, lookhead, lookbody, looklegs, lookfeet, lookaddons "
                  "FROM players WHERE account_id=%d AND deletion=0 ORDER BY name" % int(a['id']))
    now = int(time.time())
    premdays = int(a.get('premdays') or 0)
    return {
        'session': {
            'sessionkey': (a['email'] or a['name']) + '\n' + pw,
            'lastlogintime': 0, 'ispremium': premdays > 0,
            'premiumuntil': now + premdays * 86400 if premdays > 0 else 0,
            'status': 'active', 'returnernotification': False, 'showrewardnews': False,
            'isreturner': False, 'fpstracking': False, 'optiontracking': False,
            'tournamentticketpurchasestate': 0, 'emailcoderequest': False,
        },
        'playdata': {
            'worlds': [{'id': 0, 'name': ARGS.world, 'externaladdress': '127.0.0.1', 'externalport': ARGS.game_port,
                        'externaladdressprotected': '127.0.0.1', 'externalportprotected': ARGS.game_port,
                        'externaladdressunprotected': '127.0.0.1', 'externalportunprotected': ARGS.game_port,
                        'previewstate': 0, 'location': 'BRA', 'anticheatprotection': False,
                        'pvptype': 0, 'istournamentworld': False, 'restrictedstore': False,
                        'currenttournamentphase': 2}],
            'characters': [{'worldid': 0, 'name': c['name'], 'ismale': True, 'tutorial': False,
                            'level': int(c['level']), 'vocation': VOCATIONS.get(int(c['vocation']), 'None'),
                            'outfitid': int(c['looktype']), 'headcolor': int(c['lookhead']),
                            'torsocolor': int(c['lookbody']), 'legscolor': int(c['looklegs']),
                            'detailcolor': int(c['lookfeet']), 'addonsflags': int(c['lookaddons']),
                            'ishidden': False, 'istournamentparticipant': False,
                            'ismaincharacter': False, 'dailyrewardstate': 0,
                            'remainingdailytournamentplaytime': 0} for c in chars],
        },
    }


class H(BaseHTTPRequestHandler):
    server_version = 'qa-env'
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *a):
        if ARGS.verbose:
            log(self.address_string(), fmt % a)

    def hdrs(self, ctype, length, cache=False):
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(length))
        self.send_header('Cross-Origin-Opener-Policy', 'same-origin')
        self.send_header('Cross-Origin-Embedder-Policy', 'require-corp')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Cache-Control', 'max-age=3600' if cache else 'no-store')

    def send(self, code, body, ctype='application/json'):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.hdrs(ctype, len(body))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def body(self):
        n = int(self.headers.get('Content-Length') or 0)
        return self.rfile.read(n) if n else b''

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        p = u.path
        q = urllib.parse.parse_qs(u.query)
        if p == '/' and 'mv' in q:
            return self.send(200, {})
        if p in ('/', '/index.html', '/play', '/play/'):
            with open(os.path.join(ARGS.release, 'index.html'), 'rb') as f:
                html = f.read()
            found = re.search(rb'<script async src="?otclient\.js[^>]*>', html)
            tag = found.group(0) if found else b''
            if not found:
                log('WARNING: otclient.js script tag not found; overlay not injected')
            TOKEN_SEQ[0] += 1
            token = str(TOKEN_SEQ[0])
            extra = [d for d in ','.join(q.get('overlay', [])).split(',') if d]
            build_overlay(repo=q.get('repo', ['1'])[0] != '0', extra=extra, token=token)
            if found:
                html = html.replace(tag, ('<script>window.__qaToken="%s"</script><script src=/__qa/overlay.js></script>' % token).encode() + tag, 1)
            return self.send(200, html, 'text/html; charset=utf-8')
        if p == '/__qa/overlay.js':
            return self.send(200, OVERLAY_JS, 'text/javascript')
        ov = OVERLAYS.get(q.get('t', ['default'])[0], {'files': [], 'blob': b''})
        if p == '/__qa/overlay.json':
            with OVERLAY_LOCK:
                return self.send(200, {'files': [{k: f[k] for k in ('path', 'start', 'end', 'new')} for f in ov['files']], 'deleted': ov.get('deleted', [])})
        if p == '/__qa/overlay.bin':
            with OVERLAY_LOCK:
                return self.send(200, ov['blob'], 'application/octet-stream')
        if p == '/__qa/overlay.list':
            with OVERLAY_LOCK:
                build_overlay(repo=q.get('repo', ['1'])[0] != '0',
                          extra=[d for d in ','.join(q.get('overlay', [])).split(',') if d], token='list')
            return self.send(200, [{k: f[k] for k in ('path', 'new', 'src')} for f in OVERLAYS['list']['files']])
        if p == '/__qa/cmd':
            try:
                cmd = CMDS.get_nowait()
            except queue.Empty:
                return self.send(200, '', 'text/plain')
            return self.send(200, cmd)
        if p == '/__qa/ping':
            return self.send(200, {'ok': True})
        name = p.lstrip('/')
        if name in ('otclient.js', 'otclient.wasm', 'otclient.data', 'versao.txt'):
            path = os.path.join(ARGS.release, name)
            ctype = {'js': 'text/javascript', 'wasm': 'application/wasm'}.get(name.rsplit('.', 1)[1], 'application/octet-stream')
            size = os.path.getsize(path)
            # (a build in blocks asks for pieces of otclient.data)
            piece = re.match(r'bytes=(\d+)-(\d*)$', self.headers.get('Range') or '')
            first, last = (int(piece[1]), min(int(piece[2] or size), size - 1)) if piece else (0, size - 1)
            if piece and first > last:
                return self.send(416, {'error': 'range'})
            self.send_response(206 if piece else 200)
            if piece:
                self.send_header('Content-Range', 'bytes %d-%d/%d' % (first, last, size))
            left = last - first + 1
            self.hdrs(ctype, left, cache=False)
            self.end_headers()
            if self.command != 'HEAD':
                with open(path, 'rb') as f:
                    f.seek(first)
                    while left:
                        b = f.read(min(left, 1 << 20))
                        if not b:
                            break
                        self.wfile.write(b)
                        left -= len(b)
            return
        log('404 GET', self.path)
        return self.send(404, {'error': 'not found'})

    def do_POST(self):
        p = urllib.parse.urlsplit(self.path).path
        raw = self.body()
        if p == '/login.php':
            try:
                body = json.loads(raw or b'{}')
            except ValueError:
                body = {}
            try:
                ans = login(body)
            except Exception as e:  # noqa
                log('login.php error:', e)
                ans = {'errorCode': 3, 'errorMessage': 'local login stand-in failed: %s' % e}
            if body.get('type') == 'login':
                log('login.php: %s -> %s' % (body.get('email') or body.get('accountname'),
                                             'error ' + ans['errorMessage'] if 'errorCode' in ans else
                                             '%d characters' % len(ans['playdata']['characters'])))
            return self.send(200, ans)
        if p == '/plugins/brevesot/crash.php':
            log('crash report posted:', raw[:2000].decode('utf-8', 'replace'))
            with open(os.path.join(ARGS.env, 'logs', 'crash-reports.log'), 'ab') as f:
                f.write(raw + b'\n')
            return self.send(200, {'ok': True})
        if p == '/__qa/result':
            try:
                r = json.loads(raw)
            except ValueError:
                return self.send(400, {})
            with RESULTS_COND:
                RESULTS[str(r.get('id'))] = r
                RESULTS_COND.notify_all()
            return self.send(200, {})
        if p == '/__qa/eval':
            try:
                req = json.loads(raw)
            except ValueError:
                return self.send(400, {'error': 'json body {code, timeout}'})
            CMD_SEQ[0] += 1
            cid = str(CMD_SEQ[0])
            CMDS.put({'id': cid, 'code': req.get('code', '')})
            deadline = time.time() + float(req.get('timeout', 15))
            with RESULTS_COND:
                while cid not in RESULTS and time.time() < deadline:
                    RESULTS_COND.wait(deadline - time.time())
                r = RESULTS.pop(cid, None)
            if r is None:
                return self.send(504, {'id': cid, 'ok': False, 'result': 'timeout: the client did not pick it up (is the qa_hook mod loaded?)'})
            return self.send(200, r)
        log('404 POST', self.path, raw[:200])
        return self.send(404, {'error': 'not found'})


def main():
    global ARGS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    env = os.path.dirname(HERE)
    ap.add_argument('--port', type=int, default=80)
    ap.add_argument('--env', default=env)
    ap.add_argument('--release', default=os.environ.get('BROWSER_TEST_RELEASE') or os.path.join(env, 'downloads', 'release'))
    ap.add_argument('--repo', default=os.environ.get('CLIENT_REPO') or os.path.dirname(os.path.dirname(env)),
                    help="client checkout to overlay ('' = none)")
    ap.add_argument('--overlay', action='append', help='extra directory mirroring the package root (repeatable)')
    ap.add_argument('--no-hook', action='store_true')
    ap.add_argument('--world', default='Mythos')
    ap.add_argument('--game-port', type=int, default=7172)
    ap.add_argument('--db-host', default=os.environ.get('DB_HOST', '127.0.0.1'))
    ap.add_argument('--db-port', default=os.environ.get('DB_PORT', '3306'))
    ap.add_argument('--db', default=os.environ.get('DB_NAME', 'canary'))
    ap.add_argument('--db-user', default=os.environ.get('DB_USER', 'canary'))
    ap.add_argument('--db-pass', default=os.environ.get('DB_PASS', 'testpass123'))
    ap.add_argument('-v', '--verbose', action='store_true')
    ARGS = ap.parse_args()
    if ARGS.db_host not in ('127.0.0.1', 'localhost'):
        raise SystemExit('refusing: --db-host %s is not 127.0.0.1/localhost (local test database only)' % ARGS.db_host)
    os.makedirs(os.path.join(ARGS.env, 'logs'), exist_ok=True)
    load_packed()
    build_overlay(token='startup')
    srv = ThreadingHTTPServer(('127.0.0.1', ARGS.port), H)
    srv.daemon_threads = True
    log('serving http://127.0.0.1:%d/  (release %s)' % (ARGS.port, ARGS.release))
    srv.serve_forever()


if __name__ == '__main__':
    main()
