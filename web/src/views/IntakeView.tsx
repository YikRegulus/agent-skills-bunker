import React, { useEffect, useState } from "react";
import { Download, FolderInput, Link2, Plus, RefreshCw, Trash2, Upload } from "lucide-react";
import { apiDownload, apiRequest } from "../api/client";
import { Badge } from "../components/Badge";
import type { CategoriesConfig, JobRecord } from "../types";

interface Props {
  categories: CategoriesConfig | null;
  isAdmin: boolean;
  onChanged: () => void;
  onTrackJob: (job: JobRecord) => void;
  onNotify: (msg: string, tone?: "ok" | "error") => void;
}

export const IntakeView: React.FC<Props> = ({ categories, isAdmin, onChanged, onTrackJob, onNotify }) => {
  const [url, setUrl] = useState("");
  const [npxPkg, setNpxPkg] = useState("");
  const [gitUrl, setGitUrl] = useState("");
  const [gitCandidates, setGitCandidates] = useState<any[]>([]);
  const [gitSelected, setGitSelected] = useState<string[]>([]);

  const [textName, setTextName] = useState("");
  const [textDesc, setTextDesc] = useState("");
  const [textBody, setTextBody] = useState("");
  const [ingestPath, setIngestPath] = useState("");

  const [wish, setWish] = useState<any[]>([]);
  const [wishUrl, setWishUrl] = useState("");
  const [wishNote, setWishNote] = useState("");

  const [registries, setRegistries] = useState<any[]>([]);
  const [regName, setRegName] = useState("");
  const [regSource, setRegSource] = useState("");
  const [regKind, setRegKind] = useState("auto");
  const [bundleProfile, setBundleProfile] = useState("curated-all");

  const loadAux = async () => {
    const [w, r] = await Promise.all([apiRequest("/api/v1/wishlist"), apiRequest("/api/v1/registries")]);
    setWish(w.items || []);
    setRegistries(r.registries || []);
  };

  useEffect(() => {
    loadAux().catch(() => {});
  }, []);

  const submitUrl = async () => {
    if (!url.trim()) return;
    try {
      const job = await apiRequest("/api/v1/intake/url", { method: "POST", body: JSON.stringify({ url: url.trim() }) });
      onTrackJob(job);
      setUrl("");
      onNotify("已提交链接导入任务，后台处理中");
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const submitNpx = async () => {
    if (!npxPkg.trim()) return;
    try {
      const job = await apiRequest("/api/v1/intake/npx", { method: "POST", body: JSON.stringify({ package: npxPkg.trim() }) });
      onTrackJob(job);
      setNpxPkg("");
      onNotify("已提交 npx 包导入任务");
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const scanGitRepo = async () => {
    if (!gitUrl.trim()) return;
    try {
      const res = await apiRequest("/api/v1/intake/git/scan?sync=true", { method: "POST", body: JSON.stringify({ url: gitUrl.trim() }) });
      setGitCandidates(res.skills || []);
      setGitSelected([]);
      onNotify(`扫描完成：发现 ${res.skills?.length || 0} 个候选 Skill`);
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const importGitSelected = async () => {
    if (!gitUrl.trim() || gitSelected.length === 0) return;
    try {
      const job = await apiRequest("/api/v1/intake/git/import", {
        method: "POST",
        body: JSON.stringify({ url: gitUrl.trim(), skills: gitSelected }),
      });
      onTrackJob(job);
      onNotify(`已提交导入 ${gitSelected.length} 个 Skill`);
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const submitText = async () => {
    if (!textBody.trim()) return;
    try {
      const res = await apiRequest("/api/v1/intake/text", {
        method: "POST",
        body: JSON.stringify({ text: textBody, name: textName || undefined, description: textDesc || undefined }),
      });
      setTextName("");
      setTextDesc("");
      setTextBody("");
      onNotify(`已成功收录粘贴内容：${res.id}`);
      onChanged();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const handleZipUpload = async (file: File, endpoint: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (endpoint.includes("upload-zip")) fd.append("import_all", "true");
    try {
      const res = await apiRequest(endpoint, { method: "POST", body: fd });
      onNotify(`导入完成：+${res.imported_count ?? (res.id ? 1 : 0)} 个 Skill`);
      onChanged();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const submitIngest = async () => {
    try {
      const res = await apiRequest("/api/v1/intake/ingest", {
        method: "POST",
        body: JSON.stringify({ from_path: ingestPath.trim() || undefined }),
      });
      onNotify(`收编完成：+${res.imported_count || 0} 个 Skill`);
      onChanged();
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const addWish = async () => {
    if (!wishUrl.trim()) return;
    try {
      await apiRequest("/api/v1/wishlist", { method: "POST", body: JSON.stringify({ url: wishUrl.trim(), note: wishNote }) });
      setWishUrl("");
      setWishNote("");
      await loadAux();
      onNotify("已加入待调研收藏夹");
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const addRegistry = async () => {
    if (!regName.trim() || !regSource.trim()) return;
    try {
      await apiRequest("/api/v1/registries", {
        method: "POST",
        body: JSON.stringify({ name: regName.trim(), source: regSource.trim(), kind: regKind }),
      });
      setRegName("");
      setRegSource("");
      await loadAux();
      onNotify("已添加企业中央源");
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  const syncRegistry = async (name?: string) => {
    try {
      const job = await apiRequest(`/api/v1/registries/sync${name ? `?name=${encodeURIComponent(name)}` : ""}`, {
        method: "POST",
      });
      onTrackJob(job);
      onNotify("已触发企业中央源同步");
    } catch (e: any) {
      onNotify(e.message, "error");
    }
  };

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* URL / NPX / ZIP */}
        <div className="panel space-y-4 p-4">
          <h3 className="text-sm font-semibold">多通道快速入库</h3>
          {!isAdmin && (
            <div className="text-xs" style={{ color: "var(--warn)" }}>
              当前为成员只读模式：可直接向下方「待调研收藏夹」提报候选链接，由管理员统一审计入库。
            </div>
          )}
          <div className="space-y-1.5">
            <label className="text-xs font-medium">GitHub 链接（仓库 / tree / blob / raw）</label>
            <div className="flex gap-2">
              <input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://github.com/org/repo/tree/main/skills/foo" className="field flex-1 px-3 py-1.5" disabled={!isAdmin} />
              <button onClick={submitUrl} className="btn-primary inline-flex items-center gap-1 px-3 py-1.5 text-xs" disabled={!isAdmin}>
                <Link2 className="h-3.5 w-3.5" /> 导入
              </button>
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-medium">skills.sh 包名（npx）</label>
            <div className="flex gap-2">
              <input value={npxPkg} onChange={(e) => setNpxPkg(e.target.value)} placeholder="anthropics/skills@frontend-design" className="field flex-1 px-3 py-1.5" disabled={!isAdmin} />
              <button onClick={submitNpx} className="btn-primary px-3 py-1.5 text-xs" disabled={!isAdmin}>拉取</button>
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-medium">上传本地 Skill 压缩包（.zip）</label>
            <label className="panel-muted flex cursor-pointer items-center justify-center gap-2 border-dashed px-4 py-5 text-xs hover:border-[var(--primary)]">
              <Upload className="h-4 w-4" />
              <span>点击选择或拖入 .zip 压缩包（自动解压体检）</span>
              <input
                type="file"
                accept=".zip"
                className="hidden"
                disabled={!isAdmin}
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) handleZipUpload(f, "/api/v1/intake/upload-zip");
                }}
              />
            </label>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-medium">逆向收编本地目录（留空则收编 .agents/skills/）</label>
            <div className="flex gap-2">
              <input value={ingestPath} onChange={(e) => setIngestPath(e.target.value)} placeholder="如：C:\Users\me\.claude\skills" className="field flex-1 px-3 py-1.5" disabled={!isAdmin} />
              <button onClick={submitIngest} className="btn-ghost inline-flex items-center gap-1 px-3 py-1.5 text-xs" disabled={!isAdmin}>
                <FolderInput className="h-3.5 w-3.5" /> 收编
              </button>
            </div>
          </div>
        </div>

        {/* Paste text */}
        <div className="panel space-y-3 p-4">
          <h3 className="text-sm font-semibold">直接粘贴 Prompt / 文章沉淀为 Skill</h3>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <input value={textName} onChange={(e) => setTextName(e.target.value)} placeholder="技能名称（slug，可选）" className="field px-3 py-1.5" disabled={!isAdmin} />
            <input value={textDesc} onChange={(e) => setTextDesc(e.target.value)} placeholder="一句话触发描述（可选）" className="field px-3 py-1.5" disabled={!isAdmin} />
          </div>
          <textarea
            value={textBody}
            onChange={(e) => setTextBody(e.target.value)}
            placeholder="把微信/博客/内部文档里看到的优秀 Prompt 或规范正文粘贴在这里，系统将自动补齐 SKILL.md Frontmatter 并完成安全审计..."
            className="field h-44 w-full p-3 text-xs"
            disabled={!isAdmin}
          />
          <div className="flex justify-end">
            <button onClick={submitText} className="btn-primary px-4 py-1.5 text-xs" disabled={!isAdmin}>收录入冷库</button>
          </div>
        </div>
      </div>

      {/* Git repo scan */}
      <div className="panel space-y-3 p-4">
        <h3 className="text-sm font-semibold">Git 合集仓库扫描挑选（80/20 快筛）</h3>
        <div className="flex flex-wrap gap-2">
          <input value={gitUrl} onChange={(e) => setGitUrl(e.target.value)} placeholder="https://github.com/anthropics/skills" className="field min-w-[260px] flex-1 px-3 py-1.5" disabled={!isAdmin} />
          <button onClick={scanGitRepo} className="btn-ghost px-3 py-1.5 text-xs" disabled={!isAdmin}>扫描仓库</button>
          {gitSelected.length > 0 && (
            <button onClick={importGitSelected} className="btn-primary px-3 py-1.5 text-xs" disabled={!isAdmin}>
              导入已选 ({gitSelected.length})
            </button>
          )}
        </div>
        {gitCandidates.length > 0 && (
          <div className="grid grid-cols-1 gap-2 md:grid-cols-2 lg:grid-cols-3">
            {gitCandidates.map((c: any) => {
              const name = c.name || c.path;
              const checked = gitSelected.includes(name);
              return (
                <label key={name} className="panel-muted flex cursor-pointer items-start gap-2 p-2.5 text-xs">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() =>
                      setGitSelected((prev) => (prev.includes(name) ? prev.filter((x) => x !== name) : [...prev, name]))
                    }
                  />
                  <div className="min-w-0">
                    <div className="font-semibold">{name}</div>
                    <div className="line-clamp-2" style={{ color: "var(--ink-muted)" }}>{c.description}</div>
                  </div>
                </label>
              );
            })}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Enterprise Team Registry & Air-Gapped Bundle */}
        <div className="panel space-y-3 p-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">企业中央源（Team Registry）与内网离线包</h3>
            {isAdmin && registries.length > 0 && (
              <button onClick={() => syncRegistry()} className="btn-ghost inline-flex items-center gap-1 px-2.5 py-1 text-xs">
                <RefreshCw className="h-3.5 w-3.5" /> 全部同步
              </button>
            )}
          </div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-[120px_1fr_90px_auto]">
            <input value={regName} onChange={(e) => setRegName(e.target.value)} placeholder="源名称" className="field px-2.5 py-1.5 text-xs" disabled={!isAdmin} />
            <input value={regSource} onChange={(e) => setRegSource(e.target.value)} placeholder="共享 vault 路径 / 私有 Git / bundle URL" className="field px-2.5 py-1.5 text-xs" disabled={!isAdmin} />
            <select value={regKind} onChange={(e) => setRegKind(e.target.value)} className="field px-2 py-1.5 text-xs" disabled={!isAdmin}>
              <option value="auto">自动</option>
              <option value="local_vault">中央Vault</option>
              <option value="git">Git仓库</option>
              <option value="bundle">离线包</option>
            </select>
            <button onClick={addRegistry} className="btn-primary px-2.5 py-1.5 text-xs" disabled={!isAdmin}>订阅</button>
          </div>
          <div className="space-y-1.5">
            {registries.length === 0 ? (
              <div className="text-xs" style={{ color: "var(--ink-muted)" }}>暂未订阅企业中央源。</div>
            ) : (
              registries.map((r) => (
                <div key={r.name} className="panel-muted flex items-center justify-between gap-2 px-3 py-2 text-xs">
                  <div className="min-w-0">
                    <span className="font-semibold">{r.name}</span> <Badge tone="primary">{r.kind}</Badge>
                    <div className="truncate" style={{ color: "var(--ink-muted)" }}>{r.source}</div>
                  </div>
                  {isAdmin && (
                    <div className="flex gap-1">
                      <button className="btn-ghost px-2 py-1 text-xs" onClick={() => syncRegistry(r.name)}>同步</button>
                      <button
                        className="btn-danger px-2 py-1 text-xs"
                        onClick={async () => {
                          await apiRequest(`/api/v1/registries/${r.name}`, { method: "DELETE" });
                          await loadAux();
                        }}
                      >
                        移除
                      </button>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 border-t pt-3" style={{ borderColor: "var(--border)" }}>
            <input value={bundleProfile} onChange={(e) => setBundleProfile(e.target.value)} className="field w-40 px-2.5 py-1.5 text-xs" placeholder="Profile 名" />
            <button
              onClick={() => apiDownload("/api/v1/bundle/export", { profile_name: bundleProfile }, `bunker-bundle-${bundleProfile}.zip`).then(() => onNotify("已导出内网离线分发包")).catch((e) => onNotify(e.message, "error"))}
              className="btn-ghost inline-flex items-center gap-1 px-3 py-1.5 text-xs"
            >
              <Download className="h-3.5 w-3.5" /> 导出离线包 (.zip)
            </button>
            <label className="btn-primary inline-flex cursor-pointer items-center gap-1 px-3 py-1.5 text-xs">
              <Upload className="h-3.5 w-3.5" /> 导入离线包
              <input
                type="file"
                accept=".zip"
                className="hidden"
                disabled={!isAdmin}
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) handleZipUpload(f, "/api/v1/bundle/import");
                }}
              />
            </label>
          </div>
        </div>

        {/* Wishlist */}
        <div className="panel space-y-3 p-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">待调研收藏夹（Wishlist · 全员可提报）</h3>
            {isAdmin && wish.length > 0 && (
              <button
                onClick={async () => {
                  const job = await apiRequest("/api/v1/wishlist/import-all", { method: "POST" });
                  onTrackJob(job);
                  onNotify("已提交批量导入收藏夹任务");
                }}
                className="btn-primary px-2.5 py-1 text-xs"
              >
                全部导入
              </button>
            )}
          </div>
          <div className="flex gap-2">
            <input value={wishUrl} onChange={(e) => setWishUrl(e.target.value)} placeholder="粘贴推荐 URL 或包名" className="field flex-1 px-2.5 py-1.5 text-xs" />
            <input value={wishNote} onChange={(e) => setWishNote(e.target.value)} placeholder="提报理由" className="field w-32 px-2.5 py-1.5 text-xs" />
            <button onClick={addWish} className="btn-ghost inline-flex items-center gap-1 px-2.5 py-1.5 text-xs">
              <Plus className="h-3.5 w-3.5" /> 添加
            </button>
          </div>
          <div className="space-y-1.5">
            {wish.length === 0 ? (
              <div className="text-xs" style={{ color: "var(--ink-muted)" }}>收藏夹为空。</div>
            ) : (
              wish.map((item, idx) => (
                <div key={idx} className="panel-muted flex items-center justify-between gap-2 px-3 py-2 text-xs">
                  <div className="min-w-0">
                    <div className="truncate font-mono">{item.url}</div>
                    {item.note && <div style={{ color: "var(--ink-muted)" }}>{item.note}</div>}
                  </div>
                  {isAdmin && (
                    <button
                      onClick={async () => {
                        await apiRequest(`/api/v1/wishlist/${idx + 1}`, { method: "DELETE" });
                        await loadAux();
                      }}
                      className="text-[var(--danger)]"
                      aria-label="删除收藏"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
