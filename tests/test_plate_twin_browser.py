"""
"Show on the printer": the Slicer's plate drawn on the 3D printer's bed before slicing.

The source checks run everywhere: the Slicer's button hands the plate over as an event with each object's triangles where it stands, the
Workshop passes it to the twin, the twin draws it only while nothing prints, and nothing in the path sends a request. The browser check
(tools/plate-twin-check.js) presses the button on demo data at 1366 and 390 px and compares the picture with the plate on and off; it needs
Node, Playwright for Node and a Chromium, so it is skipped where they are missing.
"""

import os
import re
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TOOL = os.path.join(ROOT, "tools", "plate-twin-check.js")


def _read(name):
    with open(os.path.join(ROOT, "frontend", name), encoding="utf-8") as f:
        return f.read()


def _function(text, name):
    start = text.index("function " + name + "(")
    depth, i = 0, text.index("{", start)
    while True:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
        i += 1


class TheSource(unittest.TestCase):
    def test_the_slicer_has_the_button_and_hands_over_world_triangles(self):
        prep = _read("slicer-prepare.js")
        self.assertIn("label: 'Show on the printer'", prep)
        body = _function(prep, "showOnPrinter")
        self.assertIn("M.worldShape(o).positions", body)
        self.assertIn("!o.hidden", body)
        self.assertIn("'dv-slicer-plate'", body)
        self.assertNotRegex(body, r"postJSON|fetch\(|api\(")

    def test_the_workshop_passes_it_to_the_twin_and_keeps_it_for_a_new_twin(self):
        main = _read("workshop.js")
        part2 = _read("workshop-twin.js")
        self.assertIn("addEventListener('dv-slicer-plate'", main)
        self.assertIn("$('twin-plate-off').addEventListener('click', () => showSlicerPlate(null))",
                      main)
        show = _function(part2, "showSlicerPlate")
        self.assertIn("twin.model.setSlicerPlate(twin.slicerPlate)", show)
        self.assertNotRegex(show, r"postJSON|fetch\(|runCommand")
        self.assertIn("if (twin.slicerPlate) twin.model.setSlicerPlate(twin.slicerPlate)", part2)

    def test_the_twin_draws_it_only_while_nothing_prints(self):
        part2 = _read("twin3d-motion.js")
        self.assertIn("const planned = !printing && shared.slicerMeshes.length > 0;", part2)
        self.assertIn("const real = !planned &&", part2)
        self.assertIn("} else if (planned) {", part2)
        twin = _read("twin3d.js")
        self.assertIn("setSlicerPlate(list) { return setSlicerPlate(list); }", twin)
        self.assertIn("slicerMeshes.forEach(m => free(m.mesh))", twin)

    def test_the_quiet_line_has_whole_sentences_for_each_case(self):
        part1 = _read("workshop-status.js")
        words = _function(part1, "plateWords")
        self.assertIn("1 object where it will print.", words)
        self.assertIn("objects where they will print.", words)
        self.assertIn("shows again when this print is over.", words)
        self.assertNotRegex(words, r"n === 1 \? 'object' : 'objects'")

    def test_a_temperature_for_one_object_is_offered_as_a_head_of_its_own(self):
        prep = _read("slicer-prepare.js")
        row = _function(prep, "tempRow")
        self.assertIn("A temperature for this object alone", row)
        self.assertIn("per head, not per object", row)
        self.assertIn("Print it with T{h}", row)
        free = _function(prep, "freeHeadFor")
        self.assertIn("x.id !== o.id", free)
        self.assertIn("P().setTool([o.id], h)", _function(prep, "bindTempRow"))

    def test_the_button_to_take_it_off_is_in_the_page(self):
        page = _read("index.html")
        self.assertTrue(
            re.search(
                r'<button type="button" class="btn small twin-plate-off" id="twin-plate-off" hidden>',
                page))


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
class TestShowOnThePrinter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["node", TOOL], capture_output=True, timeout=600, cwd=ROOT)
        cls.out = done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        cls.code = done.returncode

    def test_every_check_passed(self):
        self.assertEqual([line for line in self.out.splitlines() if line.startswith("FAIL")], [])
        self.assertEqual(self.code, 0, self.out[-3000:])

    def test_it_ran_at_both_widths(self):
        passed = [line for line in self.out.splitlines() if line.startswith("ok")]
        self.assertGreaterEqual(len(passed), 20, self.out[-1500:])
        self.assertTrue(
            any(line.startswith("ok   390:") and "draws the model" in line for line in passed),
            self.out[-1500:])


if __name__ == "__main__":
    unittest.main()
