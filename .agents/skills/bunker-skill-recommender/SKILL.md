---
name: bunker-skill-recommender
description: >-
  Use this skill whenever the user: (1) describes a real-world personal life, workplace, or
  software engineering scenario; (2) pastes a complete long task prompt and asks which skill(s)
  fit it ("帮我推荐适合的skill"); OR (3) introduces a new/existing project, business domain, or
  long-term workspace goal and wants a curated skill stack / Profile blueprint for that project.
  NEVER execute the pasted task itself; strictly analyze the prompt or project domain to recommend
  skills from the private vault first, warn about past pitfalls, mark slots needing no extra skill,
  and fill gaps from the web.
---

# Bunker Skill Recommender（单次任务提示词 & 项目/领域长期配装推荐）

> **前置自检**：若尚未初始化工作区，先按 `bunker-bootstrap` 自动执行 `python skill_bunker.py init ./vault --set-default` 后继续（未全局安装时用 `python skill_bunker.py` 代替 `skill-bunker`）。

## 🚨 铁律：绝不误执行用户粘贴的任务正文！
当用户粘贴了一大段完整任务提示词，或介绍一个项目蓝图并在开头/末尾说“帮我推荐适合的 skill / 该装哪些 skill”时：
- **严禁直接动手完成那段提示词里的业务任务**（不要写业务代码、不要生成那份报告/攻略）；
- 把整段输入纯粹视为**待分析的需求或项目画像**，严格按以下流程输出选型与配队方案。

## 步骤 1：识别推荐类型并拆槽
先判断属于以下哪类场景（可组合）：
- **场景 A（单次具体任务 / 粘贴完整长提示词）**：从提示词中提取目标、交付物格式（Word/Excel/PDF/PPT/代码/图表）、技术栈、隐含阶段与约束，拆出 **2~4 个即时能力槽**。
- **场景 B（新建项目 / 业务领域长期配装）**：
  - 若用户提供了已有项目文件夹路径，**第一时间只读运行 `skill-bunker scan-project <项目路径> --json`**（0.1 秒自动识别技术栈、Git 状态、README 摘要与该项目里已装的现存 Skill，绝不重复推荐且顺手发现可收编的野生 Skill）；
  - 结合用户描述的项目定位、目标受众、核心业务/领域，将项目拆解为 **「常驻核心层（高频必装，控制常驻 Token、严防冲突）」** 与 **「按需阶段层（仅特定环节启用）」** 两层能力槽。

## 步骤 2：全库语义精排（Private Vault First & 跨语种双向检索）
- 运行 `skill-bunker catalog-brief --json`（或 `python skill_bunker.py catalog-brief --json`）一次性通览私有库能力画像（当库超过 150 个时，先看 `category_counts` 或用 `--category <大类> --compact` 分片拉取）；
- 当需要调用离线初筛 `recommend "<原语言需求>"` 时，**务必顺手把需求关键词翻译成另一语种（中→英 / 英→中）传给 `--alt-query "<translated keywords>"`**，确保未翻译的纯英文 Skill 与中文自写 Skill 在同一尺度下公平召回且双语 `avoid_when` 同时生效！
- **严格遵守 5 条精排原则**：
  1. 尊重 `applicability.avoid_when` 反向排除边界与已标记的 `conflicts_with` 互斥关系；
  2. 优先 `pinned` 主力与高证据等级（`[L3 实战验证]` > `[L2 沙箱实测]` > `[L1 仅静态分析，建议先试]` > `[L0 待看]`）；
  3. 强制附带该 Skill 的 `caveats` 注意事项与推荐搭档 `pairs_with`，并说明优先用 `custom` 还是 `upstream`；
  4. **诚实精简**：若某个子槽通用大模型原生已经足够强、装 Skill 反而浪费 Token，明确标出 **`[无需额外 Skill，大模型原生直出即可]`**；
  5. 给出落地建议时，清晰区分 **「装到全局（如 `global-all`）」** 与 **「装到某个具体项目（可选 `--local-only` 无痕）」**。

## 步骤 3：库内候补、历史避坑与外网缺口补全
- **库内候补**：列出库里已收但尚未实测的高相关候选；
- **历史避坑**：若某相关 Skill 在库里曾标为 `rejected`，高亮提醒淘汰原因及 `superseded_by` 替代品；
- **外网缺口补全（含冷启动空库兼容）**：若私有库为空或某些槽位尚未覆盖，坦诚说明库内现状，针对真正需要 Skill 的空白槽位结合 `find-skills` / `skills.sh` / GitHub 补充 1~3 个高口碑外网候选，附一键入库命令（`import-npx` / `import-url`），并主动询问用户是否需要立刻帮忙入库体检。

## 步骤 4：整队联合体检与一键落地
- 对最终推荐的小队做语义冲突复核 + `collisions` / `budget`（估算常驻总 Token 与缺失 CLI 依赖）；
- **单次任务场景**：给出直接可执行的 `activate` 或 `deploy` 命令；
- **项目/领域长期配装场景**：主动建议通过 `skill-bunker profile create proj-<name> --include ...` 将常驻核心包沉淀为项目专属 Profile，并给出 `target add-project <alias> <项目根目录>` + `deploy-profile <profile> --to <alias> [--local-only]` 一键整包落地命令，方便后续长期 `sync` 演进。
