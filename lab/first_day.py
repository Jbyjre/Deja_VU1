"""What a new Mac owner does, with a picture after every step: the line in a
real Terminal window, setup in the real Safari, the question from macOS,
quitting Terminal, the slicing engine, the firewall."""
import importlib.util
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), ROOT / 'tools' / (name + '.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ic, sc = load('install-check'), load('safari-check')
SHOTS = Path(os.environ['DEJAVU_SHOTS'])
SHOTS.mkdir(parents=True, exist_ok=True)
n = [0]


def shot(name):
    n[0] += 1
    subprocess.run(['screencapture', '-x', str(SHOTS / f'{n[0]:02d}-{name}.png')])


def alive():
    try:
        return ic.ask('/api/app/alive')
    except (OSError, ValueError):
        return {}


def windows():
    script = ('tell application "System Events" to get {name, name of every window} of '
              '(every process whose background only is false)')
    r = subprocess.run(['osascript', '-e', script], capture_output=True, text=True)
    print('windows:', r.stdout.strip()[:600], r.stderr.strip()[:200], flush=True)


BEGAN = time.time()


def questions():
    script = ('tell application "System Events" to get value of every static text of every window of '
              'process "UserNotificationCenter"')
    done = subprocess.run(['osascript', '-e', script], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else ''


def watch():
    before = ''
    while True:
        now = questions()
        if now != before:
            print(f'[{time.time() - BEGAN:.0f} s] macOS asks: {now[:500] or "nothing"}', flush=True)
            before = now
        time.sleep(1)


def main():
    threading.Thread(target=watch, daemon=True).start()
    work = Path(os.environ.get('RUNNER_TEMP', '/tmp')) / 'first-day'
    work.mkdir(exist_ok=True)
    person = ic.Person(work, True)
    line = work / 'install.command'
    keep = 'PATH=/usr/bin:/bin:/usr/sbin:/sbin'        # a Mac without developer extras
    import platform
    if platform.machine() == 'arm64':
        keep += ' DEJAVU_OWN_PYTHON=1'
    line.write_text(f'#!/bin/sh\nexport {keep} DEJAVU_ZIP="{person.zip}" NO_PROXY=127.0.0.1\n'
                    f'cd ~; clear\ncurl -fsSL http://127.0.0.1:{person.site}/install.sh | sh\n')
    line.chmod(0o755)
    began = time.time()
    subprocess.run(['open', str(line)])
    ok = ic.wait_for(lambda: alive().get('ready', alive()), 240)
    print('up after', round(time.time() - began), 's', alive(), flush=True)
    ic.check(ok and alive().get('started_by') == 'mac-app', 'The line in a real Terminal starts the app', alive())
    shot('just-up')
    time.sleep(6)
    shot('six-seconds-later')
    windows()

    quiet = ("import runpy, socket, sys; socket.getfqdn = lambda *a: 'localhost'; "
             "sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')")
    printer = subprocess.Popen([sys.executable, '-c', quiet, str(ROOT / 'tools/stand-in-printer.py')],
                               stdout=subprocess.PIPE, text=True)
    address = printer.stdout.readline().strip()
    time.sleep(15)
    shot('twenty-seconds-later')
    subprocess.run(['pkill', '-x', 'Safari'])
    time.sleep(3)
    driver = subprocess.Popen(['safaridriver', '-p', '4455'])
    sc.answers('http://127.0.0.1:4455/status')
    try:
        s = sc.Safari(4455)
        s.ask('POST', '/window/rect', {'x': 60, 'y': 40, 'width': 1300, 'height': 900})
        s.open('http://localhost:8000/')
        s.wait("return !!document.querySelector('#setup-dialog[open]')")
        for _ in range(5):
            if s.run("return !!document.getElementById('setup-found')"):
                break
            s.press('#setup-next')
            time.sleep(1.5)
        time.sleep(7)
        shot('setup-with-question')
        s.picture(SHOTS / 'page-with-question.png')
        print('blocked:', ic.ask('/api/printers/network'), flush=True)
        print('shown:', s.run("return document.getElementById('setup-found').innerText"), flush=True)
        if ic.ask('/api/printers/network')['blocked']:
            ic.check(ic.wait_for(lambda: ic.press('Allow'), 10), 'Allow can be pressed')
            time.sleep(5)
            shot('after-allow')
            s.picture(SHOTS / 'page-after-allow.png')
            ic.check(not ic.ask('/api/printers/network')['blocked'], 'The network is open after Allow')
            print('second question:', ic.press('Allow'), flush=True)
            print('shown:', s.run("return document.getElementById('setup-found').innerText"), flush=True)
        s.run("document.getElementById('setup-manual').open = true")
        s.fill('#setup-url', address)
        s.press('#setup-test')
        ic.check(s.wait("const e = document.querySelector('[data-setup-added]'); return e && e.textContent", 20),
                 'The printer connects')
        shot('connected')
        for name in ('look', 'phone', 'ready'):
            s.press('#setup-next')
            time.sleep(1.5)
            shot('setup-' + name)
        print('ready page:', s.run("return document.getElementById('setup-dialog').innerText"), flush=True)
        s.press('#setup-next')
        time.sleep(3)
        shot('dashboard')
        s.ask('DELETE', '')
    except Exception as exc:                          # pictures still matter
        ic.check(False, 'Setup in Safari', repr(exc))
    driver.terminate()

    subprocess.run(['osascript', '-e', 'tell application "Terminal" to quit'], timeout=60)
    time.sleep(6)
    shot('terminal-quit')
    ic.check(alive(), 'It keeps running after Terminal quits')
    ic.check(not ic.ask('/api/printers/network')['blocked'], 'and still reaches the network')

    # the engine
    began = time.time()
    try:
        print('engine:', json.dumps(ic.ask('/api/slicer/engine/install', body={}))[:300], flush=True)
        state = {}
        for _ in range(420):
            time.sleep(1)
            full = ic.ask('/api/slicer/engine')
            state = full.get('job') or {}
            if state.get('state') in ('done', 'failed', 'cancelled'):
                break
        print('engine after', round(time.time() - began), 's:', json.dumps(state)[:900], flush=True)
        ic.check(state.get('state') == 'done', 'The slicing engine installs', json.dumps(state)[:900])
    except Exception as exc:
        ic.check(False, 'The slicing engine installs', repr(exc))
    shot('engine')
    windows()
    data = Path.home() / 'Deja_VU1/backend/data/engine'
    found = list(data.glob('v*/*.app/Contents/MacOS/*'))
    print('programs:', found, flush=True)
    for program in [f for f in found if 'orca' in f.name.lower()]:
        print(subprocess.run(['file', str(program)], capture_output=True, text=True).stdout[:300])
        r = subprocess.run([sys.executable, str(ROOT / 'tools/engine-selftest.py'), '--engine', str(program)],
                           capture_output=True, text=True, timeout=600)
        print(r.stdout[-4000:], r.stderr[-1500:], flush=True)
        ic.check(r.returncode == 0, 'The engine self-test')
    # through the running app, as its own child
    try:
        print('settings:', json.dumps(ic.ask('/api/slicer/settings'))[:1200], flush=True)
    except Exception as exc:
        print('support:', repr(exc))

    # the firewall
    fw = '/usr/libexec/ApplicationFirewall/socketfilterfw'
    subprocess.run(['sudo', fw, '--setglobalstate', 'on'])
    subprocess.run(['sudo', fw, '--setallowsigned', 'on'])
    ic.stop()
    time.sleep(3)
    subprocess.run(['open', '/Applications/Deja Vu1.app'])
    ic.wait_for(alive, 30)
    time.sleep(6)
    shot('firewall')
    windows()
    print(subprocess.run(['sudo', fw, '--listapps'], capture_output=True, text=True).stdout[-900:], flush=True)
    subprocess.run(['sudo', fw, '--setglobalstate', 'off'])
    ic.stop()
    printer.terminate()
    print(f'{len(ic.failed)} failed' if ic.failed else 'A good first day')
    return 1 if ic.failed else 0


sys.exit(main())
