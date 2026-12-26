"""Workspace scaffolding templates, single-source meta-skill loader, and report templates."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .models import BUILTIN_META_SKILLS, SCHEMA_VERSION


def default_bunker_config() -> dict[str, Any]:
    from . import __version__

    return {
        "schema_version": SCHEMA_VERSION,
        "engine_version": __version__,
        "preferred_language": "zh-CN",
        "github_archive_base": "https://github.com",
        "single_description_token_warn": 150,
        "collision_jaccard_warn": 0.25,
        "default_activate_mode": "copy",
        "default_project_deploy_mode": "copy",
        "default_global_deploy_mode": "copy",
    }


def default_policy_config() -> dict[str, Any]:
    """Single source of truth for workspace config/policy.json defaults."""
    return {
        "schema_version": SCHEMA_VERSION,
        "mode": "personal",
        "org_name": "",
        "allowed_source_domains": [],
        "blocked_source_domains": [],
        "blocked_licenses": [],
        "block_unknown_licenses": False,
        "require_review_for_medium": False,
        "block_high_risk_override": False,
        "require_approved_for_deploy": False,
        "max_profile_metadata_tokens": 2500,
        "max_collision_jaccard": 0.45,
    }


def default_categories_config() -> dict[str, Any]:
    return {
        "groups": [
            {"id": "work", "label": "职场工作助手", "en_label": "Work & Office"},
            {"id": "engineering", "label": "研发工程", "en_label": "Engineering"},
            {"id": "agent", "label": "Agent 生态", "en_label": "Agent Ecosystem"},
            {"id": "other", "label": "其他", "en_label": "Other"},
        ],
        "categories": [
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
                "roles": ["ai-dev"],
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
                "roles": ["ai-pm"],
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
                "roles": ["qa-devops"],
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
                "roles": ["data-ops"],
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
                "roles": ["design-docs"],
                "categories": [
                    "work/design-media",
                    "work/writing-docs",
                    "engineering/frontend-ui",
                ],
                "tags": [],
            },
        },
    }


WORKSPACE_GITIGNORE = """__pycache__/
*.py[cod]
.venv/
*.egg-info/
.skill-bunker/
.trash/
config/targets.local.json
config/llm.local.json
config/tokens.local.json
dist/
playground/*
!playground/README.md
.agents/skills/*
!.agents/skills/bunker-*/
.DS_Store
Thumbs.db
"""


PLAYGROUND_README = """# Playground（技能试用沙箱）

用于存放单 Skill 实测或同类 Skill A/B 对比时的轻量样例与产出。
具体试验子目录（如 `playground/<skill-id>-2026-12-14/`）默认被 `.gitignore` 忽略，不会污染 Git 仓库；重要实测结论请沉淀在 `library/<skill-id>/reports/trials.md` 与 `comparisons/<slug>.md`。

对于复杂工程类 Skill，也可以直接通过 `skill-bunker deploy <id> --to <real-project> --local-only --trial` 在真实业务项目中无痕灰度试用（自动写入 `.git/info/exclude`，用完 `undeploy` 一键撤出）。
"""

WORKSPACE_AGENTS_MD = """# Agent Skills 调度台（`agent-skills-bunker`）— Agent 协作总纲

本仓库是一个 **AI Agent Skill 评测实验室与单机企业治理底座（由 `skill-bunker` 管理）**，面向所有兼容 `.agents/skills` 的 Agent（Antigravity、Claude Code、Cursor、Codex 等）。

## 核心铁律

1. **冷库隔离**：收集的 Skill 统一归档在 `library/<id>/`（默认不加载进上下文）；试用后务必执行 `skill-bunker deactivate`。
2. **保护内置元 Skill**：`.agents/skills/bunker-*` 是常驻管理元 Skill，严禁删除或卸载。
3. **安全门禁优先**：`high` 风险未核验的 Skill 在 `activate`/`deploy` 前必须向用户解释命中项与人话风险，经确认或魔改清除后再放行。
4. **上游只读 + 三方魔改**：严禁直接修改 `upstream/` 或 `base/`，任何调整先执行 `customize <id>` 后在 `custom/` 中进行。
5. **变更同步索引**：修改 `meta.json` 或 `comparisons/` 后运行 `skill-bunker reindex`（交互查看与管理使用 `skill-bunker web`）。
6. **双窗口边界与绝不越界红线**：当用户粘贴完整长任务提示词，或给出外部项目路径并要求推荐 Skill 时，**严禁**执行该任务本身，**仅**允许只读运行 `skill-bunker scan-project <项目路径> --json`（严禁深读目标项目业务源码、严禁输出架构诊断/漏洞清单/演进路线图）；此边界仅限调度台仓库内生效，严禁建议用全局 `/learn` 持久化。
7. **删除最高红线**：未经用户针对具体 Skill ID / Profile 名称**明确二次确认**，严禁执行不可逆的 `--purge` 或 `trash empty --confirm EMPTY-TRASH`。软删移入 `vault/.trash/` 默认可一键 `trash restore`。

## 3 个内置管理元 Skill 分工

- `bunker-intake`：隐式初始化 `./vault/`、统一 `add` 多渠道收录、80/20 快筛、安全体检与大白话 `meta.json` 拆解。
- `bunker-craft`：沙箱/灰度实测、同类横评（`compare`/`supersede`）、3-way 局部定制、`wrap` 轻量双语壳与 `pull-back` 回流。
- `bunker-dispatch`：双窗口安全推荐、`check` 体检、Profile 与直连无痕分发（`deploy --to <path|alias> --local-only`）、`installed`/回收站/备份与企业治理（`policy`/`approve`/`ci-check`/`bundle`）。
"""


def _meta_skills_root() -> Path:
    repo_root = Path(__file__).resolve().parents[2]
    candidate = repo_root / ".agents" / "skills"
    if candidate.is_dir():
        return candidate
    return Path(__file__).resolve().parent / "meta_skills"


def load_meta_skills() -> dict[str, str]:
    """Load built-in bunker-* meta-skills from the single source of truth under .agents/skills/."""
    skills_root = _meta_skills_root()
    loaded: dict[str, str] = {}
    for name in BUILTIN_META_SKILLS:
        skill_md = skills_root / name / "SKILL.md"
        if skill_md.is_file():
            loaded[name] = skill_md.read_text(encoding="utf-8")
    return loaded


META_SKILLS: dict[str, str] = load_meta_skills()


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
- （待 `bunker-intake` 或人工填写）

## 2. 适用场景与不适用边界
- **适用场景（use_when）**：
  - 待补充
- **不适用边界（avoid_when）**：
  - 待补充

## 3. 触发机制与典型用法
- **原文 Description**：`{meta.get('description', '')}`
- **推荐正例触发问法（3 条）**：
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
