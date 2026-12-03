# Factory starter kit

A starter set of agent skills that gives a new GitHub project one closed
development loop:

1. Plan in issues, with acceptance criteria an agent can iterate against.
2. Implement one issue until its checks are green.
3. Review in a fresh session that sees only the pull request and its issue.
4. Merge by label: the agent merges low-risk changes, a human merges the rest.
5. A daily steward checks time-based criteria and resumes stalled work.
6. A daily dream turns recurring review findings and human corrections into
   one small improvement to a check, the wiki or a skill.

The skills are copied into your repository and belong to it. They work with
Claude Code and Codex and assume no particular stack.

## Status

Under construction, and untested outside its own repository. The shared
formats and the installer exist; the skills and checks are being added one
pull request at a time. The plan, its decisions and its acceptance criteria
are in the
[program issue](https://github.com/Mission42-ai/factory-starter-kit/issues/1).

## Install

You need Python 3.9 or newer and a clone of this repository.

```bash
python3 install.py /path/to/your/project
```

On Windows, use `python` instead of `python3`.

The installer copies plain files and creates two symbolic links. It never
overwrites a file that already exists, and it extends an existing `AGENTS.md`
or `CLAUDE.md` instead of replacing it. Run it with `--check` to see what it
would do. Commit the result in your project; from then on the files are yours
to change.

### One source, two links

`AGENTS.md` and `.agents/` are the source. Codex reads them directly. Claude
Code reads `CLAUDE.md` and `.claude/skills`, so the installer makes these two
links and nothing else in `.claude` is touched:

| Link | Points to |
|---|---|
| `CLAUDE.md` | `AGENTS.md` |
| `.claude/skills` | `../.agents/skills` |

If your project already has one of them, the installer leaves it alone:

- A `CLAUDE.md` of your own keeps its content and gets one line that imports
  `AGENTS.md`.
- A `.claude/skills` directory with skills of your own is kept, and Claude
  Code does not see the factory skills until you move your skills to
  `.agents/skills` and replace the directory with the link. The report says
  so.

The one thing it replaces is what an earlier version of this kit generated
there and what holds nothing of yours: a `CLAUDE.md` that is only the import
line, and a `.claude/skills` directory of nothing but pointer files marked
`<!-- factory:stub -->`.

**Windows.** Git and Python create symbolic links on Windows only with
Developer Mode turned on (or as administrator) and
`git config --global core.symlinks true`, set before you clone. Without that
the installer reports the links as pending and makes no copy, and a clone
holds two small text files instead of links. Codex is not affected; Claude
Code does not find the skills until the links exist.

## What you get

| Path | Purpose |
|---|---|
| `.agents/factory/contracts.md` | The formats all skills and checks share: labels, issues, review verdicts, session prompts. |
| `.agents/factory/budgets.json` | The largest word count of each skill. |
| `.agents/factory/scripts/factory.py` | Checks the budgets, prints the prompt that starts a session, parses a review verdict. |
| `.agents/factory/scripts/checks.py`, `.github/workflows/factory-checks.yml` | Three checks on every pull request: it closes one issue, the issue's criteria are ticked, and a review passed for the newest commit. A fourth job validates the wiki. |
| `.agents/skills/wiki/scripts/wiki.py` | Creates the wiki in `docs/wiki`, builds its index, writes log entries and validates pages, links and staleness. |
| `.agents/factory/scripts/evidence.py`, `.agents/factory/dream-state.json` | Collects review findings and intervention notes for the dream, and remembers what earlier dream runs addressed. |
| `.agents/skills/` | The skills. Codex reads them here. |
| `.claude/skills` | A link to `.agents/skills`, so that Claude Code finds the same skills. |
| `.github/ISSUE_TEMPLATE/` | Templates for an issue and for a program with sub-issues. |
| `AGENTS.md` | A short block that tells every session where the loop's rules are. `CLAUDE.md` is a link to it. |

## Develop the kit

```bash
python3 -m unittest discover -s tests
python3 .agents/factory/scripts/factory.py budget
```

## Licence

[MIT](LICENSE)
