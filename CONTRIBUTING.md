# Contributing to `agent-skills-bunker` (Agent Skills 调度台)

Thank you for your interest in improving `skill-bunker`!

## Architecture Overview

`skill-bunker` strictly separates **engine code** (`src/agent_skills_bunker/`) from **user skill vaults** (created anywhere via `skill-bunker init`):

- `src/agent_skills_bunker/paths.py`: 4-level workspace discovery (`--workspace` > `SKILL_BUNKER_HOME` > upward `.skill-bunker-root` > `~/.skill-bunker/config.json`).
- `src/agent_skills_bunker/models.py`: Dataclasses, custom exceptions, and CLI exit codes (`0` OK, `1` Error, `2` Security Gate, `3` Duplicate).
- `src/agent_skills_bunker/frontmatter.py`: Zero-dependency `SKILL.md` YAML frontmatter parser.
- `src/agent_skills_bunker/fs_utils.py`: Deterministic hashing, atomic JSON writes, cross-platform link mounts (Windows NTFS Junction / POSIX Symlink), and `.git/info/exclude` stealth entries.
- `src/agent_skills_bunker/auditor.py`: Layered security auditor + OS/CLI/MCP dependency detector.
- `src/agent_skills_bunker/analyzer.py`: 3-tier token budgeting, bilingual tokenization, and collision radar.
- `src/agent_skills_bunker/services/*`: Stateless core business services (designed to be wrapped 1:1 by the Phase 2 FastAPI backend without business logic duplication).
- `src/agent_skills_bunker/cli.py`: Thin CLI presentation layer with `--json` support.

## Customizing Security Audit Rules

Users can extend or mute built-in audit rules in their vault's `config/audit_rules.json` without modifying Python code:

```json
{
  "disabled_rules": ["NET_HTTP_POST"],
  "custom_rules": [
    {
      "id": "CUSTOM_INTERNAL_HOST",
      "severity": "high",
      "markdown_severity": "medium",
      "pattern": "internal\\.corp\\.example",
      "message": "References restricted internal host",
      "plain_explanation": "Contains a reference to a restricted internal corporate domain."
    }
  ]
}
```

## Running Tests

`skill-bunker` uses only the Python 3.11+ standard library for Phase 1:

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

All tests run in isolated temporary directories and override `SKILL_BUNKER_GLOBAL_CONFIG` so your personal `~/.skill-bunker/config.json` is never modified.
