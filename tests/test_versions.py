"""The version history, the VERSION file, the changelog and the GitHub release
agree."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'backend'))
import app_updates

HISTORY = json.loads((ROOT / 'frontend/versions.json').read_text(encoding='utf-8'))['versions']
FRONTEND = ''.join(p.read_text(encoding='utf-8') for p in (ROOT / 'frontend').glob('*.js')) + \
    (ROOT / 'frontend/index.html').read_text(encoding='utf-8')
TABS = set(
    re.findall(
        r'(?:data-tab="|id="tab-(?=[a-z]+" class="tab-panel"))([a-z]+)"',
        (ROOT / 'frontend/index.html').read_text(encoding='utf-8')))


class VersionHistory(unittest.TestCase):
    def test_newest_entry_is_the_installed_version(self):
        self.assertEqual(HISTORY[0]['version'], app_updates.version(ROOT))

    def test_newest_first_with_real_dates(self):
        keys = [app_updates.version_key(v['version']) for v in HISTORY]
        self.assertEqual(keys, sorted(keys, reverse=True))
        self.assertEqual(len(set(keys)), len(keys))
        dates = [v['date'] for v in HISTORY]
        self.assertEqual(dates, sorted(dates, reverse=True))
        for d in dates:
            self.assertRegex(d, r'^2\d{3}-\d\d-\d\d$')

    def test_every_version_is_in_the_changelog(self):
        changelog = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8')
        for v in HISTORY:
            self.assertTrue(f"## {v['version']} " in changelog,
                            f"CHANGELOG.md has no ## {v['version']} heading")

    def test_every_entry_is_complete_and_tours_point_at_real_screens(self):
        for v in HISTORY:
            for field in ('name', 'summary', 'changes', 'highlights'):
                self.assertTrue(v.get(field), f"{v['version']} has no {field}")
            self.assertIsInstance(v['published'], bool)
            for h in v['highlights']:
                self.assertTrue(h['title'] and h['text'])
                self.assertTrue(h['target'].startswith('#'), h['target'])
                ident = h['target'][1:]
                self.assertTrue(
                    re.search(
                        rf"""(id="{ident}"|id = '{ident}'|id='{ident}'|'{ident}')""", FRONTEND
                    ),
                    f'{ident} is not on any screen',
                )
                if 'tab' in h:
                    self.assertIn(h['tab'], TABS)

    def test_release_notes_come_from_the_same_entry(self):
        out = subprocess.run(
            [sys.executable,
             str(ROOT / 'tools/release-notes.py'), HISTORY[0]['version']],
            capture_output=True,
            text=True,
            check=True).stdout
        self.assertIn(HISTORY[0]['name'], out)
        for change in HISTORY[0]['changes']:
            self.assertIn(change, out)

    def test_release_workflow_publishes_the_package_the_updater_wants(self):
        workflow = (ROOT / '.github/workflows/release.yml').read_text(encoding='utf-8')
        self.assertIn('deja-vu1-update.zip', workflow)
        updater = (ROOT / 'backend/app_updates.py').read_text()
        self.assertIn("LEGACY_ASSET = 'deja-vu1-update.zip'", updater)
        self.assertIn("FULL_ASSET = 'Deja_VU1.zip'", updater)
        self.assertIn('Deja_VU1.zip', workflow)
        self.assertIn('--legacy', workflow)
        self.assertIn('tools/package-update.py', workflow)
        self.assertIn('tools/release-notes.py', workflow)


class EveryMergeIsARelease(unittest.TestCase):
    """A merge that did not raise VERSION still becomes the next numbered release."""

    def test_workflow_runs_on_every_merge_and_numbers_the_next_one(self):
        workflow = (ROOT / '.github/workflows/release.yml').read_text(encoding='utf-8')
        # every push to main
        self.assertNotIn('paths:', workflow)
        self.assertIn('tools/next-release.py', workflow)
        self.assertIn('git push origin HEAD:main', workflow)

    def test_a_marketing_video_merge_publishes_no_release(self):
        # The one merge that isn't a release. The message reaches the shell
        # through env, so a merge title can't run as code.
        workflow = (ROOT / '.github/workflows/release.yml').read_text(encoding='utf-8')
        self.assertIn("MESSAGE: ${{ github.event.head_commit.message }}", workflow)
        self.assertIn("grep -qiF '[marketing video]'", workflow)
        decide = workflow.index('[marketing video]\'; then')
        # checked before any numbering
        self.assertLess(decide, workflow.index('python tools/next-release.py'))

    def test_the_waiting_stops_point_at_real_screens(self):
        data = json.loads((ROOT / 'frontend/versions.json').read_text(encoding='utf-8'))
        for h in (data.get('next') or {}).get('highlights') or []:
            self.assertTrue(h['title'] and h['text'])
            ident = h['target'][1:]
            self.assertTrue(
                re.search(rf"""(id="{ident}"|id = '{ident}'|id='{ident}'|'{ident}')""", FRONTEND),
                f'{ident} is not on any screen')
            if 'tab' in h:
                self.assertIn(h['tab'], TABS)

    def test_a_release_walks_through_every_spot_that_changed(self):
        import datetime
        import importlib.util
        import shutil
        import tempfile
        spec = importlib.util.spec_from_file_location(
            'next_release', ROOT / 'tools/next-release.py'
        )
        nr = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(nr)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'frontend').mkdir()
            data = json.loads((ROOT / 'frontend/versions.json').read_text(encoding='utf-8'))
            data['next'] = {
                'highlights': [{
                    'title': 'Prints', 'tab': 'control', 'target': '#prints',
                    'text': 'Every print, day by day.'
                }, {
                    'title': 'Broken', 'target': 'no-hash',
                    'text': 'A stop without a place is left out.'
                }],
                'changes': ['Every print has a page.', 'Copy works on a phone.']
            }
            (root / 'frontend/versions.json').write_text(json.dumps(data), encoding='utf-8')
            shutil.copy(ROOT / 'CHANGELOG.md', root / 'CHANGELOG.md')
            nr.write(root, nr.bump(app_updates.version(ROOT)), ['Prints'],
                     datetime.date(2099, 1, 2))
            after = json.loads((root / 'frontend/versions.json').read_text(encoding='utf-8'))
            self.assertEqual([h['target'] for h in after['versions'][0]['highlights']],
                             ['#prints', '#version-history'])
            self.assertEqual(after['next']['highlights'], [])
            self.assertEqual(after['next']['changes'], [])
            # what was written for this release is listed; the title names it
            self.assertEqual((after['versions'][0]['name'], after['versions'][0]['changes']),
                             ('Prints', ['Every print has a page.', 'Copy works on a phone.']))

    def test_a_long_release_name_is_cut_at_a_whole_word_and_the_toast_adds_no_fourth_dot(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            'next_release', ROOT / 'tools/next-release.py'
        )
        nr = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(nr)
        import datetime
        import shutil
        import tempfile
        long = 'Settings, Security: you choose who can use Deja Vu1, and pages run only their own scripts'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'frontend').mkdir()
            shutil.copy(ROOT / 'frontend/versions.json', root / 'frontend/versions.json')
            shutil.copy(ROOT / 'CHANGELOG.md', root / 'CHANGELOG.md')
            nr.write(root, nr.bump(app_updates.version(ROOT)), [long], datetime.date(2099, 1, 2))
            name = json.loads((root / 'frontend/versions.json').read_text(
                encoding='utf-8'))['versions'][0]['name']
        self.assertLessEqual(len(name), 80)
        self.assertTrue(name.endswith('...'))
        stem = name[:-3]
        self.assertTrue(long.startswith(stem))
        self.assertEqual(long[len(stem)], ' ')          # the cut fell between two words
        source = (ROOT / 'frontend/versions.js').read_text(encoding='utf-8')
        # the toast leaves out its own full stop after "..."
        self.assertRegex(source, r'\[\.!\?…\]\$/\.test\(')
        # An update that was put back is announced once for each try.
        self.assertIn("store.get(PUT_BACK) !== String(last.at)", source)
        self.assertIn("store.set(PUT_BACK, String(last.at))", source)

    def test_release_notes_take_the_pull_requests_title_and_never_a_sign_off_line(self):
        """0.20.71 to .73 and .79 to .80 were named "Co-Authored-By: ..." because
        the title sat on the merge's first line."""
        import importlib.util
        import shutil
        import subprocess
        import tempfile
        if not shutil.which('git'):
            self.skipTest('git is not installed')
        spec = importlib.util.spec_from_file_location(
            'next_release', ROOT / 'tools/next-release.py'
        )
        nr = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(nr)
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.invalid',
                       GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@example.invalid')
            git = lambda *a: subprocess.run(
                ['git', *a], cwd=tmp, env=env, check=True, capture_output=True)
            git('init', '-q')
            git('commit', '-q', '--allow-empty', '-m', 'Start')
            git('tag', 'v0')
            trailers = '\n\nCo-Authored-By: Someone <noreply@example.invalid>\nTool-Session: https://example.invalid/s'
            git('commit', '-q', '--allow-empty', '-m',
                'Merge pull request #170: Keep the search results open' + trailers)
            git('commit', '-q', '--allow-empty', '-m',
                'Merge pull request #12 from me/branch\n\nPrint from the stage' + trailers)
            git('commit', '-q', '--allow-empty', '-m',
                'Merge pull request #13 from me/other' + trailers)
            git('commit', '-q', '--allow-empty', '-m', 'Measure the bed mesh (#153)' + trailers)
            found = nr.titles('v0', root=tmp)
            # A tag on a copy of an older commit (same files, another number)
            # still marks the same place.
            Path(tmp, 'VERSION').write_text('1\n')
            git('add', 'VERSION')
            git('commit', '-q', '-m', 'Release 1')
            tree = git('rev-parse', 'HEAD^{tree}').stdout.decode().strip()
            git('tag', 'v1',
                git('commit-tree', tree, '-m', 'Release 1, as it was').stdout.decode().strip())
            Path(tmp, 'VERSION').write_text('2\n')
            git('commit', '-q', '-am', 'Print from the phone')
            self.assertEqual(nr.titles('v1', root=tmp), ['Print from the phone'])
        self.assertEqual(
            found,
            ['Measure the bed mesh (#153)', 'Print from the stage', 'Keep the search results open'])
        self.assertFalse([t for t in found if 'Co-Authored' in t or 'Tool-Session' in t])

    def test_no_release_in_the_history_is_named_after_a_sign_off_line(self):
        data = json.loads((ROOT / 'frontend/versions.json').read_text(encoding='utf-8'))
        for entry in data['versions']:
            text = json.dumps({k: entry.get(k) for k in ('name', 'summary', 'changes')})
            self.assertNotRegex(text, r'Co-Authored-By|\w-Session:|Signed-off-by', entry['version'])
        self.assertNotRegex((ROOT / 'CHANGELOG.md').read_text(encoding='utf-8'),
                            r'(?m)^(## .*|- )(Co-Authored-By|\w+-Session:)')

    def test_next_release_writes_an_entry_the_version_tests_accept(self):
        import datetime
        import importlib.util
        import shutil
        import tempfile
        spec = importlib.util.spec_from_file_location(
            'next_release', ROOT / 'tools/next-release.py'
        )
        nr = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(nr)
        self.assertEqual(nr.bump('0.9.0'), '0.9.1')
        self.assertEqual(nr.bump('1.9.19'), '1.9.20')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'frontend').mkdir()
            data = json.loads((ROOT / 'frontend/versions.json').read_text(encoding='utf-8'))
            data['next'] = {'highlights': [], 'changes': []}
            (root / 'frontend/versions.json').write_text(json.dumps(data), encoding='utf-8')
            shutil.copy(ROOT / 'CHANGELOG.md', root / 'CHANGELOG.md')
            new = nr.bump(app_updates.version(ROOT))
            nr.write(root, new, ['Smoother updates', 'A fix'], datetime.date(2099, 1, 2))
            self.assertEqual((root / 'VERSION').read_text().strip(), new)
            top = json.loads(
                (root / 'frontend/versions.json').read_text(encoding='utf-8'))['versions'][0]
            self.assertEqual((top['version'], top['name'], top['changes'], top['published']),
                             (new, 'Smoother updates', ['Smoother updates', 'A fix'], True))
            self.assertTrue(top['highlights'][0]['target'].startswith('#'))
            self.assertEqual(top['highlights'][-1]['target'], '#version-history')
            log = (root / 'CHANGELOG.md').read_text(encoding='utf-8')
            self.assertIn(
                f'## {new} (2 January 2099): Smoother updates\n\n- Smoother updates\n- A fix\n',
                log)
            self.assertLess(log.index(f'## {new} '), log.index(f'## {HISTORY[0]["version"]} '))
