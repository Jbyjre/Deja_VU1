"""Opens Deja Vu1 in the real Safari of a Mac: setup with a stand-in printer,
then every screen in the sidebar and in Settings.

    python3 tools/safari-check.py              pictures only of what fails
    python3 tools/safari-check.py --shots DIR  a picture of every screen

Needs a Mac with "sudo safaridriver --enable" done once, and Safari closed. It
uses a data folder and a port of its own.
"""
import argparse
import base64
import functools
import http.server
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))
SETTINGS = ('connection', 'look', 'prefs', 'phone', 'security', 'alerts', 'tester', 'updates',
            'plugins', 'yours', 'advanced', 'help')
# What Safari says when a page is closed while it still waits for something.
HARMLESS = re.compile(r'ResizeObserver loop|Load failed|AbortError|cancelled')
failed = []


def check(ok, words, detail=''):
    print(('ok    ' if ok else 'FAIL  ') + words + (f'\n      {detail}' if detail and not ok else ''),
          flush=True)
    if not ok:
        failed.append(words)
    return ok


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def answers(url, seconds=40):
    for _ in range(seconds * 4):
        try:
            return LOCAL.open(url, timeout=2).read()
        except OSError:
            time.sleep(0.25)
    raise SystemExit(f'Nothing answered at {url}')


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Safari:
    """The few WebDriver requests this needs."""

    def __init__(self, port):
        self.base = f'http://127.0.0.1:{port}'
        made = self.ask('POST', '/session', {
            'capabilities': {'alwaysMatch': {'browserName': 'safari'}}})
        self.version = made['capabilities'].get('browserVersion', '?')
        self.base += f"/session/{made['sessionId']}"

    def ask(self, method, path, body=None):
        request = urllib.request.Request(
            self.base + path, method=method, headers={'Content-Type': 'application/json'},
            data=None if body is None else json.dumps(body).encode())
        try:
            with LOCAL.open(request, timeout=60) as reply:
                return json.loads(reply.read())['value']
        except urllib.error.HTTPError as exc:
            raise RuntimeError(json.loads(exc.read())['value']['message']) from None

    def open(self, url):
        self.ask('POST', '/url', {'url': url})

    def run(self, script, *args):
        return self.ask('POST', '/execute/sync', {'script': script, 'args': list(args)})

    def wait(self, script, seconds=20, *args):
        for _ in range(seconds * 4):
            found = self.run(script, *args)
            if found:
                return found
            time.sleep(0.25)
        return None

    def press(self, selector):
        return self.wait('const e = document.querySelector(arguments[0]);'
                         'if (!e || e.disabled) return false; e.click(); return true;', 10, selector)

    def fill(self, selector, text):
        return self.run('const e = document.querySelector(arguments[0]); e.value = arguments[1];'
                        "e.dispatchEvent(new Event('input', { bubbles: true }));", selector, text)

    def picture(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(self.ask('GET', '/screenshot')))


# Errors while a page loads come before any WebDriver script, so every script is
# read once more for words this Safari doesn't know. The app's own pages don't
# allow that, so it happens on a page of its own.
UNREADABLE = '''
return arguments[0].filter(name => {
  const r = new XMLHttpRequest();
  r.open('GET', name, false);
  r.send();
  try { new Function(r.responseText); return false; } catch (e) { return true; }
});'''
LISTEN = '''
window.dvErrors = [];
addEventListener('error', e => dvErrors.push(e.message + ' ' + (e.filename || '').split('/').pop() + ':' + e.lineno));
addEventListener('unhandledrejection', e => dvErrors.push(String((e.reason && e.reason.stack) || e.reason).slice(0, 200)));'''
LOOK = '''
const main = document.querySelector('main') || document.body, words = main.innerText;
return {
  chars: words.length,
  odd: (words.match(/[^\\n]*(\\bundefined\\b|\\bNaN\\b|\\[object )[^\\n]*/g) || []).slice(0, 3),
  over: document.documentElement.scrollWidth - innerWidth,
  errors: dvErrors.splice(0)
};'''


def places():
    text = (ROOT / 'frontend' / 'rail.js').read_text(encoding='utf-8')
    rows = re.findall(r"\['(\w+)', '([^']+)', '\w+', '(\w+)', (?:'(\w+)'|null)", text)
    listed = [(name, tab, section) for name, _, tab, section in rows if tab != 'modules']
    return listed + [('settings-' + s, 'modules', s) for s in SETTINGS]


def scripts(safari):
    page = (ROOT / 'frontend' / 'index.html').read_text(encoding='utf-8')
    names = re.findall(r'<script src="([\w./-]+)', page)
    files = functools.partial(Quiet, directory=str(ROOT / 'frontend'))
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), files)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    safari.open(f'http://127.0.0.1:{server.server_address[1]}/llms.txt')
    unreadable = safari.run(UNREADABLE, names)
    check(names and not unreadable, f'Safari reads all {len(names)} scripts', unreadable)
    server.shutdown()


def setup(safari, printer, shots):
    check(safari.wait("return !!document.querySelector('#setup-dialog[open]')"),
          'Setup opens by itself')
    safari.run(LISTEN)
    # The language and the welcome come before the printer.
    for _ in range(3):
        safari.press('#setup-next')
        if safari.wait("return !!document.getElementById('setup-manual')", 3):
            break
    if shots:
        safari.picture(shots / 'setup-looking.png')
    safari.wait("return !!document.querySelector('#setup-find, #setup-network')", 40)
    if shots:
        safari.picture(shots / 'setup-printer.png')
    safari.run("document.getElementById('setup-manual').open = true")
    safari.fill('#setup-url', printer)
    safari.press('#setup-test')
    line = safari.wait("const e = document.querySelector('[data-setup-added]');"
                       "return e && /bed is at/.test(e.textContent) && e.textContent", 20)
    check(line, 'A typed address connects the printer and shows a reading')
    if shots:
        safari.picture(shots / 'setup-connected.png')
    for name in ('look', 'phone', 'ready'):
        safari.press('#setup-next')
        time.sleep(1.2)
        if shots:
            safari.picture(shots / f'setup-{name}.png')
    safari.press('#setup-next')
    check(safari.wait("return !document.querySelector('#setup-dialog[open]')", 10), 'Setup ends')


def screens(safari, shots):
    good = 0
    for name, tab, section in places():
        safari.run('showTab(arguments[0]); if (arguments[1]) Sections.choose(arguments[0], arguments[1]);'
                   'scrollTo(0, 0);', tab, section)
        time.sleep(1.2)
        seen = safari.run(LOOK)
        errors = [e for e in seen['errors'] if not HARMLESS.search(e)]
        fine = not errors and not seen['odd'] and seen['over'] <= 0 and seen['chars'] > 40
        if shots or not fine:
            safari.picture((shots or Path(tempfile.gettempdir())) / f'{name}.png')
        good += fine
        if not fine:
            check(False, f'The {name} screen', {**seen, 'errors': errors})
    check(good, f'{good} screens open without an error')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--shots', type=Path)
    args = ap.parse_args()
    data, port, driver_port = tempfile.mkdtemp(prefix='dejavu1-safari-'), free_port(), free_port()
    env = dict(os.environ, DEJAVU_DATA_DIR=data, PORT=str(port), DEJAVU_NO_BROWSER='1',
               DEJAVU_TESTER='0')
    quiet = {'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL}
    running = [
        subprocess.Popen([sys.executable, str(ROOT / 'backend' / 'app.py')], env=env, **quiet),
        subprocess.Popen([sys.executable, str(ROOT / 'tools' / 'stand-in-printer.py')],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True),
        subprocess.Popen(['safaridriver', '-p', str(driver_port)], **quiet),
    ]
    safari = None
    try:
        printer = running[1].stdout.readline().strip()
        answers(f'http://127.0.0.1:{port}/api/app/alive')
        answers(f'http://127.0.0.1:{driver_port}/status')
        safari = Safari(driver_port)
        print(f'Safari {safari.version}')
        safari.ask('POST', '/window/rect', {'x': 0, 'y': 0, 'width': 1366, 'height': 900})
        scripts(safari)
        safari.open(f'http://localhost:{port}/')
        setup(safari, printer, args.shots)
        screens(safari, args.shots)
    finally:
        if safari:
            safari.ask('DELETE', '')
        for program in running:
            program.terminate()
    print(f'{len(failed)} failed' if failed else 'Everything works in Safari')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
