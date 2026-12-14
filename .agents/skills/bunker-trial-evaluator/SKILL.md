---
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
