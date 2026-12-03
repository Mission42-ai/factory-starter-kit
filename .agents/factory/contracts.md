# Factory contracts

The formats that skills and checks share. Each is defined here once; every
other file links to this one instead of repeating it.

Post a comment, a description or an issue text from a file, for example
`gh issue comment 12 --body-file claim.md`. A text of several lines passed as
an argument depends on the shell's quoting, and a session with restricted
permissions may not be allowed to run it.

## Labels

| Label | Meaning |
|---|---|
| `program` | An issue with sub-issues. Only a program may hold time-based criteria. |
| `merge:auto` | The agent merges after a `pass` verdict and green checks. |
| `merge:human` | A human merges. |
| `needs-human` | The work waits for a human decision. Nothing starts it. |

The merge label is set on the issue, not on the pull request. An issue without
a merge label is `merge:human`. These changes are always
`merge:human`: data migrations and deletions; login, permissions and secrets;
payments; public interfaces; deployment and CI; skills, checks and `AGENTS.md`.
A reviewer may raise `merge:auto` to `merge:human`, never the reverse.

## Issue

An issue states intent, goal, scope, acceptance criteria, decisions and
assumptions. It does not prescribe a technical design.

- Acceptance criteria are checkboxes under a heading or bold label that
  contains "Acceptance criteria".
- A criterion is ticked only together with its evidence, stated in the pull
  request or in a comment.
- A time-based criterion starts with its due date and says how to verify it:
  `- [ ] (due 2026-01-31) No error in the service log for seven days.`
  Only a `program` issue may hold one.
- A program lists its parts as GitHub sub-issues. One sub-issue is one pull
  request. A part that needs another says `Depends on #12.`
- The steward checks a program's own criteria: a time-based one on its due
  date, any other once all sub-issues are closed. It ticks what it can
  prove and closes the program when every criterion is ticked.

## Pull request

The description closes exactly one issue with a closing keyword, for example
`Closes #12`, and states the evidence for each acceptance criterion. Its
branch starts with the issue number, for example `12-export-as-csv`, so that
a later session finds it.

## Checks

Every pull request carries three commit statuses on its head commit, written
by the `factory-checks` workflow:

| Status | Green when |
|---|---|
| `factory/links-issue` | The description closes exactly one issue, and the pull request goes into the default branch. |
| `factory/criteria` | That issue has acceptance criteria and none is open, except time-based ones on a program. |
| `factory/review-verdict` | The newest verdict judges the head commit and is a `pass`. |

The checks read a description and an issue as GitHub does: a closing keyword
or a checkbox inside code or an HTML comment does not count. Every checkbox
from the acceptance criteria label to the next heading of the same or a
higher level is a criterion, also under a sub-heading or a bold line. The
statuses are what count: GitHub may cancel a queued `factory-checks` run when
a newer one arrives, and the newer one judges the same pull request.

When a pull request is opened, edited or pushed to, the workflow of its own
branch judges it, so a branch that is older than the installation needs the
default branch merged in once. When a comment or an issue changes, the
workflow of the default branch judges it, so a change to the checks counts
for those events only after it is merged.
A red status says in its description what to do next. To judge a pull request
without waiting for the workflow, run
`python3 .agents/factory/scripts/checks.py <check> --pr <number>`, where
`<check>` is the part after `factory/`. Only a verdict written by someone with
write access to the repository, or by an app installed in it, counts.

The workflow also has a `wiki` job. In a pull request it runs
`python3 .agents/skills/wiki/scripts/wiki.py validate` on `docs/wiki` and
fails on an error, such as a dead link or an outdated index. A notice does
not fail it, and a project without a wiki passes.

## Review verdict

One comment on the pull request, written by a session that did not write the
change:

```text
<!-- factory:review-verdict -->
## Review verdict

Verdict: pass
Commit: 0123456789abcdef0123456789abcdef01234567
Round: 1

### Findings

- [blocking] [acceptance-gap] What is wrong. Evidence: where it shows.
- [note] [maintainability] What could be better. Evidence: where it shows.
```

`Verdict` is `pass` or `changes-required`. A `pass` has no `[blocking]`
finding. Without findings the section says `None.` Other remarks go above
`### Findings`; the list of findings ends the comment. A finding may wrap onto
further lines and ends at a blank line. A verdict counts only for
the commit it names; a new commit needs a new verdict. `Round` counts the
verdicts on this pull request. After round 3 without a `pass`, the issue gets
`needs-human`.

## Finding categories

| Category | Example |
|---|---|
| `acceptance-gap` | A criterion is ticked but the change does not satisfy it. |
| `correctness` | The code returns a wrong result for an empty list. |
| `missing-test` | A new failure path has no test. |
| `security` | A token is written to a log. |
| `data-safety` | A migration drops a column without a backup step. |
| `scope` | The change rewrites a module the issue did not mention. |
| `docs` | A decision from the issue is missing in the wiki. |
| `maintainability` | The same parsing logic now exists in two files. |
| `process` | A criterion was ticked without stated evidence. |

## Intervention note

Whenever a human corrects the course of a session, the session records it as
a comment on the issue or pull request. One sentence, paraphrased, never a
quote from the chat:

```text
<!-- factory:intervention -->
Intervention [scope]: The human asked to leave the export format unchanged.
```

The bracket holds a finding category.

## Claim

A session that works on an issue says so in a comment on that issue:

```text
<!-- factory:claim -->
Claim: implement until 2026-01-12T16:00:00Z
```

The role is `implement` or `review`. A claim holds back only sessions of its
own role: a review does not stop the implementing session, nor the other way
round. The time is UTC, at most one hour ahead, and is renewed with a new
comment. An open issue whose newest `implement` claim has expired, or that
has none, is not being worked on. A session that stops on purpose, for
example to wait for the human, ends its claim with a new claim comment whose
time is the current time. A session can also end without notice, so a claim
can outlive it: when the human says that the claiming session has stopped,
the next session takes over with a claim of its own.

## Steward summary

Each steward run adds one comment to the open issue titled `Factory log`,
which the steward creates when it is missing:

```text
<!-- factory:steward-summary -->
Steward 2026-01-12
Started: #14 (stalled), #15 (new)
Waiting for a free slot: #16
Waiting for the human: #9, which export format is binding
Due criteria: #3 "No error for seven days" ticked
Closed programs: none
```

A line without entries says `none`. The `Started` lines of today's summaries
are the record of what was already started today.

## Session prompts

A session is started with exactly one of these sentences and nothing else:

| Purpose | Prompt |
|---|---|
| Implement | `Use the implement skill on issue <issue URL>.` |
| Review | `Use the review skill on pull request <pull request URL>.` |
| Steward | `Use the steward skill.` |
| Dream | `Use the dream skill.` |

`python3 .agents/factory/scripts/factory.py prompt review <URL>` prints a
prompt with its address filled in; use its output unchanged.

The new session must not inherit the conversation of the one that starts it.
Start it from the repository root with the host's own means: a subagent that
receives only the prompt, or a new headless session such as
`claude -p "<prompt>"` or `codex exec "<prompt>"`. A session that cannot start
another one sets `needs-human` and says which prompt to run.

Sessions that run at the same time do not share a working tree. A session
that changes files works in a worktree of its own, made with
`git worktree add`, whenever another session may use the same clone, and
removes it when it stops.

## Session cap

`AGENTS.md` holds the line `Factory session cap: 2`. It is the largest number
of implement sessions that work at the same time. A steward run starts
sessions up to the cap, less the issues that hold a valid `implement` claim.

## Word budgets

`budgets.json` next to this file holds the largest word count of each skill's
`SKILL.md`, front matter excluded. `scripts/factory.py budget` reports
violations and exits non-zero. A skill without a budget is a violation.
