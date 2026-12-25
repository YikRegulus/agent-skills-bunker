---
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
