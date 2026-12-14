---
name: lab-skill-recommender
description: >-
  Use this skill whenever the user describes a real-world personal life, workplace, or software
  engineering scenario/requirement and asks which skills they should use, install, or combine.
  Always prioritizes the user's verified private skill-lab vault, warns about past pitfalls,
  fills gaps from the web, and checks bundle collisions and token budget.
---

# Lab Skill Recommender（需求场景智能推荐与多槽配队）

> **前置自检**：若尚未初始化工作区，先按 `lab-bootstrap` 自动执行 `python run.py init ./vault --set-default` 后继续（未全局安装时用 `python run.py` 代替 `skill-lab`）。

面对用户的真实需求场景（无论是个人生活规划、职场办公还是软件研发），严格按以下 4 步给出比“裸问大模型”更可靠、有实测背书的落地方案：

## 步骤 1：复合需求拆槽（Slot Decomposition）
- 将用户的复合需求拆解为 2~4 个清晰的能力槽（按 `workflow_stage` / 场景主题 / 技术栈），避免同类 Skill 霸榜导致漏掉关键环节。

## 步骤 2：全库语义精排（Private Vault First）
- 当库规模 ≤ 150 时，直接运行 `skill-lab catalog-brief --json` 一次性读取全库紧凑能力画像，做精准的跨语言语义理解与逐槽匹配；
- 同时可配合 `skill-lab recommend "<子需求>" --json`（支持 `--stage`、`--stack`）获取打分参考、避坑清单与关联横评；
- **严格遵守 3 条精排原则**：
  1. 尊重 `applicability.avoid_when` 反向排除边界；
  2. 明确标出每个推荐 Skill 的证据等级（`[L3 实战验证]` > `[L2 沙箱实测]` > `[L1 仅静态分析，建议先试]` > `[L0 待看]`）；
  3. 强制附带该 Skill 的 `caveats` 注意事项，并说明优先用 `custom` 还是 `upstream`。

## 步骤 3：库内候补、历史避坑与外网缺口补全
- **库内候补**：列出库里已收但尚未实测的高相关候选；
- **历史避坑**：如果某个与场景相关（或网上很火）的 Skill 在库里曾被标为 `rejected`，明确提醒淘汰原因并指出你已选定的 `superseded_by` 替代品；
- **外网缺口补全**：明确指出哪些能力槽在私有库中尚属空白，结合 `find-skills` / `skills.sh` / GitHub 补充 1~3 个高口碑外网候选，并直接给出可复制的 `skill-lab import-npx` 或 `import-url` 入库命令。

## 步骤 4：整队联合体检与一键落地
- 对最终推荐的小队检查潜在触发冲突（语义复核 + `collisions`）、估算总常驻 Token 与缺失依赖；
- 直接给出可执行的 `skill-lab deploy` 命令（提醒公司项目可加 `--local-only` 无痕部署），或建议保存为新 Profile。
