---
name: bunker-intake-analyzer
description: >-
  Use this skill when the user wants to collect, scan, import, triage, organize, or statically
  analyze external AI Agent Skills (from GitHub URLs, repos, .zip archives, npx skills, local
  folders, wishlist, or existing global directories) to understand what they do, how to trigger
  them, and whether they are safe.
---

# Bunker Intake Analyzer（入库、快筛与静态拆解）

> **前置自检**：如果 `vault/.skill-bunker-root` 尚未创建且无默认工作区，先按 `bunker-bootstrap` 自动执行 `python skill_bunker.py init ./vault --set-default` 后立刻继续（全局未装 `skill-bunker` 时统一用 `python skill_bunker.py` 代替 `skill-bunker`）。

## 工作模式选择

1. **批量快筛模式（Fast Triage）**：当 `inbox` 有多个新入库 Skill 或用户丢来一个合集仓库时：
   - 若为合集仓库，先跑 `skill-bunker import-git <url> --scan --json`（无 Git 时自动走纯 Python GitHub ZIP 下载）预览候选列表、Token 与安全风险，让用户挑或导入待测项；
   - 对每个 `inbox` Skill 快速浏览 `SKILL.md` 与安全体检，用 10 秒给出：大白话 `summary`、初步分类（遵循 `config/categories.json` 分层 ID 如 `life/*` / `work/*` / `engineering/*` / `agent/*`），水货直接建议 `rejected` 并写 `rejection_reason`，有潜力的再进入深挖。
2. **精品深度拆解模式**：
   - 如尚未入库，支持多种通道收编进冷库：
     - 链接/仓库：`import-url` / `import-git` / `import-npx`
     - 本地目录或 `.zip`：`import-local`
     - 历史散落目录：`ingest --from`
     - **直接粘贴文章/Prompt 文本**：用户把在微信/小红书/知乎/博客看到的一段 Skill 或好 Prompt 直接贴在对话框里时，用 `import-text --name <slug> --description "..." --file <temp>`（或 `--text`）自动补齐 Frontmatter 入库体检！
   - 运行 `audit <id> --json` 与 `show <id> --json`，重点向用户用人话解读安全风险（含中/英文提示词注入检测）、原文语种（`en`/`zh`/`bilingual`）与平台/CLI/MCP 依赖；
   - 通读 `upstream/SKILL.md` 及所有 `scripts/`、`references/`，补全 `library/<id>/reports/analysis.md`（重点评估**原文语种、中文提问是否容易漏触发、以及是否容易被英文模板带偏输出英文/翻译腔**）；
   - 同步生成结构化 `library/<id>/reports/eval_cases.json`（至少 **4 条混合中/英文或中英混输 `should_trigger` 正例**以专门测试跨语种触发灵敏度、3 条 `should_not_trigger` 反例、1~2 条 `task_prompts`）；
   - 更新 `meta.json`：填写 `summary`、`category`、`tags`、`applicability`（`use_when`/`avoid_when`/`tech_stack`/`workflow_stage`/`skill_type`）、`caveats`（若英文原版容易漏触发或吐英文，务必写进 `caveats`），将状态推进为 `analyzed`、`eval_level` 设为 `L1`；
   - **🚨 大白话文案规范（非常重要，直接展示在看板卡片上）**：
     - **`summary`（能帮你干嘛）**：限 **15~28 个中文字**，像**朋友口头安利**一样说人话，严禁翻译腔和官腔！（❌ “基于多维度规范实现结构化文档自动化处理” → ✅ “把零散的工作笔记一键整理成条理清晰的周报”）
     - **`use_when`（什么时候用，2~3 条）**：每条 **≤ 12 字**，直接写具体日常动作（如“写周报/月报”、“整理会议纪要”）；
     - **`avoid_when`（啥时候别用，1~2 条）**：每条 **≤ 12 字**（如“写代码或画图用不上”）；
     - **`caveats`（避坑提醒）**：一句大白话（如“默认偏英文正式风，中文汇报建议微调语气”）；
   - 运行 `reindex` 与 `dashboard` 刷新总表与离线看板。
