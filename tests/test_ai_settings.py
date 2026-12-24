"""
AI settings: which connected AI and model does each job, and where the AI's hints show.

No test here needs a real AI. The model is the scripted stand-in from test_ai_assistant, and a second
connection is made the way that file makes the first (a stand-in program, a stand-in answer).

    python3 -m unittest tests.test_ai_settings
"""

import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ai_assistant         # noqa: E402
import ai_assistant_part3   # noqa: E402
import ai_providers         # noqa: E402
from frontend_parts import read_frontend   # noqa: E402
from test_ai_assistant import Base, PRINTER   # noqa: E402


class AISettingsBase(Base):
    def setUp(self):
        super().setUp()
        with patch.object(ai_providers, "ask", return_value="ready"):
            ai_assistant.test("codex")
        ai_assistant.select(provider="claude-code")
        self.assertEqual({c["id"] for c in ai_assistant.status()["connections"]},
                         {"claude-code", "codex"})

    def asked(self, job=None):
        """What the stand-in model was asked as: [(AI, model), ...]."""
        seen = []

        def ask(pid, model, system, messages):
            seen.append((pid, model))
            return "Done."

        with patch.object(ai_providers, "ask", ask):
            ai_assistant.chat(self.tid, "make a bracket", PRINTER, demo=True, job=job)
            self.wait()
        return seen


class TestHints(AISettingsBase):
    def test_every_hint_shows_until_the_owner_chooses_otherwise(self):
        status = ai_assistant.status()
        self.assertEqual(status["hints"], "all")
        self.assertEqual(set(status["hint_words"]), {"all", "few", "none"})

    def test_the_choice_is_kept_and_a_wrong_one_is_refused_in_words(self):
        for level in ("few", "none", "all"):
            self.assertEqual(ai_assistant.select(hints=level)["hints"], level)
            self.assertEqual(ai_assistant_part3._settings()["hints"], level)
        with self.assertRaises(ValueError) as caught:
            ai_assistant.select(hints="loud")
        self.assertIn("all, few or none", str(caught.exception))
        self.assertEqual(ai_assistant.status()["hints"], "all")

    def test_a_damaged_saved_value_reads_as_every_hint(self):
        s = ai_assistant_part3._settings()
        s["hints"], s["mode"], s["talk"] = ["nonsense"], {"a": 1}, 7
        ai_assistant_part3.storage.save_json(ai_assistant_part3._SETTINGS_PATH, s)
        status = ai_assistant.status()
        self.assertEqual((status["hints"], status["talk"], status["mode"]),
                         ("all", "normal", ai_assistant.DEFAULT_MODE))


class TestWhichAIDoesWhat(AISettingsBase):
    def test_every_job_follows_the_ai_in_use_until_one_is_chosen(self):
        jobs = ai_assistant.status()["jobs"]
        self.assertEqual(set(jobs), {"chat", "watch", "parts"})
        for row in jobs.values():
            self.assertEqual(row["ai"], "")
            self.assertEqual(row["using"]["id"], "claude-code")

    def test_a_job_can_have_its_own_ai_and_model_and_the_others_stay_put(self):
        jobs = ai_assistant.select(jobs={"parts": {"ai": "codex", "model": "small-one"}})["jobs"]
        self.assertEqual((jobs["parts"]["ai"], jobs["parts"]["model"]), ("codex", "small-one"))
        self.assertEqual(jobs["parts"]["using"]["id"], "codex")
        self.assertEqual(jobs["parts"]["using"]["model"], "small-one")
        self.assertEqual(jobs["watch"]["ai"], "")
        self.assertEqual(jobs["chat"]["using"]["id"], "claude-code")
        # the AI in use did not change
        self.assertEqual(ai_assistant.status()["provider"], "claude-code")

    def test_the_watch_choice_lands_where_the_watch_reads_it(self):
        ai_assistant.select(jobs={"watch": {"ai": "codex", "model": "eyes-1"}})
        watch = ai_assistant_part3._settings()["watch"]
        self.assertEqual((watch["ai"], watch["model"]), ("codex", "eyes-1"))
        chosen = ai_assistant_part3._watch_ai(ai_assistant.status(), watch)
        self.assertEqual((chosen["provider"], chosen["model"]), ("codex", "eyes-1"))

    def test_choosing_the_watch_ai_on_the_watch_card_drops_the_model_of_the_other_ai(self):
        ai_assistant.select(jobs={"watch": {"ai": "codex", "model": "eyes-1"}})
        ai_assistant.watch_settings(ai="claude-code")
        watch = ai_assistant_part3._settings()["watch"]
        self.assertEqual((watch["ai"], watch["model"]), ("claude-code", ""))
        ai_assistant.watch_settings(ai="")
        self.assertEqual(ai_assistant_part3._settings()["watch"]["ai"], "")

    def test_same_as_chat_clears_the_choice_and_a_model_needs_its_ai(self):
        ai_assistant.select(jobs={"parts": {"ai": "codex", "model": "small-one"}})
        jobs = ai_assistant.select(jobs={"parts": {"ai": "", "model": "orphan"}})["jobs"]
        self.assertEqual((jobs["parts"]["ai"], jobs["parts"]["model"]), ("", ""))

    def test_an_ai_that_is_not_connected_and_a_job_that_does_not_exist_are_refused(self):
        with self.assertRaises(ValueError) as caught:
            ai_assistant.select(jobs={"parts": {"ai": "openrouter", "model": "x"}})
        self.assertIn("connected", str(caught.exception))
        with self.assertRaises(ValueError):
            ai_assistant.select(jobs={"printing": {"ai": "codex"}})
        with self.assertRaises(ValueError):
            ai_assistant.select(jobs=["parts"])
        self.assertEqual(ai_assistant.status()["jobs"]["parts"]["ai"], "")

    def test_a_job_whose_ai_was_disconnected_goes_back_to_the_one_in_use(self):
        ai_assistant.select(jobs={"parts": {"ai": "codex", "model": "small-one"}})
        ai_assistant.forget("codex")
        row = ai_assistant.status()["jobs"]["parts"]
        self.assertEqual((row["ai"], row["model"]), ("", ""))
        self.assertEqual(row["using"]["id"], "claude-code")
        self.assertEqual(self.asked("parts"),
                         [("claude-code", ai_assistant.status()["connections"][0]["model"])])


class TestChatUsesTheChosenAI(AISettingsBase):
    def test_a_part_request_is_answered_by_the_ai_chosen_for_parts(self):
        ai_assistant.select(jobs={"parts": {"ai": "codex", "model": "small-one"}})
        self.assertEqual(self.asked("parts"), [("codex", "small-one")])

    def test_an_ordinary_request_is_still_answered_by_the_ai_in_use(self):
        ai_assistant.select(jobs={"parts": {"ai": "codex", "model": "small-one"}})
        self.assertEqual([pid for pid, _ in self.asked()], ["claude-code"])

    def test_a_job_the_chat_does_not_know_is_ignored_not_trusted(self):
        ai_assistant.select(jobs={"parts": {"ai": "codex", "model": "small-one"}})
        self.assertEqual([pid for pid, _ in self.asked("watch")], ["claude-code"])
        self.assertEqual([pid for pid, _ in self.asked("../../etc")], ["claude-code"])

    def test_asking_again_with_another_ai_uses_that_ai_not_the_jobs(self):
        ai_assistant.select(jobs={"parts": {"ai": "codex", "model": "small-one"}})

        def failing(pid, model, system, messages):
            raise ai_providers.AIError("The service says: 503 high demand. Try again soon")

        with patch.object(ai_providers, "ask", failing):
            ai_assistant.chat(self.tid, "make a bracket", PRINTER, demo=True, job="parts")
            self.wait()
        seen = []

        def ok(pid, model, system, messages):
            seen.append(pid)
            return "Done."

        with patch.object(ai_providers, "ask", ok):
            ai_assistant.retry(self.tid, "claude-code", PRINTER, demo=True)
            self.wait()
        self.assertEqual(seen, ["claude-code"])

    def test_the_cost_limit_counts_the_price_of_the_ai_that_will_answer(self):
        ai_assistant.select(jobs={"parts": {"ai": "codex", "model": "small-one"}})
        usual = ai_assistant.estimate(self.tid, "hi", PRINTER, True)
        parts = ai_assistant.estimate(self.tid, "hi", PRINTER, True, job="parts")
        self.assertEqual((usual["provider"], parts["provider"], parts["model"]),
                         ("claude-code", "codex", "small-one"))

    def test_the_route_takes_the_settings_and_the_job(self):
        import app_post
        with open(app_post.__file__, encoding="utf-8") as f:
            source = f.read()
        self.assertIn('body.get("hints")', source)
        self.assertIn('body.get("jobs")', source)
        self.assertIn('body.get("job")', source)


class TestThePageSource(unittest.TestCase):
    """The page's pieces as source: this runs where there is no browser."""

    @classmethod
    def setUpClass(cls):
        cls.page = read_frontend("assistant.js")
        cls.parts = read_frontend("parts.js")
        cls.css = read_frontend("assistant.css")

    def test_one_card_holds_the_jobs_and_the_hints(self):
        for needle in ('id="ai-settings"', 'data-job-ai', 'data-job-model', 'name="ai-hints-page"',
                       'data-ai-jump="ai-may"', 'data-ai-jump="ai-talk"',
                       'data-ai-jump="ai-watch-more"', "Same as chat"):
            self.assertIn(needle, self.page)

    def test_the_page_sends_the_choices_to_the_server(self):
        self.assertRegex(self.page, r"post\(\{\s*hints:\s*t\.value\s*\}\)")
        self.assertRegex(self.page, r"post\(\{\s*jobs\s*\}\)")

    def test_a_part_change_asks_with_the_parts_job(self):
        self.assertRegex(self.parts, r"Assistant\.ask\([^;]*'parts'\)")
        self.assertRegex(self.page, r"async function send\(text, context, picture, job\)")
        self.assertRegex(self.page, r"job:\s*job \|\| undefined")

    def test_few_keeps_only_the_shortcuts_that_explain_a_problem(self):
        marked = [
            row for row in self.page.split("const SPOTS = [")[1].split("];")[0].splitlines()
            if row.rstrip().endswith("true],")
        ]
        self.assertEqual(len(marked), 3)
        for label in ("Explain these checks", "What first?", "Explain the replies"):
            self.assertTrue(any(label in row for row in marked), label)
        self.assertIn("level === 'all' || (level === 'few' && !!SPOTS[i][3])", self.page)

    def test_none_and_few_take_away_the_glow_the_rule_writer_and_the_ideas(self):
        self.assertRegex(self.page,
                         r"function glow\(\) \{\s*if \(hintsLevel\(\) !== 'all'\) return;")
        self.assertIn("if (level === 'all') ruleMaker();", self.page)
        self.assertIn("if (hintsLevel() === 'none') return [];", self.page)

    def test_no_handler_is_written_into_the_markup(self):
        card = self.page.split("function settingsCard()")[1].split(
            "/* Which connected AI does the looking")[0]
        self.assertNotRegex(card, r"\son[a-z]+=")
        self.assertIn("esc(short(c.name))", card)

    def test_the_card_has_its_styles_and_a_narrow_layout(self):
        for needle in (".ai-settings", ".ai-job", ".ai-jobs",
                       "@media (max-width: 620px) { .ai-job"):
            self.assertIn(needle, self.css)


if __name__ == "__main__":
    unittest.main()
