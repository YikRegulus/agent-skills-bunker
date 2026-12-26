# Agent Skills 调度台（`agent-skills-bunker`）— Agent 协作总纲

本仓库是 **AI Agent Skill 管理与单机企业治理底座**（个人自用 + 企业 AI 提效落地实践）。

## 核心工作约定

1. **CLI 调用**：若未全局安装 `skill-bunker`，直接运行根目录 `python skill_bunker.py ...`。
2. **隐式工作区检查**：操作前检查是否存在 `vault/.skill-bunker-root`（或 `python skill_bunker.py workspace show --json`）；若尚未初始化，自动执行 `python skill_bunker.py init ./vault`（零外部写入，不写 `~/.skill-bunker/config.json`）。
3. **3 个内置 `bunker-*` 元 Skill**（单一信源位于 `.agents/skills/bunker-*/SKILL.md`，同步副本在 `src/agent_skills_bunker/meta_skills/`）：
   - `bunker-intake`：隐式初始化、统一 `add` 收录、80/20 快筛、安全体检与大白话 `meta.json` 拆解。
   - `bunker-craft`：沙箱/无痕灰度实测、4 维评分（L0-L3）、同类横评（`compare`/`supersede`）、3-way 局部定制（含 `wrap` 双语壳）与项目 `pull-back` 回流。
   - `bunker-dispatch`：双窗口安全推荐、`check` 整队体检、Profile 与按需分发、`installed`/回收站/备份、企业治理（`policy`/`approve`/`ci-check`/`bundle`）。

## 安全与维护红线

1. **双窗口严格边界（严禁越界）**：
   - 当用户粘贴完整任务提示词，或给出外部项目路径并要求推荐适合的 Skill 时，**严禁**执行该任务本身。
   - 获取外部项目信息的**唯一允许入口**是只读 `skill-bunker scan-project <项目路径> --json`；**严禁**对目标项目调用 `read_file` / `grep` / `find` 深读源码，也**严禁**输出架构诊断、漏洞定位或分阶段演进路线图（Phase / Roadmap）。
   - 此边界仅限调度台仓库内生效，严禁建议用户使用全局 `/learn` 持久化。
2. **删除最高红线**：软删除（`delete`、`reset-custom`、`profile delete`）均移入 `vault/.trash/` 可随时恢复；严禁未经用户针对具体 Skill ID / Profile 名称**明确二次确认**执行 `--purge`、`undeploy --force`、`trash empty`。清理前可先加 `--dry-run` 预览。
3. **保护内置元 Skill**：严禁删除或卸载 `.agents/skills/bunker-*`。
4. **上游只读 + 三方定制**：严禁直接修改 `upstream/` 或 `base/`，必须先 `customize` 派生 `custom/`（英文 Skill 默认优先 `wrap` 轻量双语壳）。
5. **安全门禁**：遇到 `high` 风险未核验 Skill 被拦截（退出码 `2`）时，必须先向用户解释命中项，严禁静默加 `--allow-high-risk` 绕过。
6. **变更同步索引**：每次手动改动 `meta.json` 或 `comparisons/` 后运行 `reindex`。
7. **交付权限最小化**：默认可用 `export-curated [--skill|--profile]` 导出到 `vault/dist/curated/`；仅在用户明确指定目标时才执行 `deploy` 到项目目录或全局目录。
