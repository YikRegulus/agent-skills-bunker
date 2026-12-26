import React, { useCallback, useEffect, useState } from "react";
import {
  Boxes,
  Compass,
  Download,
  GitCompare,
  Layers,
  Moon,
  RefreshCw,
  Shield,
  Sun,
} from "lucide-react";
import {
  apiDownload,
  apiRequest,
  getErrorMessage,
  watchJob,
} from "./api/client";
import { Badge } from "./components/Badge";
import type { CategoriesConfig, JobRecord, SessionInfo, SkillMeta } from "./types";
import { CompareView } from "./views/CompareView";
import { DeployView } from "./views/DeployView";
import { IntakeView } from "./views/IntakeView";
import { OpsView } from "./views/OpsView";
import { RecommendView } from "./views/RecommendView";
import { SkillDetailDrawer } from "./views/SkillDetailDrawer";
import { VaultView } from "./views/VaultView";

type NavKey = "vault" | "intake" | "compare" | "recommend" | "deploy" | "ops";

export const App: React.FC = () => {
  const [nav, setNav] = useState<NavKey>("vault");
  const [dark, setDark] = useState(() => localStorage.getItem("skill-bunker-theme") === "dark");
  const [session, setSession] = useState<SessionInfo | null>(null);
  const [skills, setSkills] = useState<SkillMeta[]>([]);
  const [categories, setCategories] = useState<CategoriesConfig | null>(null);
  const [detailSkillId, setDetailSkillId] = useState<string | null>(null);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [toast, setToast] = useState<{ msg: string; tone: "ok" | "error" } | null>(null);
  const [bootError, setBootError] = useState("");

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("skill-bunker-theme", dark ? "dark" : "light");
  }, [dark]);

  const notify = useCallback((msg: string, tone: "ok" | "error" = "ok") => {
    setToast({ msg, tone });
    setTimeout(() => setToast((cur) => (cur?.msg === msg ? null : cur)), 3600);
  }, []);

  const loadData = useCallback(async () => {
    const [ses, sk, cat] = await Promise.all([
      apiRequest<SessionInfo>("/api/v1/auth/session"),
      apiRequest<{ skills: SkillMeta[] }>("/api/v1/skills"),
      apiRequest<CategoriesConfig>("/api/v1/categories"),
    ]);
    setSession(ses);
    setSkills(sk.skills || []);
    setCategories(cat);
  }, []);

  useEffect(() => {
    const init = async () => {
      try {
        const params = new URLSearchParams(window.location.search);
        const qTok = params.get("token");
        if (qTok) {
          await apiRequest("/api/v1/auth/exchange", {
            method: "POST",
            body: JSON.stringify({ token: qTok }),
          });
          params.delete("token");
          const cleanUrl = window.location.pathname + (params.toString() ? `?${params.toString()}` : "");
          window.history.replaceState({}, "", cleanUrl);
        }
        await loadData();
      } catch (err) {
        setBootError(getErrorMessage(err) || "无法连接到 agent-skills-bunker 后端服务");
      }
    };
    init();
  }, [loadData]);

  const trackJob = useCallback(
    (job: JobRecord) => {
      setJobs((prev) => [job, ...prev.slice(0, 9)]);
      watchJob(
        job.job_id,
        (updated) => setJobs((prev) => prev.map((j) => (j.job_id === updated.job_id ? updated : j))),
        (done) => {
          if (done.status === "succeeded") {
            if (done.kind === "check_updates" && done.result) {
              const cnt = done.result.updates_count || 0;
              const ids = (done.result.updates || []).map((u: any) => u.id).join(", ");
              notify(cnt > 0 ? `发现 ${cnt} 个上游更新：${ids}` : `已检查 ${done.result.checked_count || 0} 个技能，全部已是最新`);
            } else {
              notify(`任务完成：${done.label}`);
            }
            loadData().catch(() => {});
          } else {
            notify(`任务失败：${done.error || done.label}`, "error");
          }
        }
      );
    },
    [loadData, notify]
  );

  const activeJobs = jobs.filter((j) => j.status === "queued" || j.status === "running");

  const navItems: { key: NavKey; label: string; icon: React.ReactNode }[] = [
    { key: "vault", label: "技能冷库", icon: <Boxes className="h-4 w-4" /> },
    { key: "intake", label: "收录中心", icon: <Download className="h-4 w-4" /> },
    { key: "compare", label: "同类横评", icon: <GitCompare className="h-4 w-4" /> },
    { key: "recommend", label: "推荐与配装", icon: <Compass className="h-4 w-4" /> },
    { key: "deploy", label: "Profile与分发", icon: <Layers className="h-4 w-4" /> },
    { key: "ops", label: "治理与设置", icon: <Shield className="h-4 w-4" /> },
  ];

  if (bootError) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <div className="panel max-w-md space-y-3 p-6 text-center">
          <h1 className="text-lg font-bold">无法连接工作台</h1>
          <p className="text-sm" style={{ color: "var(--ink-secondary)" }}>{bootError}</p>
          <p className="text-xs" style={{ color: "var(--ink-muted)" }}>
            请通过 <code>python skill_bunker.py web</code> 启动并从终端输出的地址访问。
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      {/* Left Navigation Rail */}
      <aside
        className="flex w-full shrink-0 flex-col border-b md:w-56 md:border-r md:border-b-0"
        style={{ background: "var(--surface)", borderColor: "var(--border)" }}
      >
        <div className="border-b px-4 py-4" style={{ borderColor: "var(--border)" }}>
          <div className="text-[15px] font-bold tracking-tight">Agent Skills 调度台</div>
          <div className="mt-1 flex items-center gap-1.5 text-[11.5px]" style={{ color: "var(--ink-muted)" }}>
            <Badge tone="neutral">单机本地模式</Badge>
          </div>
        </div>

        <nav className="flex flex-row gap-1 overflow-x-auto p-2 md:flex-1 md:flex-col">
          {navItems.map((item) => {
            const active = nav === item.key;
            return (
              <button
                key={item.key}
                onClick={() => setNav(item.key)}
                className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm font-medium whitespace-nowrap transition-colors"
                style={
                  active
                    ? { background: "var(--primary-soft)", color: "var(--primary)" }
                    : { color: "var(--ink-secondary)" }
                }
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="hidden border-t p-3 text-[11px] md:block" style={{ borderColor: "var(--border)", color: "var(--ink-muted)" }}>
          <div className="truncate font-mono" title={session?.workspace}>
            {session?.workspace || "vault"}
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header
          className="flex flex-wrap items-center justify-between gap-2 border-b px-5 py-3"
          style={{ background: "var(--surface)", borderColor: "var(--border)" }}
        >
          <div className="flex items-center gap-2">
            <h1 className="text-base font-bold">
              {navItems.find((n) => n.key === nav)?.label}
            </h1>
            {activeJobs.length > 0 && (
              <Badge tone="primary">
                <RefreshCw className="h-3 w-3 animate-spin" /> 后台任务 {activeJobs.length}
              </Badge>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => apiDownload("/api/v1/backup", {}, "vault-backup.zip").then(() => notify("已下载无密钥备份 ZIP")).catch((e) => notify(e.message, "error"))}
              className="btn-ghost inline-flex items-center gap-1 px-2.5 py-1.5 text-xs"
            >
              <Download className="h-3.5 w-3.5" /> 备份
            </button>
            <button
              onClick={() => loadData().then(() => notify("已刷新数据")).catch((err) => notify(getErrorMessage(err), "error"))}
              className="btn-ghost p-1.5"
              aria-label="刷新"
            >
              <RefreshCw className="h-4 w-4" />
            </button>
            <button
              onClick={() => setDark((d) => !d)}
              className="btn-ghost p-1.5"
              aria-label="切换深浅色主题"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 p-5">
          {nav === "vault" && (
            <VaultView
              skills={skills}
              categories={categories}
              onSelectSkill={setDetailSkillId}
              onCompareSelected={(ids) => {
                setCompareIds(ids);
                setNav("compare");
              }}
            />
          )}
          {nav === "intake" && (
            <IntakeView onChanged={loadData} onTrackJob={trackJob} onNotify={notify} />
          )}
          {nav === "compare" && (
            <CompareView
              skills={skills}
              initialSelected={compareIds}
              onChanged={loadData}
              onNotify={notify}
            />
          )}
          {nav === "recommend" && (
            <RecommendView onSelectSkill={setDetailSkillId} onNotify={notify} />
          )}
          {nav === "deploy" && <DeployView onNotify={notify} />}
          {nav === "ops" && <OpsView onChanged={loadData} onTrackJob={trackJob} onNotify={notify} />}
        </main>
      </div>

      {detailSkillId && (
        <SkillDetailDrawer
          skillId={detailSkillId}
          categories={categories}
          onClose={() => setDetailSkillId(null)}
          onChanged={loadData}
          onNotify={notify}
        />
      )}

      {/* Toast */}
      {toast && (
        <div
          role="status"
          aria-live="polite"
          className="fixed right-5 bottom-5 z-50 rounded-lg border px-4 py-2.5 text-sm font-medium shadow-lg"
          style={{
            background: toast.tone === "error" ? "var(--danger)" : "#0f172a",
            borderColor: "transparent",
            color: "#ffffff",
          }}
        >
          {toast.msg}
        </div>
      )}
    </div>
  );
};
