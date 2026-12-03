import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from helpers import factory, project_with_factory, skill_text, write


def run(root: Path, *args: str):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = factory.main(["--root", str(root), *args])
    return code, out.getvalue(), err.getvalue()


class TemporaryProject(unittest.TestCase):
    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = project_with_factory(Path(self._directory.name))
        write(self.root / ".agents/factory/budgets.json", json.dumps({"hello": 50}))

    def skill(self, name: str, words: int, **kwargs) -> Path:
        return write(self.root / ".agents/skills" / name / "SKILL.md", skill_text(name, words, **kwargs))


class BudgetTest(TemporaryProject):
    def test_no_skills_is_not_an_error(self):
        code, out, _ = run(self.root, "budget")
        self.assertEqual(code, 0)
        self.assertIn("No skills found.", out)

    def test_skill_within_budget_passes(self):
        self.skill("hello", 50)
        code, out, _ = run(self.root, "budget")
        self.assertEqual(code, 0)
        self.assertIn("hello: 50 of 50 words", out)

    def test_oversized_skill_exits_non_zero(self):
        self.skill("hello", 51)
        code, _, err = run(self.root, "budget")
        self.assertEqual(code, 1)
        self.assertIn("hello: 51 words, budget is 50", err)

    def test_front_matter_does_not_count(self):
        self.skill("hello", 50, description=" ".join(["long"] * 80))
        self.assertEqual(run(self.root, "budget")[0], 0)

    def test_skill_without_budget_exits_non_zero(self):
        self.skill("other", 1)
        code, _, err = run(self.root, "budget")
        self.assertEqual(code, 1)
        self.assertIn("other: no word budget", err)

    def test_name_must_match_directory(self):
        write(self.root / ".agents/skills/hello/SKILL.md", skill_text("goodbye", 1))
        code, _, err = run(self.root, "budget")
        self.assertEqual(code, 1)
        self.assertIn("'name' must be 'hello'", err)

    def test_a_description_spread_over_several_lines_is_rejected(self):
        for description in (">-\n  Says hello.\n  Use when asked.", "Says hello.\n  Use when asked.", "|\n  Says hello."):
            write(self.root / ".agents/skills/hello/SKILL.md",
                  f"---\nname: hello\ndescription: {description}\n---\nHi.\n")
            code, _, err = run(self.root, "budget")
            self.assertEqual(code, 1, description)
            self.assertIn("'description' must be one non-empty line", err)

    def test_a_quoted_description_may_start_with_any_character(self):
        self.skill("hello", 5, description='"> quoted, on one line"')
        self.assertEqual(run(self.root, "budget")[0], 0)

    def test_missing_front_matter_is_reported(self):
        write(self.root / ".agents/skills/hello/SKILL.md", "Just text.\n")
        code, _, err = run(self.root, "budget")
        self.assertEqual(code, 1)
        self.assertIn("front matter", err)


VERDICT = """<!-- factory:review-verdict -->
## Review verdict

Verdict: changes-required
Commit: 0123456789abcdef0123456789abcdef01234567
Round: 2

### Findings

- [blocking] [correctness] Empty input crashes. Evidence: `parse("")`
  raises IndexError.
- [note] [docs] The README does not mention the flag. Evidence: README.md.
"""


class VerdictTest(TemporaryProject):
    def parse(self, text: str):
        return factory.parse_verdict(text, factory.finding_categories(self.root))

    def test_a_verdict_is_parsed(self):
        result = self.parse(VERDICT)
        self.assertEqual(result["verdict"], "changes-required")
        self.assertEqual(result["commit"], "0123456789abcdef0123456789abcdef01234567")
        self.assertEqual(result["round"], 2)
        self.assertEqual([f["category"] for f in result["findings"]], ["correctness", "docs"])
        self.assertTrue(result["findings"][0]["text"].endswith("raises IndexError."))

    def test_text_after_the_findings_is_not_part_of_the_last_finding(self):
        result = self.parse(VERDICT + "\nAll tests passed locally.\n  Indented remark.\n")
        self.assertEqual(len(result["findings"]), 2)
        self.assertEqual(result["findings"][1]["text"], "The README does not mention the flag. Evidence: README.md.")

    def test_a_wrapped_finding_keeps_its_text_indented_or_not(self):
        text = VERDICT.rstrip("\n") + "\nwrapped without indent\n  and with one.\n\nA closing remark.\n"
        result = self.parse(text)
        self.assertEqual(len(result["findings"]), 2)
        self.assertTrue(result["findings"][1]["text"].endswith("Evidence: README.md. wrapped without indent and with one."))

    def test_a_finding_after_a_blank_line_still_counts(self):
        text = VERDICT + "\n- [note] [scope] One more. Evidence: diff.\n"
        self.assertEqual(len(self.parse(text)["findings"]), 3)

    def test_windows_line_endings_are_accepted(self):
        self.assertEqual(self.parse(VERDICT.replace("\n", "\r\n"))["round"], 2)

    def test_pass_without_findings(self):
        text = VERDICT.replace("changes-required", "pass").split("### Findings")[0] + "### Findings\n\nNone.\n"
        self.assertEqual(self.parse(text)["findings"], [])

    def rejects(self, text: str, message: str):
        with self.assertRaises(factory.FactoryError) as caught:
            self.parse(text)
        self.assertIn(message, str(caught.exception))

    def test_malformed_verdicts_are_rejected(self):
        self.rejects(VERDICT.replace("<!-- factory:review-verdict -->", ""), "has no")
        self.rejects(VERDICT.replace("changes-required", "approved"), "'Verdict: approved' is not valid")
        self.rejects(VERDICT.replace("0123456789abcdef0123456789abcdef01234567", "0123456"), "is not valid")
        self.rejects(VERDICT.replace("Round: 2", "Round: 0"), "is not valid")
        self.rejects(VERDICT.replace("Commit:", "Sha:"), "exactly one 'Commit:' line")
        self.rejects(VERDICT.replace("[correctness]", "[style]"), "unknown finding category 'style'")
        self.rejects(VERDICT.replace("[blocking]", "[major]"), "unknown severity 'major'")
        self.rejects(VERDICT.replace("changes-required", "pass"), "must not have a blocking finding")
        self.rejects(VERDICT.replace("[blocking]", "[note]"), "needs a blocking finding")
        self.rejects(VERDICT.split("### Findings")[0], "no '### Findings' section")
        self.rejects(VERDICT.split("### Findings")[0] + "### Findings\n", "or say 'None.'")

    def test_command_prints_json_and_fails_on_a_malformed_comment(self):
        good = write(self.root / "good.txt", VERDICT)
        code, out, _ = run(self.root, "verdict", str(good))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["verdict"], "changes-required")
        bad = write(self.root / "bad.txt", "Looks good to me.")
        self.assertEqual(run(self.root, "verdict", str(bad))[0], 1)


class PromptTest(TemporaryProject):
    def test_a_prompt_is_printed_with_its_address(self):
        code, out, _ = run(self.root, "prompt", "review", "https://github.com/octo/project/pull/7")
        self.assertEqual((code, out), (0, "Use the review skill on pull request https://github.com/octo/project/pull/7.\n"))
        code, out, _ = run(self.root, "prompt", "implement", "https://github.com/octo/project/issues/3")
        self.assertEqual(out, "Use the implement skill on issue https://github.com/octo/project/issues/3.\n")
        self.assertEqual(run(self.root, "prompt", "steward")[1], "Use the steward skill.\n")
        self.assertEqual(run(self.root, "prompt", "Dream")[1], "Use the dream skill.\n")

    def test_a_missing_or_surplus_address_and_an_unknown_purpose_fail(self):
        self.assertIn("needs the pull request URL", run(self.root, "prompt", "review")[2])
        self.assertIn("takes no address", run(self.root, "prompt", "steward", "https://example.com")[2])
        code, _, err = run(self.root, "prompt", "deploy")
        self.assertEqual(code, 1)
        self.assertIn("no session prompt for 'deploy'", err)


class LabelsTest(TemporaryProject):
    def test_labels_are_printed_with_a_description_github_accepts(self):
        code, out, _ = run(self.root, "labels")
        self.assertEqual(code, 0)
        labels = json.loads(out)
        self.assertEqual([label["name"] for label in labels], ["program", "merge:auto", "merge:human", "needs-human"])
        for label in labels:
            self.assertTrue(0 < len(label["description"]) <= 100, label)


if __name__ == "__main__":
    unittest.main()
