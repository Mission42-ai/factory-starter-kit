import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from helpers import KIT, factory, installer, skill_text, write


class InstallTest(unittest.TestCase):
    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.target = Path(self._directory.name) / "project"
        self.target.mkdir()

    def install(self, check: bool = False, kit: Path = KIT):
        return installer.install(kit, self.target, check=check)

    def read(self, relative: str) -> str:
        return (self.target / relative).read_text(encoding="utf-8")

    def test_empty_project_receives_every_manifest_file(self):
        _, changes = self.install()
        files = installer.manifest_files(KIT)
        self.assertGreater(len(files), 5)
        for relative in files:
            self.assertTrue((self.target / relative).is_file(), relative)
        self.assertEqual(changes, len(files) + 2)
        self.assertIn("<!-- factory:start -->", self.read("AGENTS.md"))
        self.assertEqual(self.read("CLAUDE.md"), "@AGENTS.md\n")

    def test_nothing_installed_is_a_link(self):
        self.install()
        for directory, _, names in os.walk(self.target):
            for name in names:
                self.assertFalse((Path(directory) / name).is_symlink(), name)

    def test_second_run_changes_nothing(self):
        self.install()
        before = {p: p.read_bytes() for p in self.target.rglob("*") if p.is_file()}
        report, changes = self.install()
        self.assertEqual(changes, 0)
        self.assertTrue(all(line.startswith("unchanged") for line in report), report)
        self.assertEqual(before, {p: p.read_bytes() for p in self.target.rglob("*") if p.is_file()})

    def test_installed_scripts_run_in_the_project(self):
        self.install()
        script = self.target / ".agents/factory/scripts/factory.py"
        self.assertEqual(factory.main(["--root", str(self.target), "budget"]), 0)
        self.assertTrue(script.is_file())

    def test_existing_agents_file_is_extended_once(self):
        write(self.target / "AGENTS.md", "# Our rules\n\nUse tabs.\n")
        self.install()
        self.install()
        text = self.read("AGENTS.md")
        self.assertTrue(text.startswith("# Our rules\n\nUse tabs.\n\n<!-- factory:start -->"))
        self.assertEqual(text.count("<!-- factory:start -->"), 1)

    def test_existing_claude_file_is_extended_once(self):
        write(self.target / "CLAUDE.md", "Be brief.\n")
        self.install()
        self.install()
        self.assertEqual(self.read("CLAUDE.md"), "Be brief.\n\n@AGENTS.md\n")

    def test_existing_file_is_never_overwritten(self):
        own = write(self.target / ".agents/factory/contracts.md", "Our own contracts.\n")
        report, _ = self.install()
        self.assertEqual(own.read_text(encoding="utf-8"), "Our own contracts.\n")
        self.assertIn("kept .agents/factory/contracts.md (differs from the kit; not overwritten)", report)

    def test_line_ending_style_alone_is_not_a_difference(self):
        self.install()
        contracts = self.target / ".agents/factory/contracts.md"
        contracts.write_bytes(contracts.read_bytes().replace(b"\n", b"\r\n"))
        report, changes = self.install()
        self.assertEqual(changes, 0)
        self.assertIn("unchanged .agents/factory/contracts.md", report)

    def test_check_reports_and_changes_nothing(self):
        report, pending = self.install(check=True)
        self.assertGreater(pending, 0)
        self.assertEqual(list(self.target.iterdir()), [])
        self.assertTrue(all(line.startswith("would create") for line in report), report)
        self.assertEqual(installer.main([str(self.target), "--check"]), 1)
        self.install()
        self.assertEqual(installer.main([str(self.target), "--check"]), 0)

    def test_a_missing_target_and_the_kit_itself_are_refused(self):
        self.assertEqual(installer.main([str(self.target / "absent")]), 2)
        self.assertEqual(installer.main([str(KIT)]), 2)

    def test_skills_and_their_stubs_are_installed_as_plain_files(self):
        """The same path a real skill takes: canonical file plus Claude Code stub."""
        kit = Path(self._directory.name) / "kit"
        shutil.copytree(KIT, kit, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        write(kit / ".agents/skills/hello/SKILL.md", skill_text("hello", 5))
        factory.write_stubs(kit)
        manifest = kit / ".agents/factory/manifest.json"
        entries = json.loads(manifest.read_text(encoding="utf-8"))
        entries["copy"] = sorted(set(entries["copy"]) | {".agents/skills", ".claude/skills"})
        write(manifest, json.dumps(entries))
        self.install(kit=kit)
        self.assertEqual(self.read(".agents/skills/hello/SKILL.md"), skill_text("hello", 5))
        self.assertFalse((self.target / ".claude/skills/hello/SKILL.md").is_symlink())
        self.assertEqual(factory.check_stubs(self.target), [])


if __name__ == "__main__":
    unittest.main()
