"""Workspace scaffolding templates, 6 built-in bunker-* meta-skills, report templates, and offline HTML dashboard."""

from __future__ import annotations

import html
import json
from typing import Any


def default_bunker_config() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "preferred_language": "zh-CN",
        "github_archive_base": "https://github.com",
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


def default_enterprise_profiles() -> dict[str, Any]:
    """Role-based enterprise blueprints covering AI dev, AI PM, QA/DevOps, data/ops, and design/docs."""
    return {
        "role-ai-dev": {
            "description": "企业岗位包 · AI 编程与全栈研发（前端/后端/代码审查/Skill 工程）",
            "variant_preference": "custom_first",
            "include": [],
            "exclude": [],
            "match": {
                "statuses": ["adopted", "customized"],
                "categories": [
                    "engineering/frontend-ui",
                    "engineering/backend-api",
                    "engineering/code-quality",
                    "engineering/data-ai-dev",
                    "agent/skill-prompt",
                ],
                "tags": [],
            },
        },
        "role-ai-pm": {
            "description": "企业岗位包 · AI 产品经理与方案落地（调研/写作/流程图/提示词）",
            "variant_preference": "custom_first",
            "include": [],
            "exclude": [],
            "match": {
                "statuses": ["adopted", "customized"],
                "categories": [
                    "work/research-info",
                    "work/writing-docs",
                    "work/productivity-workflow",
                    "agent/skill-prompt",
                ],
                "tags": [],
            },
        },
        "role-qa-devops": {
            "description": "企业岗位包 · 测试与运维提效（QA/E2E/CI-CD/代码门禁）",
            "variant_preference": "custom_first",
            "include": [],
            "exclude": [],
            "match": {
                "statuses": ["adopted", "customized"],
                "categories": [
                    "engineering/testing-qa",
                    "engineering/devops-cloud",
                    "engineering/code-quality",
                ],
                "tags": [],
            },
        },
        "role-data-ops": {
            "description": "企业岗位包 · 数据分析与业务运营（表格/SQL/调研/沟通运营）",
            "variant_preference": "custom_first",
            "include": [],
            "exclude": [],
            "match": {
                "statuses": ["adopted", "customized"],
                "categories": [
                    "work/data-spreadsheets",
                    "work/research-info",
                    "work/communication-ops",
                ],
                "tags": [],
            },
        },
        "role-design-docs": {
            "description": "企业岗位包 · 设计与文档协同（UI/多媒体/Word-PPT/写作）",
            "variant_preference": "custom_first",
            "include": [],
            "exclude": [],
            "match": {
                "statuses": ["adopted", "customized"],
                "categories": [
                    "work/design-media",
                    "work/writing-docs",
                    "engineering/frontend-ui",
                ],
                "tags": [],
            },
        },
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
.skill-bunker/
.trash/
config/targets.local.json
config/llm.local.json
dist/
playground/*
!playground/README.md
.agents/skills/*
!.agents/skills/bunker-*/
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

对于复杂工程类 Skill，也可以直接通过 `skill-bunker deploy <id> --to <real-project> --local-only --trial` 在真实业务项目中无痕灰度试用（自动写入 `.git/info/exclude`，用完 `undeploy` 一键撤出）。
"""

WORKSPACE_AGENTS_MD = """# Agent Skills 调度台（`agent-skills-bunker`）— Agent 协作总纲

本仓库是一个 **AI Agent Skill 评测实验室与个人制品库（由 `skill-bunker` 管理）**，面向所有兼容 `.agents/skills` 的 Agent（Antigravity、Claude Code、Cursor、Codex 等）。

## 核心铁律

1. **冷库隔离**：所有收集来的 Skill 统一归档在 `library/<id>/`（默认不自动加载进上下文）。严禁把未调研的外部 Skill 长期堆在 `.agents/skills/`；试用结束后务必执行 `skill-bunker deactivate`。
2. **保护内置元 Skill**：`.agents/skills/bunker-*` 是本实验室常驻管理元 Skill，严禁删除或卸载。
3. **安全门禁优先**：任何 Skill 均可安全收入冷库做静态分析；但 `high` 风险且未核验的 Skill 在 `activate`/`deploy` 前必须向用户解释命中项与人话风险，经用户确认或魔改清除风险后再放行。
4. **上游只读 + 三方魔改**：严禁直接修改 `library/<id>/upstream/` 或 `base/`。任何局部调整必须先执行 `skill-bunker customize <id>` 后在 `custom/` 中进行。
5. **80/20 渐进评测**：批量面对 `inbox` 时优先做极速快筛（Fast Triage），只对有潜力的精品做完整 `analysis.md`、`eval_cases.json` 与实测，不强迫填满无意义字段。
6. **变更同步索引**：修改 `meta.json` 或 `comparisons/` 后务必运行 `skill-bunker reindex`（会自动同步刷新 `index/dashboard.html`）。
7. **绝不误执行待推荐任务**：当用户粘贴完整长任务提示词或描述项目领域并问“推荐适合的 skill”时，严禁执行该任务本身，必须走 `bunker-skill-recommender`。
8. **删除最高红线（谨慎再谨慎）**：严禁在未经用户针对具体 Skill ID / Profile 名称**明确二次确认**的情况下执行 `delete`、`reset-custom`、`undeploy --force`、`trash empty` 或 `--purge`！任何清理都应先只读预览，再优先走默认软删除进入 `vault/.trash/`（可随时 `trash restore` 还原）。

## 6 个内置管理元 Skill 分工

- `bunker-bootstrap`：首次引导初始化、环境自愈（缺 Python 自动代装）、收编电脑已有 Skill 与离线看板入门。
- `bunker-intake-analyzer`：收录（URL/Git/npx/本地或 `.zip`/直接粘贴正文 `import-text`/wishlist/逆向收编）、批量快筛（Fast Triage）、深度静态拆解、安全/依赖解读、生成 `analysis.md` + `eval_cases.json` + 中文大白话能力画像。
- `bunker-trial-evaluator`：沙箱或真实项目无痕灰度实测（Baseline vs Skill 增量对比 + 4 维评分）+ 同类多 Skill 横向对比与择优（`compare` / `supersede`）。
- `bunker-skill-customizer`：派生 `base/`+`custom/` 局部微调、跨平台适配、同类精华融合、三方 Diff 辅助合并（`mark-merged`）与业务项目 `pull-back` 回流。
- `bunker-distributor`：Profile 组包、冲突雷达与 Token 预算体检、区分全局（含 `global-all`）与具体项目部署（`--local-only`）、`installed` 反查、`undeploy`、`sync`、无密钥 `backup`、`export-curated` 与 `pack export/import`。
- `bunker-skill-recommender`：面对用户的真实生活/职场/研发需求（或粘贴的任务提示词/新项目领域），拆槽后调 `skill-bunker catalog-brief` 做全库语义精排、避坑提醒、外网缺口补全与整队联合体检。
"""

META_SKILLS: dict[str, str] = {
    "bunker-bootstrap": """---
name: bunker-bootstrap
description: >-
  Use this skill on first-time setup, when the user asks to initialize/setup skill-bunker, OR
  automatically whenever the workspace is not yet initialized (even if the user directly asks
  to organize, import, audit, or recommend skills right after unzipping the project).
---

# Bunker Bootstrap（零门槛开箱初始化与环境自愈）

> **命令前缀约定**：若本机已安装 `skill-bunker` 则直接用 `skill-bunker`，否则直接使用根目录零安装启动器 `python skill_bunker.py`（macOS/Linux 用 `python3 skill_bunker.py`），**全程不需要安装 Git 或运行 `pip install`**。

## 步骤 1：静默检查 Python 3.11+（缺失则主动帮用户装好）
1. 执行 `python --version`（或 `python3 --version`）。
   - **Windows 特别防坑**：未装 Python 的 Windows 电脑常带微软商店假占位符 `WindowsApps\\python.exe`（返回退出码 9009 或空输出或弹窗进商店）。必须确认输出明确包含 `Python 3.1[1-9]` 才算就绪！
2. 若未安装、是假占位符或版本 < 3.11：用通俗人话说明需要 Python 3.12 驱动安全体检与看板，征求用户同意后直接调用系统包管理器安装：
   - Windows：`winget install -e --id Python.Python.3.12`
   - macOS：`brew install python@3.12`
   - Linux：`sudo apt-get update && sudo apt-get install -y python3`

## 步骤 2：判断是否需要隐式初始化
1. 检查当前目录下是否存在 `vault/.skill-bunker-root`，或执行 `python skill_bunker.py workspace show --json` 查看是否已有激活工作区。
2. **情况 A（用户没提初始化，直接说了具体任务如“帮我整理 skill / 看看这个链接”）**：
   - 立刻自动执行 `python skill_bunker.py init ./vault --set-default --json`；
   - 一句话告知“已为你自动在 `./vault/` 创建好个人技能库”，**紧接着在当前回合直接完成用户的实际请求**，不要中断！
3. **情况 B（用户明确说“帮我初始化 / 设置项目”）**：
   - 确认技能库存放路径（默认推荐当前目录下的 `./vault/`，与源码隔离，将来下新版 ZIP 只需把 `vault/` 整夹拷走即可无损升级；也支持用户指定任意其他文件夹）；
   - 执行 `python skill_bunker.py init <path> --set-default --json`（如电脑装了 Git 且用户想私有仓库备份，可加 `--git`）；
   - 展示自动探测到的本机 AI 工具目录（含汇总目标 `global-all` 及 Antigravity / Claude Code / Cursor / Codex / `.agents`），询问是否要：
     1) 一键逆向收编电脑里已散落的历史 Skill（`ingest --from <target>`）；
     2) 或先生成 3 个示范 Skill 体验离线看板（双击打开 `vault/index/dashboard.html`）。
""",
    "bunker-intake-analyzer": """---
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
""",
    "bunker-trial-evaluator": """---
name: bunker-trial-evaluator
description: >-
  Use this skill when the user wants to test or evaluate an imported skill (in playground or
  stealth canary trial in a real project), score its 4D quality, or compare multiple similar
  skills head-to-head to pick the best one or merge their strengths.
---

# Bunker Trial Evaluator（双轨实测与同类横评择优）

> **前置自检**：若尚未初始化工作区，先按 `bunker-bootstrap` 自动执行 `python skill_bunker.py init ./vault --set-default` 后继续（未全局安装时用 `python skill_bunker.py` 代替 `skill-bunker`）。

## 场景 A：单品双轨实测

1. **选择试用轨道**：
   - **独立/通用型 Skill**（写作、调研、生活规划、单文件代码）：执行 `skill-bunker activate <id>`，**务必用 1 句大白话提醒用户**：多数 AI 工具会缓存当前会话的 Skill 列表，若本对话未自动触发，请「新开一个对话」或让 AI 先读取刚挂载的 `SKILL.md`；在 `playground/<id>-<date>/` 准备贴合样例；
   - **复杂工程型 Skill**：引导使用 `skill-bunker deploy <id> --to <project-target> --local-only --trial` 无痕灰度挂进真实项目（写入 `.git/info/exclude`，绝不污染团队 Git），并提醒用户去打开对应项目文件夹使用。
2. **锚定增量价值（Delta over Baseline）+ 双语实战必查**：
   - 结合 `reports/eval_cases.json` 测试正反例触发是否准确，**特别是纯中文日常口语 vs 中英混输的跨语种触发灵敏度**；
   - 对比「不开 Skill 裸跑」vs「开启 Skill」的真实差异，重点排查：① 是否容易被英文 Prompt 带偏**吐英文/翻译腔**；② 废话率、过时规则或平台不兼容；把这些真实短板记入 `caveats`（如英文原版好用但易漏触发/吐英文，建议交给 `bunker-skill-customizer` 套一层「轻量双语壳」）；
3. **沉淀实测结论**：
   - 写入 `library/<id>/reports/trials.md`；
   - 通过 `skill-bunker meta <id>` 记录 **4 维评分（`safety` / `quality` / `reliability` / `cost` + `overall`，1~5 分）**、`caveats`、将 `eval_level` 升级为 `L2`（真实项目长期跑稳后升 `L3`）并更新最终状态（`adopted` / `customized` / `rejected` / `archived`）；
   - 试用结束后务必执行 `skill-bunker deactivate <id>`（或对灰度项目执行 `undeploy`）保持环境洁净，并运行 `skill-bunker reindex`。

## 场景 B：同类多 Skill 横向对比与择优

1. 运行 `skill-bunker compare <id1> <id2> [id3...] --save <topic-slug> --json`，生成结构对照与 `comparisons/<topic-slug>.md`。
2. 通读各候选 Skill 原文与实测表现，在 `comparisons/<topic-slug>.md` 补齐：
   - 4~6 个细分能力子项对照表（强 / 中 / 弱 / 无）；
   - 相似点、核心差异与各自最佳使用场景；
   - 明确给出 **3 种标准处置结论之一**：
     - `strict_dominance`（严格支配）→ 执行 `skill-bunker supersede <loser> --by <winner> --reason "..."`；
     - `complementary`（互补共存）→ 保留两者，细化各自 `applicability.use_when`/`avoid_when` 并微调触发描述防冲突；
     - `merge_recommended`（融合精华）→ 交给 `bunker-skill-customizer` 以胜出者为基底派生 `custom/` 吸收另一方亮点，随后 `supersede` 并注明精华已融合。
""",
    "bunker-skill-customizer": """---
name: bunker-skill-customizer
description: >-
  Use this skill when the user wants to locally customize, translate, slim down, fix Windows/OS
  compatibility, merge strengths from another skill, resolve upstream updates via 3-way diff,
  or pull back improvements made inside another project.
---

# Bunker Skill Customizer（双轨局部魔改与三方合并）

> **前置自检**：若尚未初始化工作区，先按 `bunker-bootstrap` 自动执行 `python skill_bunker.py init ./vault --set-default` 后继续（未全局安装时用 `python skill_bunker.py` 代替 `skill-bunker`）。

## 标准定制流程

1. **严禁直接修改 `upstream/` 或 `base/`**。先运行 `skill-bunker customize <id>`，自动派生 `base/`（只读基线）与 `custom/`（工作副本）。
2. 按用户需求精确修改 `library/<id>/custom/` 中的 `SKILL.md` 或脚本（例如：收窄过宽的 `description` 防抢触发、替换 Bash 脚本为跨平台 Python、删除高危脚本、吸收同类 Skill 的精华规则）：
   - **🌐 英文 Skill 汉化黄金法则（默认优先「轻量双语壳」，严防 3-Way Merge 冲突爆炸）**：
     - 当用户想让一个英文好 Skill 更适合中文日常使用时，**默认不要把整篇英文 `SKILL.md` 全文翻译成中文**（会导致未来上游更新时三方合并满屏冲突且涨 Token）；
     - 推荐只在 `custom/SKILL.md` 的 frontmatter `description` 尾部追加精准中文触发关键词，并在正文最顶部加一句“默认遵循用户提问语言自然回复（中文提问用口语化自然中文，忌翻译腔）”，**保留上游英文主体规则不动**；
     - 仅当用户明确要求“把全文翻译成中文方便我自己阅读”时，才做全文汉化。
3. 改完后必须执行验证：
   - `skill-bunker audit <id> --variant custom --json`（确认无新增安全风险或已消除原版高危项）；
   - `skill-bunker diff <id> --mode upstream-custom` 向用户清晰展示改动；
   - 将状态更新为 `customized` 并运行 `skill-bunker reindex`（会自动刷新 `custom/` 指标与离线看板）。
4. **保守重置红线**：严禁未经用户针对具体 Skill ID 二次确认执行 `reset-custom <id> --confirm <id>`（即使确认也默认移入 `vault/.trash/` 可 `trash restore` 还原）。

## 上游更新三方合并

- 当 `meta.json` 标记 `upstream_updated: true` 时，运行 `skill-bunker diff <id> --mode 3way --json`：
  - 先看 `base -> upstream`（上游新版改了什么）；
  - 对照 `base -> custom`（你当初魔改了什么）；
  - 将上游有价值的修复智能合入 `custom/` 而不丢弃个人定制，用户确认后执行 `skill-bunker mark-merged <id>` 推进基线。

## 业务项目反向回流

- 当 `skill-bunker deploy-status` 提示某业务项目出现 `drifted` 且用户想保留业务项目里的调优成果时：
  - 先执行 `skill-bunker pull-back <id> --from <target>` 预览 Diff；
  - 确认后加 `--apply` 回流至 `custom/`，并可视实战表现将 `eval_level` 升级为 `L3`。
""",
    "bunker-distributor": """---
name: bunker-distributor
description: >-
  Use this skill when the user wants to organize skill Profiles, check context token budgets
  and trigger collisions, deploy/sync/undeploy curated skills to global directories or specific
  projects (including stealth --local-only mode), export curated flat bundles, or share
  a Skill Pack.
---

# Bunker Distributor（组包体检、分发同步与社区分享）

> **前置自检**：若尚未初始化工作区，先按 `bunker-bootstrap` 自动执行 `python skill_bunker.py init ./vault --set-default` 后继续（未全局安装时用 `python skill_bunker.py` 代替 `skill-bunker`）。

## 分发前必做体检

1. 运行 `skill-bunker target list --json` 确认可用全局或项目目标（支持单目标多 IDE 路径组，含自动聚合本机所有已装工具的 `global-all`）。
2. 当用户说“**装到全局**”时：先向用户展示本机探测到的 AI 工具列表（如 Antigravity / `.agents` / Claude Code / Cursor），确认是装到 `global-all`（全部工具同步生效）还是仅装指定工具！安装完成后提醒用户：**如当前会话未自动识别新 Skill，新开一个对话即可生效**。
3. 当用户说“**装到某个具体项目**”时：先问清目标项目**根目录路径**，优先用 **`skill-bunker target add-project <别名> <项目根目录>`** 自动映射 `.agents/skills` 与已有 IDE 子目录（不要手拼路径防误装到项目根目录！），若该项目是 Git 仓库主动询问是否加 `--local-only`（写入 `.git/info/exclude` 无痕模式，绝不污染团队 Git）；安装完成后提醒用户**去打开那个项目文件夹并新开对话即可生效**。
   - 若项目里原本就裸装过野生 Skill，注册目标后可直接运行 `skill-bunker ingest --from <别名>` 一键逆向收编进冷库体检并自动登记已装状态！
4. 分发组合前先跑 `skill-bunker profile check <name> --json`（或对指定列表跑 `collisions` + `budget`），核查高危、常驻 Token、双通道触发冲突与缺失依赖；若同一子分类下同时混有中文与英文 Skill，请额外做一次语义撞车复核。
5. 需要新建或调整项目专属 Profile 时，直接调用 `skill-bunker profile create / edit`（避免手改 JSON）；严禁未经用户针对具体名称二次确认执行 `profile delete`、`undeploy --force`、`delete` 或 `trash empty`。

## 安装反查、维护、回收站与备份

- **反查现在到底装了哪些（含未纳管野生 Skill）**：运行 `skill-bunker installed [--to <target>] --json`，清晰汇报受管 Skill 与磁盘上尚未纳管的野生全局 Skill、实际总常驻 Token，方便收编（`ingest --from <target>`）或清理吃灰项（`undeploy` 会保护已手动改过的 `drifted` 副本并将卸载副本暂存至 `vault/.trash/`）。
- **日常巡检**：定期跑 `skill-bunker deploy-status` 检查 `outdated` / `drifted` / `missing`，按需 `sync` 或 `pull-back`（多路径目标支持 `--path` 与 `--sync-siblings`）。
- **保守删除与回收站后悔药**：清理误导入 Skill 时必须先跑 `skill-bunker delete <id>` 只读预览，向用户说清影响并经明确二次确认后再传 `--confirm <id>` 移入 `vault/.trash/`；随时可用 `trash list` / `trash restore <trash-id>` 一键恢复。
- **安全换机备份**：用户说“帮我备份技能库”时，运行 `skill-bunker backup`，自动打成不含 `llm.local.json` 密钥、不含旧电脑路径与回收站的干净备份 ZIP 并附恢复清单。

## 扁平导出与社区分享

- 导出标准扁平目录与来源协议清单：运行 `skill-bunker export-curated [--profile <name>]` 生成干净的精选 Skill 文件夹与 `ATTRIBUTIONS.md`（方便离线归档或对接外部同步工具）。
- 分享精选清单给朋友/开源社区（零版权风险）：运行 `skill-bunker pack export <profile> -o <file>.json`；导入他人清单运行 `skill-bunker pack import <file>.json`。
""",
    "bunker-skill-recommender": """---
name: bunker-skill-recommender
description: >-
  Use this skill whenever the user: (1) describes a real-world personal life, workplace, or
  software engineering scenario; (2) pastes a complete long task prompt and asks which skill(s)
  fit it ("帮我推荐适合的skill"); OR (3) introduces a new/existing project, business domain, or
  long-term workspace goal and wants a curated skill stack / Profile blueprint for that project.
  NEVER execute the pasted task itself; strictly analyze the prompt or project domain to recommend
  skills from the private vault first, warn about past pitfalls, mark slots needing no extra skill,
  and fill gaps from the web.
---

# Bunker Skill Recommender（单次任务提示词 & 项目/领域长期配装推荐）

> **前置自检**：若尚未初始化工作区，先按 `bunker-bootstrap` 自动执行 `python skill_bunker.py init ./vault --set-default` 后继续（未全局安装时用 `python skill_bunker.py` 代替 `skill-bunker`）。

## 🚨 铁律：绝不误执行用户粘贴的任务正文！
当用户粘贴了一大段完整任务提示词，或介绍一个项目蓝图并在开头/末尾说“帮我推荐适合的 skill / 该装哪些 skill”时：
- **严禁直接动手完成那段提示词里的业务任务**（不要写业务代码、不要生成那份报告/攻略）；
- 把整段输入纯粹视为**待分析的需求或项目画像**，严格按以下流程输出选型与配队方案。

## 步骤 1：识别推荐类型并拆槽
先判断属于以下哪类场景（可组合）：
- **场景 A（单次具体任务 / 粘贴完整长提示词）**：从提示词中提取目标、交付物格式（Word/Excel/PDF/PPT/代码/图表）、技术栈、隐含阶段与约束，拆出 **2~4 个即时能力槽**。
- **场景 B（新建项目 / 业务领域长期配装）**：
  - 若用户提供了已有项目文件夹路径，**第一时间只读运行 `skill-bunker scan-project <项目路径> --json`**（0.1 秒自动识别技术栈、Git 状态、README 摘要与该项目里已装的现存 Skill，绝不重复推荐且顺手发现可收编的野生 Skill）；
  - 结合用户描述的项目定位、目标受众、核心业务/领域，将项目拆解为 **「常驻核心层（高频必装，控制常驻 Token、严防冲突）」** 与 **「按需阶段层（仅特定环节启用）」** 两层能力槽。

## 步骤 2：全库语义精排（Private Vault First & 跨语种双向检索）
- 运行 `skill-bunker catalog-brief --json`（或 `python skill_bunker.py catalog-brief --json`）一次性通览私有库能力画像（当库超过 150 个时，先看 `category_counts` 或用 `--category <大类> --compact` 分片拉取）；
- 当需要调用离线初筛 `recommend "<原语言需求>"` 时，**务必顺手把需求关键词翻译成另一语种（中→英 / 英→中）传给 `--alt-query "<translated keywords>"`**，确保未翻译的纯英文 Skill 与中文自写 Skill 在同一尺度下公平召回且双语 `avoid_when` 同时生效！
- **严格遵守 5 条精排原则**：
  1. 尊重 `applicability.avoid_when` 反向排除边界与已标记的 `conflicts_with` 互斥关系；
  2. 优先 `pinned` 主力与高证据等级（`[L3 实战验证]` > `[L2 沙箱实测]` > `[L1 仅静态分析，建议先试]` > `[L0 待看]`）；
  3. 强制附带该 Skill 的 `caveats` 注意事项与推荐搭档 `pairs_with`，并说明优先用 `custom` 还是 `upstream`；
  4. **诚实精简**：若某个子槽通用大模型原生已经足够强、装 Skill 反而浪费 Token，明确标出 **`[无需额外 Skill，大模型原生直出即可]`**；
  5. 给出落地建议时，清晰区分 **「装到全局（如 `global-all`）」** 与 **「装到某个具体项目（可选 `--local-only` 无痕）」**。

## 步骤 3：库内候补、历史避坑与外网缺口补全
- **库内候补**：列出库里已收但尚未实测的高相关候选；
- **历史避坑**：若某相关 Skill 在库里曾标为 `rejected`，高亮提醒淘汰原因及 `superseded_by` 替代品；
- **外网缺口补全（含冷启动空库兼容）**：若私有库为空或某些槽位尚未覆盖，坦诚说明库内现状，针对真正需要 Skill 的空白槽位结合 `find-skills` / `skills.sh` / GitHub 补充 1~3 个高口碑外网候选，附一键入库命令（`import-npx` / `import-url`），并主动询问用户是否需要立刻帮忙入库体检。

## 步骤 4：整队联合体检与一键落地
- 对最终推荐的小队做语义冲突复核 + `collisions` / `budget`（估算常驻总 Token 与缺失 CLI 依赖）；
- **单次任务场景**：给出直接可执行的 `activate` 或 `deploy` 命令；
- **项目/领域长期配装场景**：主动建议通过 `skill-bunker profile create proj-<name> --include ...` 将常驻核心包沉淀为项目专属 Profile，并给出 `target add-project <alias> <项目根目录>` + `deploy-profile <profile> --to <alias> [--local-only]` 一键整包落地命令，方便后续长期 `sync` 演进。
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
- （待 `bunker-intake-analyzer` 或人工填写）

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

## 4. 体量、语种与环境依赖体检（自动生成）
- **原文语种**：`{env.get('language', 'en')}`（中文实战适配评估：待补充 — 中文提问是否容易漏触发 / 是否容易吐英文或翻译腔）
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
- **触发正反例验证结果（含纯中文 vs 中英混输跨语种触发测试）**：
- **中文输出稳定性（是否吐英文 / 翻译腔；若需要是否适合套「轻量双语壳」魔改）**：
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
  - 淘汰替代命令参考：`skill-bunker supersede <loser-id> --by <winner-id> --reason "..." --comparison {slug}`
"""


def render_dashboard_html(catalog: dict[str, Any]) -> str:
    """Render a zero-dependency, self-contained offline interactive HTML dashboard."""
    payload_json = json.dumps(catalog, ensure_ascii=False).replace("</", "<\\/")
    generated = html.escape(str(catalog.get("generated_at", "")))
    ws_name = html.escape(str(catalog.get("workspace_name", "skill-bunker")))

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Agent Skills 调度台 · agent-skills-bunker — {ws_name}</title>
  <style>
    :root {{
      --bg: #f6f8fc;
      --bg-glow-1: rgba(99, 102, 241, 0.08);
      --bg-glow-2: rgba(14, 165, 233, 0.08);
      --surface: #ffffff;
      --surface-soft: #f8fafc;
      --surface-hover: #f1f5f9;
      --text: #0f172a;
      --text-body: #334155;
      --muted: #64748b;
      --border: #e2e8f0;
      --border-strong: #cbd5e1;
      --accent: #4f46e5;
      --accent-soft: #eef2ff;
      --accent-border: #c7d2fe;
      --ok: #15803d; --ok-bg: #dcfce7; --ok-border: #bbf7d0;
      --warn: #b45309; --warn-bg: #fef3c7; --warn-border: #fde68a;
      --danger: #b91c1c; --danger-bg: #fee2e2; --danger-border: #fecaca;
      --purple: #6d28d9; --purple-bg: #f5f3ff; --purple-border: #ddd6fe;
      --life-fg: #047857; --life-bg: #ecfdf5; --life-bd: #a7f3d0;
      --work-fg: #1d4ed8; --work-bg: #eff6ff; --work-bd: #bfdbfe;
      --eng-fg: #6d28d9; --eng-bg: #f5f3ff; --eng-bd: #ddd6fe;
      --agent-fg: #c2410c; --agent-bg: #fff7ed; --agent-bd: #fed7aa;
      --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.04), 0 2px 6px rgba(15, 23, 42, 0.03);
      --shadow-md: 0 8px 24px rgba(15, 23, 42, 0.08);
      --shadow-lg: 0 20px 50px rgba(15, 23, 42, 0.16);
      --header-bg: rgba(255, 255, 255, 0.86);
    }}
    [data-theme="dark"] {{
      --bg: #0b1120;
      --bg-glow-1: rgba(99, 102, 241, 0.14);
      --bg-glow-2: rgba(56, 189, 248, 0.10);
      --surface: #131c31;
      --surface-soft: #1a2540;
      --surface-hover: #223052;
      --text: #f1f5f9;
      --text-body: #cbd5e1;
      --muted: #94a3b8;
      --border: #253352;
      --border-strong: #33466d;
      --accent: #818cf8;
      --accent-soft: rgba(129, 140, 248, 0.14);
      --accent-border: rgba(129, 140, 248, 0.35);
      --ok: #4ade80; --ok-bg: rgba(34, 197, 94, 0.14); --ok-border: rgba(34, 197, 94, 0.3);
      --warn: #fbbf24; --warn-bg: rgba(245, 158, 11, 0.14); --warn-border: rgba(245, 158, 11, 0.32);
      --danger: #f87171; --danger-bg: rgba(239, 68, 68, 0.16); --danger-border: rgba(239, 68, 68, 0.35);
      --purple: #c4b5fd; --purple-bg: rgba(167, 139, 250, 0.14); --purple-border: rgba(167, 139, 250, 0.32);
      --life-fg: #34d399; --life-bg: rgba(16, 185, 129, 0.14); --life-bd: rgba(16, 185, 129, 0.3);
      --work-fg: #60a5fa; --work-bg: rgba(59, 130, 246, 0.14); --work-bd: rgba(59, 130, 246, 0.3);
      --eng-fg: #c084fc; --eng-bg: rgba(168, 85, 247, 0.14); --eng-bd: rgba(168, 85, 247, 0.3);
      --agent-fg: #fb923c; --agent-bg: rgba(249, 115, 22, 0.14); --agent-bd: rgba(249, 115, 22, 0.3);
      --shadow-sm: 0 1px 3px rgba(0, 0, 0, 0.25);
      --shadow-md: 0 10px 28px rgba(0, 0, 0, 0.36);
      --shadow-lg: 0 24px 60px rgba(0, 0, 0, 0.55);
      --header-bg: rgba(19, 28, 49, 0.85);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
      background-color: var(--bg);
      background-image:
        radial-gradient(ellipse 65% 40% at 15% 0%, var(--bg-glow-1), transparent),
        radial-gradient(ellipse 55% 35% at 85% 0%, var(--bg-glow-2), transparent);
      color: var(--text);
      line-height: 1.55;
      min-height: 100vh;
    }}
    header {{
      position: sticky; top: 0; z-index: 20;
      backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
      background: var(--header-bg);
      border-bottom: 1px solid var(--border);
    }}
    .header-inner {{
      max-width: 1320px; margin: 0 auto; padding: 16px 24px;
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
    }}
    .brand {{ display: flex; align-items: center; gap: 12px; }}
    .logo {{
      width: 38px; height: 38px; border-radius: 11px;
      background: linear-gradient(135deg, #4f46e5 0%, #0ea5e9 100%);
      color: #fff; font-weight: 800; font-size: 16px;
      display: flex; align-items: center; justify-content: center;
      box-shadow: 0 4px 12px rgba(79, 70, 229, 0.28);
    }}
    h1 {{ margin: 0; font-size: 18px; font-weight: 700; letter-spacing: -0.2px; }}
    .sub {{ color: var(--muted); font-size: 12.5px; }}
    .header-right {{ display: flex; align-items: center; gap: 12px; }}
    .pill-count {{
      font-size: 12.5px; color: var(--muted); background: var(--surface-soft);
      border: 1px solid var(--border); padding: 5px 12px; border-radius: 999px;
    }}
    .theme-btn {{
      background: var(--surface); color: var(--text); border: 1px solid var(--border);
      border-radius: 999px; padding: 6px 13px; font-size: 12.5px; font-weight: 600;
      cursor: pointer; transition: all 0.15s ease; box-shadow: var(--shadow-sm);
    }}
    .theme-btn:hover {{ border-color: var(--accent); color: var(--accent); }}
    .container {{ max-width: 1320px; margin: 0 auto; padding: 22px 24px 60px; }}
    .stats {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(165px, 1fr));
      gap: 12px; margin-bottom: 18px;
    }}
    .stat {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
      padding: 15px 17px; box-shadow: var(--shadow-sm); position: relative; overflow: hidden;
      cursor: pointer; transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;
    }}
    .stat::before {{
      content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
      background: var(--stat-bar, var(--accent));
    }}
    .stat:hover {{ transform: translateY(-2px); box-shadow: var(--shadow-md); border-color: var(--accent-border); }}
    .stat .label {{ font-size: 12px; color: var(--muted); font-weight: 500; }}
    .stat .val {{ font-size: 26px; font-weight: 800; margin-top: 4px; letter-spacing: -0.5px; }}
    .tabs {{
      display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px;
    }}
    .tab {{
      border: 1px solid var(--border); background: var(--surface); color: var(--text-body);
      border-radius: 999px; padding: 7px 14px; font-size: 13px; font-weight: 600;
      cursor: pointer; display: inline-flex; align-items: center; gap: 6px;
      transition: all 0.15s ease; box-shadow: var(--shadow-sm);
    }}
    .tab:hover {{ border-color: var(--accent-border); color: var(--accent); }}
    .tab.active {{
      background: var(--accent); color: #ffffff; border-color: var(--accent);
      box-shadow: 0 4px 12px rgba(79, 70, 229, 0.25);
    }}
    .tab .cnt {{
      font-size: 11px; padding: 1px 7px; border-radius: 999px;
      background: rgba(100, 116, 139, 0.12);
    }}
    .tab.active .cnt {{ background: rgba(255, 255, 255, 0.22); color: #fff; }}
    .controls {{
      display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 20px;
      background: var(--surface); padding: 12px 14px; border-radius: 14px;
      border: 1px solid var(--border); box-shadow: var(--shadow-sm);
    }}
    input, select {{
      background: var(--surface-soft); color: var(--text); border: 1px solid var(--border);
      border-radius: 9px; padding: 9px 13px; font-size: 13px; outline: none;
      transition: border-color 0.15s ease, box-shadow 0.15s ease;
    }}
    input:focus, select:focus {{
      border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft);
    }}
    input {{ flex: 1 1 280px; }}
    .reset-btn {{
      background: transparent; color: var(--muted); border: 1px dashed var(--border-strong);
      border-radius: 9px; padding: 8px 12px; font-size: 12.5px; cursor: pointer;
    }}
    .reset-btn:hover {{ color: var(--accent); border-color: var(--accent); }}
    .grid {{
      display: grid; grid-template-columns: repeat(auto-fill, minmax(365px, 1fr)); gap: 16px;
    }}
    .card {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
      padding: 18px; display: flex; flex-direction: column; gap: 11px;
      box-shadow: var(--shadow-sm);
      transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease;
    }}
    .card:hover {{
      transform: translateY(-2px); box-shadow: var(--shadow-md); border-color: var(--accent-border);
    }}
    .card-head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }}
    .title {{ font-size: 16px; font-weight: 750; color: var(--text); word-break: break-word; }}
    .badges {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }}
    .badge {{
      font-size: 11.5px; padding: 2.5px 9px; border-radius: 999px; font-weight: 600;
      border: 1px solid var(--border); background: var(--surface-soft); color: var(--text-body);
    }}
    .b-low {{ color: var(--ok); background: var(--ok-bg); border-color: var(--ok-border); }}
    .b-medium {{ color: var(--warn); background: var(--warn-bg); border-color: var(--warn-border); }}
    .b-high {{ color: var(--danger); background: var(--danger-bg); border-color: var(--danger-border); }}
    .b-accent {{ color: var(--accent); background: var(--accent-soft); border-color: var(--accent-border); }}
    .b-purple {{ color: var(--purple); background: var(--purple-bg); border-color: var(--purple-border); }}
    .g-life {{ color: var(--life-fg); background: var(--life-bg); border-color: var(--life-bd); }}
    .g-work {{ color: var(--work-fg); background: var(--work-bg); border-color: var(--work-bd); }}
    .g-engineering {{ color: var(--eng-fg); background: var(--eng-bg); border-color: var(--eng-bd); }}
    .g-agent {{ color: var(--agent-fg); background: var(--agent-bg); border-color: var(--agent-bd); }}
    .summary {{ font-size: 13.5px; color: var(--text-body); line-height: 1.6; }}
    .chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .chip {{
      font-size: 11.5px; color: var(--muted); background: var(--surface-soft);
      border: 1px solid var(--border); padding: 2px 8px; border-radius: 6px;
    }}
    .meta-strip {{
      display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px 10px;
      font-size: 12px; color: var(--muted);
      background: var(--surface-soft); border-radius: 10px; padding: 9px 11px;
    }}
    .caveat {{
      font-size: 12px; color: var(--warn); background: var(--warn-bg);
      border: 1px solid var(--warn-border); padding: 7px 10px; border-radius: 9px;
    }}
    .sup-note {{
      font-size: 12px; color: var(--danger); background: var(--danger-bg);
      border: 1px solid var(--danger-border); padding: 7px 10px; border-radius: 9px;
    }}
    .cmd-bar {{
      display: flex; flex-wrap: wrap; gap: 7px; margin-top: auto;
      padding-top: 10px; border-top: 1px solid var(--border);
    }}
    .btn {{
      background: var(--surface-soft); color: var(--text-body); border: 1px solid var(--border);
      border-radius: 8px; padding: 6px 11px; font-size: 12px; font-weight: 600;
      cursor: pointer; transition: all 0.15s ease;
    }}
    .btn:hover {{ background: var(--accent-soft); border-color: var(--accent-border); color: var(--accent); }}
    .btn-primary {{
      background: var(--accent-soft); color: var(--accent); border-color: var(--accent-border);
    }}
    .btn-primary:hover {{ background: var(--accent); color: #fff; border-color: var(--accent); }}
    .empty {{
      grid-column: 1 / -1; text-align: center; padding: 56px 24px;
      color: var(--muted); background: var(--surface); border: 1px dashed var(--border-strong);
      border-radius: 16px;
    }}
    .section-title {{
      margin: 34px 0 12px; font-size: 16px; font-weight: 700; color: var(--text);
      display: flex; align-items: center; gap: 8px;
    }}
    .comp-list {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 10px; }}
    .comp-item {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 12px;
      padding: 13px 16px; font-size: 13px; box-shadow: var(--shadow-sm);
    }}
    .comp-item .path {{ color: var(--muted); font-size: 12px; margin-top: 3px; font-family: ui-monospace, monospace; }}
    /* Modal */
    .modal-backdrop {{
      position: fixed; inset: 0; background: rgba(15, 23, 42, 0.45);
      backdrop-filter: blur(4px); display: none; align-items: center; justify-content: center;
      z-index: 50; padding: 18px;
    }}
    .modal-backdrop.open {{ display: flex; }}
    .modal {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 18px;
      max-width: 640px; width: 100%; max-height: 86vh; overflow-y: auto;
      padding: 22px 24px; box-shadow: var(--shadow-lg);
    }}
    .modal-head {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 14px; }}
    .modal-head h2 {{ margin: 0; font-size: 19px; }}
    .close-btn {{
      background: var(--surface-soft); border: 1px solid var(--border); color: var(--muted);
      width: 32px; height: 32px; border-radius: 999px; cursor: pointer; font-size: 16px;
    }}
    .close-btn:hover {{ color: var(--text); border-color: var(--border-strong); }}
    .detail-sec {{ margin-top: 14px; }}
    .detail-sec h4 {{ margin: 0 0 6px; font-size: 12.5px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.4px; }}
    .bar-row {{ display: flex; align-items: center; gap: 10px; font-size: 12.5px; margin: 5px 0; }}
    .bar-label {{ width: 92px; color: var(--muted); }}
    .bar-track {{ flex: 1; height: 8px; border-radius: 999px; background: var(--surface-soft); overflow: hidden; border: 1px solid var(--border); }}
    .bar-fill {{ height: 100%; background: linear-gradient(90deg, #4f46e5, #0ea5e9); border-radius: 999px; }}
    .toast {{
      position: fixed; bottom: 24px; right: 24px; z-index: 60;
      background: #0f172a; color: #ffffff; padding: 10px 16px; border-radius: 10px;
      font-size: 13px; font-weight: 500; box-shadow: var(--shadow-md);
      opacity: 0; transform: translateY(10px); pointer-events: none;
      transition: all 0.2s ease;
    }}
    .toast.show {{ opacity: 1; transform: translateY(0); }}
    .sample-box {{
      font-size: 12.5px; color: var(--accent); background: var(--accent-soft);
      border: 1px solid var(--accent-border); border-radius: 10px; padding: 8px 11px;
      line-height: 1.5;
    }}
    .summary-plain {{
      font-size: 14.5px; font-weight: 500; color: var(--text); line-height: 1.6;
    }}
    .summary-fallback {{
      font-size: 12.5px; color: var(--muted); background: var(--surface-soft);
      border: 1px dashed var(--border-strong); border-radius: 9px; padding: 8px 11px;
      display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
    }}
    .plain-footer {{
      display: flex; flex-wrap: wrap; gap: 10px; font-size: 12px; color: var(--muted);
      padding-top: 2px;
    }}
    .use-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }}
    .use-label {{ font-size: 12px; color: var(--muted); font-weight: 600; }}
    details.tech-box {{
      margin-top: 14px; background: var(--surface-soft); border: 1px solid var(--border);
      border-radius: 10px; padding: 10px 12px; font-size: 12.5px; color: var(--muted);
    }}
    details.tech-box summary {{ cursor: pointer; font-weight: 600; color: var(--text-body); }}
    .pending-banner {{
      background: var(--warn-bg); border: 1px solid var(--warn-border); color: var(--warn);
      border-radius: 12px; padding: 10px 14px; margin-bottom: 14px; font-size: 13px;
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
    }}
    .pending-banner .p-links {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    .pending-btn {{
      background: var(--surface); border: 1px solid var(--warn-border); color: var(--warn);
      border-radius: 999px; padding: 3px 10px; font-size: 12px; font-weight: 600; cursor: pointer;
    }}
    .pending-btn:hover {{ background: var(--warn); color: #fff; }}
    .title-wrap {{ display: flex; align-items: center; gap: 8px; min-width: 0; }}
    .sel-chk {{
      width: 16px; height: 16px; accent-color: var(--accent); cursor: pointer; flex: 0 0 auto; margin: 0;
    }}
    .card.selected {{
      border-color: var(--accent); box-shadow: 0 0 0 2px var(--accent-soft), var(--shadow-md);
    }}
    .b-deployed {{ color: var(--ok); background: var(--ok-bg); border-color: var(--ok-border); }}
    .badge-click {{ cursor: pointer; font-family: inherit; transition: filter 0.12s ease, transform 0.12s ease; }}
    .badge-click:hover {{ filter: brightness(0.95); transform: translateY(-1px); }}
    .b-pin {{ color: #b45309; background: #fef3c7; border-color: #fde68a; }}
    .compare-bar {{
      position: fixed; bottom: 20px; left: 50%; transform: translateX(-50%) translateY(90px);
      z-index: 45; background: var(--surface); border: 1px solid var(--accent-border);
      border-radius: 999px; padding: 9px 14px 9px 18px; box-shadow: var(--shadow-lg);
      display: flex; align-items: center; gap: 10px; font-size: 13px; font-weight: 600;
      opacity: 0; pointer-events: none; transition: all 0.2s ease;
    }}
    .compare-bar.show {{ opacity: 1; pointer-events: auto; transform: translateX(-50%) translateY(0); }}
    .cli-row {{
      display: flex; align-items: center; justify-content: space-between; gap: 8px;
      margin-top: 6px; padding: 5px 8px; background: var(--surface); border: 1px solid var(--border); border-radius: 7px;
    }}
    .cli-row code {{ border: none; background: transparent; padding: 0; word-break: break-all; }}
    code {{
      background: var(--surface-soft); border: 1px solid var(--border);
      padding: 1px 6px; border-radius: 5px; font-size: 12px;
    }}
    .modal-tabs {{
      display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0 14px;
      border-bottom: 1px solid var(--border); padding-bottom: 10px;
    }}
    .modal-tab {{
      background: var(--surface-soft); color: var(--muted); border: 1px solid var(--border);
      border-radius: 8px; padding: 6px 12px; font-size: 12.5px; font-weight: 600; cursor: pointer;
    }}
    .modal-tab.active {{
      background: var(--accent); color: #fff; border-color: var(--accent);
    }}
    .md-view {{
      background: var(--surface-soft); border: 1px solid var(--border); border-radius: 10px;
      padding: 14px 16px; font-size: 13.5px; line-height: 1.7; max-height: 58vh; overflow-y: auto;
    }}
    .md-view h1, .md-view h2, .md-view h3 {{ margin: 12px 0 6px; font-size: 15px; color: var(--text); }}
    .md-view h1 {{ font-size: 17px; }}
    .md-view p {{ margin: 6px 0; }}
    .md-view ul {{ margin: 6px 0; padding-left: 20px; }}
    .md-view pre {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 8px;
      padding: 10px 12px; overflow-x: auto; font-size: 12px; line-height: 1.5; white-space: pre-wrap;
    }}
    .md-view table {{ width: 100%; border-collapse: collapse; margin: 8px 0; font-size: 12.5px; }}
    .md-view th, .md-view td {{ border: 1px solid var(--border); padding: 6px 8px; text-align: left; }}
    .md-view th {{ background: var(--surface); font-weight: 600; }}
    .comp-item.clickable {{ cursor: pointer; transition: border-color 0.15s ease, transform 0.15s ease; }}
    .comp-item.clickable:hover {{ border-color: var(--accent-border); transform: translateY(-1px); }}
  </style>
</head>
<body>
  <header>
    <div class="header-inner">
      <div class="brand">
        <div class="logo">SB</div>
        <div>
          <h1>Agent Skills 调度台 · {ws_name}</h1>
          <div class="sub">agent-skills-bunker 离线零依赖交互看板 · 生成时间：{generated} · 数据更新后按 F5 刷新</div>
        </div>
      </div>
      <div class="header-right">
        <span class="pill-count" id="summary-line"></span>
        <button class="theme-btn" id="themeToggle" onclick="toggleTheme()">🌙 深色</button>
      </div>
    </div>
  </header>

  <div class="container">
    <div id="pendingBanner"></div>
    <div class="stats" id="stats"></div>
    <div class="tabs" id="groupTabs"></div>

    <div class="controls">
      <input id="q" type="search" placeholder="🔍 搜索 Skill 名称、中文简介、适用场景、技术栈、标签或分类..." />
      <select id="statusFilter">
        <option value="">全部状态</option>
        <option value="adopted">已采纳</option>
        <option value="customized">已自改</option>
        <option value="trialing">试用中</option>
        <option value="analyzed">已看懂</option>
        <option value="inbox">刚收录（待看）</option>
        <option value="rejected">已淘汰</option>
        <option value="archived">已归档</option>
      </select>
      <select id="riskFilter">
        <option value="">全部安全状态</option>
        <option value="low">✅ 安全放心</option>
        <option value="medium">⚠️ 需留意</option>
        <option value="high">🛑 高危已拦截</option>
      </select>
      <select id="evalFilter">
        <option value="">全部验证程度</option>
        <option value="L3">实战靠谱</option>
        <option value="L2">亲测可用</option>
        <option value="L1">已看懂</option>
        <option value="L0">刚收录</option>
      </select>
      <select id="langFilter">
        <option value="">全部语种</option>
        <option value="zh">🇨🇳 中文</option>
        <option value="bilingual">🌐 中英双语</option>
        <option value="en">🌐 英文原版</option>
      </select>
      <button class="reset-btn" onclick="resetFilters()">重置筛选</button>
    </div>

    <div class="grid" id="grid"></div>
    <div id="comparisons-section"></div>
  </div>

  <div class="modal-backdrop" id="modalBackdrop" onclick="if(event.target===this)closeModal()">
    <div class="modal" id="modalBody"></div>
  </div>
  <div class="compare-bar" id="compareBar">
    <span id="compareText">已选 0 个 Skill</span>
    <button class="btn btn-primary" onclick="copyComparePrompt()">⚖️ 复制横评指令发给 AI</button>
    <button class="btn" onclick="clearCompare()">清空</button>
  </div>
  <div class="toast" id="toast"></div>

  <script>
    const DATA = {payload_json};
    const skills = DATA.skills || [];
    const comparisons = DATA.comparisons || [];
    const pending = DATA.pending_actions || {{}};
    let currentGroup = "";
    let quickFilter = "";
    const selectedForCompare = new Set();

    const GROUPS = [
      ["", "✨ 全部"],
      ["_pinned", "⭐ 我的主力"],
      ["_deployed", "📍 已安装"],
      ["life", "🌿 个人生活"],
      ["work", "💼 职场办公"],
      ["engineering", "⚙️ 研发工程"],
      ["agent", "🤖 Agent 生态"],
      ["other", "📦 未分类"],
    ];
    const EVAL_LABELS = {{
      L3: "🏆 实战靠谱", L2: "👍 亲测可用", L1: "👀 已看懂", L0: "🆕 刚收录"
    }};
    const STATUS_LABELS = {{
      adopted: "已采纳", customized: "已自改", trialing: "试用中",
      analyzed: "已看懂", inbox: "待查看", rejected: "已淘汰", archived: "已归档"
    }};
    const RISK_LABELS = {{
      low: "✅ 安全放心", medium: "⚠️ 需留意", high: "🛑 高危拦截"
    }};
    const OS_LABELS = {{
      cross_platform: "全平台通用", posix_shell: "仅 Mac/Linux 脚本", windows_only: "仅 Windows"
    }};
    const LANG_LABELS = {{
      en: "🌐 英文原版", zh: "🇨🇳 中文", bilingual: "🌐 中英双语"
    }};
    function sizeLabel(metaTok, bundleTok) {{
      if (metaTok <= 80 && bundleTok <= 2500) return "🪶 轻量";
      if (metaTok <= 160 && bundleTok <= 8000) return "📦 适中";
      return "🐘 偏大";
    }}

    function esc(s) {{
      return String(s ?? "").replace(/[&<>"']/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));
    }}
    function renderMiniMd(md) {{
      if (!md || !md.trim()) return `<div class="sub">暂无内容，可以让宿主 AI 帮你补全这份报告。</div>`;
      const lines = esc(md).replace(/\\r\\n/g, "\\n").split("\\n");
      const out = [];
      let inCode = false;
      let inList = false;
      let tableRows = [];
      const fmtInline = s => s
        .replace(/`([^`]+)`/g, "<code>$1</code>")
        .replace(/\\*\\*([^*]+)\\*\\*/g, "<b>$1</b>");
      const flushList = () => {{ if (inList) {{ out.push("</ul>"); inList = false; }} }};
      const flushTable = () => {{
        if (!tableRows.length) return;
        const rows = tableRows.filter(r => !/^\\|?[\\s:\\-|]+\\|?$/.test(r.trim()));
        if (rows.length) {{
          out.push("<table>");
          rows.forEach((r, idx) => {{
            const cells = r.trim().replace(/^\\|/, "").replace(/\\|$/, "").split("|");
            const tag = idx === 0 ? "th" : "td";
            out.push("<tr>" + cells.map(c => `<${{tag}}>${{fmtInline(c.trim())}}</${{tag}}>`).join("") + "</tr>");
          }});
          out.push("</table>");
        }}
        tableRows = [];
      }};
      for (const line of lines) {{
        if (line.trim().startsWith("```")) {{
          flushList(); flushTable();
          if (!inCode) {{ out.push("<pre>"); inCode = true; }}
          else {{ out.push("</pre>"); inCode = false; }}
          continue;
        }}
        if (inCode) {{ out.push(line + "\\n"); continue; }}
        if (line.trim().startsWith("|") && line.includes("|")) {{
          flushList(); tableRows.push(line); continue;
        }}
        flushTable();
        const t = line.trim();
        if (!t) {{ flushList(); continue; }}
        if (t.startsWith("### ")) {{ flushList(); out.push(`<h3>${{fmtInline(t.slice(4))}}</h3>`); }}
        else if (t.startsWith("## ")) {{ flushList(); out.push(`<h2>${{fmtInline(t.slice(3))}}</h2>`); }}
        else if (t.startsWith("# ")) {{ flushList(); out.push(`<h1>${{fmtInline(t.slice(2))}}</h1>`); }}
        else if (t.startsWith("- ") || t.startsWith("* ")) {{
          if (!inList) {{ out.push("<ul>"); inList = true; }}
          out.push(`<li>${{fmtInline(t.slice(2))}}</li>`);
        }} else {{
          flushList();
          out.push(`<p>${{fmtInline(t)}}</p>`);
        }}
      }}
      flushList(); flushTable();
      if (inCode) out.push("</pre>");
      return out.join("");
    }}
    function showToast(msg) {{
      const el = document.getElementById("toast");
      el.textContent = msg;
      el.classList.add("show");
      clearTimeout(el._t);
      el._t = setTimeout(() => el.classList.remove("show"), 1800);
    }}
    function copyCmd(cmd, label) {{
      const hint = label ? `${{label}}（直接粘贴给 AI 即可）` : ("已复制：" + cmd);
      if (navigator.clipboard) {{
        navigator.clipboard.writeText(cmd).then(() => showToast(hint));
      }} else {{
        showToast(hint);
      }}
    }}
    function toggleCompare(skillId, checked) {{
      if (checked) {{
        if (selectedForCompare.size >= 5) {{
          showToast("一次最多勾选 5 个 Skill 横评");
          render();
          return;
        }}
        selectedForCompare.add(skillId);
      }} else {{
        selectedForCompare.delete(skillId);
      }}
      updateCompareBar();
      render();
    }}
    function clearCompare() {{
      selectedForCompare.clear();
      updateCompareBar();
      render();
    }}
    function updateCompareBar() {{
      const bar = document.getElementById("compareBar");
      const n = selectedForCompare.size;
      if (n >= 2) {{
        document.getElementById("compareText").textContent = `已选 ${{n}} 个：${{Array.from(selectedForCompare).join(" / ")}}`;
        bar.classList.add("show");
      }} else {{
        bar.classList.remove("show");
      }}
    }}
    function copyComparePrompt() {{
      const ids = Array.from(selectedForCompare);
      if (ids.length < 2) return;
      const prompt = `帮我把这 ${{ids.length}} 个 skill 横向对比一下：${{ids.join("、")}}。请分析它们的相似点、核心差异、各自最适合的使用场景，告诉我该留哪一个、哪些可以淘汰或合并精华。`;
      copyCmd(prompt, "已复制横评指令");
    }}
    function renderPending() {{
      const el = document.getElementById("pendingBanner");
      const hr = (pending.high_risk_unreviewed || []).length;
      const upd = (pending.upstream_updated || []).length;
      const inb = Number(pending.inbox_count || 0);
      if (!hr && !upd && !inb) {{ el.innerHTML = ""; return; }}
      const btns = [];
      if (hr) btns.push(`<button class="pending-btn" onclick="applyStatClick('high')">🛑 ${{hr}} 个高危待确认</button>`);
      if (upd) btns.push(`<button class="pending-btn" onclick="applyStatClick('updated')">🔄 ${{upd}} 个上游有新版</button>`);
      if (inb) btns.push(`<button class="pending-btn" onclick="applyStatClick('inbox')">🆕 ${{inb}} 个新收录待看</button>`);
      el.innerHTML = `<div class="pending-banner">
        <span><b>📌 待处理提醒：</b>有新动态等你确认</span>
        <div class="p-links">${{btns.join("")}}</div>
      </div>`;
    }}
    function applyTheme(theme) {{
      document.documentElement.setAttribute("data-theme", theme);
      document.getElementById("themeToggle").textContent = theme === "dark" ? "☀️ 浅色" : "🌙 深色";
      try {{ localStorage.setItem("skill-bunker-theme", theme); }} catch (e) {{}}
    }}
    function toggleTheme() {{
      const cur = document.documentElement.getAttribute("data-theme") || "light";
      applyTheme(cur === "dark" ? "light" : "dark");
    }}
    function groupOf(cat) {{
      return (cat || "other/uncategorized").split("/")[0] || "other";
    }}
    function setGroup(grp) {{
      currentGroup = grp;
      renderTabs();
      render();
    }}
    function filterByTarget(alias) {{
      closeModal();
      currentGroup = "_deployed";
      quickFilter = "";
      document.getElementById("statusFilter").value = "";
      document.getElementById("riskFilter").value = "";
      document.getElementById("evalFilter").value = "";
      document.getElementById("langFilter").value = "";
      document.getElementById("q").value = alias;
      renderTabs();
      render();
      showToast(`已筛选装在 ${{alias}} 的 Skill`);
    }}
    function resetFilters() {{
      currentGroup = "";
      quickFilter = "";
      document.getElementById("q").value = "";
      document.getElementById("statusFilter").value = "";
      document.getElementById("riskFilter").value = "";
      document.getElementById("evalFilter").value = "";
      document.getElementById("langFilter").value = "";
      renderTabs();
      render();
    }}
    function renderStats() {{
      const adopted = skills.filter(s => ["adopted","customized"].includes(s.status)).length;
      const deployed = skills.filter(s => (s.deployed_targets || []).length > 0).length;
      const inbox = skills.filter(s => s.status === "inbox").length;
      const highRisk = skills.filter(s => s.risk_level === "high").length;
      const upd = skills.filter(s => s.upstream_updated).length;
      const items = [
        ["总计 Skill", skills.length, "#4f46e5", "all"],
        ["已安装使用中", deployed, "#059669", "deployed"],
        ["已采纳 / 自改", adopted, "#16a34a", "adopted"],
        ["新收录待看", inbox, "#0ea5e9", "inbox"],
        ["高危待核验", highRisk, "#ef4444", "high"],
        ["上游有新版", upd, "#f59e0b", "updated"],
      ];
      document.getElementById("stats").innerHTML = items.map(([label, val, color, mode]) =>
        `<div class="stat" style="--stat-bar:${{color}}" onclick="applyStatClick('${{mode}}')" title="点击快速筛选">
          <div class="label">${{label}}</div>
          <div class="val">${{val}}</div>
        </div>`
      ).join("");
    }}
    function applyStatClick(mode) {{
      resetFilters();
      if (mode === "adopted") {{ quickFilter = "adopted"; }}
      else if (mode === "deployed") {{ currentGroup = "_deployed"; renderTabs(); }}
      else if (mode === "inbox") {{ document.getElementById("statusFilter").value = "inbox"; }}
      else if (mode === "high") {{ document.getElementById("riskFilter").value = "high"; }}
      else if (mode === "updated") {{ quickFilter = "updated"; }}
      render();
    }}
    function renderTabs() {{
      document.getElementById("groupTabs").innerHTML = GROUPS.map(([id, label]) => {{
        let cnt = skills.length;
        if (id === "_pinned") cnt = skills.filter(s => s.pinned).length;
        else if (id === "_deployed") cnt = skills.filter(s => (s.deployed_targets || []).length > 0).length;
        else if (id) cnt = skills.filter(s => groupOf(s.category) === id).length;
        const active = currentGroup === id ? "active" : "";
        return `<button class="tab ${{active}}" onclick="setGroup('${{id}}')">${{label}} <span class="cnt">${{cnt}}</span></button>`;
      }}).join("");
    }}
    function openDetail(skillId, activeTab) {{
      const tab = activeTab || "overview";
      const s = skills.find(x => x.id === skillId);
      if (!s) return;
      const app = s.applicability || {{}};
      const rt = s.rating || {{}};
      const dims = [
        ["综合推荐", rt.overall],
        ["安全放心度", rt.safety],
        ["真实效果提升", rt.quality],
        ["触发准确度", rt.reliability],
        ["清爽性价比", rt.cost],
      ];
      const bars = dims.map(([name, val]) => {{
        const pct = val != null ? Math.min(100, Math.max(0, (Number(val) / 5) * 100)) : 0;
        return `<div class="bar-row">
          <span class="bar-label">${{name}}</span>
          <div class="bar-track"><div class="bar-fill" style="width:${{pct}}%"></div></div>
          <span style="width:36px;text-align:right;font-weight:600">${{val != null ? val : "-"}}</span>
        </div>`;
      }}).join("");
      const listHtml = (arr, emptyText) => (arr && arr.length)
        ? arr.map(x => `<span class="chip">${{esc(x)}}</span>`).join("")
        : `<span class="sub">${{emptyText}}</span>`;
      const catText = s.category_label || s.category || "未分类";
      const osText = OS_LABELS[s.os_compat] || s.os_compat || "全平台通用";
      const langText = LANG_LABELS[s.language || "en"] || "🌐 英文原版";
      const depTargets = s.deployed_targets || [];
      const pairs = s.pairs_with || [];
      const conflicts = s.conflicts_with || [];
      const cliTry = `python skill_bunker.py activate ${{s.id}}`;
      const cliGlobal = `python skill_bunker.py deploy ${{s.id}} --to global-all`;
      const cliProj = `python skill_bunker.py deploy ${{s.id}} --to <项目别名> --local-only`;
      const pRewrite = `帮我把 ${{s.id}} 的简介和适用场景改写成通俗大白话，并更新看板`;
      const pCustomize = `帮我把 ${{s.id}} 派生到 custom 副本，优先用「轻量双语壳」模式按我的个人习惯做局部微调`;
      const pPin = s.pinned ? `帮我取消 ${{s.id}} 的主力星标置顶` : `帮我把 ${{s.id}} 设为⭐主力星标置顶`;

      const tabDefs = [
        ["overview", "📋 概览"],
        ["analysis", "🔍 深度分析"],
        ["trials", "🧪 实测记录"],
        ["source", "📄 SKILL 原文"],
      ];
      const tabsHtml = `<div class="modal-tabs">` + tabDefs.map(([tid, tlabel]) =>
        `<button class="modal-tab ${{tab === tid ? 'active' : ''}}" onclick="openDetail('${{esc(s.id)}}', '${{tid}}')">${{tlabel}}</button>`
      ).join("") + `</div>`;

      let tabBody = "";
      if (tab === "analysis") {{
        tabBody = `<div class="md-view">${{renderMiniMd(s.analysis_md || "")}}</div>`;
      }} else if (tab === "trials") {{
        tabBody = `<div class="md-view">${{renderMiniMd(s.trials_md || "")}}</div>`;
      }} else if (tab === "source") {{
        tabBody = `<div class="md-view"><pre>${{esc(s.skill_md_preview || "暂无 SKILL.md 内容（可能已被清理或待导入）。")}}</pre></div>`;
      }} else {{
        tabBody = `
          <div class="summary-plain">${{esc(s.summary || "还没写大白话简介，点下方按钮可一键复制指令让 AI 帮你通俗解读。")}}</div>
          ${{s.sample_prompt ? `<div class="sample-box" style="margin-top:12px">💬 <b>试试这样对 AI 说：</b>“${{esc(s.sample_prompt)}}”</div>` : ""}}
          <div class="cmd-bar" style="margin-top:12px;border-top:none;padding-top:0">
            <button class="btn btn-primary" onclick="copyCmd('${{esc(pRewrite)}}', '已复制大白话解读指令')">✨ 让 AI 重写大白话</button>
            <button class="btn" onclick="copyCmd('${{esc(pCustomize)}}', '已复制局部微调指令')">✂️ 帮我局部微调</button>
            <button class="btn" onclick="copyCmd('${{esc(pPin)}}', '已复制星标指令')">${{s.pinned ? "取消星标" : "⭐ 设为主力"}}</button>
          </div>
          <div class="detail-sec">
            <h4>✅ 什么时候用它</h4>
            <div class="chips">${{listHtml(app.use_when, "还没整理，可以让 AI 帮你总结")}}</div>
          </div>
          <div class="detail-sec">
            <h4>🚫 什么时候别用它</h4>
            <div class="chips">${{listHtml(app.avoid_when, "暂无限制")}}</div>
          </div>
          ${{pairs.length ? `<div class="detail-sec"><h4>🤝 推荐搭档 (pairs_with)</h4><div class="chips">${{listHtml(pairs, "")}}</div></div>` : ""}}
          ${{conflicts.length ? `<div class="detail-sec"><h4>⚡ 互斥提醒 (conflicts_with)</h4><div class="chips">${{listHtml(conflicts, "")}}</div></div>` : ""}}
          ${{(s.caveats && s.caveats.length) ? `<div class="detail-sec"><h4>⚠️ 避坑提醒</h4>${{s.caveats.map(c => `<div class="caveat" style="margin-top:6px">${{esc(c)}}</div>`).join("")}}</div>` : ""}}
          <div class="detail-sec">
            <h4>⭐ 实测评分</h4>
            ${{bars}}
          </div>
          <div class="detail-sec">
            <h4>🏷️ 相关标签</h4>
            <div class="chips">${{listHtml([...(s.tags || []), ...(app.tech_stack || [])], "暂无标签")}}</div>
          </div>
          <details class="tech-box">
            <summary>🔧 开发者 CLI 命令、技术参数与英文原文</summary>
            <div style="margin-top:8px">
              <div>分类路径：<code>${{esc(s.category)}}</code> · 当前版本：<code>${{esc(s.active_variant || 'upstream')}}</code> · 语种：<code>${{esc(s.language || 'en')}}</code> · 协议：<code>${{esc(s.license || 'Unknown')}}</code></div>
              <div style="margin-top:4px">Token 占用：常驻 ~${{s.metadata_tokens || 0}} / 主文档 ~${{s.skill_md_tokens || 0}} / 全包 ~${{s.total_bundle_tokens || 0}}</div>
              <div class="cli-row"><code>${{esc(cliTry)}}</code><button class="btn" onclick="copyCmd('${{esc(cliTry)}}')">复制</button></div>
              <div class="cli-row"><code>${{esc(cliGlobal)}}</code><button class="btn" onclick="copyCmd('${{esc(cliGlobal)}}')">复制</button></div>
              <div class="cli-row"><code>${{esc(cliProj)}}</code><button class="btn" onclick="copyCmd('${{esc(cliProj)}}')">复制</button></div>
              <div style="margin-top:10px;white-space:pre-wrap;line-height:1.5">${{esc(s.description || "无原文描述")}}</div>
            </div>
          </details>
        `;
      }}

      document.getElementById("modalBody").innerHTML = `
        <div class="modal-head">
          <h2>${{s.pinned ? "⭐ " : ""}}${{esc(s.id)}}</h2>
          <button class="close-btn" onclick="closeModal()">×</button>
        </div>
        <div class="badges" style="margin-bottom:8px">
          <span class="badge g-${{groupOf(s.category)}}">${{esc(catText)}}</span>
          <span class="badge b-accent">${{esc(STATUS_LABELS[s.status] || s.status)}}</span>
          <span class="badge b-purple">${{esc(EVAL_LABELS[s.eval_level] || s.eval_level)}}</span>
          <span class="badge b-${{s.risk_level || 'low'}}">${{esc(RISK_LABELS[s.risk_level] || "安全放心")}}</span>
          <span class="badge">${{esc(langText)}}</span>
          <span class="badge">${{esc(osText)}}</span>
          ${{depTargets.map(t => `<button type="button" class="badge b-deployed badge-click" onclick="filterByTarget('${{esc(t)}}')" title="点击只看装在 ${{esc(t)}} 的 Skill">📍 已装：${{esc(t)}}</button>`).join("")}}
        </div>
        ${{tabsHtml}}
        ${{tabBody}}
      `;
      document.getElementById("modalBackdrop").classList.add("open");
    }}
    function openComparison(slug) {{
      const c = comparisons.find(x => x.slug === slug);
      if (!c) return;
      document.getElementById("modalBody").innerHTML = `
        <div class="modal-head">
          <h2>⚖️ ${{esc(c.title || c.slug)}}</h2>
          <button class="close-btn" onclick="closeModal()">×</button>
        </div>
        <div class="sub" style="margin-bottom:12px">报告路径：<code>${{esc(c.file)}}</code></div>
        <div class="md-view">${{renderMiniMd(c.content_md || "")}}</div>
      `;
      document.getElementById("modalBackdrop").classList.add("open");
    }}
    function closeModal() {{
      document.getElementById("modalBackdrop").classList.remove("open");
    }}
    function render() {{
      const q = document.getElementById("q").value.trim().toLowerCase();
      const st = document.getElementById("statusFilter").value;
      const rk = document.getElementById("riskFilter").value;
      const ev = document.getElementById("evalFilter").value;
      const lg = document.getElementById("langFilter").value;

      const filtered = skills.filter(s => {{
        if (currentGroup === "_pinned" && !s.pinned) return false;
        else if (currentGroup === "_deployed" && !(s.deployed_targets || []).length) return false;
        else if (currentGroup && !currentGroup.startsWith("_") && groupOf(s.category) !== currentGroup) return false;
        if (quickFilter === "adopted" && !["adopted","customized"].includes(s.status)) return false;
        if (quickFilter === "updated" && !s.upstream_updated) return false;
        if (st && s.status !== st) return false;
        if (rk && s.risk_level !== rk) return false;
        if (ev && (s.eval_level || "L0") !== ev) return false;
        if (lg && (s.language || "en") !== lg) return false;
        if (q) {{
          const hay = [
            s.id, s.name, s.summary, s.description, s.category, s.category_label,
            ...(s.tags || []), ...(s.deployed_targets || []), ...((s.applicability || {{}}).use_when || []), ...((s.applicability || {{}}).tech_stack || [])
          ].join(" ").toLowerCase();
          if (!hay.includes(q)) return false;
        }}
        return true;
      }});

      document.getElementById("summary-line").textContent = `显示 ${{filtered.length}} / ${{skills.length}} 个 Skill`;
      const grid = document.getElementById("grid");
      if (!filtered.length) {{
        grid.innerHTML = `<div class="empty">
          <div style="font-size:15px;font-weight:600;color:var(--text);margin-bottom:6px">暂无匹配的 Skill</div>
          <div>可以直接在 Agent 对话框粘贴 GitHub Skill 链接或一段 Prompt 让它收录，或运行 <code>python skill_bunker.py demo</code> 快速体验。</div>
        </div>`;
        return;
      }}

      grid.innerHTML = filtered.map(s => {{
        const grp = groupOf(s.category);
        const catText = s.category_label || s.category || "未分类";
        const riskCls = "b-" + (s.risk_level || "low");
        const riskText = RISK_LABELS[s.risk_level || "low"] || "✅ 安全放心";
        const osText = OS_LABELS[s.os_compat] || "全平台通用";
        const langText = LANG_LABELS[s.language || "en"] || "🌐 英文原版";
        const sizeText = sizeLabel(s.metadata_tokens || 0, s.total_bundle_tokens || 0);
        const score = s.overall_rating != null ? `⭐ ${{s.overall_rating}} 分` : "";
        const useWhen = ((s.applicability || {{}}).use_when || []).slice(0, 3);
        const depTargets = s.deployed_targets || [];
        const caveats = (s.caveats || []).map(c => `<div class="caveat">💡 提醒：${{esc(c)}}</div>`).join("");
        const sup = s.superseded_by ? `<div class="sup-note">↳ 已淘汰，建议直接用 <b>${{esc(s.superseded_by)}}</b></div>` : "";
        const checked = selectedForCompare.has(s.id);

        const tryPrompt = `帮我激活试用 ${{s.id}}，我想先在实验室测试它的效果`;
        const globalPrompt = `帮我把 ${{s.id}} 正式安装到我的全局 skill 目录（先展示探测到的本机 AI 工具让我确认全装还是装指定工具）`;
        const projPrompt = `帮我把 ${{s.id}} 安装到某个具体项目里（请先问我目标项目路径，以及是否需要 --local-only 无痕安装不污染 Git）`;

        const summaryBlock = s.summary
          ? `<div class="summary-plain">${{esc(s.summary)}}</div>`
          : `<div class="summary-fallback">⏳ 还没翻译成大白话（点详情可看原文，或在对话里说：帮我通俗介绍下 ${{esc(s.id)}}）— ${{esc(s.description || "")}}</div>`;
        const sampleBlock = s.sample_prompt
          ? `<div class="sample-box">💬 <b>试试问 AI：</b>“${{esc(s.sample_prompt)}}”</div>`
          : "";
        return `<div class="card ${{checked ? 'selected' : ''}}">
          <div class="card-head">
            <div class="title-wrap">
              <input type="checkbox" class="sel-chk" ${{checked ? 'checked' : ''}} onchange="toggleCompare('${{esc(s.id)}}', this.checked)" title="勾选多个 Skill 进行横向对比" />
              <div class="title">${{s.pinned ? "⭐ " : ""}}${{esc(s.id)}}</div>
            </div>
            <div class="badges">
              <span class="badge b-accent">${{esc(STATUS_LABELS[s.status] || s.status)}}</span>
              <span class="badge ${{riskCls}}">${{riskText}}</span>
            </div>
          </div>
          <div class="badges">
            <span class="badge g-${{grp}}">${{esc(catText)}}</span>
            <span class="badge b-purple">${{esc(EVAL_LABELS[s.eval_level] || "🆕 刚收录")}}</span>
            ${{score ? `<span class="badge">${{score}}</span>` : ""}}
            ${{s.is_active ? '<span class="badge b-accent">🧪 正在试用</span>' : ''}}
            ${{depTargets.map(t => `<button type="button" class="badge b-deployed badge-click" onclick="filterByTarget('${{esc(t)}}')" title="点击只看装在 ${{esc(t)}} 的 Skill">📍 ${{esc(t)}}</button>`).join("")}}
            ${{s.active_variant === "custom" ? '<span class="badge b-accent">已微调</span>' : ''}}
            ${{s.upstream_updated ? '<span class="badge b-medium">有新版本</span>' : ''}}
          </div>
          ${{summaryBlock}}
          ${{useWhen.length ? `<div class="use-row"><span class="use-label">适合：</span>${{useWhen.map(u => `<span class="chip">${{esc(u)}}</span>`).join("")}}</div>` : ""}}
          ${{sampleBlock}}
          ${{caveats}}${{sup}}
          <div class="plain-footer" title="常驻 ~${{s.metadata_tokens || 0}} tok · 全包 ~${{s.total_bundle_tokens || 0}} tok · 协议 ${{esc(s.license || 'Unknown')}}">
            <span>${{sizeText}}</span>
            <span>· ${{esc(langText)}}</span>
            <span>· ${{esc(osText)}}</span>
          </div>
          <div class="cmd-bar">
            <button class="btn btn-primary" onclick="openDetail('${{esc(s.id)}}')">查看详情</button>
            <button class="btn" onclick="copyCmd('${{esc(tryPrompt)}}', '已复制试用指令')" title="复制大白话粘贴给宿主 Agent">🧪 试用</button>
            <button class="btn" onclick="copyCmd('${{esc(globalPrompt)}}', '已复制全局安装指令')" title="复制大白话粘贴给宿主 Agent">🌍 装全局</button>
            <button class="btn" onclick="copyCmd('${{esc(projPrompt)}}', '已复制项目安装指令')" title="复制大白话粘贴给宿主 Agent">📁 装项目</button>
          </div>
        </div>`;
      }}).join("");
    }}
    function renderComparisons() {{
      const el = document.getElementById("comparisons-section");
      if (!comparisons.length) {{ el.innerHTML = ""; return; }}
      el.innerHTML = `<div class="section-title">⚖️ 同类横向对比与择优报告（点击直接阅读全文）</div><div class="comp-list">` +
        comparisons.map(c => `<div class="comp-item clickable" onclick="openComparison('${{esc(c.slug)}}')"><b>${{esc(c.title || c.slug)}}</b><div class="path">${{esc(c.file)}} · 点击展开全文</div></div>`).join("") +
        `</div>`;
    }}

    try {{
      const saved = localStorage.getItem("skill-bunker-theme");
      if (saved === "dark" || saved === "light") applyTheme(saved);
    }} catch (e) {{}}

    renderPending();
    renderStats();
    renderTabs();
    render();
    renderComparisons();
    ["q", "statusFilter", "riskFilter", "evalFilter", "langFilter"].forEach(id => {{
      document.getElementById(id).addEventListener("input", () => {{ quickFilter = ""; render(); }});
      document.getElementById(id).addEventListener("change", () => {{ quickFilter = ""; render(); }});
    }});
    document.addEventListener("keydown", e => {{ if (e.key === "Escape") closeModal(); }});
  </script>
</body>
</html>
"""
