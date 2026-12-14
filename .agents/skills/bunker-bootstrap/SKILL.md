---
name: bunker-bootstrap
description: >-
  Use this skill on first-time setup, when the user asks to initialize/setup skill-bunker, OR
  automatically whenever the workspace is not yet initialized (even if the user directly asks
  to organize, import, audit, or recommend skills right after unzipping the project).
---

# Bunker Bootstrap（零门槛开箱初始化与环境自愈）

> **命令前缀约定**：若本机已安装 `skill-bunker` 则直接用 `skill-bunker`，否则直接使用根目录零安装启动器 `python skill_bunker.py`（macOS/Linux 用 `python3 skill_bunker.py`），**全程不需要安装 Git 或运行 `pip install`**。

## 步骤 1：静默检查 Python 3.11+（缺失则主动帮用户装好）
1. 执行 `python --version`（或 `python3 --version`）。
   - **Windows 特别防坑**：未装 Python 的 Windows 电脑常带微软商店假占位符 `WindowsApps\python.exe`（返回退出码 9009 或空输出或弹窗进商店）。必须确认输出明确包含 `Python 3.1[1-9]` 才算就绪！
2. 若未安装、是假占位符或版本 < 3.11：用通俗人话说明需要 Python 3.12 驱动安全体检与看板，征求用户同意后直接调用系统包管理器安装：
   - Windows：`winget install -e --id Python.Python.3.12`
   - macOS：`brew install python@3.12`
   - Linux：`sudo apt-get update && sudo apt-get install -y python3`

## 步骤 2：判断是否需要隐式初始化
1. 检查当前目录下是否存在 `vault/.skill-bunker-root`，或执行 `python skill_bunker.py workspace show --json` 查看是否已有激活工作区。
2. **情况 A（用户没提初始化，直接说了具体任务如“帮我整理 skill / 看看这个链接”）**：
   - 立刻自动执行 `python skill_bunker.py init ./vault --set-default --json`；
   - 一句话告知“已为你自动在 `./vault/` 创建好个人技能库”，**紧接着在当前回合直接完成用户的实际请求**，不要中断！
3. **情况 B（用户明确说“帮我初始化 / 设置项目”）**：
   - 确认技能库存放路径（默认推荐当前目录下的 `./vault/`，与源码隔离，将来下新版 ZIP 只需把 `vault/` 整夹拷走即可无损升级；也支持用户指定任意其他文件夹）；
   - 执行 `python skill_bunker.py init <path> --set-default --json`（如电脑装了 Git 且用户想私有仓库备份，可加 `--git`）；
   - 展示自动探测到的本机 AI 工具目录（含汇总目标 `global-all` 及 Antigravity / Claude Code / Cursor / Codex / `.agents`），询问是否要：
     1) 一键逆向收编电脑里已散落的历史 Skill（`ingest --from <target>`）；
     2) 或先生成 3 个示范 Skill 体验离线看板（双击打开 `vault/index/dashboard.html`）。
