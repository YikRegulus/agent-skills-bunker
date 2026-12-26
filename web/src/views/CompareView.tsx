import React, { useEffect, useState } from "react";
import { GitCompare, Save, Sparkles } from "lucide-react";
import { apiRequest } from "../api/client";
import { Badge } from "../components/Badge";
import type { JobRecord, SkillMeta } from "../types";

interface Props {
  skills: SkillMeta[];
  initialSelected: string[];
  isAdmin: boolean;
  onChanged: () => void;
  onTrackJob: (job: JobRecord) => void;
  onNotify: (msg: string, tone?: "ok" | "error") => void;
}

export const CompareView: React.FC<Props> = ({ skills, initialSelected, isAdmin, onChanged, onTrackJob, onNotify }) => {
  const [picked, setPicked] = useState<string[]>(initialSelected);
  const [slug, setSlug] = useState("");
  const [result, setResult] = useState<any>(null);
  const [reports, setReports] = useState<any[]>([]);
  const [openSlug, setOpenSlug] = useState<string | null>(null);
  const [reportContent, setReportContent] = useState("");
  const [supOld, setSupOld] = useState("");
  const [supWin, setSupWin] = useState("");
  const [supReason, setSupReason] = useState("");

  const loadReports = async () => {
    const r = await apiRequest("/api/v1/comparisons");
    setReports(r.comparisons || []);
  };

  useEffect(() => {
    loadReports().catch(() => {});
  }, []);

  useEffect(() => {
    if (initialSelected.length >= 2) {
      setPicked(initialSelected);
    }
  }, [initialSelected]);

  const runCompare = async (save = false) => {
    if (picked.length < 2) return onNotify("请至少选择 2 个 Skill 进行横向对比", "error");
    try {
      const res = await apiRequest("/api/v1/compare", {
        method: "POST",
        body: JSON.stringify({ skill_ids: picked, save_slug: save ? slug || picked.join("-vs-") : undefined }),
      });
      setResult(res);
      if (save) {
        await loadReports();
        onNotify(`已保存横评报告：${res.saved_slug}`);
      }
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const runAiCompare = async () => {
    if (picked.length < 2) return onNotify("请至少选择 2 个 Skill", "error");
    try {
      const job = await apiRequest("/api/v1/ai/compare", {
        method: "POST",
        body: JSON.stringify({ skill_ids: picked, save_slug: slug || picked.join("-vs-") }),
      });
      onTrackJob(job);
      onNotify("已提交 AI 深度横评任务");
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const submitSupersede = async () => {
    if (!supOld || !supWin || supOld === supWin) return;
    try {
      await apiRequest("/api/v1/supersede", {
        method: "POST",
        body: JSON.stringify({ old_id: supOld, winner_id: supWin, reason: supReason }),
      });
      onNotify(`已记录替代谱系：${supOld} → ${supWin}`);
      onChanged();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  return (
    <div className="space-y-4">
      <div className="panel space-y-3 p-4">
        <h3 className="text-sm font-semibold">选择 2~4 个同类 Skill 横向对比</h3>
        <div className="flex flex-wrap gap-2">
          {skills.map((s) => {
            const on = picked.includes(s.id);
            return (
              <button
                key={s.id}
                onClick={() => setPicked((p) => (p.includes(s.id) ? p.filter((x) => x !== s.id) : [...p, s.id]))}
                className={on ? "btn-primary px-2.5 py-1 text-xs" : "btn-ghost px-2.5 py-1 text-xs"}
              >
                {s.id}
              </button>
            );
          })}
        </div>
        <div className="flex flex-wrap gap-2 pt-1">
          <input value={slug} onChange={(e) => setSlug(e.target.value)} placeholder="报告文件名 slug（可选）" className="field w-56 px-3 py-1.5 text-xs" />
          <button onClick={() => runCompare(false)} className="btn-ghost inline-flex items-center gap-1 px-3 py-1.5 text-xs">
            <GitCompare className="h-3.5 w-3.5" /> 立即对比
          </button>
          {isAdmin && (
            <>
              <button onClick={() => runCompare(true)} className="btn-primary inline-flex items-center gap-1 px-3 py-1.5 text-xs">
                <Save className="h-3.5 w-3.5" /> 生成并保存报告
              </button>
              <button onClick={runAiCompare} className="btn-ghost inline-flex items-center gap-1 px-3 py-1.5 text-xs">
                <Sparkles className="h-3.5 w-3.5" /> AI 深度横评
              </button>
            </>
          )}
        </div>
      </div>

      {result && (
        <div className="panel overflow-x-auto p-4">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b" style={{ borderColor: "var(--border)", color: "var(--ink-muted)" }}>
                <th className="py-2 pr-3">Skill ID</th>
                <th className="py-2 pr-3">状态 / 证据</th>
                <th className="py-2 pr-3">常驻 Token</th>
                <th className="py-2 pr-3">全文 Token</th>
                <th className="py-2 pr-3">风险</th>
                <th className="py-2 pr-3">语种</th>
                <th className="py-2">独有关键词</th>
              </tr>
            </thead>
            <tbody>
              {(result.rows || []).map((row: any) => (
                <tr key={row.id} className="border-b" style={{ borderColor: "var(--border)" }}>
                  <td className="py-2 pr-3 font-semibold">{row.id}</td>
                  <td className="py-2 pr-3">{row.status} / {row.eval_level}</td>
                  <td className="py-2 pr-3">{row.metadata_tokens}</td>
                  <td className="py-2 pr-3">{row.skill_md_tokens}</td>
                  <td className="py-2 pr-3"><Badge tone={row.risk_level === "high" ? "danger" : row.risk_level === "medium" ? "warn" : "ok"}>{row.risk_level}</Badge></td>
                  <td className="py-2 pr-3">{row.language}</td>
                  <td className="py-2 font-mono">{(result.unique_terms?.[row.id] || []).slice(0, 8).join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {isAdmin && (
        <div className="panel space-y-2.5 p-4">
          <h3 className="text-sm font-semibold">记录优胜替代谱系（Supersede）</h3>
          <div className="grid grid-cols-1 gap-2 md:grid-cols-[1fr_1fr_2fr_auto]">
            <select value={supOld} onChange={(e) => setSupOld(e.target.value)} className="field px-2.5 py-1.5 text-xs">
              <option value="">被替代项（loser）</option>
              {skills.map((s) => <option key={s.id} value={s.id}>{s.id}</option>)}
            </select>
            <select value={supWin} onChange={(e) => setSupWin(e.target.value)} className="field px-2.5 py-1.5 text-xs">
              <option value="">胜出项（winner）</option>
              {skills.map((s) => <option key={s.id} value={s.id}>{s.id}</option>)}
            </select>
            <input value={supReason} onChange={(e) => setSupReason(e.target.value)} placeholder="淘汰/替代原因（供未来推荐避坑提醒）" className="field px-3 py-1.5 text-xs" />
            <button onClick={submitSupersede} className="btn-primary px-3 py-1.5 text-xs">标记替代</button>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[260px_1fr]">
        <div className="panel space-y-1.5 p-3">
          <div className="px-1 text-xs font-semibold" style={{ color: "var(--ink-muted)" }}>历史横评报告 ({reports.length})</div>
          {reports.map((r) => (
            <button
              key={r.slug}
              onClick={async () => {
                setOpenSlug(r.slug);
                const d = await apiRequest(`/api/v1/comparisons/${r.slug}`);
                setReportContent(d.content || "");
              }}
              className="block w-full rounded px-2.5 py-2 text-left text-xs hover:bg-[var(--surface-muted)]"
              style={openSlug === r.slug ? { background: "var(--primary-soft)", color: "var(--primary)", fontWeight: 600 } : undefined}
            >
              {r.title || r.slug}
            </button>
          ))}
        </div>
        <div className="panel space-y-2 p-4">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold">{openSlug ? `comparisons/${openSlug}.md` : "选择左侧报告查看"}</span>
            {openSlug && isAdmin && (
              <button
                onClick={async () => {
                  await apiRequest(`/api/v1/comparisons/${openSlug}`, { method: "PUT", body: JSON.stringify({ content: reportContent }) });
                  onNotify("已保存横评报告");
                }}
                className="btn-primary px-3 py-1 text-xs"
              >
                保存报告
              </button>
            )}
          </div>
          <textarea
            value={reportContent}
            onChange={(e) => setReportContent(e.target.value)}
            readOnly={!openSlug || !isAdmin}
            className="field h-72 w-full p-3 font-mono text-xs leading-5"
          />
        </div>
      </div>
    </div>
  );
};
