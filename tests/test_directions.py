"""A text that says "Settings › Phone & away" names a place that exists, in the
pages, the server's messages and the guides."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARROW = r"\s*(?:›|→|&rsaquo;|&rarr;|&gt;|\\u203a|>)\s*"

# Settings of the printer, the phone or another website
ELSEWHERE = {
    "Wi-Fi", "Network & internet", "Maintenance", "System", "Apps", "Usage", "Privacy & Security"
}
SKIP = re.compile(r"CHANGELOG|generated|evidence|all-pages|releases|tester-report-sample|welcome")


def places():
    rail = (ROOT / "frontend/rail.js").read_text(encoding="utf-8")
    shell = (ROOT / "frontend/app-shell.js").read_text(encoding="utf-8")
    found = {}
    for _, label, place in re.findall(r"\['(\w+)', '([^']+)', '(\w+)', '\w+',", rail):
        found.setdefault(place.capitalize(), set()).add(label)
    settings = shell[shell.index("  modules: ["):]
    settings = settings[:settings.index("\n  ]")]
    found["Settings"].update(re.findall(r"\[\s*'\w+',\s*'([^']+)',\s*\[", settings))
    found["Maintenance"].update(("Maintenance", "Error codes"))
    return found


def texts():
    for pattern in ("frontend/*.js", "frontend/*.html", "backend/*.py", "docs/*.md",
                    "docs/ai/*.md"):
        for path in sorted(ROOT.glob(pattern)):
            if not SKIP.search(str(path.relative_to(ROOT))):
                yield path, path.read_text(encoding="utf-8")
    yield ROOT / "README.md", (ROOT / "README.md").read_text(encoding="utf-8")


class TestDirections(unittest.TestCase):
    def test_every_named_place_exists(self):
        known = places()
        self.assertIn("Printers & connection", known["Settings"])
        self.assertIn("All printers", known["Printer"])
        names = "|".join(sorted(known) + ["Printers", "Slice", "Modules"])
        part = r"([A-Z][\w-]*(?: (?:& )?[\w&-]+){0,4})"
        arrows = re.compile(rf"(?<!System )(?<!Server )(?<![›→>] )(?<![\w-])({names}){ARROW}{part}")
        # the server's messages also write "Settings, Phone & away"
        commas = re.compile(rf"\b(Settings), {part}")
        wrong = []
        for path, text in texts():
            text = re.sub(r"</?(?:b|strong|em|span)>|\*\*|`", "", text).replace("&amp;", "&")
            found = list(arrows.finditer(text))
            if path.suffix == ".py" and path.name != "on_printer.py":
                text = re.sub(r'"\n\s*f?"', "", text)
                found = list(arrows.finditer(text)) + list(commas.finditer(text))
            for match in found:
                place, part = match.groups()
                parts = known.get(place, set())
                if any(part == p or part.startswith(p + " ") for p in parts | ELSEWHERE):
                    continue
                line = text.count("\n", 0, match.start()) + 1
                wrong.append(f"{path.relative_to(ROOT)}:{line}: {match.group(0)}")
        self.assertFalse(wrong, "\n" + "\n".join(wrong))


if __name__ == "__main__":
    unittest.main()
