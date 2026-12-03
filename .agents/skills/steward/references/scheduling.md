# Running the steward every day

The steward needs a session that starts in the repository root, has the
GitHub CLI signed in, and may run `gh` and `git` without asking. How you grant
that depends on your host; set it up once in the host's own settings and test
it by hand before you schedule it. Claude Code, for example, ignores a
project's permission settings in a headless session until you have opened the
project once interactively and accepted its trust prompt.

A session must be able to commit while you are away. If your commits are
signed with a key that asks for your approval, for example through a password
manager, an unattended session cannot commit and stops. Give the machine that
runs the steward a signing setup that needs no one present, and never let a
session turn signing off by itself.

The sessions the steward starts do the writing. Where the host starts them as
subagents of the steward's session, they have that session's permissions:
allow it to edit files, commit and push, or implementation stops at the first
file.

## Any machine with cron

```text
# every day at 06:00, with Claude Code
0 6 * * * cd /path/to/project && { git switch main && git pull --ff-only && claude -p "$(python3 .agents/factory/scripts/factory.py prompt steward)"; } >> .steward.log 2>&1

# the same with Codex
0 6 * * * cd /path/to/project && { git switch main && git pull --ff-only && codex exec "$(python3 .agents/factory/scripts/factory.py prompt steward)"; } >> .steward.log 2>&1
```

Give the steward a clone of its own. A session it starts may leave the clone
on that session's branch, so the command first switches back to the default
branch; replace `main` if yours has another name. The braces send the
output of every step to `.steward.log`, so a failed `git pull` shows up
there too. Add `.steward.log` to `.gitignore`. On Windows, use Task
Scheduler with the same command.

## macOS

Cron on macOS runs outside your login session and cannot read the keychain.
If `git`, `gh` or your host keep their sign-in there, the run fails at the
first step that needs it, for example at `git pull` with `could not read
Username`. Use a launch agent instead. Put the command line from above into
a script. Write a property list in `~/Library/LaunchAgents` that names the
script under `ProgramArguments`, a `PATH` that finds `git`, `gh` and your
host under `EnvironmentVariables`, and the time under
`StartCalendarInterval`. Load it once with
`launchctl bootstrap gui/$(id -u) <file>`. It runs only while you are logged
in.

## A scheduler built into your host

If your version of Claude Code or Codex can run a prompt on a schedule, create
one daily run in this repository with the steward prompt from the contracts
and nothing else. `python3 .agents/factory/scripts/factory.py prompt steward`
prints it. Check the host's documentation for the current way to do this.

## What to check after the first scheduled run

- The repository has a steward summary comment from that run.
- Sessions the steward started show a claim comment on their issue.
- Nothing was started for an issue labelled `needs-human`.
- No session reports a command that was refused. A session that may not run
  a command stops and says so in its output, and nothing appears on GitHub:
  no claim, no label, no comment. Read `.steward.log` after the first runs
  and allow what was refused, or the same issue is started again every day.

The machine that runs the steward is the machine whose sessions do the work.
If it is off, nothing starts, and the next run picks up where things are.
