#!/usr/bin/env python3
"""Repository wiki: create it, rebuild its index, validate it, add a log entry.

    python3 .agents/skills/wiki/scripts/wiki.py init
    python3 .agents/skills/wiki/scripts/wiki.py index [--check]
    python3 .agents/skills/wiki/scripts/wiki.py validate [--base origin/main]
    python3 .agents/skills/wiki/scripts/wiki.py log --message "..." --link <target>

The wiki is ``docs/wiki`` below the repository root. ``validate`` exits
non-zero on an error; a notice never fails. A repository without a wiki passes.
Standard library only, Python 3.9 or newer.
"""
from __future__ import annotations

import argparse
import datetime
import os
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "factory" / "scripts"))
import checks  # noqa: E402  (the start checks: what GitHub reads as text and what as code)
import factory  # noqa: E402  (the factory helper script)

WIKI = Path("docs") / "wiki"
GENERATED = ("index.md", "log.md")

# type -> (directory or file, allowed status values, required headings, plural heading in the index)
TYPES = {
    "policy": ("policy.md", ("current",), ("Authority", "Scope"), "Policy"),
    "decision": ("decisions", ("accepted", "superseded"), ("Decision", "Why", "Consequences"), "Decisions"),
    "topic": ("topics", ("current", "deprecated"), ("Current model",), "Topics"),
    "procedure": ("procedures", ("current", "deprecated"), ("Trigger", "Steps", "Verification"), "Procedures"),
    "question": ("questions", ("open", "answered"), ("Question", "Why it matters"), "Questions"),
    "glossary": ("glossary.md", ("current",), (), "Glossary"),
}
NEEDS_EVIDENCE = ("decision", "topic")
RETIRED = ("superseded", "deprecated", "answered")  # history: kept, no longer checked against the code
REQUIRED_FIELDS = ("type", "title", "description", "status")

# What follows "](" in a link: the target, <in angle brackets> or bare with at
# most one level of parentheses, then an optional title, then ")".
TARGET = r"(?:<(?P<angle>[^<>\n]*)>|(?P<bare>(?:[^\s()<>]|\([^\s()]*\))*))"
TITLE = r"""(?:\s+(?:"[^"]*"|'[^']*'|\([^()]*\)))?"""
DESTINATION = re.compile(r"\s*" + TARGET + TITLE + r"\s*\)")
LINK_DEFINITION = re.compile(r"^ {0,3}\[(?!\^)[^\]\n]+\]:\s*" + TARGET + TITLE + r"\s*$", re.MULTILINE)
HTML_TARGET = re.compile(r"""<(?:a|img)\b[^<>]*?\b(?:href|src)\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.IGNORECASE)
ESCAPED = re.compile(r"\\([\[\]()<>])")
PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n")
ISSUE_REFERENCE = re.compile(r"(?<![\w/])#\d+\b")
COMMIT_REFERENCE = re.compile(r"`[0-9a-f]{7,40}`")
LOG_ENTRY = re.compile(r"^- (\d{4}-\d{2}-\d{2}): (.+?) (\[[^\]]+\]\((?:[^\s()]|\([^\s()]*\))+\))$")
SENTENCE_END = re.compile(r"[.!?](?:\s|$)")
ABBREVIATION = re.compile(r"\b(?:e\.g|i\.e|etc|vs|cf|approx)\.(?=\s+[a-z(])")

POLICY = """---
type: policy
title: Wiki policy
description: Says which source wins when two disagree and what belongs in this wiki.
status: current
---
# Wiki policy

## Authority

When two sources disagree, the higher one wins and the lower one is corrected:

1. Executable code, tests, schemas and build configuration.
2. Accepted decisions in this wiki.
3. Other maintained documentation.
4. Issues, pull requests and chat.

## Scope

This wiki records what the code does not express cheaply: intent, invariants,
boundaries, decisions and operational traps. It does not describe files one by
one, copy interface reference or restate what the code plainly does.
"""

LOG = "# Log\n\nNewest first. Each entry has at most three sentences and ends with a link.\n"


class Page:
    def __init__(self, path: Path, relative: str, meta: dict[str, str], body: str):
        self.path = path
        self.relative = relative  # posix path below the wiki root
        self.meta = meta
        self.body = body

    def field(self, name: str) -> str:
        return factory.unquote(self.meta.get(name, ""))


class Findings:
    def __init__(self):
        self.errors: list[tuple[str, str]] = []
        self.notices: list[tuple[str, str]] = []

    def error(self, where: str, message: str) -> None:
        self.errors.append((where, message))

    def notice(self, where: str, message: str) -> None:
        self.notices.append((where, message))


def wiki_root(root: Path) -> Path:
    return root / WIKI


def load_pages(root: Path, findings: Findings) -> list[Page]:
    wiki = wiki_root(root)
    pages = []
    for path in sorted(wiki.rglob("*.md")):
        relative = path.relative_to(wiki).as_posix()
        if relative in GENERATED:
            continue
        where = (WIKI / relative).as_posix()
        try:
            meta, body = factory.split_front_matter(factory.read_text(path), where)
        except factory.FactoryError as error:
            findings.error(where, str(error).split(": ", 1)[-1])
            continue
        pages.append(Page(path, relative, meta, body))
    return pages


def headings(body: str) -> list[str]:
    return [line[3:].strip() for line in body.splitlines() if line.startswith("## ")]


def sentences(text: str) -> int:
    """How many sentences the text has. "e.g. this" ends none."""
    return len(SENTENCE_END.findall(ABBREVIATION.sub("", text)))


def text_start(paragraph: str, closing: int) -> int | None:
    """Where the link text that ends with the bracket at ``closing`` begins."""
    depth = 0
    for position in range(closing, -1, -1):
        if paragraph[position] == "]":
            depth += 1
        elif paragraph[position] == "[":
            depth -= 1
            if depth == 0:
                return position
    return None


def link_targets(text: str) -> tuple[list[str], list[str]]:
    """The targets of all links and images in prose, and the links that could not be read.

    Code is not prose: GitHub renders no link in a code span or a code block.
    Every "](" that closes a link text is either read or reported, so a link
    form this function does not know fails the validation instead of passing.
    """
    # An escaped bracket is text. Hide it while scanning; the mark is two characters wide like the escape.
    text = ESCAPED.sub(lambda match: "\0" + chr(0xE000 + ord(match.group(1))), checks.prose(text))

    def plain(target: str) -> str:
        target = re.sub("\0(.)", lambda match: chr(ord(match.group(1)) - 0xE000), target)
        return urllib.parse.unquote(target)

    targets, unreadable = [], []
    for paragraph in PARAGRAPH_BREAK.split(text):
        for joint in re.finditer(r"\]\(", paragraph):
            start = text_start(paragraph, joint.start())
            if start is None:
                continue
            destination = DESTINATION.match(paragraph, joint.end())
            target = ""
            if destination:
                target = destination.group("angle") if destination.group("angle") is not None else destination.group("bare")
            if target.strip():
                targets.append(plain(target))
            else:
                shown = " ".join(plain(paragraph[start:joint.end() + 40]).split())
                unreadable.append(shown[:70])
    for match in LINK_DEFINITION.finditer(text):
        target = match.group("angle") if match.group("angle") is not None else match.group("bare")
        if target.strip():
            targets.append(plain(target))
    for match in HTML_TARGET.finditer(text):
        targets.append(plain(match.group(1) if match.group(1) is not None else match.group(2)))
    return targets, unreadable


def local_links(page: Page) -> list[str]:
    """Link targets that point into the repository."""
    targets = []
    for target in link_targets(page.body)[0]:
        if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith(("#", "//")):
            continue
        target = re.split(r"[#?]", target, maxsplit=1)[0]
        if target:
            targets.append(target)
    return targets


def resolve(root: Path, page: Page, target: str) -> Path:
    if target.startswith("/"):
        return root / target.lstrip("/")
    return page.path.parent / target


def inside(directory: Path, path: Path) -> bool:
    """Whether the path, with every ``..`` and link followed, lies in the directory."""
    directory, path = directory.resolve(), path.resolve()
    return path == directory or directory in path.parents


def wiki_links(root: Path, page: Page) -> list[str]:
    """The wiki pages a page links to, as posix paths below the wiki root."""
    wiki = wiki_root(root).resolve()
    found = []
    for target in local_links(page):
        resolved = resolve(root, page, target).resolve()
        if wiki in resolved.parents:
            found.append(resolved.relative_to(wiki).as_posix())
    return found


def covered_paths(page: Page) -> list[str]:
    """The code paths a page describes. A retired page describes none any more."""
    if page.field("status") in RETIRED:
        return []
    return [part.strip() for part in page.field("covers").split(",") if part.strip()]


def render_index(pages: list[Page]) -> str:
    lines = ["# Wiki index", "", "Generated by `wiki.py index`. Do not edit by hand.", ""]
    for kind, (_, _, _, title) in TYPES.items():
        of_kind = sorted((p for p in pages if p.field("type") == kind), key=lambda p: p.field("title").lower())
        if not of_kind:
            continue
        lines += [f"## {title}", ""]
        for page in of_kind:
            status = page.field("status")
            marker = f" ({status})" if status in RETIRED else ""
            lines.append(f"- [{page.field('title')}]({page.relative}){marker}: {page.field('description')}")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def changed_files(root: Path, base: str) -> list[str] | None:
    """Paths changed between ``base`` and the working tree, or None when unknown."""
    try:
        merge_base = subprocess.run(
            ["git", "merge-base", base, "HEAD"], cwd=root, capture_output=True, text=True, check=True
        ).stdout.strip()
        output = subprocess.run(
            ["git", "diff", "--name-only", merge_base], cwd=root, capture_output=True, text=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return [line.strip() for line in output.splitlines() if line.strip()]


def validate(root: Path, base: str | None = None, today: datetime.date | None = None) -> Findings:
    findings = Findings()
    wiki = wiki_root(root)
    if not wiki.is_dir():
        return findings
    today = today or datetime.date.today()
    pages = load_pages(root, findings)
    by_relative = {page.relative: page for page in pages}

    for page in pages:
        where = (WIKI / page.relative).as_posix()
        missing = [name for name in REQUIRED_FIELDS if not page.field(name)]
        if missing:
            findings.error(where, f"front matter lacks: {', '.join(missing)}")
            continue
        kind = page.field("type")
        if kind not in TYPES:
            findings.error(where, f"unknown type '{kind}'; use one of: {', '.join(TYPES)}")
            continue
        place, statuses, required, _ = TYPES[kind]
        in_place = page.relative == place if place.endswith(".md") else page.relative.startswith(place + "/")
        if not in_place:
            findings.error(where, f"a {kind} page belongs in {(WIKI / place).as_posix()}")
        if page.field("status") not in statuses:
            findings.error(where, f"status '{page.field('status')}' is not valid for a {kind}; use: {', '.join(statuses)}")
        present = headings(page.body)
        for heading in required:
            if heading not in present:
                findings.error(where, f"a {kind} page needs the section '## {heading}'")

        to_code = False  # a live link to a file of the repository that is not a wiki page
        for target in local_links(page):
            resolved = resolve(root, page, target)
            if not inside(root, resolved):
                findings.error(where, f"a link that leaves the repository: {target}")
            elif not resolved.exists():
                findings.error(where, f"dead link: {target}")
            elif not inside(wiki_root(root), resolved):
                to_code = True
        for link in link_targets(page.body)[1]:
            findings.error(where, f"a link the validator cannot read, so it cannot check it: {link}")
        for path in covered_paths(page):
            if not (root / path).exists():
                findings.error(where, f"'covers' names a path that does not exist: {path}")

        if kind in NEEDS_EVIDENCE:
            text = checks.without_blocks(page.body)
            if not (to_code or ISSUE_REFERENCE.search(checks.prose(page.body)) or COMMIT_REFERENCE.search(text)
                    or re.search(r"https?://\S+/(?:issues|pull|commit)/\S+", text)):
                findings.error(where, f"a {kind} page must point to its evidence: a path, a commit, an issue or a pull request")

        if kind == "decision":
            successor = page.field("superseded_by")
            if page.field("status") == "superseded":
                target = by_relative.get(successor)
                if target is None or target.field("type") != "decision":
                    findings.error(where, "a superseded decision needs 'superseded_by' with the path of the decision that replaces it")
                elif page.relative not in wiki_links(root, target):
                    findings.error(where, f"{successor} must link back to the decision it replaces")
            elif successor:
                findings.error(where, "'superseded_by' is set but the status is not 'superseded'")

        review_by = page.field("review_by")
        if review_by:
            try:
                due = datetime.date.fromisoformat(review_by)
            except ValueError:
                findings.error(where, f"'review_by' must be a date like 2026-01-31, found '{review_by}'")
            else:
                if due < today and page.field("status") not in RETIRED:
                    findings.notice(where, f"past its review date {review_by}: check the page against the code")

    index_path = wiki / "index.md"
    indexable = [page for page in pages if all(page.field(name) for name in REQUIRED_FIELDS) and page.field("type") in TYPES]
    current = factory.read_text(index_path) if index_path.is_file() else ""
    if current != render_index(indexable):
        absent = [page.relative for page in indexable if f"]({page.relative})" not in current]
        detail = f" Missing: {', '.join(absent)}." if absent else ""
        findings.error((WIKI / "index.md").as_posix(), f"the index is out of date.{detail} Run 'wiki.py index'.")

    log_path = wiki / "log.md"
    if log_path.is_file():
        for number, line in enumerate(factory.read_text(log_path).splitlines(), 1):
            if not line.startswith("- "):
                continue
            where = f"{(WIKI / 'log.md').as_posix()}:{number}"
            match = LOG_ENTRY.match(line)
            if not match:
                findings.error(where, "a log entry is '- YYYY-MM-DD: text [label](link)' and ends with the link")
            elif sentences(match.group(2)) > 3:
                findings.error(where, "a log entry has at most three sentences")

    if base:
        changed = changed_files(root, base)
        if changed is None:
            findings.notice(WIKI.as_posix(), f"could not compare with '{base}'; changed code paths were not checked")
        else:
            for page in pages:
                where = (WIKI / page.relative).as_posix()
                if where in changed:
                    continue
                touched = [
                    path for path in covered_paths(page)
                    if any(file == path.rstrip("/") or file.startswith(path.rstrip("/") + "/") for file in changed)
                ]
                if touched:
                    findings.notice(where, f"covers {', '.join(touched)}, which changed while the page did not: check that it is still true")
    return findings


# --- commands ---------------------------------------------------------------


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def command_init(root: Path) -> int:
    wiki = wiki_root(root)
    created = []
    for name, text in (("policy.md", POLICY), ("log.md", LOG)):
        if not (wiki / name).exists():
            write(wiki / name, text)
            created.append(name)
    command_index(root, check=False, quiet=True)
    print(f"created {', '.join(created)}" if created else "The wiki already exists.")
    return 0


def command_index(root: Path, check: bool, quiet: bool = False) -> int:
    wiki = wiki_root(root)
    if not wiki.is_dir():
        print("No wiki at docs/wiki.")
        return 0
    findings = Findings()
    pages = [p for p in load_pages(root, findings) if all(p.field(n) for n in REQUIRED_FIELDS) and p.field("type") in TYPES]
    text = render_index(pages)
    index_path = wiki / "index.md"
    current = factory.read_text(index_path) if index_path.is_file() else ""
    if current == text:
        if not quiet:
            print("The index is current.")
        return 0
    if check:
        print("error: the index is out of date. Run 'wiki.py index'.", file=sys.stderr)
        return 1
    write(index_path, text)
    if not quiet:
        print("wrote docs/wiki/index.md")
    return 0


def command_validate(root: Path, base: str | None) -> int:
    if not wiki_root(root).is_dir():
        print("No wiki at docs/wiki; nothing to validate.")
        return 0
    findings = validate(root, base)
    annotate = os.environ.get("GITHUB_ACTIONS") == "true"
    for level, items in (("notice", findings.notices), ("error", findings.errors)):
        for where, message in items:
            if annotate:
                file, _, line = where.partition(":")
                position = f"file={file}" + (f",line={line}" if line else "")
                print(f"::{level} {position}::{message}")
            stream = sys.stderr if level == "error" else sys.stdout
            print(f"{level}: {where}: {message}", file=stream)
    print(f"{len(findings.errors)} error(s), {len(findings.notices)} notice(s).")
    return 1 if findings.errors else 0


def command_log(root: Path, message: str, link: str, label: str | None) -> int:
    wiki = wiki_root(root)
    if not wiki.is_dir():
        print("error: no wiki at docs/wiki; run 'wiki.py init' first", file=sys.stderr)
        return 1
    message = " ".join(message.split())
    if sentences(message) > 3:
        print("error: a log entry has at most three sentences", file=sys.stderr)
        return 1
    if not label:
        label = link.rstrip("/").rsplit("/", 1)[-1] or link
    entry = f"- {datetime.date.today().isoformat()}: {message} [{label}]({link})"
    if not LOG_ENTRY.match(entry):
        print("error: the message or link is not usable in a log entry", file=sys.stderr)
        return 1
    path = wiki / "log.md"
    lines = (factory.read_text(path) if path.is_file() else LOG).splitlines()
    first = next((i for i, line in enumerate(lines) if line.startswith("- ")), len(lines))
    if first == len(lines) and lines and lines[-1].strip():
        lines.append("")
        first = len(lines)
    lines.insert(first, entry)
    write(path, "\n".join(lines) + "\n")
    print(entry)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Repository wiki: init, index, validate, log.")
    parser.add_argument("--root", type=Path, default=factory.default_root(), help="repository root")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="create docs/wiki with its policy, log and index")
    index = commands.add_parser("index", help="rebuild docs/wiki/index.md")
    index.add_argument("--check", action="store_true", help="fail when the index is out of date")
    check = commands.add_parser("validate", help="check structure, links, index, log and staleness")
    check.add_argument("--base", help="git ref to compare with, to notice changed code paths")
    log = commands.add_parser("log", help="prepend a log entry")
    log.add_argument("--message", required=True, help="at most three sentences")
    log.add_argument("--link", required=True, help="where to read more: a URL or a path")
    log.add_argument("--label", help="link text; default: the last part of the link")
    args = parser.parse_args(argv)
    if args.command == "init":
        return command_init(args.root)
    if args.command == "index":
        return command_index(args.root, args.check)
    if args.command == "validate":
        return command_validate(args.root, args.base)
    return command_log(args.root, args.message, args.link, args.label)


if __name__ == "__main__":
    sys.exit(main())
