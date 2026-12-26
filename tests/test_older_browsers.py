"""What Safari before 18 needs: its own spelling of a few style rules, and no
selector it can't read, because it then skips the whole rule. Copying has to
work over plain http too, where a page has no navigator.clipboard."""
import re
import unittest
from pathlib import Path

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
STYLES = sorted(FRONTEND.glob("*.css")) + sorted((FRONTEND / "bench").glob("*.css"))
RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")


def rules(path):
    text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
    for selector, body in RULE.findall(text):
        found = {}
        for line in body.split(";"):
            name, colon, value = line.partition(":")
            if colon:
                found[name.strip()] = value.strip()
        yield " ".join(selector.split()), found


class TestStylesForOlderSafari(unittest.TestCase):
    def test_blur_and_selection_have_both_spellings(self):
        missing = []
        for path in STYLES:
            for selector, found in rules(path):
                for name in ("backdrop-filter", "user-select"):
                    # url() is the glass edge, which only Chromium draws
                    if name in found and "url(" not in found[name] \
                            and f"-webkit-{name}" not in found:
                        missing.append(f"{path.name}: {selector[:60]} {name}")
        self.assertEqual(missing, [])

    def test_no_rule_hangs_on_a_selector_safari_16_cannot_read(self):
        newer = re.compile(r":popover-open|:open\b|::details-content|:state\(")
        found = [f"{path.name}: {selector[:60]}" for path in STYLES
                 for selector, _ in rules(path) if newer.search(selector)]
        self.assertEqual(found, [])

    def test_a_hidden_scroll_bar_is_hidden_in_older_safari_too(self):
        hidden, wanted = set(), []
        for path in STYLES:
            for selector, found in rules(path):
                parts = [part.strip() for part in selector.split(",")]
                if found.get("display") == "none":
                    hidden.update(p[:-len("::-webkit-scrollbar")] for p in parts
                                  if p.endswith("::-webkit-scrollbar"))
                if found.get("scrollbar-width") == "none":
                    wanted += parts
        self.assertEqual([part for part in wanted if part not in hidden], [])


class TestScriptsForOlderSafari(unittest.TestCase):
    def test_no_function_that_came_after_safari_16(self):
        # an unknown function throws, and the press that called it does nothing
        newer = re.compile(
            r"\.checkVisibility\(|\b(Object|Map)\.groupBy\(|\bPromise\.(withResolvers|try)\(|"
            r"\bURL\.(canParse|parse)\(|\bAbortSignal\.any\(|\bRegExp\.escape\(|"
            r"\.(isSubsetOf|symmetricDifference|isWellFormed|moveBefore|toBase64)\(|"
            r"(?<!window\.)\brequestIdleCallback\(")
        found = [f"{path.name}:{number}" for path in sorted(FRONTEND.rglob("*.js"))
                 if "vendor" not in path.parts
                 for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
                 if newer.search(line)]
        self.assertEqual(found, [])


class TestCopying(unittest.TestCase):
    def test_every_copy_button_uses_the_way_that_works_over_http(self):
        # welcome.js is the product page, which is always on https
        users = [path.name for path in sorted(FRONTEND.glob("*.js"))
                 if "navigator.clipboard" in path.read_text(encoding="utf-8")]
        self.assertEqual(users, ["app-shell.js", "welcome.js"])


if __name__ == "__main__":
    unittest.main()
