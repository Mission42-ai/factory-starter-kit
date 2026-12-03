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

The skills are copied into your repository and belong to it. They are written
for Claude Code and Codex and assume no particular stack. So far they have
run only in Claude Code.

## Status

All seven skills, the shared formats, the checks and the installer are in
place. No project outside this repository has used the kit yet. Treat it as a
first version that has been tried by its authors only.

What the trials covered and what they left out is listed
[below](#what-the-trials-covered), and one run of the whole loop is recorded
in [docs/full-run.md](docs/full-run.md). The plan, its decisions and its
acceptance criteria are in the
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

### First steps

Open a session in your project and start the setup with the prompt
`Use the setup skill.` It creates the labels, the wiki and a first pull
request with the copied files, asks before every setting it changes on
GitHub, and plans the work that depends on your stack. After that, plan with
`Use the plan skill.` and let the steward run once a day; how to schedule it
is in `.agents/skills/steward/references/scheduling.md`.

The machine that runs the sessions needs your project's toolchain. A session
that cannot run the tests asks you to.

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

## The skills

| Skill | What a session does with it |
|---|---|
| `setup` | Prepares a repository for the loop, once. |
| `plan` | Interviews you and writes an issue, or a program with sub-issues, that you approve. |
| `implement` | Takes one issue to a reviewed pull request and merges it if the label allows. |
| `review` | Judges one pull request against its issue in a fresh session and posts a verdict. |
| `wiki` | Records decisions and what the code cannot say for itself in `docs/wiki`. |
| `steward` | Runs daily: checks due criteria, closes finished programs, resumes stalled work, starts the next issue and the dream. |
| `dream` | Runs daily: reads review findings and your corrections and proposes at most one improvement. |

Each session starts from one fixed prompt, `Use the <skill> skill.`, with the
address of the issue or pull request where it needs one. The exact wording is
in the contracts.

## What you get

| Path | Purpose |
|---|---|
| `.agents/factory/contracts.md` | The formats all skills and checks share: labels, issues, review verdicts, session prompts. |
| `.agents/factory/budgets.json` | The largest word count of each skill. |
| `.agents/factory/scripts/factory.py` | Checks the budgets, prints the prompt that starts a session, lists the labels, parses a review verdict. |
| `.agents/factory/scripts/checks.py`, `.github/workflows/factory-checks.yml` | Three checks on every pull request: it closes one issue, the issue's criteria are ticked, and a review passed for the newest commit. A fourth job validates the wiki. |
| `.agents/skills/wiki/scripts/wiki.py` | Creates the wiki in `docs/wiki`, builds its index, writes log entries and validates pages, links and staleness. |
| `.agents/factory/scripts/evidence.py`, `.agents/factory/dream-state.json` | Collects review findings and intervention notes for the dream, and remembers what earlier dream runs addressed. |
| `.agents/skills/` | The skills. Codex reads them here. |
| `.claude/skills` | A link to `.agents/skills`, so that Claude Code finds the same skills. |
| `.github/ISSUE_TEMPLATE/` | Templates for an issue and for a program with sub-issues. |
| `AGENTS.md` | A short block that tells every session where the loop's rules are. `CLAUDE.md` is a link to it. |

## What the trials covered

Every session in the trials was a headless Claude Code session started with
the fixed prompt of its skill. One person answered as the human.

| Part | Exercised | Where |
|---|---|---|
| Installer | A fresh install into a project with its own `AGENTS.md`; a second run that changes nothing | Unit tests on Linux, macOS and Windows; one scratch repository |
| `setup` | Labels, wiki, first pull request, branch protection, first program; each setting confirmed or declined; a second run that changes nothing | Two scratch repositories, Node and Python |
| `plan` | An interview, an approved program with sub-issues, single issues | Scratch repositories; the issues of this repository follow the same format |
| `implement` | Issue to merged pull request; escalation with `needs-human`; resuming after the human answered; resuming a pull request that got a commit after its review | Scratch repositories |
| `review` | Fresh sessions that saw only the pull request and its issue; rounds with blocking findings, fixes and a new round | Every pull request of this repository from the review skill onward; scratch repositories |
| Merge by label | An agent merge with `merge:auto`, human merges with `merge:human` | Scratch repositories |
| Start checks | A pull request without an issue, with unticked criteria, without a verdict, with a verdict for an older commit; as required checks under branch protection | This repository; scratch repositories |
| `wiki` | Decision and topic pages, a superseded decision, the validator as a job | Scratch repositories |
| `steward` | Due criteria ticked with evidence or left open, stalled work resumed, the next sub-issue started, the session cap, a finished program closed, the dream started once a day | Scratch repositories |
| `dream` | Runs without a pattern, a check for a pattern a script can detect, a wiki page for missing knowledge, an injected instruction that was not followed | One scratch repository |

### Not exercised

- **Codex.** No skill has run in a Codex session. The skills avoid anything
  specific to one tool, but that is untested.
- **A scheduled run with work to do, and a later day.** One steward run was
  started by a schedule, a launch agent on macOS, and found nothing to start.
  Every run that started sessions was started by hand with the steward
  prompt, and no run happened on a later day than the one before.
- **Sessions started as new processes.** The steward and the implement
  sessions started their follow-up sessions as subagents that received only
  the fixed prompt.
- **Escalation after three review rounds.** No trial pull request needed a
  fourth round.
- **The skill rung of the dream,** a dream pull request that the human
  declined, and a dream run after one of its pull requests was merged.
- **A project with a database, a dev server or existing lint errors.** Both
  scratch projects are small libraries.
- **Windows without link support.** The tests create the two links on
  Windows runners. Nobody has installed the kit on a Windows machine where
  links are not allowed.
- **Moving a project's own Claude Code files.** The setup offers to move a
  project's own `CLAUDE.md` content and skills and to put the links in their
  place. That offer was added after the trials.
- **Updating.** The installer cannot update files it copied earlier. In the
  full run they were updated by hand, see
  [#25](https://github.com/Mission42-ai/factory-starter-kit/issues/25).
- **More than one human.** The kit assumes a single builder.

## Develop the kit

```bash
python3 -W error -m unittest discover -s tests
python3 .agents/factory/scripts/factory.py budget
```

## Licence

[MIT](LICENSE)
