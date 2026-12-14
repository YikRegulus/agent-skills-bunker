---
name: lab-skill-customizer
description: >-
  Use this skill when the user wants to locally customize, translate, slim down, fix Windows/OS
  compatibility, merge strengths from another skill, resolve upstream updates via 3-way diff,
  or pull back improvements made inside another project.
---

# Lab Skill Customizer（双轨局部魔改与三方合并）

> **前置自检**：若尚未初始化工作区，先按 `lab-bootstrap` 自动执行 `python skill_lab.py init ./vault --set-default` 后继续（未全局安装时用 `python skill_lab.py` 代替 `skill-lab`）。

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
