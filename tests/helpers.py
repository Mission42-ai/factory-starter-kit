"""Shared helpers for the kit's tests."""
from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent


def load(name: str, relative: str):
    """Import a script of the kit by path."""
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, KIT / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


factory = load("factory", ".agents/factory/scripts/factory.py")
installer = load("installer", "install.py")


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    return path


def skill_text(name: str, words: int, description: str = "Says hello. Use when asked to greet.") -> str:
    body = " ".join(["word"] * words)
    return f"---\nname: {name}\ndescription: {description}\n---\n{body}\n"


def project_with_factory(root: Path) -> Path:
    """A directory that holds a copy of the kit's `.agents/factory` and no skills."""
    shutil.copytree(KIT / ".agents" / "factory", root / ".agents" / "factory",
                    ignore=shutil.ignore_patterns("__pycache__"))
    return root
