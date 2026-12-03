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

The installer copies plain files and creates no links. It never overwrites a
file that already exists, and it extends an existing `AGENTS.md` or
`CLAUDE.md` instead of replacing it. Run it with `--check` to see what it
would do. Commit the result in your project; from then on the files are yours
to change.

## What you get

| Path | Purpose |
|---|---|
| `.agents/factory/contracts.md` | The formats all skills and checks share: labels, issues, review verdicts, session prompts. |
| `.agents/factory/budgets.json` | The largest word count of each skill. |
| `.agents/factory/scripts/factory.py` | Checks the budgets, keeps the Claude Code stubs current, parses a review verdict. |
| `.agents/factory/scripts/checks.py`, `.github/workflows/factory-checks.yml` | Three checks on every pull request: it closes one issue, the issue's criteria are ticked, and a review passed for the newest commit. A fourth job validates the wiki. |
| `.agents/skills/wiki/scripts/wiki.py` | Creates the wiki in `docs/wiki`, builds its index, writes log entries and validates pages, links and staleness. |
| `.agents/factory/scripts/evidence.py`, `.agents/factory/dream-state.json` | Collects review findings and intervention notes for the dream, and remembers what earlier dream runs addressed. |
| `.agents/skills/` | The skills. Codex reads them here. |
| `.claude/skills/` | One short stub per skill, so that Claude Code finds the same skill. |
| `.github/ISSUE_TEMPLATE/` | Templates for an issue and for a program with sub-issues. |
| `AGENTS.md`, `CLAUDE.md` | A short block that tells every session where the loop's rules are. |

## Develop the kit

```bash
python3 -m unittest discover -s tests
python3 .agents/factory/scripts/factory.py budget
python3 .agents/factory/scripts/factory.py stubs --check
```

## Licence

[MIT](LICENSE)
