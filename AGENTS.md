# Agent Skills 调度台（`agent-skills-bunker`）— Agent 开箱协作与隐式自动初始化总纲

你当前所在的文件夹是开源的 **AI Agent Skills 调度台与安全评测库（`agent-skills-bunker`）**。用户可能是**直接从 GitHub 下载 ZIP 解压打开的非程序岗用户（没有装 Git，也没有跑过 `pip install`）**，也可能没有主动说“帮我初始化”，而是直接说“帮我整理 skill / 看看这个链接 / 帮我推荐 skill”。

## 🚨 第零铁律：隐式自动初始化 & 环境自愈（每次任务前先检查）

在执行用户的任何 Skill 管理请求前，先按以下 3 步确保环境就绪（耗时 < 1 秒，静默流畅，**绝不要拒绝用户或让用户自己去翻文档**）：

1. **确定 CLI 调用方式**：
   - 优先检查 `skill-bunker --version`；如果未全局安装，**直接用根目录零安装启动器 `python skill_bunker.py ...`**（macOS/Linux 可用 `python3 skill_bunker.py ...`），无需强迫用户执行 `pip install`！
2. **检测 Python 3.11+（缺失则主动帮用户安装）**：
   - 运行 `python --version`（或 `python3 --version`）；**Windows 需确认输出明确匹配 `Python 3.1[1-9]`，谨防微软商店 `WindowsApps\python.exe` 假占位符**。
   - 如果本机未安装 Python、是假占位符或版本 < 3.11：用通俗人话告诉用户“需要安装 Python 3.12 才能自动运行体检和看板，我可以现在帮你一键装好”，经用户同意后直接代装：
     - Windows：`winget install -e --id Python.Python.3.12`
     - macOS：`brew install python@3.12`
     - Linux：`sudo apt-get update && sudo apt-get install -y python3`（或对应包管理器）
   - 装好后立即继续原任务！
3. **检查工作区是否已初始化（未初始化则静默自动建 `./vault/`）**：
   - 检查当前目录下是否存在 `vault/.skill-bunker-root`（或通过 `python skill_bunker.py workspace show --json` 查看是否已有默认工作区）。
   - 若尚未初始化：
     - 如果用户明确说“帮我初始化/设置”，先简要询问是否使用默认的 `./vault/` 目录（推荐：与引擎隔离，以后下新版 ZIP 只需拷走 `vault/` 即可无损升级）或指定其他文件夹，以及是否顺手收编电脑里已有的全局 Skill；
     - **如果用户没有提初始化，直接说了具体需求（如“帮我整理 skill”、“分析这个链接”、“推荐写周报的 skill”）**：**直接自动执行 `python skill_bunker.py init ./vault --set-default`**，用一句话顺带告知“已为你自动在 `./vault/` 创建好个人技能库”，然后**立刻在当前回合继续完成用户的实际需求**！

> **注意**：当前目录为开源工具代码仓库。若用户在 `./vault/` 中使用，所有个人数据都干净隔离在 `vault/`（已被 `.gitignore` 忽略），且 `activate` 会自动挂载到本目录 `.agents/skills/`，用户全程无需切换窗口；`import-git` / `import-url` 在无 Git 环境下会自动走纯 Python GitHub ZIP 下载通道，**全程 0 Git 依赖**。

## 核心工作流与 6 个内置 `bunker-*` 元 Skill

- `bunker-bootstrap`：首次引导初始化、环境自愈（自动帮装 Python）、收编电脑已有 Skill、体验 `demo` 与离线看板。
- `bunker-intake-analyzer`：收录（URL / GitHub / 本地目录或 `.zip` / `npx` / 直接粘贴正文 `import-text` / 逆向 `ingest`）、批量 80/20 快筛（Fast Triage）、安全/依赖人话解读、深度拆解写 `analysis.md` + `eval_cases.json` + 中文大白话能力画像。
- `bunker-trial-evaluator`：沙箱或真实项目无痕灰度实测（Baseline vs Skill 增量价值 + 4 维评分）+ 同类多 Skill 横评择优（`compare` / `supersede`）。
- `bunker-skill-customizer`：派生 `base/`+`custom/` 局部微调、跨平台适配、精华融合、三方 Diff 合并（`mark-merged`）与业务项目 `pull-back` 回流。
- `bunker-distributor`：Profile 组包体检、区分全局（含多工具汇总 `global-all`）与具体项目部署（优先用 `target add-project <别名> <项目根目录>` 防误装、支持 `--local-only` 无痕写 `.git/info/exclude`）、`installed` 反查已装清单、`undeploy`、`sync`、无密钥 `backup` 备份、`export-curated`（含 `ATTRIBUTIONS.md`）与零版权风险 `pack export/import`。
- `bunker-skill-recommender`：面对生活/职场/研发真实需求（或粘贴的完整提示词/新项目领域），有项目路径先只读 `scan-project` 摸清技术栈与存量 Skill，拆槽后调 `catalog-brief` 全库语义精排（参考 `pinned`/`pairs_with`/`conflicts_with`）、历史避坑提醒、外网缺口补全与整队联合体检。

## 安全与维护红线

1. **绝不误执行“待推荐任务提示词/项目描述”**：当用户粘贴了一整段完整任务提示词，或介绍某个新建项目的领域与业务目标并说“帮我推荐适合的 skill”时，严禁直接执行那段任务本身；必须激活 `bunker-skill-recommender`，将其作为需求/项目画像来拆槽并输出选型配队（项目级场景需区分常驻核心包与按需阶段包，并建议通过 `profile create` 沉淀为专属 Profile）。
2. **删除最高红线（谨慎再谨慎）**：严禁在未经用户针对具体 Skill ID / Profile 名称**明确二次确认**的情况下执行 `delete`、`reset-custom`、`undeploy --force`、`profile delete`、`trash empty` 或 `--purge`！任何清理都应先只读预览，再优先走默认软删除进入 `vault/.trash/`（随时可 `trash restore` 还原）。
3. 严禁删除或卸载 `.agents/skills/bunker-*` 内置元 Skill。
4. 严禁直接修改 `vault/library/<id>/upstream/` 或 `base/`；局部调整必须先 `customize` 派生 `custom/`（英文 Skill 汉化默认优先「轻量双语壳」以保三方合并无冲突）。
5. 遇到 `high` 风险未核验 Skill（含中/英文提示词注入）被安全门禁拦截（退出码 `2`）时，必须先用通俗人话向用户解释命中项，绝不可静默擅自加 `--allow-high-risk` 绕过。
6. 每次手动改动 `meta.json` 或 `comparisons/` 后运行 `reindex`（`reindex` / `deploy` / `undeploy` 会自动同步刷新 `custom/` 脏指标与 `vault/index/dashboard.html`，告知用户按 F5 刷新或双击即可查看）。

## `v0.2.0` 企业治理与交互式 Web 工作台（新能力速查）

- **交互式 Web 工作台**（需可选依赖 `pip install -e ".[web]"`，前端已预构建内置，运行时 **0 Node.js 依赖**）：
  - 个人本机模式：`python skill_bunker.py web`（默认监听 `127.0.0.1` + 一次性 Session Token + `HttpOnly` Cookie + CSRF 校验）；
  - 企业团队门户模式：`python skill_bunker.py web --mode team --admin-token "<口令>"`（或 `docker compose up -d --build`，支持 `member` 只读浏览/推荐/提报 Wishlist、`admin` 审批/策略/导入/删除分权及 `X-Bunker-Actor` 审计署名）。
- **企业治理与供应链安全（核心仍保持 0 第三方依赖）**：
  - 策略与审批：`policy show|set`（`config/policy.json`）、`approve`（绑定 SHA-256 哈希，文件变更自动撤回审批标记 `approval_stale`）、`audit-log`（append-only `.skill-bunker/audit_log.jsonl`）；
  - 离线仿真与门禁：`eval-triggers`（双语正反例触发仿真）、`ci-check [--strict]`（可直接接入 GitHub Actions / GitLab CI）、`insights`（岗位覆盖与合规 KPI）；
  - 中央源与断网分发：`registry add|list|remove|sync`、`lock generate|verify`（`bunker.lock.json`）、`bundle export|import`（`.bunker-bundle.zip` 内网离线包）与 5 大企业岗位蓝图 `profile init-enterprise`（详见 [docs/ENTERPRISE_GUIDE.md](./docs/ENTERPRISE_GUIDE.md)）。
