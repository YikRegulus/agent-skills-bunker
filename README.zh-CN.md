# Agent Skills 调度台（`agent-skills-bunker`）

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![零第三方依赖](https://img.shields.io/badge/运行时依赖-零外部依赖(纯标准库)-16A34A)](#60-秒零门槛开箱)
[![全平台支持](https://img.shields.io/badge/平台-Windows%20%7C%20macOS%20%7C%20Linux-4F46E5)](#60-秒零门槛开箱)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B)](./LICENSE)

[English README](./README.md) · [**保姆级从零开始图文步骤指南 (docs/USER_GUIDE.md)**](./docs/USER_GUIDE.md) · [更新日志 (CHANGELOG.md)](./CHANGELOG.md)

**一个零第三方依赖、跨平台、开箱即用的开源 AI Agent Skills 调度台与个人私有制品库。**
无论你是软件开发者，还是把 AI Agent 当作**个人生活助手与职场工作助手**的日常用户，都可以先通过该项目把网上收集来的 Skill 集中**安全排雷、大白话看懂、隔离测试、同类横评择优、轻量微调、按场景智能配装**，再放心安装到全局或无痕装进具体项目。

---

## 60 秒零门槛开箱

### 方式 A：免 Git、免安装、直接聊天（强烈推荐日常工作/生活用户）

**不用装 Git、不用 `pip install`、不用配 API Key、甚至不用手动初始化：**

1. 在 GitHub 点击 **`Code → Download ZIP`**，解压到任意文件夹（例如 `D:\AgentSkills调度台`）。
2. 用 **Antigravity / Claude Code / Cursor / Codex** 打开**直接包含 `AGENTS.md` 和 `skill_bunker.py` 的那一层文件夹**。
   > **⚠️ 解压防踩坑提醒（非常重要）**：右键解压 GitHub 压缩包常会多套一层 `agent-skills-bunker-main\` 子目录！**千万不要打开外层空壳目录**，一定要直接打开里面能一眼看到 `AGENTS.md` 的那一层，否则宿主 Agent 不会自动加载内置的 6 个 `bunker-*` 元 Skill！*（3 秒自检暗号：打开后随便问一句“你能看到 `bunker-bootstrap` 吗？”，回答能看到就说明打开对了。）*
3. **直接说人话提需求**——丢一个 GitHub 链接、贴一段公众号/论坛看到的 Prompt，或者直接问：
   > “帮我整理电脑里已有的 skill” / “帮我扫描下 `D:\projects\my-app` 推荐一套适合的 skill”

背后全自动完成的一切：
- 根目录内置的 `AGENTS.md`、`CLAUDE.md`、零安装启动器 `skill_bunker.py` 和 **6 个 `bunker-*` 管理元 Skill** 会静默检测 Python 3.11+（缺失或遇到 Windows 商店假占位符会主动询问帮你一键装好）、1 秒自动建好隔离的 `./vault/` 个人库，并在无 Git 环境下走纯 Python GitHub ZIP / API 通道拉取与检查更新。
- 试用激活自动挂载在当前打开的目录内，**全程零切换窗口**；以后下新版 ZIP 只需把旧目录里的 `./vault/` 整夹拷走即可 100% 无损升级。

### 方式 B：开发者命令行（`git clone` + 全局命令）

要求：Python 3.11+（**0 第三方运行时依赖**）：

```bash
git clone https://github.com/YikRegulus/agent-skills-bunker.git
cd agent-skills-bunker
python -m pip install -e .

# 1. 初始化你的个人技能库（安装后同时提供 agent-skills-bunker 与短别名 skill-bunker）
skill-bunker init

# 或先用 10 秒零风险示范库体验离线看板与全部功能：
skill-bunker demo ./demo-vault
```

---

## 跨项目日常怎么用？（零侵入「双窗口分工」标准流程）

无需修改任何全局 Agent 规则、也无需强制全局安装命令行，把本文件夹当作**独立的调度总控窗口**即可干净管遍电脑上所有项目：

1. **在「调度台窗口」完成选品、体检、推荐与派发**：
   - 刷到新 Skill 链接或好 Prompt → 丢进调度台冷库体检 + 生成大白话卡片；
   - 给某个业务项目配装 → 直接把项目根目录发给调度台（如“帮我扫一下 `D:\projects\my-app` 推荐适合的 skill”），调度台 0.1 秒只读扫描其技术栈与已有 Skill（`scan-project`），优先从私有库推荐并避坑；
   - 一键受控部署 → 用 `target add-project` 注册项目根目录（自动映射到 `.agents/skills` 等子目录），团队 Git 项目加 `--local-only` 无痕安装，绝不污染团队代码仓库。
2. **切回「业务项目窗口」专注干活**：
   - 在业务项目里**新开一个对话**（刷新宿主 Agent 的 Skill 缓存），派发进去的 Skill 立刻自动生效。
3. **在业务项目改顺手了 → 随时回「调度台窗口」沉淀复用**：
   - 运行 `pull-back` 把业务项目里的实战调优回流进调度台的 `custom/`，以后新项目一键复用；打开 `vault/index/dashboard.html` 点击卡片上的 `📍 项目名` 徽章即可一键反查每个项目当前装着哪些装备。

---

## 日常最常用的 5 句话（零命令行直接用）

打开你的调度台文件夹后，不用背任何命令，直接对宿主 Agent 说：

| 你的真实场景 | 直接这样对 AI 说 |
| :--- | :--- |
| **收录并看懂新 Skill** | “帮我收录这个链接 `<URL>`（或我贴的这段 Prompt），查下安不安全、用大白话告诉我它能干嘛” |
| **同类多选一 / 择优** | “帮我横向对比 A、B、C 这三个写作/前端 skill，告诉我差异、该留哪个或怎么合并精华” |
| **按任务或新项目配装** | “这是我的完整任务提示词 / 新项目领域描述（不要直接执行），帮我从库里配一套最合适的 skill 并提醒避坑” |
| **英文 Skill 顺手微调** | “把 X skill 派生到 custom，套一层「轻量双语壳」补中文触发词和中文回复习惯，保留原版主体方便以后升级” |
| **装全局 / 无痕装项目** | “看看我全局现在装了哪些 skill 占多少 Token；把 X 装到全局 / 无痕装到项目 Y 里（不污染 Git）” |

---

## 核心优势与能力全景

`agent-skills-bunker` 围绕“**安全隔离体检 → 试跑横评择优 → 三方轻量微调 → 精准调度分发**”打造了一套完整闭环：

- **冷库收纳 + 按需隔离试用**：网上搜罗的几十上百个 Skill 统一收入冷库 `vault/library/`（默认绝不加载进上下文、不浪费常驻 Token），试用谁才临时挂载谁，测完一键卸载。
- **双模大模型架构（免 Key 对话 + 可选独立 API / Ollama）**：
  - **模式一（宿主 Agent 原生模式，0 API Key）**：通过 `AGENTS.md` + 6 个内置 `bunker-*` 元 Skill 直接由你正在用的 AI 客户端驱动。
  - **模式二（可选独立 LLM / 本地 Ollama）**：支持 DeepSeek / Qwen / OpenAI / Gemini / OpenRouter / Ollama（`llm config --preset ...`），解锁无头批处理 `ai analyze / triage / compare / recommend`（密钥存于 `.gitignore` 忽略的 `config/llm.local.json`）。
- **五道防误删安全体系（极度保守，拒绝误删）**：
  - 所有删除/瘦身/重置/卸载操作（`delete`、`prune-rejected`、`reset-custom`、`undeploy`、`profile delete`、`ingest --clean-source`）默认走**先复制校验、再移入 `vault/.trash/` 回收站**的软删除，随时支持 `trash restore <id>` 一键还原；
  - 默认只读预览（Dry-run）+ 精确敲出目标名称二次确认（`--confirm <exact-id>`）；
  - `bunker-*` 绝对禁删，⭐主力（`pinned`）、含 `custom/` 魔改或已外部部署的 Skill 默认上锁；`delete` 绝不越权删外部副本；`undeploy` 遇到手动改过的 `drifted` 副本直接拒删并提醒先 `pull-back` 回流。
- **6 环节全链路中英双语体验**：
  - 中/英文双语 Prompt 注入与密钥外发高危安全门禁；自动探测 `en`/`zh`/`bilingual` 原文语种；中英混合触发评测；「原始描述 + 规范化意图」双通道跨语种冲突雷达；默认推荐「轻量双语壳」汉化保三方合并无冲突；`recommend --alt-query` 公平双语计分与大库 `catalog-brief` 分组精排。
- **上游只读 + 真三方 Diff 局部微调**：
  - `upstream/`、`base/`、`custom/` 三轨分离，上游发新版绝不覆盖你的本地微调，随时查看真三方差异并辅助合并；业务项目里顺手改顺手的版本也可 `pull-back` 反向回流回库。
- **精准分发与无痕使用**：
  - 支持多客户端聚合全局目标 `global-all`、`installed`（账本 + 磁盘实扫野生 Skill 统计真实常驻 Token），以及项目级 `--local-only` 无痕挂载（写入 `.git/info/exclude`，绝不污染团队 Git 状态）。
- **明亮现代风单文件离线看板（`vault/index/dashboard.html`）**：
  - 每次变动自动刷新，支持浅色/深色切换、4 大类 × 18 子类与 ⭐主力 / 📍已安装 / 语种筛选；
  - 详情弹窗内置 **4 页签 Markdown 直读**（概览 / 深度分析 / 实测记录 / SKILL 原文），底部横评卡片**点击弹窗阅读全文**，多选勾对比，一键复制大白话指令给宿主 Agent。
- **零版权风险分享 + 安全换机备份**：
  - 支持声明式 `Skill Pack` 分享精选清单（只传来源、评分、推荐语和避坑提示，不二次分发第三方源码）；支持导出标准扁平目录与 `ATTRIBUTIONS.md`；内置 `backup` 一键打包换机（自动剔除 API 密钥、旧机路径与回收站并附恢复清单）。
- **4 大类 × 18 子类显式分层分类**：
  - **个人生活（`life/*`）**：日常与出行规划、财务记账与消费决策、健康运动与饮食、学习笔记与知识管理
  - **职场办公（`work/*`）**：写作与文档处理、信息调研与资料整理、数据分析与表格报表、设计创意与多媒体、沟通协作与社媒运营、效率工具与项目管理
  - **研发工程（`engineering/*`）**：前端与界面开发、后端与系统架构、测试与质量保障、运维部署与云原生、代码审查与安全重构、数据工程与 AI 开发
  - **Agent 生态（`agent/*`）**：Skill 与 Prompt 工程、MCP 与跨端自动化（及 `other/uncategorized`）

---

<details>
<summary><b>完整 CLI 速查表（点击展开 — 全部命令均支持 <code>--workspace &lt;dir&gt;</code> 与 <code>--json</code>）</b></summary>

退出码约定：`0` 成功，`1` 错误，`2` 安全门禁拦截，`3` 内容去重冲突。
未运行 `pip install` 时，直接把 `skill-bunker` 换成 `python skill_bunker.py` 即可运行。

- **初始化与多库切换**：`init` / `workspace show|use` / `demo`
- **随手囤货与多通道入库**：`wish add|list|remove|import-all` / `import-url`（GitHub `/blob/.../SKILL.md` 自动拉取完整目录保住脚本）/ `import-git [--scan|--skill|--all]` / `import-npx` / `import-local`（目录与 `.zip`）/ `import-text`（粘贴正文入库）/ `ingest [--from]` / `new`
- **安全体检、看板与维护**：`audit` / `risk-review` / `collisions` / `budget` / `reindex` / `dashboard` / `check-updates`（无 Git 自动走 GitHub REST API）/ `update` / `backup`（无密钥换机备份）/ `doctor --fix`
- **保守软删除与回收站**：`delete <id> [--confirm <id>]` / `prune-rejected` / `trash list|restore|empty`
- **横评与双语推荐**：`compare [--save]` / `comparisons` / `supersede` / `catalog-brief [--category|--status|--pinned-only|--compact]` / `recommend <query> [--alt-query <translated>]`
- **试用隔离与三方魔改**：`activate` / `deactivate` / `active` / `customize` / `diff [--mode 3way]` / `mark-merged` / `reset-custom <id> [--confirm <id>]`
- **Profile 组包、分发与回流**：`scan-project <项目根目录>` / `profile list|check|create|edit|delete` / `export-curated`（附 `ATTRIBUTIONS.md`）/ `pack export|import` / `target init|add|add-project|list`（含 `global-all`）/ `deploy [--local-only] [--trial]` / `deploy-profile` / `undeploy` / `installed`（账本 + 磁盘实扫野生 Skill）/ `deploy-status` / `sync` / `pull-back [--path] [--sync-siblings]`
- **独立大模型模式（可选）**：`llm config|show|test` / `ai analyze` / `ai triage` / `ai compare` / `ai recommend`

</details>

---

## 路线图

- **Phase 1（`v0.1.0`）**：零依赖 Python 核心引擎 + CLI + 6 个内置管理元 Skill + 五道防误删回收站体系 + 6 环节双语支持 + 单文件离线 HTML 看板 + 三平台 CI。
- **Phase 2（当前 — `v0.2.0`）**：内置预构建 **React + FastAPI 交互式 Web 工作台**（`skill-bunker web`，运行 0 Node.js 依赖）、**企业级治理底座**（`policy.json` 策略门禁、哈希绑定审批、`audit_log.jsonl` 审计日志、离线双语触发仿真 `eval-triggers`、`ci-check` PR 门禁）、**Team Registry / `bunker.lock.json` / 断网离线分发包**、5 大全岗位蓝图及 `Dockerfile`/`docker-compose.yml` 团队门户部署（详见 [docs/ENTERPRISE_GUIDE.md](./docs/ENTERPRISE_GUIDE.md)）。
- **Phase 3（规划中）**：MCP Server 模式与企业 SSO/OIDC 集成。

## 参与贡献与开源协议

欢迎提 Issue 与 PR！架构说明与 26 项零依赖单元测试运行方式见 [CONTRIBUTING.md](./CONTRIBUTING.md)。

本项目基于 [MIT License](./LICENSE) 开源。
