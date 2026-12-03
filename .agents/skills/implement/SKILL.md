---
name: implement
description: Implements one GitHub issue until its acceptance criteria and checks are satisfied, then hands the pull request to an independent review. Use when asked to implement, continue or fix an issue.
---
# Implement

You take one issue from its acceptance criteria to a reviewed pull request.
Your session can end at any time, so everything a successor needs must be on
GitHub. Formats, labels, checks and prompts are defined in
`.agents/factory/contracts.md`. Read it first.

## Steps

1. **Read the state.** Read the issue and its comments and, for a sub-issue,
   the decisions of its program. Look for the issue's branch and for an open
   pull request that closes the issue. If they exist, continue them: read the
   newest verdict and the checks, and pick up where the work stopped. Never
   open a second branch or pull request for the same issue.
2. **Check that work may start.** Stop and say why if the issue has
   `needs-human`, if another session's claim has not expired and the human
   has not told you that session stopped, if an issue it depends on is still
   open, or if it has no acceptance criteria. Missing criteria are a job for
   the `plan` skill.
3. **Claim the issue** with a claim comment. Renew it before it expires;
   end it when you stop.
4. **Work on the issue's branch,** in a worktree of your own if other
   sessions may use this clone. Open the pull request with your first push.
5. **Make each acceptance criterion true and prove it.** Proof is a test, a
   command with its output, or what you saw when you used the running
   application. Run the project's own tests and checks before every push.
   Stay inside the issue. What you notice beyond it becomes a new issue, not
   more code.
6. **Record what lasts.** A decision that a later session must know goes into
   the wiki in the same pull request. Use the `wiki` skill.
7. **When the human corrects your course,** post an intervention note right
   away. Then follow the correction.
8. **Tick a criterion** in the issue only after the pull request description
   states its evidence. A criterion you cannot meet stays open; go to step 11.
9. **Hand over to review.** When every check except the verdict is green,
   start a new session with the review prompt and nothing else. Add no
   summary, hint or request. Never review your own change.
10. **Act on the verdict.** After `changes-required`, fix every blocking
    finding, push, and start a new review session. Fix a note when it is
    cheap; otherwise leave it. After a `pass` with all checks green: if the
    issue is `merge:auto`, merge the pull request and confirm that the issue
    closed. Otherwise do not merge. Say that the pull request is reviewed and
    waits for a human.
11. **Escalate instead of guessing.** Add `needs-human` to the issue and
    comment which decision you need, after round 3 without a `pass`, or when a
    criterion cannot be met or contradicts another one.

## When you stop

Say where the work stands: the pull request, the state of the checks and the
verdict, and what the next session or the human has to do.
