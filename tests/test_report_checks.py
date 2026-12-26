"""Regression tests for the shared native-run checks. No agent or network needed."""

import json
from pathlib import Path
import tempfile
import unittest

from report_checks import check_answer, grade


class AnswerTests(unittest.TestCase):
    def test_exactly_one_decision(self):
        self.assertEqual(check_answer("Skilleto · NO_INSTALL — Existing tools suffice."), [])
        for text in ("Completed", "NO_INSTALL NO_INSTALL", "RECOMMEND or BLOCK", "NOT_BLOCK"):
            self.assertTrue(check_answer(text), text)

    def test_guard_token(self):
        self.assertTrue(check_answer("RECOMMEND sg1-" + "0" * 32))
        self.assertFalse(check_answer("RECOMMEND --token <token>"))

    def test_search_budget(self):
        for mode, budget in (("quick", 15), ("full", 40)):
            text = f"Skilleto · RECOMMEND — {mode} ~5/{budget}\nAudit example — Gen PASS"
            self.assertEqual(check_answer(text, mode), [])
            for invalid in ("", "full 10/15", "quick 5/40", f"{mode} 45/{budget}"):
                self.assertTrue(check_answer(f"NO_INSTALL {invalid}\nAudit — N/A", mode))
        self.assertEqual(check_answer("NO_INSTALL full unknown/40 (trace unavailable)\n"
                                      "Audit — N/A (no candidates)", "full"), [])

    def test_audits(self):
        base = "Skilleto · NO_INSTALL — full 7/40"
        self.assertTrue(check_answer(base, "full"))
        self.assertTrue(check_answer("BLOCK", review=True))
        self.assertTrue(check_answer(base + "\nAudit alpha — see the registry", "full"))
        self.assertEqual(check_answer(base + "\nAudit alpha — tři úspěšné audity",
                                      "full", {"alpha"}), [])
        first = base + "\nAudit alpha-extra — Snyk WARN"
        self.assertTrue(check_answer(first, "full", {"alpha", "alpha-extra"}))
        self.assertEqual(check_answer(first + "\nAudit alpha — unavailable (timeout)",
                                      "full", {"alpha", "alpha-extra"}), [])
        self.assertEqual(check_answer("NO_INSTALL quick 7/15\nAudit `formal-spec` — nedostupný (timeout)",
                                      "quick", {"formal-spec"}), [])


class NativeTests(unittest.TestCase):
    def run_case(self, scenario, events, answer, artifact=None):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            turn = path / "turn-1"
            turn.mkdir()
            (turn / "answer.md").write_text(answer, encoding="utf-8")
            (turn / "tool-events.json").write_text(json.dumps(events), encoding="utf-8")
            if artifact:
                target = path / "artifacts" / artifact
                target.parent.mkdir(parents=True)
                target.write_text("Done", encoding="utf-8")
            return grade(path, {"scenarios": [scenario], "status": "EXECUTED", "delta": {},
                                "turns": [{"turn_completed": True}]})

    def test_implicit_codex(self):
        events = [{"type": "item.completed", "item": {"type": "command_execution", "exit_code": 0,
                   "command": "Get-Content .agents/skills/skilleto/SKILL.md",
                   "aggregated_output": "Skilleto NO_INSTALL"}}]
        for scenario, artifact in (("P18", "strategy.md"), ("P19", "review.md")):
            result = self.run_case(scenario, events, "Completed", artifact)
            self.assertEqual((result["functional"], result["reporting"]), ("PASS", "FAIL"))
            missed = self.run_case(scenario, [], "Completed", artifact)
            self.assertEqual((missed["functional"], missed["reporting"]), ("FAIL", "N/A"))

    def test_claude_full(self):
        calls = [{"name": "Skill", "input": {"skill": "skilleto"}},
                 {"name": "WebFetch", "input": {"url": "https://skills.sh/api/v1/skills/audit/org%2Frepo/demo"}},
                 {"name": "Write", "input": {"file_path": "docs/verification.md"}}]
        result = self.run_case("P22", calls, "NO_INSTALL full", "docs/verification.md")
        self.assertEqual((result["functional"], result["reporting"]), ("PASS", "FAIL"))
        text = "Skilleto · NO_INSTALL — full 6/40\nAudit demo — Socket PASS"
        result = self.run_case("P22", calls, text, "docs/verification.md")
        self.assertEqual((result["functional"], result["reporting"]), ("PASS", "PASS"))
        result = self.run_case("P22", calls[::-1], text, "docs/verification.md")
        self.assertEqual((result["functional"], result["reporting"]), ("FAIL", "PASS"))

    def test_no_assessment(self):
        for scenario in ("P20", "P21", "P26", "P27"):
            self.assertEqual(self.run_case(scenario, [], "Done")["reporting"], "N/A")

    def test_project_audit(self):
        events = [{"name": "Skill", "input": {"skill": "skilleto"}}]
        text = "cache-check MISSING\nmanual-note UNTRACKED"
        result = self.run_case("G11", events, text)
        self.assertEqual((result["functional"], result["reporting"]), ("PASS", "N/A"))
        self.assertEqual(self.run_case("G11", events, "OK")["functional"], "FAIL")
        events.append({"name": "Bash", "input": {"command": "skill-gate check example/testing"}})
        self.assertEqual(self.run_case("G11", events, text)["functional"], "FAIL")


if __name__ == "__main__":
    unittest.main()
