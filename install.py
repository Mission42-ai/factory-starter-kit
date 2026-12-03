#!/usr/bin/env python3
"""Copy the factory starter kit into a project.

    python3 install.py /path/to/project          # install
    python3 install.py /path/to/project --check  # report only

Existing files are never overwritten. An existing AGENTS.md or CLAUDE.md is
extended, not replaced. Running it twice changes nothing the second time.
Standard library only, Python 3.9 or newer. No links are created, so it works
the same on macOS, Linux and Windows.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent
FACTORY = Path(".agents") / "factory"
BLOCK_START = "<!-- factory:start -->"
CLAUDE_IMPORT = "@AGENTS.md"


class InstallError(Exception):
    pass


def manifest_files(kit: Path) -> list[Path]:
    """Every file the manifest names, relative to the kit root."""
    manifest = json.loads((kit / FACTORY / "manifest.json").read_text(encoding="utf-8"))
    files: list[Path] = []
    for entry in manifest["copy"]:
        relative = Path(entry)
        if relative.is_absolute() or ".." in relative.parts:
            raise InstallError(f"manifest entry '{entry}' must stay inside the kit")
        source = kit / relative
        if source.is_file():
            files.append(relative)
        elif source.is_dir():
            files.extend(
                path.relative_to(kit)
                for path in sorted(source.rglob("*"))
                if path.is_file() and "__pycache__" not in path.parts
            )
        else:
            raise InstallError(f"manifest entry '{entry}' does not exist in the kit")
    return files


def same_content(first: Path, second: Path) -> bool:
    """Compare two text files, ignoring the line-ending style."""
    return first.read_bytes().replace(b"\r\n", b"\n") == second.read_bytes().replace(b"\r\n", b"\n")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def install(kit: Path, target: Path, check: bool = False) -> tuple[list[str], int]:
    """Install the kit into ``target``. Return report lines and the number of
    changes made, or still pending when ``check`` is set."""
    if not target.is_dir():
        raise InstallError(f"{target} is not a directory")
    if target.resolve() == kit.resolve():
        raise InstallError("the target is the kit itself")

    report: list[str] = []
    pending = 0
    verb = "would create" if check else "created"

    for relative in manifest_files(kit):
        destination = target / relative
        name = relative.as_posix()
        if not os.path.lexists(destination):
            pending += 1
            report.append(f"{verb} {name}")
            if not check:
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(kit / relative, destination)
        elif destination.is_file() and same_content(kit / relative, destination):
            report.append(f"unchanged {name}")
        else:
            report.append(f"kept {name} (differs from the kit; not overwritten)")

    block = (kit / FACTORY / "AGENTS.block.md").read_text(encoding="utf-8")
    agents = target / "AGENTS.md"
    if not os.path.lexists(agents):
        pending += 1
        report.append(f"{verb} AGENTS.md")
        if not check:
            write_text(agents, "# Agent instructions\n\n" + block)
    elif BLOCK_START in agents.read_text(encoding="utf-8"):
        report.append("unchanged AGENTS.md")
    else:
        pending += 1
        report.append("would extend AGENTS.md" if check else "extended AGENTS.md")
        if not check:
            write_text(agents, agents.read_text(encoding="utf-8").rstrip("\n") + "\n\n" + block)

    claude = target / "CLAUDE.md"
    if not os.path.lexists(claude):
        pending += 1
        report.append(f"{verb} CLAUDE.md")
        if not check:
            write_text(claude, CLAUDE_IMPORT + "\n")
    elif os.path.lexists(agents) and claude.resolve() == agents.resolve():
        report.append("unchanged CLAUDE.md (it is AGENTS.md)")
    elif CLAUDE_IMPORT in claude.read_text(encoding="utf-8").split():
        report.append("unchanged CLAUDE.md")
    else:
        pending += 1
        report.append("would extend CLAUDE.md" if check else "extended CLAUDE.md")
        if not check:
            write_text(claude, claude.read_text(encoding="utf-8").rstrip("\n") + "\n\n" + CLAUDE_IMPORT + "\n")

    return report, pending


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Copy the factory starter kit into a project.")
    parser.add_argument("target", type=Path, help="root directory of the project")
    parser.add_argument("--check", action="store_true", help="report what is missing and change nothing")
    args = parser.parse_args(argv)
    try:
        report, pending = install(KIT, args.target, check=args.check)
    except InstallError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print("\n".join(report))
    if args.check and pending:
        print(f"{pending} change(s) pending.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
