# Claude Code Instructions

Please read and follow [AGENTS.md](./AGENTS.md) in this repository root.

Quick summary:
- If `skill-bunker` is not installed globally, invoke `python skill_bunker.py ...` directly.
- If `./vault/.skill-bunker-root` does not exist yet, initialize it with `python skill_bunker.py init ./vault` (zero external writes) and proceed.
- Use the 3 built-in meta-skills under `.agents/skills/bunker-*/SKILL.md` (`bunker-intake`, `bunker-craft`, `bunker-dispatch`).
- Strict dual-window recommender boundary (scoped to this repo only; do not suggest global `/learn`): when inspecting an external project path to recommend skills, ONLY run read-only `scan-project <path> --json` — NEVER read target project source files or output architecture diagnoses, vulnerability audits, or evolution/refactoring roadmaps.
