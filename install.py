#!/usr/bin/env python3
"""Copy the factory starter kit into a project.

    python3 install.py /path/to/project          # install
    python3 install.py /path/to/project --check  # report only

Existing files are never overwritten. An existing AGENTS.md or CLAUDE.md is
extended, not replaced. Running it twice changes nothing the second time.
Standard library only, Python 3.9 or newer.

``AGENTS.md`` and ``.agents`` are the source. Claude Code gets two symbolic
links to them: ``CLAUDE.md`` and ``.claude/skills``. Where the system refuses
to create a link, the installer says so and creates no copy.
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


LINK_HELP = (
    "On Windows, turn on Developer Mode, run 'git config --global core.symlinks true' "
    "and run the installer again."
)


def read_manifest(kit: Path) -> dict:
    return json.loads((kit / FACTORY / "manifest.json").read_text(encoding="utf-8"))


def manifest_links(kit: Path) -> dict[Path, str]:
    """The links the manifest names: where each one is, and its relative target."""
    links = {}
    for name, points_to in read_manifest(kit).get("link", {}).items():
        relative = Path(name)
        inside = Path(os.path.normpath(relative.parent / points_to))
        if relative.is_absolute() or ".." in relative.parts or inside.is_absolute() or ".." in inside.parts:
            raise InstallError(f"manifest link '{name}' must stay inside the project")
        links[relative] = points_to
    return links


def manifest_files(kit: Path) -> list[Path]:
    """Every file the manifest names, relative to the kit root."""
    files: list[Path] = []
    for entry in read_manifest(kit)["copy"]:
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


def leads_to(path: Path, wanted: Path) -> bool:
    """Whether the path exists and is the same file or directory as ``wanted``."""
    return path.exists() and wanted.exists() and os.path.samefile(path, wanted)


def install(kit: Path, target: Path, check: bool = False) -> tuple[list[str], int]:
    """Install the kit into ``target``. Return report lines and the number of
    changes made. When ``check`` is set, or when a link could not be created,
    the number counts what is still pending."""
    if not target.is_dir():
        raise InstallError(f"{target} is not a directory")
    if target.resolve() == kit.resolve():
        raise InstallError("the target is the kit itself")

    report: list[str] = []
    failed: list[str] = []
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

    for relative, points_to in manifest_links(kit).items():
        path = target / relative
        name = relative.as_posix()
        wanted = path.parent / points_to
        source = Path(os.path.normpath(relative.parent / points_to)).as_posix()
        if leads_to(path, wanted):
            report.append(f"unchanged {name} (it is {source})")
        elif not os.path.lexists(path):
            pending += 1
            if check:
                report.append(f"would link {name} -> {points_to}")
                continue
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                # A relative target, written with the separators of this system.
                os.symlink(str(Path(points_to)), path, target_is_directory=wanted.is_dir())
                report.append(f"linked {name} -> {points_to}")
            except (OSError, NotImplementedError) as error:
                failed.append(f"could not link {name} -> {points_to}: {error}. No copy was made. {LINK_HELP}")
        elif relative == Path("CLAUDE.md") and path.is_file():
            # The project's own file keeps its content and imports the source.
            if CLAUDE_IMPORT in path.read_text(encoding="utf-8").split():
                report.append("unchanged CLAUDE.md (a file of this project that imports AGENTS.md)")
            else:
                pending += 1
                report.append("would extend CLAUDE.md" if check else "extended CLAUDE.md")
                if not check:
                    write_text(path, path.read_text(encoding="utf-8").rstrip("\n") + "\n\n" + CLAUDE_IMPORT + "\n")
        else:
            report.append(
                f"kept {name} (it belongs to this project and is not a link to {points_to}). "
                f"Claude Code reads {name}: move what it holds to {source} and replace it with that link."
            )

    report.extend(failed)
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
    if any(line.startswith("could not link") for line in report):
        print("The installation is incomplete: a link is missing.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
