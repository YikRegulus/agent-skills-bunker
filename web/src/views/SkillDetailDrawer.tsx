import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  GitFork,
  Languages,
  Lock,
  Play,
  Save,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { apiRequest } from "../api/client";
import { Badge } from "../components/Badge";
import { ConfirmDeleteModal } from "../components/ConfirmDeleteModal";
import { DiffViewer } from "../components/DiffViewer";
import {
  APPROVAL_LABELS,
  ROLE_LABELS,
  STATUS_LABELS,
  type CategoriesConfig,
  type SkillMeta,
} from "../types";

interface Props {
  skillId: string;
  categories: CategoriesConfig | null;
  isAdmin: boolean;
  onClose: () => void;
  onChanged: () => void;
  onNotify: (msg: string, tone?: "ok" | "error") => void;
}

export const SkillDetailDrawer: React.FC<Props> = ({
  skillId,
  categories,
  isAdmin,
  onClose,
  onChanged,
  onNotify,
}) => {
  const [tab, setTab] = useState<"overview" | "security" | "editor" | "reports">("overview");
  const [detail, setDetail] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  // Overview / governance form
  const [summary, setSummary] = useState("");
  const [category, setCategory] = useState("other/uncategorized");
  const [status, setStatus] = useState("inbox");
  const [evalLevel, setEvalLevel] = useState("L0");
  const [pinned, setPinned] = useState(false);
  const [overallRating, setOverallRating] = useState("");
  const [owner, setOwner] = useState("");
  const [department, setDepartment] = useState("");
  const [roles, setRoles] = useState<string[]>([]);
  const [approvalStatus, setApprovalStatus] = useState("draft");
  const [reviewNote, setReviewNote] = useState("");

  // Security review
  const [secNote, setSecNote] = useState("");

  // Editor & Diff
  const [variantView, setVariantView] = useState<"custom" | "upstream" | "base">("custom");
  const [files, setFiles] = useState<{ path: string; is_text: boolean; size_bytes: number }[]>([]);
  const [activeFile, setActiveFile] = useState("SKILL.md");
  const [fileContent, setFileContent] = useState("");
  const [diffMode, setDiffMode] = useState<"upstream-custom" | "base-upstream" | "3way">("upstream-custom");
  const [diffData, setDiffData] = useState<any>(null);
  const [wrapKw, setWrapKw] = useState("");
  const [wrapPreview, setWrapPreview] = useState("");

  // Reports & Trigger Eval
  const [reportName, setReportName] = useState<"analysis.md" | "trials.md" | "eval_cases.json">("analysis.md");
  const [reportContent, setReportContent] = useState("");
  const [evalResult, setEvalResult] = useState<any>(null);

  // Delete modal
  const [delPreview, setDelPreview] = useState<any>(null);
  const [delOpen, setDelOpen] = useState(false);

  const loadDetail = async () => {
    setLoading(true);
    try {
      const data = await apiRequest(`/api/v1/skills/${skillId}`);
      setDetail(data);
      const m: SkillMeta = data.meta;
      setSummary(m.summary || "");
      setCategory(m.category || "other/uncategorized");
      setStatus(m.status || "inbox");
      setEvalLevel(m.eval_level || "L0");
      setPinned(Boolean(m.pinned));
      setOverallRating(m.rating?.overall != null ? String(m.rating.overall) : "");
      setOwner(m.governance?.owner || "");
      setDepartment(m.governance?.department || "");
      setRoles(m.governance?.roles || []);
      setApprovalStatus(m.governance?.approval_status || "draft");
      setVariantView(m.has_custom ? "custom" : "upstream");
    } catch (e: any) {
      onNotify(e.message, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDetail();
  }, [skillId]);

  const loadFilesAndContent = async (v: "custom" | "upstream" | "base") => {
    try {
      const fl = await apiRequest(`/api/v1/skills/${skillId}/files?variant=${v}`);
      setFiles(fl.files || []);
      if (fl.exists && fl.files?.length > 0) {
        const pick = fl.files.find((f: any) => f.path === activeFile)?.path || fl.files[0].path;
        setActiveFile(pick);
        const fc = await apiRequest(`/api/v1/skills/${skillId}/file?variant=${v}&path=${encodeURIComponent(pick)}`);
        setFileContent(fc.content || "");
      } else {
        setFileContent("");
      }
    } catch {
      setFileContent("");
    }
  };

  const loadDiff = async (mode: "upstream-custom" | "base-upstream" | "3way") => {
    try {
      const d = await apiRequest(`/api/v1/skills/${skillId}/diff?mode=${mode}`);
      setDiffData(d);
    } catch {
      setDiffData(null);
    }
  };

  useEffect(() => {
    if (tab === "editor" && detail) {
      loadFilesAndContent(variantView);
      if (detail.meta.has_custom) loadDiff(diffMode);
    }
    if (tab === "reports") {
      apiRequest(`/api/v1/skills/${skillId}/reports/${reportName}`).then((r) => setReportContent(r.content || ""));
    }
  }, [tab, variantView, diffMode, reportName, detail?.meta?.has_custom]);

  const meta: SkillMeta | null = detail?.meta || null;

  const saveMetaAndGov = async () => {
    try {
      await apiRequest(`/api/v1/skills/${skillId}`, {
        method: "PATCH",
        body: JSON.stringify({
          summary,
          category,
          status,
          eval_level: evalLevel,
          pinned,
          rating: overallRating ? { overall: Number(overallRating) } : undefined,
        }),
      });
      await apiRequest(`/api/v1/skills/${skillId}/governance`, {
        method: "PATCH",
        body: JSON.stringify({
          owner,
          department,
          roles,
          approval_status: approvalStatus,
          review_note: reviewNote,
        }),
      });
      onNotify("已保存技能元数据与企业治理信息");
      await loadDetail();
      onChanged();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const handleToggleTrial = async () => {
    try {
      if (detail?.is_active) {
        await apiRequest(`/api/v1/skills/${skillId}/deactivate`, { method: "POST" });
        onNotify(`已卸载 ${skillId} 的沙箱试用挂载`);
      } else {
        await apiRequest(`/api/v1/skills/${skillId}/activate`, { method: "POST", body: JSON.stringify({}) });
        onNotify(`已挂载 ${skillId} 到试用区`);
      }
      await loadDetail();
      onChanged();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const handleRiskReview = async (approved: boolean) => {
    try {
      await apiRequest(`/api/v1/skills/${skillId}/risk-review`, {
        method: "POST",
        body: JSON.stringify({ approved, note: secNote }),
      });
      onNotify(approved ? "已完成安全审批并绑定当前文件哈希" : "已撤销安全审批");
      await loadDetail();
      onChanged();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const handleCustomize = async () => {
    try {
      await apiRequest(`/api/v1/skills/${skillId}/customize`, { method: "POST" });
      onNotify("已派生只读 base/ 与可编辑 custom/ 副本");
      await loadDetail();
      setVariantView("custom");
      onChanged();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const handleSaveCustomFile = async () => {
    try {
      const res = await apiRequest(`/api/v1/skills/${skillId}/custom-file`, {
        method: "PUT",
        body: JSON.stringify({ path: activeFile, content: fileContent }),
      });
      onNotify(`已保存 custom/${activeFile}（风险：${res.security?.risk_level || "low"}）`);
      await loadDiff(diffMode);
      await loadDetail();
      onChanged();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const handleBilingualWrap = async (apply: boolean) => {
    try {
      const res = await apiRequest(`/api/v1/skills/${skillId}/bilingual-wrapper`, {
        method: "POST",
        body: JSON.stringify({ zh_keywords: wrapKw || summary || undefined, apply }),
      });
      setWrapPreview(res.diff || "");
      if (apply) {
        onNotify("已套用轻量双语壳并刷新 custom/SKILL.md");
        await loadDetail();
        setVariantView("custom");
        await loadFilesAndContent("custom");
        await loadDiff("upstream-custom");
        onChanged();
      }
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const handleSaveReport = async () => {
    try {
      await apiRequest(`/api/v1/skills/${skillId}/reports/${reportName}`, {
        method: "PUT",
        body: JSON.stringify({ content: reportContent }),
      });
      onNotify(`已保存 ${reportName}`);
      onChanged();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const handleRunEval = async () => {
    try {
      const res = await apiRequest(`/api/v1/skills/${skillId}/eval-triggers`);
      setEvalResult(res.results?.[0] || null);
      onNotify("已完成离线双语触发仿真");
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const openDeletePreview = async () => {
    try {
      const prev = await apiRequest(`/api/v1/skills/${skillId}/delete`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      setDelPreview(prev);
      setDelOpen(true);
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const confirmDelete = async (exactName: string, forceUnlock: boolean) => {
    try {
      await apiRequest(`/api/v1/skills/${skillId}/delete`, {
        method: "POST",
        body: JSON.stringify({ confirm_name: exactName, force_unlock: forceUnlock }),
      });
      onNotify(`已将 ${skillId} 安全移入回收站 vault/.trash/`);
      setDelOpen(false);
      onChanged();
      onClose();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const toggleRole = (r: string) => {
    setRoles((prev) => (prev.includes(r) ? prev.filter((x) => x !== r) : [...prev, r]));
  };

  const activeSec = meta?.security?.[meta.active_variant] || meta?.security?.upstream;
  const combinedDiff =
    diffMode === "3way"
      ? [
          ...(diffData?.base_to_upstream?.files || []).map((f: any) => `# [base -> upstream] ${f.file}\n${f.diff}`),
          ...(diffData?.base_to_custom?.files || []).map((f: any) => `# [base -> custom] ${f.file}\n${f.diff}`),
        ].join("\n")
      : (diffData?.diff?.files || []).map((f: any) => f.diff || `[${f.status}] ${f.file}`).join("\n");

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-slate-900/40 backdrop-blur-[1px]">
      <div className="flex h-full w-full max-w-4xl flex-col border-l shadow-2xl" style={{ background: "var(--surface)", borderColor: "var(--border)" }}>
        {/* Header */}
        <div className="flex items-center justify-between border-b px-5 py-3.5" style={{ borderColor: "var(--border)" }}>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h2 className="truncate text-lg font-bold">{skillId}</h2>
              {meta?.has_custom && <Badge tone="primary">custom</Badge>}
              {meta?.governance?.approval_status === "approved" && !meta?.governance?.approval_stale && (
                <Badge tone="ok"><CheckCircle2 className="h-3 w-3" /> {APPROVAL_LABELS.approved}</Badge>
              )}
              {(meta?.security?.approval_stale || meta?.governance?.approval_stale) && (
                <Badge tone="danger">哈希变化 · 审批已失效</Badge>
              )}
            </div>
            <p className="truncate text-xs" style={{ color: "var(--ink-muted)" }}>
              {meta?.source?.url || meta?.source?.type || "local"} · {meta?.category}
            </p>
          </div>
          <div className="flex items-center gap-2">
            {isAdmin && (
              <>
                <button className="btn-ghost inline-flex items-center gap-1 px-2.5 py-1.5 text-xs" onClick={handleToggleTrial}>
                  <Play className="h-3.5 w-3.5" /> {detail?.is_active ? "结束试用" : "挂载试用"}
                </button>
                <button className="btn-danger inline-flex items-center gap-1 px-2.5 py-1.5 text-xs" onClick={openDeletePreview}>
                  <Trash2 className="h-3.5 w-3.5" /> 删除
                </button>
              </>
            )}
            <button onClick={onClose} className="rounded p-1.5 hover:bg-slate-100 dark:hover:bg-slate-800" aria-label="关闭详情">
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        {/* Sub tabs */}
        <div className="flex gap-1 border-b px-5 pt-2" style={{ borderColor: "var(--border)" }}>
          {[
            { id: "overview", label: "概览与治理" },
            { id: "security", label: `安全审计 (${activeSec?.findings_count || 0})` },
            { id: "editor", label: "双轨定制 & 3-Way Diff" },
            { id: "reports", label: "报告 & 触发仿真" },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id as any)}
              className="border-b-2 px-3 py-2 text-sm font-medium transition-colors"
              style={{
                borderColor: tab === t.id ? "var(--primary)" : "transparent",
                color: tab === t.id ? "var(--primary)" : "var(--ink-muted)",
              }}
            >
              {t.label}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-5">
          {loading || !meta ? (
            <div className="py-16 text-center text-sm" style={{ color: "var(--ink-muted)" }}>加载中...</div>
          ) : tab === "overview" ? (
            <div className="space-y-4">
              <div className="panel-muted p-3.5 text-xs leading-relaxed" style={{ color: "var(--ink-secondary)" }}>
                <div className="mb-1 font-semibold" style={{ color: "var(--ink)" }}>原始触发描述（description）</div>
                {meta.description || "无"}
              </div>

              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="md:col-span-2">
                  <label className="mb-1 block text-xs font-medium">大白话简介（summary）</label>
                  <input value={summary} onChange={(e) => setSummary(e.target.value)} className="field w-full px-3 py-2" disabled={!isAdmin} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium">分类</label>
                  <select value={category} onChange={(e) => setCategory(e.target.value)} className="field w-full px-3 py-2" disabled={!isAdmin}>
                    {(categories?.categories || []).map((c) => (
                      <option key={c.id} value={c.id}>{c.label} ({c.id})</option>
                    ))}
                  </select>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium">状态</label>
                    <select value={status} onChange={(e) => setStatus(e.target.value)} className="field w-full px-3 py-2" disabled={!isAdmin}>
                      {Object.entries(STATUS_LABELS).map(([k, v]) => (
                        <option key={k} value={k}>{v}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium">证据等级</label>
                    <select value={evalLevel} onChange={(e) => setEvalLevel(e.target.value)} className="field w-full px-3 py-2" disabled={!isAdmin}>
                      {["L0", "L1", "L2", "L3"].map((l) => (
                        <option key={l} value={l}>{l}</option>
                      ))}
                    </select>
                  </div>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium">综合评分（1-5）</label>
                  <input type="number" min="1" max="5" step="0.1" value={overallRating} onChange={(e) => setOverallRating(e.target.value)} className="field w-full px-3 py-2" disabled={!isAdmin} />
                </div>
                <label className="flex items-center gap-2 pt-5 text-sm">
                  <input type="checkbox" checked={pinned} onChange={(e) => setPinned(e.target.checked)} disabled={!isAdmin} />
                  设为置顶主力 Skill（pinned）
                </label>
              </div>

              {/* Enterprise Governance */}
              <div className="panel space-y-3 p-4">
                <h3 className="text-sm font-semibold">企业治理与岗位归属</h3>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium">负责人（owner）</label>
                    <input value={owner} onChange={(e) => setOwner(e.target.value)} placeholder="如：zhangsan" className="field w-full px-3 py-1.5" disabled={!isAdmin} />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium">所属部门</label>
                    <input value={department} onChange={(e) => setDepartment(e.target.value)} placeholder="如：研发效能部" className="field w-full px-3 py-1.5" disabled={!isAdmin} />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium">企业审批状态</label>
                    <select value={approvalStatus} onChange={(e) => setApprovalStatus(e.target.value)} className="field w-full px-3 py-1.5" disabled={!isAdmin}>
                      {Object.entries(APPROVAL_LABELS).map(([k, v]) => (
                        <option key={k} value={k}>{v}</option>
                      ))}
                    </select>
                  </div>
                </div>
                <div>
                  <label className="mb-1.5 block text-xs font-medium">适用企业岗位</label>
                  <div className="flex flex-wrap gap-2">
                    {Object.entries(ROLE_LABELS).map(([k, label]) => (
                      <button
                        key={k}
                        type="button"
                        disabled={!isAdmin}
                        onClick={() => toggleRole(k)}
                        className={roles.includes(k) ? "btn-primary px-2.5 py-1 text-xs" : "btn-ghost px-2.5 py-1 text-xs"}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </div>
                <input
                  value={reviewNote}
                  onChange={(e) => setReviewNote(e.target.value)}
                  placeholder="审批备注（可选，批准时将自动绑定当前目录 SHA-256 哈希）"
                  className="field w-full px-3 py-1.5"
                  disabled={!isAdmin}
                />
                {isAdmin && (
                  <div className="flex justify-end">
                    <button onClick={saveMetaAndGov} className="btn-primary inline-flex items-center gap-1.5 px-4 py-1.5 text-sm">
                      <Save className="h-4 w-4" /> 保存修改
                    </button>
                  </div>
                )}
              </div>
            </div>
          ) : tab === "security" ? (
            <div className="space-y-4">
              <div className="panel flex flex-wrap items-center justify-between gap-3 p-4">
                <div className="flex items-center gap-2.5">
                  {activeSec?.risk_level === "high" ? (
                    <ShieldAlert className="h-6 w-6" style={{ color: "var(--danger)" }} />
                  ) : (
                    <ShieldCheck className="h-6 w-6" style={{ color: "var(--ok)" }} />
                  )}
                  <div>
                    <div className="font-semibold">风险等级：{activeSec?.risk_level || "low"}（命中 {activeSec?.findings_count || 0} 项）</div>
                    <div className="text-xs" style={{ color: "var(--ink-muted)" }}>
                      {meta.security?.approval_stale
                        ? "文件修改导致哈希不匹配，原人工审批已自动撤回，需重新审核！"
                        : meta.security?.reviewed
                          ? `已由 ${meta.security?.reviewed_by || "管理员"} 审批通过`
                          : "当前未进行人工安全审批"}
                    </div>
                  </div>
                </div>
              </div>

              {(activeSec?.findings || []).length === 0 ? (
                <div className="panel-muted p-6 text-center text-sm" style={{ color: "var(--ok)" }}>
                  静态安全规则扫描通过，未发现风险命中项。
                </div>
              ) : (
                <div className="space-y-2.5">
                  {(activeSec?.findings || []).map((f, i) => (
                    <div key={i} className="panel space-y-1.5 p-3.5 text-sm">
                      <div className="flex items-center gap-2">
                        <Badge tone={f.severity === "high" ? "danger" : f.severity === "medium" ? "warn" : "neutral"}>{f.severity}</Badge>
                        <code className="font-mono text-xs font-semibold">{f.rule_id}</code>
                        <span className="text-xs" style={{ color: "var(--ink-muted)" }}>{f.file}:{f.line}</span>
                      </div>
                      <p className="text-xs" style={{ color: "var(--ink-secondary)" }}>{f.plain_explanation}</p>
                      <pre className="overflow-x-auto rounded bg-slate-900/5 p-2 font-mono text-[11.5px] dark:bg-black/30">{f.snippet}</pre>
                    </div>
                  ))}
                </div>
              )}

              {isAdmin && (
                <div className="panel space-y-2.5 p-4">
                  <div className="text-sm font-semibold">人工安全门禁审批（哈希绑定）</div>
                  <input value={secNote} onChange={(e) => setSecNote(e.target.value)} placeholder="审批说明或放行依据..." className="field w-full px-3 py-2" />
                  <div className="flex gap-2">
                    <button onClick={() => handleRiskReview(true)} className="btn-primary px-3 py-1.5 text-xs">
                      审批通过（绑定当前哈希）
                    </button>
                    <button onClick={() => handleRiskReview(false)} className="btn-ghost px-3 py-1.5 text-xs">
                      撤销审批
                    </button>
                  </div>
                </div>
              )}
            </div>
          ) : tab === "editor" ? (
            <div className="space-y-4">
              {!meta.has_custom && isAdmin && (
                <div
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl border p-3.5 text-sm"
                  style={{ background: "var(--primary-soft)", borderColor: "var(--primary-border)" }}
                >
                  <span>当前只有只读 <code>upstream/</code>。先派生 <code>custom/</code> 副本即可安全定制与套轻量双语壳。</span>
                  <button onClick={handleCustomize} className="btn-primary inline-flex items-center gap-1.5 px-3 py-1.5 text-xs">
                    <GitFork className="h-3.5 w-3.5" /> 派生 custom/
                  </button>
                </div>
              )}

              {/* Bilingual wrapper helper */}
              {isAdmin && (
                <div className="panel space-y-2 p-3.5">
                  <div className="flex items-center gap-1.5 text-xs font-semibold">
                    <Languages className="h-4 w-4" style={{ color: "var(--primary)" }} />
                    一键套「轻量双语壳」（保三方合并无冲突）
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <input
                      value={wrapKw}
                      onChange={(e) => setWrapKw(e.target.value)}
                      placeholder={`追加中文触发关键词（默认：${meta.summary || "中文场景关键词"}）`}
                      className="field flex-1 px-3 py-1.5 text-xs"
                    />
                    <button className="btn-ghost px-3 py-1.5 text-xs" onClick={() => handleBilingualWrap(false)}>预览 Diff</button>
                    <button className="btn-primary px-3 py-1.5 text-xs" onClick={() => handleBilingualWrap(true)}>应用到 custom/</button>
                  </div>
                  {wrapPreview && <DiffViewer diff={wrapPreview} />}
                </div>
              )}

              {/* File editor */}
              <div className="grid grid-cols-1 gap-3 md:grid-cols-[200px_1fr]">
                <div className="panel-muted space-y-2 p-2.5">
                  <select
                    value={variantView}
                    onChange={(e) => setVariantView(e.target.value as any)}
                    className="field w-full px-2 py-1 text-xs"
                  >
                    {meta.has_custom && <option value="custom">custom（可编辑）</option>}
                    <option value="upstream">upstream（只读）</option>
                    {meta.has_custom && <option value="base">base 基线（只读）</option>}
                  </select>
                  <div className="space-y-0.5">
                    {files.map((f) => (
                      <button
                        key={f.path}
                        onClick={async () => {
                          setActiveFile(f.path);
                          const fc = await apiRequest(`/api/v1/skills/${skillId}/file?variant=${variantView}&path=${encodeURIComponent(f.path)}`);
                          setFileContent(fc.content || "");
                        }}
                        className="block w-full truncate rounded px-2 py-1 text-left font-mono text-xs"
                        style={
                          activeFile === f.path
                            ? { background: "var(--primary-soft)", color: "var(--primary)", fontWeight: 600 }
                            : { color: "var(--ink-secondary)" }
                        }
                      >
                        {f.path}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="inline-flex items-center gap-1.5 font-mono font-medium">
                      {variantView !== "custom" && <Lock className="h-3.5 w-3.5" style={{ color: "var(--ink-muted)" }} />}
                      {variantView}/{activeFile}
                    </span>
                    {variantView === "custom" && isAdmin && (
                      <button onClick={handleSaveCustomFile} className="btn-primary inline-flex items-center gap-1 px-3 py-1 text-xs">
                        <Save className="h-3.5 w-3.5" /> 保存并重扫安全
                      </button>
                    )}
                  </div>
                  <textarea
                    value={fileContent}
                    onChange={(e) => setFileContent(e.target.value)}
                    readOnly={variantView !== "custom" || !isAdmin}
                    className="field h-72 w-full p-3 font-mono text-xs leading-5"
                  />
                </div>
              </div>

              {meta.has_custom && (
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold">差异视图（Diff）</span>
                    <select value={diffMode} onChange={(e) => setDiffMode(e.target.value as any)} className="field px-2.5 py-1 text-xs">
                      <option value="upstream-custom">upstream ↔ custom</option>
                      <option value="base-upstream">base ↔ upstream</option>
                      <option value="3way">完整 3-Way Diff</option>
                    </select>
                  </div>
                  <DiffViewer diff={combinedDiff} emptyLabel="两个变体内容完全一致" />
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex gap-1.5">
                  {(["analysis.md", "trials.md", "eval_cases.json"] as const).map((rn) => (
                    <button
                      key={rn}
                      onClick={() => setReportName(rn)}
                      className={reportName === rn ? "btn-primary px-3 py-1 text-xs font-mono" : "btn-ghost px-3 py-1 text-xs font-mono"}
                    >
                      {rn}
                    </button>
                  ))}
                </div>
                <div className="flex gap-2">
                  <button onClick={handleRunEval} className="btn-ghost inline-flex items-center gap-1 px-3 py-1 text-xs">
                    <Sparkles className="h-3.5 w-3.5" /> 运行离线触发仿真
                  </button>
                  {isAdmin && (
                    <button onClick={handleSaveReport} className="btn-primary inline-flex items-center gap-1 px-3 py-1 text-xs">
                      <Save className="h-3.5 w-3.5" /> 保存报告
                    </button>
                  )}
                </div>
              </div>

              <textarea
                value={reportContent}
                onChange={(e) => setReportContent(e.target.value)}
                readOnly={!isAdmin}
                className="field h-72 w-full p-3 font-mono text-xs leading-5"
              />

              {evalResult && (
                <div className="panel space-y-2 p-4">
                  <div className="flex items-center justify-between">
                    <h4 className="text-sm font-semibold">离线双语触发仿真结果</h4>
                    <Badge tone={evalResult.pass_rate >= 0.8 ? "ok" : "warn"}>
                      通过率：{evalResult.pass_rate != null ? `${Math.round(evalResult.pass_rate * 100)}%` : "N/A"}（正例 {evalResult.positive_hits}/{evalResult.positive_total} · 反例 {evalResult.negative_passes}/{evalResult.negative_total}）
                    </Badge>
                  </div>
                  <div className="space-y-1.5 text-xs">
                    {(evalResult.details || []).map((d: any, idx: number) => (
                      <div key={idx} className="panel-muted flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                        <div className="min-w-0 flex-1">
                          <Badge tone={d.type === "should_trigger" ? "primary" : "neutral"} className="mr-2">
                            {d.type === "should_trigger" ? "正例" : "反例"}
                          </Badge>
                          <span>{d.prompt}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          {d.stolen_by && <Badge tone="warn">抢触发: {d.stolen_by}</Badge>}
                          <Badge tone={d.passed ? "ok" : "danger"}>{d.passed ? "通过" : "未过"} ({d.self_score})</Badge>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      <ConfirmDeleteModal
        open={delOpen}
        title={`删除技能 ${skillId}`}
        targetName={skillId}
        preview={delPreview}
        onConfirm={confirmDelete}
        onClose={() => setDelOpen(false)}
      />
    </div>
  );
};
