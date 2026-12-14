---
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
