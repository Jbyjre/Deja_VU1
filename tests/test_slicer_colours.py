"""A head per object by colour in the Slicer.

Runs tests/slicer_colours_check.js in Node: the closest head by OKLab distance with the server's bands, where each head's colour comes
from (the colour checker, the printer's report, the Slicer's own setting; the Heads block's grey is no colour), the sentences, an
object's painted colour, and Match colours on a real plate model with one Undo. Also reads the page's pieces as source. The Node part
is skipped without Node.
"""

import os
import re
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, "frontend", name), encoding="utf-8") as fh:
        return fh.read()


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class TestColourMatchingInNode(unittest.TestCase):
    def test_the_node_checks_pass(self):
        out = subprocess.run(["node",
                              os.path.join(ROOT, "tests", "slicer_colours_check.js")],
                             capture_output=True,
                             text=True,
                             timeout=120)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("all ok", out.stdout)


class TestColourMatchingSource(unittest.TestCase):
    def test_the_bands_match_the_servers(self):
        with open(os.path.join(ROOT, "backend", "colour_map.py"), encoding="utf-8") as fh:
            server = fh.read()
        close = re.search(r"^CLOSE = ([0-9.]+)", server, re.M).group(1)
        far = re.search(r"^FAR = ([0-9.]+)", server, re.M).group(1)
        self.assertIn("const CLOSE = %s, FAR = %s;" % (close, far), read("slicer-filament.js"))

    def test_the_panel_and_the_list_use_it(self):
        prep = read("slicer-prepare.js")
        for piece in ('id="sl-match"', 'id="sl-i-colour"', "function matchColours(",
                      "SL.colours.matchAll(", "colour: o.colour || null", "colour: r.colour"):
            self.assertIn(piece, prep)
        model = read("slicer-model.js")
        self.assertIn("setTools(pairs) {", model)
        self.assertIn("setColour(ids, hex) {", model)

    def test_nothing_is_sent_to_the_printer(self):
        part = read("slicer-filament.js")
        start = part.index("a head per object, by colour")
        self.assertNotIn("postJSON", part[start:])
        self.assertIn("api('/api/colorcheck')", part[start:])


if __name__ == "__main__":
    unittest.main()
