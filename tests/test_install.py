import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from helpers import KIT, can_link, factory, installer, skill_text, write

LINKS = {"CLAUDE.md": "AGENTS.md", ".claude/skills": "../.agents/skills"}
STUB = installer.STUB_MARKER
needs_links = unittest.skipUnless(can_link(), "this system does not let the tests create a symbolic link")


def refuse(*args, **kwargs):
    raise OSError("a required privilege is not held")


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
        self.assertEqual(changes, len(files) + 1 + len(LINKS))
        self.assertIn("<!-- factory:start -->", self.read("AGENTS.md"))

    @needs_links
    def test_claude_code_gets_two_relative_links_and_nothing_else_is_a_link(self):
        report, _ = self.install()
        for name, points_to in LINKS.items():
            self.assertIn(f"linked {name} -> {points_to}", report)
            self.assertEqual(Path(os.readlink(self.target / name)).as_posix(), points_to)
        self.assertFalse((self.target / ".claude").is_symlink())
        self.assertEqual(self.read("CLAUDE.md"), self.read("AGENTS.md"))
        self.assertEqual(self.read(".claude/skills/plan/SKILL.md"), self.read(".agents/skills/plan/SKILL.md"))
        links = [Path(directory, name).relative_to(self.target).as_posix()
                 for directory, directories, names in os.walk(self.target)
                 for name in directories + names if Path(directory, name).is_symlink()]
        self.assertEqual(sorted(links), sorted(LINKS))

    @needs_links
    def test_the_links_survive_a_move_of_the_project(self):
        self.install()
        moved = self.target.rename(self.target.with_name("moved"))
        self.assertIn("<!-- factory:start -->", (moved / "CLAUDE.md").read_text(encoding="utf-8"))
        self.assertTrue((moved / ".claude/skills/plan/SKILL.md").is_file())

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

    def test_existing_claude_file_keeps_its_content_and_imports_the_source_once(self):
        write(self.target / "CLAUDE.md", "Be brief.\n")
        self.assertIn("extended CLAUDE.md", self.install()[0])
        report, changes = self.install()
        self.assertFalse((self.target / "CLAUDE.md").is_symlink())
        self.assertEqual(self.read("CLAUDE.md"), "Be brief.\n\n@AGENTS.md\n")
        self.assertIn("unchanged CLAUDE.md (a file of this project that imports AGENTS.md)", report)
        self.assertEqual(changes, 0)

    @needs_links
    def test_a_project_whose_agents_file_is_a_link_to_its_claude_file_keeps_that(self):
        write(self.target / "CLAUDE.md", "Be brief.\n")
        os.symlink("CLAUDE.md", self.target / "AGENTS.md")
        report, _ = self.install()
        self.assertTrue((self.target / "AGENTS.md").is_symlink())
        self.assertFalse((self.target / "CLAUDE.md").is_symlink())
        self.assertEqual(self.read("CLAUDE.md").count("<!-- factory:start -->"), 1)
        self.assertIn("unchanged CLAUDE.md (it is AGENTS.md)", report)

    def test_existing_claude_skills_directory_is_kept_and_the_report_says_what_to_do(self):
        own = write(self.target / ".claude/skills/own/SKILL.md", skill_text("own", 5))
        for _ in range(2):
            report, _ = self.install()
        kept = [line for line in report if line.startswith("kept .claude/skills")]
        self.assertEqual(len(kept), 1, report)
        self.assertIn("Move this project's own skills to .agents/skills", kept[0])
        self.assertFalse((self.target / ".claude/skills").is_symlink())
        self.assertEqual(own.read_text(encoding="utf-8"), skill_text("own", 5))
        self.assertEqual(sorted(p.name for p in (self.target / ".claude/skills").iterdir()), ["own"])
        self.assertEqual(self.install()[1], 0)

    def test_a_refused_link_is_reported_as_pending_and_no_copy_is_made(self):
        with mock.patch.object(installer.os, "symlink", refuse):
            report, pending = self.install()
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = installer.main([str(self.target)])
        refused = [line for line in report if line.startswith("could not link")]
        self.assertEqual(len(refused), len(LINKS), report)
        for line in refused:
            self.assertIn("a required privilege is not held", line)
            self.assertIn("No copy was made", line)
            self.assertIn("Developer Mode", line)
        self.assertEqual(pending, len(installer.manifest_files(KIT)) + 1 + len(LINKS))
        self.assertFalse(os.path.lexists(self.target / "CLAUDE.md"))
        self.assertFalse(os.path.lexists(self.target / ".claude/skills"))
        self.assertEqual(code, 1)
        self.assertIn("incomplete", err.getvalue())
        self.assertEqual(installer.main([str(self.target), "--check"]), 1)

    @needs_links
    def test_a_run_after_a_refused_link_creates_it(self):
        with mock.patch.object(installer.os, "symlink", refuse):
            self.install()
        report, changes = self.install()
        self.assertEqual(changes, len(LINKS))
        self.assertTrue((self.target / ".claude/skills").is_symlink())

    def earlier_install(self) -> None:
        """What a version of the kit before the links left: an import file and one pointer file per skill."""
        write(self.target / "CLAUDE.md", "@AGENTS.md\n")
        for name in ("plan", "review"):
            write(self.target / ".claude/skills" / name / "SKILL.md",
                  f"---\nname: {name}\ndescription: Old.\n---\n{STUB}\nRead `.agents/skills/{name}/SKILL.md`.\n")

    @needs_links
    def test_what_an_earlier_version_of_the_kit_left_is_replaced_by_the_links(self):
        self.earlier_install()
        self.assertEqual(self.install(check=True)[0][-2:], [
            "would have replaced CLAUDE.md, left by an earlier version of the kit, with a link -> AGENTS.md",
            "would have replaced .claude/skills, left by an earlier version of the kit, with a link -> ../.agents/skills",
        ])
        self.assertFalse((self.target / "CLAUDE.md").is_symlink())
        report, _ = self.install()
        self.assertIn("replaced .claude/skills, left by an earlier version of the kit, with a link -> ../.agents/skills", report)
        for name, points_to in LINKS.items():
            self.assertEqual(Path(os.readlink(self.target / name)).as_posix(), points_to)
        # The real skill is what Claude Code reads now, not a pointer to it.
        self.assertNotIn(STUB, self.read(".claude/skills/review/SKILL.md"))
        self.assertEqual(self.read(".claude/skills/review/SKILL.md"), (KIT / ".agents/skills/review/SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual(sorted(p.name for p in (self.target / ".claude").iterdir()), ["skills"])
        self.assertEqual(self.install()[1], 0)

    def test_pointer_files_next_to_a_skill_of_the_project_are_kept_with_a_warning(self):
        self.earlier_install()
        own = write(self.target / ".claude/skills/own/SKILL.md", skill_text("own", 5))
        report, _ = self.install()
        kept = [line for line in report if line.startswith("kept .claude/skills")]
        self.assertEqual(len(kept), 1, report)
        self.assertIn("delete it, never move it", kept[0])
        self.assertTrue(own.is_file())
        self.assertIn(STUB, self.read(".claude/skills/review/SKILL.md"))
        self.assertNotIn(STUB, self.read(".agents/skills/review/SKILL.md"))

    def test_a_refused_link_leaves_what_an_earlier_version_left(self):
        self.earlier_install()
        with mock.patch.object(installer.os, "symlink", refuse):
            report, _ = self.install()
        self.assertEqual(sum(line.startswith("could not link") for line in report), len(LINKS))
        self.assertEqual(self.read("CLAUDE.md"), "@AGENTS.md\n")
        self.assertIn(STUB, self.read(".claude/skills/review/SKILL.md"))
        self.assertEqual(sorted(p.name for p in (self.target / ".claude").iterdir()), ["skills"])

    @needs_links
    def test_an_empty_claude_skills_directory_becomes_the_link(self):
        (self.target / ".claude/skills").mkdir(parents=True)
        self.install()
        self.assertTrue((self.target / ".claude/skills").is_symlink())

    def test_a_manifest_link_must_stay_inside_the_project(self):
        for name, points_to in (("../CLAUDE.md", "AGENTS.md"), ("CLAUDE.md", "../AGENTS.md"), (".claude/skills", "../../skills")):
            kit = Path(tempfile.mkdtemp(dir=self._directory.name))
            write(kit / ".agents/factory/manifest.json", json.dumps({"copy": [], "link": {name: points_to}}))
            with self.assertRaises(installer.InstallError, msg=(name, points_to)):
                installer.manifest_links(kit)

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
        self.assertTrue(all(line.startswith(("would create", "would have linked")) for line in report), report)
        self.assertEqual(sum(line.startswith("would have linked") for line in report), len(LINKS))
        self.assertEqual(installer.main([str(self.target), "--check"]), 1)
        self.install()
        self.assertEqual(installer.main([str(self.target), "--check"]), 0)

    def test_a_missing_target_and_the_kit_itself_are_refused(self):
        self.assertEqual(installer.main([str(self.target / "absent")]), 2)
        self.assertEqual(installer.main([str(KIT)]), 2)

    def test_a_new_skill_of_the_kit_is_installed_and_visible_to_claude_code(self):
        kit = Path(self._directory.name) / "kit"
        shutil.copytree(KIT / ".agents", kit / ".agents", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(KIT / ".github", kit / ".github")
        write(kit / ".agents/skills/hello/SKILL.md", skill_text("hello", 5))
        self.install(kit=kit)
        self.assertEqual(self.read(".agents/skills/hello/SKILL.md"), skill_text("hello", 5))
        if can_link():
            self.assertEqual(self.read(".claude/skills/hello/SKILL.md"), skill_text("hello", 5))


if __name__ == "__main__":
    unittest.main()
