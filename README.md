# `agent-skills-bunker` — Agent Skills 调度台

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/Runtime%20Deps-Zero%20(Stdlib%20Only)-16A34A)](#60-second-quickstart)
[![Cross-Platform](https://img.shields.io/badge/OS-Windows%20%7C%20macOS%20%7C%20Linux-4F46E5)](#60-second-quickstart)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B)](./LICENSE)

**An open-source AI Agent Skill Vault, Security Auditor, Evaluator, 3-Way Customizer, and Bilingual Scenario Recommender — built for both developers and everyday work/life Agent users.**

[简体中文文档 (README.zh-CN.md)](./README.zh-CN.md) · [Complete User Guide (中文保姆级教程)](./docs/USER_GUIDE.md) · [Enterprise Adoption Guide (企业落地指南)](./docs/ENTERPRISE_GUIDE.md) · [Changelog](./CHANGELOG.md)

---

## 60-Second Quickstart

### Option A — Zero-Git, Zero-Install, Chat-First (Recommended for Everyday Users)

No Git, no `pip install`, no API key, and no manual setup required:

1. Click **`Code → Download ZIP`** on GitHub and unzip into any folder (e.g. `D:\AgentSkillsBunker`).
2. Open the **inner project folder that directly contains `AGENTS.md` and `skill_bunker.py`** in **Antigravity, Claude Code, Cursor, or Codex**.
   > **Important (Avoid Double-Nested Folder!)**: Unzipping GitHub's ZIP often creates an extra `agent-skills-bunker-main/` subfolder. Always open the folder where `AGENTS.md` sits right at the root — NOT an outer wrapper folder, otherwise your Agent won't auto-load the 6 `bunker-*` meta-skills! *(3-second check: ask your Agent "Can you see `bunker-bootstrap`?" — if yes, you opened the right folder!)*
3. **Just start talking** — paste a GitHub skill URL, paste a prompt you found online, or say:
   > *"Help me organize the skills on my computer"* / *"Scan my project at `D:\projects\my-app` and recommend the best skills for it"*

What happens automatically behind the scenes:
- The built-in `AGENTS.md`, `CLAUDE.md`, zero-install launcher `skill_bunker.py`, and **6 `bunker-*` management meta-skills** detect Python 3.11+ (offering 1-click install if missing), silently initialize an isolated `./vault/` in `< 1s`, and fetch GitHub repos via a pure-Python ZIP/REST fallback (zero Git needed).
- Trial activations mount right into the opened workspace — zero window switching.
- To upgrade later, simply copy your `./vault/` folder into a freshly unzipped release.

### Option B — Developer CLI (`git clone` + Global Command)

Requires **Python 3.11+** (zero third-party runtime dependencies):

```bash
git clone https://github.com/YikRegulus/agent-skills-bunker.git
cd agent-skills-bunker
python -m pip install -e .

# 1. Initialize your personal skill vault anywhere (or use ./vault)
# Both `agent-skills-bunker` and short alias `skill-bunker` are registered!
skill-bunker init

# Or spin up a 10-second zero-risk demo vault with offline dashboard:
skill-bunker demo ./demo-vault
```

---

## Core Strengths & Capabilities

`agent-skills-bunker` gives your AI Agent skills a complete, safe, private lifecycle — from first discovery to battle-tested daily deployment:

- **Cold-Storage Isolation & On-Demand Trials**:
  Collect dozens or hundreds of community `SKILL.md` bundles into an isolated local vault (`vault/library/`) without bloating your Agent's always-on context. Activate only what you want to test, then cleanly deactivate.
- **Layered Bilingual Security Audit & Safety Gate**:
  Automatically scans incoming skills for English & Chinese prompt injection, secret exfiltration, remote piped execution, obfuscated scripts, and sensitive credential paths — with plain-language explanations and an automatic security gate before activation or deployment.
- **Fast Triage, 4D Scoring & Head-to-Head Comparison**:
  Triage large repositories in seconds, evaluate skills across 4 dimensions (`Safety`, `Quality`, `Reliability`, `Cost`) with `L0`–`L3` confidence levels, compare similar skills side-by-side (`strict_dominance` / `complementary` / `merge_recommended`), and record `supersede` lineage so you never step on the same pitfall twice.
- **True Offline 3-Way Customization (`base` / `upstream` / `custom`)**:
  Keep upstream snapshots strictly read-only while customizing in `custom/`. When upstream updates arrive, inspect clean 3-way diffs without losing your personal adaptations — including a lightweight bilingual-wrapper workflow that keeps upstream merges nearly conflict-free.
- **Scenario & Project-Stack Recommender (Private Vault First)**:
  Describe a task, paste a long prompt (strictly analyzed, never accidentally executed), or introduce a new project domain. `skill-bunker` decomposes capability slots, ranks your verified vault skills first (respecting `avoid_when`, `pinned`, `pairs_with`, `conflicts_with`, and past `rejected` pitfalls), audits token budget & dual-channel cross-language collisions, and fills genuine gaps.
- **Global Multi-Tool & Stealth Project Deployment**:
  Deploy to all detected local AI tools at once (`global-all`), specific tools, or individual projects — with `--local-only` stealth mode (writes to `.git/info/exclude`, never polluting team Git status), real-disk `installed` reverse lookup (including unmanaged wild skills), and `pull-back` to backport project tweaks into `custom/`.
- **5-Layer Zero-Accident Deletion Safety**:
  Every deletion, prune, reset, or undeploy defaults to a conservative soft-delete into `vault/.trash/` with 1-click `trash restore`, backed by dry-run preview by default, exact target name confirmation (`--confirm <exact-id>`), hard locks on `bunker-*` / `pinned` / `custom/` / deployed / `drifted` copies, and a strict path containment fence.
- **Dual-Mode AI Architecture**:
  - **Mode 1 — Host-Agent-Native (Zero API Keys)**: Driven directly by your IDE/Agent client via `AGENTS.md` + 6 permanent `bunker-*` meta-skills.
  - **Mode 2 — Optional Standalone LLM (`BYOK` / Local Ollama)**: Configure OpenAI, DeepSeek, Qwen, Gemini, OpenRouter, or local Ollama (`skill-bunker llm config --preset ...`) for headless `ai analyze`, `ai triage`, `ai compare`, and `ai recommend` (keys stay in gitignored `config/llm.local.json`).
- **Bright Offline Interactive Dashboard (`vault/index/dashboard.html`)**:
  Zero-dependency single HTML file refreshed automatically on every change, with light/dark mode, 4-tab in-modal Markdown reader (`Overview` / `Analysis` / `Trials` / `SKILL.md`), clickable multi-skill comparison reports, multi-select compare bar, live deploy badges, and 1-click Agent prompt buttons.
- **Copyright-Safe Sharing & Clean Exports**:
  Share curated recommendations via declarative `Skill Pack` JSON manifests (sources, ratings, summaries, caveats — no third-party code redistribution), export flat curated folders with auto-generated `ATTRIBUTIONS.md`, and run `backup` for secret-free machine migration.

---

## Daily Multi-Project Workflow (Clean Dual-Window Pattern)

Keep `agent-skills-bunker` as your standalone **Control Desk window** — zero global config hacks, zero pollution of business repos:

1. **In the Bunker Window (Discover, Audit, Recommend & Deploy)**:
   - Paste any GitHub URL / ZIP / prompt to inspect safely in cold storage.
   - Give your target project path (`"Scan D:\projects\my-app and recommend a skill stack"` → runs read-only `scan-project` + vault ranking).
   - Register the project root (`target add-project my-app D:\projects\my-app`) and deploy (`--local-only` for stealth team Git repos).
2. **In Your Business Project Window (Just Work)**:
   - Open a **new chat session** inside `my-app` so your Agent refreshes its skill list, and start working immediately.
3. **Back in the Bunker Window (Continuous Refinement)**:
   - Tweaked a skill while working in `my-app`? Run `pull-back` in the Bunker window to backport improvements into `custom/` and share them across future projects.

---

## Just Talk to Your Agent (Everyday Examples)

- **Collect & Inspect**: *"Import this GitHub skill URL (or pasted prompt), check if it's safe, and explain what it does in plain language."*
- **Compare & Pick the Best**: *"Compare these 3 writing/React skills, highlight real differences, and tell me which one to keep or merge."*
- **Customize Safely**: *"Fork this skill into `custom/`, add a lightweight bilingual trigger & output wrapper so 3-way upstream merges stay clean, and show me the diff."*
- **Recommend for a Task or New Project**: *"Here is my full task prompt / new project domain — DO NOT execute it; recommend the best skill stack from my vault, warn me about past pitfalls, and save a project Profile."*
- **Deploy Globally or Stealthily**: *"Show me which skills are installed globally right now (`installed`), or stealth-install these 3 into Project X without touching its Git status."*

---

## Taxonomy (4 Groups · 18 Subcategories)

Explicit path-based categories (`group/subcategory`) support prefix filtering (`--category life`, `categories: ["work/*"]`) while keeping disk storage flat (`library/<id>/`):

- **`life/*`**: `daily-planning`, `finance-shopping`, `health-wellness`, `learning-growth`
- **`work/*`**: `writing-docs`, `research-info`, `data-spreadsheets`, `design-media`, `communication-ops`, `productivity-workflow`
- **`engineering/*`**: `frontend-ui`, `backend-api`, `testing-qa`, `devops-cloud`, `code-quality`, `data-ai-dev`
- **`agent/*`**: `skill-prompt`, `mcp-automation` · **`other/uncategorized`**

---

<details>
<summary><b>CLI Reference (Click to expand — all commands support <code>--workspace &lt;dir&gt;</code> and <code>--json</code>)</b></summary>

Exit codes: `0` OK, `1` Error, `2` Security Gate Blocked, `3` Duplicate Content.
If not installed via `pip`, replace `skill-bunker` with `python skill_bunker.py`.

- **Workspace & Demo**: `init`, `workspace show|use`, `demo`
- **Collect & Intake**: `wish add|list|remove|import-all`, `import-local` (dirs & `.zip`), `import-text` (pasted prompt/markdown), `import-git [--scan|--skill|--all]`, `import-url` (GitHub `tree`/`blob` full-dir/raw), `import-npx`, `ingest [--from]`, `new`
- **Audit, Index & Maintenance**: `audit`, `risk-review`, `collisions`, `budget`, `reindex`, `dashboard`, `check-updates` (works with or without Git), `update`, `backup` (secret-free ZIP + restore checklist), `doctor [--fix]`
- **Conservative Delete & Trash**: `delete <id> [--confirm <id>]`, `prune-rejected`, `trash list|restore|empty`
- **Compare & Recommend**: `compare [--save]`, `comparisons`, `supersede`, `catalog-brief [--category|--status|--pinned-only|--compact]`, `recommend <query> [--alt-query <translated>]`
- **Trial Isolation**: `activate`, `deactivate`, `active`
- **3-Way Customization**: `customize`, `diff [--mode 3way]`, `mark-merged`, `reset-custom <id> [--confirm <id>]`
- **Profiles & Sharing**: `profile list|check|create|edit|delete`, `export-curated` (with `ATTRIBUTIONS.md`), `pack export|import`
- **Deploy, Audit & Backport**: `scan-project <project_dir>`, `target init|add|add-project|list` (incl. `global-all`), `deploy [--local-only] [--trial]`, `deploy-profile`, `undeploy`, `installed` (managed + unmanaged disk scan), `deploy-status`, `sync`, `pull-back [--path] [--sync-siblings]`
- **Standalone LLM (Optional Mode 2)**: `llm config|show|test`, `ai analyze`, `ai triage`, `ai compare`, `ai recommend`

</details>

---

## Roadmap

- **Phase 1 (`v0.1.0`)**: Zero-dependency Python core engine + CLI + 6 built-in Agent meta-skills + 5-layer soft-delete `.trash/` safety + 6-stage bilingual workflow + rich offline HTML dashboard + 3-OS CI.
- **Phase 2 (Current — `v0.2.0`)**: Pre-built React + FastAPI interactive **Web Workbench** (`skill-bunker web`, zero Node.js at runtime), **Enterprise Governance** (`policy.json`, hash-bound approvals, append-only audit log, offline `eval-triggers`, `ci-check` PR gate), **Team Registry / Lockfile / Air-Gapped Bundles**, 5 role blueprints, and Docker Compose deployment for enterprise teams (`--mode team`).
- **Phase 3 (Planned)**: MCP Server mode and SSO/OIDC enterprise directory integration.

## Contributing & License

Contributions are welcome! See [CONTRIBUTING.md](./CONTRIBUTING.md) for architecture notes and running the 26-case stdlib test suite.

Released under the [MIT License](./LICENSE).
