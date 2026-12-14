# Claude Code Instructions

Please read and follow [AGENTS.md](./AGENTS.md) in this repository root.

Quick summary:
- If `skill-bunker` is not installed globally, invoke `python skill_bunker.py ...` (or `python3 skill_bunker.py ...`) directly — no `pip install` or `git` required.
- Before handling any user request, ensure Python 3.11+ is available (offer to install it if missing) and ensure `./vault/.skill-bunker-root` (or a default workspace) exists — if not, automatically run `python skill_bunker.py init ./vault --set-default` and immediately proceed with the user's request.
- Use the 6 built-in meta-skills under `.agents/skills/bunker-*/SKILL.md` for onboarding, intake/analysis, trial/comparison, 3-way customization, distribution, and scenario recommendation.
