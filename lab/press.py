"""Real Safari presses every control on every screen; lists script errors and what stays stuck."""
import importlib.util, json, os, re, subprocess, sys, tempfile, time
from pathlib import Path
root = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('sc', root / 'tools' / 'safari-check.py')
sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
PART, PARTS = int(sys.argv[1]), int(sys.argv[2]); shots = Path(sys.argv[3]); shots.mkdir(parents=True, exist_ok=True)
js = (root / 'tools' / 'fail-check.js').read_text()
def fn(name):
    i = js.index(f'function {name}('); return js[i:js.index('\n}\n', i) + 3]
SETUP = '''
if (!window.__errs) {
  window.__errs = []; window.__asked = [];
  addEventListener('error', e => __errs.push('error ' + (e.message || (e.target && (e.target.src || e.target.href)))));
  addEventListener('unhandledrejection', e => __errs.push('promise ' + ((e.reason && (e.reason.stack || e.reason.message)) || e.reason)));
  const old = console.error; console.error = (...a) => { __errs.push('console ' + a.map(String).join(' ').slice(0, 300)); old.apply(console, a); };
  window.confirm = () => true; window.alert = () => {}; window.prompt = () => 'test'; window.open = u => { __asked.push('opens ' + u); return null; };
  window.markControls = ''' + fn('markControls').replace('function markControls', 'function') + ''';
  window.pressOne = ''' + fn('press').replace('function press', 'function') + ''';
}
return true;'''
STOPS = re.compile(r'restart|quit|stop deja|shut|update now|install engine|uninstall|language|sprache|reload|tour|demo|start over|run setup|setup again', re.I)
data, port, dp = tempfile.mkdtemp(), sc.free_port(), sc.free_port()
env = dict(os.environ, DEJAVU_DATA_DIR=data, PORT=str(port), DEJAVU_NO_BROWSER='1', DEJAVU_TESTER='0')
q = {'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL}
app = subprocess.Popen([sys.executable, str(root / 'backend' / 'app.py')], env=env, **q)
pr = subprocess.Popen([sys.executable, str(root / 'tools' / 'stand-in-printer.py')], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
drv = subprocess.Popen(['safaridriver', '-p', str(dp)], **q)
printer = pr.stdout.readline().strip()
sc.answers(f'http://127.0.0.1:{port}/api/app/alive'); sc.answers(f'http://127.0.0.1:{dp}/status')
s = sc.Safari(dp); began = time.time(); total = 0; bad = []
def fresh():
    s.open(f'http://localhost:{port}/'); s.wait("return document.body && document.body.dataset.tab", 20); s.run(SETUP)
def go(tab, section):
    if not s.run('return !!window.__errs'): fresh()
    s.run("document.querySelectorAll('dialog[open]').forEach(d => d.close()); showTab(arguments[0]); if (arguments[1]) Sections.choose(arguments[0], arguments[1]);", tab, section)
try:
    print('Safari', s.version, s.ask('POST', '/window/rect', {'x': 0, 'y': 0, 'width': 1440, 'height': 860}))
    s.open(f'http://localhost:{port}/'); sc.setup(s, printer, shots); fresh()
    for name, tab, section in sc.places()[PART::PARTS]:
        go(tab, section); time.sleep(1.2); done = set(); n = 0
        while time.time() - began < 720 and n < 90:
            go(tab, section); time.sleep(0.15)
            left = [c for c in s.run('return markControls()') if c['key'] not in done]
            if not left: break
            c = left[0]; done.add(c['key'])
            if STOPS.search(c['key']): continue
            n += 1; total += 1
            before = s.run('return __errs.length')
            s.run('pressOne(arguments[0])', c['n']); time.sleep(0.3)
            if not s.run('return !!window.__errs'): print('   loads the page again:', name, c['key'], flush=True); fresh(); continue
            errs = s.run('return __errs.slice(arguments[0])', before)
            if errs: bad.append((name, c['key'], errs)); print('  ERR', name, c['key'], json.dumps(errs)[:600], flush=True)
        print(f'{name}: {n} pressed, {int(time.time() - began)} s', flush=True)
        s.picture(shots / f'{name}.png')
finally:
    s.ask('DELETE', '')
    for p in (app, pr, drv): p.terminate()
print(total, 'pressed in Safari,', len(bad), 'with an error')
