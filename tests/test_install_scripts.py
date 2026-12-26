"""The scripts behind the install line, the double-click files, the icon and
the start on a computer where something is in the way. tools/install-check.py
plays the whole install on Windows, macOS and Linux."""
import errno
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
import zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'backend'))
import desktop
import discovery
import mac_app
import moonraker_transport
import readiness
import start
import start_icon

SH = ROOT / 'frontend' / 'install.sh'
PS1 = ROOT / 'frontend' / 'install.ps1'


class ScriptFiles(unittest.TestCase):
    def test_the_windows_script_is_plain_ascii(self):
        # Windows PowerShell 5.1 reads a file without a mark as an old code
        # page, so any other character would come out wrong.
        PS1.read_bytes().decode('ascii')

    def test_the_windows_script_never_closes_the_window_it_was_pasted_into(self):
        code = re.sub(r'(?m)#.*$', '', PS1.read_text(encoding='ascii'))
        self.assertIsNone(re.search(r'(?mi)^\s*exit\b', code))
        self.assertNotIn('Get-FileHash', code)      # missing in some 5.1 windows

    def test_every_download_of_python_is_checked(self):
        for script in (SH, PS1):
            text = script.read_text(encoding='utf-8')
            sums = re.findall(r'\b[0-9a-f]{64}\b', text)
            self.assertGreaterEqual(len(set(sums)), 3, script.name)
            self.assertEqual(len(sums), len(set(sums)), script.name)
        version = re.search(r'PY_VERSION=(\S+)', SH.read_text(encoding='utf-8')).group(1)
        self.assertIn(version, PS1.read_text(encoding='ascii'))

    def test_the_first_lines_of_the_windows_launcher_keep_their_place(self):
        # Windows reads a running .bat file again from the byte where it
        # stopped. An update replaces the file while the old one is waiting for
        # start.py, so the line after that has to start at the same byte in
        # every version.
        data = (ROOT / 'start-windows.bat').read_bytes().replace(b'\r\n', b'\n')
        self.assertEqual(data.index(b'%PY% start.py\n') + len(b'%PY% start.py\n'), 1759)

    def test_the_double_click_files_ask_the_installer_which_python_to_use(self):
        for name in ('start-mac.command', 'start-linux.sh'):
            self.assertIn('frontend/install.sh --python', (ROOT / name).read_text())
        self.assertIn('install.ps1', (ROOT / 'start-windows.bat').read_text())

    def test_the_pages_host_serves_the_scripts_as_readable_text(self):
        headers = (ROOT / 'frontend' / '_headers').read_text()
        for name in ('/install.ps1', '/install.sh'):
            self.assertRegex(headers, re.escape(name) + r'\n  Content-Type: text/plain')


@unittest.skipIf(os.name == 'nt', 'the shell script is for Mac and Linux')
class ShellInstall(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.zip = self.home / 'app.zip'
        self.package('one')

    def package(self, version):
        with zipfile.ZipFile(self.zip, 'w') as z:
            z.writestr('start.py', f'print("{version}")\n')
            z.writestr('backend/app.py', '')
            z.writestr('start-linux.sh', '#!/bin/sh\n')
            z.writestr('frontend/install.sh', '#!/bin/sh\n')

    def install(self, *args, **more):
        env = {'HOME': str(self.home), 'PATH': os.environ['PATH'], 'DEJAVU_ZIP': str(self.zip),
               'DEJAVU_NO_START': '1', 'DEJAVU_WSL': '1', **more}
        return subprocess.run(['sh', str(SH), *args], env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True, timeout=120)

    def test_a_new_copy_goes_in_documents_and_an_update_keeps_the_data(self):
        (self.home / 'Documents').mkdir()
        done = self.install()
        self.assertEqual(done.returncode, 0, done.stdout)
        app = self.home / 'Documents' / 'Deja_VU1'
        self.assertIn('one', (app / 'start.py').read_text())
        self.assertTrue(os.access(str(app / 'start-linux.sh'), os.X_OK))
        (app / 'backend' / 'data').mkdir()
        (app / 'backend' / 'data' / 'printers.json').write_text('[1]')
        self.package('two')
        done = self.install()
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertIn('Updating', done.stdout)
        self.assertIn('two', (app / 'start.py').read_text())
        self.assertEqual((app / 'backend' / 'data' / 'printers.json').read_text(), '[1]')

    def test_without_a_documents_folder_it_goes_in_the_home_folder(self):
        self.assertEqual(self.install().returncode, 0)
        self.assertTrue((self.home / 'Deja_VU1' / 'start.py').is_file())
        self.assertFalse((self.home / 'Documents').exists())

    @unittest.skipIf(sys.platform == 'darwin', 'a Mac keeps the note in an app')
    def test_the_copy_that_ran_last_is_the_one_that_gets_updated(self):
        kept = self.home / 'my apps' / 'Deja_VU1'
        kept.mkdir(parents=True)
        (kept / 'start.py').write_text('old')
        links = self.home / '.local' / 'share' / 'applications'
        links.mkdir(parents=True)
        (links / 'deja-vu1-link.desktop').write_text(f'[Desktop Entry]\nPath={kept}\n')
        self.assertEqual(self.install().returncode, 0)
        self.assertIn('one', (kept / 'start.py').read_text())
        self.assertFalse((self.home / 'Deja_VU1').exists())

    def test_a_damaged_download_leaves_the_old_copy_alone(self):
        app = self.home / 'Deja_VU1'
        app.mkdir()
        (app / 'start.py').write_text('old')
        self.zip.write_bytes(b'not a zip')
        done = self.install()
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("couldn't be unpacked", done.stdout)
        self.assertEqual((app / 'start.py').read_text(), 'old')

    def test_a_git_copy_is_left_as_it_is(self):
        app = self.home / 'Deja_VU1'
        (app / '.git').mkdir(parents=True)
        (app / 'start.py').write_text('mine')
        done = self.install()
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual((app / 'start.py').read_text(), 'mine')

    def test_it_names_the_python_to_use(self):
        done = self.install('--python')
        self.assertEqual(done.returncode, 0, done.stdout)
        said = subprocess.run([done.stdout.strip(), '-c', 'import sys; print(sys.version_info[0])'],
                              stdout=subprocess.PIPE, universal_newlines=True, timeout=60)
        self.assertEqual(said.stdout.strip(), '3')


class StartInTheWay(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = folder.name

    def test_another_program_on_the_port_makes_it_move_and_stay_there(self):
        with socket.socket() as other:
            other.bind(('127.0.0.1', 0))
            other.listen(1)
            taken = other.getsockname()[1]
            with patch.multiple(start, PORT=taken, PORT_CHOSEN=False, DATA_DIR=self.data), \
                    patch.object(start, 'held_by_another', return_value=True), \
                    patch.object(start, 'say') as say, patch.dict(os.environ):
                self.assertFalse(start.port_free(taken))
                self.assertTrue(start.move_port())
                moved = start.PORT
                self.assertIn(moved, range(8001, 8021))
                self.assertEqual(os.environ['PORT'], str(moved))
                self.assertEqual(start.saved_port(), moved)
                self.assertIn(str(taken), say.call_args[0][0])

    def test_a_port_somebody_chose_stays(self):
        with patch.multiple(start, PORT_CHOSEN=True, DATA_DIR=self.data), \
                patch.object(start, 'held_by_another', return_value=True):
            self.assertFalse(start.move_port())

    def test_a_port_file_with_nonsense_in_it_means_8000(self):
        for text in ('', 'x', '80', '99999'):
            Path(self.data, 'port.txt').write_text(text)
            with patch.object(start, 'DATA_DIR', self.data):
                self.assertEqual(start.saved_port(), 8000)

    def test_a_python_without_certificates_gets_the_systems(self):
        import ssl
        none = ssl.DefaultVerifyPaths(None, None, 'SSL_CERT_FILE', '', 'SSL_CERT_DIR', '')
        env = {}
        with patch.object(ssl, 'get_default_verify_paths', return_value=none), \
                patch.object(start.os, 'name', 'posix'), \
                patch.object(start.os.path, 'isfile', side_effect=lambda p: 'ca-cert' in p):
            start.find_certificates(env)
        self.assertEqual(env, {'SSL_CERT_FILE': '/etc/ssl/certs/ca-certificates.crt'})

    def test_certificates_somebody_set_are_left_alone(self):
        env = {'SSL_CERT_FILE': '/mine.pem'}
        self.assertIsNone(start.find_certificates(env))
        self.assertEqual(env, {'SSL_CERT_FILE': '/mine.pem'})

    def test_a_slow_lookup_of_the_computers_own_name_does_not_hold_up_the_start(self):
        def slow(*_):
            time.sleep(2.0)
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('192.168.7.7', 0))]

        fresh = {'thread': None, 'found': [], 'took': 0}
        with patch.dict(discovery._by_name, fresh), \
                patch.object(discovery.socket, 'getaddrinfo', side_effect=slow):
            began = time.monotonic()
            self.assertEqual(discovery._addresses_of_this_name(wait=0.1), [])
            self.assertLess(time.monotonic() - began, 1.5)
            discovery._by_name['thread'].join()
            self.assertEqual(discovery._addresses_of_this_name(wait=0.1), ['192.168.7.7'])
            discovery._by_name['thread'].join()

    def test_a_mac_reads_its_addresses_without_looking_up_its_name(self):
        said = Mock(stdout=(
            'lo0: flags=8049<UP,LOOPBACK,RUNNING,MULTICAST> mtu 16384\n'
            '\tinet 127.0.0.1 netmask 0xff000000\n'
            'en0: flags=8863<UP,BROADCAST,RUNNING,SIMPLEX,MULTICAST> mtu 1500\n'
            '\tinet6 fe80::1c%en0 prefixlen 64 secured scopeid 0xb\n'
            '\tinet 192.168.1.20 netmask 0xffffff00 broadcast 192.168.1.255\n'
            'en7: flags=8863<UP,BROADCAST,RUNNING,SIMPLEX,MULTICAST> mtu 1500\n'
            '\tinet 10.0.0.4 netmask 0xffffff00 broadcast 10.0.0.255\n'
            'bridge100: flags=8a63<UP,BROADCAST,RUNNING,MULTICAST> mtu 1500\n'
            '\tinet 192.168.64.1 netmask 0xffffff00 broadcast 192.168.64.255\n'))
        self.assertEqual(discovery._mac_addresses(run=lambda *_, **__: said),
                         ['192.168.1.20', '10.0.0.4'])
        with patch.object(sys, 'platform', 'darwin'), \
                patch.object(discovery, 'home_address', return_value='192.168.1.20'), \
                patch.object(discovery, '_mac_addresses', return_value=['192.168.1.20', '10.0.0.4']), \
                patch.object(discovery, '_addresses_of_this_name') as by_name:
            self.assertEqual(discovery.home_addresses(), ['192.168.1.20', '10.0.0.4'])
        by_name.assert_not_called()

    def test_a_virus_scanner_reading_the_test_file_is_not_a_full_disk(self):
        with tempfile.TemporaryDirectory() as data, \
                patch.object(readiness.storage, 'DATA_DIR', data):
            in_use = PermissionError(13, 'used by another process')
            with patch.object(readiness.Path, 'unlink', side_effect=in_use):
                self.assertNotEqual(readiness._saved_data()['state'], 'bad')
            self.assertEqual(len(os.listdir(data)), 1)
            self.assertNotEqual(readiness._saved_data()['state'], 'bad')
            self.assertEqual(os.listdir(data), [])

    def test_a_mac_that_blocks_the_network_is_told_which_switch_to_turn_on(self):
        link = moonraker_transport.HttpTransport(
            moonraker_transport.Endpoint('http://192.168.1.50:7125'))
        gone = OSError(errno.EHOSTUNREACH, 'No route to host')
        with patch.object(sys, 'platform', 'darwin'), patch.object(
                discovery, 'home_address', return_value='192.168.1.20'):
            with patch.object(discovery.socket, 'socket') as made:
                made.return_value.__enter__.return_value.sendto.side_effect = gone
                self.assertIn('switch on Deja Vu1', link._explain(gone, 5))
                self.assertIn('switch on Deja Vu1', link._explain(TimeoutError(), 5))
            with patch.object(discovery.socket, 'socket'):
                self.assertIn('Is the printer on', link._explain(gone, 5))
        with patch.object(sys, 'platform', 'linux'):
            self.assertFalse(discovery.network_blocked())
            self.assertIn('Is the printer on', link._explain(gone, 5))

    def test_a_linux_computer_without_a_desktop_has_no_screen(self):
        self.assertTrue(desktop.no_screen('linux', {}))
        self.assertFalse(desktop.no_screen('linux', {'DISPLAY': ':0'}))
        self.assertFalse(desktop.no_screen('linux', {'WAYLAND_DISPLAY': 'wayland-0'}))
        self.assertFalse(desktop.no_screen('darwin', {}))
        self.assertFalse(desktop.no_screen('win32', {}))


class Icon(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = folder.name
        self.data = os.path.join(folder.name, 'data')
        self.env = {'HOME': self.home, 'APPDATA': os.path.join(self.home, 'AppData')}

    def make(self, platform, python='/usr/bin/python3', run=None):
        return start_icon.make(self.data, platform, self.env, python,
                               run or (lambda *a, **k: None))

    def test_linux_gets_an_app_menu_entry_that_starts_this_copy(self):
        place = self.make('linux')
        entry = Path(place).read_text(encoding='utf-8')
        self.assertIn(f'Exec="/usr/bin/python3" "{ROOT / "start.py"}" --icon', entry)
        self.assertIn(f'Path={ROOT}', entry)
        self.assertIn('Terminal=false', entry)
        self.assertTrue(start_icon.status('linux', self.env)['on'])

    def old_mac_app(self, name, identifier):
        app = Path(self.home, 'Applications', name)
        (app / 'Contents' / 'MacOS').mkdir(parents=True)
        (app / 'Contents' / 'MacOS' / 'deja-vu1').write_text('#!/bin/sh\n')
        (app / 'Contents' / 'Info.plist').write_bytes(
            plistlib.dumps({'CFBundleIdentifier': identifier}))
        return app

    def test_a_mac_gets_the_app_that_macos_lets_onto_the_network(self):
        place = self.make('darwin')
        self.assertEqual(place, os.path.join(self.home, 'Applications', 'Deja Vu1.app'))
        with open(os.path.join(place, 'Contents', 'Info.plist'), 'rb') as f:
            plist = plistlib.load(f)
        self.assertIn('Press Allow', plist['NSLocalNetworkUsageDescription'])
        program = Path(place, 'Contents', 'MacOS', plist['CFBundleExecutable'])
        self.assertTrue(os.access(program, os.X_OK))
        # One file for both kinds of Mac: Intel (0x1000007) and Apple chip.
        head = program.read_bytes()[:48]
        self.assertEqual(head[:8], b'\xca\xfe\xba\xbe\0\0\0\2')
        self.assertEqual({head[8:12], head[28:32]}, {b'\1\0\0\7', b'\1\0\0\x0c'})
        icon = Path(place, 'Contents', 'Resources', 'deja-vu1.icns').read_bytes()
        self.assertEqual(icon[:4], b'icns')
        self.assertTrue(Path(place, 'Contents', '_CodeSignature', 'CodeResources').is_file())
        self.assertTrue(start_icon.status('darwin', self.env)['on'])

    def test_the_mac_app_is_as_it_was_signed(self):
        # A changed file breaks the signature, and macOS then refuses the app.
        sealed = plistlib.loads((ROOT / 'backend' / 'mac' / 'CodeResources').read_bytes())
        icon = (ROOT / 'backend' / 'mac' / 'deja-vu1.icns').read_bytes()
        self.assertEqual(sealed['files2']['Resources/deja-vu1.icns']['hash2'],
                         hashlib.sha256(icon).digest())
        # The program holds the SHA-256 of Info.plist and of CodeResources.
        program = (ROOT / 'backend' / 'mac' / 'deja-vu1').read_bytes()
        for name in ('Info.plist', 'CodeResources'):
            data = (ROOT / 'backend' / 'mac' / name).read_bytes()
            self.assertEqual(program.count(hashlib.sha256(data).digest()), 2, name)

    def test_the_mac_start_file_runs_this_copy_and_finds_a_python_again(self):
        self.make('darwin', python=sys.executable)
        start = mac_app.start_file(self.env)
        done = subprocess.run(['/bin/sh', start, '--help'], capture_output=True, text=True,
                              env={**os.environ, 'HOME': self.home})
        self.assertIn('Starts Deja Vu1', done.stdout, done.stderr)
        self.make('darwin', python='/gone/python3')
        done = subprocess.run(['/bin/sh', start, '--help'], capture_output=True, text=True,
                              env={**os.environ, 'HOME': self.home})
        self.assertIn('Starts Deja Vu1', done.stdout, done.stderr)

    def test_the_script_apps_of_an_older_version_go(self):
        old = self.old_mac_app('Deja Vu1.app', 'io.github.jbyjre.dejavu1')
        link = self.old_mac_app('Deja Vu1 Link.app', 'io.github.jbyjre.dejavu1.link')
        other = self.old_mac_app('Other.app', 'com.example.other')
        self.assertEqual(self.make('darwin'), str(old))
        self.assertEqual(mac_app._id(str(old)), mac_app.ID)
        self.assertFalse(link.exists())
        self.assertTrue(other.exists())

    def test_somebody_who_deleted_the_mac_app_keeps_it_deleted(self):
        place = self.make('darwin')
        shutil.rmtree(place)
        self.assertIsNone(self.make('darwin'))
        self.assertFalse(os.path.exists(place))
        self.assertIn('Application Support', mac_app.current(self.env))

    def test_a_mac_app_that_cannot_be_replaced_still_starts(self):
        opened = []
        with patch.object(sys, 'platform', 'darwin'), \
                patch.dict(os.environ, {'DEJAVU_NO_REGISTER': '0'}), \
                patch.object(mac_app, 'usable', return_value=True), \
                patch.object(start_icon, 'make', side_effect=PermissionError(1, 'not permitted')), \
                patch.object(mac_app, 'current', return_value='/Applications/Deja Vu1.app'), \
                patch.object(mac_app, 'running', return_value=False), \
                patch.object(mac_app, 'launch', lambda app, words: opened.append(app) or True), \
                patch.object(start, 'log'), \
                patch.object(start, 'already_running', return_value='0.23.16'):
            self.assertEqual(start.start_mac_app(), '0.23.16')
        self.assertEqual(opened, ['/Applications/Deja Vu1.app'])

    def test_windows_gets_a_start_menu_shortcut(self):
        asked = {}

        def run(command, env, **_):
            asked.update(env)
            Path(env['DV_PLACE']).parent.mkdir(parents=True, exist_ok=True)
            Path(env['DV_PLACE']).write_bytes(b'')
            return subprocess.CompletedProcess(command, 0)

        place = self.make('win32', run=run)
        self.assertTrue(place.endswith('Deja Vu1.lnk'))
        self.assertIn('--icon', asked['DV_ARGUMENTS'])
        self.assertEqual(Path(asked['DV_ICON']).read_bytes()[:4], b'\0\0\1\0')

    def test_a_deleted_icon_stays_deleted_and_a_moved_python_updates_it(self):
        place = self.make('linux')
        self.assertIsNone(self.make('linux'))               # nothing to do
        self.assertEqual(self.make('linux', python='/opt/python3'), place)
        self.assertIn('/opt/python3', Path(place).read_text())
        os.remove(place)
        self.assertIsNone(self.make('linux', python='/usr/bin/python3.14'))
        self.assertFalse(os.path.exists(place))

    def test_a_damaged_note_counts_as_none(self):
        os.makedirs(self.data)
        Path(self.data, start_icon.NOTE).write_text('[')
        self.assertTrue(self.make('linux'))
        with open(os.path.join(self.data, start_icon.NOTE), encoding='utf-8') as f:
            self.assertEqual(json.load(f)['python'], '/usr/bin/python3')


if __name__ == '__main__':
    unittest.main()
