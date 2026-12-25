"""Translations: the scanner that lists the words on screen, the catalogue, and
the commands that hand out missing words and check what comes back
(tools/i18n_scan.py, tools/i18n.py, frontend/strings/).
tests/test_i18n_browser.py checks the page side."""

import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import i18n_scan as scan

_spec = importlib.util.spec_from_file_location("i18n_tool", os.path.join(ROOT, "tools", "i18n.py"))
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

STRINGS = os.path.join(ROOT, "frontend", "strings")


def texts(source):
    """What the scanner takes from a script."""
    out = []
    for lit in scan.lex(source):
        out += scan._collect(lit.text, lit.call)
    return out


class TestFindingWords(unittest.TestCase):
    def test_quoted_and_template_strings_that_read_as_words_are_found(self):
        found = texts(
            "toast('Needs you'); const a = \"Couldn't change\"; label = `Saved ${name} to "
            "${where}`;"
        )
        self.assertEqual(found, ["Needs you", "Couldn't change", "Saved {0} to {1}"])

    def test_a_sentence_made_of_pieces_numbers_them_in_order_and_strings_inside_the_pieces_are_found_too(
            self):
        found = texts("x = `${a} is ${on ? 'switched on' : 'switched off'} now`;")
        self.assertIn("{0} is {1} now", found)
        self.assertIn("switched on", found)
        self.assertIn("switched off", found)

    def test_names_paths_styles_selectors_codes_and_numbers_are_left_out(self):
        for text in [
                "ov-printers", "#tab-overview", ".card-head", "/api/printer",
                "https://example.com/x", "a.b.c", "M12 4l9 16H3zM12 10v4", "rgba(0, 0, 0, .5)",
                "1px solid #ccc", "section.card, section.stats", "SET_LED LED={0} WHITE={1}",
                "image/png", "KB", "12.5", "{0}", "(max-width: 720px)", "is-open tab-panel",
                "getUpdates", "PLA", "attribute vec3 p; void main(){ gl_Position = vec4(p, 1.0); }"
        ]:
            self.assertEqual(texts(f"x = {json.dumps(text)};"), [], text)

    def test_short_words_that_are_made_of_svg_path_letters_are_still_words(self):
        # "Save" and "Set" are built only from letters a path may use; a path
        # needs a digit.
        self.assertEqual(texts("a = 'Save'; b = 'Set';"), ["Save", "Set"])

    def test_plain_lowercase_phrases_and_short_time_sentences_are_words_but_one_lowercase_word_is_a_name(
            self):
        self.assertEqual(
            texts("a = 'no spool reported'; b = 'heater off'; c = 'waiting'; d = 'attention';"),
            ["no spool reported", "heater off"])
        # "{0} h ago" has one letter and "ago" outside its slot, fewer than the
        # four a sentence with slots needs, but it is for people. "{0} of {1}"
        # is left out: a pattern that starts with a slot and holds only "of"
        # would also match a model called "Lord of the Rings".
        self.assertEqual(
            texts("a = `${n} h ago`; b = `${m} d ago`; c = `${t} fed`; d = `${t} ran`;"),
            ["{0} h ago", "{0} d ago", "{0} fed", "{0} ran"])
        self.assertEqual(
            texts(
                "a = `${n}px`; b = `tab-${id}`; c = `is-${k}`; d = `${a} of ${b}`; e = `${n} mm`;"),
            [])

    def test_object_keys_and_case_labels_are_not_words(self):
        self.assertEqual(
            texts(
                "const m = { 'digital twin': 1, 'Needs you': 2 }; switch (x) { case 'Needs you': "
                "break; }"
            ),
            [],
        )
        self.assertEqual(texts("const m = { title: 'Needs you' };"), ["Needs you"])

    def test_i18n_t_takes_its_text_whatever_it_looks_like(self):
        self.assertEqual(texts("I18n.t('on'); I18n.t('Saved {name}', { name })"),
                         ["on", "Saved {name}"])

    def test_comments_and_regular_expressions_hide_nothing_and_add_nothing(self):
        found = texts(
            "// 'Not a word here'\n/* 'nor here' */ const re = /it's \"fine\"/g; a = 'Real words';")
        self.assertEqual(found, ["Real words"])

    def test_escapes_and_entities_are_read_the_way_the_page_will(self):
        self.assertEqual(texts(r"a = 'It’s here'; b = 'Save &amp; close';"),
                         ["It’s here", "Save & close"])

    def test_the_words_inside_html_are_found_and_code_is_not(self):
        html = (
            '<p>Press <b>Home</b> first.</p><button title="Open it" aria-label="Open">x</button>'
            '<pre>curl -s http://localhost</pre><code>M112</code><kbd>Ctrl</kbd>'
            '<p translate="no">Deja Vu1</p><input placeholder="Search everything"><script>'
            'var a = "Not words";</script>')
        found = texts(f"el.innerHTML = '{html}';")
        for want in ("Press", "Home", "first.", "Open it", "Open", "Search everything"):
            self.assertIn(want, found)
        for no in ("curl -s http://localhost", "M112", "Ctrl", "Deja Vu1", "Not words"):
            self.assertNotIn(no, found)

    def test_the_small_words_between_tags_are_found(self):
        found = texts("el.innerHTML = '<b>3</b> printing <i>of</i> <b>4</b> or <u>paused</u>';")
        for want in ("printing", "of", "or", "paused"):
            self.assertIn(want, found)

    def test_an_icon_stuck_to_a_label_is_not_part_of_the_text(self):
        found = texts("el.innerHTML = `<button>${icon}Sync</button><p>${name} printing</p>`;")
        self.assertIn("Sync", found)
        self.assertNotIn("{0}Sync", found)
        # a space: the piece may be a name, so both forms are listed
        self.assertIn("{1} printing", found)
        self.assertIn("printing", found)

    def test_attributes_alone_in_a_string_give_their_words(self):
        self.assertEqual(texts("a = `disabled title=\"Fix the loaded filament first\"`;"),
                         ["Fix the loaded filament first"])

    def test_a_template_with_too_little_text_around_its_pieces_is_not_a_sentence(self):
        for template in ("`${a} KB`", "`${a}${b}`", "`${a} · ${b}`"):
            self.assertEqual(texts(f"x = {template};"), [], template)

    def test_whitespace_is_collapsed_the_way_the_page_matches_it(self):
        self.assertEqual(texts("a = `  Two\n     lines   here `;"), ["Two lines here"])

    def test_the_servers_own_sentences_are_found_without_docstrings_and_with_pieces_numbered(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "m.py")
            with open(path, "w", encoding="utf-8") as f:
                f.write(
                    '"""A module docstring that is not shown."""\n\ndef f(x):\n'
                    '    """Not shown either."""\n    raise ValueError(f"Target must be between {x} '
                    'and {x + 1}")\n    return "Bed leveling check"\n')
            self.assertEqual(sorted(scan.scan_python(path)),
                             ["Bed leveling check", "Target must be between {0} and {1}"])


class TestTheCatalogue(unittest.TestCase):
    def test_a_key_is_made_from_the_words_so_changed_words_get_a_new_key(self):
        self.assertEqual(scan.key_for("Needs you"), scan.key_for("Needs you"))
        self.assertNotEqual(scan.key_for("Needs you"), scan.key_for("Need you"))
        self.assertEqual(len(scan.key_for("x")), scan.KEY_LEN)

    def test_two_texts_that_share_a_short_key_get_longer_ones(self):
        old = scan.KEY_LEN
        # 16 possible keys, so 60 texts must collide
        scan.KEY_LEN = 1
        try:
            made = scan.catalogue({f"Text number {i}": [] for i in range(60)})
        finally:
            scan.KEY_LEN = old
        self.assertEqual(len(made), 60)
        self.assertEqual(sorted(made.values()), sorted(f"Text number {i}" for i in range(60)))

    def test_the_same_words_in_two_files_are_one_entry_with_both_places(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("a.js", "b.js"):
                with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                    f.write("x = 'Needs you';")
            found = scan.scan(frontend=d, backend=d)
        self.assertEqual(found, {"Needs you": ["a.js", "b.js"]})

    def test_the_shipped_english_file_is_well_formed(self):
        with open(os.path.join(STRINGS, "en.json"), encoding="utf-8") as f:
            en = json.load(f)
        self.assertGreater(len(en), 3000)
        self.assertEqual(len(set(en.values())), len(en), "the same words listed twice")
        for key, text in en.items():
            self.assertTrue(
                scan.key_for(text).startswith(key) or len(key) > scan.KEY_LEN,
                f"{key} is not made from {text!r}")
            self.assertEqual(text, scan.normalise(text), f"{key}: spaces are collapsed and trimmed")
        for must in ("Needs you", "Halt", "Temperatures", "Save", "Sync", "heater off",
                     "Each file passes the Confirm Print check before it starts"):
            self.assertIn(must, en.values(), must)

    def test_the_language_list_is_valid_and_names_languages_the_translator_knows(self):
        with open(os.path.join(STRINGS, "languages.json"), encoding="utf-8") as f:
            data = json.load(f)
        codes = [item["code"] for item in data["languages"]]
        self.assertEqual(len(codes), len(set(codes)))
        self.assertGreaterEqual(len(codes), 10)
        for item in data["languages"]:
            self.assertEqual(sorted(item), ["code", "dir", "name", "native"])
            self.assertEqual(item["dir"], "ltr",
                             "right-to-left languages wait until the layout can be mirrored")
            self.assertIn(item["code"], tool.translate.LANGUAGES, item["code"])
        self.assertNotIn("en", codes)
        self.assertEqual([item["code"] for item in data["later"]], ["ar", "he"])

    def test_every_stored_translation_passes_the_checks_and_the_list_in_meta_matches_the_files(
            self):
        with open(os.path.join(STRINGS, "meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
        with open(os.path.join(STRINGS, "en.json"), encoding="utf-8") as f:
            en = json.load(f)
        self.assertEqual(meta["strings"], len(en), "run: python3 tools/i18n.py meta")
        files = sorted(
            n[:-5]
            for n in os.listdir(STRINGS)
            if n.endswith(".json") and n not in ("en.json", "languages.json", "meta.json"))
        self.assertEqual(sorted(meta["languages"]), files)
        for code in files:
            good, bad, _stale = tool.check_language(code)
            self.assertEqual(bad, [], f"{code}: {bad[:3]}")
            with open(os.path.join(STRINGS, code + ".json"), encoding="utf-8") as f:
                have = json.load(f)
            self.assertEqual(meta["languages"][code]["translated"],
                             len([k for k in have if k in en]), code)

    def test_the_page_and_the_scanner_agree_on_which_attributes_carry_words(self):
        with open(os.path.join(ROOT, "frontend", "i18n.js"), encoding="utf-8") as f:
            js = f.read()
        attrs = re.search(r"const ATTRS = \[([^\]]*)\]", js).group(1)
        self.assertEqual(re.findall(r"'([^']+)'", attrs), list(scan.ATTRS))
        skip = re.search(r"const SKIP = '([^']*)'", js).group(1)
        for tag in scan.NOT_WORDS:
            self.assertIn(tag, skip)

    def test_the_page_loads_the_loader_early_and_has_the_picker(self):
        with open(os.path.join(ROOT, "frontend", "index.html"), encoding="utf-8") as f:
            html = f.read()
        head = html[:html.index("</head>")]
        self.assertLess(head.index("theme-boot.js"), head.index('<script src="i18n.js"></script>'))
        self.assertIn('id="language-choice"', html)
        self.assertIn('id="language-note"', html)


class TestTheMatcher(unittest.TestCase):
    def test_a_text_without_a_translation_stays_whole(self):
        if not shutil.which("node"):
            self.skipTest("Node isn't installed")
        proc = subprocess.run(["node", os.path.join(HERE, "i18n_match_check.js")],
                              capture_output=True, encoding="utf-8", timeout=300)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class TestSpanishIsInstalled(unittest.TestCase):
    """Spanish, since 23 November 2026. Machine translated, not yet read by a
    native speaker."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(STRINGS, "en.json"), encoding="utf-8") as f:
            cls.en = json.load(f)
        with open(os.path.join(STRINGS, "es.json"), encoding="utf-8") as f:
            cls.es = json.load(f)

    def test_every_spanish_text_is_of_a_listed_english_one_and_none_is_blank(self):
        # New texts stay English until a translation round is asked for; the
        # page shows them in English.
        self.assertEqual([k for k in self.es if k not in self.en], [])
        self.assertEqual([k for k, v in self.es.items() if not v.strip()], [])

    def test_the_picker_offers_it_by_its_own_name(self):
        with open(os.path.join(STRINGS, "languages.json"), encoding="utf-8") as f:
            data = json.load(f)
        spanish = [item for item in data["languages"] if item["code"] == "es"]
        self.assertEqual(len(spanish), 1)
        self.assertEqual((spanish[0]["name"], spanish[0]["native"]), ("Spanish", "Español"))

    def test_the_screen_names_read_the_same_everywhere(self):
        glossary = tool.translate.load_glossary(tool.translate.GLOSSARY)
        chosen = glossary["chosen"]["es"]
        self.assertEqual(sorted(chosen), sorted(glossary["fixed"]))
        by_text = {text: key for key, text in self.en.items()}
        # some names only in sentences
        alone = [name for name in chosen if name in by_text and by_text[name] in self.es]
        self.assertTrue(alone)
        for name in alone:
            self.assertEqual(self.es[by_text[name]], chosen[name], name)

    def test_a_sentence_keeps_each_of_its_pieces_exactly_once(self):
        # Spanish plurals and word order can't repeat or drop a piece ({1}
        # twice was refused when the answers were merged). A choice ({1|device
        # is=dispositivo|devices are=dispositivos}) counts as its piece.
        for key, text in self.en.items():
            if key not in self.es:
                continue
            spanish = TestGermanIsInstalled.CHOICE.sub(r"{\1}", self.es[key])
            self.assertEqual(sorted(re.findall(r"\{\d+\}", text)),
                             sorted(re.findall(r"\{\d+\}", spanish)), text)


class TestGermanIsInstalled(unittest.TestCase):
    """German, since 9 December 2026, in the informal "du". Machine translated,
    not yet read by a native speaker. Where English glues a letter onto a word
    ("{0} setting{1} changed"), German picks whole words with a choice slot,
    {1|=Einstellung|s=Einstellungen}, which frontend/i18n.js fills from the
    English piece.
    """

    CHOICE = re.compile(r"\{(\d+)\|[^{}\n]*\}")

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(STRINGS, "en.json"), encoding="utf-8") as f:
            cls.en = json.load(f)
        with open(os.path.join(STRINGS, "de.json"), encoding="utf-8") as f:
            cls.de = json.load(f)

    def test_every_german_text_is_of_a_listed_english_one_and_none_is_blank(self):
        self.assertEqual([k for k in self.de if k not in self.en], [])
        self.assertEqual([k for k, v in self.de.items() if not v.strip()], [])

    def test_the_picker_offers_it_by_its_own_name(self):
        with open(os.path.join(STRINGS, "languages.json"), encoding="utf-8") as f:
            data = json.load(f)
        german = [item for item in data["languages"] if item["code"] == "de"]
        self.assertEqual(len(german), 1)
        self.assertEqual((german[0]["name"], german[0]["native"]), ("German", "Deutsch"))

    def test_the_screen_names_read_the_same_everywhere(self):
        glossary = tool.translate.load_glossary(tool.translate.GLOSSARY)
        chosen = glossary["chosen"]["de"]
        self.assertEqual(sorted(chosen), sorted(glossary["fixed"]))
        by_text = {text: key for key, text in self.en.items()}
        for name in [name for name in chosen if name in by_text and by_text[name] in self.de]:
            self.assertEqual(self.de[by_text[name]], chosen[name], name)

    def test_a_sentence_keeps_each_of_its_pieces_exactly_once_counting_a_choice_as_its_piece(self):
        for key, text in self.en.items():
            if key not in self.de:
                continue
            german = self.CHOICE.sub(r"{\1}", self.de[key])
            self.assertEqual(sorted(re.findall(r"\{\d+\}", text)),
                             sorted(re.findall(r"\{\d+\}", german)), text)

    def test_every_choice_is_well_formed(self):
        # Each option is "English piece=German words"; one option may stand
        # alone as the default.
        for value in self.de.values():
            for m in re.finditer(r"\{\d+\|([^{}\n]*)\}", value):
                options = m.group(1).split("|")
                self.assertTrue(options and all(o.count("=") <= 1 for o in options), value)
                # one default at most
                self.assertLessEqual(sum(1 for o in options if "=" not in o), 1, value)
                # and at least one English piece
                self.assertTrue(any("=" in o for o in options), value)

    def test_it_speaks_to_the_owner_as_du_not_sie(self):
        formal = re.compile(r"\b(Sie|Ihnen|Ihr|Ihre|Ihren|Ihrem|Ihrer|Ihres)\b")
        sentences = [
            v for v in self.de.values() if re.match(r"(Klicken|Drücken|Wählen|Öffnen) Sie\b", v)
        ]
        self.assertEqual(sentences, [])
        self.assertLess(sum(1 for v in self.de.values() if formal.search(v)), 40)


class _InstalledLanguage:
    """What every finished language must hold. A subclass names its code and its
    names in the picker."""

    CODE = NAME = NATIVE = ""
    CHOICE = TestGermanIsInstalled.CHOICE

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(STRINGS, "en.json"), encoding="utf-8") as f:
            cls.en = json.load(f)
        with open(os.path.join(STRINGS, cls.CODE + ".json"), encoding="utf-8") as f:
            cls.tr = json.load(f)

    def test_every_translation_is_of_a_listed_english_text_and_none_is_blank(self):
        # A text with no translation yet shows in English
        # (tools/i18n-check.js checks that the page does that).
        self.assertEqual([k for k in self.tr if k not in self.en], [])
        self.assertEqual([k for k, v in self.tr.items() if not v.strip()], [])

    def test_every_stored_translation_still_passes_the_checks(self):
        keep = tool.translate.load_glossary(tool.translate.GLOSSARY)["keep"]
        refused = [(k, self.en[k]) for k, v in self.tr.items() if tool.why_not(self.en[k], v, keep)]
        self.assertEqual(refused, [])

    def test_the_picker_offers_it_by_its_own_name(self):
        with open(os.path.join(STRINGS, "languages.json"), encoding="utf-8") as f:
            data = json.load(f)
        found = [item for item in data["languages"] if item["code"] == self.CODE]
        self.assertEqual([(item["name"], item["native"], item["dir"]) for item in found],
                         [(self.NAME, self.NATIVE, "ltr")])
        with open(os.path.join(STRINGS, "meta.json"), encoding="utf-8") as f:
            self.assertEqual(
                json.load(f)["languages"][self.CODE]["translated"],
                len([k for k in self.tr if k in self.en]))

    def test_the_screen_names_read_the_same_everywhere(self):
        glossary = tool.translate.load_glossary(tool.translate.GLOSSARY)
        chosen = glossary["chosen"][self.CODE]
        self.assertEqual(sorted(chosen), sorted(glossary["fixed"]))
        by_text = {text: key for key, text in self.en.items()}
        for name in [name for name in chosen if name in by_text and by_text[name] in self.tr]:
            self.assertEqual(self.tr[by_text[name]], chosen[name], name)

    def test_a_sentence_keeps_each_of_its_pieces_exactly_once_counting_a_choice_as_its_piece(self):
        for key, text in self.en.items():
            if key not in self.tr:
                continue
            words = self.CHOICE.sub(r"{\1}", self.tr[key])
            self.assertEqual(sorted(re.findall(r"\{\d+\}", text)),
                             sorted(re.findall(r"\{\d+\}", words)), text)

    def test_every_choice_is_well_formed(self):
        # "English piece=words" options, at most one bare default and at least
        # one English piece. Chinese has no plural ending, so its options may
        # be empty ({1|=|s=}); the slot only keeps the English "s" away.
        for value in self.tr.values():
            for m in re.finditer(r"\{\d+\|([^{}\n]*)\}", value):
                options = m.group(1).split("|")
                self.assertTrue(all(o.count("=") <= 1 for o in options), value)
                self.assertLessEqual(sum(1 for o in options if "=" not in o), 1, value)
                self.assertTrue(any("=" in o for o in options), value)

class TestFrenchIsInstalled(_InstalledLanguage, unittest.TestCase):
    """French, since 11 December 2026, in the informal "tu", with a no-break space
    before : ; ! ? and inside « ». Machine translated, not yet read by a native
    speaker."""

    CODE, NAME, NATIVE = "fr", "French", "Français"

    def test_it_speaks_to_the_owner_as_tu_not_vous(self):
        formal = re.compile(r"\b(vous|votre|vos)\b", re.IGNORECASE)
        self.assertEqual([v for v in self.tr.values() if formal.search(v)], [])

    def test_french_spacing_keeps_a_mark_on_the_line_of_its_word(self):
        # A plain space lets ";" or "?" start a line on a narrow card, and a
        # mark glued to a word is English spacing. Code, file-name rules and
        # shortcuts stay as they are.
        wrong = re.compile(r" [;:!?»]|« |[A-Za-zÀ-ÿ»)][!?;:](?=\s|$)")
        for key, value in self.tr.items():
            for m in wrong.finditer(value):
                self.assertIn(m.group(0).strip(), self.en[key], value)


class TestChineseIsInstalled(_InstalledLanguage, unittest.TestCase):
    """Simplified Chinese, since 11 December 2026, speaking as 你, with Chinese
    punctuation and a space between Chinese and Latin words. Machine
    translated, not yet read by a native speaker."""

    CODE, NAME, NATIVE = "zh-CN", "Simplified Chinese", "简体中文"

    def test_it_speaks_to_the_owner_as_ni_not_nin(self):
        self.assertEqual([v for v in self.tr.values() if "您" in v], [])

    def test_chinese_punctuation_next_to_chinese_words(self):
        # A Latin comma or question mark beside a Chinese character reads as a
        # typing slip; 、，。？！ belong there.
        latin = re.compile(r"[一-鿿][,;!?]|[,;!?][一-鿿]")
        self.assertEqual([v for v in self.tr.values() if latin.search(v)], [])

    def test_the_page_names_a_chinese_font_the_computer_already_has_and_downloads_none(self):
        with open(os.path.join(ROOT, "frontend", "style.css"), encoding="utf-8") as f:
            css = f.read()
        block = re.search(r"html:lang\(zh-CN\),\s*html:lang\(zh\) \{(.*?)\n\}", css, re.S)
        self.assertIsNotNone(block)
        for font in ('"PingFang SC"', '"Microsoft YaHei"', '"Noto Sans CJK SC"'):
            self.assertIn(font, block.group(1))
        for name in ("--font-sans", "--font-display", "--font-mono"):
            self.assertRegex(block.group(1), name + r":[^;]*var\(--cjk-sc\)")
        self.assertNotIn("url(", block.group(1))
        self.assertNotRegex(css, r"@font-face[^}]*(SC|CJK|Han|YaHei|PingFang)")
        self.assertIn("line-break: strict", block.group(1))


class TestGluedPiecesInEveryLanguage(unittest.TestCase):
    def test_pieces_glued_together_in_english_stay_together(self):
        # "No live link to {0}{1}." has no word between the name and " since
        # 10:32", so the page can't tell where one piece ends. Words between
        # them would cut the name in two ("P ... rinter A").
        with open(os.path.join(STRINGS, "en.json"), encoding="utf-8") as f:
            en = json.load(f)
        glued = re.compile(r"\{(\d+)\}\{(\d+)\}")
        codes = [
            n[:-5]
            for n in sorted(os.listdir(STRINGS))
            if n.endswith(".json") and n not in ("en.json", "languages.json", "meta.json")
        ]
        self.assertGreaterEqual(len(codes), 4)
        for code in codes:
            with open(os.path.join(STRINGS, code + ".json"), encoding="utf-8") as f:
                tr = json.load(f)
            for key, text in en.items():
                if key not in tr:
                    continue
                for a, b in glued.findall(text):
                    listed = [re.search(r"\{%s\|([^{}\n]*)\}" % n, tr[key]) for n in (a, b)]
                    if any(c and all("=" in o for o in c.group(1).split("|")) for c in listed):
                        # a choice with no default is read as one of its listed
                        # English pieces, so it can stand anywhere
                        continue
                    self.assertRegex(tr[key], r"\{%s(\|[^{}\n]*)?\}\{%s(\|[^{}\n]*)?\}" % (a, b),
                                     code + ": " + text)


# frontend/i18n.js run in Node with a stand-in page: enough to load a language
# and look sentences up, no browser.
NODE_LOOKUP = r"""
const fs = require('fs'), vm = require('vm'), path = require('path');
const [root, lang, cases] = process.argv.slice(1);
let src = fs.readFileSync(path.join(root, 'frontend/i18n.js'), 'utf8');
src = src.replace(/\}\)\(\);\s*$/, 'window.__lookup = lookup;\n})();');
const el = () => ({ classList: { add() {}, remove() {} }, append() {}, setAttribute() {}, style: {} });
const store = {}, window = {};
const ctx = { window, document: { head: el(), documentElement: el(), readyState: 'loading', addEventListener() {}, createElement: el },
  location: { search: '?lang=' + lang }, URLSearchParams, navigator: { languages: ['en'] }, console, Intl, Promise, Map, Set, RegExp, JSON,
  localStorage: { getItem: k => store[k] || null, setItem: (k, v) => { store[k] = v; } }, setTimeout: () => 0, clearTimeout() {},
  fetch: name => Promise.resolve({ ok: true, json: () => JSON.parse(fs.readFileSync(path.join(root, 'frontend', name), 'utf8')) }) };
vm.createContext(ctx);
vm.runInContext(src, ctx);
window.I18n.ready.then(() => console.log(JSON.stringify(JSON.parse(cases).map(t => window.__lookup(t)))));
"""


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class TestTheLoaderFillsSentences(unittest.TestCase):
    """Sentences the code builds from pieces, looked up the way the page does it."""

    def lookup(self, lang, texts):
        done = subprocess.run(["node", "-e", NODE_LOOKUP, ROOT, lang,
                               json.dumps(texts)],
                              capture_output=True,
                              text=True,
                              timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        return json.loads(done.stdout.strip().splitlines()[-1])

    def test_two_pieces_side_by_side_split_where_the_translation_chose_words(self):
        self.assertEqual(
            self.lookup("de", [
                "5 devices are paired: Phone, Laptop, Tablet, Desk and more.",
                "1 device is paired: Pixel 8."
            ]), [
                "5 Geräte sind gekoppelt: Phone, Laptop, Tablet, Desk und weitere.",
                "1 Gerät ist gekoppelt: Pixel 8."
            ])
        self.assertEqual(self.lookup("fr", ["Move Z minus, away from the nozzle"]),
                         ["Déplacer Z moins, away from the nozzle"])

    def test_the_space_before_the_next_piece_stays_after_a_chosen_word(self):
        # "{0} gate{1}{2}": {2} is " · best run of 5". The word chosen for {1}
        # must not take that space with it.
        self.assertEqual(
            self.lookup("de", ["3 gates · best run of 5", "1 gate", "1 gate · best run of 5"]),
            ["3 Tore · best run of 5", "1 Tor", "1 Tor · best run of 5"])
        self.assertEqual(self.lookup("fr", ["3 gates · best run of 5"]),
                         ["3 portes · best run of 5"])
        self.assertEqual(self.lookup("zh-CN", ["3 gates · best run of 5"]),
                         ["3 道门 · best run of 5"])

    def test_a_name_with_spaces_is_kept_whole_in_french_and_chinese(self):
        self.assertEqual(
            self.lookup("fr", ["Your 12 finished Galaxy Black PLA prints averaged 14 g."]),
            ["Tes 12 impressions terminées en Galaxy Black PLA ont utilisé 14 g en moyenne."])
        self.assertEqual(
            self.lookup("zh-CN", [
                "No live link to Printer A since 10:32. Its last reading is shown.",
                "Layer 5 of 120, 12.4 mm."
            ]), ["没有与 Printer A since 10:32的实时连接。显示的是最后一次读数。", "层 5 / 120, 12.4 mm。"])

    def test_plural_choices_fill_in_every_new_language(self):
        out = {
            lang: self.lookup(lang, ["1 setting changed", "3 settings changed"])
            for lang in ("fr", "zh-CN")
        }
        # Chinese has one form for any count
        self.assertEqual(out["zh-CN"][0].replace("1", "3"), out["zh-CN"][1])
        self.assertNotEqual(out["fr"][0], out["fr"][1])
        self.assertTrue(
            all(v and "{" not in v and "setting" not in v for vs in out.values() for v in vs), out)


class TestSentencesStayWhole(unittest.TestCase):
    """A sentence the server builds from a bare English word ('task' or 'tasks')
    leaves that word in English inside a translation."""

    PATTERN = re.compile(r"""\{['"][a-z ]{2,12}['"] if [^}]*else ['"][a-z ]{0,12}['"]\}""")
    # URL schemes and the like, which nobody reads
    ALLOWED = {("camera.py", "'https' if printer.endpoint.tls else 'http'")}

    def test_no_server_sentence_is_glued_together_from_english_words(self):
        found = []
        backend = os.path.join(ROOT, "backend")
        for name in sorted(os.listdir(backend)):
            if not name.endswith(".py") or name.startswith("tester"):
                continue
            with open(os.path.join(backend, name), encoding="utf-8") as f:
                for number, line in enumerate(f, 1):
                    for hit in self.PATTERN.findall(line):
                        if (name, hit.strip("{}")) not in self.ALLOWED:
                            found.append(f"{name}:{number} {hit}")
        self.assertEqual(
            found, [],
            "write each variant as its own whole sentence so a translation can reorder it")


class TestTheCodeNeverReadsItsOwnEnglish(unittest.TestCase):
    def test_no_script_compares_what_is_on_screen_with_an_english_word(self):
        # In another language, code that looks for a heading by its English
        # text, or compares a button with "On", stops working. Use
        # I18n.same(text, 'English'), I18n.source(text) or
        # I18n.englishText(element) (docs/translating.md).
        pattern = re.compile(
            r"(?:textContent|innerText)(?:\.trim\(\))?\s*(?:===|!==|==|!=)\s*['\"`(]")
        found = []
        frontend = os.path.join(ROOT, "frontend")
        for name in sorted(os.listdir(frontend)):
            if name.endswith(".js") and not name.startswith(("tester", "games")):
                with open(os.path.join(frontend, name), encoding="utf-8") as f:
                    for number, line in enumerate(f, 1):
                        if pattern.search(line):
                            found.append(f"{name}:{number}: {line.strip()[:90]}")
        self.assertEqual(found, [])


class TestChecksOnATranslation(unittest.TestCase):
    keep = ["Deja Vu1", "G-code"]

    def test_a_good_translation_passes(self):
        self.assertEqual(
            tool.why_not("Open {0} in Deja Vu1", "Öffne {0} in Deja Vu1", self.keep), []
        )
        self.assertEqual(tool.why_not("Send `M112` now", "Jetzt `M112` senden", self.keep), [])
        self.assertEqual(tool.why_not("<b>Home</b> first", "Zuerst <b>Home</b>", self.keep), [])

    def test_a_lost_changed_or_extra_placeholder_tag_code_or_link_is_refused(self):
        for source, result in [("Open {0}", "Öffnen"), ("Open {0}", "Öffne {1}"),
                               ("Open {0}", "Öffne {0} {0}"), ("<b>Home</b>", "Home"),
                               ("Send `M112`", "Senden `M113`"),
                               ("See https://a.b/c", "Siehe https://a.b/d"),
                               ("Press [[heads]]", "Drücke [[Köpfe]]"), ("Used %s", "Benutzt")]:
            self.assertTrue(tool.why_not(source, result, self.keep), (source, result))

    def test_a_kept_name_must_stay_as_written(self):
        self.assertTrue(tool.why_not("Open Deja Vu1", "Öffne Déjà Vu", self.keep))
        self.assertTrue(tool.why_not("Print the G-code", "Drucke den G-Code", self.keep))
        self.assertEqual(tool.why_not("Print", "Drucken", self.keep), [])

    def test_a_choice_slot_counts_as_its_piece_and_a_wrong_number_is_refused(self):
        self.assertEqual(
            tool.why_not(
                "{0} setting{1} changed", "{0} {1|=Einstellung|s=Einstellungen} geändert", self.keep
            ),
            [],
        )
        self.assertTrue(
            tool.why_not("{0} setting{1} changed", "{0} {2|=Einstellung|s=Einstellungen} geändert",
                         self.keep))
        self.assertTrue(
            tool.why_not("{0} setting{1} changed", "{0} Einstellungen geändert", self.keep))

    def test_empty_runaway_leftover_marks_and_changed_line_breaks_are_refused(self):
        for result in ("", "   ", None, 5, "x" * 500, "⟦0⟧ Drucken"):
            self.assertTrue(tool.why_not("Print", result, self.keep), repr(result))
        self.assertTrue(tool.why_not("One\nTwo", "Eins Zwei", self.keep))


class TestTheCommands(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        d = self.dir.name
        self.old = (tool.STRINGS, tool.EN, tool.LANGUAGES, tool.META, tool.i18n_scan.scan,
                    tool.head_sha)
        tool.STRINGS, tool.EN = d, os.path.join(d, "en.json")
        tool.LANGUAGES, tool.META = os.path.join(d, "languages.json"), os.path.join(d, "meta.json")
        tool.head_sha = lambda: "abc123"
        self.en = {
            scan.key_for(t): t for t in ("Needs you", "Open {0} in Deja Vu1", "Heater off", "Back")
        }
        self.a, self.b, self.c, self.d = list(self.en)
        self.write("en.json", self.en)
        self.write(
            "languages.json", {
                "languages": [{"code": "de", "name": "German", "native": "Deutsch", "dir": "ltr"},
                              {"code": "fr", "name": "French", "native": "Français", "dir": "ltr"}]
            })
        tool.i18n_scan.scan = lambda: {text: ["x.js"] for text in self.en.values()}
        self.glossary_path = os.path.join(d, "glossary.json")
        with open(tool.translate.GLOSSARY, encoding="utf-8") as src:
            glossary = json.load(src)
        # these tests start German from nothing
        glossary.get("chosen", {}).pop("de", None)
        with open(self.glossary_path, "w", encoding="utf-8") as dst:
            json.dump(glossary, dst, ensure_ascii=False, indent=2)
        self.real_glossary = tool.translate.GLOSSARY
        # keep the real glossary out of this
        tool.translate.GLOSSARY = self.glossary_path
        self.addCleanup(self.restore)

    def restore(self):
        tool.translate.GLOSSARY = self.real_glossary
        tool.STRINGS, tool.EN, tool.LANGUAGES, tool.META, tool.i18n_scan.scan, tool.head_sha = (
            self.old
        )

    def write(self, name, data):
        with open(os.path.join(self.dir.name, name), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)

    def read(self, name):
        with open(os.path.join(self.dir.name, name), encoding="utf-8") as f:
            return json.load(f)

    def run_tool(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = tool.main(list(argv))
        return code, out.getvalue()

    def test_todo_lists_only_what_a_language_lacks_with_instructions_and_context(self):
        path = os.path.join(self.dir.name, "todo.json")
        code, said = self.run_tool("todo", "de", "--out", path)
        self.assertEqual(code, 0)
        todo = self.read("todo.json")
        self.assertEqual(todo["items"], self.en)
        self.assertEqual(todo["language_name"], "German")
        self.assertIn("Never translate these names", todo["instructions"])
        self.assertEqual(todo["context"][self.a], ["x.js"])
        self.write("de.json", {self.a: "Braucht dich"})
        self.run_tool("todo", "de", "--out", path)
        self.assertEqual(sorted(self.read("todo.json")["items"]), sorted([self.b, self.c, self.d]))

    def test_screen_names_are_asked_for_once_and_remembered_for_every_later_round(self):
        path = os.path.join(self.dir.name, "todo.json")
        self.run_tool("todo", "de", "--out", path)
        todo = self.read("todo.json")
        self.assertIn("Confirm Print", todo["fixed_names"])
        self.assertIn("exactly that translation", todo["instructions"])
        self.write(
            "answers.json", {
                "chosen": {"Confirm Print": "Druck bestätigen", "Not a fixed name": "x"},
                "translations": {self.d: "Zurück"}
            })
        code, said = self.run_tool("merge", "de", os.path.join(self.dir.name, "answers.json"))
        self.assertEqual(code, 0)
        self.assertIn("Saved 1 screen name(s)", said)
        with open(self.glossary_path, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["chosen"]["de"], {"Confirm Print": "Druck bestätigen"})
        self.run_tool("todo", "de", "--out", path)
        again = self.read("todo.json")
        self.assertNotIn("Confirm Print", again["fixed_names"])
        self.assertIn("Confirm Print = Druck bestätigen", again["instructions"])

    def test_an_unknown_language_is_refused(self):
        with self.assertRaises(SystemExit):
            self.run_tool("todo", "xx")

    def test_merge_stores_the_good_answers_refuses_the_bad_and_ignores_unknown_keys(self):
        answers = os.path.join(self.dir.name, "answers.json")
        self.write(
            "answers.json", {
                "translations": {
                    self.a: "Braucht dich", self.b: "Öffne {1} in Deja Vu1", self.c: "Heizung aus",
                    "zzzzzzzzzz": "stray"
                }
            })
        code, said = self.run_tool("merge", "de", answers)
        self.assertEqual(code, 1, "something was refused, so the exit code says so")
        self.assertIn("stored 2, refused 1, ignored 1", said)
        self.assertEqual(self.read("de.json"), {self.a: "Braucht dich", self.c: "Heizung aus"})
        meta = self.read("meta.json")
        self.assertEqual(meta["languages"]["de"]["translated"], 2)
        self.assertEqual(meta["baseline"], "abc123")
        self.assertEqual(meta["strings"], 4)
        # The refused one is still wanted; a second answer for it is taken and
        # the file keeps the English order.
        self.write("answers.json", {self.b: "Öffne {0} in Deja Vu1"})
        code, _ = self.run_tool("merge", "de", answers)
        self.assertEqual(code, 0)
        self.assertEqual(list(self.read("de.json")), [self.a, self.b, self.c])

    def test_merge_drops_translations_of_words_that_are_gone(self):
        self.write("de.json", {self.a: "Braucht dich", "gone000000": "Weg"})
        self.write("answers.json", {self.d: "Zurück"})
        self.run_tool("merge", "de", os.path.join(self.dir.name, "answers.json"))
        self.assertEqual(sorted(self.read("de.json")), sorted([self.a, self.d]))

    def test_check_reports_a_stored_translation_that_no_longer_passes(self):
        self.write("de.json", {self.a: "Braucht dich", self.b: "Öffne in Deja Vu1"})
        code, said = self.run_tool("check")
        self.assertEqual(code, 1)
        self.assertIn("de: 1 good, 1 refused", said)

    def test_status_counts_translated_missing_refused_and_stale_and_names_the_files_not_made_yet(
            self):
        self.write("de.json", {self.a: "Braucht dich", self.b: "kaputt", "gone000000": "Weg"})
        code, said = self.run_tool("status")
        self.assertEqual(code, 0)
        de = next(line for line in said.splitlines() if line.startswith("de "))
        self.assertEqual(de.split()[2:], ["1", "2", "1", "1"])
        self.assertIn("(no file yet)",
                      next(line for line in said.splitlines() if line.startswith("fr ")))

    def test_review_points_a_reviewer_at_untranslated_odd_and_long_texts_and_gives_a_fixed_sample(
            self):
        self.write(
            "languages.json", {
                "languages": [{"code": "ru", "name": "Russian", "native": "Русский", "dir": "ltr"},
                              {"code": "de", "name": "German", "native": "Deutsch", "dir": "ltr"}]
            })
        self.write(
            "ru.json", {
                self.a: "Needs you", self.b: "Откройте {0} в Deja Vu1",
                self.c: "Нагреватель выключен и больше не греет совсем", self.d: "Heater back"
            })
        code, said = self.run_tool("review", "ru", "--sample", "2")
        self.assertEqual(code, 0)
        self.assertIn("ru (Russian): 4 of 4 texts translated", said)
        self.assertIn("identical to the English: 1", said)
        self.assertIn("none of the language's own script: 1", said)
        self.assertIn("Back -> Heater back", said)
        self.assertIn("x", said.split("longest compared with the English")[1])
        self.assertEqual(said,
                         self.run_tool("review", "ru", "--sample", "2")[1],
                         "the sample is the same every time")
        self.assertIn("de has no translations yet", self.run_tool("review", "de")[1])

    def test_extract_check_says_whether_the_catalogue_is_up_to_date(self):
        tool.i18n_scan.scan = lambda: {text: [] for text in self.en.values()}
        self.assertEqual(self.run_tool("extract", "--check")[0], 0)
        tool.i18n_scan.scan = lambda: {text: [] for text in list(self.en.values()) + ["A new text"]}
        code, said = self.run_tool("extract", "--check")
        self.assertEqual(code, 1)
        self.assertIn("1 new", said)
        self.run_tool("extract")
        self.assertIn("A new text", self.read("en.json").values())


if __name__ == "__main__":
    unittest.main()
