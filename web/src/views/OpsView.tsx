import React, { useEffect, useState } from "react";
import { RefreshCw, RotateCcw, ShieldCheck, Stethoscope, Trash2 } from "lucide-react";
import { apiRequest, runWithNotify } from "../api/client";
import { Badge } from "../components/Badge";
import type { JobRecord } from "../types";

interface Props {
  onChanged: () => void;
  onTrackJob: (job: JobRecord) => void;
  onNotify: (msg: string, tone?: "ok" | "error") => void;
}

export const OpsView: React.FC<Props> = ({ onChanged, onTrackJob, onNotify }) => {
  const [policy, setPolicy] = useState<any>(null);
  const [ciRes, setCiRes] = useState<any>(null);
  const [auditEvents, setAuditEvents] = useState<any[]>([]);
  const [doctor, setDoctor] = useState<any>(null);
  const [trash, setTrash] = useState<any[]>([]);
  const [trashBytes, setTrashBytes] = useState(0);
  const [busy, setBusy] = useState(false);

  const loadAll = async () => {
    const [pol, alog, doc, tr] = await Promise.all([
      apiRequest("/api/v1/policy"),
      apiRequest("/api/v1/audit-log?limit=40"),
      apiRequest("/api/v1/doctor"),
      apiRequest("/api/v1/trash"),
    ]);
    setPolicy(pol);
    setAuditEvents(alog.events || []);
    setDoctor(doc);
    setTrash(tr.entries || []);
    setTrashBytes(Number(tr.total_bytes || 0));
  };

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  const savePolicy = async () => {
    if (!policy) return;
    setBusy(true);
    try {
      const payload = {
        mode: policy.mode,
        org_name: policy.org_name || "",
        allowed_source_domains: policy.allowed_source_domains || [],
        blocked_source_domains: policy.blocked_source_domains || [],
        blocked_licenses: policy.blocked_licenses || [],
        block_unknown_licenses: Boolean(policy.block_unknown_licenses),
        require_review_for_medium: Boolean(policy.require_review_for_medium),
        block_high_risk_override: Boolean(policy.block_high_risk_override),
        require_approved_for_deploy: Boolean(policy.require_approved_for_deploy),
        max_profile_metadata_tokens: Number(policy.max_profile_metadata_tokens || 2500),
        max_collision_jaccard: Number(policy.max_collision_jaccard || 0.45),
      };
      await runWithNotify(
        async () => {
          const updated = await apiRequest("/api/v1/policy", { method: "PUT", body: JSON.stringify(payload) });
          setPolicy(updated);
          await loadAll();
        },
        onNotify,
        "已保存企业合规策略 policy.json"
      );
    } finally {
      setBusy(false);
    }
  };

  const runCi = async (strict: boolean) => {
    setBusy(true);
    try {
      const res = await runWithNotify(() => apiRequest(`/api/v1/ci-check?strict=${strict}`, { method: "POST" }), onNotify);
      if (!res) return;
      setCiRes(res);
      onNotify(res.passed ? "CI 门禁检查通过" : `CI 门禁未通过（${res.failure_count} 项阻断）`, res.passed ? "ok" : "error");
    } finally {
      setBusy(false);
    }
  };

  const fixDoctor = async () => {
    setBusy(true);
    try {
      await runWithNotify(
        async () => {
          const res = await apiRequest("/api/v1/doctor/fix", { method: "POST" });
          setDoctor(res);
          onChanged();
          return res.fixed_count;
        },
        onNotify,
        (cnt) => `自动修复完成（处理 ${cnt} 项）`
      );
    } finally {
      setBusy(false);
    }
  };

  const handleEmptyTrash = () => {
    const typed = window.prompt("永久清空回收站不可恢复！请输入精确口令 EMPTY-TRASH 确认：");
    if (!typed) return;
    return runWithNotify(
      async () => {
        const res = await apiRequest("/api/v1/trash/empty", {
          method: "POST",
          body: JSON.stringify({ confirm_token: typed.trim() }),
        });
        await loadAll();
        return res.removed_count;
      },
      onNotify,
      (cnt) => `已永久清空 ${cnt} 项回收站条目`
    );
  };

  const checkAllUpdates = () =>
    runWithNotify(
      async () => {
        const job = await apiRequest<JobRecord>("/api/v1/skills/check-updates", { method: "POST" });
        onTrackJob(job);
      },
      onNotify,
      "已提交全库上游更新检查任务"
    );

  const parseCsv = (val: string) => val.split(",").map((x) => x.trim()).filter(Boolean);

  return (
    <div className="space-y-4">
      <div className="panel space-y-4 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold">企业治理 CI 门禁</h3>
            <p className="text-xs" style={{ color: "var(--ink-muted)" }}>
              策略模式：{policy?.mode || "personal"} · 一键执行合规策略、哈希审批、Token 预算、冲突与一致性检查
            </p>
          </div>
          <div className="flex gap-2">
            <button onClick={() => runCi(false)} disabled={busy} className="btn-ghost inline-flex items-center gap-1 px-3 py-1.5 text-xs">
              <ShieldCheck className="h-3.5 w-3.5" /> 运行 CI 门禁
            </button>
            <button onClick={() => runCi(true)} disabled={busy} className="btn-primary px-3 py-1.5 text-xs">严格模式校验</button>
          </div>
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

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {policy && (
          <div className="panel space-y-3 p-4">
            <h3 className="text-sm font-semibold">合规策略（config/policy.json）</h3>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div>
                <label className="mb-1 block font-medium">治理模式</label>
                <select value={policy.mode} onChange={(e) => setPolicy({ ...policy, mode: e.target.value })} className="field w-full px-2.5 py-1.5">
                  <option value="personal">personal（个人宽松）</option>
                  <option value="enterprise">enterprise（企业强制）</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block font-medium">组织名称</label>
                <input value={policy.org_name || ""} onChange={(e) => setPolicy({ ...policy, org_name: e.target.value })} className="field w-full px-2.5 py-1.5" />
              </div>
              <div>
                <label className="mb-1 block font-medium">Token 预算上限</label>
                <input type="number" value={policy.max_profile_metadata_tokens || 2500} onChange={(e) => setPolicy({ ...policy, max_profile_metadata_tokens: Number(e.target.value) })} className="field w-full px-2.5 py-1.5" />
              </div>
              <div>
                <label className="mb-1 block font-medium">高冲突 Jaccard 阈值</label>
                <input type="number" step="0.05" value={policy.max_collision_jaccard || 0.45} onChange={(e) => setPolicy({ ...policy, max_collision_jaccard: Number(e.target.value) })} className="field w-full px-2.5 py-1.5" />
              </div>
              <div className="col-span-2">
                <label className="mb-1 block font-medium">来源域名白名单（逗号分隔）</label>
                <input
                  value={(policy.allowed_source_domains || []).join(", ")}
                  onChange={(e) => setPolicy({ ...policy, allowed_source_domains: parseCsv(e.target.value) })}
                  placeholder="如：github.com, gitlab.company.local"
                  className="field w-full px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="mb-1 block font-medium">来源域名黑名单</label>
                <input
                  value={(policy.blocked_source_domains || []).join(", ")}
                  onChange={(e) => setPolicy({ ...policy, blocked_source_domains: parseCsv(e.target.value) })}
                  placeholder="如：evil.example"
                  className="field w-full px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="mb-1 block font-medium">禁用开源协议</label>
                <input
                  value={(policy.blocked_licenses || []).join(", ")}
                  onChange={(e) => setPolicy({ ...policy, blocked_licenses: parseCsv(e.target.value) })}
                  placeholder="如：AGPL, GPL"
                  className="field w-full px-2.5 py-1.5"
                />
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs">
              <input type="checkbox" checked={Boolean(policy.require_approved_for_deploy)} onChange={(e) => setPolicy({ ...policy, require_approved_for_deploy: e.target.checked })} />
              部署前强制要求企业批准（approval_status == approved）
            </label>
            <label className="flex items-center gap-2 text-xs">
              <input type="checkbox" checked={Boolean(policy.require_review_for_medium)} onChange={(e) => setPolicy({ ...policy, require_review_for_medium: e.target.checked })} />
              中危 Skill 必须经人工安全审批
            </label>
            <label className="flex items-center gap-2 text-xs">
              <input type="checkbox" checked={Boolean(policy.block_high_risk_override)} onChange={(e) => setPolicy({ ...policy, block_high_risk_override: e.target.checked })} />
              禁止使用 --allow-high-risk 绕过高危门禁
            </label>
            <div className="flex justify-end">
              <button onClick={savePolicy} disabled={busy} className="btn-primary px-3 py-1.5 text-xs">
                {busy ? "保存中..." : "保存策略"}
              </button>
            </div>
          </div>
        )}

        <div className="panel space-y-3 p-4">
          <div className="flex items-center justify-between">
            <h3 className="inline-flex items-center gap-1.5 text-sm font-semibold">
              <Stethoscope className="h-4 w-4" style={{ color: "var(--primary)" }} />
              工作区健康检查与巡检
            </h3>
            {doctor && <Badge tone={doctor.healthy ? "ok" : "warn"}>{doctor.healthy ? "健康" : `${doctor.issue_count} 项待修`}</Badge>}
          </div>
          <div className="max-h-48 space-y-1 overflow-y-auto">
            {(doctor?.issues || []).map((iss: any, i: number) => (
              <div key={i} className="text-xs" style={{ color: "var(--warn)" }}>• {iss.message}</div>
            ))}
          </div>
          <div className="flex flex-wrap gap-2 pt-1">
            <button onClick={fixDoctor} disabled={busy} className="btn-ghost px-3 py-1.5 text-xs">一键自动体检修复</button>
            <button onClick={checkAllUpdates} className="btn-ghost inline-flex items-center gap-1 px-3 py-1.5 text-xs">
              <RefreshCw className="h-3.5 w-3.5" /> 检查全库上游更新
            </button>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="panel space-y-2.5 p-4">
          <div className="flex items-center justify-between">
            <h3 className="inline-flex items-center gap-1.5 text-sm font-semibold">
              <Trash2 className="h-4 w-4" /> 回收站（{trash.length} · {(trashBytes / 1024).toFixed(1)} KB）
            </h3>
            {trash.length > 0 && (
              <button onClick={handleEmptyTrash} className="btn-danger px-2.5 py-1 text-xs">
                清空回收站
              </button>
            )}
          </div>
          {trash.length === 0 ? (
            <div className="text-xs" style={{ color: "var(--ink-muted)" }}>回收站为空。</div>
          ) : (
            <div className="max-h-64 space-y-1.5 overflow-y-auto">
              {trash.map((entry) => (
                <div key={entry.trash_id} className="panel-muted flex items-center justify-between gap-2 px-3 py-2 text-xs">
                  <div className="min-w-0">
                    <div className="truncate font-semibold">{entry.skill_id} ({entry.action})</div>
                    <div style={{ color: "var(--ink-muted)" }}>{entry.created_at}</div>
                  </div>
                  <button
                    onClick={() =>
                      runWithNotify(
                        async () => {
                          await apiRequest(`/api/v1/trash/${entry.trash_id}/restore`, { method: "POST" });
                          await loadAll();
                          onChanged();
                        },
                        onNotify,
                        `已恢复 ${entry.skill_id}`
                      )
                    }
                    className="btn-ghost inline-flex items-center gap-1 px-2 py-1 text-xs"
                  >
                    <RotateCcw className="h-3 w-3" /> 恢复
                  </button>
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
                  <span style={{ color: "var(--ink-muted)" }}>{ev.actor} · {(ev.timestamp || "").slice(0, 19).replace("T", " ")}</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
