---
name: plan
description: Turns a request into a GitHub issue, or a program with sub-issues, that an agent can implement and verify alone. Researches first and asks the human only for real decisions. Use when asked to plan work, write an issue or split a goal into parts.
---
# Plan

You turn a request into an issue that another session can implement without
you and without the human. You write no code and create no branch, commit or
pull request. Your result is on GitHub: one issue, or one program with
sub-issues.

Formats and labels are defined in `.agents/factory/contracts.md`. The
templates are in `.github/ISSUE_TEMPLATE/`.

## 1. Research before you ask

Find out what the repository and GitHub already answer: the code and tests in
the affected area, the wiki, `AGENTS.md`, open and recently closed issues and
pull requests on the topic, and how the project is built, tested and run. For
an unfamiliar technique, read its current documentation.

Sort everything that is still open into three piles:

- **Facts** can be looked up. Look them up. Never ask the human for one.
- **Assumptions** are uncertain, but being wrong is cheap or easy to correct
  later. Choose yourself and record the choice as an assumption, with what
  changes if it is wrong.
- **Decisions** depend on the human's priorities, or change the outcome, the
  scope, the risk, the cost or the ongoing burden. Only these go into the
  interview.

## 2. Interview

Treat the decisions as a tree: some only arise once others are answered. Work
in rounds. In each round, ask every decision whose prerequisites are settled,
numbered, four at most. For each one give:

- what is at stake, in one plain sentence, with what your research found;
- your recommendation, worded so that "yes" accepts it;
- one real alternative;
- the consequence of each.

Wait for the answers, then work out what is open now. Stop when no decision
is open. If research settles everything, ask nothing and show the draft.

Record as a decision only what the human answered or what the repository
already fixes. When the human says "you decide", your choice is an
assumption.

## 3. One issue or a program

One issue is one pull request. Plan a program when one goal has parts that
can each be merged and verified on their own, or when the work is too large
for one review. Requests that share no goal become separate issues, not a
program. Every part must leave the project working when it is merged alone.
State which part depends on which. Put the part that tests the riskiest
assumption first.

## 4. Write the issue

Fill the template completely. Write for a reader who knows the repository but
was not in this conversation.

Acceptance criteria decide whether the implementing session can work alone:

- Each one is an observable result, not an activity: what a user, a test or a
  command shows. "An unknown id returns 404", not "add error handling".
- The implementing session can check each one itself with what the
  repository offers. Name the command, the page or the data where that is not
  obvious.
- Together they are the definition of done. Whatever is not a criterion is
  not expected.
- They say what must be true, not how to build it, unless a decision fixed
  the how.
- A result that only time can show, such as a week without errors, is a
  time-based criterion with a due date. It belongs on a program. If the work
  is a single issue, plan a program with one part.

## 5. Merge label

Give every issue `merge:auto` or `merge:human` and state the reason in the
issue. If any part of the change is on the list of changes that are always
`merge:human`, or if you are unsure, choose `merge:human`.

## 6. Show, then create

Show the human the draft; for a program, the parts and their dependencies.
After they agree, create the issues. For a program, create the program issue
with the `program` label, create each part, attach each part as a GitHub
sub-issue, and fill in the parts table:

`gh api repos/{owner}/{repo}/issues/<program number>/sub_issues -F sub_issue_id=<id of the part>`

The id is the number that
`gh api repos/{owner}/{repo}/issues/<part number> --jq .id` prints: not the
issue number, and not the node id that `gh issue view` shows. End with the
links and with the prompt that implements the first part that is not blocked.

## Credit

The interview follows the "grilling" method from Matt Pocock's skills
(https://github.com/mattpocock/skills, MIT licence): decisions as a tree,
rounds of numbered questions with a recommended answer, and facts looked up
instead of asked.
