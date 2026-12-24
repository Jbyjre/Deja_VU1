"""A copy from before 0.20.89 can update to this version, by Releases and by Newest files.

Updaters from before 0.20.89 know three app folders (backend, frontend, docs). In Newest files they skip every other
folder; in Releases they refuse a whole package that holds one. So the package they download (deja-vu1-update.zip)
leaves those folders out, this version starts without them, and its own update check then offers them as an Install.
"""
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from urllib.error import HTTPError
from urllib.request import urlopen
import zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'backend'))
import app_updates  # noqa: E402
import readiness  # noqa: E402

OLD_FOLDERS = ('backend', 'frontend', 'docs')    # the rule in every updater from before 0.20.89


def old_rule(name):
    """What a pre-0.20.89 updater accepts: today's rule with only its three folders."""
    return (app_updates.allowed_path(name)
            and (name in app_updates.ROOT_FILES or PurePosixPath(name).parts[0] in OLD_FOLDERS))


def tracked():
    try:
        out = subprocess.run(
            ['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True, timeout=60
        )
    except (OSError, subprocess.SubprocessError):
        return []
    return out.stdout.splitlines() if out.returncode == 0 else []


def free_port():
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        return probe.getsockname()[1]


def stop(proc):
    if proc.poll() is None:
        os.killpg(proc.pid, signal.SIGINT)
        try:
            proc.wait(8)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait(5)


@unittest.skipUnless(tracked(), 'needs git and a checkout')
class ThePackagesOldUpdatersFetch(unittest.TestCase):
    def build(self, folder, *flags):
        out = Path(folder) / ('legacy.zip' if flags else 'full.zip')
        subprocess.run([sys.executable,
                        str(ROOT / 'tools/package-update.py'), *flags,
                        str(out)],
                       check=True,
                       capture_output=True,
                       timeout=300)
        with zipfile.ZipFile(out) as archive:
            return archive.namelist()

    def test_the_legacy_package_holds_only_what_old_updaters_accept_and_the_full_one_holds_everything(
            self):
        with tempfile.TemporaryDirectory() as folder:
            legacy = self.build(folder, '--legacy')
            full = self.build(folder)
        refused = [n for n in legacy if not old_rule(n)]
        self.assertEqual(refused, [],
                         'an updater from before 0.20.89 would refuse the whole package')
        for needed in ('VERSION', 'start.py', 'backend/app.py', 'frontend/index.html'):
            self.assertIn(needed, legacy)
        for part in app_updates.PARTS:
            self.assertIn(part, full)
            self.assertNotIn(part, legacy)
        self.assertEqual(set(full) - set(legacy), {n for n in full if not old_rule(n)})

    def test_every_folder_old_updaters_refuse_is_left_out_and_noticed(self):
        folders = {
            PurePosixPath(n).parts[0]
            for n in tracked()
            if app_updates.allowed_path(n) and not old_rule(n)
        }
        self.assertEqual(folders, set(app_updates.LEGACY_LEAVES_OUT))
        noticed = {PurePosixPath(p).parts[0] for p in app_updates.PARTS}
        self.assertEqual(noticed, set(app_updates.LEGACY_LEAVES_OUT))


@unittest.skipIf(os.name == 'nt', 'POSIX process cleanup')
@unittest.skipUnless(tracked(), 'needs git and a checkout')
class ThisVersionStartsWithoutTheNewFolders(unittest.TestCase):
    def test_the_server_starts_and_the_look_maker_says_what_to_do(self):
        """The copy an old updater leaves: every file it knows, none from the folders it skips."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in tracked():
                if old_rule(name) and not name.startswith('frontend/'):
                    (root / name).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(ROOT / name, root / name)
            # pages aren't what this checks; saves copying them
            (root / 'frontend').symlink_to(ROOT / 'frontend')
            self.assertFalse((root / 'onprinter').exists())
            self.assertEqual(app_updates.missing_parts(root), ['the printer-screen files'])
            port = free_port()
            env = dict(os.environ,
                       PORT=str(port),
                       DEJAVU_NO_BROWSER='1',
                       DEJAVU_DATA_DIR=str(root / 'data'))
            env.pop('DEJAVU_LAUNCHER', None)
            with tempfile.TemporaryFile() as output:
                proc = subprocess.Popen([sys.executable, 'backend/app.py'],
                                        cwd=root,
                                        env=env,
                                        stdout=output,
                                        stderr=output,
                                        start_new_session=True)
                try:
                    found, deadline = None, time.monotonic() + 60
                    while time.monotonic() < deadline and proc.poll() is None:
                        try:
                            with urlopen(f'http://127.0.0.1:{port}/api/app/info',
                                         timeout=1) as answer:
                                found = json.load(answer)
                            break
                        except (OSError, ValueError):
                            time.sleep(.2)
                    output.seek(0)
                    self.assertIsNotNone(found, output.read().decode('utf-8', 'replace')[-2000:])
                    self.assertEqual(found['version'], (ROOT / 'VERSION').read_text().strip())
                    with self.assertRaises(HTTPError) as refused:
                        urlopen(f'http://127.0.0.1:{port}/api/screen-looks', timeout=5)
                    words = json.load(refused.exception).get('error', '')
                    self.assertIn('printer-screen files', words)
                    self.assertIn('Check for updates', words)
                finally:
                    stop(proc)


class TheNewUpdaterFinishesTheCopy(unittest.TestCase):
    RELEASE = {
        'tag_name': 'v0.3.0', 'assets': [{
            'name': 'deja-vu1-update.zip',
            'browser_download_url': 'https://github.com/x/legacy.zip',
            'digest': 'sha256:' + 'a' * 64
        }, {
            'name': 'Deja_VU1.zip', 'browser_download_url': 'https://github.com/x/full.zip',
            'digest': 'sha256:' + 'b' * 64
        }]
    }

    def test_it_installs_the_full_package(self):
        with mock.patch.object(app_updates, 'version', return_value='0.2.0'), \
                mock.patch.object(app_updates, 'missing_parts', return_value=[]):
            info = app_updates.release_info(self.RELEASE)
        self.assertTrue(info['installable'])
        self.assertEqual((info['asset'], info['url']),
                         ('Deja_VU1.zip', 'https://github.com/x/full.zip'))

    def test_a_release_with_only_the_old_package_still_installs(self):
        release = dict(self.RELEASE, assets=self.RELEASE['assets'][:1])
        with mock.patch.object(app_updates, 'version', return_value='0.2.0'), \
                mock.patch.object(app_updates, 'missing_parts', return_value=[]):
            info = app_updates.release_info(release)
        self.assertTrue(info['installable'])
        self.assertEqual(info['asset'], 'deja-vu1-update.zip')

    def test_a_copy_missing_a_folder_is_offered_the_same_version(self):
        with mock.patch.object(app_updates, 'version', return_value='0.3.0'):
            with mock.patch.object(app_updates,
                                   'missing_parts',
                                   return_value=['the printer-screen files']):
                info = app_updates.release_info(self.RELEASE)
            self.assertTrue(info['available'] and info['installable'])
            self.assertIn('missing the printer-screen files', info['message'])
            with mock.patch.object(app_updates, 'missing_parts', return_value=[]):
                info = app_updates.release_info(self.RELEASE)
            self.assertFalse(info['available'])
            self.assertEqual(info['message'], 'You have the latest stable version.')

    def test_newest_files_sees_the_missing_folder_as_changed(self):
        self.assertTrue(app_updates.allowed_path('onprinter/dvscreen/looks.py'))
        self.assertFalse(old_rule('onprinter/dvscreen/looks.py'))


class TheFailureIsToldInWords(unittest.TestCase):
    def test_start_errors_become_plain_reasons(self):
        words = readiness.start_error_words
        self.assertEqual(words("ModuleNotFoundError: No module named 'dvscreen'"),
                         'a file it needs was missing (dvscreen)')
        self.assertIn('could not be read by this Python',
                      words('SyntaxError: invalid syntax (x.py, line 3)'))
        self.assertIn('it reported: RuntimeError: boom', words('RuntimeError: boom'))
        self.assertEqual(words(''), '')

    @unittest.skipIf(os.name == 'nt', 'POSIX process cleanup')
    def test_the_launcher_records_why_a_new_version_did_not_start(self):
        """A new version whose app.py fails on an import: the note says which file, and what to do next."""
        source = (ROOT / 'backend/app.py').read_text(encoding='utf-8')
        hook = source[source.index('import os as _os'):source.index('\nimport errno')]
        broken = hook + '\nimport a_folder_this_copy_lacks\n'
        launcher = ('app_updates.py', 'storage.py', 'readiness.py', 'paste_blocks.py', 'console.py',
                    'autostart.py', 'launch_link.py')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'backend/data').mkdir(parents=True)
            shutil.copy2(ROOT / 'start.py', root / 'start.py')
            for name in launcher:
                shutil.copy2(ROOT / 'backend' / name, root / 'backend' / name)
            (root / 'VERSION').write_text('0.1.0')
            (root / 'backend/app.py').write_text(SERVER)
            stage = root / '.dejavu-update/stage'
            (stage / 'backend').mkdir(parents=True)
            (stage / 'VERSION').write_text('0.2.0')
            (stage / 'backend/app.py').write_text(broken)
            (stage.parent / 'pending.json').write_text(
                json.dumps({'version': '0.2.0', 'files': ['VERSION', 'backend/app.py']}))
            port = free_port()
            env = dict(os.environ, PORT=str(port), DEJAVU_NO_BROWSER='1', DEJAVU_NO_REGISTER='1',
                       DEJAVU_DATA_DIR=str(root / 'backend/data'))
            with tempfile.TemporaryFile() as output:
                proc = subprocess.Popen([sys.executable, 'start.py', '--foreground'],
                                        cwd=root,
                                        env=env,
                                        stdout=output,
                                        stderr=output,
                                        start_new_session=True)
                try:
                    note, deadline = None, time.monotonic() + 20
                    path = root / 'backend/data' / readiness.RESULT_FILE
                    while time.monotonic() < deadline and note is None:
                        if path.exists() and not stage.parent.exists():
                            note = json.loads(path.read_text())
                        time.sleep(.1)
                    output.seek(0)
                    self.assertIsNotNone(note, output.read().decode('utf-8', 'replace')[-2000:])
                    self.assertFalse(note['ok'])
                    self.assertEqual((root / 'VERSION').read_text(), '0.1.0')
                    self.assertIn(
                        'Version 0.2.0 did not start: a file it needs was missing '
                        '(a_folder_this_copy_lacks)',
                        note['message'])
                    self.assertIn('Press Check for updates and Install to try again',
                                  note['message'])
                finally:
                    stop(proc)



class TheLauncherNamesWhatWasLeftOut(unittest.TestCase):
    def test_an_update_with_a_file_left_out_installs_and_says_which(self):
        """A release whose one odd file was left out still installs, and the note names that file."""
        launcher = ('app_updates.py', 'storage.py', 'readiness.py', 'paste_blocks.py', 'console.py',
                    'autostart.py', 'launch_link.py')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'backend/data').mkdir(parents=True)
            shutil.copy2(ROOT / 'start.py', root / 'start.py')
            for name in launcher:
                shutil.copy2(ROOT / 'backend' / name, root / 'backend' / name)
            (root / 'VERSION').write_text('0.1.0')
            (root / 'backend/app.py').write_text(SERVER)
            stage = root / '.dejavu-update/stage'
            (stage / 'newpart').mkdir(parents=True)
            (stage / 'VERSION').write_text('0.2.0')
            (stage / 'newpart/thing.py').write_text('# a folder a later version adds')
            (stage.parent / 'pending.json').write_text(json.dumps({
                'version': '0.2.0', 'files': ['VERSION', 'newpart/thing.py'],
                'left_out': [['frontend/CON.txt', "Windows can't use its name"]]}))
            port = free_port()
            env = dict(os.environ, PORT=str(port), DEJAVU_NO_BROWSER='1', DEJAVU_NO_REGISTER='1',
                       DEJAVU_DATA_DIR=str(root / 'backend/data'))
            with tempfile.TemporaryFile() as output:
                proc = subprocess.Popen([sys.executable, 'start.py', '--foreground'],
                                        cwd=root,
                                        env=env,
                                        stdout=output,
                                        stderr=output,
                                        start_new_session=True)
                try:
                    note, deadline = None, time.monotonic() + 20
                    path = root / 'backend/data' / readiness.RESULT_FILE
                    while time.monotonic() < deadline and note is None:
                        if path.exists() and not stage.parent.exists():
                            note = json.loads(path.read_text())
                        time.sleep(.1)
                    output.seek(0)
                    self.assertIsNotNone(note, output.read().decode('utf-8', 'replace')[-2000:])
                    self.assertTrue(note['ok'])
                    self.assertEqual((root / 'VERSION').read_text(), '0.2.0')
                    self.assertTrue((root / 'newpart/thing.py').exists())
                    self.assertIn(
                        "One file in the release could not be put on this computer and was left "
                        "out: frontend/CON.txt (Windows can't use its name)",
                        note['message'],
                    )
                    self.assertIn('Everything else was installed', note['message'])
                finally:
                    stop(proc)

SERVER = '''
import json, os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"version": Path("VERSION").read_text().strip(),
                                    "server_pid": os.getpid(), "launch_id": os.environ.get("DEJAVU_LAUNCH_ID")}).encode())
HTTPServer(("127.0.0.1", int(os.environ["PORT"])), Handler).serve_forever()
'''


if __name__ == '__main__':
    unittest.main()
