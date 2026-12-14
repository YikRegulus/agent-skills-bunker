# `skill-lab`

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/Runtime%20Deps-Zero%20(Stdlib%20Only)-16A34A)](#60-second-quickstart)
[![Cross-Platform](https://img.shields.io/badge/OS-Windows%20%7C%20macOS%20%7C%20Linux-4F46E5)](#60-second-quickstart)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B)](./LICENSE)

**An open-source AI Agent Skill Research Lab, Security Auditor, Evaluator, 3-Way Customizer, and Private Artifact Registry — built for both developers and everyday work/life Agent users.**

[简体中文文档 (README.zh-CN.md)](./README.zh-CN.md) · [Complete Step-by-Step User Guide (中文保姆级教程)](./docs/USER_GUIDE.md) · [Changelog](./CHANGELOG.md)

---

## 60-Second Quickstart

### Option A — Zero-Git, Zero-Install, Chat-First (Recommended for Everyday Users)

No Git, no `pip install`, no API key, and no manual setup required:

1. Click **`Code → Download ZIP`** on GitHub and unzip into any folder (e.g. `D:\MySkillLab`).
2. Open that folder directly in **Antigravity, Claude Code, Cursor, or Codex**.
3. **Just start talking** — paste a GitHub skill URL, paste a prompt you found online, or say:
   > *"Help me organize the skills on my computer"* / *"Recommend the best skills for this task: ..."*

What happens automatically behind the scenes:
- The built-in `AGENTS.md`, `CLAUDE.md`, zero-install launcher `skill_lab.py`, and **6 `lab-*` management meta-skills** detect Python 3.11+ (offering 1-click install if missing), silently initialize an isolated `./vault/` in `< 1s`, and fetch GitHub repos via a pure-Python ZIP/REST fallback (zero Git needed).
- Trial activations mount right into the opened workspace — zero window switching.
- To upgrade later, simply copy your `./vault/` folder into a freshly unzipped release.

### Option B — Developer CLI (`git clone` + Global Command)

Requires **Python 3.11+** (zero third-party runtime dependencies):

```bash
git clone https://github.com/<your-username>/skill-lab.git
cd skill-lab
python -m pip install --no-build-isolation -e .

# 1. Initialize your personal skill vault anywhere (or use ./vault)
skill-lab init

# Or spin up a 10-second zero-risk demo vault with offline dashboard:
skill-lab demo ./demo-vault
```

---

## What Makes `skill-lab` Different?

Existing tools (`npx skills`, `runkids/skillshare`, `jiweiyeah/Skills-Manager`) shine at **installing and syncing** skills you already trust.
`skill-lab` fills the missing **R&D, Safety, Evaluation, Customization & Recommendation Layer** before deployment — and bridges cleanly to them via `export-curated`:

| Capability | `npx skills` | `skillshare` / `Skills-Manager` | **`skill-lab`** |
| :--- | :---: | :---: | :---: |
| Cold-storage vault (collect 100+ skills without bloating Agent context) | - | Partial | **Yes** |
| Layered security audit (EN + ZH prompt injection & credential rules + gate) | - | `skillshare` | **Yes (+ custom rules)** |
| Fast Triage funnel + 4D scoring (`L0`–`L3` evidence levels) | - | - | **Yes** |
| Multi-skill head-to-head comparison, dual-channel collision radar & `supersede` | - | - | **Yes** |
| True offline 3-way diff (`base` / `upstream` / `custom`) + bilingual wrapper | - | - | **Yes** |
| Scenario & project-stack recommender (private vault first + anti-pitfall + web gap-fill) | - | - | **Yes (`--alt-query` bilingual)** |
| Stealth project deploy via `.git/info/exclude` (`--local-only`) + `pull-back` | - | - | **Yes** |
| 5-layer zero-accident deletion guard (`vault/.trash/` soft-delete & 1-click `restore`) | - | - | **Yes** |
| Bright offline interactive dashboard (in-modal Markdown preview & comparisons) | - | Web UI | **Yes (single HTML file)** |
| Broad 30–45 IDE syncing | Yes | **Best** | **Bridge via `export-curated`** |

---

## Key Highlights

- **Dual-Mode AI Architecture**:
  - **Mode 1 — Host-Agent-Native (Zero API Keys)**: Your IDE/Agent client drives `skill-lab` via `AGENTS.md` + 6 permanent `lab-*` meta-skills.
  - **Mode 2 — Optional Standalone LLM (`BYOK` / Local Ollama)**: Configure OpenAI, DeepSeek, Qwen, Gemini, OpenRouter, or local Ollama (`skill-lab llm config --preset ...`) for headless `ai analyze`, `ai triage`, `ai compare`, and `ai recommend` (keys stay in gitignored `config/llm.local.json`).
- **5-Layer Zero-Accident Deletion Safety**:
  - Soft-delete by default into `vault/.trash/` with 1-click `trash restore <id>` (covers `delete`, `prune-rejected`, `reset-custom`, `undeploy`, `profile delete`, and `ingest --clean-source`).
  - Dry-run preview by default + exact target name confirmation (`--confirm <exact-id>`).
  - Hard locks for `lab-*` meta-skills, starred (`pinned`), customized (`custom/`), externally deployed, or manually edited (`drifted`) external copies + strict path containment fence.
- **Full 6-Stage Bilingual (EN/ZH) Workflow**:
  - Chinese & English prompt-injection/exfiltration security rules, automatic `en`/`zh`/`bilingual` language detection, mixed-language trigger evals, dual-channel cross-language collision radar, lightweight bilingual-wrapper customization (zero-conflict 3-way merge), and fair dual-track `--alt-query` recommendation.
- **Offline Interactive Dashboard (`vault/index/dashboard.html`)**:
  - Light-first modern UI with dark mode toggle, auto-refreshed on every mutation, 4-tab in-modal Markdown reader (`Overview` / `Analysis` / `Trials` / `SKILL.md`), clickable multi-skill comparison reports, multi-select compare bar, live global/project deploy badges, and 1-click Agent prompt buttons.
- **4 Groups · 18 Subcategories Taxonomy**:
  - `life/*` (`daily-planning`, `finance-shopping`, `health-wellness`, `learning-growth`)
  - `work/*` (`writing-docs`, `research-info`, `data-spreadsheets`, `design-media`, `communication-ops`, `productivity-workflow`)
  - `engineering/*` (`frontend-ui`, `backend-api`, `testing-qa`, `devops-cloud`, `code-quality`, `data-ai-dev`)
  - `agent/*` (`skill-prompt`, `mcp-automation`) and `other/uncategorized`

---

## Just Talk to Your Agent (Everyday Examples)

- **Collect & Inspect**: *"Import this GitHub skill URL (or pasted prompt), check if it's safe, and explain what it does in plain language."*
- **Compare & Pick the Best**: *"Compare these 3 writing/React skills, highlight real differences, and tell me which one to keep or merge."*
- **Customize Safely**: *"Fork this skill into `custom/`, add a lightweight bilingual trigger & output wrapper so 3-way upstream merges stay clean, and show me the diff."*
- **Recommend for a Task or New Project**: *"Here is my full task prompt / new project domain — DO NOT execute it; recommend the best skill stack from my vault, warn me about past pitfalls, and save a project Profile."*
- **Deploy Globally or Stealthily**: *"Show me which skills are installed globally right now (`installed`), or stealth-install these 3 into Project X without touching its Git status."*

---

<details>
<summary><b>CLI Reference (Click to expand — all commands support <code>--workspace &lt;dir&gt;</code> and <code>--json</code>)</b></summary>

Exit codes: `0` OK, `1` Error, `2` Security Gate Blocked, `3` Duplicate Content.
If not installed via `pip`, replace `skill-lab` with `python skill_lab.py`.

- **Workspace & Demo**: `init`, `workspace show|use`, `demo`
- **Collect & Intake**: `wish add|list|remove|import-all`, `import-local` (dirs & `.zip`), `import-text` (pasted prompt/markdown), `import-git [--scan|--skill|--all]`, `import-url` (GitHub `tree`/`blob` full-dir/raw), `import-npx`, `ingest [--from]`, `new`
- **Audit, Index & Maintenance**: `audit`, `risk-review`, `collisions`, `budget`, `reindex`, `dashboard`, `check-updates` (works with or without Git), `update`, `backup` (secret-free ZIP + restore checklist), `doctor [--fix]`
- **Conservative Delete & Trash**: `delete <id> [--confirm <id>]`, `prune-rejected`, `trash list|restore|empty`
- **Compare & Recommend**: `compare [--save]`, `comparisons`, `supersede`, `catalog-brief [--category|--status|--pinned-only|--compact]`, `recommend <query> [--alt-query <translated>]`
- **Trial Isolation**: `activate`, `deactivate`, `active`
- **3-Way Customization**: `customize`, `diff [--mode 3way]`, `mark-merged`, `reset-custom <id> [--confirm <id>]`
- **Profiles & Sharing**: `profile list|check|create|edit|delete`, `export-curated` (with `ATTRIBUTIONS.md`), `pack export|import`
- **Deploy, Audit & Backport**: `target init|add|list` (incl. `global-all`), `deploy [--local-only] [--trial]`, `deploy-profile`, `undeploy`, `installed` (managed + unmanaged disk scan), `deploy-status`, `sync`, `pull-back [--path] [--sync-siblings]`
- **Standalone LLM (Optional Mode 2)**: `llm config|show|test`, `ai analyze`, `ai triage`, `ai compare`, `ai recommend`

</details>

---

## Roadmap

- **Phase 1 (Current — v0.1.0)**: Zero-dependency Python core engine + CLI + 6 built-in Agent meta-skills + 5-layer soft-delete `.trash/` safety + 6-stage bilingual workflow + rich offline HTML dashboard + 3-OS CI.
- **Phase 2 (Planned)**: Local interactive Web Workbench (FastAPI + React/Vite/TypeScript or lightweight local serve) directly wrapping the stateless `src/skill_lab/services/*` layer.

## Contributing & License

Contributions are welcome! See [CONTRIBUTING.md](./CONTRIBUTING.md) for architecture notes and running the 26-case stdlib test suite.

Released under the [MIT License](./LICENSE).
