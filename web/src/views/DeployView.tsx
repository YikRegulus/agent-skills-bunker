import React, { useEffect, useState } from "react";
import { CheckCircle2, Lock, RefreshCw, Send, ShieldCheck } from "lucide-react";
import { apiRequest } from "../api/client";
import { Badge } from "../components/Badge";

interface Props {
  isAdmin: boolean;
  onNotify: (msg: string, tone?: "ok" | "error") => void;
}

export const DeployView: React.FC<Props> = ({ isAdmin, onNotify }) => {
  const [profiles, setProfiles] = useState<any[]>([]);
  const [targets, setTargets] = useState<any[]>([]);
  const [installed, setInstalled] = useState<any[]>([]);
  const [checkRes, setCheckRes] = useState<any>(null);
  const [lockStatus, setLockStatus] = useState<any>(null);

  const [newProfName, setNewProfName] = useState("");
  const [newProfCats, setNewProfCats] = useState("");
  const [selProfile, setSelProfile] = useState("");
  const [selTarget, setSelTarget] = useState("");
  const [localOnly, setLocalOnly] = useState(true);

  const [projAlias, setProjAlias] = useState("");
  const [projDir, setProjDir] = useState("");

  const loadAll = async () => {
    const [p, t, ins] = await Promise.all([
      apiRequest("/api/v1/profiles"),
      apiRequest("/api/v1/targets"),
      apiRequest("/api/v1/installed"),
    ]);
    setProfiles(p.profiles || []);
    setTargets(t.targets || []);
    setInstalled(ins.targets || []);
    if (!selProfile && p.profiles?.length) setSelProfile(p.profiles[0].name);
    if (!selTarget && t.targets?.length) setSelTarget(t.targets[0].alias);
  };

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  const initEnterpriseProfiles = async () => {
    try {
      const res = await apiRequest("/api/v1/profiles/init-enterprise", { method: "POST" });
      onNotify(`已启用企业岗位蓝图：新增 ${res.added?.length || 0} 个 Profile`);
      await loadAll();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const createProfile = async () => {
    if (!newProfName.trim()) return;
    try {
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
      onNotify("已创建 Profile");
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const checkSelectedProfile = async (name: string) => {
    try {
      const res = await apiRequest(`/api/v1/profiles/${name}/check`);
      setCheckRes(res);
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const deployProfileNow = async () => {
    if (!selProfile || !selTarget) return;
    try {
      const res = await apiRequest("/api/v1/deploy-profile", {
        method: "POST",
        body: JSON.stringify({ profile_name: selProfile, target_alias: selTarget, local_only: localOnly }),
      });
      onNotify(`已部署 ${res.profile}（${res.deployed_skills} 个 Skill）→ ${res.target_alias}`);
      await loadAll();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const addProjectTarget = async () => {
    if (!projAlias.trim() || !projDir.trim()) return;
    try {
      await apiRequest("/api/v1/targets/project", {
        method: "POST",
        body: JSON.stringify({ alias: projAlias.trim(), project_dir: projDir.trim() }),
      });
      setProjAlias("");
      setProjDir("");
      await loadAll();
      onNotify("已登记项目目标");
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  return (
    <div className="space-y-4">
      {/* Profiles & enterprise role blueprints */}
      <div className="panel space-y-3 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold">Profile 组合包与企业全岗位蓝图</h3>
          {isAdmin && (
            <button onClick={initEnterpriseProfiles} className="btn-ghost px-3 py-1 text-xs">
              一键启用 5 大企业岗位蓝图
            </button>
          )}
        </div>
        <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2 lg:grid-cols-3">
          {profiles.map((p) => (
            <div key={p.name} className="panel-muted flex flex-col gap-2 p-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold">{p.name}</span>
                <Badge tone="primary">{p.skill_count} 个</Badge>
              </div>
              <p style={{ color: "var(--ink-muted)" }}>{p.description}</p>
              <div className="mt-auto flex gap-2">
                <button className="btn-ghost px-2 py-1 text-[11.5px]" onClick={() => checkSelectedProfile(p.name)}>
                  预算/冲突体检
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

        {isAdmin && (
          <div className="flex flex-wrap gap-2 border-t pt-3" style={{ borderColor: "var(--border)" }}>
            <input value={newProfName} onChange={(e) => setNewProfName(e.target.value)} placeholder="新建 Profile 名称（如 proj-crm）" className="field w-48 px-2.5 py-1.5 text-xs" />
            <input value={newProfCats} onChange={(e) => setNewProfCats(e.target.value)} placeholder="按分类匹配（逗号分隔，如 engineering/*）" className="field flex-1 px-2.5 py-1.5 text-xs" />
            <button onClick={createProfile} className="btn-primary px-3 py-1.5 text-xs">创建 Profile</button>
          </div>
        )}
      </div>

      {/* Deploy controls + Lockfile */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="panel space-y-3 p-4">
          <h3 className="text-sm font-semibold">一键整包分发</h3>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <select value={selProfile} onChange={(e) => setSelProfile(e.target.value)} className="field px-2.5 py-1.5 text-xs">
              {profiles.map((p) => <option key={p.name} value={p.name}>Profile: {p.name}</option>)}
            </select>
            <select value={selTarget} onChange={(e) => setSelTarget(e.target.value)} className="field px-2.5 py-1.5 text-xs">
              {targets.map((t) => <option key={t.alias} value={t.alias}>目标: {t.alias} ({t.scope})</option>)}
            </select>
          </div>
          <label className="flex items-center gap-2 text-xs">
            <input type="checkbox" checked={localOnly} onChange={(e) => setLocalOnly(e.target.checked)} />
            无痕模式（--local-only，写入 .git/info/exclude，不污染团队 Git）
          </label>
          {isAdmin && (
            <div className="flex flex-wrap gap-2">
              <button onClick={deployProfileNow} className="btn-primary inline-flex items-center gap-1 px-3 py-1.5 text-xs">
                <Send className="h-3.5 w-3.5" /> 执行部署
              </button>
              <button
                onClick={async () => {
                  const res = await apiRequest("/api/v1/sync", { method: "POST" });
                  onNotify(`同步完成：更新 ${res.synced_count} 项，跳过漂移 ${res.skipped_drifted_count} 项`);
                  await loadAll();
                }}
                className="btn-ghost inline-flex items-center gap-1 px-3 py-1.5 text-xs"
              >
                <RefreshCw className="h-3.5 w-3.5" /> 同步全部目标
              </button>
            </div>
          )}

          <div className="border-t pt-3 space-y-2" style={{ borderColor: "var(--border)" }}>
            <div className="text-xs font-semibold">登记项目分发目标</div>
            <div className="flex flex-wrap gap-2">
              <input value={projAlias} onChange={(e) => setProjAlias(e.target.value)} placeholder="别名（如 my-app）" className="field w-32 px-2.5 py-1.5 text-xs" disabled={!isAdmin} />
              <input value={projDir} onChange={(e) => setProjDir(e.target.value)} placeholder="项目根目录路径" className="field flex-1 px-2.5 py-1.5 text-xs font-mono" disabled={!isAdmin} />
              <button onClick={addProjectTarget} className="btn-ghost px-3 py-1.5 text-xs" disabled={!isAdmin}>添加</button>
            </div>
          </div>
        </div>

        <div className="panel space-y-3 p-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">确定性锁文件（bunker.lock.json）</h3>
            <Lock className="h-4 w-4" style={{ color: "var(--primary)" }} />
          </div>
          <p className="text-xs" style={{ color: "var(--ink-secondary)" }}>
            锁定每个 Skill 的变体、目录 SHA-256 哈希与企业批准状态，确保全团队研发与 CI 环境严格可复现。
          </p>
          <div className="flex gap-2">
            {isAdmin && (
              <button
                onClick={async () => {
                  const res = await apiRequest("/api/v1/lock/generate", { method: "POST" });
                  onNotify(`已生成 lockfile（锁定 ${res.skill_count} 个 Skill）`);
                }}
                className="btn-primary px-3 py-1.5 text-xs"
              >
                生成 / 更新 Lockfile
              </button>
            )}
            <button
              onClick={async () => {
                try {
                  const res = await apiRequest("/api/v1/lock/verify");
                  setLockStatus(res);
                } catch (e: any) {
                  onNotify(e.message, "error");
                }
              }}
              className="btn-ghost inline-flex items-center gap-1 px-3 py-1.5 text-xs"
            >
              <ShieldCheck className="h-3.5 w-3.5" /> 核验一致性
            </button>
          </div>
          {lockStatus && (
            <div className="panel-muted p-3 text-xs">
              <Badge tone={lockStatus.ok ? "ok" : "danger"}>
                <CheckCircle2 className="h-3 w-3" /> {lockStatus.ok ? "完全一致" : "检测到漂移/缺失"}
              </Badge>
              <div className="mt-1.5">匹配 {lockStatus.matched?.length || 0} · 漂移 {lockStatus.mismatched?.length || 0} · 缺失 {lockStatus.missing?.length || 0} · 新增 {lockStatus.extra?.length || 0}</div>
            </div>
          )}
        </div>
      </div>

      {/* Real-disk installed reverse lookup */}
      <div className="panel space-y-3 p-4">
        <h3 className="text-sm font-semibold">真实磁盘已安装反查（受管 vs 野生 Skill）</h3>
        <div className="space-y-3">
          {installed.map((grp) => (
            <div key={grp.target_alias} className="panel-muted space-y-2 p-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold">{grp.target_alias}</span>
                <span style={{ color: "var(--ink-muted)" }}>
                  受管 {grp.skill_count} · 野生未纳管 {grp.unmanaged_count} · 实际常驻约 {grp.actual_total_metadata_tokens} tok
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(grp.skills || []).map((s: any) => (
                  <Badge key={s.skill_id} tone={s.state === "synced" ? "ok" : "warn"}>
                    {s.skill_id} ({s.state})
                  </Badge>
                ))}
                {(grp.unmanaged_skills || []).map((u: any) => (
                  <Badge key={u.name} tone="neutral">野生: {u.name}</Badge>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
