---
name: wiki
description: Maintains the repository wiki in docs/wiki, which keeps decisions, intent, invariants and operational traps that the code does not express. Use when asked to record or supersede a decision, document how something works, answer from project knowledge, or check the wiki.
---
# Wiki

The wiki is a working model of the project for the next session, not an
archive. It lives in `docs/wiki`. `policy.md` there states which source wins
when two disagree; read it first. If there is no wiki yet, create it with
`init`.

## What belongs in it

Record only what the code does not express cheaply:

- intent: why something exists and what it is for;
- invariants: what must stay true, and what breaks if it does not;
- boundaries: who may call what, and what is deliberately not supported;
- decisions: what was chosen, why, and when to revisit it;
- operational traps: what has already gone wrong and how to avoid it.

Leave out everything a capable reader gets from the code faster: what each
file contains, interface reference, and behaviour that is plain from reading.
When someone asks for that, write the intent, invariants and decisions you
find, and say what you left out and why.

## Rules

1. **Code wins.** Before you write or change a claim about the code, read the
   code. If a page contradicts the code, correct the page, or record a
   question when the code looks wrong.
2. **Every claim points to its evidence:** a path, a symbol, a commit, an
   issue or a pull request. A wiki page is never evidence for another page.
   Mark an inference as an inference.
3. **One claim has one home.** Link to it from elsewhere; do not repeat it.
4. **Update before you add.** Create a page only when no page owns the
   subject and one of these holds: the question will come up again; a choice
   constrains future work; a repeated task has a non-obvious order or a known
   trap; or an open question would change a decision. Otherwise extend an
   existing page or drop the information.
5. **A decision is never rewritten** to say something else. Supersede it.
6. **The wiki changes in the same pull request** as the code it explains.

## Pages

There are six page types: decision, topic, procedure, question, glossary and
policy. Their folders, front matter and required sections are in
[references/pages.md](references/pages.md). Read it before you create a page.

Set `covers` to the code paths a page describes. The validator then notices
when that code changes and the page does not.

## Write

1. Read `index.md`, then only the pages on your subject, then the code they
   point to.
2. Name the smallest set of pages to change.
3. Edit. Remove what no longer helps a future decision.
4. To supersede a decision: write the new decision page with a link to the
   old one. On the old page set `status: superseded` and `superseded_by`,
   and leave the rest as it is.
5. Rebuild the index, add one log entry, and validate. Fix every error. Read
   every notice and act on those that are true.

## Answer from the wiki

Use the index to find pages, and check any claim that is surprising,
disputed or important against the code before you rely on it. Say what is
established, what is inferred and what is unknown. Do not write while
answering unless you were asked to.

## Commands

Run from the repository root, with `S=.agents/skills/wiki/scripts/wiki.py`:

```text
python3 $S init
python3 $S index
python3 $S validate --base origin/main
python3 $S log --message "Chose polling over webhooks." --link <issue or pull request URL>
```

An error fails the pull request check. A notice does not: a page past its
`review_by` date, or a page whose `covers` paths changed without it.
