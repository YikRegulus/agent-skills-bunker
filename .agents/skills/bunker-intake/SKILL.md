---
name: bunker-intake
description: >-
  Use this skill to initialize a skill-bunker vault (if missing), collect/import external AI Agent
  Skills (GitHub/GitLab/Gitee/skills.sh URLs, repos, .zip archives, npx skills, local folders,
  pasted text, or global directories), run fast triage, audit security risks, and write plain-language metadata.
---

# Bunker Intake（初始化、收录、快筛与安全体检）

> **命令前缀**：若本机已安装 `skill-bunker` 则直接用 `skill-bunker`，否则用根目录启动器 `python skill_bunker.py`（macOS/Linux 用 `python3 skill_bunker.py`）。

## 1. 隐式工作区检查
- 检查是否存在 `vault/.skill-bunker-root`（或运行 `python skill_bunker.py workspace show --json`）。
- 若尚未初始化：直接执行 `python skill_bunker.py init ./vault --json`（零外部写入，不写 `~/.skill-bunker/config.json`），一句话告知已建好 `./vault/` 后立刻继续当前任务。

## 2. 统一收录与快筛
- **统一入口 `add`**：`skill-bunker add <url|repo|npx|local-path|zip> [--scan] [--json]`，自动识别 `skills.sh`、GitHub/GitLab/Gitee URL、`.git` 仓库、本地目录、`.zip` 与 `npx` 包。
- **合集仓库快筛**：先跑 `skill-bunker add <url> --scan --json` 预览候选与风险，按需挑入冷库。
- **其他导入通道**：
  - 历史散落目录：`ingest --from <dir>`
  - 直接粘贴文章/Prompt：`new --name <slug> --description "..." --file <temp>`（或 `--text`）
- **80/20 快筛**：对 `inbox` 快速看 `SKILL.md` 与体检结果，水货直接建议标 `rejected` 并写 `rejection_reason`，有价值的再深挖。

## 3. 安全体检与大白话拆解
- 运行 `audit <id> --json` 与 `show <id> --json`，重点用人话解读风险命中（含中/英文提示词注入、硬编码密钥、`.env` 外发、隐藏 Unicode、高危 Git 绕过）、语种（`en`/`zh`/`bilingual`）与依赖。
- 遇到 `high` 风险未核验被安全门禁拦截（退出码 `2`）时，先解释命中项，**严禁**静默加 `--allow-high-risk` 绕过。
- 完善 `library/<id>/reports/analysis.md` 与 `meta.json`：
  - `summary`：15~28 个中文字大白话说明“能帮你干嘛”，忌翻译腔；
  - `category`：按 `config/categories.json` 分层（`work/*`、`engineering/*`、`agent/*`、`other/uncategorized`）；
  - `applicability`：`use_when`（2~3 条 ≤12 字动作）、`avoid_when`（1~2 条 ≤12 字）、`tech_stack`、`workflow_stage`、`skill_type`；
  - `caveats`：如英文原版易漏触发或吐英文，务必写明；
  - 状态推进为 `analyzed`、`eval_level` 设为 `L1`。
- 改动 `meta.json` 后运行 `skill-bunker reindex` 刷新索引（交互操作可在 `skill-bunker web` 中查看）。
