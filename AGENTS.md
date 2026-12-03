# Agent instructions

This repository is the factory starter kit and also its own first installation:
the files under `.agents/` are both the product and the rules for working here.

- The kit must work in any GitHub project. Never name a private project, a
  customer or a person in it, not even as an example.
- Python is standard library only and runs on Python 3.9.
- Before you open a pull request, run:
  `python3 -m unittest discover -s tests`,
  `python3 .agents/factory/scripts/factory.py budget` and
  `python3 .agents/factory/scripts/factory.py stubs --check`.
- A path that a project should receive is listed in
  `.agents/factory/manifest.json`.
- After changing a skill's name or description, run
  `python3 .agents/factory/scripts/factory.py stubs --write`.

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
