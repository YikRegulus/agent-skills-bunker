# Agent Skills 调度台（`agent-skills-bunker`）

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB)](https://www.python.org/)
[![Core Zero Deps](https://img.shields.io/badge/Core%20Deps-Zero%20(Stdlib)-16A34A)](#快速启动)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B)](./LICENSE)

面向 **个人日常使用** 与 **企业内部 AI 提效落地实践** 的单机 Skill 管理与治理底座：核心保持纯 Python 标准库零依赖，配套内置预构建的 **React + FastAPI 单机 Web 工作台**（运行时无需 Node.js）。

延伸文档：[企业单机治理实践指南](./docs/ENTERPRISE_GUIDE.md) · [贡献与架构说明](./CONTRIBUTING.md)

---

## 核心能力

- **冷库隔离与无痕分发**：Skill 集中存放在 `./vault/library/`，避免污染上下文；支持 `--local-only` 无痕挂载（写 `.git/info/exclude`）、真实磁盘 `installed` 反查与 `pull-back` 项目调优回流。
- **双语安全审计与回收站**：静态扫描中/英文提示词注入、硬编码密钥、`.env` 外发、隐藏 Unicode、高危管道执行；软删（`delete`/`reset-custom`/`profile delete`）均移入 `.trash/` 可随时 `trash restore` 还原，永久删除与强制覆盖（`--purge`/`trash empty`/`undeploy --force`）仍需精确二次确认。
- **3-Way 局部定制（`base` / `upstream` / `custom`）**：保持上游只读，支持 `wrap`「轻量双语壳」定制、三方 Diff 合并与上游更新跟踪。
- **双语冲突雷达与 Token 预算**：量化常驻描述 Token 与跨语种触发重叠度（`check`）。
- **单机企业治理三大硬核底座**：
  1. `policy.json` 合规策略 + **SHA-256 哈希绑定审批**（文件改动自动标 `approval_stale`）+ 追加式审计日志；
  2. `ci-check [--strict]` 零依赖 CI/CD 合规门禁；
  3. `.bunker-bundle.zip` 离线分发包（SHA-256 完整性校验 + 防 Zip Slip + 防策略降级）及 5 套岗位蓝图（`profile init-enterprise`）。
- **3 个内置 `bunker-*` 元 Skill**：`bunker-intake`（初始化/收录/体检）、`bunker-craft`（实测/横评/定制）、`bunker-dispatch`（双窗口安全推荐/分发/治理）。

---

## 快速启动

```bash
# 安装可编辑 CLI + Web 工作台依赖（仅 CLI 核心可去掉 [web]）
python -m pip install -e ".[web]"

# 初始化隔离技能库（默认 manual-export 最小权限模式）
skill-bunker init ./vault

# 启动单机 Web 工作台（默认绑定 127.0.0.1 + 一次性 Session Token）
skill-bunker web --workspace ./vault
```

> 也可不安装全局命令，直接使用根目录启动器 `python skill_bunker.py ...`。

10 秒体验示范库：

```bash
skill-bunker demo ./demo-vault
skill-bunker ci-check --workspace ./demo-vault --json
```

---

## 常用命令速查

所有命令支持 `--workspace <dir>` 与 `--json`（退出码：`0` 正常 / `1` 错误 / `2` 安全或门禁阻断 / `3` 内容重复）：

- **工作区**：`init`、`workspace show|use`、`demo`
- **收录与整理**：`add <url|repo|npx|path|zip> [--scan]`、`ingest`、`new`、`list [--compact]`、`show`、`meta`、`reindex`
- **安全与评测**：`audit`、`risk-review`、`activate`、`deactivate`、`active`、`compare [--save|--list]`、`supersede`、`check [--profile]`、`doctor [--fix]`
- **定制与更新**：`customize`、`wrap`、`diff [--mode 3way]`、`mark-merged`、`reset-custom`、`check-updates`、`update`
- **推荐与分发**：`scan-project`、`recommend [--alt-query]`、`profile list|check|create|edit|delete|init-enterprise`、`target init|add|delete|list`、`deploy [--profile] --to <alias|path> [--local-only]`、`undeploy`、`installed`、`sync [--check]`、`pull-back`、`export-curated [--skill|--profile]`
- **回收站与备份**：`delete`、`trash list|restore|empty`、`backup`、`restore-vault`
- **企业治理与 Web**：`policy show|set`、`approve`、`audit-log`、`ci-check [--strict]`、`bundle export|import`、`web`
