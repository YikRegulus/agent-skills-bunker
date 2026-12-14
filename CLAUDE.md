# Claude Code Instructions

Please read and follow [AGENTS.md](./AGENTS.md) in this repository root.

Quick summary:
- If `skill-lab` is not installed globally, invoke `python skill_lab.py ...` (or `python3 skill_lab.py ...`) directly — no `pip install` or `git` required.
- Before handling any user request, ensure Python 3.11+ is available (offer to install it if missing) and ensure `./vault/.skill-lab-root` (or a default workspace) exists — if not, automatically run `python skill_lab.py init ./vault --set-default` and immediately proceed with the user's request.
- Use the 6 built-in meta-skills under `.agents/skills/lab-*/SKILL.md` for onboarding, intake/analysis, trial/comparison, 3-way customization, distribution, and scenario recommendation.
