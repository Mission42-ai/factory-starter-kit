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

Planning. Nothing here is usable yet, and nothing has been exercised outside
this repository. The plan, its decisions and its acceptance criteria are in the
[program issue](https://github.com/Mission42-ai/factory-starter-kit/issues/1).

## Licence

[MIT](LICENSE)
