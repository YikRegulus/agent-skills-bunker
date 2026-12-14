# `skill-lab` — 面向研发与日常个人/工作助手的开源 AI Agent Skill 实验室

[English README](./README.md) · [**完整从零开始使用说明与步骤演示 (docs/USER_GUIDE.md)**](./docs/USER_GUIDE.md)

**一个零第三方依赖、跨平台（Windows / macOS / Linux）的开源 AI Agent Skill 评测实验室与个人私有制品库。** 无论你是软件开发者，还是把 AI Agent 当作**个人生活助手与职场工作助手**的日常用户，都可以用它集中收集、安全排雷、试用对比、分类整理、局部魔改并分发各种 `SKILL.md`。

## 双模大模型支持（免 Key 对话 + 可选独立 API / Ollama）

- **模式一：宿主 Agent 原生模式（强烈推荐非程序岗 & 日常首选，无需 API Key）**：用 Antigravity / Claude Code / Cursor / Codex 打开你初始化好的技能库文件夹，自带的 `AGENTS.md` + 5 个 `lab-*` 管理元 Skill 会直接驱动客户端内置大模型，全程说人话聊天管理。
- **模式二：独立 LLM 模式（适合批处理快筛 / 纯终端 / 未来 Web 端）**：可选通过 `skill-lab llm config --preset deepseek|qwen|openai|gemini|openrouter|ollama` 接入任意 OpenAI 兼容接口或免费本地 Ollama，直接运行 `skill-lab ai analyze / triage / compare / recommend`（密钥存于 `.gitignore` 忽略的 `config/llm.local.json`）。

---

## 为什么做 `skill-lab`？

现有热门开源工具（`npx skills`、`runkids/skillshare`、`jiweiyeah/Skills-Manager`）擅长解决**“确定要装之后，如何同步到多个 IDE”**；而 `skill-lab` 专注于它们之前的 **“调研、评测、择优、魔改与按需推荐层”**，并与它们天然互补：

- **冷库收纳 + 按需激活**：先放心把网上收集的几十上百个 skill 全收进冷库 `library/`（默认不加载，绝不污染 Agent 上下文），试用谁才激活谁。
- **人话安全体检 + 高危门禁**：入库自动扫描 Prompt 注入、危险脚本、凭据读取与外发，给出普通人能看懂的风险解读；高危 skill 激活/分发前自动拦截确认，支持 `config/audit_rules.json` 自定义规则。
- **4 大类 × 18 子类显式分层分类**：覆盖 **个人生活（`life/*`）**、**职场办公（`work/*`）**、**研发工程（`engineering/*`）** 与 **Agent 生态（`agent/*`）**，支持前缀筛选和自定义扩至 3 级。
- **同类横评择优 + 需求场景智能推荐**：多 skill 横向对比输出「支配 / 互补 / 融合精华」结论并双向记录 `superseded_by`；以后遇到真实需求直接问 Agent，先从你的私有库精准配队、附带历史避坑提醒与冲突/Token 体检，再对外网补缺。
- **上游只读 + 本地魔改真三方 Diff**：`upstream/`、`base/`、`custom/` 三轨分离，上游发新版绝不覆盖你的本地微调，随时看三方差异并辅助合并。
- **不污染公司项目 Git + 双向回流**：支持 `--local-only` 写入 `.git/info/exclude` 无痕使用或灰度试用，`undeploy` 一键撤出，业务项目调优后可 `pull-back` 回流实验室。
- **零版权风险分享 + 离线可视化看板**：支持声明式 `Skill Pack` 分享精选清单（只传来源、评分、推荐语和避坑提示，不侵权二次分发源码），内置 `skill-lab dashboard` 生成双击即用的单文件离线 HTML 看板。

---

## 60 秒快速上手

### 方式 A：零门槛开箱（强烈推荐非程序岗 — 不用装 Git、不用 `pip install`、不用手动初始化！）
1. 在 GitHub 点击 **`Code → Download ZIP`**，解压到任意文件夹（如 `D:\我的AI技能库`）。
2. 用 **Antigravity / Claude Code / Cursor / Codex** 直接打开这个解压文件夹。
3. **直接说话提需求**（如“帮我整理电脑里的 skill”或直接丢一个 GitHub Skill 链接）：
   - 根目录内置的 `AGENTS.md`、`CLAUDE.md`、`skill_lab.py` 与 6 个 `lab-*` 元 Skill 会自动检测 Python（缺失时主动询问帮你安装）、1 秒静默建好 `./vault/`、无 Git 时自动走纯 Python GitHub ZIP 通道拉取（也支持直接导入 `.zip` 压缩包或直接粘贴一段 Prompt 文本），全程零切换窗口。
   - 以后下新版 ZIP 升级时，把旧目录里的 `./vault/` 整个拷过去即 100% 无损保留数据！

### 方式 B：开发者命令行方式（`git clone` + 全局命令）
要求：Python 3.11+（零外部依赖）。

```bash
git clone <your-repo-url> skill-lab
cd skill-lab
pip install --no-build-isolation -e .

# 1. 交互式选择你的个人技能管理文件夹（或直接放 ./vault）
skill-lab init

# 或者先用 10 秒零风险演示模式体验完整功能：
skill-lab demo ./demo-vault
```

`skill-lab init` 会引导你指定存放所有 Skill 的管理目录（如 `D:\my-skill-vault` 或 `~/my-skill-lab`），自动探测电脑里已安装的 Antigravity / Claude Code / Cursor / Codex / `.agents` 目录，配置好 6 个内置管理元 Skill，并把默认路径记入 `~/.skill-lab/config.json`。

---

## 零命令行「说人话」速查卡（推荐给生活/职场用户）

用 **Antigravity / Claude Code / Cursor / Codex** 打开你初始化好的技能库文件夹，无需背命令，直接说话即可：

| 你想做什么 | 直接这样对 Agent 说 |
| :--- | :--- |
| **收录并看懂一个新 Skill** | “帮我收录这个链接 `<URL>`，看看它是干嘛的、怎么用、安不安全、Windows 能不能跑” |
| **批量扫雷一个合集仓库** | “先扫一下这个 GitHub 仓库里有哪些 skill，帮我快筛出最值得试的 3 个” |
| **试用并打分** | “激活 X skill，帮我做个对比实测看看比裸跑强在哪，顺便打分” |
| **同类多选一 / 取长补短** | “帮我横向对比 A、B、C 这三个写作/React skill，分析差异并决定留哪个” |
| **局部微调适配自己** | “把这个 skill 派生到 custom，改成默认中文输出、删掉不需要的步骤，给我看 diff” |
| **按真实需求挑 Skill** | “我要做一个日本自由行攻略 / 自动化周报 / FastAPI+React 后台，帮我从库里配一套 skill” |
| **安装到全局或业务项目** | “把选好的这几个无痕装到我的项目 X 里，不要污染 git status” |

---

## 常用 CLI 速查（均支持 `--workspace <dir>` 与 `--json`）

- **初始化与多库切换**：`init` / `workspace show|use` / `demo`
- **随手囤货与入库**：`wish add|list|remove|import-all` / `import-url` / `import-git [--scan|--skill|--all]` / `import-npx` / `import-local`（含 `.zip`）/ `import-text`（粘贴正文入库）/ `ingest [--from]` / `new`
- **体检、看板与维护**：`audit` / `risk-review` / `collisions` / `budget` / `reindex`（自动联动刷新 `dashboard.html`）/ `dashboard` / `check-updates` / `update` / `prune-rejected` / `backup`（无密钥换机备份）/ `doctor --fix`
- **横评与推荐**：`compare [--save]` / `comparisons` / `supersede` / `catalog-brief` / `recommend`
- **试用与三方魔改**：`activate` / `deactivate` / `active` / `customize` / `diff [--mode 3way]` / `mark-merged` / `reset-custom`
- **组包、分发与分享**：`profile list|check` / `export-curated` / `pack export|import` / `target init|add|list`（含 `global-all`）/ `deploy [--local-only] [--trial]` / `deploy-profile` / `undeploy` / `installed`（反查已装列表与 Token）/ `deploy-status` / `sync` / `pull-back`
- **独立大模型模式（可选）**：`llm config|show|test` / `ai analyze` / `ai triage` / `ai compare` / `ai recommend`

---

## 路线图

- **Phase 1（当前）**：零依赖 Python 核心库 + CLI + 5 个内置管理元 Skill + 离线 HTML 看板 + 三平台 CI。
- **Phase 2（规划中）**：FastAPI + React/Vite/TypeScript 本地全功能 Web 工作台（Monaco 在线编辑、可视化三方 Diff、横向对比台、需求推荐助手），直接复用 `src/skill_lab/services/*`。
