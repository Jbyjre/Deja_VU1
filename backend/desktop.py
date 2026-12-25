"""How the launcher opens the dashboard: a browser tab, its own app window, or
nothing.

An app window uses Microsoft Edge or Google Chrome's --app mode, so nothing
extra is installed. The launcher window still runs the server; closing the app
window doesn't stop it.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import webbrowser

import storage

_DATA_DIR = storage.DATA_DIR
_PATH = os.path.join(_DATA_DIR, 'desktop.json')
MODES = ('browser', 'window', 'none')


def _windows_candidates():
    roots = [os.environ.get(k) for k in ('PROGRAMFILES(X86)', 'PROGRAMFILES', 'LOCALAPPDATA')]
    # Edge first: Windows 10 and 11 include it, so the option works without a download.
    for name, rel in (('Microsoft Edge', r'Microsoft\Edge\Application\msedge.exe'),
                      ('Google Chrome', r'Google\Chrome\Application\chrome.exe')):
        for root in filter(None, roots):
            yield name, os.path.join(root, rel)


def _mac_candidates():
    for name in ('Google Chrome', 'Microsoft Edge', 'Chromium', 'Brave Browser'):
        for apps in ('/Applications', os.path.expanduser('~/Applications')):
            yield name, f'{apps}/{name}.app/Contents/MacOS/{name}'


def _linux_candidates():
    for name, command in (('Google Chrome', 'google-chrome'),
                          ('Google Chrome', 'google-chrome-stable'), ('Chromium', 'chromium'),
                          ('Chromium', 'chromium-browser'), ('Microsoft Edge', 'microsoft-edge'),
                          ('Brave', 'brave-browser')):
        found = shutil.which(command)
        if found:
            yield name, found


def app_browser(platform=None):
    """(name, path) of a browser that can open an app window, or None."""
    platform = (platform or
                ('windows' if os.name == 'nt' else 'mac' if sys.platform == 'darwin' else 'linux'))
    candidates = {
        'windows': _windows_candidates, 'mac': _mac_candidates, 'linux': _linux_candidates
    }[platform]()
    for name, path in candidates:
        if Path(path).is_file():
            return name, path
    return None


def settings():
    saved = storage.load_json(_PATH, {})
    found = app_browser()
    return {'open_as': saved.get('open_as') if saved.get('open_as') in MODES else 'browser',
            'window_browser': found[0] if found else None}


def save_settings(body):
    if body.get('open_as') not in MODES:
        raise ValueError('Choose browser tab, app window or nothing')
    storage.save_json(_PATH, {'open_as': body['open_as']})
    return settings()


def launch_mode():
    """DEJAVU_WINDOW (browser/window/none) or DEJAVU_NO_BROWSER=1 override the saved choice."""
    if os.environ.get('DEJAVU_NO_BROWSER') == '1':
        return 'none'
    chosen = os.environ.get('DEJAVU_WINDOW', '').strip().lower()
    return chosen if chosen in MODES else settings()['open_as']


def no_screen(platform=None, env=None):
    """A Linux computer without a desktop, such as a Raspberry Pi reached over
    SSH. Opening a page there can start a text browser inside the terminal."""
    env = os.environ if env is None else env
    return ((platform or sys.platform).startswith('linux')
            and not env.get('DISPLAY') and not env.get('WAYLAND_DISPLAY'))


def open_dashboard(url, mode=None):
    """Returns what was opened: 'window', 'browser' or 'none'."""
    mode = mode or launch_mode()
    if mode == 'none' or no_screen():
        return 'none'
    found = app_browser() if mode == 'window' else None
    if found:
        command = [found[1], f'--app={url}']
        if sys.platform == 'darwin':
            # Opened by macOS and not as a part of Deja Vu1, or the browser
            # would ask for its permissions in Deja Vu1's name.
            command = ['/usr/bin/open', '-n', '-a', found[0], '--args', f'--app={url}']
        try:
            subprocess.Popen(command,
                             stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,
                             start_new_session=os.name != 'nt')
            return 'window'
        except OSError:
            pass  # fall back to an ordinary tab rather than opening nothing
    if sys.platform != 'darwin' or subprocess.call(['/usr/bin/open', url]):
        webbrowser.open(url)
    return 'browser'
