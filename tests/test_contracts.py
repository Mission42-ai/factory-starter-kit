"""The contracts file is the single source: these tests keep it that way."""
import json
import os
import re
import unittest
from pathlib import Path

from helpers import KIT, factory, installer, link_target

CONTRACTS = KIT / ".agents/factory/contracts.md"
SINGLE_SOURCE = [
    "<!-- factory:review-verdict -->",
    "<!-- factory:intervention -->",
    "<!-- factory:claim -->",
    "Use the implement skill on issue",
    "Use the review skill on pull request",
    "Use the steward skill.",
    "Use the dream skill.",
]


def markdown_files():
    # CLAUDE.md and .claude/skills are links to files this list already holds.
    return [p for p in KIT.rglob("*.md")
            if not {".git", ".claude"} & set(p.relative_to(KIT).parts) and p.name != "CLAUDE.md"]


class ContractsTest(unittest.TestCase):
    def setUp(self):
        self.text = CONTRACTS.read_text(encoding="utf-8")

    def test_at_most_ten_finding_categories_each_with_an_example(self):
        rows = factory.read_table(self.text, "Finding categories")
        self.assertTrue(1 <= len(rows) <= 10)
        for row in rows:
            self.assertEqual(len(row), 2, row)
            self.assertRegex(row[0], r"^`[a-z-]+`$")
            self.assertGreater(len(row[1].split()), 3, row)
        names = [row[0] for row in rows]
        self.assertEqual(len(names), len(set(names)))

    def test_the_documented_verdict_example_is_machine_readable(self):
        example = re.search(r"```text\n(<!-- factory:review-verdict -->.*?)```", self.text, re.S).group(1)
        with self.assertRaises(factory.FactoryError):
            # The example shows both severities; a pass with a blocking finding is invalid.
            factory.parse_verdict(example, factory.finding_categories(KIT))
        parsed = factory.parse_verdict(
            example.replace("Verdict: pass", "Verdict: changes-required"), factory.finding_categories(KIT)
        )
        self.assertEqual(parsed["commit"], "0123456789abcdef0123456789abcdef01234567")
        self.assertEqual([f["severity"] for f in parsed["findings"]], ["blocking", "note"])

    def test_the_review_prompt_is_one_sentence_that_names_only_the_pull_request(self):
        rows = {row[0]: row[1] for row in factory.read_table(self.text, "Session prompts")}
        self.assertEqual(rows["Review"], "`Use the review skill on pull request <pull request URL>.`")
        self.assertEqual(rows["Review"].count("."), 1)
        self.assertEqual(re.findall(r"<[^>]+>", rows["Review"]), ["<pull request URL>"])

    def test_each_contract_is_written_down_in_exactly_one_markdown_file(self):
        for phrase in SINGLE_SOURCE:
            holders = [p.relative_to(KIT).as_posix() for p in markdown_files()
                       if phrase in p.read_text(encoding="utf-8")]
            self.assertEqual(holders, [".agents/factory/contracts.md"], phrase)

    def test_files_that_use_a_contract_link_to_the_contracts_file(self):
        for relative in ["AGENTS.md", "README.md", ".agents/factory/AGENTS.block.md",
                         ".github/ISSUE_TEMPLATE/factory-issue.md",
                         ".github/ISSUE_TEMPLATE/factory-program.md"]:
            self.assertIn(".agents/factory/contracts.md", (KIT / relative).read_text(encoding="utf-8"), relative)

    def test_every_label_is_defined_and_the_program_template_uses_one(self):
        labels = [row[0].strip("`") for row in factory.read_table(self.text, "Labels")]
        self.assertEqual(labels, ["program", "merge:auto", "merge:human", "needs-human"])
        template = (KIT / ".github/ISSUE_TEMPLATE/factory-program.md").read_text(encoding="utf-8")
        self.assertIn("labels: program\n", template)

    def test_the_session_cap_line_is_in_the_agents_block(self):
        block = (KIT / ".agents/factory/AGENTS.block.md").read_text(encoding="utf-8")
        self.assertRegex(block, r"(?m)^- Factory session cap: [1-9][0-9]*$")


class KitTest(unittest.TestCase):
    def test_every_manifest_entry_exists(self):
        self.assertTrue(installer.manifest_files(KIT))

    def test_the_kit_follows_its_own_agents_block(self):
        block = (KIT / ".agents/factory/AGENTS.block.md").read_text(encoding="utf-8")
        self.assertIn(block, (KIT / "AGENTS.md").read_text(encoding="utf-8"))

    def test_claude_code_reads_the_shared_files_through_two_links(self):
        self.assertEqual(link_target(KIT / "CLAUDE.md"), "AGENTS.md")
        self.assertEqual(link_target(KIT / ".claude/skills"), "../.agents/skills")
        self.assertFalse((KIT / ".claude").is_symlink())
        self.assertEqual(installer.manifest_links(KIT),
                         {Path("CLAUDE.md"): "AGENTS.md", Path(".claude/skills"): "../.agents/skills"})

    def test_every_budget_is_a_positive_whole_number(self):
        budgets = json.loads((KIT / ".agents/factory/budgets.json").read_text(encoding="utf-8"))
        for name, words in budgets.items():
            self.assertIsInstance(words, int, name)
            self.assertGreater(words, 0, name)

    def test_the_kit_passes_its_own_checks(self):
        self.assertEqual(factory.check_budgets(KIT)[1], [])

    def test_the_repository_holds_no_other_link_and_no_stub(self):
        links = []
        for directory, directories, names in os.walk(KIT):
            if ".git" in Path(directory).relative_to(KIT).parts:
                continue
            links.extend(Path(directory, name).relative_to(KIT).as_posix()
                         for name in directories + names if Path(directory, name).is_symlink())
        # A checkout without link support holds none; one with it holds exactly these two.
        self.assertIn(sorted(links), ([], [".claude/skills", "CLAUDE.md"]))
        self.assertEqual([p.name for p in (KIT / ".claude").iterdir()], ["skills"])

    def test_the_readme_states_the_limits_of_what_was_tested(self):
        readme = " ".join((KIT / "README.md").read_text(encoding="utf-8").split())
        self.assertIn("No project outside this repository has used the kit yet", readme)
        self.assertIn("## What the trials covered", readme)
        self.assertIn("### Not exercised", readme)
        self.assertTrue((KIT / "docs" / "full-run.md").is_file())


if __name__ == "__main__":
    unittest.main()
