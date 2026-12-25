"""The slicing engine, the keychain and the firewall on a real Mac."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
SHOTS = Path(os.environ['DEJAVU_SHOTS'])
SHOTS.mkdir(parents=True, exist_ok=True)
data = Path(os.environ['RUNNER_TEMP']) / 'data'
os.environ['DEJAVU_DATA_DIR'] = str(data)
sys.path.insert(0, str(ROOT / 'backend'))
import engine_installer
import ai_vault

print('keychain:', flush=True)
for text in ('sk-test_ABC.123', 'odd key with spaces'):
    try:
        record = ai_vault.seal('labtest', text)
        ai_vault.forget_cache()
        print(' seal', {k: v for k, v in record.items() if k != 'data'} if isinstance(record, dict) else record, ai_vault._problem)
        print(' open', ai_vault.open_('labtest', record) == text)
        print(' drop', ai_vault.drop('labtest', record))
        ai_vault.forget_cache()
        print(' open after', ai_vault.open_('labtest', record))
    except Exception as exc:
        print(' ', repr(exc))
for args in (['delete-generic-password', '-s', 'nothing-here', '-a', 'x'], ['find-generic-password', '-s', 'nothing-here', '-w']):
    r = subprocess.run(['security'] + args, capture_output=True, text=True)
    print(' security', args[0], r.returncode, r.stderr.strip()[:120])
print(subprocess.run(['ssh', '-V'], capture_output=True, text=True).stderr)

began = time.time()
engine_installer.install()
state = engine_installer.wait(420)
print('install', round(time.time() - began), json.dumps(state, default=str)[:1500], flush=True)
program = engine_installer.managed_program()
print('program', program)
if program:
    r = subprocess.run([sys.executable, str(ROOT / 'tools/engine-selftest.py'), '--engine', program],
                       capture_output=True, text=True, timeout=600)
    print(r.stdout[-5000:], r.stderr[-1500:], 'exit', r.returncode, flush=True)
subprocess.run(['screencapture', '-x', str(SHOTS / 'engine.png')])

fw = '/usr/libexec/ApplicationFirewall/socketfilterfw'
subprocess.run(['sudo', fw, '--setglobalstate', 'on'])
r = subprocess.run(['sh', str(ROOT / 'frontend/install.sh')], env=dict(os.environ, DEJAVU_OWN_PYTHON='1', DEJAVU_NO_BROWSER='1',
                   DEJAVU_DATA_DIR=''), capture_output=True, text=True, timeout=300)
print(r.stdout[-900:], r.stderr[-300:])
time.sleep(8)
subprocess.run(['screencapture', '-x', str(SHOTS / 'firewall.png')])
print(subprocess.run(['osascript', '-e', 'tell application "System Events" to get value of every static text of every window of process "UserNotificationCenter"'], capture_output=True, text=True))
print(subprocess.run(['sudo', fw, '--listapps'], capture_output=True, text=True).stdout[-700:])
