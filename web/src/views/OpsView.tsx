import React, { useEffect, useState } from "react";
import { RotateCcw, ShieldCheck, Stethoscope, Trash2 } from "lucide-react";
import { apiRequest } from "../api/client";
import { Badge } from "../components/Badge";
import { ROLE_LABELS } from "../types";

interface Props {
  isAdmin: boolean;
  onChanged: () => void;
  onNotify: (msg: string, tone?: "ok" | "error") => void;
}

export const OpsView: React.FC<Props> = ({ isAdmin, onChanged, onNotify }) => {
  const [insights, setInsights] = useState<any>(null);
  const [policy, setPolicy] = useState<any>(null);
  const [ciRes, setCiRes] = useState<any>(null);
  const [auditEvents, setAuditEvents] = useState<any[]>([]);
  const [doctor, setDoctor] = useState<any>(null);
  const [trash, setTrash] = useState<any[]>([]);
  const [llm, setLlm] = useState<any>(null);
  const [llmPreset, setLlmPreset] = useState("deepseek");
  const [llmKey, setLlmKey] = useState("");
  const [llmModel, setLlmModel] = useState("");

  const loadAll = async () => {
    const [ins, pol, alog, doc, tr, l] = await Promise.all([
      apiRequest("/api/v1/governance/insights"),
      apiRequest("/api/v1/policy"),
      apiRequest("/api/v1/audit-log?limit=40"),
      apiRequest("/api/v1/doctor"),
      apiRequest("/api/v1/trash"),
      apiRequest("/api/v1/llm"),
    ]);
    setInsights(ins);
    setPolicy(pol);
    setAuditEvents(alog.events || []);
    setDoctor(doc);
    setTrash(tr.entries || []);
    setLlm(l);
  };

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  const savePolicy = async () => {
    try {
      const updated = await apiRequest("/api/v1/policy", { method: "PUT", body: JSON.stringify(policy) });
      setPolicy(updated);
      onNotify("已保存企业合规策略 policy.json");
      await loadAll();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const runCi = async (strict: boolean) => {
    try {
      const res = await apiRequest(`/api/v1/ci-check?strict=${strict}`, { method: "POST" });
      setCiRes(res);
      onNotify(res.passed ? "CI 门禁检查通过" : `CI 门禁未通过（${res.failure_count} 项阻断）`, res.passed ? "ok" : "error");
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const fixDoctor = async () => {
    try {
      const res = await apiRequest("/api/v1/doctor/fix", { method: "POST" });
      setDoctor(res);
      onNotify(`自动修复完成（处理 ${res.fixed_count} 项）`);
      onChanged();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const saveLlm = async () => {
    try {
      await apiRequest("/api/v1/llm", {
        method: "PUT",
        body: JSON.stringify({
          preset: llmPreset,
          api_key: llmKey || undefined,
          model: llmModel || undefined,
        }),
      });
      setLlmKey("");
      onNotify("已保存独立 LLM 配置");
      await loadAll();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  return (
    <div className="space-y-4">
      {/* Governance Insights */}
      {insights && (
        <div className="panel space-y-4 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold">企业治理总览与 CI 门禁</h3>
              <p className="text-xs" style={{ color: "var(--ink-muted)" }}>
                策略模式：{insights.policy_mode} · 合规率：{Math.round((insights.compliance_rate || 0) * 100)}%
              </p>
            </div>
            <div className="flex gap-2">
              <button onClick={() => runCi(false)} className="btn-ghost inline-flex items-center gap-1 px-3 py-1.5 text-xs">
                <ShieldCheck className="h-3.5 w-3.5" /> 运行 CI 门禁
              </button>
              <button onClick={() => runCi(true)} className="btn-primary px-3 py-1.5 text-xs">严格模式校验</button>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
            {Object.entries(ROLE_LABELS).map(([k, label]) => (
              <div key={k} className="panel-muted p-3 text-xs">
                <div style={{ color: "var(--ink-muted)" }}>{label}</div>
                <div className="mt-1 text-xl font-bold">{insights.role_coverage?.[k] || 0}</div>
              </div>
            ))}
          </div>

          {ciRes && (
            <div className="panel-muted space-y-1.5 p-3 text-xs">
              <Badge tone={ciRes.passed ? "ok" : "danger"}>{ciRes.passed ? "PASSED" : "BLOCKED"}</Badge>
              <span className="ml-2">已检 {ciRes.checked_skills} 个 · 阻断 {ciRes.failure_count} · 告警 {ciRes.warning_count}</span>
              {(ciRes.failures || []).map((f: any, i: number) => (
                <div key={i} style={{ color: "var(--danger)" }}>• [{f.code}] {f.skill_id}: {f.message}</div>
              ))}
              {(ciRes.warnings || []).map((w: any, i: number) => (
                <div key={i} style={{ color: "var(--warn)" }}>• [{w.code}] {w.skill_id}: {w.message}</div>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Policy */}
        {policy && (
          <div className="panel space-y-3 p-4">
            <h3 className="text-sm font-semibold">合规策略（config/policy.json）</h3>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div>
                <label className="mb-1 block font-medium">治理模式</label>
                <select value={policy.mode} onChange={(e) => setPolicy({ ...policy, mode: e.target.value })} className="field w-full px-2.5 py-1.5" disabled={!isAdmin}>
                  <option value="personal">personal（个人宽松）</option>
                  <option value="enterprise">enterprise（企业强制）</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block font-medium">组织名称</label>
                <input value={policy.org_name || ""} onChange={(e) => setPolicy({ ...policy, org_name: e.target.value })} className="field w-full px-2.5 py-1.5" disabled={!isAdmin} />
              </div>
              <div>
                <label className="mb-1 block font-medium">Token 预算上限</label>
                <input type="number" value={policy.max_profile_metadata_tokens || 2500} onChange={(e) => setPolicy({ ...policy, max_profile_metadata_tokens: Number(e.target.value) })} className="field w-full px-2.5 py-1.5" disabled={!isAdmin} />
              </div>
              <div>
                <label className="mb-1 block font-medium">高冲突 Jaccard 阈值</label>
                <input type="number" step="0.05" value={policy.max_collision_jaccard || 0.45} onChange={(e) => setPolicy({ ...policy, max_collision_jaccard: Number(e.target.value) })} className="field w-full px-2.5 py-1.5" disabled={!isAdmin} />
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs">
              <input type="checkbox" checked={Boolean(policy.require_approved_for_deploy)} onChange={(e) => setPolicy({ ...policy, require_approved_for_deploy: e.target.checked })} disabled={!isAdmin} />
              部署前强制要求企业批准（approval_status == approved）
            </label>
            <label className="flex items-center gap-2 text-xs">
              <input type="checkbox" checked={Boolean(policy.block_high_risk_override)} onChange={(e) => setPolicy({ ...policy, block_high_risk_override: e.target.checked })} disabled={!isAdmin} />
              禁止使用 --allow-high-risk 绕过高危门禁
            </label>
            {isAdmin && (
              <div className="flex justify-end">
                <button onClick={savePolicy} className="btn-primary px-3 py-1.5 text-xs">保存策略</button>
              </div>
            )}
          </div>
        )}

        {/* Doctor & LLM */}
        <div className="space-y-4">
          <div className="panel space-y-2.5 p-4">
            <div className="flex items-center justify-between">
              <h3 className="inline-flex items-center gap-1.5 text-sm font-semibold">
                <Stethoscope className="h-4 w-4" style={{ color: "var(--primary)" }} />
                工作区健康检查（doctor）
              </h3>
              {doctor && <Badge tone={doctor.healthy ? "ok" : "warn"}>{doctor.healthy ? "健康" : `${doctor.issue_count} 项待修`}</Badge>}
            </div>
            {(doctor?.issues || []).slice(0, 5).map((iss: any, i: number) => (
              <div key={i} className="text-xs" style={{ color: "var(--warn)" }}>• {iss.message}</div>
            ))}
            {isAdmin && (
              <button onClick={fixDoctor} className="btn-ghost px-3 py-1 text-xs">一键自动体检修复</button>
            )}
          </div>

          <div className="panel space-y-2.5 p-4">
            <h3 className="text-sm font-semibold">独立 LLM 接口配置（可选 · 模式二）</h3>
            <div className="text-xs" style={{ color: "var(--ink-muted)" }}>
              当前：{llm?.configured ? `${llm.model} @ ${llm.base_url} (${llm.api_key_masked})` : "未配置（仍可零 Key 使用宿主 Agent 模式）"}
            </div>
            {isAdmin && (
              <div className="flex flex-wrap gap-2">
                <select value={llmPreset} onChange={(e) => setLlmPreset(e.target.value)} className="field px-2 py-1 text-xs">
                  <option value="deepseek">DeepSeek</option>
                  <option value="qwen">通义千问</option>
                  <option value="openai">OpenAI</option>
                  <option value="gemini">Gemini</option>
                  <option value="ollama">本地 Ollama</option>
                </select>
                <input type="password" value={llmKey} onChange={(e) => setLlmKey(e.target.value)} placeholder="API Key（Ollama 留空）" className="field flex-1 px-2.5 py-1 text-xs" />
                <input value={llmModel} onChange={(e) => setLlmModel(e.target.value)} placeholder="模型名（可选）" className="field w-32 px-2.5 py-1 text-xs" />
                <button onClick={saveLlm} className="btn-primary px-3 py-1 text-xs">保存</button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Trash & Audit Log */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="panel space-y-2.5 p-4">
          <div className="flex items-center justify-between">
            <h3 className="inline-flex items-center gap-1.5 text-sm font-semibold">
              <Trash2 className="h-4 w-4" /> 回收站（vault/.trash/ · {trash.length}）
            </h3>
          </div>
          {trash.length === 0 ? (
            <div className="text-xs" style={{ color: "var(--ink-muted)" }}>回收站为空。</div>
          ) : (
            <div className="space-y-1.5">
              {trash.map((entry) => (
                <div key={entry.trash_id} className="panel-muted flex items-center justify-between gap-2 px-3 py-2 text-xs">
                  <div className="min-w-0">
                    <div className="truncate font-semibold">{entry.skill_id} ({entry.action})</div>
                    <div style={{ color: "var(--ink-muted)" }}>{entry.created_at}</div>
                  </div>
                  {isAdmin && (
                    <button
                      onClick={async () => {
                        await apiRequest(`/api/v1/trash/${entry.trash_id}/restore`, { method: "POST" });
                        onNotify(`已恢复 ${entry.skill_id}`);
                        await loadAll();
                        onChanged();
                      }}
                      className="btn-ghost inline-flex items-center gap-1 px-2 py-1 text-xs"
                    >
                      <RotateCcw className="h-3 w-3" /> 恢复
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="panel space-y-2.5 p-4">
          <h3 className="text-sm font-semibold">操作审计日志（audit_log.jsonl）</h3>
          <div className="max-h-64 space-y-1.5 overflow-y-auto text-xs">
            {auditEvents.length === 0 ? (
              <div style={{ color: "var(--ink-muted)" }}>暂无审计记录。</div>
            ) : (
              auditEvents.map((ev, i) => (
                <div key={i} className="panel-muted flex flex-wrap items-center justify-between gap-2 px-3 py-1.5">
                  <span className="font-mono font-medium">{ev.action}</span>
                  <span className="truncate" style={{ color: "var(--ink-secondary)" }}>{ev.target}</span>
                  <span style={{ color: "var(--ink-muted)" }}>{ev.actor} · {(ev.timestamp || "").slice(11, 19)}</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
