# Changelog

All notable changes to `agent-skills-bunker` (**Agent Skills 调度台**) will be documented in this file.

## [0.1.0] — 2026-12-14 (Initial Open-Source Release)

### Highlights
- **Zero-Dependency, Cross-Platform Core Engine**: Runs on Python 3.11+ standard library only (Windows, macOS, Linux) with zero third-party runtime packages.
- **Zero-Git / Zero-Install Onboarding**: Download GitHub ZIP → unzip → open directly in Antigravity, Claude Code, Cursor, or Codex and start chatting. Includes `skill_bunker.py` launcher, implicit `./vault/` auto-bootstrap, pure-Python GitHub ZIP + REST API fallback, `.zip` archive import, and `import-text` for pasted prompts/articles.
- **Dual-Mode AI Support**:
  - **Mode 1 (Host-Agent-Native)**: Zero API keys needed — driven by `AGENTS.md`, `CLAUDE.md`, and 6 built-in `bunker-*` management meta-skills.
  - **Mode 2 (Optional Standalone LLM)**: Built-in zero-dep OpenAI-Compatible / Ollama client (`llm config`, `ai analyze / triage / compare / recommend`).
- **5-Layer Zero-Accident Deletion Safety**:
  - Default soft-delete into `vault/.trash/` with 1-click `trash restore` across `delete`, `prune-rejected`, `reset-custom`, `undeploy`, `profile delete`, and `ingest --clean-source`.
  - Dry-run preview by default, exact-name `--confirm <id>`, hard locks for `bunker-*` / `pinned` / `custom/` / externally deployed / `drifted` copies, strict path containment fence, and Host Agent secondary-confirmation rules.
- **Full 6-Stage Bilingual (EN/ZH) Workflow**:
  - Chinese & English prompt-injection and credential-exfiltration security gate, auto `en`/`zh`/`bilingual` language detection, mixed-language trigger evaluation, dual-channel cross-language collision radar, lightweight bilingual-wrapper customization (zero-conflict 3-way merge), and fair dual-track `--alt-query` recommendation.
- **Curation, Profiles, Distribution & Offline Dashboard**:
  - 4-group × 18-subcategory taxonomy, multi-skill comparison & `supersede` lineage, true 3-way `base`/`upstream`/`custom` diff, hybrid Profile CRUD, multi-tool `global-all` & `--local-only` stealth `.git/info/exclude` project deploy, real-disk `installed` reverse lookup, multi-path `pull-back`, secret-free `backup`, copyright-safe `pack export/import`, and bright light-first single-file `index/dashboard.html` with 4-tab in-modal Markdown reader.
