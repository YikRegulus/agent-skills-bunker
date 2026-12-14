---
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
