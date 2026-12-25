# Agent Skills 调度台（`agent-skills-bunker`）完整使用说明与从零到精通步骤演示

无论你是**把 AI Agent 当作个人生活助手、职场办公助手的非程序岗用户**，还是**同时使用多款 AI 编程工具的软件开发者**，这份指南都会带你从 `git clone` 下载开始，一步步完成文件夹选择、初始化、安全排雷、试用横评、按需推荐与分发落地。

---

## 一、先选一种“大模型驱动模式”（两种全支持！）

`skill-bunker` 同时支持以下两种大模型工作模式，你可以只用模式一，也可以两者混用：

| 对比项 | 模式一：宿主 Agent 原生模式（**强烈推荐非程序岗 & 日常首选**） | 模式二：独立 LLM API / 本地 Ollama 模式（**适合批处理 / 纯终端 / 未来 Web 端**） |
| :--- | :--- | :--- |
| **大模型从哪来？** | 直接复用你正在用的 **Antigravity / Claude Code / Cursor / Codex** 客户端自带模型 | 自己配置 API Key（DeepSeek / 通义千问 / OpenAI / Gemini / OpenRouter）或免费本地 **Ollama** |
| **需要额外买 API Key 吗？** | **完全不需要！** 零配置、不交第二份钱 | 需要 API Key 或本地跑 Ollama（密钥仅存本地 `config/llm.local.json`，自动 gitignore） |
| **需要背 CLI 命令吗？** | **完全不需要！** 用 Agent 打开你的技能库文件夹，直接说人话聊天即可 | 在终端直接运行 `skill-bunker ai analyze / triage / compare / recommend` |
| **最擅长场景** | 日常对话收录、沙箱深度试用、局部魔改调优、复杂需求交互式配队 | 一次对 20+ `inbox` 批量自动快筛、无 IDE 环境下快速分析和推荐 |

---

## 二、第 1 步：下载并启动（两种上手方式，非程序岗首选方式 A）

### 方式 A：零门槛开箱（强烈推荐非程序岗 — 不用装 Git、不用 `pip install`、甚至不用手动敲命令！）

1. **在 GitHub 页面点击绿色 `Code` → `Download ZIP`**，把压缩包下载到电脑上；
2. **选择一个文件夹解压**，例如 `D:\AgentSkills调度台`（解压后找到**直接包含 `skill_bunker.py`、`AGENTS.md`、`src/` 的那一层文件夹**）；
3. **直接用你的 Agent 客户端（Antigravity / Claude Code / Cursor / Codex）打开那一层文件夹**；
   > **⚠️ 解压防套娃提醒**：如果右键解压后多套了一层 `agent-skills-bunker-main\` 子目录，**务必打开里面的 `agent-skills-bunker-main` 这一层**，不要打开外层空壳目录，否则宿主 Agent 不会自动加载 `AGENTS.md` 和 6 个 `bunker-*` 元 Skill！（打开后可以随口问一句“你能看到 `bunker-bootstrap` 吗？”3 秒确认生效。）
4. **直接开口说话，想干嘛就说啥**——甚至不用专门说“帮我初始化”：
   - 你可以直接说：**“帮我初始化这个项目”**（Agent 会引导你确认放在 `./vault/` 或自选文件夹，并询问要不要把电脑里已有 Skill 收编进来）；
   - **或者直接说你的真实需求**，比如：**“帮我整理一下我电脑里以前装的 skill”** 或 **“帮我看看这个链接里的 skill 干嘛的、安不安全：`https://github.com/...`”**！
   - *后台全自动发生的事*：
     - Agent 通过根目录自带的 `AGENTS.md` + `bunker-bootstrap` 自动检测你的 Python 环境（如果电脑没装 Python 3.11+，会主动征求你同意，调用 `winget`/`brew`/`apt` 帮你一键装好）；
     - 检测到 `./vault/` 尚未创建时，**1 秒静默自动运行 `python skill_bunker.py init ./vault --set-default`** 建好你的个人技能库，然后**当场立刻继续完成你的实际需求**；
     - 你电脑完全没装 Git 也没关系——拉取 GitHub 仓库或子目录链接时会自动走纯 Python ZIP 下载通道，也支持直接把网上下载的 `.zip` 压缩包拖进来导入；
     - **以后官方发布新版 ZIP 升级时**：只需把你旧文件夹里的 **`vault/` 整个文件夹复制进新版解压目录**，所有收集的 Skill、评分、横评报告和魔改记录 100% 无损保留！

---

### 方式 B：开发者命令行方式（`git clone` + 全局 `skill-bunker` 命令）

如果你习惯命令行、或想在任意终端目录直接敲 `skill-bunker` 命令：

1. 检查前置环境（Python 3.11+ 与 Git）：
   ```powershell
   python --version
   git --version
   ```
   *(可选：如需直接拉取 `skills.sh` 生态包，建议同时安装 Node.js 以支持 `npx skills`。)*

2. 下载开源工具仓库并本地可编辑安装（零第三方 Python 依赖）：
   ```powershell
   git clone https://github.com/YikRegulus/agent-skills-bunker.git
   cd agent-skills-bunker
   python -m pip install -e .
   skill-bunker --version
   # 预期输出：skill-bunker 0.1.0
   ```
   > **提示**：以后工具发新版时，回到这个 `skill-bunker` 目录执行 `git pull` 即可，你的个人技能库（`./vault/` 或独立外部文件夹）完全隔离、零冲突。

---

## 三、第 2 步：认识初始化后的技能库文件夹与多库切换

无论是方式 A 自动建在解压目录下的 **`./vault/`**，还是方式 B 手动运行 `skill-bunker init` 自选外部目录（例如 `D:\my-skill-vault`），生成的目录结构完全一致：

```powershell
# 开发者手动初始化到独立目录（可选）
skill-bunker init
# 或非交互一键指定路径：
skill-bunker init D:\my-skill-vault --set-default --git
```

### 这一步自动帮你做好了 5 件事：
1. 在你选的目录（如 `D:\my-skill-vault`）建好完整的冷库骨架：
   ```text
   D:\my-skill-vault\
   ├── .skill-bunker-root          # 工作区根标记
   ├── AGENTS.md                # Agent 协作总纲（Antigravity/Claude/Cursor/Codex 自动识别）
   ├── CATALOG.md               # 自动生成的全库总览仪表盘
   ├── config/
   │   ├── categories.json      # 4 大类 × 18 子类显式分层分类（生活/职场/研发/Agent）
   │   ├── profiles.json        # 预置技能组合包（life-assistant / work-essentials / engineering-core / curated-all）
   │   ├── audit_rules.json     # 自定义安全审计规则与白名单
   │   ├── wishlist.json        # 随手收藏待调研链接
   │   ├── targets.local.json   # 已自动探测你电脑上的 AI 工具目录（不提交 Git）
   │   └── llm.example.json     # 独立大模型配置示例（实际密钥写 llm.local.json，不提交 Git）
   ├── library/                 # Skill 冷库（收集 100 个也不自动加载，零上下文污染）
   ├── comparisons/             # 同类多 Skill 横评与择优报告归档
   ├── index/
   │   ├── catalog.json         # 聚合总索引
   │   └── dashboard.html       # 单文件离线交互看板（双击浏览器即看！）
   ├── playground/              # 试用沙箱目录
   └── .agents/skills/          # 常驻 6 个内置管理元 Skill（bunker-*）
   ```
2. **自动探测本机 AI 工具**：自动识别你电脑上已安装的 `~/.agents/skills`、`~/.gemini/config/skills`（Antigravity）、`~/.claude/skills`、`~/.cursor/skills`、`~/.codex/skills`，写入 `config/targets.local.json`。
3. **记住默认管理目录**：写入 `~/.skill-bunker/config.json`，以后你在电脑**任意路径**敲 `skill-bunker` 命令都会自动指向你的 `D:\my-skill-vault`。
4. **装好 6 个内置 `bunker-*` 管理元 Skill**：只要用 Agent 客户端打开 `D:\my-skill-vault`，即可进入“零命令行聊天模式”。
5. **支持多库随时切换**（例如同时管“个人私房库”和“公司团队库”）：
   ```powershell
   skill-bunker workspace show                   # 查看当前激活和默认技能库
   skill-bunker init D:\team-skill-vault         # 再建一个公司团队库
   skill-bunker workspace use D:\team-skill-vault # 切换默认库
   skill-bunker --workspace D:\my-skill-vault list # 临时指定某个库操作
   ```

---

## 四、第 3 步：10 秒零风险体验全套能力（强烈建议先跑一次！）

在往自己库里导入外部 Skill 前，先用 `demo` 建一个临时演示库亲眼看一遍效果：

```powershell
skill-bunker demo D:\skill-bunker-demo
```

它会生成 3 个无版权原创示例 Skill（职场周报 Pro、职场周报 Lite、含模拟高危脚本的旅行攻略助手）与一份横评报告。你可以立刻体验：

```powershell
# 1. 查看技能列表
skill-bunker --workspace D:\skill-bunker-demo list

# 2. 体验安全体检与高危门禁拦截（会返回退出码 2 并给出人话风险解释！）
skill-bunker --workspace D:\skill-bunker-demo audit trip-planner-helper
skill-bunker --workspace D:\skill-bunker-demo activate trip-planner-helper

# 3. 体验触发冲突雷达（自动发现两个周报 skill 描述高度重合！）
skill-bunker --workspace D:\skill-bunker-demo collisions

# 4. 体验按场景推荐
skill-bunker --workspace D:\skill-bunker-demo recommend "整理每周工作汇报"
```

然后直接双击打开 **`D:\skill-bunker-demo\index\dashboard.html`**，就能在浏览器里离线搜索、按「个人生活 / 职场办公 / 研发工程」分组筛选、看红黄绿安全灯和评分！体验完直接删除 `D:\skill-bunker-demo` 即可。

---

## 五、第 4 步：日常实战演示（双模式任选）

### 模式一：宿主 Agent 原生模式（最推荐非程序岗 & 日常免 Key 使用）

**操作前提**：直接用 **Antigravity、Claude Code、Cursor 或 Codex** 打开你初始化好的技能库文件夹（例如 `D:\my-skill-vault`）。

打开后**不需要敲任何命令**，直接按下面这些真实场景跟 Agent 聊天：

#### 场景 1：在网上看到一个 Skill 链接，不确定干嘛的、安不安全
> **你对 Agent 说**：
> “帮我收录这个链接 `https://github.com/vercel-labs/agent-skills/tree/main/skills/react-best-practices`，先做安全体检，然后用中文告诉我它具体干什么、怎么问才会触发、有没有前置依赖或 Windows 坑，顺便帮我归类。”

*后台自动发生的事*：Agent 自动调用 `bunker-intake-analyzer` → 运行 `skill-bunker import-url` 收入冷库 → 运行 `audit` 排雷 → 通读源码生成中文 `reports/analysis.md` 和正反例触发集 `reports/eval_cases.json` → 自动填好中文能力画像和分类并刷新总表。

#### 场景 2：发现一个包含 30 个 Skill 的合集仓库，不想盲目全装
> **你对 Agent 说**：
> “先扫一下 `https://github.com/anthropics/skills` 里都有哪些 skill，帮我挑出适合职场文档写作和办公效率的导入，再做一次 80/20 快速初筛。”

*后台自动发生的事*：Agent 先跑 `import-git --scan` 列出全部候选和风险，按你兴趣导入后对 `inbox` 做 10 秒/个快筛，直接筛掉水货，只深挖精品。

#### 场景 3：把电脑里以前零散装过的 Skill 全部收编整理
> **你对 Agent 说**：
> “帮我把电脑里 `~/.agents/skills` 和 `~/.claude/skills` 以前装过的 skill 全部收编进实验室统一做一次体检和分类。”

#### 场景 4：收集了 3 个同类 Skill，不知道留哪个
> **你对 Agent 说**：
> “帮我把库里这 3 个写周报/做 PPT/React 的 skill 横向对比一下，列出相似点、差异、各自适用场景，告诉我该留哪一个、淘汰的标上替代关系，或者要不要把两个的优点合并成一个。”

*后台自动发生的事*：Agent 激活 `bunker-trial-evaluator` → 生成 `comparisons/<slug>.md` 能力对照表 → 给出「严格支配 / 互补共存 / 建议融合」结论 → 自动执行 `supersede` 记录双向替代关系。

#### 场景 5：某个 Skill 80% 满意，但想局部微调成自己的习惯
> **你对 Agent 说**：
> “`weekly-report-pro` 整体不错，帮我派生到 `custom/`，改成默认输出简洁中文表格、去掉不需要的英文礼貌套话，改完给我看 diff。”

*后台自动发生的事*：Agent 激活 `bunker-skill-customizer` → 自动创建只读 `base/` 和可编辑 `custom/`（绝不破坏 `upstream/`）→ 修改并展示逐行 Diff → 以后上游发新版还能帮你做三方智能合并！

#### 场景 6：把准备干的一件事的【完整提示词】直接贴进来，补一句“帮我推荐适合的 skill”
> **你对 Agent 说**：
> “【把你准备交给 AI 执行的整段完整任务提示词原样贴在这里，比如：帮我做一个带权限管理、Excel 导出、自动生成 Word 周报的 Next.js 后台，或者规划 7 天日本自由行+家庭预算表……】
>
> 帮我推荐适合的 skill。”

*后台自动发生的事*：Agent 触发 `bunker-skill-recommender` 并**严格遵守防误执行护栏（绝不会直接替你干那件事）** → 自动剖析你长提示词里的交付物格式、技术栈和隐含阶段，拆出 2~4 个能力槽 → 调 `catalog-brief` 通览私有库做跨语言语义精排（优先 `L3/L2` 实测精品、强制带出 `caveats` 避坑提示、诚实标出哪些环节**无需额外 Skill**）→ 高亮你曾经淘汰过的坑货与替代品 → 对库内空白槽位补推荐 1~3 个外网高口碑候选及一键入库命令 → 顺手做整队冲突与 Token 预算体检！

#### 场景 7：新建了一个项目，告诉 Agent 这个项目的领域/业务定位，配一套长期 Skill 蓝图
> **你对 Agent 说**：
> “我刚建了一个项目 `D:\projects\my-biz-app`，未来专门用来做跨境电商选品分析、竞品调研、自动出周报 PPT 和 Python 数据清洗脚本，帮我规划一套适合这个项目的 skill 组合。”

*后台自动发生的事*：Agent 按项目全周期自动拆分为 **「常驻核心包（高频低 Token、严防冲突）」** 与 **「按需阶段包（特定环节才启用）」** → 私有库优先 + 避坑 + 外网补缺 → 顺手建议保存为 `config/profiles.json` 里的专属 Profile（如 `proj-ecommerce-ops`），并给出 `target add` + `deploy-profile ... --local-only` 一键整包装配命令！

---

### 模式二：独立 LLM 模式（纯终端批处理 / 脱离 IDE / 支持免费本地 Ollama）

如果你想在纯终端里一键跑 AI 分析、批量快筛或推荐（无需打开 Agent IDE），只需 30 秒配好任意 OpenAI 兼容接口：

```powershell
# 方式 A：使用 DeepSeek（国内性价比高）
skill-bunker llm config --preset deepseek --api-key "sk-你的Key"

# 方式 B：使用通义千问（DashScope）
skill-bunker llm config --preset qwen --api-key "sk-你的Key"

# 方式 C：使用 OpenAI / Gemini / OpenRouter
skill-bunker llm config --preset openai --api-key "sk-你的Key"
# skill-bunker llm config --preset gemini --api-key "AIza-你的Key"

# 方式 D：使用本机完全免费的 Ollama（无需 API Key）
skill-bunker llm config --preset ollama --model "qwen2.5:7b"

# 查看脱敏配置 & 测试连通性
skill-bunker llm show
skill-bunker llm test
```

> **安全说明**：你的 API Key 仅保存在工作区的 `config/llm.local.json`（已被 `.gitignore` 忽略，绝不会提交进 Git），也可通过环境变量 `SKILL_BUNKER_LLM_API_KEY`、`SKILL_BUNKER_LLM_BASE_URL`、`SKILL_BUNKER_LLM_MODEL` 注入。

连通后即可直接运行 4 条独立 AI 命令：

```powershell
# 1. AI 一键深度拆解单个 Skill（自动写 analysis.md、eval_cases.json 并更新 meta.json 分类与能力画像）
skill-bunker ai analyze <skill-id>

# 2. AI 一键批量快筛全部 inbox（80/20 初筛，加 --auto-reject 可自动淘汰水货）
skill-bunker ai triage --limit 20

# 3. AI 深度横向对比并保存报告
skill-bunker ai compare <id1> <id2> --save my-topic-compare

# 4. AI 按真实需求做跨语言多槽配队推荐
skill-bunker ai recommend "我要建一个 FastAPI + React 数据看板，需要接口规范和 E2E 测试"
```

---

## 六、第 5 步：收集、试用、分发到全局/业务项目与社区分享

### 1. 日常随手囤货（Wishlist）与入库
```powershell
# 刷到好链接没空看，先囤进收藏夹
skill-bunker wish add https://github.com/org/repo/tree/main/skills/my-skill --note "周末看看"
skill-bunker wish list
skill-bunker wish import-all     # 周末一键全部拉入冷库

# 或直接按来源入库
skill-bunker import-url https://github.com/org/repo/tree/main/skills/foo
skill-bunker import-git https://github.com/org/awesome-skills --scan
skill-bunker import-npx vercel-labs/agent-skills@react-best-practices
skill-bunker import-local D:\downloads\some-skill
skill-bunker ingest --from global-agents    # 逆向收编电脑里历史散落的 skill
```

### 2. 试用隔离与局部微调
```powershell
skill-bunker activate <id>                  # 仅挂载这个 skill 到 .agents/skills/ 开始试用
skill-bunker deactivate --all               # 测完一键卸载（自动保护 6 个 bunker-* 元 Skill）

skill-bunker customize <id>                 # 派生 base/ + custom/ 开始局部微调
skill-bunker diff <id> --mode 3way          # 查看上游改动 vs 我的魔改真三方差异
skill-bunker mark-merged <id>               # 上游更新合并完成后推进基线
```

### 3. 注册目标并分发到全局或具体业务项目
```powershell
# 查看自动探测到的全局目标（含一键覆盖本机所有工具的 global-all，以及各客户端独立别名）
skill-bunker target list

# 0.1 秒只读扫描任意业务项目的技术栈、Git 状态与存量野生 Skill
skill-bunker scan-project D:\projects\work-app

# 智能注册项目根目录（自动识别 .agents/skills 及已有 .claude/.cursor 子目录，无需手拼路径！）
skill-bunker target add-project my-work-app D:\projects\work-app
# （若需要完全自定义多目录，也可手动用 target add my-work-app <dir1> <dir2>）

# 分发到本机全部 AI 工具全局目录（或指定 global-agents / global-claude 等）
skill-bunker deploy weekly-report-pro --to global-all

# 反查现在全局和各项目里到底装着哪些 Skill、一共占了多少常驻 Token
skill-bunker installed
skill-bunker installed --to global-all

# 【强烈推荐】无痕分发到公司/团队项目（写入 .git/info/exclude，绝不污染团队 git status！）
skill-bunker deploy weekly-report-pro --to my-work-app --local-only

# 整包管理与部署一个 Profile（如生活助手包 / 职场核心包 / 项目专属包）
skill-bunker profile create proj-my-app --description "我的新项目核心包" --include weekly-report-pro
skill-bunker profile check work-essentials
skill-bunker deploy-profile work-essentials --to global-agents

# 在业务项目里顺手调优了某 skill？直接反向回流进实验室 custom/！
skill-bunker deploy-status
skill-bunker pull-back weekly-report-pro --from my-work-app          # 先预览 Diff
skill-bunker pull-back weekly-report-pro --from my-work-app --apply  # 确认回流

# 不想要了？一键无痕撤出并清理 .git/info/exclude
skill-bunker undeploy weekly-report-pro --from my-work-app
```

### 4. 保守回收站（防误删后悔药）、日常维护、离线看板与社区分享
```powershell
# 保守软删除：先只读预览影响，再精确敲出 Skill ID 移入 vault/.trash/（绝不自动删外部已装副本）
skill-bunker delete some-junk-skill
skill-bunker delete some-junk-skill --confirm some-junk-skill
skill-bunker trash list                         # 查看回收站里的所有可恢复项
skill-bunker trash restore <trash-id>           # 一键无损还原（支持 delete / prune / reset-custom / undeploy）

skill-bunker check-updates                      # 秒级检查上游有无新版（无 Git 环境自动走 GitHub REST API）
skill-bunker doctor --fix                       # 一致性自检（自动刷新手改文件哈希、安全扫描与悬空引用）
skill-bunker prune-rejected --dry-run           # 预览瘦身已淘汰 skill 的大文件（移入回收站并保留去重指纹）
skill-bunker backup                             # 一键安全打包备份 vault/（自动剔除密钥与回收站，附换机恢复清单）
skill-bunker dashboard                          # 手动刷新看板（平时任何改动均已自动刷新，且弹窗内可直接阅读分析与横评全文）

# 导出扁平目录 + ATTRIBUTIONS.md（方便离线归档或对接外部同步流程）
skill-bunker export-curated --profile curated-all

# 导出/导入零版权风险的精选清单包（只传来源链接 + 推荐语 + 评分 + 避坑，不侵权分发源码！）
skill-bunker pack export work-essentials -o my-work-pack.json --title "我的职场效率 10 件套"
skill-bunker pack import my-work-pack.json
```

---

## 七、常见问题（FAQ）

1. **为什么工具仓库和个人技能文件夹要分开？**
   网上收集的外部 Skill 协议各异（MIT / Apache / 未知版权）。把工具代码和你的个人 Skill 数据物理隔离后：你既可以安心把 `skill-bunker` 开源分享，又可以把 `D:\my-skill-vault` 推到私有 Git 仓库做跨设备备份，两边互不干扰。
2. **Windows 上用 `--mode link` 需要管理员权限吗？**
   不需要！Windows 下默认采用 NTFS Directory Junction（`mklink /J`），普通用户直接可用，卸载时绝不会误删源目录文件；如果目标路径在不支持 Junction 的网络盘上，会自动降级为 `copy` 并提示。
3. **安全审计误报了某个合法的运维 Skill 怎么办？**
   你有 3 种优雅解法：（1）在 `custom/` 删掉不需要的脚本自动降级放行；（2）确认安全后运行 `skill-bunker risk-review <id> --approved --note "已人工核验"`；（3）在工作区 `config/audit_rules.json` 的 `disabled_rules` 里屏蔽特定规则。
4. **如何自定义增删分类？**
   直接编辑你工作区里的 `config/categories.json`，保持 `大类/子类`（如 `life/parenting` 或 3 级 `engineering/frontend-ui/nextjs`）即可；所有历史 Skill 磁盘路径扁平，改分类永不断链。
