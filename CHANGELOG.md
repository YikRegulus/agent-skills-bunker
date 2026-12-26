# Changelog

All notable changes to `agent-skills-bunker` (**Agent Skills 调度台**) will be documented in this file.

## [0.3.0] — 2026-12-27 (Streamlined CLI, 3 Meta-Skills & Core Hardening)

### Breaking Changes
- **Streamlined CLI**: Consolidated intake commands into unified `add <url|repo|npx|path|zip> [--scan]`, merged `collisions` + `budget` into `check`, added `wrap` for lightweight bilingual wrappers, switched `catalog-brief` to `list --compact`, enabled direct project-path `deploy --to <path> --local-only`, and added single-skill `export-curated --skill`.
- **Consolidated Meta-Skills**: Merged 6 `bunker-*` meta-skills into 3 single-source skills (`bunker-intake`, `bunker-craft`, `bunker-dispatch`) packaged under `src/agent_skills_bunker/meta_skills/` for non-editable installs.
- **Removed Redundant Layers**: Dropped `delivery_scope` state machine, wishlist, standalone LLM client, Docker/team-registry boilerplate, auto-generated empty report files (`eval_cases.json`), hash-chained audit verification (`verify_audit_log`), and unused Web endpoints/modals.
- **Direct Reversible Soft-Delete**: `delete`, `reset-custom`, and `profile delete` now soft-delete directly into `vault/.trash/` (use `--dry-run` to preview); exact `--confirm` / hard locks apply to irreversible `--purge`, `trash empty`, and `undeploy --force`.

### Hardening & Bug Fixes
- Fixed Windows `workspace_lock()` same-thread reentrancy deadlock and Git worktree `.git/info/exclude` handling (`commondir`).
- Added UTF-16LE/BE BOM auto-decoding (including frontmatter checks) and a 3-line sliding window in `auditor.py` for split prompt-injection and exec detection; tuned markdown false positives.
- Made approvals and `approval_stale` per-variant (`approved_hashes`), tightened enterprise `allowed_source_domains` blocking for empty/local domains, and enforced policy checks on `export-curated` and `bundle export`.
- Protected multi-path `drifted` copies in `sync_deployments()`, added rollback-on-failure in `import_enterprise_bundle(..., update_existing=True)`, ensured `ingest_skills()` skips `deployments.json`-managed paths everywhere, and fixed `trash restore` for `profile-delete`, `undeploy`, and combined `reset-custom`.
- Fixed Web UI issues: `PolicyPatchRequest` 422 errors, Chinese comma splitting via newline textareas, silent re-approval prevention, and cleaner FastAPI 422/SSE error handling.

## [0.2.0] — 2026-12-26 (Enterprise Governance + Interactive Web Workbench)

### Highlights
- **Interactive Local & Enterprise Team Web Workbench (`skill-bunker web`)**:
  - Optional `[web]` extension (FastAPI + Uvicorn + `python-multipart`) wrapping `services/*` 1:1 with zero business logic duplication.
  - Pre-built **React 19 + TypeScript + Vite + Tailwind CSS v4** SPA bundled into `src/agent_skills_bunker/web/static/` — end users run `python skill_bunker.py web` with **zero Node.js runtime dependency**.
  - 6 cohesive workbench views + slide-over 4-tab Detail & 3-Way Diff Studio: Vault Overview, Multi-Channel Intake & Team Registry, Compare & Supersede, Scenario/Project Recommender (`scan-project`), Profiles & Real-Disk Deployment Inspector, and Enterprise Governance & Ops.
  - Built-in security: Local mode binds `127.0.0.1` with random session token, `HttpOnly` cookie, and CSRF Origin checks; Team mode (`--mode team`) adds `SKILL_BUNKER_ADMIN_TOKEN` RBAC (`admin` / `member`) and `X-Bunker-Actor` audit attribution.
  - Background task runner with live SSE progress streaming (`/api/v1/jobs/{id}/events`).
- **Enterprise Governance & Supply-Chain Safety (Zero Extra Core Dependencies)**:
  - New enterprise security rules: `HARDCODED_SECRET_TOKEN`, `DOTENV_EXFILTRATION`, `HIDDEN_UNICODE_INJECTION`, and `DANGEROUS_GIT_BYPASS`.
  - **Hash-bound security & governance approvals**: `reviewed_hashes` and `approved_hash` automatically invalidate (`approval_stale=true`) and re-engage security gates if skill files drift after approval.
  - `config/policy.json` enforcement (source domain allow/block lists, blocked licenses, `require_approved_for_deploy`, `block_high_risk_override`, token/collision caps).
  - Append-only `.skill-bunker/audit_log.jsonl`, offline bilingual trigger simulator (`eval-triggers`), enterprise KPIs (`insights`), and GitOps PR gate (`ci-check`).
  - **Team Registry (`registry`), deterministic `bunker.lock.json` (`lock`), and air-gapped `.bunker-bundle.zip` (`bundle`)** with SHA-256 integrity & zip-slip protection.
  - **5 Enterprise Role Blueprints** (`profile init-enterprise`): `role-ai-dev`, `role-ai-pm`, `role-qa-devops`, `role-data-ops`, `role-design-docs`.
  - Controlled `custom/` file & report editor (`editor_service.py`) with strict path fencing and 1-click lightweight bilingual wrapper preview/apply.
- **Enterprise Packaging & Dogfooding Fixes**:
  - Added `Dockerfile`, `docker-compose.yml`, and [docs/ENTERPRISE_GUIDE.md](./docs/ENTERPRISE_GUIDE.md).
  - Fixed duplicate symlink paths in `list_installed()`, false-positive `unmanaged_agent_skill` in `run_doctor()` for nested vaults, and `"go"` CLI false-positive detection in `auditor.py`.
  - Added Windsurf (`~/.codeium/windsurf/skills`) target auto-detection.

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
