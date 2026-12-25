"""Checks whether Deja Vu1 is ready: page files present, demo data answering, each
printer's link, saved data writable, the last update's outcome.

report() runs in the server (POST /api/app/ready). The launcher (start.py) asks
for it over HTTP, adds what only shows from outside (the address answers, the
page loads) and prints render(); Settings shows the same list. A check is "ok",
"note" (works, with something to know) or "bad", and ready means no "bad".
`next` names the paste-in block that helps: "start" or "repair".

The launcher imports this file, so keep the imports at the top light.
"""
import json
import os
from pathlib import Path
import re
import shutil
import time

import storage

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / 'frontend'
RESULT_FILE = 'update-result.json'          # written by the launcher after each update attempt
# an update needs room for the download, the new files and a backup
LOW_DISK = 300 * 1024 * 1024

# the launcher window and Settings show the line under the checks
REPAIR = 'Paste the line below'


def _check(cid, label, state, detail, fix=''):
    return {'id': cid, 'label': label, 'state': state, 'detail': detail, 'fix': fix}


# what the launcher leaves for the server

def record_update(data_dir, ok, version, previous, message=''):
    """The launcher's note of an update attempt, read back by last_update()."""
    path = Path(data_dir) / RESULT_FILE
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(path.name + '.tmp')
        temp.write_text(json.dumps({'ok': bool(ok), 'version': version, 'previous': previous,
                                    'message': message, 'at': int(time.time())}), encoding='utf-8')
        os.replace(temp, path)
    except OSError:
        pass  # start without the note


def start_error_words(line):
    """What to say about the last line of a Python error, from a version that
    stopped while starting."""
    line = str(line or '').strip()
    if not line:
        return ''
    missing = re.match(r"(?:ModuleNotFoundError|ImportError): No module named '([\w.]+)'", line)
    if missing:
        return f"a file it needs was missing ({missing.group(1)})"
    if line.startswith(('SyntaxError', 'IndentationError', 'TabError')):
        return f"one of its files could not be read by this Python ({line[:160]})"
    if line.startswith(('PermissionError', 'OSError')):
        return f"Windows or another program kept it from opening a file ({line[:160]})"
    return f"it reported: {line[:200]}"


def last_update(data_dir=None):
    path = Path(data_dir or storage.DATA_DIR) / RESULT_FILE
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return {k: data.get(k) for k in ('ok', 'version', 'previous', 'message', 'at')}


def launcher_version():
    """The version of the launcher window this server runs under ('' without one
    or from before 0.13.7)."""
    return (os.environ.get('DEJAVU_LAUNCHER_VERSION', '')
            if os.environ.get('DEJAVU_LAUNCHER') == '1' else '')


# the checks

_LOCAL = re.compile(r'''(?:src|href)=["']([^"'#?]+)''')


def page_files(page='index.html'):
    """The scripts, styles, fonts and icons a page loads from this copy, without
    other sites."""
    text = (FRONTEND / page).read_text(encoding='utf-8')
    found = []
    for ref in _LOCAL.findall(text):
        if re.match(r'^[a-z]+:', ref, re.I) or ref.startswith('//') or ref in ('.', './', '/'):
            continue
        name = ref.lstrip('./').lstrip('/')
        if name and name not in found and '.' in name.rsplit('/', 1)[-1]:
            found.append(name)
    return found


def _pages():
    missing = []
    count = 0
    for page in ('index.html', 'welcome.html', 'offline.html'):
        if not (FRONTEND / page).is_file():
            missing.append(page)
            continue
        count += 1
        for name in page_files(page):
            count += 1
            path = FRONTEND / name
            if not path.is_file() or path.stat().st_size == 0:
                missing.append(name)
    extra = ('sw.js', 'games.js', 'games-classic.js', 'games-arcade.js', 'games-shell.js',
             'games-puzzle.js', 'games-v2.js', 'games-world.js', 'versions.json')
    for name in extra:
        count += 1
        if not (FRONTEND / name).is_file():
            missing.append(name)
    if missing:
        shown = ', '.join(
            missing[:4]) + (f' and {len(missing) - 4} more' if len(missing) > 4 else '')
        return _check(
            'pages', 'Pages', 'bad', f'Missing or empty in the app folder: {shown}',
            f'{REPAIR}. It puts the app files back; your settings, printers and files '
            'stay'
        )
    return _check('pages', 'Pages', 'ok',
                  f'The dashboard and the {count - len(extra)} files it loads are all there')


def _demo():
    import mock_moonraker
    ids = mock_moonraker.simulated_printer_ids()
    if not ids:
        return _check('demo', 'Demo data', 'bad', 'No demo printer is set up',
                      REPAIR)
    with mock_moonraker.use_printer(ids[0]):
        state = mock_moonraker.get_printer_state()
    if not isinstance(state, dict) or not state.get('state'):
        return _check('demo', 'Demo data', 'bad', 'The demo printer gave no reading',
                      REPAIR)
    return _check('demo', 'Demo data', 'ok',
                  f"Practice printer Lenny answers ({state.get('state')})")


def _printers():
    import fleet
    import modules
    rows = fleet.registry()['printers']
    if not rows:
        return [
            _check('printers', 'Printers', 'ok',
                   'None added yet. Add yours under Printer > All printers')
        ]
    if not modules.is_enabled('printer_link'):
        return [
            _check('printers', 'Printers', 'note',
                   f'{len(rows)} added, but the printer link is switched off',
                   'Turn it on in Settings > Advanced > Optional extras to connect them')
        ]
    out = []
    for row in rows:
        name = str(row.get('name') or 'Printer')[:40]
        if row.get('connected'):
            out.append(_check('printer', name, 'ok', 'Connected'))
        else:
            words = str(row.get('link') or 'Not connected').strip()
            hint = (row.get('network_hint') or {}).get('words')
            out.append(
                _check(
                    'printer', name, 'note', words, hint or
                    'Check the printer is switched on and that this computer can reach its network. '
                    'Printer > All printers has its address, and Look further there searches other '
                    'networks'))
    return out


def _phone(port):
    """The address a phone on the same Wi-Fi opens, and a warning when this computer has none."""
    import discovery
    addresses = discovery.home_addresses()
    if not addresses:
        return _check(
            'phone', 'Phone', 'note',
            'This computer has no home-network address right now, so a phone '
            "can't reach it",
            'Connect this computer to the Wi-Fi (or cable network) your phone uses, then check '
            'again'
        )
    text = f'A phone on the same Wi-Fi opens http://{addresses[0]}:{port}'
    if len(addresses) > 1:
        text += (f". This computer has other addresses too ({', '.join(addresses[1:])}); if the "
                 "phone can't open the first, try one of those")
    return dict(_check('phone', 'Phone', 'ok', text),
                urls=[f'http://{address}:{port}' for address in addresses])


def _saved_data():
    folder = Path(storage.DATA_DIR)
    probe = folder / f'.ready-check-{time.time_ns()}'
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe.write_text('ok', encoding='utf-8')
    except OSError as exc:
        return _check('data', 'Saved data', 'bad',
                      f"Settings can't be saved: {exc.strerror or exc}",
                      'Check the disk has free space and the Deja Vu1 folder is not read-only')
    for old in folder.glob('.ready-check-*'):
        try:
            old.unlink()
        except OSError:
            pass        # a Windows virus scanner still reads it; the next check removes it
    try:
        free = shutil.disk_usage(str(folder)).free
    except OSError:
        free = None
    if free is not None and free < LOW_DISK:
        return _check('data', 'Saved data', 'note',
                      f'Only {free // (1024 * 1024)} MB free on this disk',
                      'Free some space: updates need about 300 MB while they install')
    return _check('data', 'Saved data', 'ok', 'Settings and files can be saved')


def _program(port):
    import app_updates
    version = app_updates.version()
    if os.environ.get('DEJAVU_LAUNCHER') != '1':
        return _check(
            'program', 'Program', 'note', f'Version {version}, started without the launcher, so it '
            "can't restart itself or install updates",
            'Start it from its icon or the double-click launcher')
    if not launcher_version():
        # Launchers from before 0.13.7 stop for good when applying an update goes wrong.
        return _check(
            'program', 'Program', 'note',
            f'Version {version}. The launcher window is from an older '
            'version, without the newest update safety net',
            'Close the Deja Vu1 window and start it again once, to use the newest launcher')
    return _check('program', 'Program', 'ok',
                  f'Version {version}, running with its launcher on port {port}')


def _keeps_running():
    """Does Deja Vu1 run without a window, stop when unused, and not start with
    the computer from an older entry?"""
    import autostart
    out = []
    if os.environ.get('DEJAVU_LAUNCHER') == '1' and os.environ.get('DEJAVU_BACKGROUND') != '1':
        out.append(
            _check(
                'window', 'Window', 'note',
                'Deja Vu1 runs inside a window here, so closing that window '
                'stops it',
                'Start it once from its icon or the double-click launcher: from 0.15.0 '
                'it then runs without a window'))
    try:
        a = autostart.status()
    except Exception as exc:
        return out + [_check('autostart', 'Starts itself', 'note', f"Couldn't read it: {exc}")]
    if a.get('on'):
        out.append(
            _check('autostart', 'Starts itself', 'warn',
                   'An entry from an older version still starts Deja Vu1 '
                   'with this computer',
                   'Start Deja Vu1 with its launcher once: it removes the entry'))
    else:
        import idle_stop
        out.append(
            _check(
                'autostart', 'Runs only when used', 'ok',
                f"Doesn't start with this computer, and stops {idle_stop.minutes():g} "
                'minutes after its last page closes, once nothing is under way. Open the dashboard '
                'to start it again'))
    return out


def _updates():
    import app_updates
    job = app_updates.job()
    if job.get('state') == 'failed':
        return _check('updates', 'Updates', 'note',
                      f"The last install didn't finish: {job.get('message')}",
                      'Nothing was changed. Press Install again, or paste the command in '
                      'Settings, Updates')
    if job.get('state') in ('working', 'restarting'):
        return _check('updates', 'Updates', 'ok', f"Installing now: {job.get('words')}")
    if (ROOT / '.dejavu-update').exists():
        return _check(
            'updates', 'Updates', 'note', 'An unfinished update folder (.dejavu-update) is waiting',
            'Close the Deja Vu1 window and start it again: the launcher finishes or undoes it')
    last = last_update()
    if last and last.get('ok') is False:
        return _check(
            'updates', 'Updates', 'note',
            f"The update to {last.get('version')} didn't start, so {last.get('previous')} was put "
            f"back. {last.get('message') or ''}".strip(),
            'Your settings and files are safe. Try Install again later, or paste the '
            'command in Settings, Updates')
    if last and last.get('ok'):
        when = time.strftime('%d %b %H:%M', time.localtime(last.get('at') or 0))
        return _check('updates', 'Updates', 'ok', f"Updated to {last.get('version')} on {when}")
    return _check('updates', 'Updates', 'ok', 'Nothing waiting')


def report(port):
    """Every check, the overall answer and which block helps next."""
    checks = []
    for fn in (lambda: [_program(port)], _keeps_running, lambda: [_pages()], lambda: [_demo()],
               _printers, lambda: [_phone(port)], lambda: [_saved_data()], lambda: [_updates()]):
        began = time.monotonic()
        try:
            found = fn()
        except Exception as exc:  # a crashed check counts as failed
            found = [_check('error', 'Check', 'bad', f'{type(exc).__name__}: {exc}', REPAIR)]
        took = time.monotonic() - began
        if took > 2 and found:
            print(f"The {found[0]['label'].lower()} check took {took:.0f} s", flush=True)
        checks.extend(found)
    return summarise(checks, port)


def summarise(checks, port):
    bad = [c for c in checks if c['state'] == 'bad']
    notes = [c for c in checks if c['state'] == 'note']
    ready = not bad
    if ready:
        headline = 'Deja Vu1 is ready and fully working'
    else:
        headline = "Deja Vu1 isn't working yet"
    nxt = None
    if bad:
        nxt = 'start' if any(c['id'] in ('address', 'program') for c in bad) else 'repair'
    return {'ready': ready, 'headline': headline, 'checks': checks, 'notes': len(notes),
            'next': nxt, 'url': f'http://localhost:{port}', 'checked_at': int(time.time())}


# the window display

def _can_draw(stream):
    encoding = getattr(stream, 'encoding', None) or 'ascii'
    try:
        '✓✗!╭─╮│╰╯'.encode(encoding)
        return True
    except (UnicodeError, LookupError):
        return False


def render(rep, stream=None, windows=None, width=62, everything=False, here=False):
    """The display for the launcher window or a terminal: a box with the answer,
    where to open it, the checks that need attention, then what to do.

    everything: list the checks that passed too. here: this copy runs in this
    window, so closing it stops Deja Vu1."""
    import paste_blocks
    import sys
    import textwrap

    def wrap(text, width):
        # a file name or an address stays in one piece
        return textwrap.wrap(text, width, break_on_hyphens=False, break_long_words=False)

    stream = stream or sys.stdout
    fancy = _can_draw(stream)
    mark = ({'ok': '✓', 'note': '!', 'bad': '✗'}
            if fancy else {'ok': 'OK', 'note': '!!', 'bad': 'XX'})
    tl, tr, bl, br, h, v = (('╭', '╮', '╰', '╯', '─', '│') if fancy else
                            ('+', '+', '+', '+', '-', '|'))
    head = f" {mark['ok'] if rep['ready'] else mark['bad']}  {rep['headline']}"
    inner = max(width, len(head) + 2)
    lines = ['', f'  {tl}{h * inner}{tr}', f'  {v}{head.ljust(inner)}{v}', f'  {bl}{h * inner}{br}']
    if rep['ready']:
        phone = [url for c in rep['checks'] for url in c.get('urls', [])]
        lines += ['', f"   On this computer   {rep['url']}"]
        for i, url in enumerate(phone[:3]):
            lines.append(f"   {'On your phone' if i == 0 else 'or':<18} {url}"
                         + ('   (same Wi-Fi)' if i == 0 else ''))
    shown = [c for c in rep['checks'] if everything or c['state'] != 'ok']
    if shown:
        lines.append('')
    label_w = min(15, max([len(c['label']) for c in shown] + [8]) + 2)
    for c in shown:
        first = f"   {mark[c['state']]:<2} {c['label'][:label_w - 1]:<{label_w}}"
        wrapped = wrap(c['detail'], max(30, inner + 4 - len(first))) or ['']
        lines.append(first + wrapped[0])
        lines.extend(' ' * len(first) + more for more in wrapped[1:])
        if c['state'] != 'ok' and c.get('fix'):
            for i, more in enumerate(wrap(c['fix'], max(30, inner - 8 - len(first)))):
                lines.append(' ' * len(first) + ('What to do: ' if i == 0 else '            ')
                             + more)
    if not rep['ready'] and len(shown) < len(rep['checks']):
        lines.append(f"   {mark['ok']:<2} Everything else is fine.")
    lines.append('')
    if rep['ready'] and here:
        lines.append('  This copy runs inside this window: closing it stops Deja Vu1. Start it')
        lines.append('  with its double-click launcher instead and no window is needed.')
        lines.append('')
    elif not rep['ready'] and rep.get('next'):
        windows = os.name == 'nt' if windows is None else windows
        shell = 'PowerShell' if windows else 'Terminal'
        if rep['next'] == 'start':
            lines.append('  Next: open Deja Vu1 from its icon or its double-click launcher. If that')
            lines.append(f"  doesn't help, paste this into {shell}:")
        else:
            lines.append(
                f'  Next: paste this into {shell}. It downloads fresh app files and starts')
            lines.append('  Deja Vu1 again. Your settings, printers and files stay:')
        lines.append('')
        lines.extend('    ' + line
                     for line in paste_blocks.for_this_computer(rep['next'], windows).splitlines())
        lines.append('')
    return '\n'.join(lines)


# a report to send for help

_SECRET = re.compile(
    r'(?i)((?:api[_-]?key|token|password|passwd|secret|authorization)["\'=: ]+)([^\s"\',&]+)')
LOG_LINES = 120


def _tail(path, lines=LOG_LINES):
    try:
        with open(path, 'rb') as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 64 * 1024))
            text = f.read().decode('utf-8', 'replace')
    except OSError:
        return None
    return '\n'.join(text.splitlines()[-lines:])


def help_report(port):
    """What someone helping needs, as text to paste: version, system, how Deja Vu1
    was started, the readiness check, each printer's connection report and the
    end of each log. Keys, tokens and passwords are blanked. It shows folders,
    so only this computer may ask for it."""
    import platform
    import sys
    import autostart
    import launch_link
    import mock_moonraker
    import storage
    data = storage.DATA_DIR
    out = [f"Deja Vu1 help report, {time.strftime('%Y-%m-%d %H:%M:%S %z')}"]
    try:
        import app_updates
        out.append(
            f"Version {app_updates.version()} | Python {sys.version.split()[0]} ({sys.executable}) "
            f"| {platform.platform()} | port {port}")
    except Exception as exc:
        out.append(f"Version unknown: {exc!r}")
    how = ", ".join(f"{k}={os.environ.get(k)}"
                    for k in ('DEJAVU_LAUNCHER', 'DEJAVU_LAUNCHER_VERSION', 'DEJAVU_BACKGROUND')
                    if os.environ.get(k))
    out.append("Started: " + (how or "without the launcher"))
    for name, fn in (("Starts by itself", autostart.status), ("Start link", launch_link.status)):
        try:
            out.append(f"{name}: {json.dumps(fn())}")
        except Exception as exc:
            out.append(f"{name}: couldn't read ({exc!r})")
    out.append(f"Stopped on purpose: {autostart.stopped_on_purpose(data)}")
    rep = report(port)
    out.append("")
    out.append("Check: " + rep['headline'])
    out += [
        f"  [{c['state']}] {c['label']}: {c['detail']}" +
        (f" -> {c['fix']}" if c.get('fix') and c['state'] != 'ok' else '') for c in rep['checks']
    ]
    for pid in mock_moonraker.printer_ids():
        if not mock_moonraker.is_real(pid):
            continue
        diag = mock_moonraker.diagnostics(pid) or {}
        out.append("")
        out.append(
            f"Printer {diag.get('name') or pid}: connected={diag.get('connected')} "
            f"door={diag.get('door')} klippy={diag.get('klippy_state')} "
            f"last_error={diag.get('last_error')!r} key_set={diag.get('api_key_set')}")
        for entry in (diag.get('log') or [])[:25]:
            out.append("  " + json.dumps(entry, default=str)[:300])
    try:
        import slicer_bridge
        out += ["", "Slicing"] + slicer_bridge.help_lines()
    except Exception as exc:
        out += ["", f"Slicing: couldn't read ({exc!r})"]
    for name in ('launcher.log', 'background.log', 'launcher-output.log', 'server.log',
                 'background-start.log'):
        text = _tail(os.path.join(data, 'logs', name))
        if text:
            out += ["", f"--- {name} (last lines) ---", text]
    last = last_update(data)
    if last:
        out += ["", f"Last update: {json.dumps(last)}"]
    return _SECRET.sub(lambda m: m.group(1) + '[hidden]', '\n'.join(out))
