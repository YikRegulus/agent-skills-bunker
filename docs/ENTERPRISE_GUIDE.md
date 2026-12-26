# 企业单机治理实践指南

`agent-skills-bunker` 聚焦 **单机可落地的 3 项企业治理硬核能力**，同时保留 5 套岗位 Profile 蓝图，作为企业内部 AI 提效规范的最小验证样板。

---

## 一、5 套企业岗位蓝图（`profile init-enterprise`）

```bash
skill-bunker profile init-enterprise
```

| Profile 名称 | 目标岗位 | 覆盖分类 |
| :--- | :--- | :--- |
| `role-ai-dev` | AI 编程与全栈研发 | `engineering/frontend-ui`, `backend-api`, `code-quality`, `data-ai-dev`, `agent/skill-prompt` |
| `role-ai-pm` | AI 产品经理与方案落地 | `work/research-info`, `writing-docs`, `productivity-workflow`, `agent/skill-prompt` |
| `role-qa-devops` | 测试与运维提效 | `engineering/testing-qa`, `devops-cloud`, `code-quality` |
| `role-data-ops` | 数据分析与业务运营 | `work/data-spreadsheets`, `research-info`, `communication-ops` |
| `role-design-docs` | 设计与文档协同 | `work/design-media`, `writing-docs`, `engineering/frontend-ui` |

---

## 二、合规策略（`policy.json`）+ 哈希绑定审批 + 审计日志

在 `config/policy.json` 或 Web 工作台「治理与设置」页配置：

- `mode`: 设为 `"enterprise"` 启用强策略执行；
- `allowed_source_domains` / `blocked_source_domains`: 限制来源域名；
- `blocked_licenses`: 禁用不符合公司要求的开源协议；
- `require_approved_for_deploy`: 开启后，未经批准（`approval_status == "approved"`）或哈希漂移的 Skill 将阻断部署；
- `block_high_risk_override`: 禁止 `--allow-high-risk` 绕过高危门禁；
- **哈希绑定审批**：`risk-review` 与 `approve` 均记录当前目录 SHA-256；一旦 `custom/` 或 `upstream/` 文件被改动，自动标为 `approval_stale=true` 并重新阻断门禁；
- **追加式审计日志**：关键操作自动记录在 `.skill-bunker/audit_log.jsonl`，可通过 `skill-bunker audit-log` 或 Web 工作台查询。

---

## 三、CI/CD 合规门禁（`ci-check`）

```yaml
- name: Skill Vault Compliance Gate
  run: python skill_bunker.py ci-check --workspace ./vault --strict --json
```

检查范围：Frontmatter 规范、中/英文提示词注入 + 硬编码密钥 + `.env` 外发 + 零宽 Unicode 隐藏字符扫描、`policy.json` 合规校验、哈希有效审批、常驻 Token 预算上限、双语触发冲突雷达与磁盘一致性。

---

## 四、内网断网离线分发包（`.bunker-bundle.zip`）

- 导出：`skill-bunker bundle export --profile role-ai-dev -o dist/ai-dev.zip`
- 导入：`skill-bunker bundle import dist/ai-dev.zip --apply-policy`

导入时强制校验 manifest 结构、防 Zip Slip 路径穿越、SHA-256 文件完整性以及防策略降级（默认拒绝新包削弱本地更严的 `policy.json`），且**绝不包含 `config/llm.local.json`、`config/tokens.local.json` 等敏感文件与 `.trash/`**。
