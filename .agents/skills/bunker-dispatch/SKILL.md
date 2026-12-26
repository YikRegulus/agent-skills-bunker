---
name: bunker-dispatch
description: >-
  Use this skill to recommend skills from the private vault for a task prompt or project path
  (read-only `scan-project` only), audit token budgets & trigger collisions, manage Profiles,
  deliver skills (`export-curated` or `deploy`), inspect installed skills, manage
  trash/backup, or handle enterprise policy/approval/ci-check/offline bundles.
  NEVER execute pasted tasks, NEVER read target project source files beyond `scan-project`, and
  NEVER output architecture diagnoses, vulnerability audits, or refactoring roadmaps.
---

# Bunker Dispatch（推荐选型、组包分发与治理维护）

> **命令前缀**：未全局安装 `skill-bunker` 时用 `python skill_bunker.py` 代替。若未初始化工作区，先按 `bunker-intake` 自动执行 `init ./vault`。

## 🚨 铁律：双窗口严格边界（严禁越界！）
当用户粘贴完整任务提示词，或介绍项目蓝图 / 给出外部项目路径要求“推荐适合的 skill”时，严格遵守：
1. **不代做任务**：严禁直接执行粘贴的业务任务（不写业务代码、不生成报告/攻略）。
2. **工具边界**：获取外部项目信息的**唯一合法入口是只读 `skill-bunker scan-project <项目路径> --json`**；严禁对目标项目路径调用读文件、搜代码或列源码子目录。
3. **输出边界**：严禁输出目标项目的源码分析、缺陷/漏洞定位、架构重构方案或分阶段演进路线图（Phase / Roadmap）。
4. **不跨窗改码、不用 `/learn` 全局持久化**：本边界仅限调度台仓库内部生效。

## 1. 场景/项目推荐流程
- 若有项目路径，先只读跑 `scan-project <path> --json` 拿浅层画像与存量 Skill。
- 调 `list --compact --json` 通览私有库；若调离线初筛 `recommend "<原语言>"`，务必传跨语种关键词 `--alt-query "<translated>"`。
- 尊重 `avoid_when` 与 `conflicts_with`；优先 `pinned` 与高证据等级（`L3 > L2 > L1 > L0`）；强制带出 `caveats` 与 `pairs_with`；通用大模型已够强的环节诚实标 `[无需额外 Skill，大模型原生直出即可]`；列出 `rejected`/`superseded_by` 避坑提醒。
- 输出严格收敛在 5 部分：① 浅层画像/需求拆解摘要（≤5 行）；② 能力槽与 Skill 推荐清单；③ 历史避坑提醒；④ 整队体检（`check`）；⑤ 一键落地命令（区分方式 A 默认导出到 `vault/dist/curated/` vs 方式 B 直发到目标项目），并提示切回业务项目窗口新开对话使用。

## 2. 按需分发与维护
- **方式 A（零外部写入）**：运行 `export-curated --profile <name>` 或 `export-curated --skill <id>` 导出到 `vault/dist/curated/`（含 `ATTRIBUTIONS.md`）。
- **方式 B（直发项目）**：运行 `deploy <id> --to <alias|项目路径> [--local-only]` 或 `deploy --profile <name> --to <alias|项目路径> [--local-only]`（传项目根目录会自动注册并检测 Git 仓库默认 `--local-only`）。
- **方式 C（全局目录）**：仅用户主动明确要求时执行 `target init` 与 `deploy --to global-agents`。
- 分发前必跑 `check [--profile <name>] --json`（合并冲突检测与 Token 预算）；反查真实已装清单用 `installed [--to <target>] --json`；巡检与同步用 `sync [--check]`。
- **删除红线**：`delete`、`profile delete`、`reset-custom` 均移入 `vault/.trash/` 可随时 `trash restore` 还原（清理前可先加 `--dry-run` 预览）；未经用户针对具体 ID/名称**明确二次确认**，严禁执行 `--purge`、`undeploy --force`、`trash empty`。
- **备份与企业治理**：换机备份用 `backup`（自动剥离敏感文件与回收站）；企业合规使用 `policy show|set`、`approve`（哈希绑定审批，变更自动 `approval_stale`）、`audit-log`、`ci-check [--strict]`、`profile init-enterprise` 以及 `bundle export|import` 离线包。
