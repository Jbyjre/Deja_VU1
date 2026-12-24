"""The line that installs, updates and starts Deja Vu1 is the same everywhere
and points at a script that is published."""
import html
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'backend'))
import paste_blocks

LINES = {'powershell': paste_blocks.POWERSHELL_LINE, 'bash': paste_blocks.SHELL_LINE}
ASSET = 'https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip'


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


def fenced(path):
    """Every install line in a guide, by language."""
    found = {}
    for lang, body in re.findall(r'```(powershell|bash)\n(.*?)```', read(path), re.S):
        if 'pages.dev/install' in body:
            found.setdefault(lang, set()).add(body.strip())
    return found


def on_page(path, attribute):
    """Every install line a page shows, by system."""
    found = {}
    for os_name, body in re.findall(attribute + r'="(win|unix)".*?<code>(.*?)</code>',
                                    read(path), re.S):
        found.setdefault('powershell' if os_name == 'win' else 'bash', set()).add(
            html.unescape(body))
    return found


class InstallLine(unittest.TestCase):
    def test_the_guides_show_the_one_line(self):
        expected = {k: {v} for k, v in LINES.items()}
        for path in ('README.md', 'docs/getting-started.md', 'docs/ai/install.md',
                     'docs/ai/run-and-update.md'):
            with self.subTest(path):
                self.assertEqual(fenced(path), expected)

    def test_settings_and_the_offline_page_show_the_one_line(self):
        expected = {k: {v} for k, v in LINES.items()}
        self.assertEqual(on_page('frontend/index.html', 'data-os-block'), expected)
        self.assertEqual(on_page('frontend/offline.html', 'data-block'), expected)

    def test_the_product_page_copies_the_line_it_shows_for_each_system(self):
        page = read('frontend/welcome.html')
        ways = re.split(r'data-for="', page)[1:]
        shown = {}
        for way in ways:
            copied = html.unescape(re.search(r'data-copy="([^"]*)"', way).group(1))
            self.assertEqual(copied, html.unescape(re.search(r'<code>(.*?)</code>', way).group(1)))
            shown[way.split('"', 1)[0]] = copied
        self.assertEqual(shown, {
            'win': LINES['powershell'], 'mac': LINES['bash'], 'linux': LINES['bash']})

    def test_the_launcher_asks_for_the_line_of_this_system(self):
        self.assertEqual(paste_blocks.for_this_computer('update', windows=True),
                         LINES['powershell'])
        self.assertEqual(paste_blocks.for_this_computer('start', windows=False), LINES['bash'])

    def test_the_names_an_older_launcher_asks_for_are_still_there(self):
        self.assertEqual(paste_blocks.UPDATE_POWERSHELL, LINES['powershell'])
        self.assertEqual(paste_blocks.START_BASH, LINES['bash'])

    def test_the_line_runs_a_script_that_is_published_with_the_page(self):
        for line in LINES.values():
            name = re.search(re.escape(paste_blocks.SITE) + r'/(\S+)', line).group(1)
            script = ROOT / 'frontend' / name
            self.assertTrue(script.is_file(), name)
            self.assertIn(line, script.read_text(encoding='utf-8'))

    def test_the_scripts_and_guides_fetch_the_file_the_release_job_publishes(self):
        self.assertIn('Deja_VU1.zip', read('.github/workflows/release.yml'))
        self.assertIn('SHA256SUMS.txt', read('.github/workflows/release.yml'))
        for name in ('frontend/install.sh', 'frontend/install.ps1'):
            script = read(name)
            self.assertIn('releases/latest/download', script)
            self.assertIn('Deja_VU1.zip', script)
            self.assertIn('SHA256SUMS.txt', script)
        for path in ('README.md', 'docs/getting-started.md', 'frontend/welcome.html'):
            self.assertIn(ASSET, read(path))


if __name__ == '__main__':
    unittest.main()
