# `skill-lab`

**An open-source AI Agent Skill Research Lab, Security Auditor, Evaluator, 3-Way Customizer, and Private Artifact Registry — built for both developers and everyday work/life Agent users.**

[简体中文文档 (README.zh-CN.md)](./README.zh-CN.md) · [Complete Step-by-Step User Guide (中文保姆级使用说明)](./docs/USER_GUIDE.md)

---

## Dual-Mode AI Architecture (Works With or Without API Keys!)

1. **Mode 1 — Host-Agent-Native (Recommended for everyday work/life users, ZERO API keys needed)**:
   Open your initialized vault in **Antigravity, Claude Code, Cursor, or Codex**. Your host client's built-in LLM automatically discovers `AGENTS.md` + 5 permanent `lab-*` management meta-skills and drives `skill-lab` via natural conversation.
2. **Mode 2 — Standalone BYOK / Local Ollama LLM (For batch triage, pure terminal & Phase 2 Web UI)**:
   Optionally run `skill-lab llm config --preset deepseek|openai|qwen|gemini|openrouter|ollama` (zero external Python deps, API key stored in gitignored `config/llm.local.json`) to unlock `skill-lab ai analyze`, `ai triage`, `ai compare`, and `ai recommend`.

---

## Why `skill-lab`?

Existing skill tools (`npx skills`, `runkids/skillshare`, `jiweiyeah/Skills-Manager`) excel at **installing and syncing** skills once you already trust them.

`skill-lab` fills the missing **R&D & Curation Layer** before deployment:

| Capability | `npx skills` | `skillshare` / `Skills-Manager` | **`skill-lab`** |
| :--- | :---: | :---: | :---: |
| Cold-storage vault (collect 100+ skills without bloating Agent context) | - | Partial | **Yes** |
| Layered security audit + plain-language explanations + activate/deploy gate | - | `skillshare` | **Yes (+ custom rules)** |
| Fast Triage funnel + 4D scoring (Safety / Quality / Reliability / Cost) | - | - | **Yes (`L0`–`L3` confidence)** |
| Multi-skill head-to-head comparison & `supersede` lineage | - | - | **Yes** |
| True offline 3-way diff (`base` / `upstream` / `custom`) | - | - | **Yes** |
| Scenario recommender (private vault first + anti-pitfall + web gap-fill) | - | - | **Yes (`catalog-brief` + CLI)** |
| Stealth project deploy via `.git/info/exclude` (`--local-only`) + `pull-back` | - | - | **Yes** |
| Copyright-safe community sharing (`Skill Pack` + `ATTRIBUTIONS.md`) | - | - | **Yes** |
| Broad 30–45 IDE syncing | Yes | **Best** | **Bridge via `export-curated`** |

---

## 60-Second Quickstart

### Option A — Zero-Git / Zero-Install (Recommended for non-developers & everyday Agent users)
1. Click **Code → Download ZIP** on GitHub and unzip into any folder (e.g. `D:\MySkillLab`).
2. Open that folder directly in **Antigravity, Claude Code, Cursor, or Codex**.
3. **Just start talking** — you don't even have to ask it to initialize first! Say *"Help me organize the skills on my computer"* or paste any GitHub skill URL.
   - The built-in `AGENTS.md`, `CLAUDE.md`, `skill_lab.py`, and 6 `lab-*` meta-skills auto-detect Python (offering 1-click install if missing), silently initialize `./vault/` in <1s, download GitHub repos via pure Python ZIP fallback (0 Git required), and keep you in the same folder with zero window switching.
   - To upgrade later, simply copy your `./vault/` folder into a freshly unzipped release.

### Option B — Developer CLI (`git clone` + `pip install`)
**Zero third-party Python dependencies** (Python 3.11+, works on Windows, macOS, and Linux):

```bash
git clone <your-repo-url> skill-lab
cd skill-lab
pip install --no-build-isolation -e .

# 1. Initialize your personal skill vault anywhere (or use `./vault`)
skill-lab init

# Or try a 10-second zero-risk demo workspace first:
skill-lab demo ./demo-vault
```

`skill-lab init` interactively lets you pick your vault folder, auto-detects installed AI Agent directories (Antigravity, Claude Code, Cursor, Codex, `.agents`), installs 6 built-in `lab-*` management meta-skills, and saves your default workspace pointer to `~/.skill-lab/config.json`.

---

## Zero-CLI Chat Mode (For Everyday Work & Life Users)

Open your initialized vault in **Antigravity, Claude Code, Cursor, or Codex** and just talk naturally — the 5 built-in `lab-*` meta-skills drive `skill-lab` automatically:

- **Collect & Inspect**: *"Import this GitHub skill URL, check if it's safe, and tell me what it actually does."*
- **Compare & Pick the Best**: *"Compare these 3 writing/React skills and tell me which one to keep or merge."*
- **Customize Safely**: *"Fork this skill into `custom/`, adapt it for Windows and Chinese output, and show me the diff."*
- **Scenario Recommendation**: *"I'm planning a Japan trip / building a FastAPI + React dashboard — recommend the best skill set from my vault and check for conflicts."*
- **Deploy Cleanly**: *"Install my curated profile into Project X without polluting its Git status."*

---

## Core Workflow & CLI Cheat Sheet

All commands support `--workspace <dir>` and `--json`. Exit codes: `0` OK, `1` Error, `2` Security Gate Blocked, `3` Duplicate Content.

- **Workspace & Demo**: `init`, `workspace show|use`, `demo`
- **Collect & Maintain**: `wish add|list|remove|import-all`, `import-local` (dirs & `.zip`), `import-text` (pasted prompt/markdown), `import-git [--scan|--skill|--all]`, `import-url`, `import-npx`, `ingest [--from]`, `new`, `check-updates`, `update`, `prune-rejected`, `backup`, `doctor [--fix]`
- **Audit & Dashboard**: `audit`, `risk-review`, `collisions`, `budget`, `reindex` (auto-refreshes `index/dashboard.html`), `dashboard`
- **Compare & Recommend**: `compare [--save]`, `comparisons`, `supersede`, `catalog-brief`, `recommend`
- **Trial Isolation**: `activate`, `deactivate`, `active`
- **3-Way Customization**: `customize`, `diff [--mode 3way]`, `mark-merged`, `reset-custom`
- **Profiles & Sharing**: `profile list|check`, `export-curated` (with `ATTRIBUTIONS.md`), `pack export|import`
- **Deploy & Backport**: `target init|add|list` (incl. `global-all`), `deploy [--local-only] [--trial]`, `deploy-profile`, `undeploy`, `installed`, `deploy-status`, `sync`, `pull-back`
- **Standalone LLM (Optional Mode 2)**: `llm config|show|test`, `ai analyze`, `ai triage`, `ai compare`, `ai recommend`

---

## Taxonomy (4 Groups · 18 Subcategories)

Explicit path-based categories (`group/subcategory`) support prefix filtering (`--category life`, `categories: ["work/*"]`) while keeping disk paths flat (`library/<id>/`):

- **`life/*`**: `daily-planning`, `finance-shopping`, `health-wellness`, `learning-growth`
- **`work/*`**: `writing-docs`, `research-info`, `data-spreadsheets`, `design-media`, `communication-ops`, `productivity-workflow`
- **`engineering/*`**: `frontend-ui`, `backend-api`, `testing-qa`, `devops-cloud`, `code-quality`, `data-ai-dev`
- **`agent/*`**: `skill-prompt`, `mcp-automation`
- **`other/uncategorized`**

---

## Roadmap

- **Phase 1 (Current)**: Zero-dependency Python core library + CLI + 5 built-in Agent meta-skills + offline HTML dashboard + 3-OS CI.
- **Phase 2 (Planned)**: FastAPI + React/Vite/TypeScript full-featured local Web Workbench (Monaco editor, interactive 3-way diff viewer, Compare Arena, Scenario Recommender UI) directly wrapping `src/skill_lab/services/*`.

## License

MIT — see [LICENSE](./LICENSE).
