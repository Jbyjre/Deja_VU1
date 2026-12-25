"""tools/ask-for-a-mac.py: a Mac check that failed fails the run that asked, and a
Mac that GitHub never had free doesn't."""

import contextlib
import importlib.util
import io
import os
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("ask_for_a_mac", ROOT / "tools/ask-for-a-mac.py")
asking = importlib.util.module_from_spec(spec)
spec.loader.exec_module(asking)

NAME = "Install on macos-26 (for run 7.1)"


def job(status, conclusion=None, steps=0):
    return {
        "jobs": [{"name": "Look for a green run", "status": "completed", "conclusion": "skipped",
                  "steps": []},
                 {"name": "On macos-26", "status": status, "conclusion": conclusion,
                  "steps": [{}] * steps}]
    }


class TestAskForAMac(unittest.TestCase):
    def test_what_a_job_means(self):
        late = asking.NO_MAC_AFTER
        for jobs, waited, expected in (
            ({"jobs": []}, 20, "wait"),
            (job("queued"), 20, "wait"),
            (job("queued"), late, "no mac"),
            (job("in_progress", steps=2), late * 2, "wait"),
            (job("completed", "success", 4), 200, "passed"),
            (job("completed", "failure", 4), 200, "failed"),
            (job("completed", "cancelled", 0), 900, "no mac"),
        ):
            with self.subTest(expected=expected, waited=waited):
                self.assertEqual(asking.verdict(jobs, waited), expected)

    def ask(self, answers):
        """main() against a GitHub that gives these answers for the jobs, one a look."""
        asked = []
        clock = [0.0]

        def gh(*args):
            asked.append(args)
            if args[-1].endswith("/jobs"):
                answer = answers.pop(0) if len(answers) > 1 else answers[0]
                if isinstance(answer, Exception):
                    raise answer
                return answer
            if "event=workflow_dispatch" in args[-1]:
                return {"workflow_runs": [{"id": 1, "display_title": "Another", "html_url": ""},
                                          {"id": 9, "display_title": NAME, "html_url": "run 9"}]}
            return {"status": "completed"}

        said = io.StringIO()
        env = {"GITHUB_REPOSITORY": "o/r", "GITHUB_RUN_ID": "7", "GITHUB_RUN_ATTEMPT": "1",
               "GITHUB_REF_NAME": "main", "GITHUB_SHA": "abc"}
        with mock.patch.object(asking, "gh", gh), \
                mock.patch.object(asking.time, "time", lambda: clock[0]), \
                mock.patch.object(asking.time, "sleep",
                                  lambda s: clock.__setitem__(0, clock[0] + s)), \
                mock.patch.object(asking.sys, "argv", ["ask", "macos-26"]), \
                mock.patch.dict(os.environ, env), contextlib.redirect_stdout(said):
            code = asking.main()
        return code, said.getvalue(), asked

    def test_the_answer_of_the_mac_is_passed_on(self):
        code, said, asked = self.ask([job("queued"), OSError("502"), job("in_progress", steps=1),
                                      job("completed", "success", 4)])
        self.assertEqual(code, 0, said)
        self.assertIn(f"inputs[name]={NAME}", asked[0])
        self.assertIn("inputs[commit]=abc", asked[0])
        code, said, _ = self.ask([job("completed", "failure", 4)])
        self.assertEqual(code, 1)
        self.assertIn("::error::It went wrong on macos-26: run 9", said)

    def test_no_free_mac_is_a_warning_and_its_run_is_taken_away(self):
        code, said, asked = self.ask([job("queued")])
        self.assertEqual(code, 0, said)
        self.assertIn("::warning::GitHub had no macos-26 free", said)
        self.assertEqual(asked[-1], ("-X", "DELETE", "repos/o/r/actions/runs/9"))


if __name__ == "__main__":
    unittest.main()
