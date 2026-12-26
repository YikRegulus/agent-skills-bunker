import React, { useState } from "react";
import { FolderSearch, Send, ShieldCheck } from "lucide-react";
import { apiRequest, getErrorMessage, runWithNotify } from "../api/client";
import { Badge } from "../components/Badge";
import { useDeployTargets } from "../hooks/useDeployTargets";

interface Props {
  onSelectSkill: (id: string) => void;
  onNotify: (msg: string, tone?: "ok" | "error") => void;
}

export const RecommendView: React.FC<Props> = ({ onSelectSkill, onNotify }) => {
  const [mode, setMode] = useState<"task" | "project">("task");
  const [query, setQuery] = useState("");
  const [altQuery, setAltQuery] = useState("");
  const [projectDir, setProjectDir] = useState("");
  const [scanInfo, setScanInfo] = useState<any>(null);
  const [rec, setRec] = useState<any>(null);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [deploying, setDeploying] = useState(false);

  const { targets, selectedTarget: selTarget, setSelectedTarget: setSelTarget, reload: loadTargetsAndScope } = useDeployTargets();
  const [localOnly, setLocalOnly] = useState(true);

  const togglePick = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const runRecommend = async (qOverride?: string, altOverride?: string) => {
    const q = (qOverride ?? query).trim();
    if (!q) return onNotify("请先输入任务描述或粘贴任务提示词", "error");
    const res = await runWithNotify(
      () =>
        apiRequest("/api/v1/recommend", {
          method: "POST",
          body: JSON.stringify({
            query: q,
            alt_query: (altOverride ?? altQuery).trim() || undefined,
          }),
        }),
      onNotify
    );
    if (res) {
      setRec(res);
      setSelectedIds([]);
    }
  };

  const runScanProject = async () => {
    if (!projectDir.trim()) return;
    const info = await runWithNotify(
      () =>
        apiRequest("/api/v1/scan-project", {
          method: "POST",
          body: JSON.stringify({ project_dir: projectDir.trim() }),
        }),
      onNotify,
      (d) => `已完成项目侦测：识别到 ${d.tech_stack?.length || 0} 项技术栈`
    );
    if (!info) return;
    setScanInfo(info);
    const stackTerms = (info.tech_stack || []).join(" ");
    await runRecommend(`${info.project_name} ${stackTerms}`.trim(), stackTerms);
  };

  const registerScannedProject = async () => {
    if (!scanInfo?.project_root) return;
    const alias = scanInfo.suggested_alias || scanInfo.project_name;
    await runWithNotify(
      async () => {
        await apiRequest("/api/v1/targets/project", {
          method: "POST",
          body: JSON.stringify({ alias, project_dir: scanInfo.project_root }),
        });
        await loadTargetsAndScope();
        setSelTarget(alias);
      },
      onNotify,
      `已登记目标：${alias}`
    );
  };

  const deploySelected = async () => {
    if (selectedIds.length === 0) return;
    if (!selTarget) {
      return onNotify("请先选择或登记部署目标", "error");
    }
    setDeploying(true);
    let ok = 0;
    const failed: string[] = [];
    try {
      for (const sid of selectedIds) {
        try {
          await apiRequest("/api/v1/deploy", {
            method: "POST",
            body: JSON.stringify({ skill_id: sid, target_alias: selTarget, local_only: localOnly }),
          });
          ok += 1;
        } catch (err) {
          failed.push(`${sid}: ${getErrorMessage(err)}`);
        }
      }
      if (failed.length === 0) {
        onNotify(`已一键部署 ${ok} 个 Skill → ${selTarget}`);
        setSelectedIds([]);
      } else {
        onNotify(`成功 ${ok} 个，失败 ${failed.length} 个（${failed[0]}）`, "error");
      }
    } finally {
      setDeploying(false);
    }
  };

  const renderCardList = (items: any[], tone: "ok" | "neutral") => (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
      {items.map((item: any) => {
        const checked = selectedIds.includes(item.id);
        return (
          <div
            key={item.id}
            className="panel space-y-2 p-4"
            style={checked ? { borderColor: "var(--primary)", boxShadow: "0 0 0 1px var(--primary-soft)" } : undefined}
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex min-w-0 items-center gap-2">
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => togglePick(item.id)}
                  aria-label={`选择部署 ${item.id}`}
                  className="h-4 w-4 accent-[var(--primary)]"
                />
                <button onClick={() => onSelectSkill(item.id)} className="truncate font-semibold hover:text-[var(--primary)]">
                  {item.id}
                </button>
              </div>
              <div className="flex items-center gap-1.5">
                <Badge tone="primary">{item.eval_level}</Badge>
                <Badge tone={tone}>分 {item.score}</Badge>
              </div>
            </div>
            <p className="text-xs" style={{ color: "var(--ink-secondary)" }}>{item.summary || item.description}</p>
            {(item.caveats || []).length > 0 && (
              <div className="text-[11.5px]" style={{ color: "var(--warn)" }}>避坑：{item.caveats.join("；")}</div>
            )}
          </div>
        );
      })}
    </div>
  );

  const bh = rec?.bundle_health;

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
            <div className="panel-muted flex flex-wrap items-center justify-between gap-2 p-3 text-xs">
              <div className="space-y-1.5">
                <div className="font-semibold">项目：{scanInfo.project_name}（Git 仓库：{scanInfo.is_git_repo ? "是" : "否"}）</div>
                <div className="flex flex-wrap gap-1.5">
                  {(scanInfo.tech_stack || []).map((t: string) => <Badge key={t} tone="primary">{t}</Badge>)}
                </div>
                <div style={{ color: "var(--ink-muted)" }}>已有存量 Skill：{scanInfo.existing_skill_count || 0} 个</div>
              </div>
              <button onClick={registerScannedProject} className="btn-ghost px-3 py-1.5 text-xs">
                登记此项目为部署目标
              </button>
            </div>
          )}
        </div>
      )}

      {rec && (
        <div className="space-y-4">
          {selectedIds.length > 0 && (
            <div
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border px-4 py-2.5 text-xs"
              style={{ background: "var(--primary-soft)", borderColor: "var(--primary-border)" }}
            >
              <span className="font-semibold" style={{ color: "var(--primary)" }}>已勾选 {selectedIds.length} 个推荐 Skill</span>
              <div className="flex flex-wrap items-center gap-2">
                <select aria-label="选择目标" value={selTarget} onChange={(e) => setSelTarget(e.target.value)} className="field px-2.5 py-1 text-xs">
                  {targets.length === 0 && <option value="">（请先登记目标）</option>}
                  {targets.map((t) => <option key={t.alias} value={t.alias}>{t.alias} ({t.scope})</option>)}
                </select>
                <label className="inline-flex items-center gap-1">
                  <input type="checkbox" checked={localOnly} onChange={(e) => setLocalOnly(e.target.checked)} />
                  无痕 (--local-only)
                </label>
                <button onClick={deploySelected} disabled={deploying || !selTarget} className="btn-primary inline-flex items-center gap-1 px-3 py-1 text-xs">
                  <Send className="h-3.5 w-3.5" /> {deploying ? "部署中..." : `一键部署已选 (${selectedIds.length})`}
                </button>
                <button onClick={() => setSelectedIds([])} className="btn-ghost px-2 py-1 text-xs">清空</button>
              </div>
            </div>
          )}

          {bh && (
            <div className="panel-muted flex flex-wrap items-center gap-3 px-4 py-2.5 text-xs">
              <span>已检组合：{bh.checked_skills?.length || 0} 个</span>
              <span>常驻预算：~{bh.budget?.total_metadata_tokens || 0} tok</span>
              <span>触发冲突：{bh.collisions?.length || 0} 对</span>
              {(bh.missing_cli_tools || []).length > 0 && (
                <span style={{ color: "var(--warn)" }}>缺失本地 CLI：{bh.missing_cli_tools.join(", ")}</span>
              )}
            </div>
          )}

          <div className="space-y-2">
            <h4 className="text-xs font-semibold" style={{ color: "var(--ink-muted)" }}>
              已采纳推荐（{rec.recommended?.length || 0}）
            </h4>
            {(rec.recommended || []).length === 0 ? (
              <div className="panel p-5 text-center text-xs" style={{ color: "var(--ink-muted)" }}>
                已采纳库中暂未命中匹配项，可参考下方“库内候选（待实测）”或前往「收录中心」补充。
              </div>
            ) : (
              renderCardList(rec.recommended || [], "ok")
            )}
          </div>

          {(rec.vault_candidates || []).length > 0 && (
            <div className="space-y-2">
              <h4 className="text-xs font-semibold" style={{ color: "var(--ink-muted)" }}>
                库内候选 · 待实测（{rec.vault_candidates.length}）
              </h4>
              {renderCardList(rec.vault_candidates, "neutral")}
            </div>
          )}

          {(rec.rejected_warnings || []).length > 0 && (
            <div className="rounded-xl border p-3 text-xs" style={{ background: "var(--warn-soft)", borderColor: "var(--warn-border)", color: "var(--warn)" }}>
              <div className="font-semibold">历史避坑提醒：</div>
              {rec.rejected_warnings.map((p: any) => (
                <div key={p.id}>
                  • 曾淘汰 <code>{p.id}</code>：{p.rejection_reason || "已标记淘汰"}
                  {p.superseded_by ? ` → 推荐替代：${p.superseded_by}` : ""}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
