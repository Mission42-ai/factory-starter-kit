# Wiki pages

## Layout

```text
docs/wiki/
  index.md        generated, do not edit
  log.md          newest first
  policy.md       authority order and scope
  glossary.md     optional
  decisions/      one page per decision
  topics/
  procedures/
  questions/
```

## Front matter

Every page starts with front matter. Each value is on one line.

```yaml
---
type: decision
title: Poll the payment provider
description: Why invoices are synchronised by polling and not by webhook.
status: accepted
covers: src/billing/sync.py, src/billing/provider/
review_by: 2027-01-31
---
```

| Field | Required | Meaning |
|---|---|---|
| `type` | yes | One of the types below. |
| `title` | yes | Stable name of the page. |
| `description` | yes | One sentence: which question the page answers. It becomes the index entry. |
| `status` | yes | See the table of types. |
| `covers` | no | Code paths the page describes, separated by commas, relative to the repository root. |
| `review_by` | no | Date after which the page should be checked against the code. |
| `superseded_by` | superseded decisions | Path of the replacing decision, relative to `docs/wiki`. |

A page whose status is `superseded`, `deprecated` or `answered` is history.
The validator no longer checks its `covers` and `review_by`.

## Types

Use `##` headings with exactly these names. Add an optional section only when
it has content.

| Type | Where | Status | Required sections | Optional sections |
|---|---|---|---|---|
| `decision` | `decisions/` | `accepted`, `superseded` | Decision, Why, Consequences | Assumptions, Revisit when |
| `topic` | `topics/` | `current`, `deprecated` | Current model | Invariants, Boundaries, Traps, Open questions |
| `procedure` | `procedures/` | `current`, `deprecated` | Trigger, Steps, Verification | Failure modes |
| `question` | `questions/` | `open`, `answered` | Question, Why it matters | Known, Needed |
| `glossary` | `glossary.md` | `current` | none | |
| `policy` | `policy.md` | `current` | Authority, Scope | |

- **Decision.** What was chosen, by whom, and what it rules out. Link the
  issue or pull request where it was made.
- **Topic.** The current model of one subject, stated first. Not a tour of
  the files.
- **Procedure.** A repeated task with an order or a trap that is not obvious.
  Prefer commands and checks over prose.
- **Question.** An unknown whose answer would change a decision. When it is
  answered, move the answer to the page that owns the subject and set
  `status: answered`.
- **Glossary.** Terms of this project that a newcomer would misread, one line
  each.

## Evidence

A decision or topic page must contain at least one of: a link to a file in
the repository, a commit hash in backticks, an issue or pull request such as
`#12`, or a link to one. Put the reference next to the claim it supports.
Links to files are relative to the page, or start with `/` for the repository
root.

The validator reads a page as GitHub renders it. A link or `#12` inside a
code span or a code block is text: it is not followed and is no evidence.
Every other link into the repository must lead to a file that exists,
whatever its form: wrapped over two lines, with a title, in angle brackets,
as an image, as an HTML `href` or `src`, or as a reference defined further
down. A relative link that leaves the repository is an error, even when a
file exists there; write a place outside the repository as a URL. A link to
another wiki page is no evidence. A link the validator cannot read is an
error. Note that GitHub turns every `#12` in prose into a link to that
issue, so the validator counts it as a reference; write "step 1", not
"step #1".

## Log

`log.md` gets one line per change of belief, newest first, written with the
`log` command:

```text
- 2026-01-12: Chose polling over webhooks for invoice sync. [#12](https://github.com/acme/shop/pull/12)
```

At most three sentences, ending with the link. Log what changed in the
project's knowledge, not which files were edited.
