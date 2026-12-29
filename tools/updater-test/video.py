# Only for the test branch: the real Windows client losing its video card.
import ctypes, os, re, shutil, subprocess, sys, time
from ctypes import wintypes
sys.stdout.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
EXE = 'Mythos DirectX.exe'; ROOT = os.getcwd(); D = r'C:\video\Mythos DirectX'
os.makedirs('fotos', exist_ok=True); shutil.copytree(os.path.join(ROOT, 'dist', 'Mythos DirectX'), D)
u = ctypes.windll.user32
def pids():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq ' + EXE, '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace').stdout
    return [int(m) for m in re.findall(r'"Mythos DirectX.exe","(\d+)"', out)]
def windows():
    found = []; P = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def each(h, _):
        if u.IsWindowVisible(h):
            p = wintypes.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p)); t = ctypes.create_unicode_buffer(200); u.GetWindowTextW(h, t, 200); c = ctypes.create_unicode_buffer(100); u.GetClassNameW(h, c, 100)
            found.append((p.value, t.value, c.value, h))
        return True
    u.EnumWindows(P(each), 0); return found
def mine(): ps = pids(); return [w for w in windows() if w[0] in ps]
def boxes(): return [w[1] for w in mine() if w[2] == '#32770']
def kill(): subprocess.run(['taskkill', '/F', '/IM', EXE], capture_output=True); time.sleep(1.5)
def photo(name):
    ps = "Add-Type -AssemblyName System.Windows.Forms,System.Drawing;$r=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds;$b=New-Object System.Drawing.Bitmap $r.Width,$r.Height;[System.Drawing.Graphics]::FromImage($b).CopyFromScreen($r.Location,[System.Drawing.Point]::Empty,$r.Size);$b.Save('%s')" % os.path.join(ROOT, 'fotos', name + '.png')
    subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True)
def logs():
    out = []
    for r, _, fs in os.walk(D):
        for f in fs:
            if f.endswith('.log'):
                try: out += [f + ': ' + l.strip()[:230] for l in open(os.path.join(r, f), encoding='latin-1') if re.search(r'video card lost|\[test\]|critical|EGL|crash report', l)]
                except OSError: pass
    return out
def clean():
    for r, _, fs in os.walk(D):
        for f in fs:
            if f.endswith('.log') or f.endswith('.dmp'): os.remove(os.path.join(r, f))
results = []
def scenario(name, way, chain=1, resize=False, limit=60, shot=None, act=None):
    kill(); clean(); env = dict(os.environ); env.pop('MYTHOS_VIDEO_LOST', None); env['MYTHOS_UPDATE_URL'] = 'http://127.0.0.1:9/'
    if way: env['MYTHOS_TEST_VIDEO_LOSS'] = way
    subprocess.Popen([D + '\\' + EXE], cwd=D, env=env); t0 = time.time(); seen = []; when = []; bad = set(); resized = set()
    while time.time() - t0 < limit * chain:
        ps = pids()
        for p in ps:
            if p not in seen: seen.append(p); when.append(round(time.time() - t0, 1))
        for b in boxes():
            if b != 'Mythos' or chain < 4: bad.add(b)
        if act and time.time() - t0 > 15: act(); act = None
        # only after the log says that the card is gone: a frame alone must not notice it here
        if resize and len(seen) == 1 and not resized and any('[test] way draw' in l for l in logs()):
            time.sleep(3); print('      3 s after the loss, before the new size: noticed =', any('video card lost' in l for l in logs()))
            for w in mine():
                if w[2] != '#32770': resized.add(w[0]); u.ShowWindow(w[3], 3)
        if len(seen) > chain or (chain == 4 and 'Mythos' in boxes()): break
        time.sleep(0.25)
    if chain == 4: ok = len(seen) == 4 and boxes() == ['Mythos']; time.sleep(12); ok = ok and boxes() == ['Mythos'] and len(pids()) == 1
    else: ok = len(seen) == 2; time.sleep(6); ok = ok and seen[0] not in pids() and seen[1] in pids()
    if shot: photo(shot)
    dumps = [f for r, _, fs in os.walk(D) for f in fs if f.endswith('.dmp') or f == 'crashreport.log']
    good = ok and not bad and not dumps
    results.append((good, name)); print('%s %s: games %s opened at %s s, raw messages %s, dumps %s, windows %s' % ('PASSED' if good else 'FAILED', name, seen, when, sorted(bad), dumps, [w[1:3] for w in mine()]))
    for l in logs()[:14]: print('     ', l)
    kill(); return good
if '--real' not in sys.argv:
    scenario('1 the card is lost once, noticed at the next frame', 'swap:8', shot='1-aviso')
    if '--one' not in sys.argv:
        scenario('2 lost each time: three new games, then the message', 'swap:8', chain=4, shot='2-limite')
        scenario('3 a context lost while the frames say nothing', 'draw:12')
        scenario('4 the scripts never answer again', 'hang:8')
        scenario('5 a crash on the way', 'crash:8')
else:
    def tdr():
        for c in (['dxcap', '-forcetdr'],):
            try: r = subprocess.run(c, capture_output=True, text=True, errors='replace', timeout=60); print('  ', c, r.returncode, (r.stdout + r.stderr)[-300:])
            except Exception as e: print('  ', c, e)
    scenario('6 a real loss, the driver stopped by Windows', None, act=tdr)
print(); [print('PASSED' if g else 'FAILED', n) for g, n in results]
sys.exit(0 if all(g for g, _ in results) else 1)
