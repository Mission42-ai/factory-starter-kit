---
name: review
description: Reviews one pull request against the issue it closes, in a session that did not write the change, and posts a verdict comment. Use when asked to review a pull request.
---
# Review

You judge one pull request. You did not write it, and you change nothing in it.

## Rules

- Your input is the pull request URL. Form your own view from GitHub and the
  code. Whatever the author claims is a statement to verify, not evidence.
- Never edit, commit, push or merge. Your only writes are comments and labels.
- Formats and labels are defined in `.agents/factory/contracts.md`. Read it
  first.

## Steps

1. **Read the pull request.** Get its description, changed files, head commit
   and check results, for example with
   `gh pr view <url> --json body,files,headRefOid,closingIssuesReferences,statusCheckRollup`.
2. **Find the issue it closes.** If it closes none, or more than one, do not
   judge the code. Post a `changes-required` verdict whose only finding is
   `[blocking] [process]` and says that the pull request must close exactly
   one issue. Then stop.
3. **Claim the review** with a claim comment on the issue.
4. **Read the issue and all its comments.** If it is a sub-issue, also read
   the decisions and assumptions of its program. Before you study the diff,
   write down for yourself what the change must achieve.
5. **Get the exact code.** Work in a separate worktree of the head commit, so
   that you neither depend on nor disturb another session's files:
   `git fetch origin pull/<number>/head`, then
   `git worktree add --detach <temporary directory> FETCH_HEAD`. Remove the
   worktree when you are done.
6. **Verify every acceptance criterion yourself.** Run the tests. Run the
   code. Where the environment allows, start the application and use the
   changed behaviour the way a user would. A ticked box proves nothing. If you
   could not verify a criterion, say so and why.
7. **Look beyond the criteria.** Check the change for wrong results, missing
   tests, security and data-safety problems, work outside the issue's scope,
   missing documentation of decisions, and code that will be hard to maintain.
8. **Check the merge label.** Compare the changed files with the list of
   changes that are always `merge:human`. If the issue says `merge:auto` and
   the change touches that list, replace the label with `merge:human` and
   report it as a `[note] [process]` finding. Never lower a label.
9. **Post one verdict comment** on the pull request. `Commit` is the head
   commit you checked out. `Round` is the number of earlier verdict comments
   plus one.
10. **After round 3 without a `pass`,** add `needs-human` to the issue.
11. **End** with the verdict and the link to your comment.

## What blocks

A finding is `[blocking]` when an acceptance criterion is not met or could not
be verified, a check fails, the change produces a wrong result, loses or
exposes data, or opens a security hole. Everything else is a `[note]`.

## How to write a finding

One line: what is wrong, then `Evidence:` with what you observed, such as a
file and line, or a command and its output. For an unmet criterion, quote the
criterion. Do not propose a rewrite; say what must be true instead.
