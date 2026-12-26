import React, { useEffect, useState } from "react";
import { GitPullRequest, Package, RefreshCw, Send, Trash2, X } from "lucide-react";
import { apiRequest, runWithNotify } from "../api/client";
import { Badge } from "../components/Badge";
import { DiffViewer } from "../components/DiffViewer";
import { useDeployTargets } from "../hooks/useDeployTargets";

interface Props {
  onNotify: (msg: string, tone?: "ok" | "error") => void;
}

export const DeployView: React.FC<Props> = ({ onNotify }) => {
  const { targets, selectedTarget: selTarget, setSelectedTarget: setSelTarget, reload: reloadTargets } = useDeployTargets();
  const [profiles, setProfiles] = useState<any[]>([]);
  const [installed, setInstalled] = useState<any[]>([]);
  const [checkRes, setCheckRes] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  const [newProfName, setNewProfName] = useState("");
  const [newProfCats, setNewProfCats] = useState("");
  const [selProfile, setSelProfile] = useState("");
  const [localOnly, setLocalOnly] = useState(true);

  const [projAlias, setProjAlias] = useState("");
  const [projDir, setProjDir] = useState("");

  const [pullBackPreview, setPullBackPreview] = useState<{
    skill_id: string;
    target_alias: string;
    target_path?: string;
    diff_text: string;
  } | null>(null);
  const [syncSiblings, setSyncSiblings] = useState(false);

  const loadAll = async () => {
    const [p, ins] = await Promise.all([
      apiRequest("/api/v1/profiles"),
      apiRequest("/api/v1/installed"),
      reloadTargets(),
    ]);
    setProfiles(p.profiles || []);
    setInstalled(ins.targets || []);
    if (!selProfile && p.profiles?.length) setSelProfile(p.profiles[0].name);
  };

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  const runExportCurated = () =>
    runWithNotify(
      () => apiRequest(`/api/v1/export-curated?profile=${encodeURIComponent(selProfile || "curated-all")}`, { method: "POST" }),
      onNotify,
      (res) => `已导出 ${res.exported_count} 个 Skill 到 ${res.out_dir}`
    );

  const initEnterpriseProfiles = () =>
    runWithNotify(
      async () => {
        const res = await apiRequest("/api/v1/profiles/init-enterprise", { method: "POST" });
        await loadAll();
        return res;
      },
      onNotify,
      (res) => `已启用企业岗位蓝图：新增 ${res.added?.length || 0} 个 Profile`
    );

  const createProfile = () => {
    if (!newProfName.trim()) return;
    return runWithNotify(
      async () => {
        await apiRequest("/api/v1/profiles", {
          method: "POST",
          body: JSON.stringify({
            name: newProfName.trim(),
            categories: newProfCats.split(",").map((x) => x.trim()).filter(Boolean),
            statuses: ["adopted", "customized"],
          }),
        });
        setNewProfName("");
        setNewProfCats("");
        await loadAll();
      },
      onNotify,
      "已创建 Profile"
    );
  };

  const deleteProfileItem = (name: string) => {
    if (!window.confirm(`确认删除 Profile「${name}」？（将备份到回收站 vault/.trash/）`)) return;
    return runWithNotify(
      async () => {
        await apiRequest(`/api/v1/profiles/${encodeURIComponent(name)}/delete`, {
          method: "POST",
          body: JSON.stringify({ confirm_name: name, force_unlock: true }),
        });
        await loadAll();
      },
      onNotify,
      `已删除 Profile：${name}`
    );
  };

  const checkSelectedProfile = async (name: string) => {
    const res = await runWithNotify(() => apiRequest(`/api/v1/profiles/${name}/check`), onNotify);
    if (res) setCheckRes(res);
  };

  const deployProfileNow = async () => {
    if (!selProfile || !selTarget) return;
    setBusy(true);
    try {
      await runWithNotify(
        async () => {
          const res = await apiRequest("/api/v1/deploy-profile", {
            method: "POST",
            body: JSON.stringify({ profile_name: selProfile, target_alias: selTarget, local_only: localOnly }),
          });
          await loadAll();
          return res;
        },
        onNotify,
        (res) => `已部署 ${res.profile}（${res.deployed_skills} 个 Skill）→ ${res.target_alias}`
      );
    } finally {
      setBusy(false);
    }
  };

  const addProjectTarget = () => {
    if (!projAlias.trim() || !projDir.trim()) return;
    return runWithNotify(
      async () => {
        await apiRequest("/api/v1/targets/project", {
          method: "POST",
          body: JSON.stringify({ alias: projAlias.trim(), project_dir: projDir.trim() }),
        });
        setProjAlias("");
        setProjDir("");
        await loadAll();
      },
      onNotify,
      "已登记项目目标"
    );
  };

  const removeTarget = (alias: string) => {
    if (!window.confirm(`确认移除目标别名「${alias}」？（不会删除磁盘上已部署的文件）`)) return;
    return runWithNotify(
      async () => {
        await apiRequest(`/api/v1/targets/${encodeURIComponent(alias)}`, { method: "DELETE" });
        await loadAll();
      },
      onNotify,
      `已移除目标：${alias}`
    );
  };

  const handleUndeploy = (skillId: string, targetAlias: string, isDrifted: boolean) => {
    const msg = isDrifted
      ? `「${skillId}」在「${targetAlias}」存在未回流的手动改动。确认强制卸载并移入回收站 vault/.trash/？`
      : `确认从目标「${targetAlias}」卸载 ${skillId}？（副本会移入回收站 vault/.trash/）`;
    if (!window.confirm(msg)) return;
    return runWithNotify(
      async () => {
        await apiRequest("/api/v1/undeploy", {
          method: "POST",
          body: JSON.stringify({ skill_id: skillId, target_alias: targetAlias, force: isDrifted }),
        });
        await loadAll();
      },
      onNotify,
      `已从 ${targetAlias} 卸载 ${skillId}`
    );
  };

  const openPullBackPreview = async (skillId: string, targetAlias: string) => {
    const res = await runWithNotify(
      () => apiRequest("/api/v1/pull-back", { method: "POST", body: JSON.stringify({ skill_id: skillId, target_alias: targetAlias, apply: false }) }),
      onNotify
    );
    if (!res) return;
    const files: { file: string; status: string; diff?: string }[] = res.diff?.files || [];
    setPullBackPreview({
      skill_id: skillId,
      target_alias: targetAlias,
      target_path: res.target_path,
      diff_text: files.map((f) => f.diff || `[${f.status}] ${f.file}`).join("\n"),
    });
    setSyncSiblings(false);
  };

  const applyPullBack = async () => {
    if (!pullBackPreview) return;
    setBusy(true);
    try {
      await runWithNotify(
        async () => {
          await apiRequest("/api/v1/pull-back", {
            method: "POST",
            body: JSON.stringify({
              skill_id: pullBackPreview.skill_id,
              target_alias: pullBackPreview.target_alias,
              apply: true,
              sync_siblings: syncSiblings,
            }),
          });
          setPullBackPreview(null);
          await loadAll();
        },
        onNotify,
        `已将 ${pullBackPreview.skill_id} 的项目改动回流至 custom/`
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="panel space-y-3 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold">Profile 组合包与企业岗位蓝图</h3>
          <button onClick={initEnterpriseProfiles} className="btn-ghost px-3 py-1 text-xs">
            一键启用 5 大企业岗位蓝图
          </button>
        </div>
        <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2 lg:grid-cols-3">
          {profiles.map((p) => (
            <div key={p.name} className="panel-muted flex flex-col gap-2 p-3 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="truncate font-semibold">{p.name}</span>
                <Badge tone="primary">{p.skill_count} 个</Badge>
              </div>
              <p style={{ color: "var(--ink-muted)" }}>{p.description}</p>
              <div className="mt-auto flex items-center justify-between gap-2">
                <button className="btn-ghost px-2 py-1 text-[11.5px]" onClick={() => checkSelectedProfile(p.name)}>
                  预算/冲突体检
                </button>
                <button className="text-[var(--ink-muted)] hover:text-[var(--danger)]" onClick={() => deleteProfileItem(p.name)} aria-label={`删除 ${p.name}`}>
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>

        {checkRes && (
          <div className="rounded-xl border p-3.5 text-xs" style={{ background: "var(--primary-soft)", borderColor: "var(--primary-border)" }}>
            <div className="font-semibold">
              体检结果 `{checkRes.profile}`：常驻 Token {checkRes.budget?.total_metadata_tokens || 0} / {checkRes.budget?.thresholds?.profile_metadata_token_warn || 2500} · 冲突 {checkRes.collisions?.length || 0} 对
            </div>
            {(checkRes.collisions || []).length > 0 && (
              <div className="mt-1" style={{ color: "var(--warn)" }}>
                发现触发重叠：{checkRes.collisions.map((c: any) => `${c.skill_a} ↔ ${c.skill_b} (${c.similarity})`).join("、")}
              </div>
            )}
          </div>
        )}

        <div className="flex flex-wrap gap-2 border-t pt-3" style={{ borderColor: "var(--border)" }}>
          <input value={newProfName} onChange={(e) => setNewProfName(e.target.value)} placeholder="新建 Profile 名称（如 proj-crm）" className="field w-48 px-2.5 py-1.5 text-xs" />
          <input value={newProfCats} onChange={(e) => setNewProfCats(e.target.value)} placeholder="按分类匹配（逗号分隔，如 engineering/*）" className="field flex-1 px-2.5 py-1.5 text-xs" />
          <button onClick={createProfile} className="btn-primary px-3 py-1.5 text-xs">创建 Profile</button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="panel space-y-3 p-4">
          <h3 className="text-sm font-semibold">一键整包分发</h3>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <select aria-label="选择 Profile" value={selProfile} onChange={(e) => setSelProfile(e.target.value)} className="field px-2.5 py-1.5 text-xs">
              {profiles.map((p) => <option key={p.name} value={p.name}>Profile: {p.name}</option>)}
            </select>
            <select aria-label="选择目标" value={selTarget} onChange={(e) => setSelTarget(e.target.value)} className="field px-2.5 py-1.5 text-xs">
              {targets.length === 0 && <option value="">（尚未登记分发目标）</option>}
              {targets.map((t) => <option key={t.alias} value={t.alias}>目标: {t.alias} ({t.scope})</option>)}
            </select>
          </div>
          <label className="flex items-center gap-2 text-xs">
            <input type="checkbox" checked={localOnly} onChange={(e) => setLocalOnly(e.target.checked)} />
            无痕模式（--local-only，写入 .git/info/exclude，不污染团队 Git）
          </label>
          <div className="flex flex-wrap gap-2">
            <button onClick={deployProfileNow} className="btn-primary inline-flex items-center gap-1 px-3 py-1.5 text-xs" disabled={!selTarget || busy}>
              <Send className="h-3.5 w-3.5" /> {busy ? "部署中..." : "执行直发部署"}
            </button>
            <button onClick={runExportCurated} className="btn-ghost inline-flex items-center gap-1 px-3 py-1.5 text-xs">
              <Package className="h-3.5 w-3.5" /> 导出精选包 (手动复制)
            </button>
            <button
              onClick={() =>
                runWithNotify(
                  async () => {
                    const res = await apiRequest("/api/v1/sync", { method: "POST" });
                    await loadAll();
                    return res;
                  },
                  onNotify,
                  (res) => `同步完成：更新 ${res.synced_count} 项，跳过漂移 ${res.skipped_drifted_count} 项`
                )
              }
              className="btn-ghost inline-flex items-center gap-1 px-3 py-1.5 text-xs"
            >
              <RefreshCw className="h-3.5 w-3.5" /> 同步全部目标
            </button>
          </div>
        </div>

        <div className="panel space-y-3 p-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">分发目标管理（{targets.length}）</h3>
            <button
              onClick={() =>
                runWithNotify(
                  async () => {
                    const res = await apiRequest("/api/v1/targets/init", { method: "POST" });
                    await loadAll();
                    return res;
                  },
                  onNotify,
                  (res) => `已探测全局目录：新增 ${res.added?.length || 0} 个`
                )
              }
              className="btn-ghost px-2.5 py-1 text-[11.5px]"
            >
              探测全局 AI 目录
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            <input value={projAlias} onChange={(e) => setProjAlias(e.target.value)} placeholder="别名（如 my-app）" className="field w-32 px-2.5 py-1.5 text-xs" />
            <input value={projDir} onChange={(e) => setProjDir(e.target.value)} placeholder="项目根目录路径" className="field flex-1 px-2.5 py-1.5 font-mono text-xs" />
            <button onClick={addProjectTarget} className="btn-ghost px-3 py-1.5 text-xs">登记项目</button>
          </div>
          <div className="max-h-32 space-y-1.5 overflow-y-auto text-xs">
            {targets.length === 0 ? (
              <div style={{ color: "var(--ink-muted)" }}>暂无登记目标。</div>
            ) : (
              targets.map((t) => (
                <div key={t.alias} className="panel-muted flex items-center justify-between gap-2 px-2.5 py-1.5">
                  <span className="font-semibold">{t.alias}</span>
                  <span className="flex-1 truncate font-mono text-[11px]" style={{ color: "var(--ink-muted)" }}>{(t.paths || []).join(", ")}</span>
                  <button onClick={() => removeTarget(t.alias)} className="text-[var(--ink-muted)] hover:text-[var(--danger)]" aria-label={`移除目标 ${t.alias}`}>
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      <div className="panel space-y-3 p-4">
        <h3 className="text-sm font-semibold">真实磁盘已安装反查（受管 vs 野生 Skill）</h3>
        <div className="space-y-3">
          {installed.length === 0 ? (
            <div className="text-xs" style={{ color: "var(--ink-muted)" }}>当前暂无外部已安装 Skill。</div>
          ) : (
            installed.map((grp) => (
              <div key={grp.target_alias} className="panel-muted space-y-2 p-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold">{grp.target_alias}</span>
                  <span style={{ color: "var(--ink-muted)" }}>
                    受管 {grp.skill_count} · 野生未纳管 {grp.unmanaged_count} · 实际常驻约 {grp.actual_total_metadata_tokens} tok
                  </span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {(grp.skills || []).map((s: any) => (
                    <span
                      key={s.skill_id}
                      className="inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11.5px]"
                      style={{ borderColor: "var(--border-strong)", background: "var(--surface)" }}
                    >
                      <Badge tone={s.state === "synced" ? "ok" : s.state === "drifted" ? "danger" : "warn"}>
                        {s.skill_id} ({s.state})
                      </Badge>
                      {s.state === "drifted" && (
                        <button
                          onClick={() => openPullBackPreview(s.skill_id, grp.target_alias)}
                          className="inline-flex items-center gap-0.5 px-1 text-[var(--primary)] hover:underline"
                          aria-label={`回流 ${s.skill_id}`}
                        >
                          <GitPullRequest className="h-3 w-3" /> 回流 Diff
                        </button>
                      )}
                      <button
                        onClick={() => handleUndeploy(s.skill_id, grp.target_alias, s.state === "drifted")}
                        className="text-[var(--ink-muted)] hover:text-[var(--danger)]"
                        aria-label={`卸载 ${s.skill_id}`}
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </span>
                  ))}
                  {(grp.unmanaged_skills || []).map((u: any) => (
                    <Badge key={u.name} tone="neutral">野生: {u.name}</Badge>
                  ))}
                </div>
              </div>
            ))
          )}
        </div>

        {pullBackPreview && (
          <div className="panel space-y-2.5 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-sm font-semibold">
                回流差异预览：<code>{pullBackPreview.skill_id}</code> ← <code>{pullBackPreview.target_alias}</code>
              </div>
              <button onClick={() => setPullBackPreview(null)} className="rounded p-1 hover:bg-slate-100 dark:hover:bg-slate-800" aria-label="关闭差异预览">
                <X className="h-4 w-4" />
              </button>
            </div>
            {pullBackPreview.target_path && (
              <div className="font-mono text-[11px]" style={{ color: "var(--ink-muted)" }}>{pullBackPreview.target_path}</div>
            )}
            <DiffViewer diff={pullBackPreview.diff_text} emptyLabel="未检测到文本差异" />
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label className="inline-flex items-center gap-1.5 text-xs">
                <input type="checkbox" checked={syncSiblings} onChange={(e) => setSyncSiblings(e.target.checked)} />
                同步覆盖该目标组下的其他 IDE 副本
              </label>
              <div className="flex gap-2">
                <button onClick={() => setPullBackPreview(null)} className="btn-ghost px-3 py-1.5 text-xs">取消</button>
                <button onClick={applyPullBack} disabled={busy} className="btn-primary px-3 py-1.5 text-xs">
                  {busy ? "回流中..." : "确认回流到 custom/"}
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
