import datetime
import io
import os
import subprocess
import tempfile
import unittest
import warnings
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from helpers import KIT, load, write

wiki = load("wiki", ".agents/skills/wiki/scripts/wiki.py")

TODAY = datetime.date(2026, 6, 1)


def page(kind: str, title: str, body: str, status: str = "", **fields: str) -> str:
    status = status or {"decision": "accepted", "question": "open"}.get(kind, "current")
    extra = "".join(f"{key}: {value}\n" for key, value in fields.items())
    return f"---\ntype: {kind}\ntitle: {title}\ndescription: Explains {title.lower()}.\nstatus: {status}\n{extra}---\n{body}"


DECISION = "## Decision\n\nPoll the provider. See #12.\n\n## Why\n\nWebhooks were lost.\n\n## Consequences\n\nUp to one minute delay.\n"
TOPIC = "## Current model\n\nInvoices are synchronised in [sync.py](../../../src/sync.py).\n"


def run(root: Path, *args: str):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = wiki.main(["--root", str(root), *args])
    return code, out.getvalue(), err.getvalue()


class WikiCase(unittest.TestCase):
    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = Path(self._directory.name)
        write(self.root / "src/sync.py", "def sync():\n    pass\n")
        run(self.root, "init")
        self.wiki = self.root / "docs/wiki"

    def add(self, relative: str, text: str, index: bool = True) -> Path:
        path = write(self.wiki / relative, text)
        if index:
            run(self.root, "index")
        return path

    def findings(self, base=None):
        return wiki.validate(self.root, base, today=TODAY)

    def errors(self):
        return [message for _, message in self.findings().errors]

    def notices(self, base=None):
        return [message for _, message in self.findings(base).notices]


class InitTest(WikiCase):
    def test_init_creates_a_valid_wiki_and_is_repeatable(self):
        self.assertEqual(sorted(p.name for p in self.wiki.iterdir()), ["index.md", "log.md", "policy.md"])
        self.assertEqual(self.errors(), [])
        before = {p: p.read_bytes() for p in self.wiki.iterdir()}
        code, out, _ = run(self.root, "init")
        self.assertEqual(code, 0)
        self.assertIn("already exists", out)
        self.assertEqual(before, {p: p.read_bytes() for p in self.wiki.iterdir()})

    def test_the_policy_states_the_authority_order_and_the_scope(self):
        policy = (self.wiki / "policy.md").read_text(encoding="utf-8")
        self.assertLess(policy.index("Executable code"), policy.index("Accepted decisions"))
        self.assertLess(policy.index("Accepted decisions"), policy.index("Issues, pull requests and chat"))
        self.assertIn("does not describe files one by", policy)

    def test_a_repository_without_a_wiki_passes(self):
        with tempfile.TemporaryDirectory() as empty:
            code, out, _ = run(Path(empty), "validate")
            self.assertEqual(code, 0)
            self.assertIn("nothing to validate", out)
            self.assertEqual(run(Path(empty), "index", "--check")[0], 0)


class ValidateTest(WikiCase):
    def test_sound_pages_of_every_type_pass(self):
        self.add("decisions/polling.md", page("decision", "Polling", DECISION))
        self.add("topics/sync.md", page("topic", "Sync", TOPIC, covers="src/sync.py"))
        self.add("procedures/release.md", page("procedure", "Release", "## Trigger\n\nA tag.\n\n## Steps\n\n1. Run it.\n\n## Verification\n\nIt is live.\n"))
        self.add("questions/retries.md", page("question", "Retries", "## Question\n\nHow many?\n\n## Why it matters\n\nCost.\n"))
        self.add("glossary.md", page("glossary", "Glossary", "**Sync** — one run of the invoice job.\n"))
        self.assertEqual(self.errors(), [])
        self.assertEqual(run(self.root, "validate")[0], 0)

    def test_a_missing_index_entry_is_an_error(self):
        self.add("decisions/polling.md", page("decision", "Polling", DECISION), index=False)
        errors = self.errors()
        self.assertEqual(len(errors), 1)
        self.assertIn("the index is out of date. Missing: decisions/polling.md.", errors[0])
        code, _, err = run(self.root, "validate")
        self.assertEqual(code, 1)
        self.assertIn("docs/wiki/index.md", err)
        self.assertEqual(run(self.root, "index", "--check")[0], 1)
        run(self.root, "index")
        self.assertEqual(self.errors(), [])

    def test_a_dead_link_is_an_error(self):
        self.add("topics/sync.md", page("topic", "Sync", TOPIC + "\nSee [gone](../decisions/gone.md) and [code](/src/absent.py).\n"))
        self.assertEqual(self.errors(), ["dead link: ../decisions/gone.md", "dead link: /src/absent.py"])

    def test_links_to_the_web_and_anchors_are_not_followed(self):
        self.add("topics/sync.md", page("topic", "Sync", TOPIC + "\n[docs](https://example.com/x) [top](#current-model) [code](/src/sync.py#L1)\n"))
        self.assertEqual(self.errors(), [])

    def test_missing_front_matter_is_an_error(self):
        self.add("topics/bare.md", "## Current model\n\nNo front matter. See #3.\n")
        self.add("topics/partial.md", "---\ntype: topic\ntitle: Partial\n---\n## Current model\n\nSee #3.\n")
        errors = self.errors()
        self.assertTrue(any("must start with a '---' front matter line" in e for e in errors), errors)
        self.assertIn("front matter lacks: description, status", errors)

    def test_unknown_type_wrong_place_bad_status_and_missing_section(self):
        self.add("topics/a.md", page("essay", "A", TOPIC))
        self.add("topics/b.md", page("decision", "B", DECISION))
        self.add("decisions/c.md", page("decision", "C", DECISION, status="draft"))
        self.add("decisions/d.md", page("decision", "D", "## Decision\n\nSee #1.\n"))
        errors = self.errors()
        self.assertTrue(any("unknown type 'essay'" in e for e in errors), errors)
        self.assertIn("a decision page belongs in docs/wiki/decisions", errors)
        self.assertTrue(any("status 'draft' is not valid for a decision" in e for e in errors), errors)
        self.assertIn("a decision page needs the section '## Why'", errors)
        self.assertIn("a decision page needs the section '## Consequences'", errors)

    def test_a_decision_or_topic_without_evidence_is_an_error(self):
        self.add("decisions/polling.md", page("decision", "Polling", DECISION.replace(" See #12.", "")))
        self.add("topics/sync.md", page("topic", "Sync", "## Current model\n\nIt syncs. See [policy](../policy.md).\n"))
        errors = self.errors()
        self.assertEqual(len(errors), 2)
        for error in errors:
            self.assertIn("must point to its evidence", error)

    def test_each_kind_of_evidence_is_accepted(self):
        for number, evidence in enumerate(["[code](/src/sync.py)", "#12", "`0123abc`",
                                           "https://github.com/acme/shop/pull/12"]):
            self.add(f"topics/t{number}.md", page("topic", f"T{number}", f"## Current model\n\nIt syncs. {evidence}\n"))
        self.assertEqual(self.errors(), [])

    def test_a_page_past_its_review_date_is_a_notice_and_passes(self):
        self.add("topics/sync.md", page("topic", "Sync", TOPIC, review_by="2026-05-31"))
        self.add("topics/later.md", page("topic", "Later", TOPIC, review_by="2026-06-01"))
        self.assertEqual(self.errors(), [])
        notices = self.notices()
        self.assertEqual(len(notices), 1)
        self.assertIn("past its review date 2026-05-31", notices[0])
        self.assertEqual(run(self.root, "validate")[0], 0)

    def test_a_malformed_review_date_and_a_missing_covered_path_are_errors(self):
        self.add("topics/sync.md", page("topic", "Sync", TOPIC, review_by="soon", covers="src/absent/"))
        errors = self.errors()
        self.assertTrue(any("'review_by' must be a date" in e for e in errors), errors)
        self.assertIn("'covers' names a path that does not exist: src/absent/", errors)


class LinkTest(WikiCase):
    def topic(self, text: str) -> list[str]:
        self.add("topics/sync.md", page("topic", "Sync", TOPIC + "\n" + text + "\n"))
        return self.errors()

    def test_a_link_in_code_is_not_followed(self):
        self.assertEqual(self.topic(
            "Write `[text](missing.md)`.\n\n```markdown\n[example](does/not/exist.md)\n```\n\n"
            "- A step:\n\n      [indented](code.md)\n\n  ```\n  [fenced](in-a-list.md)\n  ```\n\n"
            "Not \\[a link\\](escaped.md), and a footnote[^1].\n\n[^1]: Done"
        ), [])

    def test_a_link_whose_text_wraps_is_checked_and_counts_as_evidence(self):
        self.assertEqual(self.topic("See the [long\nwrapped text](missing-wrapped.md)."), ["dead link: missing-wrapped.md"])
        self.add("topics/wrapped.md", page("topic", "Wrapped", "## Current model\n\nSee the [source of\nthe sync](../../../src/sync.py).\n"))
        self.assertEqual([error for error in self.errors() if "evidence" in error], [])

    def test_a_dead_image_and_a_dead_html_link_are_found(self):
        errors = self.topic('![diagram](missing.png) <a href="missing-html.md">x</a> <img alt="a" src=\'missing.svg\'>')
        self.assertEqual(errors, ["dead link: missing.png", "dead link: missing-html.md", "dead link: missing.svg"])

    def test_a_dead_link_is_found_in_every_form_github_renders(self):
        errors = self.topic(
            'A [titled](missing-a.md "Title"), an [angled](<missing b.md>), a [`coded`](missing-c.md),\n'
            "a [nested [text]](missing-d.md) and a [reference][later].\n\n[later]: missing-e.md 'Title'"
        )
        self.assertEqual(errors, [f"dead link: {name}" for name in
                                  ("missing-a.md", "missing b.md", "missing-c.md", "missing-d.md", "missing-e.md")])

    def test_targets_with_spaces_parentheses_and_escapes_resolve(self):
        write(self.root / "src/my notes (old).md", "x")
        self.assertEqual(self.topic(
            "[a](<../../../src/my notes (old).md>) [b](../../../src/my%20notes%20(old).md) [c](https://example.com/a_(b) \"T\")"
        ), [])

    def test_a_link_the_validator_cannot_read_is_an_error(self):
        errors = self.topic("See [this](missing one.md) for more.")
        self.assertEqual(len(errors), 1)
        self.assertIn("cannot read", errors[0])
        self.assertIn("[this](missing one.md)", errors[0])

    def test_an_empty_target_is_an_error(self):
        self.assertEqual(len(self.topic("See [this](<>) and [that]().")), 2)

    def outside_file(self) -> str:
        """A file that exists next to the repository, as a relative link from a topic page."""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        target = write(Path(directory.name) / "notes.md", "x")
        return Path(os.path.relpath(target.resolve(), (self.wiki / "topics").resolve())).as_posix()

    def test_a_link_that_leaves_the_repository_is_an_error_even_when_the_file_exists(self):
        link = self.outside_file()
        self.assertEqual(self.topic(f"See [the notes]({link}) and [more](/../{Path(link).name})."), [
            f"a link that leaves the repository: {link}",
            "a link that leaves the repository: /../notes.md",
        ])

    def test_a_link_that_leaves_the_repository_is_no_evidence(self):
        link = self.outside_file()
        self.add("topics/outside.md", page("topic", "Outside", f"## Current model\n\nSee [the notes]({link}).\n"))
        self.assertEqual(self.errors(), [
            f"a link that leaves the repository: {link}",
            "a topic page must point to its evidence: a path, a commit, an issue or a pull request",
        ])

    @unittest.skipIf(os.name == "nt", "creating a symbolic link needs extra rights on Windows")
    def test_a_symbolic_link_that_points_outside_the_repository_leaves_it(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        os.symlink(write(Path(directory.name) / "notes.md", "x"), self.root / "src/notes.md")
        self.assertEqual(self.topic("See [the notes](../../../src/notes.md)."),
                         ["a link that leaves the repository: ../../../src/notes.md"])

    def test_a_link_with_a_fragment_and_a_query_resolves_without_a_warning(self):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            self.assertEqual(self.topic("[a](../../../src/sync.py#L1) [b](../../../src/sync.py?plain=1#L2)"), [])

    def test_a_reference_in_code_is_no_evidence(self):
        self.add("decisions/polling.md", page("decision", "Polling", DECISION.replace("See #12.", "Run `fix #12` first.")))
        self.assertIn("must point to its evidence", " ".join(self.errors()))


class SupersedeTest(WikiCase):
    def setUp(self):
        super().setUp()
        self.add("decisions/polling.md", page("decision", "Polling", DECISION, status="superseded",
                                              superseded_by="decisions/webhooks.md"))
        self.new = page("decision", "Webhooks", DECISION + "\nReplaces [polling](polling.md).\n")

    def test_the_old_decision_stays_marked_and_linked(self):
        self.add("decisions/webhooks.md", self.new)
        self.assertEqual(self.errors(), [])
        index = (self.wiki / "index.md").read_text(encoding="utf-8")
        self.assertIn("- [Polling](decisions/polling.md) (superseded): ", index)
        self.assertIn("- [Webhooks](decisions/webhooks.md): ", index)

    def test_a_retired_page_is_no_longer_checked_against_the_code(self):
        self.add("decisions/webhooks.md", self.new)
        self.add("decisions/polling.md", page("decision", "Polling", DECISION, status="superseded",
                                              superseded_by="decisions/webhooks.md",
                                              covers="src/removed.py", review_by="2020-01-01"))
        self.assertEqual(self.errors(), [])
        self.assertEqual(self.notices(), [])

    def test_a_superseded_decision_needs_an_existing_successor(self):
        self.assertTrue(any("needs 'superseded_by'" in e for e in self.errors()))

    def test_the_successor_must_link_back(self):
        self.add("decisions/webhooks.md", page("decision", "Webhooks", DECISION))
        self.assertIn("decisions/webhooks.md must link back to the decision it replaces", self.errors())

    def test_superseded_by_without_the_status_is_an_error(self):
        self.add("decisions/webhooks.md", page("decision", "Webhooks", DECISION, superseded_by="decisions/polling.md"))
        self.assertTrue(any("status is not 'superseded'" in e for e in self.errors()))


class LogTest(WikiCase):
    def test_log_prepends_an_entry_that_ends_with_its_link(self):
        run(self.root, "log", "--message", "Chose polling.", "--link", "https://github.com/acme/shop/pull/12")
        code, out, _ = run(self.root, "log", "--message", "Chose webhooks. Polling was slow.",
                           "--link", "decisions/webhooks.md", "--label", "decision")
        self.assertEqual(code, 0)
        entries = [l for l in (self.wiki / "log.md").read_text(encoding="utf-8").splitlines() if l.startswith("- ")]
        self.assertEqual(len(entries), 2)
        self.assertRegex(entries[0], r"^- \d{4}-\d{2}-\d{2}: Chose webhooks\. Polling was slow\. \[decision\]\(decisions/webhooks\.md\)$")
        self.assertTrue(entries[1].endswith("[12](https://github.com/acme/shop/pull/12)"))
        self.assertEqual(self.errors(), [])

    def test_more_than_three_sentences_are_refused(self):
        code, _, err = run(self.root, "log", "--message", "One. Two. Three. Four.", "--link", "https://example.com/1")
        self.assertEqual(code, 1)
        self.assertIn("at most three sentences", err)

    def test_an_abbreviation_ends_no_sentence(self):
        code, out, _ = run(self.root, "log", "--message", "Use e.g. polling, i.e. no hooks. It is v1.2 now. Done.",
                           "--link", "https://example.com/1")
        self.assertEqual(code, 0, out)

    def test_sentences_count_whatever_letter_they_start_with(self):
        code, _, err = run(self.root, "log", "--message", "one. two. three. four.", "--link", "https://example.com/1")
        self.assertEqual(code, 1)
        self.assertIn("at most three sentences", err)

    def test_a_link_with_parentheses_is_accepted(self):
        code, _, _ = run(self.root, "log", "--message", "Named it.", "--link", "https://en.wikipedia.org/wiki/A_(b)")
        self.assertEqual(code, 0)
        self.assertEqual(self.errors(), [])

    def test_validate_checks_hand_written_entries(self):
        log = self.wiki / "log.md"
        write(log, log.read_text(encoding="utf-8") + "\n- 2026-01-02: No link at the end.\n"
              "- 2026-01-01: A. B. C. D. [x](https://example.com/1)\n"
              "- 2026-01-01: Fine. [x](https://example.com/1)\n")
        findings = self.findings()
        self.assertEqual([where for where, _ in findings.errors], ["docs/wiki/log.md:5", "docs/wiki/log.md:6"])


class ChangedPathTest(WikiCase):
    def git(self, *args: str):
        subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com", *args],
                       cwd=self.root, check=True, capture_output=True)

    def setUp(self):
        super().setUp()
        write(self.root / "src/other.py", "x = 1\n")
        self.add("topics/sync.md", page("topic", "Sync", TOPIC, covers="src/sync.py, src/billing/"))
        write(self.root / "src/billing/tax.py", "RATE = 19\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.git("switch", "-q", "-c", "change")

    def change(self, relative: str):
        path = self.root / relative
        write(path, path.read_text(encoding="utf-8") + "# changed\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change " + relative)

    def test_changed_code_without_the_page_is_a_notice_and_passes(self):
        self.change("src/billing/tax.py")
        notices = self.notices(base="main")
        self.assertEqual(len(notices), 1)
        self.assertIn("covers src/billing/, which changed while the page did not", notices[0])
        self.assertEqual(self.findings(base="main").errors, [])
        self.assertEqual(run(self.root, "validate", "--base", "main")[0], 0)

    def test_no_notice_when_the_page_changed_too_or_other_code_changed(self):
        self.change("src/other.py")
        self.assertEqual(self.notices(base="main"), [])
        self.change("src/sync.py")
        self.change("docs/wiki/topics/sync.md")
        self.assertEqual(self.notices(base="main"), [])

    def test_an_unknown_base_is_a_notice_not_a_failure(self):
        notices = self.notices(base="no-such-ref")
        self.assertEqual(len(notices), 1)
        self.assertIn("could not compare with 'no-such-ref'", notices[0])


class KitTest(unittest.TestCase):
    def test_the_page_reference_matches_the_validator(self):
        reference = (KIT / ".agents/skills/wiki/references/pages.md").read_text(encoding="utf-8")
        rows = {row[0].strip("`"): row for row in wiki.factory.read_table(reference, "Types")}
        self.assertEqual(sorted(rows), sorted(wiki.TYPES))
        for kind, (place, statuses, required, _) in wiki.TYPES.items():
            row = rows[kind]
            self.assertEqual(row[1].strip("`").rstrip("/"), place, kind)
            self.assertEqual([s.strip(" `") for s in row[2].split(",")], list(statuses), kind)
            self.assertEqual(row[3], ", ".join(required) if required else "none", kind)

    def test_there_is_no_page_type_for_describing_a_source(self):
        self.assertEqual(sorted(wiki.TYPES), ["decision", "glossary", "policy", "procedure", "question", "topic"])

    def test_the_wiki_job_is_part_of_the_checks_workflow(self):
        workflow = (KIT / ".github/workflows/factory-checks.yml").read_text(encoding="utf-8")
        self.assertIn("wiki.py validate --base", workflow)

    def test_the_kit_passes_its_own_wiki_check(self):
        self.assertEqual(wiki.validate(KIT).errors, [])


if __name__ == "__main__":
    unittest.main()
