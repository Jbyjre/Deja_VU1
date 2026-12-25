"""Every screen in Safari on a Mac with a mouse: pictures, and every scroll bar that shows."""
import importlib.util, os, sys, time, subprocess, tempfile, json
from pathlib import Path
root = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('sc', root / 'tools' / 'safari-check.py')
sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
W, H = map(int, sys.argv[1].split('x')); look = sys.argv[2]; shots = Path(sys.argv[3])
BARS = '''
const out = [];
for (const e of document.querySelectorAll('*')) {
  if (!e.checkVisibility || !e.checkVisibility()) continue;
  const s = getComputedStyle(e);
  const v = e.offsetWidth - e.clientWidth - parseFloat(s.borderLeftWidth) - parseFloat(s.borderRightWidth);
  const h = e.offsetHeight - e.clientHeight - parseFloat(s.borderTopWidth) - parseFloat(s.borderBottomWidth);
  const scrolls = /auto|scroll/.test(s.overflowX + s.overflowY) && !/^(SELECT|INPUT|HTML|BODY)$/.test(e.tagName);
  if (scrolls && e.clientWidth && (v > 1 || h > 1)) {
    const r = e.getBoundingClientRect();
    out.push((e.id ? '#' + e.id : e.className) + ' v' + v + ' h' + h + ' at ' + [r.x, r.y, r.width, r.height].map(Math.round).join(',') + ' content ' + e.scrollWidth + 'x' + e.scrollHeight);
  }
}
return { out, page: [document.documentElement.scrollHeight, innerHeight, innerWidth, document.documentElement.clientWidth], shown: document.documentElement.className };'''
data, port, dp = tempfile.mkdtemp(), sc.free_port(), sc.free_port()
env = dict(os.environ, DEJAVU_DATA_DIR=data, PORT=str(port), DEJAVU_NO_BROWSER='1', DEJAVU_TESTER='0')
q = {'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL}
app = subprocess.Popen([sys.executable, str(root / 'backend' / 'app.py')], env=env, **q)
pr = subprocess.Popen([sys.executable, str(root / 'tools' / 'stand-in-printer.py')], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
drv = subprocess.Popen(['safaridriver', '-p', str(dp)], **q)
printer = pr.stdout.readline().strip()
sc.answers(f'http://127.0.0.1:{port}/api/app/alive'); sc.answers(f'http://127.0.0.1:{dp}/status')
s = sc.Safari(dp)
try:
    print('Safari', s.version, s.ask('POST', '/window/rect', {'x': 0, 'y': 0, 'width': W, 'height': H}))
    s.open(f'http://localhost:{port}/')
    s.run("localStorage.setItem('dejavu1.pref.theme', arguments[0]); if (arguments[1]) localStorage.setItem('dejavu1.rail.mode', 'wide')", look, len(sys.argv) > 4)
    s.open(f'http://localhost:{port}/')
    sc.setup(s, printer, shots)
    def shot(name):
        s.picture(shots / f'{name}.png'); print(name, json.dumps(s.run(BARS)), flush=True)
    time.sleep(2); shot('00-after-setup')
    print(s.run("return [CSS.supports('scrollbar-color: auto'), navigator.userAgent]"))
    for name, tab, section in sc.places():
        s.run('showTab(arguments[0]); if (arguments[1]) Sections.choose(arguments[0], arguments[1]); scrollTo(0, 0);', tab, section)
        time.sleep(1.4); shot(name)
    pr.terminate(); time.sleep(14)
    for name, tab in (('overview', 'overview'), ('printer', 'control')):
        s.run('showTab(arguments[0])', tab); time.sleep(3); shot('printer-off-' + name)
    s.run("document.querySelector('[data-retry-printer]') && document.querySelector('[data-retry-printer]').click()")
    time.sleep(9); shot('printer-off-retried')
    app.terminate(); time.sleep(26); shot('app-off')
    s.run("showTab('files')"); time.sleep(4); shot('app-off-files')
finally:
    s.ask('DELETE', '')
    for p in (app, pr, drv): p.terminate()
print(sc.failed)
