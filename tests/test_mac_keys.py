"""On a Mac the texts name ⌘ and Option, in every language
(frontend/mac-keys.js)."""

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"

RUN = """
const texts = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let tell;
Object.defineProperty(globalThis, 'navigator', { value: { platform: process.argv[1] } });
globalThis.document = { documentElement: {} };
globalThis.MutationObserver = class { constructor(f) { tell = f; } observe() {} };
eval(require('fs').readFileSync('mac-keys.js', 'utf8'));
console.log(JSON.stringify(texts.map(data => {
  const node = { data, parentElement: { closest: () => null } };
  if (tell) tell([{ type: 'characterData', target: node }]);
  return node.data;
})));
"""


def shown(texts, platform="MacIntel"):
    done = subprocess.run(["node", "-e", RUN, platform], input=json.dumps(texts), cwd=FRONTEND,
                          capture_output=True, encoding="utf-8", timeout=60, check=True)
    return json.loads(done.stdout)


@unittest.skipUnless(shutil.which("node"), "Node is needed")
class TestKeyNamesOnAMac(unittest.TestCase):
    def test_sentences(self):
        said = {
            "Deleted every model. Ctrl Z brings them back.":
                "Deleted every model. ⌘ Z brings them back.",
            "Select with a box (Ctrl adds, Alt takes away)":
                "Select with a box (⌘ adds, Option takes away)",
            "Ctrl+J (Cmd+J on a Mac) opens it anywhere.": "⌘J opens it anywhere.",
            "Press Ctrl+C or ⌘C": "Press ⌘C",
            "Drücke Strg+C (Cmd+C auf dem Mac), um ihn zu kopieren":
                "Drücke ⌘C, um ihn zu kopieren",
            "Slice the plate first (Ctrl R).": "Slice the plate first (⌘ R).",
        }
        self.assertEqual(shown(list(said)), list(said.values()))

    def test_every_language(self):
        names_a_key = re.compile(r"Ctrl|Strg|Cmd|\bAlt\b")
        for path in sorted((FRONTEND / "strings").glob("*.json")):
            if path.name in ("languages.json", "meta.json"):
                continue
            words = json.loads(path.read_text(encoding="utf-8"))
            words = words.get("strings", words)
            texts = [t for t in words.values() if isinstance(t, str) and names_a_key.search(t)]
            self.assertGreater(len(texts), 30, path.name)
            # a key alone is written for the computer where it is drawn
            left = [t for t in shown(texts) if names_a_key.search(t) and len(t) > 5]
            self.assertEqual(left, [], path.name)

    def test_names_of_files_stay(self):
        names = ["Ctrl knob.stl", "Alt.gcode", "Altbau, 2 Teile", "Ctrl_box.3mf", "ALT 1.stl"]
        self.assertEqual(shown(names), names)

    def test_a_pc_is_left_alone(self):
        texts = ["Ctrl Z brings them back.", "Ctrl+K (Cmd+K on a Mac)"]
        self.assertEqual(shown(texts, "Win32"), texts)


if __name__ == "__main__":
    unittest.main()
