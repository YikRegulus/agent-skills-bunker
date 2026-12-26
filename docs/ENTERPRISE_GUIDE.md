# 企业内部落地指南（Enterprise Adoption Guide）

`agent-skills-bunker`（**Agent Skills 调度台**）同时面向 **个人效率玩家** 与 **企业内部全岗位提效平台**，可将企业研发、产品、测试、运维、数据分析与设计团队的 AI Agent Skills 纳入统一的安全治理、审批、分发与度量闭环。

---

## 一、企业级架构：个人本机模式 vs 团队共享门户模式

| 维度 | 个人本机模式（`--mode local`，默认） | 企业团队门户模式（`--mode team`） |
| :--- | :--- | :--- |
| **适用对象** | 员工个人电脑 / 项目本地调优 | 企业内网 / 研发效能中心统一平台 |
| **监听与鉴权** | 严格绑定 `127.0.0.1` + 随机一次性 Session Token + `HttpOnly` Cookie + CSRF Origin 校验 | `0.0.0.0:8765` + `SKILL_BUNKER_ADMIN_TOKEN` 分权（`member` 只读浏览/推荐/提报 Wishlist，`admin` 执行审批/策略/导入/删除） |
| **操作审计** | 本机写入 `.skill-bunker/audit_log.jsonl` | 通过 `X-Bunker-Actor` 记录员工署名，全程可追溯 |
| **数据存放** | 本地 `./vault/`（与引擎代码隔离） | Docker 持久化卷 `/data/vault` 或企业私有 Git Vault 仓库 |

### 一键启动企业团队门户（Docker Compose）

```bash
export SKILL_BUNKER_ADMIN_TOKEN="请替换为强随机口令"
docker compose up -d --build
# 访问 http://<内网服务器IP>:8765/
```

---

## 二、全岗位蓝图一键启用（`profile init-enterprise`）

针对企业内部不同岗位，内置 5 套开箱即用的 Profile 蓝图（可在 Web 工作台「Profile 与分发」页一键启用，或执行 CLI）：

```bash
python skill_bunker.py profile init-enterprise
```

| Profile 名称 | 目标岗位 | 覆盖分类 |
| :--- | :--- | :--- |
| `role-ai-dev` | AI 编程与全栈研发 | `engineering/frontend-ui`, `backend-api`, `code-quality`, `data-ai-dev`, `agent/skill-prompt` |
| `role-ai-pm` | AI 产品经理与方案落地 | `work/research-info`, `writing-docs`, `productivity-workflow`, `agent/skill-prompt` |
| `role-qa-devops` | 测试与运维提效 | `engineering/testing-qa`, `devops-cloud`, `code-quality` |
| `role-data-ops` | 数据分析与业务运营 | `work/data-spreadsheets`, `research-info`, `communication-ops` |
| `role-design-docs` | 设计与文档协同 | `work/design-media`, `writing-docs`, `engineering/frontend-ui` |

---

## 三、合规策略、哈希绑定审批与供应链防漂移

在 `config/policy.json`（或 Web 工作台「治理与设置」页）配置企业级强制门禁：

- `mode`: 设为 `"enterprise"` 启用强策略执行；
- `allowed_source_domains` / `blocked_source_domains`: 限制允许引入的 Git/URL 来源域名；
- `blocked_licenses`: 禁用不符合公司法务要求的开源协议；
- `require_approved_for_deploy`: 开启后，**未经企业批准（`approval_status == "approved"`）或哈希已漂移的 Skill 将被阻断部署**；
- `block_high_risk_override`: 禁止员工使用 `--allow-high-risk` 绕过高危安全门禁；
- **哈希绑定审批**：`risk-review` 与 `approve` 均会记录当前目录 SHA-256 哈希；一旦 `custom/` 或 `upstream/` 文件被改动，原审批会自动标记为 `approval_stale=true` 并重新阻断门禁，防止“先过审、后夹带私货”。

---

## 四、GitOps CI/CD 门禁（`ci-check`）

将企业中央 Skill Vault 托管在公司内部 Git 仓库时，可在 PR 流水线直接接入零依赖 `ci-check`：

```yaml
# .github/workflows/skill-vault-gate.yml (或 GitLab CI 等价命令)
- name: Skill Vault Compliance Gate
  run: python skill_bunker.py ci-check --workspace ./vault --strict --json
```

检查项覆盖：Frontmatter 规范、中/英文提示词注入 + 硬编码密钥 + `.env` 外发 + 零宽 Unicode 隐藏字符扫描、`policy.json` 合规校验、哈希有效审批、常驻 Token 预算上限、双语触发冲突雷达与磁盘一致性。

---

## 五、Team Registry 订阅、Lockfile 与内网断网离线分发

1. **中央源订阅（适用于可访问共享盘 / 内网 Git 的研发团队）**：
   ```bash
   python skill_bunker.py registry add acme-central /mnt/team-vault --kind local_vault
   python skill_bunker.py registry sync acme-central --auto-adopt
   ```
2. **确定性锁文件（`bunker.lock.json`）**：
   ```bash
   python skill_bunker.py lock generate --profile role-ai-dev
   python skill_bunker.py lock verify
   ```
3. **完全断网内网离线包（`.bunker-bundle.zip`）**：
   - 在外网审批机导出：`python skill_bunker.py bundle export --profile role-ai-dev -o dist/ai-dev.zip`
   - 在内网机校验并导入：`python skill_bunker.py bundle import dist/ai-dev.zip --apply-policy`
   - 导入过程会强制校验 manifest 格式、防 Zip Slip 路径穿越以及每个 Skill 的 SHA-256 完整性，**且绝不含 `llm.local.json` 密钥与 `.trash/`**。
