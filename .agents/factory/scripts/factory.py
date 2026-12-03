#!/usr/bin/env python3
"""Factory helper: word budgets, session prompts and review verdicts.

Standard library only, Python 3.9 or newer. The formats this script reads are
defined in ``.agents/factory/contracts.md``; the script reads the tables there
instead of keeping its own copy.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

VERDICT_MARKER = "<!-- factory:review-verdict -->"
SKILLS_DIR = Path(".agents") / "skills"
FACTORY_DIR = Path(".agents") / "factory"
DESCRIPTION_LIMIT = 1024


class FactoryError(Exception):
    """A file does not follow a factory contract."""


def default_root() -> Path:
    """The repository that holds this script."""
    return Path(__file__).resolve().parents[3]


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


# --- skills ---------------------------------------------------------------


class Skill:
    def __init__(self, name: str, description: str, body: str):
        self.name = name
        self.description = description
        self.body = body

    @property
    def words(self) -> int:
        return len(self.body.split())


def split_front_matter(text: str, source: str) -> tuple[dict[str, str], str]:
    """Return the top-level ``key: value`` pairs of the front matter and the body."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise FactoryError(f"{source}: the file must start with a '---' front matter line")
    for end in range(1, len(lines)):
        if lines[end].strip() == "---":
            break
    else:
        raise FactoryError(f"{source}: the front matter is not closed with '---'")
    meta: dict[str, str] = {}
    key = None
    for line in lines[1:end]:
        match = re.match(r"^([A-Za-z][A-Za-z0-9_-]*):\s*(.*)$", line)
        if match:
            key = match.group(1)
            meta[key] = match.group(2).strip()
        elif key and line.strip() and line[0] in " \t":
            # A value that continues on indented lines keeps its line breaks,
            # so that a caller can tell it from a one-line value.
            meta[key] += "\n" + line.strip()
    return meta, "\n".join(lines[end + 1 :])


def unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def read_skills(root: Path) -> list[Skill]:
    """Every ``.agents/skills/<name>/SKILL.md`` below ``root``, sorted by name."""
    skills_dir = root / SKILLS_DIR
    if not skills_dir.is_dir():
        return []
    skills = []
    for path in sorted(skills_dir.glob("*/SKILL.md")):
        source = path.relative_to(root).as_posix()
        meta, body = split_front_matter(read_text(path), source)
        name = unquote(meta.get("name", ""))
        raw_description = meta.get("description", "")
        description = unquote(raw_description)
        if name != path.parent.name:
            raise FactoryError(f"{source}: 'name' must be '{path.parent.name}', found '{name}'")
        if not description or "\n" in raw_description or raw_description[0] in ">|":
            raise FactoryError(f"{source}: 'description' must be one non-empty line")
        if len(description) > DESCRIPTION_LIMIT:
            raise FactoryError(f"{source}: 'description' is longer than {DESCRIPTION_LIMIT} characters")
        skills.append(Skill(name, description, body))
    return skills


# --- word budgets ---------------------------------------------------------


def check_budgets(root: Path) -> tuple[list[str], list[str]]:
    """Return report lines and problems for the word budget of every skill."""
    budget_path = root / FACTORY_DIR / "budgets.json"
    try:
        budgets = json.loads(read_text(budget_path))
    except (OSError, ValueError) as error:
        raise FactoryError(f"cannot read {budget_path}: {error}")
    lines, problems = [], []
    for skill in read_skills(root):
        budget = budgets.get(skill.name)
        if not isinstance(budget, int) or isinstance(budget, bool):
            problems.append(f"{skill.name}: no word budget in {FACTORY_DIR.as_posix()}/budgets.json")
            continue
        state = "ok  " if skill.words <= budget else "OVER"
        lines.append(f"{state} {skill.name}: {skill.words} of {budget} words")
        if skill.words > budget:
            problems.append(f"{skill.name}: {skill.words} words, budget is {budget}")
    return lines, problems


# --- contracts ------------------------------------------------------------


def read_table(contracts: str, heading: str) -> list[list[str]]:
    """Return the body rows of the first table below ``## <heading>``."""
    lines = contracts.splitlines()
    try:
        start = lines.index(f"## {heading}")
    except ValueError:
        raise FactoryError(f"contracts.md has no '## {heading}' section")
    rows = []
    for line in lines[start + 1 :]:
        if line.startswith("## "):
            break
        if line.startswith("|"):
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    if len(rows) < 3:
        raise FactoryError(f"contracts.md has no table below '## {heading}'")
    return rows[2:]


def session_prompt(root: Path, purpose: str, address: str | None) -> str:
    """The fixed prompt for a purpose, with its address filled in."""
    contracts = read_text(root / FACTORY_DIR / "contracts.md")
    prompts = {row[0].lower(): row[1].strip("`") for row in read_table(contracts, "Session prompts")}
    if purpose not in prompts:
        raise FactoryError(f"no session prompt for '{purpose}'; known: {', '.join(sorted(prompts))}")
    prompt = prompts[purpose]
    placeholders = re.findall(r"<[^>]+>", prompt)
    if placeholders and not address:
        raise FactoryError(f"the {purpose} prompt needs the {placeholders[0].strip('<>')}")
    if address and not placeholders:
        raise FactoryError(f"the {purpose} prompt takes no address")
    return prompt.replace(placeholders[0], address) if placeholders else prompt


def labels(root: Path) -> list[dict[str, str]]:
    """The labels of the loop, with the meaning from the contracts as description."""
    contracts = read_text(root / FACTORY_DIR / "contracts.md")
    return [{"name": row[0].strip("`"), "description": row[1][:100]} for row in read_table(contracts, "Labels")]


def finding_categories(root: Path) -> list[str]:
    contracts = read_text(root / FACTORY_DIR / "contracts.md")
    return [row[0].strip("`") for row in read_table(contracts, "Finding categories")]


# --- review verdict -------------------------------------------------------

FINDING = re.compile(r"^- \[([a-z-]+)\] \[([a-z-]+)\] (.+)$")


def parse_verdict(text: str, categories: list[str]) -> dict:
    """Parse a review verdict comment. Raise FactoryError when it is malformed."""
    lines = [line.rstrip() for line in text.splitlines()]
    if VERDICT_MARKER not in [line.strip() for line in lines]:
        raise FactoryError(f"the comment has no '{VERDICT_MARKER}' line")

    def field(name: str, pattern: str) -> str:
        found = [line for line in lines if line.startswith(f"{name}:")]
        if len(found) != 1:
            raise FactoryError(f"expected exactly one '{name}:' line, found {len(found)}")
        value = found[0][len(name) + 1 :].strip()
        if not re.fullmatch(pattern, value):
            raise FactoryError(f"'{name}: {value}' is not valid")
        return value

    verdict = field("Verdict", r"pass|changes-required")
    commit = field("Commit", r"[0-9a-f]{40}")
    review_round = int(field("Round", r"[1-9][0-9]*"))

    if "### Findings" not in lines:
        raise FactoryError("the comment has no '### Findings' section")
    findings: list[dict[str, str]] = []
    none_stated = False
    open_finding = False  # the previous line belongs to a finding
    for line in lines[lines.index("### Findings") + 1 :]:
        if line.startswith("#"):
            break
        if line.strip() == "None.":
            none_stated = True
            open_finding = False
        elif line.startswith("- "):
            match = FINDING.match(line)
            if not match:
                raise FactoryError(f"finding is not '- [severity] [category] text': {line}")
            severity, category, body = match.groups()
            if severity not in ("blocking", "note"):
                raise FactoryError(f"unknown severity '{severity}'")
            if category not in categories:
                raise FactoryError(f"unknown finding category '{category}'")
            findings.append({"severity": severity, "category": category, "text": body})
            open_finding = True
        elif line.strip() and open_finding:
            # A wrapped line continues the finding, indented or not.
            findings[-1]["text"] += " " + line.strip()
        else:
            # A blank line ends the finding. Text after it, such as a closing
            # summary, is not part of any finding.
            open_finding = False
    if not findings and not none_stated:
        raise FactoryError("the findings section must list findings or say 'None.'")
    if findings and none_stated:
        raise FactoryError("the findings section says 'None.' and lists findings")
    blocking = sum(1 for finding in findings if finding["severity"] == "blocking")
    if verdict == "pass" and blocking:
        raise FactoryError("a 'pass' verdict must not have a blocking finding")
    if verdict == "changes-required" and not blocking:
        raise FactoryError("a 'changes-required' verdict needs a blocking finding")
    return {"verdict": verdict, "commit": commit, "round": review_round, "findings": findings}


# --- command line ---------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=default_root(), help="repository root")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("budget", help="check every skill against its word budget")
    prompt = commands.add_parser("prompt", help="print the fixed prompt that starts a session")
    prompt.add_argument("purpose", help="implement, review, steward or dream")
    prompt.add_argument("address", nargs="?", help="URL of the issue or pull request, where the prompt names one")
    commands.add_parser("labels", help="print the labels the loop needs as JSON")
    verdict = commands.add_parser("verdict", help="parse a review verdict comment into JSON")
    verdict.add_argument("file", nargs="?", help="file with the comment text; standard input if omitted")
    args = parser.parse_args(argv)

    try:
        if args.command == "budget":
            lines, problems = check_budgets(args.root)
            print("\n".join(lines) if lines else "No skills found.")
        elif args.command == "prompt":
            print(session_prompt(args.root, args.purpose.lower(), args.address))
            problems = []
        elif args.command == "labels":
            print(json.dumps(labels(args.root), indent=2))
            problems = []
        else:
            text = read_text(Path(args.file)) if args.file else sys.stdin.read()
            print(json.dumps(parse_verdict(text, finding_categories(args.root)), indent=2))
            problems = []
    except FactoryError as error:
        problems = [str(error)]
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
