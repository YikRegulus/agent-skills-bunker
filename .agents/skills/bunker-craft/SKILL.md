---
name: bunker-craft
description: >-
  Use this skill to evaluate/trial imported skills (playground or stealth canary deploy), score
  4D quality (L0-L3), compare similar skills head-to-head (supersede), customize skills safely
  with 3-way base/upstream/custom diff, apply lightweight bilingual wrappers, or pull back
  improvements from business projects.
---

# Bunker Craft（实测评分、横评择优与三方定制）

> **命令前缀**：未全局安装 `skill-bunker` 时用 `python skill_bunker.py` 代替。若未初始化工作区，先按 `bunker-intake` 自动执行 `init ./vault`。

## 1. 单品双轨实测
- **通用型 Skill**：`activate <id>` 挂载到沙箱测试；提醒用户如当前会话未触发可「新开对话」。
- **复杂工程型 Skill**：引导 `deploy <id> --to <project-target> --local-only --trial` 无痕灰度挂入真实项目（写入 `.git/info/exclude`）。
- 对比「裸跑 vs 开启 Skill」的真实增量价值，重点排查中文日常口语漏触发与吐英文/翻译腔问题，短板记入 `caveats`。
- 结论写入 `library/<id>/reports/trials.md`，通过 `meta <id>` 记录 4 维评分（`safety`/`quality`/`reliability`/`cost` + `overall`）、升 `eval_level` 为 `L2`/`L3` 并更新状态；试用后务必 `deactivate <id>`（或 `undeploy`）并运行 `reindex`。

## 2. 同类多 Skill 横评与择优
- 运行 `compare <id1> <id2> [...] --save <topic-slug> --json`，补全 `comparisons/<topic-slug>.md` 能力对照表与结论：
  - `strict_dominance`（严格支配）→ `supersede <loser> --by <winner> --reason "..."`；
  - `complementary`（互补共存）→ 细化各自 `use_when`/`avoid_when` 防触发冲突；
  - `merge_recommended`（融合精华）→ 派生 `custom/` 吸收亮点后再 `supersede`。

## 3. 安全局部定制与三方合并
- **严禁直接修改 `upstream/` 或 `base/`**。先运行 `customize <id>` 派生 `base/`（只读基线）与 `custom/`（工作副本）。
- **轻量双语壳原则**：英文 Skill 默认**不要全文翻译**（防上游更新冲突爆炸），直接运行 `skill-bunker wrap <id> --keywords "<中文触发词>"`，只会在 `custom/SKILL.md` frontmatter `description` 尾部追加中文关键词并在正文顶部加语言跟随指令。
- 改完必跑：`audit <id> --variant custom --json` + `diff <id> --mode upstream-custom`，状态改 `customized` 并 `reindex`。
- **上游更新合并**：`upstream_updated: true` 时跑 `diff <id> --mode 3way --json`，智能合入 `custom/` 后确认执行 `mark-merged <id>`。
- **项目回流**：`installed` / `sync --check` 出现 `drifted` 且要保留时，先 `pull-back <id> --from <target>` 预览 Diff，确认后加 `--apply`。
- **重置说明**：`reset-custom <id>` 会将 `custom/` 与 `base/` 打包移入 `vault/.trash/` 可随时 `trash restore` 恢复；清理前可先加 `--dry-run` 预览。
