#!/usr/bin/env python3
"""Factory start checks for pull requests.

Each check judges one pull request and reports the result as a commit status
named ``factory/<check>`` on the head commit:

    links-issue      the description closes exactly one issue
    criteria         that issue has no open acceptance criterion
    review-verdict   a pass verdict exists for the head commit

In GitHub Actions the script reads the event and judges every pull request the
event concerns. Locally, judge one pull request without writing anything:

    python3 .agents/factory/scripts/checks.py criteria --pr 12

Standard library only, Python 3.9 or newer. The formats are defined in
``.agents/factory/contracts.md``.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import factory  # noqa: E402  (the sibling script)

CONTEXT_PREFIX = "factory/"
STATUS_LIMIT = 140
WRITE_PERMISSIONS = ("admin", "maintain", "write")
CLOSING = re.compile(
    r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?\s+"
    r"(?:(?P<repo>[\w.-]+/[\w.-]+)?#|https://github\.com/(?P<url_repo>[\w.-]+/[\w.-]+)/issues/)"
    r"(?P<number>\d+)",
    re.IGNORECASE,
)
# A task list item as GitHub renders it: any list marker, also inside a quotation.
CHECKBOX = re.compile(r"^\s*(?:>\s*)*(?:[-*+]|\d+[.)])\s+\[(?P<mark>[ xX])\]\s+(?P<text>\S.*)$")
DUE = re.compile(r"^\(due \d{4}-\d{2}-\d{2}\)")
HEADING = re.compile(r"^ {0,3}(?P<marks>#{1,6})\s+\S")
BOLD_LABEL = re.compile(r"^\s*\*\*[^*]+\*\*")
CRITERIA_LABEL = "acceptance criteria"
BOLD_LEVEL = 7  # a bold label ranks below every heading
FENCE = re.compile(r"^ {0,3}(?P<marks>`{3,}|~{3,})")
LIST_ITEM = re.compile(r"^ *(?:[-*+]|\d{1,9}[.)])(?P<gap> +|$)")
HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`)(?:(?!\n[ \t]*\n).)+?(?<!`)\1(?!`)", re.DOTALL)


class Result:
    """The outcome of one check for one pull request."""

    def __init__(self, ok: bool, message: str, short: str | None = None):
        self.ok = ok
        self.message = message
        # For the commit status, which holds 140 characters; the log has the message.
        self.short = short or message

    @property
    def state(self) -> str:
        return "success" if self.ok else "failure"

    def __repr__(self) -> str:
        return f"Result({self.state}: {self.message})"


# --- pure rules -------------------------------------------------------------


def without_blocks(text: str) -> str:
    """The text without code blocks and HTML comments.

    GitHub reads no reference and no checkbox there, so the checks do not
    either. A quotation stays: GitHub does read a closing keyword in it.
    """
    kept: list[str] = []
    fence = ""  # the marks that opened the fenced block we are in
    code = False  # inside an indented code block
    content = 0  # the column where the text of the innermost list item starts; 0 outside a list
    after_blank = True
    for line in (text or "").splitlines():
        line = line.expandtabs(4)
        indent = len(line) - len(line.lstrip(" "))
        marks = FENCE.match(line.lstrip(" "))
        if fence:
            if marks and marks.group("marks").startswith(fence) and not line.strip().strip(fence[0]):
                fence = ""
            continue
        if not line.strip():
            kept.append("")
            after_blank = True
            continue
        if after_blank and indent < content:
            content = indent  # the innermost list item has ended
        # Four columns deeper than the surrounding text is code after a blank
        # line, and otherwise continues the paragraph above.
        deep = indent >= content + 4
        code = deep and (code or after_blank)
        after_blank = False
        if code:
            continue
        if marks and not deep:
            fence = marks.group("marks")
            continue
        item = LIST_ITEM.match(line)
        if item:
            content = item.end() if item.end() - item.start("gap") <= 4 and item.end() < len(line) else item.start("gap") + 1
        kept.append(line)
    return HTML_COMMENT.sub("", "\n".join(kept))


def prose(text: str) -> str:
    """The text without any code and without HTML comments."""
    return INLINE_CODE.sub("", without_blocks(text))


def closing_issues(body: str, repository: str) -> list[int]:
    """Numbers of the issues in ``repository`` that the description closes."""
    numbers: list[int] = []
    for match in CLOSING.finditer(prose(body)):
        named = match.group("repo") or match.group("url_repo")
        if named and named.lower() != repository.lower():
            continue
        number = int(match.group("number"))
        if number not in numbers:
            numbers.append(number)
    return numbers


def criteria(body: str) -> list[tuple[bool, str]]:
    """The checkboxes of the acceptance criteria section as (ticked, text).

    The section starts at a heading or a bold label that names the acceptance
    criteria. It ends at the next heading of the same or a higher level; a
    bold label ranks below every heading. A bold line never ends it, so a box
    under a sub-heading or a sub-label still counts: when in doubt, a box is
    a criterion.
    """
    boxes: list[tuple[bool, str]] = []
    level = 0  # 0 outside the section, otherwise the level that opened it
    for line in without_blocks(body).splitlines():
        heading = HEADING.match(line)
        named = CRITERIA_LABEL in line.lower()
        if heading:
            depth = len(heading.group("marks"))
            if named:
                level = min(level or depth, depth)
            elif depth <= level:
                level = 0
            continue
        if named and not level and BOLD_LABEL.match(line):
            level = BOLD_LEVEL
        match = CHECKBOX.match(line)
        if level and match:
            boxes.append((match.group("mark") != " ", match.group("text").strip()))
    return boxes


def targets_default_branch(pull: dict) -> bool:
    """GitHub closes an issue only from a pull request into the default branch."""
    base = pull.get("base") or {}
    default = (base.get("repo") or {}).get("default_branch")
    return default is None or base.get("ref") == default


def judge_link(numbers: list[int], is_issue, into_default: bool = True) -> Result:
    """``is_issue(number)`` says whether the number is an issue of this repository."""
    if not numbers:
        return Result(False, "The description closes no issue. Add a line such as 'Closes #12' to it.")
    if len(numbers) > 1:
        listed = ", ".join(f"#{number}" for number in numbers)
        return Result(False, f"The description closes {listed}. Close exactly one issue; split the work if needed.")
    if not is_issue(numbers[0]):
        return Result(False, f"#{numbers[0]} is not an issue of this repository. Close the issue this change is for.")
    if not into_default:
        return Result(
            False,
            f"GitHub will not close #{numbers[0]}: the pull request does not go into the default branch. "
            "Change its base branch.",
        )
    return Result(True, f"Closes #{numbers[0]}.")


def judge_criteria(number: int, body: str, labels: list[str]) -> Result:
    boxes = criteria(body)
    if not boxes:
        return Result(False, f"Issue #{number} has no acceptance criteria. Add them as checkboxes under 'Acceptance criteria'.")
    timed = [text for ticked, text in boxes if not ticked and DUE.match(text)]
    untimed = [text for ticked, text in boxes if not ticked and not DUE.match(text)]
    if untimed:
        return Result(
            False,
            f"{len(untimed)} acceptance criteria of issue #{number} are open. "
            f"Tick each one with its evidence, or finish the work. First open: {untimed[0]}",
        )
    if timed and "program" not in labels:
        return Result(
            False,
            f"Issue #{number} has a time-based criterion but is not a program. "
            "Move the criterion to the program issue.",
        )
    waiting = f" {len(timed)} time-based criteria wait for their due date." if timed else ""
    return Result(True, f"All acceptance criteria of issue #{number} are ticked.{waiting}")


def judge_verdict(comments: list[dict], head: str, categories: list[str], review_prompt: str, is_trusted) -> Result:
    """Judge the newest verdict comment whose author ``is_trusted(comment)``."""
    start = f"Start a review session with: {review_prompt}"
    hint = "Start a review session; the job log has the prompt."
    verdicts = [
        comment
        for comment in comments
        if factory.VERDICT_MARKER in (comment.get("body") or "") and is_trusted(comment)
    ]
    if not verdicts:
        return Result(False, f"No review verdict yet. {start}", f"No review verdict yet. {hint}")
    try:
        verdict = factory.parse_verdict(verdicts[-1]["body"], categories)
    except factory.FactoryError as error:
        return Result(
            False,
            f"The newest verdict comment is malformed: {error}. {start}",
            f"The newest verdict comment is malformed. {hint}",
        )
    if verdict["commit"] != head:
        stale = f"The newest verdict judges {verdict['commit'][:7]}, the head commit is {head[:7]}."
        return Result(False, f"{stale} {start}", f"{stale} {hint}")
    if verdict["verdict"] != "pass":
        blocking = sum(1 for finding in verdict["findings"] if finding["severity"] == "blocking")
        return Result(
            False,
            f"Round {verdict['round']} found {blocking} blocking finding(s). "
            "Fix them, push, then start a new review session.",
        )
    return Result(True, f"Round {verdict['round']} passed for {head[:7]}.")


def affected_pulls(event_name: str, event: dict, repository: str, open_pulls) -> list[int]:
    """Numbers of the pull requests an event concerns.

    ``open_pulls()`` returns the open pull requests; it is only called for an
    event on an issue.
    """
    if event_name in ("pull_request", "pull_request_target"):
        return [event["pull_request"]["number"]]
    issue = event.get("issue") or {}
    if event_name == "issue_comment" and "pull_request" in issue:
        return [issue["number"]] if issue.get("state") == "open" else []
    if event_name in ("issues", "issue_comment") and issue:
        return [
            pull["number"]
            for pull in open_pulls()
            if issue["number"] in closing_issues(pull.get("body") or "", repository)
        ]
    return []


# --- GitHub -----------------------------------------------------------------


class GitHubError(Exception):
    pass


class GitHub:
    """The few REST calls the checks need."""

    def __init__(self, repository: str, token: str, api: str = "https://api.github.com"):
        self.repository = repository
        self.token = token
        self.api = api.rstrip("/")
        self._permissions: dict[str, str] = {}

    def request(self, method: str, path: str, data: dict | None = None):
        request = urllib.request.Request(
            f"{self.api}/repos/{self.repository}/{path}",
            method=method,
            data=json.dumps(data).encode() if data is not None else None,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "factory-checks",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode() or "null")
        except urllib.error.HTTPError as error:
            if error.code == 404 and method == "GET":
                return None
            raise GitHubError(f"{method} {path} failed with HTTP {error.code}: {error.read().decode()[:200]}")
        except urllib.error.URLError as error:
            raise GitHubError(f"{method} {path} failed: {error.reason}")

    def pages(self, path: str) -> list[dict]:
        items: list[dict] = []
        page = 1
        while True:
            separator = "&" if "?" in path else "?"
            batch = self.request("GET", f"{path}{separator}per_page=100&page={page}") or []
            items.extend(batch)
            if len(batch) < 100:
                return items
            page += 1

    def pull(self, number: int) -> dict | None:
        return self.request("GET", f"pulls/{number}")

    def issue(self, number: int) -> dict | None:
        return self.request("GET", f"issues/{number}")

    def comments(self, number: int) -> list[dict]:
        return self.pages(f"issues/{number}/comments")

    def open_pulls(self) -> list[dict]:
        return self.pages("pulls?state=open")

    def is_trusted(self, comment: dict) -> bool:
        """Whether the author may write to the repository.

        A person is trusted with write access. An app is trusted as it is:
        it comments only where an owner installed it, or from a workflow of
        this repository, and both are in the hands of people with write
        access. The comment's own ``author_association`` is not used: it
        hides private memberships from the token a workflow gets.
        """
        user = comment.get("user") or {}
        login = user.get("login")
        if not login:
            return False
        if user.get("type") == "Bot":
            return True
        if login not in self._permissions:
            answer = self.request("GET", f"collaborators/{login}/permission")
            self._permissions[login] = (answer or {}).get("permission", "none")
        return self._permissions[login] in WRITE_PERMISSIONS

    def set_status(self, sha: str, context: str, result: Result, target_url: str | None) -> None:
        description = result.short
        if len(description) > STATUS_LIMIT:
            description = description[: STATUS_LIMIT - 1].rstrip() + "…"
        data = {"state": result.state, "context": context, "description": description}
        if target_url:
            data["target_url"] = target_url
        self.request("POST", f"statuses/{sha}", data)


# --- checks -----------------------------------------------------------------


def closed_issue(github: GitHub, pull: dict) -> tuple[Result, dict | None]:
    """Judge the link of a pull request and return the issue it closes."""
    numbers = closing_issues(pull.get("body") or "", github.repository)
    found: dict[int, dict | None] = {}

    def is_issue(number: int) -> bool:
        found[number] = github.issue(number)
        return found[number] is not None and "pull_request" not in found[number]

    result = judge_link(numbers, is_issue, targets_default_branch(pull))
    return result, found.get(numbers[0]) if result.ok else None


def check_links_issue(github: GitHub, pull: dict, root: Path) -> Result:
    return closed_issue(github, pull)[0]


def check_criteria(github: GitHub, pull: dict, root: Path) -> Result:
    link, issue = closed_issue(github, pull)
    if issue is None:
        return Result(False, f"No issue to read criteria from. {link.message}")
    labels = [label["name"] for label in issue.get("labels", [])]
    return judge_criteria(issue["number"], issue.get("body") or "", labels)


def check_review_verdict(github: GitHub, pull: dict, root: Path) -> Result:
    contracts = factory.read_text(root / factory.FACTORY_DIR / "contracts.md")
    prompts = {row[0]: row[1].strip("`") for row in factory.read_table(contracts, "Session prompts")}
    prompt = prompts["Review"].replace("<pull request URL>", pull["html_url"])
    return judge_verdict(
        github.comments(pull["number"]), pull["head"]["sha"], factory.finding_categories(root), prompt,
        github.is_trusted,
    )


CHECKS = {
    "links-issue": check_links_issue,
    "criteria": check_criteria,
    "review-verdict": check_review_verdict,
}


# --- command line -----------------------------------------------------------


def local_token() -> str:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token
    try:
        return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        raise GitHubError("no token: set GITHUB_TOKEN or sign in with 'gh auth login'")


def local_repository() -> str:
    try:
        url = subprocess.run(
            ["git", "remote", "get-url", "origin"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        raise GitHubError("cannot read the 'origin' remote: pass --repo owner/name")
    match = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?$", url)
    if not match:
        raise GitHubError(f"'{url}' is not a GitHub remote: pass --repo owner/name")
    return match.group(1)


def main(argv: list[str] | None = None, github: GitHub | None = None) -> int:
    parser = argparse.ArgumentParser(description="Factory start checks for pull requests.")
    parser.add_argument("check", choices=sorted(CHECKS))
    parser.add_argument("--pr", type=int, help="judge this pull request instead of reading an event")
    parser.add_argument("--repo", help="owner/name; default: GITHUB_REPOSITORY or the 'origin' remote")
    parser.add_argument("--set-status", action="store_true", help="with --pr: also write the commit status")
    parser.add_argument("--root", type=Path, default=factory.default_root(), help="repository root")
    args = parser.parse_args(argv)
    environment = os.environ

    try:
        if github is None:
            repository = args.repo or environment.get("GITHUB_REPOSITORY") or local_repository()
            github = GitHub(repository, local_token(), environment.get("GITHUB_API_URL", "https://api.github.com"))
        if args.pr is not None:
            numbers, write = [args.pr], args.set_status
        else:
            event_path = environment.get("GITHUB_EVENT_PATH")
            if not event_path:
                parser.error("pass --pr, or run inside GitHub Actions")
            event = json.loads(Path(event_path).read_text(encoding="utf-8"))
            numbers = affected_pulls(environment.get("GITHUB_EVENT_NAME", ""), event, github.repository, github.open_pulls)
            write = True
        if not numbers:
            print("This event concerns no open pull request.")
            return 0

        run_url = None
        if environment.get("GITHUB_RUN_ID"):
            server = environment.get("GITHUB_SERVER_URL", "https://github.com")
            run_url = f"{server}/{github.repository}/actions/runs/{environment['GITHUB_RUN_ID']}"
        failed = False
        for number in numbers:
            pull = github.pull(number)
            if pull is None:
                raise GitHubError(f"pull request #{number} does not exist in {github.repository}")
            result = CHECKS[args.check](github, pull, args.root)
            failed = failed or not result.ok
            line = f"{CONTEXT_PREFIX}{args.check} on #{number} ({pull['head']['sha'][:7]}): {result.state}: {result.message}"
            print(line)
            if environment.get("GITHUB_STEP_SUMMARY"):
                with open(environment["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
                    summary.write(line + "\n\n")
            if write:
                github.set_status(pull["head"]["sha"], CONTEXT_PREFIX + args.check, result, run_url)
    except (GitHubError, factory.FactoryError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    # With --pr the exit code is the verdict. For an event the commit status is
    # the verdict: a job that failed here would stay red after the cause is gone.
    return 1 if failed and args.pr is not None else 0


if __name__ == "__main__":
    sys.exit(main())
