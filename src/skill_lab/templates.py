"""Workspace scaffolding templates, 5 built-in lab-* meta-skills, report templates, and offline HTML dashboard."""

from __future__ import annotations

import html
import json
from typing import Any


def default_lab_config() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "single_description_token_warn": 150,
        "profile_metadata_token_warn": 2500,
        "collision_jaccard_warn": 0.25,
        "collision_jaccard_high": 0.45,
        "default_activate_mode": "copy",
        "default_project_deploy_mode": "copy",
        "default_global_deploy_mode": "copy",
    }


def default_categories_config() -> dict[str, Any]:
    return {
        "groups": [
            {"id": "life", "label": "个人生活助手", "en_label": "Personal Life"},
            {"id": "work", "label": "职场工作助手", "en_label": "Work & Office"},
            {"id": "engineering", "label": "研发工程", "en_label": "Engineering"},
            {"id": "agent", "label": "Agent 生态", "en_label": "Agent Ecosystem"},
            {"id": "other", "label": "其他", "en_label": "Other"},
        ],
        "categories": [
            {"id": "life/daily-planning", "group": "life", "label": "日常与出行规划", "description": "旅行攻略、行程安排、活动筹备、生活琐事"},
            {"id": "life/finance-shopping", "group": "life", "label": "财务记账与消费决策", "description": "家庭记账、预算理财、购物比价、选品避坑"},
            {"id": "life/health-wellness", "group": "life", "label": "健康运动与饮食", "description": "食谱搭配、健身训练计划、作息与习惯养成"},
            {"id": "life/learning-growth", "group": "life", "label": "学习笔记与知识管理", "description": "读书总结、外语学习、知识卡片、考证/面试复习"},
            {"id": "work/writing-docs", "group": "work", "label": "写作与文档处理", "description": "Word/PPT/PDF、周报纪要、公文报告、润色翻译"},
            {"id": "work/research-info", "group": "work", "label": "信息调研与资料整理", "description": "竞品分析、行业调研、文献综述、长文/新闻摘要"},
            {"id": "work/data-spreadsheets", "group": "work", "label": "数据分析与表格报表", "description": "Excel/CSV 清洗、SQL 查询、图表报表、经营分析"},
            {"id": "work/design-media", "group": "work", "label": "设计创意与多媒体", "description": "生图提示词、流程图/架构图、UI/UX、短视频脚本"},
            {"id": "work/communication-ops", "group": "work", "label": "沟通协作与社媒运营", "description": "邮件起草、公众号/小红书/X 内容运营、演讲汇报"},
            {"id": "work/productivity-workflow", "group": "work", "label": "效率工具与项目管理", "description": "日程管理、任务拆解、SOP 梳理、跨应用办公自动化"},
            {"id": "engineering/frontend-ui", "group": "engineering", "label": "前端与界面开发", "description": "React/Vue/Next.js/CSS/交互与性能优化"},
            {"id": "engineering/backend-api", "group": "engineering", "label": "后端与系统架构", "description": "Python/Go/Java/API 设计/数据库/架构"},
            {"id": "engineering/testing-qa", "group": "engineering", "label": "测试与质量保障", "description": "单元测试、E2E 自动化、Mock、回归与排错"},
            {"id": "engineering/devops-cloud", "group": "engineering", "label": "运维部署与云原生", "description": "Docker、K8s、CI/CD、服务器脚本、线上排障"},
            {"id": "engineering/code-quality", "group": "engineering", "label": "代码审查与安全重构", "description": "PR Review、代码规范、架构重构、安全审计"},
            {"id": "engineering/data-ai-dev", "group": "engineering", "label": "数据工程与 AI 开发", "description": "LLM 应用、RAG、Agent 开发、爬虫与数据管道"},
            {"id": "agent/skill-prompt", "group": "agent", "label": "Skill 与 Prompt 工程", "description": "Skill 编写与评测、Prompt 调优、Rules 规则设计"},
            {"id": "agent/mcp-automation", "group": "agent", "label": "MCP 与跨端自动化", "description": "MCP Server 接入、浏览器/桌面自动化、多 Agent 协同"},
            {"id": "other/uncategorized", "group": "other", "label": "未分类", "description": "刚入库尚未归类的默认项"},
        ],
    }


def default_profiles_config() -> dict[str, Any]:
    return {
        "profiles": {
            "curated-all": {
                "description": "全部已采纳与自改的精选 Skill",
                "variant_preference": "custom_first",
                "include": [],
                "exclude": [],
                "match": {
                    "statuses": ["adopted", "customized"],
                    "categories": [],
                    "tags": [],
                },
            },
            "life-assistant": {
                "description": "个人生活助手精选包（life/*）",
                "variant_preference": "custom_first",
                "include": [],
                "exclude": [],
                "match": {
                    "statuses": ["adopted", "customized"],
                    "categories": ["life/*"],
                    "tags": [],
                },
            },
            "work-essentials": {
                "description": "职场办公核心包（work/* + agent/*）",
                "variant_preference": "custom_first",
                "include": [],
                "exclude": [],
                "match": {
                    "statuses": ["adopted", "customized"],
                    "categories": ["work/*", "agent/*"],
                    "tags": [],
                },
            },
            "engineering-core": {
                "description": "研发工程精选包（engineering/*）",
                "variant_preference": "custom_first",
                "include": [],
                "exclude": [],
                "match": {
                    "statuses": ["adopted", "customized"],
                    "categories": ["engineering/*"],
                    "tags": [],
                },
            },
        }
    }


def default_audit_rules_config() -> dict[str, Any]:
    return {
        "disabled_rules": [],
        "custom_rules": [],
    }


def default_wishlist_config() -> dict[str, Any]:
    return {"items": []}


def default_targets_example() -> dict[str, Any]:
    return {
        "targets": {
            "global-agents": {
                "scope": "global",
                "mode": "copy",
                "paths": ["~/.agents/skills"],
                "description": "Open Agent Skills standard global directory",
            },
            "global-antigravity": {
                "scope": "global",
                "mode": "copy",
                "paths": ["~/.gemini/config/skills"],
                "description": "Antigravity global skills directory",
            },
            "global-claude": {
                "scope": "global",
                "mode": "copy",
                "paths": ["~/.claude/skills"],
                "description": "Claude Code global skills directory",
            },
            "global-cursor": {
                "scope": "global",
                "mode": "copy",
                "paths": ["~/.cursor/skills"],
                "description": "Cursor global skills directory",
            },
            "global-codex": {
                "scope": "global",
                "mode": "copy",
                "paths": ["~/.codex/skills"],
                "description": "Codex global skills directory",
            },
            "example-project": {
                "scope": "project",
                "mode": "copy",
                "paths": [
                    "/path/to/my-project/.agents/skills",
                    "/path/to/my-project/.claude/skills",
                ],
                "description": "Example multi-IDE target group for a single project",
            },
        }
    }


WORKSPACE_GITIGNORE = """__pycache__/
*.py[cod]
.venv/
*.egg-info/
.skill-lab/
config/targets.local.json
config/llm.local.json
dist/
playground/*
!playground/README.md
.agents/skills/*
!.agents/skills/lab-*/
.DS_Store
Thumbs.db
"""


def default_llm_example() -> dict[str, Any]:
    return {
        "base_url": "https://api.deepseek.com/v1",
        "api_key": "YOUR_API_KEY_HERE",
        "model": "deepseek-chat",
        "timeout": 90,
        "temperature": 0.2,
    }

PLAYGROUND_README = """# Playground（技能试用沙箱）

用于存放单 Skill 实测或同类 Skill A/B 对比时的轻量样例与产出。
具体试验子目录（如 `playground/<skill-id>-2026-12-14/`）默认被 `.gitignore` 忽略，不会污染 Git 仓库；重要实测结论请沉淀在 `library/<skill-id>/reports/trials.md` 与 `comparisons/<slug>.md`。

对于复杂工程类 Skill，也可以直接通过 `skill-lab deploy <id> --to <real-project> --local-only --trial` 在真实业务项目中无痕灰度试用（自动写入 `.git/info/exclude`，用完 `undeploy` 一键撤出）。
"""

WORKSPACE_AGENTS_MD = """# Skill Lab — Agent 协作总纲

本仓库是一个 **AI Agent Skill 评测实验室与个人制品库（由 `skill-lab` 管理）**，面向所有兼容 `.agents/skills` 的 Agent（Antigravity、Claude Code、Cursor、Codex 等）。

## 核心铁律

1. **冷库隔离**：所有收集来的 Skill 统一归档在 `library/<id>/`（默认不自动加载进上下文）。严禁把未调研的外部 Skill 长期堆在 `.agents/skills/`；试用结束后务必执行 `skill-lab deactivate`。
2. **保护内置元 Skill**：`.agents/skills/lab-*` 是本实验室常驻管理元 Skill，严禁删除或卸载。
3. **安全门禁优先**：任何 Skill 均可安全收入冷库做静态分析；但 `high` 风险且未核验的 Skill 在 `activate`/`deploy` 前必须向用户解释命中项与人话风险，经用户确认或魔改清除风险后再放行。
4. **上游只读 + 三方魔改**：严禁直接修改 `library/<id>/upstream/` 或 `base/`。任何局部调整必须先执行 `skill-lab customize <id>` 后在 `custom/` 中进行。
5. **80/20 渐进评测**：批量面对 `inbox` 时优先做极速快筛（Fast Triage），只对有潜力的精品做完整 `analysis.md`、`eval_cases.json` 与实测，不强迫填满无意义字段。
6. **变更同步索引**：修改 `meta.json` 或 `comparisons/` 后务必运行 `skill-lab reindex`（需要刷新离线看板时加跑 `skill-lab dashboard`）。

## 5 个内置管理元 Skill 分工

- `lab-intake-analyzer`：收录（URL/Git/npx/本地/wishlist/逆向收编）、批量快筛（Fast Triage）、深度静态拆解、安全/依赖解读、生成 `analysis.md` + `eval_cases.json` + 中文能力画像。
- `lab-trial-evaluator`：沙箱或真实项目无痕灰度实测（Baseline vs Skill 增量对比 + 4 维评分）+ 同类多 Skill 横向对比与择优（`compare` / `supersede`）。
- `lab-skill-customizer`：派生 `base/`+`custom/` 局部微调、跨平台适配、同类精华融合、三方 Diff 辅助合并（`mark-merged`）与业务项目 `pull-back` 回流。
- `lab-distributor`：Profile 组包、冲突雷达与 Token 预算体检、共享/无痕部署（`--local-only`）、`undeploy`、`sync`、`export-curated` 与 `pack export/import`。
- `lab-skill-recommender`：面对用户的真实生活/职场/研发需求，拆槽后调 `skill-lab catalog-brief` 做全库语义精排、避坑提醒、外网缺口补全与整队联合体检。
"""

META_SKILLS: dict[str, str] = {
    "lab-bootstrap": """---
name: lab-bootstrap
description: >-
  Use this skill on first-time setup, when the user asks to initialize/setup skill-lab, OR
  automatically whenever the workspace is not yet initialized (even if the user directly asks
  to organize, import, audit, or recommend skills right after unzipping the project).
---

# Lab Bootstrap（零门槛开箱初始化与环境自愈）

> **命令前缀约定**：若本机已安装 `skill-lab` 则直接用 `skill-lab`，否则直接使用根目录零安装启动器 `python run.py`（macOS/Linux 用 `python3 run.py`），**全程不需要安装 Git 或运行 `pip install`**。

## 步骤 1：静默检查 Python 3.11+（缺失则主动帮用户装好）
1. 执行 `python --version`（或 `python3 --version`）。
2. 若未安装或版本 < 3.11：用通俗人话说明需要 Python 3.12 驱动安全体检与看板，征求用户同意后直接调用系统包管理器安装：
   - Windows：`winget install -e --id Python.Python.3.12`
   - macOS：`brew install python@3.12`
   - Linux：`sudo apt-get update && sudo apt-get install -y python3`

## 步骤 2：判断是否需要隐式初始化
1. 检查当前目录下是否存在 `vault/.skill-lab-root`，或执行 `python run.py workspace show --json` 查看是否已有激活工作区。
2. **情况 A（用户没提初始化，直接说了具体任务如“帮我整理 skill / 看看这个链接”）**：
   - 立刻自动执行 `python run.py init ./vault --set-default --json`；
   - 一句话告知“已为你自动在 `./vault/` 创建好个人技能库”，**紧接着在当前回合直接完成用户的实际请求**，不要中断！
3. **情况 B（用户明确说“帮我初始化 / 设置项目”）**：
   - 确认技能库存放路径（默认推荐当前目录下的 `./vault/`，与源码隔离，将来下新版 ZIP 只需把 `vault/` 整夹拷走即可无损升级；也支持用户指定任意其他文件夹）；
   - 执行 `python run.py init <path> --set-default --json`（如电脑装了 Git 且用户想私有仓库备份，可加 `--git`）；
   - 展示自动探测到的本机 AI 工具目录（Antigravity / Claude Code / Cursor / Codex / `.agents`），询问是否要：
     1) 一键逆向收编电脑里已散落的历史 Skill（`ingest --from <target>`）；
     2) 或先生成 3 个示范 Skill 体验离线看板（双击打开 `vault/index/dashboard.html`）。
""",
    "lab-intake-analyzer": """---
name: lab-intake-analyzer
description: >-
  Use this skill when the user wants to collect, scan, import, triage, organize, or statically
  analyze external AI Agent Skills (from GitHub URLs, repos, .zip archives, npx skills, local
  folders, wishlist, or existing global directories) to understand what they do, how to trigger
  them, and whether they are safe.
---

# Lab Intake Analyzer（入库、快筛与静态拆解）

> **前置自检**：如果 `vault/.skill-lab-root` 尚未创建且无默认工作区，先按 `lab-bootstrap` 自动执行 `python run.py init ./vault --set-default` 后立刻继续（全局未装 `skill-lab` 时统一用 `python run.py` 代替 `skill-lab`）。

## 工作模式选择

1. **批量快筛模式（Fast Triage）**：当 `inbox` 有多个新入库 Skill 或用户丢来一个合集仓库时：
   - 若为合集仓库，先跑 `skill-lab import-git <url> --scan --json`（无 Git 时自动走纯 Python GitHub ZIP 下载）预览候选列表、Token 与安全风险，让用户挑或导入待测项；
   - 对每个 `inbox` Skill 快速浏览 `SKILL.md` 与安全体检，用 10 秒给出：一句话中文 `summary`、初步分类（遵循 `config/categories.json` 分层 ID 如 `life/*` / `work/*` / `engineering/*` / `agent/*`），水货直接建议 `rejected` 并写 `rejection_reason`，有潜力的再进入深挖。
2. **精品深度拆解模式**：
   - 如尚未入库，优先用 `import-url` / `import-git` / `import-npx` / `import-local`（原生支持 `.zip` 压缩包）/ `ingest --from` 收编进冷库；
   - 运行 `audit <id> --json` 与 `show <id> --json`，重点向用户用人话解读安全风险与平台/CLI/MCP 依赖；
   - 通读 `upstream/SKILL.md` 及所有 `scripts/`、`references/`，补全 `library/<id>/reports/analysis.md`；
   - 同步生成结构化 `library/<id>/reports/eval_cases.json`（至少 3 条 `should_trigger` 正例、3 条 `should_not_trigger` 反例、1~2 条 `task_prompts`）；
   - 更新 `meta.json`：填写 `summary`、`category`、`tags`、`applicability`（`use_when`/`avoid_when`/`tech_stack`/`workflow_stage`/`skill_type`）、`caveats`，将状态推进为 `analyzed`、`eval_level` 设为 `L1`；
   - 运行 `reindex` 更新总表（必要时加跑 `dashboard` 刷新离线 HTML 看板）。
""",
    "lab-trial-evaluator": """---
name: lab-trial-evaluator
description: >-
  Use this skill when the user wants to test or evaluate an imported skill (in playground or
  stealth canary trial in a real project), score its 4D quality, or compare multiple similar
  skills head-to-head to pick the best one or merge their strengths.
---

# Lab Trial Evaluator（双轨实测与同类横评择优）

> **前置自检**：若尚未初始化工作区，先按 `lab-bootstrap` 自动执行 `python run.py init ./vault --set-default` 后继续（未全局安装时用 `python run.py` 代替 `skill-lab`）。

## 场景 A：单品双轨实测

1. **选择试用轨道**：
   - **独立/通用型 Skill**（写作、调研、生活规划、单文件代码）：执行 `skill-lab activate <id>`（提醒：部分 Agent 需新开会话或显式读取 `.agents/skills/<id>/SKILL.md` 生效），在 `playground/<id>-<date>/` 准备贴合样例；
   - **复杂工程型 Skill**：引导使用 `skill-lab deploy <id> --to <project-target> --local-only --trial` 无痕灰度挂进真实项目（写入 `.git/info/exclude`，绝不污染团队 Git）。
2. **锚定增量价值（Delta over Baseline）**：
   - 结合 `reports/eval_cases.json` 测试正反例触发是否准确；
   - 对比「不开 Skill 裸跑」vs「开启 Skill」的真实差异，重点识别废话率高、指导过时或平台不兼容等 `caveats`；
3. **沉淀实测结论**：
   - 写入 `library/<id>/reports/trials.md`；
   - 通过 `skill-lab meta <id>` 记录 **4 维评分（`safety` / `quality` / `reliability` / `cost` + `overall`，1~5 分）**、`caveats`、将 `eval_level` 升级为 `L2`（真实项目长期跑稳后升 `L3`）并更新最终状态（`adopted` / `customized` / `rejected` / `archived`）；
   - 试用结束后务必执行 `skill-lab deactivate <id>`（或对灰度项目执行 `undeploy`）保持环境洁净，并运行 `skill-lab reindex`。

## 场景 B：同类多 Skill 横向对比与择优

1. 运行 `skill-lab compare <id1> <id2> [id3...] --save <topic-slug> --json`，生成结构对照与 `comparisons/<topic-slug>.md`。
2. 通读各候选 Skill 原文与实测表现，在 `comparisons/<topic-slug>.md` 补齐：
   - 4~6 个细分能力子项对照表（强 / 中 / 弱 / 无）；
   - 相似点、核心差异与各自最佳使用场景；
   - 明确给出 **3 种标准处置结论之一**：
     - `strict_dominance`（严格支配）→ 执行 `skill-lab supersede <loser> --by <winner> --reason "..."`；
     - `complementary`（互补共存）→ 保留两者，细化各自 `applicability.use_when`/`avoid_when` 并微调触发描述防冲突；
     - `merge_recommended`（融合精华）→ 交给 `lab-skill-customizer` 以胜出者为基底派生 `custom/` 吸收另一方亮点，随后 `supersede` 并注明精华已融合。
""",
    "lab-skill-customizer": """---
name: lab-skill-customizer
description: >-
  Use this skill when the user wants to locally customize, translate, slim down, fix Windows/OS
  compatibility, merge strengths from another skill, resolve upstream updates via 3-way diff,
  or pull back improvements made inside another project.
---

# Lab Skill Customizer（双轨局部魔改与三方合并）

> **前置自检**：若尚未初始化工作区，先按 `lab-bootstrap` 自动执行 `python run.py init ./vault --set-default` 后继续（未全局安装时用 `python run.py` 代替 `skill-lab`）。

## 标准定制流程

1. **严禁直接修改 `upstream/` 或 `base/`**。先运行 `skill-lab customize <id>`，自动派生 `base/`（只读基线）与 `custom/`（工作副本）。
2. 按用户需求精确修改 `library/<id>/custom/` 中的 `SKILL.md` 或脚本（例如：改中文输出习惯、收窄过宽的 `description` 防抢触发、替换 Bash 脚本为跨平台 Python、删除高危脚本、吸收同类 Skill 的精华规则）。
3. 改完后必须执行验证：
   - `skill-lab audit <id> --variant custom --json`（确认无新增安全风险或已消除原版高危项）；
   - `skill-lab diff <id> --mode upstream-custom` 向用户清晰展示改动；
   - 将状态更新为 `customized` 并运行 `skill-lab reindex`。

## 上游更新三方合并

- 当 `meta.json` 标记 `upstream_updated: true` 时，运行 `skill-lab diff <id> --mode 3way --json`：
  - 先看 `base -> upstream`（上游新版改了什么）；
  - 对照 `base -> custom`（你当初魔改了什么）；
  - 将上游有价值的修复智能合入 `custom/` 而不丢弃个人定制，用户确认后执行 `skill-lab mark-merged <id>` 推进基线。

## 业务项目反向回流

- 当 `skill-lab deploy-status` 提示某业务项目出现 `drifted` 且用户想保留业务项目里的调优成果时：
  - 先执行 `skill-lab pull-back <id> --from <target>` 预览 Diff；
  - 确认后加 `--apply` 回流至 `custom/`，并可视实战表现将 `eval_level` 升级为 `L3`。
""",
    "lab-distributor": """---
name: lab-distributor
description: >-
  Use this skill when the user wants to organize skill Profiles, check context token budgets
  and trigger collisions, deploy/sync/undeploy curated skills to global directories or specific
  projects (including stealth --local-only mode), export to skillshare/Skills-Manager, or share
  a Skill Pack.
---

# Lab Distributor（组包体检、分发同步与社区分享）

> **前置自检**：若尚未初始化工作区，先按 `lab-bootstrap` 自动执行 `python run.py init ./vault --set-default` 后继续（未全局安装时用 `python run.py` 代替 `skill-lab`）。

## 分发前必做体检

1. 运行 `skill-lab target list --json` 确认可用全局或项目目标（支持单目标多 IDE 路径组）。
2. 分发组合前先跑 `skill-lab profile check <name> --json`（或对指定列表跑 `collisions` + `budget`），重点核查：
   - 是否存在高危未核验 Skill；
   - 常驻 `metadata_tokens` 是否超出预算；
   - 组合内部是否存在 `description` 触发冲突；
   - 是否缺少本机 CLI 工具或存在平台不兼容提示。

## 安全且干净的分发策略

- **团队/公司业务项目（不想污染 Git）**：优先使用 `skill-lab deploy <id> --to <target> --local-only`（或 `deploy-profile ... --local-only`），自动写入目标仓库 `.git/info/exclude`；不再需要时执行 `undeploy` 一键无痕撤出。
- **团队共享项目**：使用默认 `copy` 模式，便于随项目提交 Git。
- **本机全局目录**：默认 `copy`，需要实时同步实验室改动时可选 `--mode link`（Windows 用 NTFS Junction，macOS/Linux 用 Symlink）。
- **日常巡检**：定期跑 `skill-lab deploy-status` 检查 `outdated` / `drifted` / `missing`，按需 `sync` 或 `pull-back`。

## 外部工具桥接与社区分享

- 对接 `runkids/skillshare` 或 `jiweiyeah/Skills-Manager`：运行 `skill-lab export-curated [--profile <name>]` 生成扁平目录与 `ATTRIBUTIONS.md`。
- 分享精选清单给朋友/开源社区（零版权风险）：运行 `skill-lab pack export <profile> -o <file>.json`；导入他人清单运行 `skill-lab pack import <file>.json`。
""",
    "lab-skill-recommender": """---
name: lab-skill-recommender
description: >-
  Use this skill whenever the user: (1) describes a real-world personal life, workplace, or
  software engineering scenario; (2) pastes a complete long task prompt and asks which skill(s)
  fit it ("帮我推荐适合的skill"); OR (3) introduces a new/existing project, business domain, or
  long-term workspace goal and wants a curated skill stack / Profile blueprint for that project.
  NEVER execute the pasted task itself; strictly analyze the prompt or project domain to recommend
  skills from the private vault first, warn about past pitfalls, mark slots needing no extra skill,
  and fill gaps from the web.
---

# Lab Skill Recommender（单次任务提示词 & 项目/领域长期配装推荐）

> **前置自检**：若尚未初始化工作区，先按 `lab-bootstrap` 自动执行 `python run.py init ./vault --set-default` 后继续（未全局安装时用 `python run.py` 代替 `skill-lab`）。

## 🚨 铁律：绝不误执行用户粘贴的任务正文！
当用户粘贴了一大段完整任务提示词，或介绍一个项目蓝图并在开头/末尾说“帮我推荐适合的 skill / 该装哪些 skill”时：
- **严禁直接动手完成那段提示词里的业务任务**（不要写业务代码、不要生成那份报告/攻略）；
- 把整段输入纯粹视为**待分析的需求或项目画像**，严格按以下流程输出选型与配队方案。

## 步骤 1：识别推荐类型并拆槽
先判断属于以下哪类场景（可组合）：
- **场景 A（单次具体任务 / 粘贴完整长提示词）**：从提示词中提取目标、交付物格式（Word/Excel/PDF/PPT/代码/图表）、技术栈、隐含阶段与约束，拆出 **2~4 个即时能力槽**。
- **场景 B（新建项目 / 业务领域长期配装）**：
  - 根据用户描述的项目定位、目标受众、核心业务/领域（如跨境电商运营、自媒体内容矩阵、个人理财知识库、SaaS 全栈研发等）——若用户提供了已有项目路径，可顺手只读查看其 `README.md` / `package.json` / `pyproject.toml` 快速识别技术栈与目录结构；
  - 将项目拆解为 **「常驻核心层（高频必装，控制常驻 Token、严防冲突）」** 与 **「按需阶段层（仅特定环节启用）」** 两层能力槽。

## 步骤 2：全库语义精排（Private Vault First）
- 运行 `skill-lab catalog-brief --json`（或 `python run.py catalog-brief --json`）一次性通览私有库能力画像（大规模 >150 可配合 `recommend "<子需求>" --stage --stack --json`）；
- **严格遵守 4 条精排原则**：
  1. 尊重 `applicability.avoid_when` 反向排除边界；
  2. 明确标出每个推荐项的证据等级（`[L3 实战验证]` > `[L2 沙箱实测]` > `[L1 仅静态分析，建议先试]` > `[L0 待看]`）；
  3. 强制附带该 Skill 的 `caveats` 注意事项，并说明优先用 `custom` 还是 `upstream`；
  4. **诚实精简**：若某个子槽通用大模型原生已经足够强、装 Skill 反而浪费 Token，明确标出 **`[无需额外 Skill，大模型原生直出即可]`**。

## 步骤 3：库内候补、历史避坑与外网缺口补全
- **库内候补**：列出库里已收但尚未实测的高相关候选；
- **历史避坑**：若某相关 Skill 在库里曾标为 `rejected`，高亮提醒淘汰原因及 `superseded_by` 替代品；
- **外网缺口补全（含冷启动空库兼容）**：若私有库为空或某些槽位尚未覆盖，坦诚说明库内现状，针对真正需要 Skill 的空白槽位结合 `find-skills` / `skills.sh` / GitHub 补充 1~3 个高口碑外网候选，附一键入库命令（`import-npx` / `import-url`），并主动询问用户是否需要立刻帮忙入库体检。

## 步骤 4：整队联合体检与一键落地
- 对最终推荐的小队做语义冲突复核 + `collisions` / `budget`（估算常驻总 Token 与缺失 CLI 依赖）；
- **单次任务场景**：给出直接可执行的 `activate` 或 `deploy` 命令；
- **项目/领域长期配装场景**：主动建议将常驻核心包保存为 `config/profiles.json` 中的一个项目专属 Profile（如 `proj-<name>`），并给出 `target add` + `deploy-profile <profile> --to <project> [--local-only]` 一键整包落地命令，方便后续长期 `sync` 演进。
""",
}


def render_analysis_template(meta: dict[str, Any]) -> str:
    sec = (meta.get("security") or {}).get("upstream") or {}
    env = (meta.get("environment") or {}).get("upstream") or {}
    metrics = (meta.get("metrics") or {}).get("upstream") or {}
    findings = sec.get("findings") or []

    findings_lines = []
    if findings:
        for f in findings[:20]:
            findings_lines.append(
                f"- **[{f['severity'].upper()}] `{f['rule_id']}`** (`{f['file']}:{f['line']}`): {f['plain_explanation']} (`{f['snippet']}`)"
            )
    else:
        findings_lines.append("- 未命中静态高/中危规则（仍建议通读脚本后激活）。")

    cli_list = ", ".join(env.get("detected_cli_tools") or []) or "无明显外部 CLI 依赖"
    env_list = ", ".join(env.get("detected_env_vars") or []) or "无明显必需环境变量"
    manifests = ", ".join(env.get("has_script_manifests") or []) or "无"

    return f"""# 静态调研分析：`{meta['id']}`

> 状态：`{meta.get('status', 'inbox')}` | 证据等级：`{meta.get('eval_level', 'L0')}` | 分类：`{meta.get('category', 'other/uncategorized')}` | License：`{(meta.get('source') or {}).get('license', 'Unknown')}`

## 1. 一句话定位
- （待 `lab-intake-analyzer` 或人工填写）

## 2. 适用场景与不适用边界
- **适用场景（use_when）**：
  - 待补充
- **不适用边界（avoid_when）**：
  - 待补充

## 3. 触发机制与典型用法
- **原文 Description**：`{meta.get('description', '')}`
- **推荐正例触发问法（3 条，同步写入 `eval_cases.json`）**：
  1. 待补充
  2. 待补充
  3. 待补充
- **反例防误触问法（3 条）**：
  1. 待补充
  2. 待补充
  3. 待补充

## 4. 体量、环境与依赖体检（自动生成）
- **Token 估算**：常驻描述 `~{metrics.get('metadata_tokens', 0)}` tokens | `SKILL.md` 正文 `~{metrics.get('skill_md_tokens', 0)}` tokens | 全包总计 `~{metrics.get('total_bundle_tokens', 0)}` tokens
- **文件结构**：共 `{metrics.get('file_count', 0)}` 个文件 | 含脚本：`{metrics.get('has_scripts', False)}` | 含参考文档：`{metrics.get('has_references', False)}`
- **平台兼容性**：`{env.get('os_compat', 'cross_platform')}`（脚本依赖清单：`{manifests}` | 提及 MCP：`{env.get('mentions_mcp', False)}`）
- **探测到的外部 CLI**：{cli_list}
- **探测到的环境变量**：{env_list}

## 5. 安全审计明细（自动生成，等级：`{sec.get('risk_level', 'low')}`）
{chr(10).join(findings_lines)}

## 6. 初步试用与改造建议
- 待补充
"""


def render_trials_template(meta: dict[str, Any]) -> str:
    return f"""# 实测评测记录：`{meta['id']}`

## 4 维评分汇总（1–5 分）
- **Safety（安全性）**：待评
- **Quality（对比裸跑的效果增益）**：待评
- **Reliability（触发精准度与指令遵循度）**：待评
- **Cost（Token 与耗时性价比）**：待评
- **Overall（综合推荐度）**：待评

## 实测记录模板

### 试验 1：YYYY-MM-DD（沙箱 / 真实项目无痕灰度）
- **测试变体**：`upstream` / `custom`
- **测试任务 Prompt**：
- **Baseline（不开 Skill 裸跑）表现**：
- **With-Skill（开启 Skill）表现与真实增量价值（Delta）**：
- **触发正反例验证结果**：
- **发现的踩坑点 / 局限（同步写入 `meta.json` `caveats`）**：
- **结论与处置**：`adopted` / `customized` / `rejected` / `archived`
"""


def render_eval_cases_template(meta: dict[str, Any]) -> dict[str, Any]:
    return {
        "skill_id": meta["id"],
        "should_trigger": [],
        "should_not_trigger": [],
        "task_prompts": [],
    }


def render_new_skill_md(skill_id: str, description: str, license_name: str = "MIT") -> str:
    desc = description.strip() or f"Use this skill when the user asks to perform {skill_id} workflows."
    return f"""---
name: {skill_id}
description: >-
  {desc}
license: {license_name}
---

# {skill_id}

## When to Use
- Describe the concrete user scenarios where this skill adds clear value over a baseline prompt.

## Workflow
1. Step 1
2. Step 2
3. Verify the output before concluding.
"""


def render_comparison_markdown(
    slug: str,
    title: str,
    rows: list[dict[str, Any]],
    common_terms: list[str],
    unique_terms: dict[str, list[str]],
    pairwise: list[dict[str, Any]],
    created_at: str,
) -> str:
    header = "| Skill ID | 分类 | 状态 | 证据等级 | 综合分 | 常驻/正文/全包 Token | 安全风险 | 平台兼容 | 脚本/参考 |"
    sep = "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |"
    table_lines = [header, sep]
    for r in rows:
        score = r.get("overall") if r.get("overall") is not None else "-"
        tok = f"{r['metadata_tokens']} / {r['skill_md_tokens']} / {r['total_bundle_tokens']}"
        sr = f"{'Y' if r['has_scripts'] else 'N'} / {'Y' if r['has_references'] else 'N'}"
        table_lines.append(
            f"| `{r['id']}` | `{r['category']}` | `{r['status']}` | `{r['eval_level']}` | {score} | {tok} | `{r['risk_level']}` | `{r['os_compat']}` | {sr} |"
        )

    unique_lines = [
        f"- **`{sid}` 独有侧重词**：{', '.join(terms[:15]) if terms else '（无明显独有词）'}"
        for sid, terms in unique_terms.items()
    ]
    pair_lines = [
        f"- `{p['skill_a']}` ↔ `{p['skill_b']}`：触发描述重叠度 **{p['similarity']}**（共同词：{', '.join(p['shared_terms'][:10]) or '无'}）"
        for p in pairwise
    ]

    return f"""# 同类横向对比：{title}

> 报告编号：`{slug}` | 生成时间：{created_at} | 参与 Skill：{', '.join(f'`{r["id"]}`' for r in rows)}

## 1. 基础指标并排对照（自动生成）

{chr(10).join(table_lines)}

## 2. 触发语义相似点与侧重差异（自动预分析）
- **共同关键词（相似点）**：{', '.join(common_terms[:20]) if common_terms else '（无明显共同词）'}
{chr(10).join(unique_lines)}

### 两两重叠度
{chr(10).join(pair_lines) if pair_lines else '- （无）'}

## 3. 细分能力子项对表（请 Agent / 人工补全：强 / 中 / 弱 / 无）

| 能力子项 | {' | '.join(f'`{r["id"]}`' for r in rows)} |
| :--- | {' | '.join(':---:' for _ in rows)} |
| 场景覆盖完整度 | {' | '.join('待评' for _ in rows)} |
| 指令清晰度与可执行性 | {' | '.join('待评' for _ in rows)} |
| 对比裸跑的真实增益 | {' | '.join('待评' for _ in rows)} |
| 跨平台与依赖友好度 | {' | '.join('待评' for _ in rows)} |

## 4. 相似点、核心差异与最佳适用场景
- **核心相似点**：待补充
- **关键差异点**：待补充
- **各自最佳使用场景**：待补充

## 5. 择优结论（三选一）
- **关系判定**：`strict_dominance`（严格支配） / `complementary`（互补共存） / `merge_recommended`（建议取长补短融合）
- **最终决策**：
  - 胜出/保留：待定
  - 淘汰替代命令参考：`skill-lab supersede <loser-id> --by <winner-id> --reason "..." --comparison {slug}`
"""


def render_dashboard_html(catalog: dict[str, Any]) -> str:
    """Render a zero-dependency, self-contained offline interactive HTML dashboard."""
    payload_json = json.dumps(catalog, ensure_ascii=False).replace("</", "<\\/")
    generated = html.escape(str(catalog.get("generated_at", "")))
    ws_name = html.escape(str(catalog.get("workspace_name", "skill-lab")))

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>skill-lab Dashboard — {ws_name}</title>
  <style>
    :root {{
      --bg: #0f172a; --panel: #1e293b; --panel-2: #263348; --text: #f1f5f9;
      --muted: #94a3b8; --border: #334155; --accent: #38bdf8;
      --ok: #22c55e; --warn: #f59e0b; --danger: #ef4444; --purple: #a78bfa;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
      background: var(--bg); color: var(--text); line-height: 1.5;
    }}
    header {{
      padding: 20px 28px; border-bottom: 1px solid var(--border);
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
      background: linear-gradient(135deg, #0f172a 0%, #172554 100%);
    }}
    h1 {{ margin: 0; font-size: 20px; letter-spacing: 0.3px; }}
    .sub {{ color: var(--muted); font-size: 13px; }}
    .container {{ max-width: 1320px; margin: 0 auto; padding: 20px 24px 48px; }}
    .stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-bottom: 18px; }}
    .stat {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px;
    }}
    .stat .label {{ font-size: 12px; color: var(--muted); }}
    .stat .val {{ font-size: 24px; font-weight: 700; margin-top: 4px; }}
    .controls {{
      display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 18px;
      background: var(--panel); padding: 12px; border-radius: 10px; border: 1px solid var(--border);
    }}
    input, select {{
      background: var(--bg); color: var(--text); border: 1px solid var(--border);
      border-radius: 7px; padding: 8px 12px; font-size: 13px;
    }}
    input {{ flex: 1 1 260px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)); gap: 14px; }}
    .card {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
      padding: 16px; display: flex; flex-direction: column; gap: 10px;
      transition: border-color 0.15s ease;
    }}
    .card:hover {{ border-color: var(--accent); }}
    .card-head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }}
    .title {{ font-size: 16px; font-weight: 700; word-break: break-word; }}
    .badges {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .badge {{
      font-size: 11px; padding: 2px 8px; border-radius: 999px; font-weight: 600;
      border: 1px solid var(--border); background: var(--panel-2);
    }}
    .b-low {{ color: var(--ok); border-color: rgba(34,197,94,0.4); }}
    .b-medium {{ color: var(--warn); border-color: rgba(245,158,11,0.4); }}
    .b-high {{ color: var(--danger); border-color: rgba(239,68,68,0.5); background: rgba(239,68,68,0.12); }}
    .b-accent {{ color: var(--accent); border-color: rgba(56,189,248,0.4); }}
    .b-purple {{ color: var(--purple); border-color: rgba(167,139,250,0.4); }}
    .summary {{ font-size: 13px; color: #cbd5e1; }}
    .meta-row {{ font-size: 12px; color: var(--muted); display: flex; flex-wrap: wrap; gap: 12px; }}
    .caveat {{ font-size: 12px; color: #fde68a; background: rgba(245,158,11,0.1); padding: 6px 9px; border-radius: 6px; }}
    .cmd-bar {{
      display: flex; gap: 6px; margin-top: auto; padding-top: 8px; border-top: 1px solid var(--border);
    }}
    button {{
      background: var(--panel-2); color: var(--text); border: 1px solid var(--border);
      border-radius: 6px; padding: 5px 10px; font-size: 12px; cursor: pointer;
    }}
    button:hover {{ border-color: var(--accent); color: var(--accent); }}
    .empty {{ text-align: center; padding: 48px; color: var(--muted); background: var(--panel); border-radius: 12px; }}
    .section-title {{ margin: 28px 0 12px; font-size: 16px; color: var(--accent); }}
    .comp-list {{ display: grid; gap: 8px; }}
    .comp-item {{ background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 10px 14px; font-size: 13px; }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>skill-lab Dashboard · {ws_name}</h1>
      <div class="sub">离线零依赖交互看板 · 生成时间：{generated}</div>
    </div>
    <div class="sub" id="summary-line"></div>
  </header>
  <div class="container">
    <div class="stats" id="stats"></div>
    <div class="controls">
      <input id="q" type="search" placeholder="搜索 Skill 名称、中文简介、适用场景、标签或分类..." />
      <select id="groupFilter">
        <option value="">全部分组</option>
        <option value="life">个人生活助手 (life)</option>
        <option value="work">职场工作助手 (work)</option>
        <option value="engineering">研发工程 (engineering)</option>
        <option value="agent">Agent 生态 (agent)</option>
        <option value="other">其他 (other)</option>
      </select>
      <select id="statusFilter">
        <option value="">全部状态</option>
        <option value="inbox">inbox (待调研)</option>
        <option value="analyzed">analyzed (已分析)</option>
        <option value="trialing">trialing (试用中)</option>
        <option value="adopted">adopted (已采纳)</option>
        <option value="customized">customized (已魔改)</option>
        <option value="rejected">rejected (已淘汰)</option>
        <option value="archived">archived (已归档)</option>
      </select>
      <select id="riskFilter">
        <option value="">全部风险</option>
        <option value="low">low</option>
        <option value="medium">medium</option>
        <option value="high">high</option>
      </select>
    </div>
    <div class="grid" id="grid"></div>
    <div id="comparisons-section"></div>
  </div>
  <script>
    const DATA = {payload_json};
    const skills = DATA.skills || [];
    const comparisons = DATA.comparisons || [];

    function esc(s) {{
      return String(s ?? "").replace(/[&<>"']/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));
    }}
    function copyCmd(btn, cmd) {{
      navigator.clipboard?.writeText(cmd).then(() => {{
        const orig = btn.textContent;
        btn.textContent = "已复制!";
        setTimeout(() => btn.textContent = orig, 1200);
      }});
    }}
    function renderStats() {{
      const adopted = skills.filter(s => ["adopted","customized"].includes(s.status)).length;
      const highRisk = skills.filter(s => s.risk_level === "high").length;
      const upd = skills.filter(s => s.upstream_updated).length;
      const stats = [
        ["总计 Skill", skills.length],
        ["已采纳 / 自改", adopted],
        ["待调研 (inbox)", skills.filter(s => s.status === "inbox").length],
        ["高危待核验", highRisk],
        ["上游待合并", upd],
        ["横向对比报告", comparisons.length],
      ];
      document.getElementById("stats").innerHTML = stats.map(([l, v]) =>
        `<div class="stat"><div class="label">${{l}}</div><div class="val">${{v}}</div></div>`
      ).join("");
    }}
    function render() {{
      const q = document.getElementById("q").value.trim().toLowerCase();
      const grp = document.getElementById("groupFilter").value;
      const st = document.getElementById("statusFilter").value;
      const rk = document.getElementById("riskFilter").value;
      const filtered = skills.filter(s => {{
        if (grp && !(s.category || "").startsWith(grp + "/") && s.category !== grp) return false;
        if (st && s.status !== st) return false;
        if (rk && s.risk_level !== rk) return false;
        if (q) {{
          const hay = [
            s.id, s.name, s.summary, s.description, s.category,
            ...(s.tags || []), ...((s.applicability || {{}}).use_when || []), ...((s.applicability || {{}}).tech_stack || [])
          ].join(" ").toLowerCase();
          if (!hay.includes(q)) return false;
        }}
        return true;
      }});
      document.getElementById("summary-line").textContent = `当前显示 ${{filtered.length}} / ${{skills.length}} 项`;
      const grid = document.getElementById("grid");
      if (!filtered.length) {{
        grid.innerHTML = `<div class="empty">暂无匹配的 Skill。可以运行 <code>skill-lab import-url &lt;url&gt;</code> 或 <code>skill-lab demo</code> 快速体验。</div>`;
        return;
      }}
      grid.innerHTML = filtered.map(s => {{
        const riskCls = "b-" + (s.risk_level || "low");
        const score = s.overall_rating != null ? `★ ${{s.overall_rating}}/5` : "未评分";
        const useWhen = ((s.applicability || {{}}).use_when || []).slice(0, 2).join("；");
        const caveats = (s.caveats || []).map(c => `<div class="caveat">⚠ ${{esc(c)}}</div>`).join("");
        const sup = s.superseded_by ? `<div class="caveat">↳ 已被 <b>${{esc(s.superseded_by)}}</b> 替代</div>` : "";
        const actCmd = `skill-lab activate ${{s.id}}`;
        const depCmd = `skill-lab deploy ${{s.id}} --to global-agents`;
        return `<div class="card">
          <div class="card-head">
            <div class="title">${{esc(s.id)}}</div>
            <div class="badges">
              <span class="badge b-accent">${{esc(s.status)}}</span>
              <span class="badge b-purple">${{esc(s.eval_level || "L0")}}</span>
              <span class="badge ${{riskCls}}">risk: ${{esc(s.risk_level || "low")}}</span>
            </div>
          </div>
          <div class="badges">
            <span class="badge">${{esc(s.category || "other/uncategorized")}}</span>
            <span class="badge">${{score}}</span>
            <span class="badge">variant: ${{esc(s.active_variant || "upstream")}}</span>
            ${{s.upstream_updated ? '<span class="badge b-medium">上游有更新</span>' : ''}}
          </div>
          <div class="summary">${{esc(s.summary || s.description || "暂无简介")}}</div>
          ${{useWhen ? `<div class="meta-row">适用：${{esc(useWhen)}}</div>` : ""}}
          <div class="meta-row">
            <span>常驻 ~${{s.metadata_tokens || 0}} tok</span>
            <span>全包 ~${{s.total_bundle_tokens || 0}} tok</span>
            <span>平台: ${{esc(s.os_compat || "cross_platform")}}</span>
            <span>License: ${{esc(s.license || "Unknown")}}</span>
          </div>
          ${{caveats}}${{sup}}
          <div class="cmd-bar">
            <button onclick="copyCmd(this, '${{esc(actCmd)}}')">复制试用命令</button>
            <button onclick="copyCmd(this, '${{esc(depCmd)}}')">复制分发命令</button>
          </div>
        </div>`;
      }}).join("");
    }}
    function renderComparisons() {{
      const el = document.getElementById("comparisons-section");
      if (!comparisons.length) {{ el.innerHTML = ""; return; }}
      el.innerHTML = `<div class="section-title">同类横向对比报告（comparisons/）</div><div class="comp-list">` +
        comparisons.map(c => `<div class="comp-item"><b>${{esc(c.slug)}}</b> · ${{esc(c.file)}}</div>`).join("") +
        `</div>`;
    }}
    renderStats();
    render();
    renderComparisons();
    ["q", "groupFilter", "statusFilter", "riskFilter"].forEach(id => {{
      document.getElementById(id).addEventListener("input", render);
      document.getElementById(id).addEventListener("change", render);
    }});
  </script>
</body>
</html>
"""
