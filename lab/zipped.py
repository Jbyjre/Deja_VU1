"""The ZIP way on a Mac: a quarantined folder, Open Anyway for the .command file only."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('ic', ROOT / 'tools/install-check.py')
ic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ic)
SHOTS = Path(os.environ['DEJAVU_SHOTS'])
SHOTS.mkdir(parents=True, exist_ok=True)


def sh(line):
    try:
        r = subprocess.run(line, shell=True, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        print('$', line, '\n  STILL RUNNING after 60 s', flush=True)
        return None
    print('$', line, '\n ', (r.stdout + r.stderr).strip()[-900:], flush=True)
    return r


def alive():
    try:
        return ic.ask('/api/app/alive')
    except (OSError, ValueError):
        return {}


work = Path(os.environ['RUNNER_TEMP']) / 'zip'
work.mkdir()
person = ic.Person(work, True)
mark = "0081;694cb1f0;Safari;11111111-2222-3333-4444-555555555555"
sh(f"cp {person.zip} ~/Downloads/Deja_VU1.zip; xattr -w com.apple.quarantine '{mark}' ~/Downloads/Deja_VU1.zip")
sh("open -g -a 'Archive Utility' ~/Downloads/Deja_VU1.zip >/dev/null 2>&1 & sleep 12; ls ~/Downloads | head; mv ~/Downloads/Deja_VU1 ~/Deja_VU1; ls -l@ ~/Deja_VU1/start-mac.command")
if not (Path.home() / 'Deja_VU1/start-mac.command').exists():
    sh(f"ditto -x -k ~/Downloads/Deja_VU1.zip ~/; xattr -r -w com.apple.quarantine '{mark}' ~/Deja_VU1; ls -l@ ~/Deja_VU1/start-mac.command")
sh('open ~/Deja_VU1/start-mac.command >/dev/null 2>&1 & sleep 6')
subprocess.run(['screencapture', '-x', str(SHOTS / 'blocked.png')])
sh("""osascript -e 'tell application "System Events" to get value of every static text of every window of process "CoreServicesUIAgent"'""")
sh("""osascript -e 'tell application "System Events" to get name of every button of every window of process "CoreServicesUIAgent"'""")
ic.press('Done', 'CoreServicesUIAgent')
sh('xattr -d com.apple.quarantine ~/Deja_VU1/start-mac.command; open ~/Deja_VU1/start-mac.command >/dev/null 2>&1 & sleep 2')
ic.wait_for(alive, 90)
time.sleep(3)
ic.check(alive().get('started_by') == 'mac-app', 'The double-click file starts it as the app', alive())
subprocess.run(['screencapture', '-x', str(SHOTS / 'started.png')])
sh("xattr -lr '/Applications/Deja Vu1.app' | head; codesign -v --verbose=2 '/Applications/Deja Vu1.app'")
sh("pmset -g assertions | grep -i 'deja\\|caffeinate' ")
ic.stop()
time.sleep(3)
sh("open -a 'Deja Vu1'")
ic.check(ic.wait_for(alive, 40), 'Spotlight or the icon opens it again')
sh("mdfind -name 'Deja Vu1' | head -5")
sh("osascript -e 'tell application \"Deja Vu1\" to quit'; sleep 3; rm -rf '/Applications/Deja Vu1.app' ~/Deja_VU1 \"$HOME/Library/Application Support/Deja Vu1\"; ls ~ | grep -i deja; pgrep -fl -i deja")
sys.exit(1 if ic.failed else 0)
