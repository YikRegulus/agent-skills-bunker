# Contributing to `agent-skills-bunker`

## Architecture Overview

`agent-skills-bunker` separates **engine code** (`src/agent_skills_bunker/`) from **user skill vaults** (`./vault/` or any directory created with `skill-bunker init`):

- `src/agent_skills_bunker/paths.py`: 4-level workspace discovery (`--workspace` > `SKILL_BUNKER_HOME` > upward `.skill-bunker-root` > `~/.skill-bunker/config.json`).
- `src/agent_skills_bunker/models.py`: Dataclasses, exceptions, constants, and CLI exit codes (`0` OK, `1` Error, `2` Gate Blocked, `3` Duplicate).
- `src/agent_skills_bunker/frontmatter.py`: Zero-dependency `SKILL.md` YAML frontmatter parser.
- `src/agent_skills_bunker/fs_utils.py`: Deterministic hashing, atomic JSON writes, cross-platform link mounts, `.git/info/exclude` stealth entries, and safe ZIP extraction.
- `src/agent_skills_bunker/auditor.py`: Layered static security auditor + OS/CLI/MCP dependency detector.
- `src/agent_skills_bunker/analyzer.py`: 3-tier token budgeting, bilingual tokenization, and collision radar.
- `src/agent_skills_bunker/templates.py`: Default config/report templates and single-source `load_meta_skills()` loader reading `.agents/skills/bunker-*/SKILL.md`.
- `src/agent_skills_bunker/services/`:
  - `intake_service.py`: Multi-channel import (unified `add` / local / zip / git / url / npx / text / ingest / new) and dedup.
  - `library_service.py`: Metadata CRUD, security audit, risk review, upstream updates, and compact catalog brief.
  - `trash_service.py`: Soft-delete, trash lifecycle, and secret-free vault backup/restore.
  - `bundle_service.py`: Air-gapped `.bunker-bundle.zip` offline export/import.
  - `governance_service.py`: `policy.json` enforcement, hash-bound approvals, append-only audit log, and `ci-check`.
  - `activate_service.py`, `compare_service.py`, `customize_service.py`, `deploy_service.py`, `doctor_service.py`, `editor_service.py`, `index_service.py`, `init_service.py`, `profile_service.py`, `recommend_service.py`.
- `src/agent_skills_bunker/cli.py`: Thin CLI presentation layer with `--json` support.
- `src/agent_skills_bunker/web/`: Single-machine local FastAPI backend + pre-built React SPA static bundle (`web/static/`).

## Running Tests & Building Frontend

```bash
python -m pip install -e ".[web]"
python -m unittest discover -s tests -v

cd web
npx tsc --noEmit
npm run build
```
