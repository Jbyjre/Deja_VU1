"""
A reply that only carries an error is not data, and a list the page reads is checked before it is read.

A tester's record (19 December 2026) held "Cannot read properties of undefined (reading 'filter')" in the print queue and
"(reading 'length')" in the time-lapse list and the auto-print card: a server reply without its list was taken for data.
"""
import os
import re
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FRONTEND = os.path.join(os.path.dirname(HERE), "frontend")


def _read(name):
    with open(os.path.join(FRONTEND, name), encoding="utf-8") as fh:
        return fh.read()


class HasData(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node is not installed")
    def test_an_error_only_reply_is_not_data_and_everything_else_is_as_before(self):
        source = _read("app-shell.js")
        start = source.index("const ERROR_ONLY_KEYS")
        end = source.index("\n}\n", source.index("function hasData", start)) + 3
        script = source[start:end] + """
const cases = [
  [{ error: 'Internal error' }, false],
  [{ error: 'Module disabled', module_disabled: true }, false],
  [{ error: 'Too many', retry_after: 3 }, false],
  [{ connected: false, demo: false }, false],
  [{ connected: false, demo: true }, true],
  [{ connected: true }, true],
  [{ error: 'Lost', server_missing: true, connected: false, demo: false }, false],
  [{ items: [], error: 'one printer did not answer' }, true],
  [{}, true],
  [{ items: [] }, true],
  [null, false],
];
const wrong = cases.filter(([p, want]) => Boolean(hasData(p)) !== want).map(([p]) => JSON.stringify(p));
console.log(JSON.stringify(wrong));
"""
        out = subprocess.run(["node", "-e", script], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             universal_newlines=True, timeout=30, check=False)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(), "[]")


class ListsAreCheckedBeforeTheyAreRead(unittest.TestCase):
    def test_the_queue_time_lapses_and_auto_print_check_their_lists(self):
        queue = _read("workshop-files.js")
        self.assertRegex(queue, r"Array\.isArray\(q\.items\)[\s\S]{0,200}q\.items\.filter")
        lapse = _read("workshop-live.js")
        self.assertRegex(lapse,
                         r"Array\.isArray\(data\.sessions\)[\s\S]{0,300}data\.sessions\.length")
        auto = _read("farm-autoprint.js")
        self.assertRegex(auto, r"Array\.isArray\(data\.profiles\)[\s\S]{0,200}renderSlicer\(\)")
        self.assertTrue(re.search(r"const ERROR_ONLY_KEYS", _read("app-shell.js")))


if __name__ == "__main__":
    unittest.main()
