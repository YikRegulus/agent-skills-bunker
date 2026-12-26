import React, { useEffect, useState } from "react";
import { Download, FolderInput, Plus, Upload } from "lucide-react";
import { apiDownload, apiRequest, runWithNotify } from "../api/client";
import { Badge } from "../components/Badge";
import type { JobRecord } from "../types";

interface Props {
  onChanged: () => void;
  onTrackJob: (job: JobRecord) => void;
  onNotify: (msg: string, tone?: "ok" | "error") => void;
}

export const IntakeView: React.FC<Props> = ({ onChanged, onTrackJob, onNotify }) => {
  const [source, setSource] = useState("");
  const [gitCandidates, setGitCandidates] = useState<any[]>([]);
  const [gitSelected, setGitSelected] = useState<string[]>([]);
  const [scanning, setScanning] = useState(false);

  const [textName, setTextName] = useState("");
  const [textDesc, setTextDesc] = useState("");
  const [textBody, setTextBody] = useState("");
  const [ingestPath, setIngestPath] = useState("");

  const [profiles, setProfiles] = useState<string[]>(["curated-all"]);
  const [bundleProfile, setBundleProfile] = useState("curated-all");

  useEffect(() => {
    apiRequest<{ profiles: { name: string }[] }>("/api/v1/profiles")
      .then((res) => {
        const names = (res.profiles || []).map((p) => p.name);
        if (names.length > 0) {
          setProfiles(names);
          setBundleProfile((cur) => (names.includes(cur) ? cur : names[0]));
        }
      })
      .catch(() => {});
  }, []);

  const submitUnifiedAdd = () => {
    const val = source.trim();
    if (!val) return;
    return runWithNotify(
      async () => {
        const job = await apiRequest("/api/v1/intake/add", {
          method: "POST",
          body: JSON.stringify({ source: val }),
        });
        onTrackJob(job);
        setSource("");
      },
      onNotify,
      "已提交智能收录任务，后台处理中"
    );
  };

  const scanRepo = async () => {
    const val = source.trim();
    if (!val) return;
    setScanning(true);
    try {
      const res = await runWithNotify(
        () => apiRequest("/api/v1/intake/git/scan?sync=true", { method: "POST", body: JSON.stringify({ url: val }) }),
        onNotify,
        (d) => `扫描完成：发现 ${d.candidates?.length || 0} 个候选 Skill`
      );
      if (res) {
        setGitCandidates(res.candidates || []);
        setGitSelected([]);
      }
    } finally {
      setScanning(false);
    }
  };

  const importGitSelected = () => {
    if (!source.trim() || gitSelected.length === 0) return;
    return runWithNotify(
      async () => {
        const job = await apiRequest("/api/v1/intake/git/import", {
          method: "POST",
          body: JSON.stringify({ url: source.trim(), skills: gitSelected }),
        });
        onTrackJob(job);
        setGitSelected([]);
      },
      onNotify,
      `已提交导入 ${gitSelected.length} 个 Skill`
    );
  };

  const submitText = () => {
    if (!textBody.trim()) return;
    return runWithNotify(
      async () => {
        const res = await apiRequest("/api/v1/intake/text", {
          method: "POST",
          body: JSON.stringify({ text: textBody, name: textName || undefined, description: textDesc || undefined }),
        });
        setTextName("");
        setTextDesc("");
        setTextBody("");
        onChanged();
        return res.id;
      },
      onNotify,
      (id) => `已成功收录粘贴内容：${id}`
    );
  };

  const handleZipUpload = (file: File, endpoint: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (endpoint.includes("upload-zip")) fd.append("import_all", "true");
    return runWithNotify(
      async () => {
        const res = await apiRequest(endpoint, { method: "POST", body: fd });
        onChanged();
        return res;
      },
      onNotify,
      (res) => {
        const added = res.imported_count ?? (res.id ? 1 : 0);
        const skipped = Array.isArray(res.skipped) ? res.skipped.length : Array.isArray(res.skipped_duplicates) ? res.skipped_duplicates.length : 0;
        return `导入完成：+${added} 个 Skill${skipped > 0 ? `，跳过 ${skipped} 个` : ""}`;
      }
    );
  };

  const submitIngest = () =>
    runWithNotify(
      async () => {
        const res = await apiRequest("/api/v1/intake/ingest", {
          method: "POST",
          body: JSON.stringify({ from_path: ingestPath.trim() || undefined }),
        });
        onChanged();
        return res.imported_count || 0;
      },
      onNotify,
      (cnt) => `收编完成：+${cnt} 个 Skill`
    );

  return (
    <div className="space-y-4">
      <div className="panel space-y-3 p-4">
        <h3 className="text-sm font-semibold">万能智能收录（自动识别 GitHub / GitLab / Gitee / skills.sh / npx）</h3>
        <div className="flex flex-wrap gap-2">
          <input
            value={source}
            onChange={(e) => setSource(e.target.value)}
            placeholder="https://skills.sh/org/repo/skill 或 Git 仓库 URL 或 owner/repo@skill"
            className="field min-w-[260px] flex-1 px-3 py-2 text-sm"
          />
          <button onClick={submitUnifiedAdd} className="btn-primary inline-flex items-center gap-1 px-4 py-2 text-xs">
            <Plus className="h-3.5 w-3.5" /> 直接收录
          </button>
          <button onClick={scanRepo} disabled={scanning} className="btn-ghost px-3 py-2 text-xs">
            {scanning ? "扫描中..." : "先扫描合集仓库"}
          </button>
          {gitSelected.length > 0 && (
            <button onClick={importGitSelected} className="btn-primary px-3 py-2 text-xs">
              导入已选 ({gitSelected.length})
            </button>
          )}
        </div>
        {gitCandidates.length > 0 && (
          <div className="grid grid-cols-1 gap-2 pt-2 md:grid-cols-2 lg:grid-cols-3">
            {gitCandidates.map((c: any) => {
              const name = c.name || c.subpath;
              const checked = gitSelected.includes(name);
              const risk = c.risk_level || "low";
              return (
                <label key={`${name}-${c.subpath || ""}`} className="panel-muted flex cursor-pointer items-start gap-2 p-2.5 text-xs">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() =>
                      setGitSelected((prev) => (prev.includes(name) ? prev.filter((x) => x !== name) : [...prev, name]))
                    }
                  />
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center justify-between gap-1">
                      <span className="truncate font-semibold">{name}</span>
                      <Badge tone={risk === "high" ? "danger" : risk === "medium" ? "warn" : "ok"}>{risk}</Badge>
                    </div>
                    <div className="line-clamp-2" style={{ color: "var(--ink-muted)" }}>{c.description}</div>
                    <div className="flex flex-wrap gap-1 text-[11px]" style={{ color: "var(--ink-muted)" }}>
                      <span>{c.metadata_tokens || 0} tok</span>
                      {c.duplicate_of && <Badge tone="warn">重复:{c.duplicate_of}</Badge>}
                    </div>
                  </div>
                </label>
              );
            })}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="panel space-y-4 p-4">
          <h3 className="text-sm font-semibold">本地 ZIP / 目录收编 / 企业离线包</h3>
          <label className="panel-muted flex cursor-pointer items-center justify-center gap-2 border-dashed px-4 py-5 text-xs hover:border-[var(--primary)]">
            <Upload className="h-4 w-4" />
            <span>点击选择 Skill 压缩包（.zip）自动解压体检</span>
            <input
              type="file"
              accept=".zip"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                e.target.value = "";
                if (f) handleZipUpload(f, "/api/v1/intake/upload-zip");
              }}
            />
          </label>

          <div className="space-y-1.5">
            <label className="text-xs font-medium">逆向收编本地目录（留空则扫描 .agents/skills/ 未纳管野生 Skill）</label>
            <div className="flex gap-2">
              <input value={ingestPath} onChange={(e) => setIngestPath(e.target.value)} placeholder="如：C:\Users\me\.claude\skills" className="field flex-1 px-3 py-1.5 text-xs" />
              <button onClick={submitIngest} className="btn-ghost inline-flex items-center gap-1 px-3 py-1.5 text-xs">
                <FolderInput className="h-3.5 w-3.5" /> 收编
              </button>
            </div>
          </div>

          <div className="space-y-2 border-t pt-3" style={{ borderColor: "var(--border)" }}>
            <div className="text-xs font-semibold">企业内网离线分发包（.zip）</div>
            <div className="flex flex-wrap items-center gap-2">
              <select aria-label="选择导出 Profile" value={bundleProfile} onChange={(e) => setBundleProfile(e.target.value)} className="field w-44 px-2.5 py-1.5 text-xs">
                {profiles.map((p) => <option key={p} value={p}>{p}</option>)}
              </select>
              <button
                onClick={() =>
                  apiDownload("/api/v1/bundle/export", { profile_name: bundleProfile }, `bunker-bundle-${bundleProfile}.zip`)
                    .then(() => onNotify("已导出内网离线分发包"))
                    .catch((e) => onNotify(e.message, "error"))
                }
                className="btn-ghost inline-flex items-center gap-1 px-3 py-1.5 text-xs"
              >
                <Download className="h-3.5 w-3.5" /> 导出离线包
              </button>
              <label className="btn-primary inline-flex cursor-pointer items-center gap-1 px-3 py-1.5 text-xs">
                <Upload className="h-3.5 w-3.5" /> 导入离线包
                <input
                  type="file"
                  accept=".zip"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    e.target.value = "";
                    if (f) handleZipUpload(f, "/api/v1/bundle/import");
                  }}
                />
              </label>
            </div>
          </div>
        </div>

        <div className="panel space-y-3 p-4">
          <h3 className="text-sm font-semibold">直接粘贴 Prompt / 文章沉淀为 Skill</h3>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <input value={textName} onChange={(e) => setTextName(e.target.value)} placeholder="技能名称（slug，可选）" className="field px-3 py-1.5 text-xs" />
            <input value={textDesc} onChange={(e) => setTextDesc(e.target.value)} placeholder="一句话触发描述（可选）" className="field px-3 py-1.5 text-xs" />
          </div>
          <textarea
            value={textBody}
            onChange={(e) => setTextBody(e.target.value)}
            placeholder="把优秀 Prompt 或规范正文粘贴在这里，系统将自动补齐 SKILL.md Frontmatter 并完成安全审计..."
            className="field h-48 w-full p-3 text-xs"
          />
          <div className="flex justify-end">
            <button onClick={submitText} className="btn-primary px-4 py-1.5 text-xs">收录入冷库</button>
          </div>
        </div>
      </div>
    </div>
  );
};
