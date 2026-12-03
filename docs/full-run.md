# Record of the full run

This is the record of one run of the whole loop in a private scratch
repository, made on 2026-12-03 while the kit was built. It lists what started
each step and every point where the human had to act.

The project is a small Node library without dependencies: one module, tests
with the built-in test runner, and an `AGENTS.md` of its own. Every session
was a headless Claude Code session on Opus, started with the fixed prompt of
its skill. One of the kit's authors answered as the human. Numbers such as #4
are issues and pull requests of the scratch repository.

## First pass

The repository held the kit as it was before the steward and setup pull
requests were finished.

| # | Step | Started by | Result |
|---|---|---|---|
| 1 | Install | The human ran `install.py`. | Files copied, `AGENTS.md` extended. |
| 2 | Setup | The human, with the setup prompt. | Labels, wiki, issue #2 with pull request #3 for the copied files, branch protection, and a program #6 with the sub-issues #4 and #5, written with the plan skill. The human confirmed three settings, declined the daily schedule, approved the program and merged #3. |
| 3 | Implement #4 (tests on every pull request, `merge:human`) | The human, with the prompt the setup printed. | Pull request #8. The session started its review session; `pass` in round 1 with one note. The human merged. |
| 4 | Steward | The human, with the steward prompt. | Created the factory log, started #5 in a worktree of its own, started the dream. |
| 5 | Dream | The steward. | Two notes with one cause, already fixed by #8. No change, no pull request. |
| 6 | Implement #5 (end-to-end test of the server, `merge:auto`) | The steward. | Pull request #10. Three criteria proven by the checks. The fourth needs a running server, and the machine had no Node, so the session set `needs-human` with the exact commands. |
| 7 | Answer | The human ran the commands on a machine with Node, pasted the output, ticked the criterion and removed `needs-human`. | |
| 8 | Implement #5 again | The human, with the implement prompt. | Stopped: the claim of the session of step 6 was still valid. |
| 9 | Implement #5 again | The human, after commenting that the earlier session had stopped. | Review `pass` in round 1. The session merged #10 itself. Program #6 stayed open. |

## Second pass

The first pass had no review round with a blocking finding, and it left the
program open. The second pass covers both, with the finished kit.

| # | Step | Started by | Result |
|---|---|---|---|
| 10 | New issue #11 (convert Fahrenheit to Celsius, `merge:human`, outside a program) | The human wrote the issue from the template and started the implement prompt. New work outside a program is the human's to start. | Pull request #12. Review `pass` in round 1. It waits for the human. |
| 11 | A commit against the issue | The human, on purpose. | The commit makes the function convert numeric strings, which a decision of the issue rules out, and rewrites the test. The tests stay green. The verdict now names an older commit, so the verdict check fails. |
| 12 | Update of the factory files, issue #13 (`merge:human`) | The human wrote the issue and started the implement prompt. The kit has no update command, see [#25](https://github.com/Mission42-ai/factory-starter-kit/issues/25). | Pull request #14. Review round 1: `changes-required`. The kit had gained a commit while the session worked, so the copy lacked a skill and a command. The session copied again; `pass` in round 2. It ended its claims. The human merged. |
| 13 | Steward | The human, with the command of the scheduling reference, once the claims that sessions of the older kit had left on #11 had expired. | Verified both criteria of program #6, commented the evidence, ticked them and closed the program. Found #11 stalled, because its verdict is for an older commit, and started it. Skipped the dream, because a summary of the same day existed. |
| 14 | Implement #11 | The steward. | Before changing anything, the session saw that the newest commit contradicts the issue. It stopped and asked which rule holds. Its command to write the question and `needs-human` to GitHub was refused by the permissions of the trial, so the question reached the human only through the steward's output. |
| 15 | Answer | The human commented on #11: the decision of the issue stands, revert the commit; the earlier session has stopped. | |
| 16 | Implement #11 again | The human, with the implement prompt. | The session claimed the issue, posted an intervention note and prepared the revert. The commit failed: commits on this machine are signed with a key that the human must approve, and nobody was there. The session did not turn signing off. It ended its claim and reported. |
| 17 | Implement #11 again | The human, with the implement prompt, after unlocking the key. | The session reverted the commit and pointed the evidence of criterion 2 to the new test run. It started a review session; `pass` in round 2 of the pull request. It ended its claim. The human merged #12. |

The commit of step 11 was meant to draw a blocking finding from a review. It
never got that far: the session of step 14 read the pull request against the
issue first and stopped. The blocking round of this run is the one in step
12, which nobody planned.

## A run started by a schedule

In both passes the human started the steward by hand. Afterwards one of the
kit's authors scheduled it on the machine of the trial, a Mac, with the
command of the scheduling reference; the model and the allowed tools of the
trial were added to it.

| # | Step | Started by | Result |
|---|---|---|---|
| 18 | Steward | A cron entry. | Failed at `git pull`. On macOS, cron runs outside the login session and cannot read the keychain that holds the GitHub sign-in. Nothing was started, and the log shows the error. |
| 19 | Steward | A launch agent in the human's login session, at a set time, with the same command. | Ran. Only the factory log was open, so it started nothing and wrote a summary with `none` on every line. It skipped the dream, because summaries of the same day existed. Its output named the open Renovate pull request and a sign-in that ends within days. |

The schedule was removed after step 19.

## How the steps were started

- **By the loop:** every review session (by the implement session that
  needed it), the implement sessions of steps 6 and 14 and the dream (by the
  steward), the merge of #10 (by its session, `merge:auto`), the closing of
  the program (by the steward).
- **By the human, as the skills say:** the setup, the approval of the
  program, the merges of `merge:human` pull requests, work outside a program
  (steps 10 and 12), and the implement prompt after the human had answered a
  question (steps 8, 9, 16 and 17). The steward would also have picked those
  up on its next day.
- **By the human, where the loop should have:** the steward itself, in steps 4
  and 13. It is meant to run on a schedule. The human started it with the
  command that the scheduling reference gives for cron. Step 3 was started by
  hand too, because no steward had run yet; the setup prints the prompt for
  that.
- **By a schedule:** the steward in step 19. It had nothing to start, so
  every session in this record was started by a steward that the human had
  started.

## Where the human had to act

Beyond approving plans and merging `merge:human` pull requests:

| # | Step | What the human did | Why | What became of it |
|---|---|---|---|---|
| 1 | 2 | Confirmed three settings and declined one. | The setup asks before every setting. | Intended. |
| 2 | 4, 13 | Started the steward by hand. | The human had declined the schedule in step 2. | Not a defect. Step 19 is a run started by a schedule. |
| 3 | 7 | Ran the server and pasted the output. | The machine of the trial had no Node, so the session could not prove the criterion. It escalated with the exact commands. | The README now says that the machine that runs the sessions needs the project's toolchain. |
| 4 | 8, 9 | Said that the earlier session had stopped. | The session of step 6 had stopped on purpose, and its claim was valid for the rest of its hour. | Fixed in the kit: a session that stops on purpose ends its claim ([#23](https://github.com/Mission42-ai/factory-starter-kit/pull/23)). The sessions of steps 12 and 16 did. |
| 5 | 13 | Waited about an hour before starting the steward. | The sessions of step 10 ran with the older kit and left an implement and a review claim on #11 when they stopped. | The same fix as point 4. With the finished kit, the sessions of steps 12 and 17 ended their claims. |
| 6 | 9 | Nothing, and the program stayed open. | No step ticked the criteria of a program that are not time-based. | Fixed in the kit: the steward checks them once all sub-issues are closed ([#23](https://github.com/Mission42-ai/factory-starter-kit/pull/23)). Step 13 shows it. |
| 7 | 12 | Wrote an issue that lists every path to copy. | The installer never overwrites, so it cannot update. | Filed as [#25](https://github.com/Mission42-ai/factory-starter-kit/issues/25). |
| 8 | 15 | Read the steward's output to find the question, and answered on the issue. | A refused command left no trace on GitHub. | The scheduling reference now tells the human to read the log of the first runs for refused commands and to allow them. Whether a session should also fall back to a simpler command is part of [#26](https://github.com/Mission42-ai/factory-starter-kit/issues/26). |
| 9 | 16, 17 | Unlocked the signing key and started the implement prompt again (step 17). | Signed commits needed the human's approval. | The scheduling reference now says that the machine needs a signing setup that works with nobody present. |
| 10 | 18, 19 | Replaced the cron entry by a launch agent. | Cron on macOS cannot read the keychain, so the scheduled run could not sign in to GitHub. | The scheduling reference now has a part on macOS. |

Renovate opened an onboarding pull request in the scratch repository. It
closes no issue, so the checks fail on it and the loop leaves it alone.

## What the run did not show

- A scheduled steward run that had work to start, and a run on a later
  day. The scheduled run of step 19 found nothing to start.
- A dream run that changes something. The one dream run found nothing to
  change. The dream trials with seeded and real evidence are described in
  [#19](https://github.com/Mission42-ai/factory-starter-kit/pull/19).
- A session in Codex.
- A session started as a new process by another session. The steward and the
  implement sessions started the next session as a subagent that received
  only the fixed prompt.
- Escalation after three review rounds.

The README lists what the other trials covered.
