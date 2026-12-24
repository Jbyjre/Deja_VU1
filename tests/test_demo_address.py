"""
The online demo's web address is spelled the same way in every file (README, docs, the product page and
its social-card tags, the picture card). tools/demo-address.py reads and changes them together.
"""

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("demo_address", ROOT / "tools" / "demo-address.py")
demo_address = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo_address)


class TestDemoAddress(unittest.TestCase):
    def test_every_file_names_the_same_address(self):
        seen = demo_address.found()
        self.assertEqual(len(seen), 1, seen)
        host = next(iter(seen))
        self.assertTrue(demo_address.VALID.match(host), host)
        # The README, the product page and the social-card tags are among them.
        names = {n for paths in seen.values() for n in paths}
        self.assertIn("README.md", names)
        self.assertIn("frontend/welcome.html", names)
        # The first address still works: its Worker publishes one rule that sends every visitor to the same page here.
        self.assertIn("tools/old-address/_redirects", names)
        rules = [
            r.split()
            for r in (ROOT / "tools" / "old-address"
                      / "_redirects").read_text(encoding="utf-8").splitlines()
            if r and not r.startswith("#")
        ]
        self.assertEqual(rules, [["/*", f"https://{host}/:splat", "301"]])
        self.assertRegex((ROOT / "wrangler.jsonc").read_text(encoding="utf-8"),
                         r'"directory"\s*:\s*"\./tools/old-address"')
        # The host sends 404.html for an address it does not have. Without that file it answers with the dashboard and "found".
        self.assertTrue((ROOT / "frontend" / "404.html").is_file())

    def test_one_command_changes_every_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "README.md").write_text("[demo](https://old.name.workers.dev/?demo)\n",
                                            encoding="utf-8")
            (root / "docs" / "a.md").write_text(
                "see https://old.name.workers.dev and http://other.x.workers.dev/img\n",
                encoding="utf-8")
            (root / "CHANGELOG.md").write_text("https://old.name.workers.dev\n", encoding="utf-8")
            (root / "_redirects").write_text("/* https://old.name.workers.dev/:splat 301\n",
                                             encoding="utf-8")
            changed = demo_address.rewrite("deja-vu1.new-name.pages.dev", root)
            self.assertEqual(sorted(changed), ["README.md", "_redirects", "docs/a.md"])
            self.assertEqual(list(demo_address.found(root)), ["deja-vu1.new-name.pages.dev"])
            # history stays
            self.assertIn("old.name", (root / "CHANGELOG.md").read_text(encoding="utf-8"))
            self.assertIn("https://deja-vu1.new-name.pages.dev/?demo",
                          (root / "README.md").read_text(encoding="utf-8"))

    def test_a_half_address_is_refused(self):
        for bad in ("", "just-a-name", "https://x.workers.dev", "a b.workers.dev", "x.example.com",
                    "pages.dev"):
            with self.assertRaises(ValueError, msg=bad):
                demo_address.rewrite(bad, ROOT / "nonexistent")


if __name__ == "__main__":
    unittest.main()
