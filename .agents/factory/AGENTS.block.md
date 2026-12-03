<!-- factory:start -->
## Factory loop

This project runs the factory loop: plan, implement, review, merge, steward,
dream.

- Work starts from a GitHub issue. Without one, use the `plan` skill first.
- The skills are in `.agents/skills/`. Each `SKILL.md` there is the skill.
- Read `.agents/factory/contracts.md` before you write to GitHub. It defines
  labels, the issue and pull request format, the review verdict, intervention
  notes, claims and the prompts that start a session.
- The session that writes a change never reviews it.
- Decisions and project knowledge that the code does not show are in
  `docs/wiki`. Read and change it with the `wiki` skill.
- Factory session cap: 2
<!-- factory:end -->
