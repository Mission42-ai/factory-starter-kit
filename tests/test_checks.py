import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from helpers import KIT, load

checks = load("checks", ".agents/factory/scripts/checks.py")

REPO = "octo/project"
HEAD = "a" * 40
OLD = "b" * 40
CATEGORIES = ["acceptance-gap", "correctness", "process"]
PROMPT = "Use the review skill on pull request https://github.com/octo/project/pull/7."


def verdict(commit: str = HEAD, outcome: str = "pass", review_round: int = 1) -> str:
    findings = "None." if outcome == "pass" else "- [blocking] [correctness] Wrong sum. Evidence: test."
    return (
        "<!-- factory:review-verdict -->\n## Review verdict\n\n"
        f"Verdict: {outcome}\nCommit: {commit}\nRound: {review_round}\n\n### Findings\n\n{findings}\n"
    )


def comment(body: str, login: str = "owner", kind: str = "User") -> dict:
    return {"body": body, "user": {"login": login, "type": kind}}


def trusted(candidate: dict) -> bool:
    return candidate["user"]["login"] in ("owner", "review-app[bot]")


ISSUE_BODY = """**Intent.** Something.

- [ ] A box before the criteria section does not count.

**Acceptance criteria**

- [x] First result.
- [x] Second result.

**Verification.** Run the tests.
"""


class ClosingIssuesTest(unittest.TestCase):
    def numbers(self, body: str):
        return checks.closing_issues(body, REPO)

    def test_keywords_and_forms(self):
        self.assertEqual(self.numbers("Closes #12"), [12])
        self.assertEqual(self.numbers("fixes: #3\nand more"), [3])
        self.assertEqual(self.numbers("This resolved octo/project#4."), [4])
        self.assertEqual(self.numbers("Close https://github.com/Octo/Project/issues/5"), [5])
        self.assertEqual(self.numbers("Closes #1, fixes #2, closes #1"), [1, 2])

    def test_what_does_not_close_an_issue(self):
        self.assertEqual(self.numbers(""), [])
        self.assertEqual(self.numbers(None), [])
        self.assertEqual(self.numbers("Part of #12. See #13."), [])
        self.assertEqual(self.numbers("Closes other/repo#12"), [])
        self.assertEqual(self.numbers("This discloses #12"), [])

    def test_code_and_html_comments_close_nothing_as_on_github(self):
        # GitHub linked exactly #11, #12 and #3 for a description like this one.
        body = (
            "Closes #11\n\n"
            "> Closes #12\n\n"
            "`Closes #13`\n\n"
            "<!-- Closes #9 -->\n\n"
            "```\nCloses #1\n```\n\n"
            "    Closes #2\n\n"
            "Text with fixes #3 in a sentence.\n"
        )
        self.assertEqual(self.numbers(body), [11, 12, 3])

    def test_quoting_the_advice_of_the_check_does_not_break_it(self):
        body = "Closes #6\n\nThe status said: `Add a line such as 'Closes #12' to it.`\n"
        self.assertEqual(self.numbers(body), [6])

    def test_a_fence_ends_only_with_its_own_marks(self):
        body = "````\n```\nCloses #1\n```\nCloses #2\n````\nCloses #3\n~~~\nCloses #4\n~~~\n"
        self.assertEqual(self.numbers(body), [3])

    def test_an_indented_line_in_a_list_item_is_not_code(self):
        self.assertEqual(self.numbers("- Done.\n\n    Closes #7\n"), [7])
        self.assertEqual(self.numbers("Done.\n\n    Closes #7\n\nCloses #8\n"), [8])

    def test_code_inside_a_list_item_is_code(self):
        self.assertEqual(self.numbers("- Done.\n\n      Closes #7\n\n  Closes #8\n"), [8])
        self.assertEqual(self.numbers("1. Done.\n\n   Closes #7\n\n       Closes #8\n"), [7])
        self.assertEqual(self.numbers("- a\n  - b\n\n    ```\n    Closes #1\n\n    Closes #2\n    ```\n\n    Closes #3\n"), [3])
        self.assertEqual(self.numbers("- Done.\n\nOver.\n\n    Closes #7\n"), [])

    def test_a_deeply_indented_line_that_continues_a_paragraph_is_text(self):
        self.assertEqual(self.numbers("This change\n        closes #7 for good.\n"), [7])

    def test_a_lone_backtick_hides_nothing_beyond_its_paragraph(self):
        self.assertEqual(self.numbers("A stray ` here.\n\nCloses #5\n\nAnother ` there."), [5])


class LinkTest(unittest.TestCase):
    def test_exactly_one_issue_passes(self):
        result = checks.judge_link([12], lambda number: True)
        self.assertTrue(result.ok)

    def test_no_issue_fails_and_says_what_to_add(self):
        result = checks.judge_link([], lambda number: True)
        self.assertFalse(result.ok)
        self.assertIn("Add a line such as 'Closes #12'", result.message)

    def test_two_issues_fail(self):
        result = checks.judge_link([1, 2], lambda number: True)
        self.assertFalse(result.ok)
        self.assertIn("Close exactly one issue", result.message)

    def test_a_pull_request_into_another_branch_closes_nothing(self):
        result = checks.judge_link([12], lambda number: True, into_default=False)
        self.assertFalse(result.ok)
        self.assertIn("default branch", result.message)

    def test_the_base_branch_is_compared_with_the_default_branch(self):
        def pull(ref):
            return {"base": {"ref": ref, "repo": {"default_branch": "main"}}}

        self.assertTrue(checks.targets_default_branch(pull("main")))
        self.assertFalse(checks.targets_default_branch(pull("release")))
        self.assertTrue(checks.targets_default_branch({}))

    def test_a_pull_request_number_is_not_an_issue(self):
        result = checks.judge_link([9], lambda number: False)
        self.assertFalse(result.ok)
        self.assertIn("#9 is not an issue", result.message)


class CriteriaTest(unittest.TestCase):
    def test_only_boxes_in_the_criteria_section_count(self):
        self.assertEqual(checks.criteria(ISSUE_BODY), [(True, "First result."), (True, "Second result.")])

    def test_an_example_in_a_code_block_is_not_a_criterion(self):
        body = "**Acceptance criteria**\n\n```\n- [ ] example\n```\n\n- [x] Real.\n- [ ] Top.\n    - [x] Nested.\n"
        self.assertEqual(checks.criteria(body), [(True, "Real."), (False, "Top."), (True, "Nested.")])

    def test_a_heading_works_like_a_bold_label(self):
        body = "## Acceptance criteria\n\n- [ ] One.\n* [X] Two.\n\n## Notes\n\n- [ ] Not a criterion.\n"
        self.assertEqual(checks.criteria(body), [(False, "One."), (True, "Two.")])

    def test_every_task_list_form_github_renders_counts(self):
        body = "**Acceptance criteria**\n+ [ ] Plus.\n1. [ ] Numbered.\n2) [x] Bracket.\n> - [ ] Quoted.\n-  [ ]  Wide.\n"
        self.assertEqual(
            checks.criteria(body),
            [(False, "Plus."), (False, "Numbered."), (True, "Bracket."), (False, "Quoted."), (False, "Wide.")],
        )

    def test_what_github_does_not_render_as_a_checkbox_is_none(self):
        body = "**Acceptance criteria**\n- [] No space.\n- [ ]\n- [y] Other mark.\n\\- [ ] Escaped.\n- [x] Real.\n"
        self.assertEqual(checks.criteria(body), [(True, "Real.")])

    def test_a_criterion_keeps_its_inline_code(self):
        body = "**Acceptance criteria**\n- [ ] `shout(\"hi\")` returns `HI!`.\n"
        self.assertEqual(checks.criteria(body), [(False, '`shout("hi")` returns `HI!`.')])

    def test_a_sub_heading_or_a_bold_line_does_not_end_the_section(self):
        body = (
            "## Acceptance criteria\n- [x] a\n### Edge cases\n- [ ] b\n**Later**\n- [ ] c\n"
            "## Notes\n- [ ] not a criterion\n"
        )
        self.assertEqual(checks.criteria(body), [(True, "a"), (False, "b"), (False, "c")])

    def test_after_a_bold_label_only_a_heading_ends_the_section(self):
        body = (
            "**Acceptance criteria**\n- [x] a\n**Edge cases**\n- [ ] b\n**Verification.** Run it.\n"
            "### Tasks\n- [ ] not a criterion\n"
        )
        self.assertEqual(checks.criteria(body), [(True, "a"), (False, "b")])

    def test_an_open_box_under_a_sub_heading_keeps_the_check_red(self):
        body = "## Acceptance criteria\n- [x] a\n### Edge cases\n- [ ] b\n"
        result = checks.judge_criteria(7, body, [])
        self.assertFalse(result.ok)
        self.assertIn("First open: b", result.message)

    def test_all_ticked_passes(self):
        self.assertTrue(checks.judge_criteria(3, ISSUE_BODY, []).ok)

    def test_an_open_criterion_fails_and_names_it(self):
        result = checks.judge_criteria(3, ISSUE_BODY.replace("- [x] Second", "- [ ] Second"), [])
        self.assertFalse(result.ok)
        self.assertIn("1 acceptance criteria of issue #3 are open", result.message)
        self.assertIn("Tick each one with its evidence", result.message)
        self.assertIn("Second result.", result.message)

    def test_an_issue_without_criteria_fails(self):
        result = checks.judge_criteria(3, "Just do it.\n- [x] A stray box.", [])
        self.assertFalse(result.ok)
        self.assertIn("has no acceptance criteria", result.message)

    def test_an_open_time_based_criterion_passes_on_a_program(self):
        body = ISSUE_BODY.replace("- [x] Second result.", "- [ ] (due 2030-01-31) No errors for a week.")
        result = checks.judge_criteria(3, body, ["program"])
        self.assertTrue(result.ok)
        self.assertIn("1 time-based criteria wait", result.message)

    def test_an_open_time_based_criterion_fails_outside_a_program(self):
        body = ISSUE_BODY.replace("- [x] Second result.", "- [ ] (due 2030-01-31) No errors for a week.")
        result = checks.judge_criteria(3, body, ["merge:auto"])
        self.assertFalse(result.ok)
        self.assertIn("Move the criterion to the program issue", result.message)

    def test_a_due_date_does_not_excuse_other_open_criteria(self):
        body = ISSUE_BODY.replace("- [x] First result.", "- [ ] First result.").replace(
            "- [x] Second result.", "- [ ] (due 2030-01-31) Later."
        )
        self.assertFalse(checks.judge_criteria(3, body, ["program"]).ok)


class VerdictTest(unittest.TestCase):
    def judge(self, comments, head: str = HEAD):
        return checks.judge_verdict(comments, head, CATEGORIES, PROMPT, trusted)

    def test_a_pass_for_the_head_commit_passes(self):
        result = self.judge([comment("Nice work."), comment(verdict())])
        self.assertTrue(result.ok)
        self.assertIn("Round 1 passed for aaaaaaa", result.message)

    def test_no_verdict_fails_with_the_prompt_to_run(self):
        result = self.judge([comment("Nice work.")])
        self.assertFalse(result.ok)
        self.assertIn("No review verdict yet.", result.message)
        self.assertIn(PROMPT, result.message)

    def test_every_failure_fits_into_a_commit_status_without_losing_the_next_step(self):
        cases = [[], [comment(verdict(commit=OLD))], [comment(verdict().replace("Round: 1", "Round: x"))],
                 [comment(verdict(outcome="changes-required"))]]
        for comments in cases:
            result = self.judge(comments)
            self.assertFalse(result.ok)
            self.assertLessEqual(len(result.short), 140, result.short)
            self.assertRegex(result.short, r"(Start a review session|start a new review session)")

    def test_a_new_commit_after_a_pass_fails_again(self):
        comments = [comment(verdict(commit=OLD))]
        self.assertTrue(self.judge(comments, head=OLD).ok)
        result = self.judge(comments, head=HEAD)
        self.assertFalse(result.ok)
        self.assertIn("judges bbbbbbb, the head commit is aaaaaaa", result.message)

    def test_changes_required_fails_and_says_what_to_do(self):
        result = self.judge([comment(verdict(outcome="changes-required", review_round=2))])
        self.assertFalse(result.ok)
        self.assertIn("Round 2 found 1 blocking finding(s). Fix them, push", result.message)

    def test_the_newest_verdict_counts(self):
        earlier, later = verdict(outcome="changes-required"), verdict(review_round=2)
        self.assertTrue(self.judge([comment(earlier), comment(later)]).ok)
        self.assertFalse(self.judge([comment(later), comment(earlier)]).ok)

    def test_a_malformed_verdict_fails(self):
        result = self.judge([comment(verdict().replace("Round: 1", "Round: first"))])
        self.assertFalse(result.ok)
        self.assertIn("malformed", result.message)

    def test_a_verdict_from_someone_without_write_access_is_ignored(self):
        result = self.judge([comment(verdict(), login="stranger")])
        self.assertFalse(result.ok)
        self.assertIn("No review verdict yet.", result.message)
        earlier = comment(verdict(outcome="changes-required"))
        self.assertFalse(self.judge([earlier, comment(verdict(review_round=2), login="stranger")]).ok)


class TrustTest(unittest.TestCase):
    def setUp(self):
        self.github = checks.GitHub(REPO, "token")
        self.asked = []
        permissions = {"owner": "admin", "maintainer": "maintain", "writer": "write", "reader": "read"}

        def request(method, path, data=None):
            self.asked.append(path)
            login = path.split("/")[1]
            return {"permission": permissions[login]} if login in permissions else None

        self.github.request = request

    def test_write_access_is_what_counts(self):
        for login, expected in (("owner", True), ("maintainer", True), ("writer", True),
                                ("reader", False), ("stranger", False)):
            self.assertEqual(self.github.is_trusted(comment("x", login=login)), expected, login)

    def test_the_author_association_is_not_used(self):
        hidden_member = dict(comment("x", login="owner"), author_association="NONE")
        claimed_owner = dict(comment("x", login="stranger"), author_association="OWNER")
        self.assertTrue(self.github.is_trusted(hidden_member))
        self.assertFalse(self.github.is_trusted(claimed_owner))

    def test_an_installed_app_is_trusted_without_a_lookup(self):
        self.assertTrue(self.github.is_trusted(comment("x", login="review-app[bot]", kind="Bot")))
        self.assertEqual(self.asked, [])

    def test_each_author_is_looked_up_once(self):
        for _ in range(3):
            self.github.is_trusted(comment("x", login="writer"))
        self.assertEqual(self.asked, ["collaborators/writer/permission"])

    def test_a_comment_without_an_author_is_not_trusted(self):
        self.assertFalse(self.github.is_trusted({"body": "x", "user": None}))


class AffectedPullsTest(unittest.TestCase):
    PULLS = [
        {"number": 7, "body": "Closes #3"},
        {"number": 8, "body": "Closes #4"},
        {"number": 9, "body": None},
    ]

    def affected(self, name: str, event: dict):
        return checks.affected_pulls(name, event, REPO, lambda: self.PULLS)

    def test_a_pull_request_event_concerns_that_pull_request(self):
        self.assertEqual(self.affected("pull_request", {"pull_request": {"number": 7}}), [7])

    def test_a_comment_on_a_pull_request_concerns_it_while_open(self):
        issue = {"number": 7, "state": "open", "pull_request": {}}
        self.assertEqual(self.affected("issue_comment", {"issue": issue}), [7])
        self.assertEqual(self.affected("issue_comment", {"issue": dict(issue, state="closed")}), [])

    def test_an_issue_event_concerns_the_open_pull_requests_that_close_it(self):
        self.assertEqual(self.affected("issues", {"issue": {"number": 3}}), [7])
        self.assertEqual(self.affected("issue_comment", {"issue": {"number": 4, "state": "open"}}), [8])
        self.assertEqual(self.affected("issues", {"issue": {"number": 99}}), [])

    def test_other_events_concern_nothing(self):
        self.assertEqual(self.affected("push", {}), [])


class FakeGitHub:
    """Stands in for the REST client; records the statuses that are written."""

    def __init__(self):
        self.repository = REPO
        self.pulls = {7: {"number": 7, "body": "Closes #3", "html_url": "https://github.com/octo/project/pull/7",
                          "head": {"sha": HEAD}}}
        self.issues = {3: {"number": 3, "body": ISSUE_BODY, "labels": [{"name": "merge:auto"}]},
                       7: {"number": 7, "body": "", "labels": [], "pull_request": {}}}
        self.issue_comments = {7: [comment(verdict())]}
        self.statuses = []

    def pull(self, number):
        return self.pulls.get(number)

    def issue(self, number):
        return self.issues.get(number)

    def comments(self, number):
        return self.issue_comments.get(number, [])

    def open_pulls(self):
        return list(self.pulls.values())

    def is_trusted(self, candidate):
        return trusted(candidate)

    def set_status(self, sha, context, result, target_url):
        self.statuses.append((sha, context, result.state, result.message))


class CommandTest(unittest.TestCase):
    def setUp(self):
        self.github = FakeGitHub()
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)

    def run_check(self, *args: str, event_name: str = "", event: dict = None):
        environment = {}
        if event is not None:
            path = Path(self._directory.name) / "event.json"
            path.write_text(json.dumps(event), encoding="utf-8")
            environment = {"GITHUB_EVENT_NAME": event_name, "GITHUB_EVENT_PATH": str(path),
                           "GITHUB_RUN_ID": "55", "GITHUB_SERVER_URL": "https://github.com"}
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, environment, clear=True), redirect_stdout(out), redirect_stderr(err):
            code = checks.main([*args, "--root", str(KIT)], github=self.github)
        return code, out.getvalue(), err.getvalue()

    def test_every_check_passes_for_a_sound_pull_request(self):
        for name in ("links-issue", "criteria", "review-verdict"):
            code, out, _ = self.run_check(name, "--pr", "7")
            self.assertEqual(code, 0, out)
            self.assertIn(f"factory/{name} on #7 (aaaaaaa): success", out)
        self.assertEqual(self.github.statuses, [])

    def test_locally_a_failing_check_exits_non_zero_and_writes_nothing(self):
        self.github.pulls[7]["body"] = "No link."
        code, out, _ = self.run_check("links-issue", "--pr", "7")
        self.assertEqual(code, 1)
        self.assertIn("failure: The description closes no issue.", out)
        self.assertEqual(self.github.statuses, [])

    def test_set_status_writes_the_status_for_the_head_commit(self):
        self.run_check("criteria", "--pr", "7", "--set-status")
        self.assertEqual([status[:3] for status in self.github.statuses], [(HEAD, "factory/criteria", "success")])

    def test_criteria_without_a_linked_issue_points_to_the_link(self):
        self.github.pulls[7]["body"] = "No link."
        code, out, _ = self.run_check("criteria", "--pr", "7")
        self.assertEqual(code, 1)
        self.assertIn("No issue to read criteria from.", out)

    def test_a_link_to_a_pull_request_fails(self):
        self.github.pulls[7]["body"] = "Closes #7"
        self.assertEqual(self.run_check("links-issue", "--pr", "7")[0], 1)

    def test_the_review_prompt_comes_from_the_contracts_file(self):
        self.github.issue_comments[7] = []
        _, out, _ = self.run_check("review-verdict", "--pr", "7")
        self.assertIn(PROMPT, out)

    def test_an_event_writes_a_failure_status_but_the_job_succeeds(self):
        self.github.pulls[7]["head"]["sha"] = OLD
        code, _, _ = self.run_check("review-verdict", event_name="pull_request",
                                    event={"pull_request": {"number": 7}})
        self.assertEqual(code, 0)
        sha, context, state, message = self.github.statuses[0]
        self.assertEqual((sha, context, state), (OLD, "factory/review-verdict", "failure"))
        self.assertIn("the head commit is bbbbbbb", message)

    def test_ticking_the_issue_re_judges_the_pull_request_that_closes_it(self):
        code, _, _ = self.run_check("criteria", event_name="issues", event={"issue": {"number": 3}})
        self.assertEqual(code, 0)
        self.assertEqual([status[:3] for status in self.github.statuses], [(HEAD, "factory/criteria", "success")])

    def test_an_event_that_concerns_no_pull_request_does_nothing(self):
        code, out, _ = self.run_check("criteria", event_name="issues", event={"issue": {"number": 99}})
        self.assertEqual(code, 0)
        self.assertIn("concerns no open pull request", out)
        self.assertEqual(self.github.statuses, [])

    def test_an_unknown_pull_request_is_an_error(self):
        code, _, err = self.run_check("criteria", "--pr", "404")
        self.assertEqual(code, 2)
        self.assertIn("pull request #404 does not exist", err)


class StatusTest(unittest.TestCase):
    def test_a_long_message_is_cut_to_the_status_limit(self):
        sent = {}
        github = checks.GitHub(REPO, "token")
        github.request = lambda method, path, data=None: sent.update(method=method, path=path, data=data)
        github.set_status(HEAD, "factory/criteria", checks.Result(False, "x" * 300), "https://example.test/run")
        self.assertEqual(sent["path"], f"statuses/{HEAD}")
        self.assertEqual(len(sent["data"]["description"]), 140)
        self.assertEqual(sent["data"]["state"], "failure")
        self.assertEqual(sent["data"]["target_url"], "https://example.test/run")


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.text = (KIT / ".github/workflows/factory-checks.yml").read_text(encoding="utf-8")

    def test_each_check_has_its_own_job(self):
        for name in checks.CHECKS:
            self.assertIn(f"checks.py {name}\n", self.text, name)

    def test_the_only_token_is_the_one_github_provides(self):
        secrets = set(__import__("re").findall(r"secrets\.([A-Za-z_]+)", self.text))
        self.assertLessEqual(secrets, {"GITHUB_TOKEN"})
        self.assertNotIn("pull_request_target", self.text)

    def test_the_contracts_name_every_status(self):
        contracts = (KIT / ".agents/factory/contracts.md").read_text(encoding="utf-8")
        documented = [row[0].strip("`") for row in checks.factory.read_table(contracts, "Checks")]
        self.assertEqual(sorted(documented), sorted(f"factory/{name}" for name in checks.CHECKS))

    def test_runs_for_one_pull_request_do_not_overtake_each_other(self):
        self.assertIn("concurrency:", self.text)
        self.assertIn("github.event.pull_request.number || github.event.issue.number", self.text)
        self.assertIn("cancel-in-progress: false", self.text)

    def test_the_workflow_is_installed_into_a_project(self):
        manifest = json.loads((KIT / ".agents/factory/manifest.json").read_text(encoding="utf-8"))
        self.assertIn(".github/workflows/factory-checks.yml", manifest["copy"])


if __name__ == "__main__":
    unittest.main()
