"""One odd file in a release never blocks the update.

A name that could land outside the app folder still stops everything. Any other file this computer can't take
(a link, a name Windows can't use, saved data, a second copy of one name that differs only in capitals) is left out,
named, and everything else installs. A folder a later version adds installs too.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'backend'))
import app_updates as updates  # noqa: E402

BASE = {
    'VERSION': '0.2.0', 'start.py': '# launcher', 'backend/app.py': '# new',
    'frontend/index.html': '<html>new</html>'
}


def package(extra=(), links=(), folders=()):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        for name in folders:
            z.writestr(zipfile.ZipInfo(name), '')
        for name, value in list(BASE.items()) + list(extra):
            z.writestr(name, value)
        for name in links:
            info = zipfile.ZipInfo(name)
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(info, '/etc/passwd')
    return b.getvalue()


class OneOddFileIsLeftOut(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.stage = Path(self.tmp.name) / 'stage'

    def unpack(self, data):
        left = []
        files = updates.unpack(data, self.stage, '0.2.0', left)
        return files, dict(left)

    def test_a_folder_a_later_version_adds_installs(self):
        files, left = self.unpack(package([('newpart/screen.py', 'x'), ('NEWS.md', 'y')]))
        self.assertIn('newpart/screen.py', files)
        self.assertIn('NEWS.md', files)
        self.assertEqual(left, {})
        self.assertEqual((self.stage / 'newpart/screen.py').read_text(), 'x')

    def test_folder_entries_are_skipped_without_a_word(self):
        files, left = self.unpack(package(folders=('backend/', 'newpart/')))
        self.assertEqual(left, {})
        self.assertEqual(sorted(files), sorted(BASE))

    def test_odd_files_are_left_out_and_named_and_the_rest_installs(self):
        data = package([('frontend/CON.txt', 'a'), ('frontend/name. ', 'b'),
                        ('backend/data/fleet.json', 'c'), ('backend/__pycache__/x.pyc', 'd'),
                        ('.git/config', 'e'), ('frontend/extra.js', 'ok')],
                       links=('frontend/link.js', ))
        files, left = self.unpack(data)
        self.assertEqual(
            left, {
                'frontend/CON.txt': "Windows can't use its name",
                'frontend/name. ': "Windows can't use its name",
                'backend/data/fleet.json': 'it would replace your saved data',
                'backend/__pycache__/x.pyc': 'it belongs to git or a cache, not the app',
                '.git/config': 'it belongs to git or a cache, not the app',
                'frontend/link.js': 'it is a link'
            })
        self.assertIn('frontend/extra.js', files)
        for name in left:
            self.assertNotIn(name, files)
            self.assertFalse((self.stage / name).exists(), name)

    def test_names_that_differ_only_in_capitals_keep_the_first_as_windows_would_clash(self):
        files, left = self.unpack(
            package([('frontend/App.js', 'first'), ('frontend/app.js', 'second')]))
        self.assertIn('frontend/App.js', files)
        self.assertEqual(
            left, {'frontend/app.js': 'a file with the same name, apart from capitals, came first'})
        self.assertEqual(
            [p.name for p in (self.stage / 'frontend').iterdir() if p.name.lower() == 'app.js'],
            ['App.js'])

    def test_a_name_that_could_land_outside_the_app_folder_still_stops_everything(self):
        for name in ('../escape.py', '/absolute.py', 'C:/x.py', 'frontend\\..\\..\\x.py', 'a/./b'):
            with self.subTest(name=name):
                with self.assertRaisesRegex(
                        ValueError, 'outside the app folder.*Nothing was changed.*Newest files'):
                    updates.unpack(package([(name, 'bad')]), self.stage, '0.2.0')
                self.assertFalse(self.stage.exists())

    def test_a_package_without_the_app_still_stops(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, 'w') as z:
            z.writestr('VERSION', '0.2.0')
        with self.assertRaisesRegex(ValueError, 'missing required'):
            updates.unpack(b.getvalue(), self.stage, '0.2.0')

    def test_the_note_counts_and_names(self):
        self.assertEqual(updates.left_out_words([]), '')
        one = updates.left_out_words([('a.txt', 'it is a link')])
        self.assertTrue(
            one.startswith(
                'One file in the release could not be put on this computer and was left out: '
                'a.txt (it is a link). Everything else was installed.'))
        many = updates.left_out_words([(f'f{i}', 'it is a link') for i in range(7)])
        self.assertIn(
            '7 files in the release could not be put on this computer and were left out, among them '
            'f0',
            many,
        )
        self.assertIn('f4 (it is a link). Everything else', many)
        self.assertNotIn('f5', many)

    def test_the_package_rule_is_unchanged(self):
        """What a package holds and Newest files downloads is still the narrow list; only receiving widened."""
        self.assertFalse(updates.allowed_path('newpart/screen.py'))
        self.assertFalse(updates.allowed_path('tests/test_api.py'))
        self.assertTrue(updates.release_path('newpart/screen.py'))
        # read online only, not downloaded
        for name in ('frontend/demo/recording.json', 'docs/img/marketing/hero.jpg',
                     'frontend/media/film/film.m3u8'):
            self.assertFalse(updates.allowed_path(name), name)
        for name in ('docs/testing.md', 'frontend/img/social-card.png', 'frontend/app-demo.js'):
            self.assertTrue(updates.allowed_path(name), name)
        for name in ('backend/data/x', '.git/config', 'frontend/CON.txt', '../x'):
            self.assertFalse(updates.release_path(name), name)


class AReleaseInstallsWithAFileLeftOut(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'backend/data').mkdir(parents=True)
        (self.root / 'backend/data/fleet.json').write_text('private settings')
        (self.root / 'backend/app.py').write_text('# old')
        for target, value in ((updates, '_PATH'),):
            p = patch.object(target, value, str(self.root / 'prefs.json'))
            p.start()
            self.addCleanup(p.stop)
        p = patch.object(updates, 'version', return_value='0.1.0')
        p.start()
        self.addCleanup(p.stop)

    def test_prepare_then_apply_installs_the_rest_and_says_what_was_left_out(self):
        data = package([('newpart/screen.py', '# new folder'), ('frontend/CON.txt', 'x'),
                        ('backend/data/fleet.json', 'not yours')])
        release = {
            'tag_name': 'v0.2.0',
            'assets': [
                {
                    'name': updates.FULL_ASSET,
                    'browser_download_url': 'https://github.com/Jbyjre/Deja_VU1/releases/download/v0.2.0/'
                    + updates.FULL_ASSET,
                    'digest': 'sha256:' + hashlib.sha256(data).hexdigest(),
                }
            ],
        }
        with patch.dict(os.environ, DEJAVU_LAUNCHER='1'), patch.object(updates, '_read_url',
                side_effect=[json.dumps(release).encode(), data]):
            ready = updates.prepare(self.root, channel='stable')
        self.assertEqual((ready['version'], ready['left_out']), ('0.2.0', 2))
        self.assertTrue(updates.apply_pending(self.root, lambda v: True))
        self.assertEqual((self.root / 'newpart/screen.py').read_text(), '# new folder')
        self.assertEqual((self.root / 'backend/app.py').read_text(), '# new')
        self.assertEqual((self.root / 'backend/data/fleet.json').read_text(), 'private settings')
        self.assertFalse((self.root / 'frontend/CON.txt').exists())
        self.assertIn(
            '2 files in the release could not be put on this computer and were left out: ',
            updates.last_note)
        self.assertIn("frontend/CON.txt (Windows can't use its name)", updates.last_note)
        self.assertIn('backend/data/fleet.json (it would replace your saved data)',
                      updates.last_note)

    def test_a_clean_release_leaves_no_note(self):
        stage = self.root / '.dejavu-update/stage'
        stage.mkdir(parents=True)
        (stage / 'VERSION').write_text('0.2.0')
        (stage.parent
         / 'pending.json').write_text(json.dumps({'version': '0.2.0', 'files': ['VERSION']}))
        self.assertTrue(updates.apply_pending(self.root, lambda v: True))
        self.assertEqual(updates.last_note, '')


if __name__ == '__main__':
    unittest.main()
