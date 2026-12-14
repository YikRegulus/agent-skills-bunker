---
name: lab-distributor
description: >-
  Use this skill when the user wants to organize skill Profiles, check context token budgets
  and trigger collisions, deploy/sync/undeploy curated skills to global directories or specific
  projects (including stealth --local-only mode), export to skillshare/Skills-Manager, or share
  a Skill Pack.
---

# Lab Distributor（组包体检、分发同步与社区分享）

> **前置自检**：若尚未初始化工作区，先按 `lab-bootstrap` 自动执行 `python skill_lab.py init ./vault --set-default` 后继续（未全局安装时用 `python skill_lab.py` 代替 `skill-lab`）。

## 分发前必做体检

1. 运行 `skill-lab target list --json` 确认可用全局或项目目标（支持单目标多 IDE 路径组，含自动聚合本机所有已装工具的 `global-all`）。
2. 当用户说“**装到全局**”时：先向用户展示本机探测到的 AI 工具列表（如 Antigravity / `.agents` / Claude Code / Cursor），确认是装到 `global-all`（全部工具同步生效）还是仅装指定工具！
3. 当用户说“**装到某个具体项目**”时：先问清目标项目文件夹路径，并询问是否需要 `--local-only`（写入 `.git/info/exclude` 无痕模式，绝不污染团队 Git）。
4. 分发组合前先跑 `skill-lab profile check <name> --json`（或对指定列表跑 `collisions` + `budget`），核查高危、常驻 Token、触发冲突与缺失依赖。

## 安装反查、维护与备份

- **反查现在到底装了哪些**：运行 `skill-lab installed [--to <target>] --json`，清晰汇报目标位置当前装着哪些 Skill、总常驻 Token 及是否有过期/漂移，方便清理吃灰项（`undeploy`）。
- **日常巡检**：定期跑 `skill-lab deploy-status` 检查 `outdated` / `drifted` / `missing`，按需 `sync` 或 `pull-back`。
- **安全换机备份**：用户说“帮我备份技能库”时，运行 `skill-lab backup`，自动打成不含 `llm.local.json` 密钥的干净备份 ZIP 并附恢复清单。

## 外部工具桥接与社区分享

- 对接 `runkids/skillshare` 或 `jiweiyeah/Skills-Manager`：运行 `skill-lab export-curated [--profile <name>]` 生成扁平目录与 `ATTRIBUTIONS.md`。
- 分享精选清单给朋友/开源社区（零版权风险）：运行 `skill-lab pack export <profile> -o <file>.json`；导入他人清单运行 `skill-lab pack import <file>.json`。
