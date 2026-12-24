"""
The colour bench test page in a real browser (tools/bench-check.js), with the sensor's firmware running as a stand-in Pico
on a fake USB port: switching the checker on, connecting, brightness, one white and black for every spool, measuring by
button and keyboard, notes, removing and undoing, the other page letting go of the cable, a server restart that loses
nothing, the results and downloads, and a phone screen. It needs Node, Playwright for Node and a Chromium, so it is skipped
where they are missing. No real sensor.
"""

import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "bench-check.js")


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
class TestTheBenchPage(unittest.TestCase):
    def test_every_check_passed(self):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=900, cwd=ROOT)
        out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        self.assertEqual([line for line in out.splitlines() if line.startswith("  FAIL")], [])
        self.assertEqual(done.returncode, 0, out[-3000:])
        self.assertGreaterEqual(len([line for line in out.splitlines() if line.startswith("  ok")]),
                                45, out[-1500:])
