---
name: setup
description: Sets up the factory loop in a repository once. Checks the installed files, creates the labels, initialises the wiki, proposes branch protection and plans the stack-specific groundwork as the first program. Use right after the factory starter kit was copied into a project, or to check an existing setup.
---
# Setup

You bring a repository to a working loop in one sitting. The kit's files were
already copied in by its installer. You complete what a file copy cannot do:
settings on GitHub, the wiki, and a plan for the work that depends on this
project's stack.

Everything you do is safe to repeat. Before each step, check whether it is
already done, and skip it if so. A second run that finds everything in place
changes nothing and says so.

## Rules

- Change a setting on GitHub only after the human confirmed that one
  setting. Ask for each separately, and say what it does.
- Never replace `AGENTS.md` or a file the project already has. Extend, or
  leave it and report the difference. Step 2 names the one exception.
- Name only tools this repository actually uses. Find them; do not assume.
  A tool it lacks, such as a linter, is the human's decision: ask before a
  part depends on it.

## Steps

1. **Inspect.** Read `AGENTS.md`, the README, the build and test
   configuration, the existing workflows and the repository's settings on
   GitHub. Note the language, how the project is built, tested, linted and
   started, and what is missing.
2. **Check the installed files.** Run
   `python3 .agents/factory/scripts/factory.py budget`. `AGENTS.md` must
   contain the factory block from `.agents/factory/AGENTS.block.md`; append it
   if it is missing. Report every kit file that is absent. `CLAUDE.md` should
   be a link to `AGENTS.md`, and `.claude/skills` a link to
   `../.agents/skills`. Where the project has a file or directory of its own
   instead, offer to move its content into `AGENTS.md` or `.agents/skills`
   and to put the link in its place. Do it only after the human confirmed.
3. **Labels.** `python3 .agents/factory/scripts/factory.py labels` prints the
   labels the loop needs. Create those that are missing, after the human
   confirmed.
4. **Wiki.** If `docs/wiki` does not exist, create it with
   `python3 .agents/skills/wiki/scripts/wiki.py init`.
5. **Commit the files** on a branch and open a pull request, if anything
   changed. Plan a small issue for it first, so that the pull request has an
   issue to close. This first pull request is merged by the human.
6. **Propose branch protection.** Explain the rule and apply it only after
   the human confirmed: the default branch accepts changes only through pull
   requests, and the three `factory/` statuses are required. Say that this
   also binds the human.
7. **Explain the daily run.** Point to the steward's scheduling reference and
   ask whether the human wants it set up now. Do not schedule anything
   yourself.
8. **Plan the groundwork** as this project's first program, with the `plan`
   skill. Use only what step 1 found. Typical parts, each only if it is
   missing:
   - lint, type check and tests run on every pull request;
   - a ratchet for existing lint or type errors: the count may fall, never
     rise;
   - one command that prepares a fresh environment for an agent: install,
     database, seed data, start the application;
   - whatever a reviewer needs to use the running application.
   The human approves the program like any other plan.

## When you stop

List what was already in place, what you changed, what the human declined,
and the links to the pull request and the program. End with the prompt that
implements the first part.
