import React, { useState } from "react";
import { FolderSearch, ShieldCheck, Sparkles } from "lucide-react";
import { apiRequest } from "../api/client";
import { Badge } from "../components/Badge";
import type { JobRecord } from "../types";

interface Props {
  isAdmin: boolean;
  onSelectSkill: (id: string) => void;
  onTrackJob: (job: JobRecord) => void;
  onNotify: (msg: string, tone?: "ok" | "error") => void;
}

export const RecommendView: React.FC<Props> = ({ isAdmin, onSelectSkill, onTrackJob, onNotify }) => {
  const [mode, setMode] = useState<"task" | "project">("task");
  const [query, setQuery] = useState("");
  const [altQuery, setAltQuery] = useState("");
  const [projectDir, setProjectDir] = useState("");
  const [scanInfo, setScanInfo] = useState<any>(null);
  const [rec, setRec] = useState<any>(null);

  const runRecommend = async (qOverride?: string, stackOverride?: string) => {
    const q = (qOverride ?? query).trim();
    if (!q) return onNotify("请先输入任务描述或粘贴任务提示词", "error");
    try {
      const res = await apiRequest("/api/v1/recommend", {
        method: "POST",
        body: JSON.stringify({ query: q, alt_query: altQuery.trim() || undefined, stack: stackOverride || undefined }),
      });
      setRec(res);
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const runScanProject = async () => {
    if (!projectDir.trim()) return;
    try {
      const info = await apiRequest("/api/v1/scan-project", {
        method: "POST",
        body: JSON.stringify({ project_dir: projectDir.trim() }),
      });
      setScanInfo(info);
      const stack = (info.tech_stack || []).join(" ");
      await runRecommend(`${info.project_name} ${stack} 开发 测试 部署`, stack);
      onNotify(`已完成项目侦测：识别到 ${info.tech_stack?.length || 0} 项技术栈`);
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const runAiRecommend = async () => {
    if (!query.trim()) return;
    try {
      const job = await apiRequest("/api/v1/ai/recommend", {
        method: "POST",
        body: JSON.stringify({ query: query.trim() }),
      });
      onTrackJob(job);
      onNotify("已提交 AI 深度配队推荐任务");
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex gap-2">
        <button onClick={() => setMode("task")} className={mode === "task" ? "btn-primary px-3 py-1.5 text-xs" : "btn-ghost px-3 py-1.5 text-xs"}>
          单次任务提示词选型
        </button>
        <button onClick={() => setMode("project")} className={mode === "project" ? "btn-primary px-3 py-1.5 text-xs" : "btn-ghost px-3 py-1.5 text-xs"}>
          本地项目蓝图向导（scan-project）
        </button>
      </div>

      {mode === "task" ? (
        <div className="panel space-y-3 p-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">粘贴任务需求或完整提示词</h3>
            <Badge tone="ok"><ShieldCheck className="h-3 w-3" /> 仅做选型分析，绝不执行任务</Badge>
          </div>
          <textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="例如：我要搭建一个 FastAPI + React 企业后台，需要接口规范、界面设计重塑和 Playwright 端到端测试..."
            className="field h-32 w-full p-3 text-sm"
          />
          <div className="flex flex-wrap gap-2">
            <input value={altQuery} onChange={(e) => setAltQuery(e.target.value)} placeholder="可选：补充跨语种关键词（如 fastapi react playwright）" className="field flex-1 px-3 py-1.5 text-xs" />
            <button onClick={() => runRecommend()} className="btn-primary px-4 py-1.5 text-xs">双语离线推荐</button>
            {isAdmin && (
              <button onClick={runAiRecommend} className="btn-ghost inline-flex items-center gap-1 px-3 py-1.5 text-xs">
                <Sparkles className="h-3.5 w-3.5" /> AI 深度配队
              </button>
            )}
          </div>
        </div>
      ) : (
        <div className="panel space-y-3 p-4">
          <h3 className="text-sm font-semibold">只读扫描任意本地项目根目录</h3>
          <div className="flex flex-wrap gap-2">
            <input value={projectDir} onChange={(e) => setProjectDir(e.target.value)} placeholder="例如：D:\agent_skills" className="field flex-1 px-3 py-2 text-xs font-mono" />
            <button onClick={runScanProject} className="btn-primary inline-flex items-center gap-1 px-4 py-2 text-xs">
              <FolderSearch className="h-4 w-4" /> 侦测并推荐
            </button>
          </div>
          {scanInfo && (
            <div className="panel-muted space-y-1.5 p-3 text-xs">
              <div className="font-semibold">项目：{scanInfo.project_name}（Git 仓库：{scanInfo.is_git_repo ? "是" : "否"}）</div>
              <div className="flex flex-wrap gap-1.5">
                {(scanInfo.tech_stack || []).map((t: string) => <Badge key={t} tone="primary">{t}</Badge>)}
              </div>
              <div style={{ color: "var(--ink-muted)" }}>已有存量 Skill：{scanInfo.existing_skill_count || 0} 个</div>
            </div>
          )}
        </div>
      )}

      {rec && (
        <div className="space-y-3">
          {(rec.recommended || []).length === 0 ? (
            <div className="panel p-6 text-center text-sm" style={{ color: "var(--ink-muted)" }}>
              私有库暂未命中高度相关 Skill，建议去「收录中心」搜索导入官方高口碑包。
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {(rec.recommended || []).map((item: any) => (
                <div key={item.id} className="panel space-y-2 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <button onClick={() => onSelectSkill(item.id)} className="font-semibold hover:text-[var(--primary)]">
                      {item.id}
                    </button>
                    <div className="flex items-center gap-1.5">
                      <Badge tone="primary">{item.eval_level}</Badge>
                      <Badge tone="ok">分 {item.score}</Badge>
                    </div>
                  </div>
                  <p className="text-xs" style={{ color: "var(--ink-secondary)" }}>{item.summary || item.description}</p>
                  {(item.caveats || []).length > 0 && (
                    <div className="text-[11.5px]" style={{ color: "var(--warn)" }}>避坑：{item.caveats.join("；")}</div>
                  )}
                </div>
              ))}
            </div>
          )}

          {(rec.rejected_pitfalls || []).length > 0 && (
            <div className="rounded-xl border p-3 text-xs" style={{ background: "var(--warn-soft)", borderColor: "var(--warn-border)", color: "var(--warn)" }}>
              <div className="font-semibold">历史避坑提醒：</div>
              {rec.rejected_pitfalls.map((p: any) => (
                <div key={p.id}>• 曾淘汰 <code>{p.id}</code>：{p.reason || "已标记淘汰"} {p.superseded_by ? `→ 推荐替代：${p.superseded_by}` : ""}</div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
