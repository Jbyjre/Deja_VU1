"""Several printers in a real browser (tools/printers-check.js): found, signed
in to, renamed, moved, removed and added again, in setup and on Printer › All
printers, on a computer and on a phone. Skipped without Node, Playwright and
Chromium.
"""

import os
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "printers-check.js")


def _browser_ready():
    node = shutil.which("node")
    if not node:
        return False
    try:
        done = subprocess.run([node, TOOL, "--probe"], capture_output=True, timeout=60, cwd=ROOT)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


@unittest.skipUnless(_browser_ready(), "Node, Playwright for Node and a Chromium are needed")
class TestSeveralPrintersInABrowser(unittest.TestCase):

    def test_adding_changing_and_removing_printers(self):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=400, cwd=ROOT)
        out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        self.assertEqual(done.returncode, 0, "The check failed:\n" + out[-3000:])
        self.assertIn("PASSED", out)


class TestPrinterListSource(unittest.TestCase):
    """What the browser check relies on, for a computer without one."""

    def test_the_same_printer_is_known_by_its_serial_number_or_its_address(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node is needed")
        with open(os.path.join(ROOT, "frontend", "printer-list.js"), encoding="utf-8") as f:
            source = f.read()
        script = "const WorkshopStatus = {};\n" + source + """
          const U = 'http://192.168.1.5';
          const same = (a, b) => PrinterList.isSame(a, b);
          const got = [
            same({ url: U + ':7125' }, { url: U }),
            same({ url: U + ':7125' }, { url: U + ':80/' }),
            same({ url: U + ':7125' }, { url: U + ':7126' }),
            same({ url: U, serial: 'A' }, { url: 'http://192.168.1.9', serial: 'A' }),
            same({ url: U, serial: 'A' }, { url: U, serial: 'B' }),
          ];
          console.log(got.map(Number).join(''));
        """
        done = subprocess.run([node, "-"], input=script.encode(), capture_output=True, timeout=60)
        self.assertEqual(done.stdout.decode().strip(), "11010", done.stderr.decode())


if __name__ == "__main__":
    unittest.main()
