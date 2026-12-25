"""Why is the page white in Safari? The same Safari, one thing taken away at a time."""
import functools
import http.server
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parent.parent
SHOTS = Path(os.environ['DEJAVU_SHOTS'])
SHOTS.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / 'lab'))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(folder, port):
    s = http.server.ThreadingHTTPServer(('127.0.0.1', port), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=s.serve_forever, daemon=True).start()


def shot(name):
    subprocess.run(['screencapture', '-x', str(SHOTS / (name + '.png'))])


def show(name, url, waits=(8,), fresh=True):
    if fresh:
        subprocess.run(['pkill', '-x', 'Safari'])
        time.sleep(1.5)
    subprocess.run(['open', '-a', 'Safari', url])
    done = 0
    for w in waits:
        time.sleep(w - done)
        done = w
        shot(f'{name}-{w}s')


work = Path(os.environ['RUNNER_TEMP']) / 'pages'
shutil.copytree(ROOT / 'frontend', work, ignore=shutil.ignore_patterns('media'))
page = (work / 'index.html').read_text()
(work / 'plain.html').write_text('<!doctype html><title>plain</title><h1 style="font-size:60px;color:#c00">Plain page</h1>')
(work / 'nojs.html').write_text(re.sub(r'<script[^>]*></script>', '', page))
(work / 'nocss.html').write_text(re.sub(r'<link[^>]*stylesheet[^>]*>', '', page))
sheets = work / 'flat'
shutil.copytree(work, sheets, ignore=shutil.ignore_patterns('flat', 'media'))
for css in sheets.rglob('*.css'):
    text = css.read_text()
    css.write_text(re.sub(r'-webkit-backdrop-filter\s*:[^;}]*;?|backdrop-filter\s*:[^;}]*;?', '', text))
serve(work, 9001)

env = dict(os.environ, DEJAVU_DATA_DIR=str(work / 'data'), PORT='8000', DEJAVU_NO_BROWSER='1')
app = subprocess.Popen([sys.executable, str(ROOT / 'backend/app.py')], env=env, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
time.sleep(4)
show('01-plain', 'http://localhost:9001/plain.html', (6,))
show('02-app', 'http://localhost:8000/', (10,))
show('03-welcome', 'http://localhost:9001/welcome.html', (8,))
show('04-nocss', 'http://localhost:9001/nocss.html', (6,))
show('05-apple', 'https://www.apple.com/', (10,))
print(subprocess.run('ls -t ~/Library/Logs/DiagnosticReports /Library/Logs/DiagnosticReports | head -20', shell=True,
                     capture_output=True, text=True).stdout)

# the driver, with Safari closed first
subprocess.run(['pkill', '-x', 'Safari'])
time.sleep(2)
import importlib.util
spec = importlib.util.spec_from_file_location('sc', ROOT / 'tools/safari-check.py')
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)
driver = subprocess.Popen(['safaridriver', '-p', '4455'])
sc.answers('http://127.0.0.1:4455/status')
for turn in range(3):
    try:
        began = time.time()
        s = sc.Safari(4455)
        print('session after', round(time.time() - began), 's, Safari', s.version, flush=True)
        break
    except Exception as exc:
        print('no session:', exc, round(time.time() - began), flush=True)
        shot(f'08-no-session-{turn}')
        subprocess.run(['pkill', '-x', 'Safari'])
        time.sleep(3)
else:
    s = None
if s:
    s.open('http://localhost:8000/')
    time.sleep(6)
    shot('09-driver-screen')
    s.picture(SHOTS / '10-driver-picture.png')
    print(json.dumps(s.run('''
      const b = getComputedStyle(document.body), h = getComputedStyle(document.documentElement);
      const d = document.querySelector('#setup-dialog');
      return {body: [b.visibility, b.opacity, b.display, b.backgroundColor], html: [h.visibility, h.opacity, h.display, h.backgroundColor],
        cls: document.documentElement.className, dialog: d && [d.open, JSON.stringify(d.getBoundingClientRect()), getComputedStyle(d).opacity, d.innerText.slice(0,200)],
        size: [innerWidth, innerHeight, devicePixelRatio], top: (document.elementFromPoint(innerWidth/2, innerHeight/2)||{}).id,
        gl: (() => { try { const c = document.createElement('canvas').getContext('webgl2'); const i = c && c.getExtension('WEBGL_debug_renderer_info'); return c ? c.getParameter(i ? i.UNMASKED_RENDERER_WEBGL : c.RENDERER) : 'none'; } catch (e) { return String(e); } })(),
        ua: navigator.userAgent};''')), flush=True)
    frames = '''window.n = 0; const t = performance.now(); (function f() { window.n++; if (performance.now() - t < 3000) requestAnimationFrame(f); })(); return 1;'''
    s.run(frames)
    time.sleep(3.5)
    print('frames in 3 s:', s.run('return window.n'), flush=True)
    for name, url in (('plain', 'http://localhost:9001/plain.html'), ('welcome', 'http://localhost:9001/welcome.html'),
                      ('nocss', 'http://localhost:9001/nocss.html'), ('noblur', 'http://localhost:9001/flat/index.html?demo')):
        s.open(url)
        time.sleep(4)
        s.picture(SHOTS / f'11-driver-{name}.png')
        shot(f'12-screen-{name}')
        s.run(frames)
        time.sleep(3.5)
        print(name, 'frames in 3 s:', s.run('return window.n'), flush=True)
    s.ask('DELETE', '')
driver.terminate()
app.terminate()
print(subprocess.run(['bash', '-c', "log show --last 6m --style compact --predicate 'process BEGINSWITH \"com.apple.WebKit\" AND (messageType == error OR messageType == fault)' 2>/dev/null | cut -c1-260 | sort -k5 | uniq -c -f6 | sort -rn | head -40"],
                     capture_output=True, text=True).stdout)
