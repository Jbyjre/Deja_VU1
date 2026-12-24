"""The head swap's page pieces, read as source: the script is loaded, nothing is
inline, every text goes through esc()."""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from frontend_parts import flat

FRONTEND = os.path.join(os.path.dirname(HERE), "frontend")


def read(name):
    with open(os.path.join(FRONTEND, name), encoding="utf-8") as handle:
        return handle.read()


class TestTheHeadSwapPage(unittest.TestCase):
    def test_the_script_is_loaded_after_the_workshop_and_the_printer_screen(self):
        page = read("index.html")
        self.assertIn('<script src="head-swap.js"></script>', page)
        self.assertGreater(page.index("head-swap.js"), page.index("workshop-live.js"))
        self.assertGreater(page.index("head-swap.js"), page.index("safe-controls.js"))

    def test_nothing_is_inline_and_text_from_the_printer_is_escaped(self):
        script = read("head-swap.js")
        self.assertIsNone(re.search(r"\son[a-z]+=", script))
        self.assertIsNone(re.search(r"\beval\(|new Function\(", script))
        for field in ("held.name", "held.material", "colour", "map.words", "head"):
            for found in re.finditer(r"\$\{([^}]*%s[^}]*)\}" % re.escape(field), script):
                inner = found.group(1)
                self.assertTrue(
                    "esc(" in inner
                    or "choices" in inner
                    or "map.can_change" in inner
                    or "what" in inner,
                    inner,
                )

    def test_the_gate_marks_each_colour_row_and_hands_the_page_to_the_script(self):
        part = read("workshop-camera.js")
        self.assertIn('data-th="${esc(f.toolhead)}"', part)
        self.assertIn("HeadSwap.into($('confirm-body'), gate)", part)
        self.assertIn('id="gate-fil-h"', part)
        self.assertIn("data-fix-colour", part)
        self.assertIn("HeadSwap.swap(", read("workshop-live.js"))

    def test_the_close_handler_ignores_a_late_event_and_the_demo_refuses_in_words(self):
        script = read("head-swap.js")
        self.assertRegex(
            flat(script),
            r"addEventListener\('close', \(\) => \{ if \(!\$\('confirm-dialog'\)\.open\) putBack\(\)"
        )
        demo = read("app-demo.js")
        self.assertIn("/api/printer/control/head-map", demo)
        self.assertIn(
            "Not in the online demo. The app changes which head prints which colour while your "
            "printer is idle.",
            demo)


if __name__ == "__main__":
    unittest.main()
