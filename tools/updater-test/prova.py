# Only for the test branch: the real Windows client, updating for real from a
# server on this machine (and once from GitHub), from the published zip on.
import collections, hashlib, http.server, json, os, random, shutil, socket, subprocess, sys, threading, time, urllib.request, zipfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
W = r'C:\prova'; EXE = 'Mythos DirectX.exe'; ROOT = os.getcwd(); PORT = 8077
os.makedirs(W, exist_ok=True); os.makedirs('fotos', exist_ok=True)
REPO = W + r'\repo'
state = dict(delay=0.2, mode='ok', simul=None)
lock = threading.Lock(); st = {}
def reset(): st.update(n=0, now=0, max=0, first=None, last=None, faults=collections.Counter(), maxafter=0)
reset()
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def send(self, code, b, length=None):
        self.send_response(code); self.send_header('Content-Length', str(len(b) if length is None else length)); self.send_header('Connection', 'close'); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        p = self.path.split('?')[0].lstrip('/')
        try:
            if p.endswith('manifest.json'):
                m = json.load(open(os.path.join(REPO, p), encoding='utf-8'))
                if state['simul']: m['simultaneos'] = state['simul']
                return self.send(200, json.dumps(m).encode())
            if not p.startswith('objects/'):
                return self.send(200, open(os.path.join(REPO, p), 'rb').read())
            with lock:
                st['n'] += 1; n = st['n']; st['now'] += 1; now = st['now']; st['max'] = max(st['max'], now); st['first'] = st['first'] or time.time()
                if st['faults']: st['maxafter'] = max(st['maxafter'], now)
            try:
                if not os.path.isfile(os.path.join(REPO, p)): print('   not there:', p); return self.send(404, b'')
                b = open(os.path.join(REPO, p), 'rb').read()
                time.sleep(state['delay'])
                mode = state['mode']; f = None
                if mode == 'faults': f = {25: '429', 60: 'drop', 90: 'junk', 120: 'stall', 150: '503', 180: 'half'}.get(n)
                if mode == 'all': f = {3: 'drop', 4: 'drop', 5: 'drop', 6: 'drop', 7: 'drop', 8: 'drop'}.get(n)
                if mode == 'one' and now > 1: f = '429'
                if f:
                    with lock: st['faults'][f] += 1
                    if f in ('429', '503'): return self.send(int(f), b'busy')
                    if f == 'junk': return self.send(200, b'x' * len(b))
                    if f == 'stall': time.sleep(30); return
                    if f == 'half': self.send(200, b[:len(b) // 2], len(b)); 
                    self.connection.shutdown(socket.SHUT_RDWR); return
                self.send(200, b)
            finally:
                with lock: st['now'] -= 1; st['last'] = time.time()
        except (OSError, ConnectionError): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()

sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
def kill(): subprocess.run(['taskkill', '/F', '/IM', EXE], capture_output=True); time.sleep(1.5)
def photo(name):
    ps = "Add-Type -AssemblyName System.Windows.Forms,System.Drawing;$r=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds;$b=New-Object System.Drawing.Bitmap $r.Width,$r.Height;[System.Drawing.Graphics]::FromImage($b).CopyFromScreen($r.Location,[System.Drawing.Point]::Empty,$r.Size);$b.Save('%s')" % os.path.join(ROOT, 'fotos', name + '.png')
    subprocess.Popen(['powershell', '-NoProfile', '-Command', ps], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
def version(d):
    try: return json.load(open(d + r'\versao.json', encoding='utf-8-sig'))['versao']
    except Exception: return None
def lines(d):
    out = []
    for f in os.listdir(d):
        if f.endswith('.log'):
            try: out += [l.strip() for l in open(os.path.join(d, f), encoding='latin-1') if '[Updater]' in l or 'ERROR' in l]
            except OSError: pass
    return out
results = []
def scenario(name, d, target, manifest=None, github=False, limit=420, shot=None, killat=None, expect=None, av=None, settle=8, blocked=False):
    kill(); reset(); env = dict(os.environ)
    env.pop('MYTHOS_UPDATE_URL', None)
    if not github: env['MYTHOS_UPDATE_URL'] = 'http://127.0.0.1:%d/' % PORT
    before = version(d)
    for f in os.listdir(d):
        if f.endswith('.log'): os.remove(os.path.join(d, f))
    t0 = time.time(); subprocess.Popen([d + '\\' + EXE], cwd=d, env=env)
    seen, ok, shots, killed = [], False, False, False; stop = threading.Event(); exe = os.path.join(d, EXE); oldsha = sha(exe)
    if av: threading.Thread(target=av, args=(d, exe, stop, target), daemon=True).start()
    while time.time() - t0 < limit:
        time.sleep(0.4)
        for l in lines(d):
            if l not in seen: seen.append(l)
        if shot and st['n'] > 60 and not shots: shots = True; photo(shot)
        if killat and st['n'] >= killat and not killed:
            killed = True; kill(); print('   killed in the middle, version still', version(d)); subprocess.Popen([d + '\\' + EXE], cwd=d, env=env)
        if version(d) == target and any(('up to date (version %d)' % target) in l for l in seen if 'Updater' in l): ok = True; break
        if blocked and any('gone right after' in l for l in seen): ok = True; break
    stop.set(); time.sleep(settle)
    for l in lines(d):
        if l not in seen: seen.append(l)
    alive = EXE in subprocess.run(['tasklist'], capture_output=True, text=True, errors='replace').stdout
    if shot: photo(shot + '-depois'); time.sleep(3)
    kill()
    m = json.load(open(manifest or REPO + r'\directx\manifest.json', encoding='utf-8'))
    bad = [p for p, i in m['files'].items() if not os.path.exists(os.path.join(d, p)) or sha(os.path.join(d, p)) != i['sha256']]
    if blocked: bad = [] if sha(exe) == oldsha and version(d) == before else ['the old program is not back']
    secs = (st['last'] - st['first']) if st['first'] and st['last'] else 0
    good = ok and alive and not bad and (expect is None or expect())
    results.append((good, name))
    print('%s %s: version %s -> %s, open after=%s, %d requests in %.1f s, up to %d at a time, faults %s, at a time after a fault %d, wrong files %d %s' % (
        'PASSED' if good else 'FAILED', name, before, version(d), alive, st['n'], secs, st['max'], dict(st['faults']), st['maxafter'], len(bad), bad[:4]))
    for l in seen[:4] + ['...'] + seen[-14:] if len(seen) > 18 else seen: print('     ', l[:170])

def publish(folder, number):
    env = {k: v for k, v in os.environ.items() if k.upper() != 'PSMODULEPATH'} # (PowerShell 7's folders: Get-FileHash not found)
    r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ROOT + r'\tools\publicar-atualizacao.ps1', '-Canal', 'directx', '-Pasta', folder, '-Repo', REPO, '-Remoto', W + r'\remoto.git', '-SemEnviar'], capture_output=True, text=True, errors='replace', env=env)
    print(r.stdout[-700:], r.stderr[-500:])
    now = json.load(open(REPO + r'\directx\manifest.json', encoding='utf-8'))['versao']
    if r.returncode or now != number: print('THE TEST ITSELF: version %d not published (%s)' % (number, now)); sys.exit(2)
def git(*a, cwd=None): subprocess.run(['git', *a], cwd=cwd, check=True, capture_output=True)

git('config', '--global', 'user.email', 'teste@example.com'); git('config', '--global', 'user.name', 'teste')
raw = 'https://raw.githubusercontent.com/murilobreve/mythos-client/main/directx/manifest.json'
live = urllib.request.urlopen(raw).read(); open(W + r'\live.json', 'wb').write(live); LIVE = json.loads(live)['versao']
git('init', '-q', '--bare', '-b', 'main', W + r'\remoto.git'); git('init', '-q', '-b', 'main', W + r'\seed')
os.makedirs(W + r'\seed\directx'); open(W + r'\seed\directx\manifest.json', 'wb').write(live); open(W + r'\seed\.gitattributes', 'w', newline='\n').write('* -text\n')
git('add', '-A', cwd=W + r'\seed'); git('commit', '-q', '-m', 'live', cwd=W + r'\seed'); git('push', '-q', W + r'\remoto.git', 'main', cwd=W + r'\seed')
dist = os.path.join(ROOT, 'dist', 'Mythos DirectX')
NEW = LIVE + 1; publish(dist, NEW)
z = W + r'\client.zip'; urllib.request.urlretrieve('https://github.com/murilobreve/mythos-client/releases/download/instalador/Mythos-DirectX.zip', z)
zipfile.ZipFile(z).extractall(W + r'\a'); A = os.path.join(W, 'a', os.listdir(W + r'\a')[0]); os.remove(z)
print('published zip: version', version(A), 'live', LIVE, 'next', NEW, os.listdir(A)[:12])

scenario('1 the client players have today gets the next version', A, NEW, shot='1-antigo')
B, C, D, E_, F = (W + '\\' + x for x in 'bcdef')
for x in (B, C, D, E_, F): shutil.copytree(A, x)
nxt = W + r'\next'; shutil.copytree(dist, nxt); os.makedirs(nxt + r'\data\images\zz_prova'); random.seed(1)
for i in range(500): open(nxt + r'\data\images\zz_prova\%03d.bin' % i, 'wb').write(random.randbytes(random.randint(3000, 40000)))
open(nxt + '\\' + EXE, 'ab').write(b'\0'); publish(nxt, NEW + 1)
G = W + r'\g'; shutil.copytree(B, G)
scenario('2 the new client, the version after (500 files and the .exe)', A, NEW + 1, shot='2-novo', expect=lambda: st['max'] == 6)
def takes_away(d, exe, stop, target):
    size = os.path.getsize(nxt + '\\' + EXE)
    while not stop.is_set():
        try:
            if os.path.getsize(exe) == size: os.remove(exe); print('   antivirus: the new program taken away')
        except OSError: pass
        time.sleep(0.3)
def takes_away_late(d, exe, stop, target):
    while version(d) != target: time.sleep(0.02)
    os.remove(exe); print('   antivirus: the new program taken away just before it opens')
def holds(d, exe, stop, target):
    f = open(d + r'\versao.json'); 
    while st['n'] < 502 or st['now']: time.sleep(0.05)
    time.sleep(4.5); f.close(); print('   antivirus: file let go')
H1, H2 = W + r'\h1', W + r'\h2'
for x in (H1, H2): shutil.copytree(B, x)
state['delay'] = 0.05
scenario('9 an antivirus takes the new program away', H1, NEW + 1, av=takes_away, blocked=True, shot='9-antivirus')
scenario('9b the player allowed the folder and opened again', H1, NEW + 1)
scenario('10 it is taken away only when it was about to open', H2, NEW + 1, av=takes_away_late, settle=45)
scenario('11 a file held for some seconds', G, NEW + 1, av=holds, expect=lambda: True)
state['delay'] = 0.2
shutil.rmtree(G); shutil.copytree(B, G)
state['simul'] = 1
scenario('3 the same, switched off in the manifest', B, NEW + 1, expect=lambda: st['max'] == 1)
state.update(simul=None, delay=0.05, mode='faults')
scenario('4 the server fails in six ways on the way', C, NEW + 1, expect=lambda: sum(st['faults'].values()) == 6)
state['mode'] = 'all'
scenario('5 the connection drops with everything on its way', D, NEW + 1, expect=lambda: st['faults']['drop'] == 6)
state['mode'] = 'one'
scenario('6 a network that takes one connection at a time', E_, NEW + 1, expect=lambda: st['faults']['429'] > 0)
state.update(mode='ok', delay=0.1)
scenario('7 closed in the middle and opened again', G, NEW + 1, killat=150)
info = json.load(open(F + r'\versao.json', encoding='utf-8-sig')); info['versao'] = LIVE - 1; json.dump(info, open(F + r'\versao.json', 'w'))
gone = [p for p in json.loads(live)['files'] if p.startswith('modules/') and p.endswith('.png')][:400]
for p in gone:
    if os.path.exists(os.path.join(F, p)): os.remove(os.path.join(F, p))
scenario('8 from the real GitHub', F, LIVE, manifest=W + r'\live.json', github=True)
print(); [print('PASSED' if g else 'FAILED', n) for g, n in results]
sys.exit(0 if all(g for g, _ in results) else 1)
