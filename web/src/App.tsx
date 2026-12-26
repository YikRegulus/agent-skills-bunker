import React, { useCallback, useEffect, useState } from "react";
import {
  Boxes,
  Compass,
  Download,
  GitCompare,
  KeyRound,
  Layers,
  Moon,
  RefreshCw,
  Shield,
  Sun,
  UserCircle2,
  X,
} from "lucide-react";
import {
  apiDownload,
  apiRequest,
  getStoredActor,
  setStoredActor,
  setStoredAdminToken,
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
  const [dark, setDark] = useState(false);
  const [session, setSession] = useState<SessionInfo | null>(null);
  const [skills, setSkills] = useState<SkillMeta[]>([]);
  const [categories, setCategories] = useState<CategoriesConfig | null>(null);
  const [detailSkillId, setDetailSkillId] = useState<string | null>(null);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [toast, setToast] = useState<{ msg: string; tone: "ok" | "error" } | null>(null);
  const [bootError, setBootError] = useState("");

  // Team mode identity modal
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [actorInput, setActorInput] = useState(getStoredActor());
  const [adminTokInput, setAdminTokInput] = useState("");

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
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
      } catch (e: any) {
        setBootError(e.message || "无法连接到 agent-skills-bunker 后端服务");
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
            notify(`任务完成：${done.label}`);
            loadData().catch(() => {});
          } else {
            notify(`任务失败：${done.error || done.label}`, "error");
          }
        }
      );
    },
    [loadData, notify]
  );

  const isAdmin = !session || session.role === "admin";
  const activeJobs = jobs.filter((j) => j.status === "queued" || j.status === "running");

  const navItems: { key: NavKey; label: string; icon: React.ReactNode }[] = [
    { key: "vault", label: "技能冷库", icon: <Boxes className="h-4 w-4" /> },
    { key: "intake", label: "收录与中央源", icon: <Download className="h-4 w-4" /> },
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
            <Badge tone={session?.mode === "team" ? "primary" : "neutral"}>
              {session?.mode === "team" ? "企业团队模式" : "本机个人模式"}
            </Badge>
            <Badge tone={isAdmin ? "ok" : "warn"}>{isAdmin ? "管理员" : "只读成员"}</Badge>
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
              onClick={() => setAuthModalOpen(true)}
              className="btn-ghost inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs"
            >
              {session?.mode === "team" ? <KeyRound className="h-3.5 w-3.5" /> : <UserCircle2 className="h-3.5 w-3.5" />}
              <span>{actorInput || session?.actor || "身份"}</span>
            </button>
            {isAdmin && (
              <button
                onClick={() => apiDownload("/api/v1/backup", {}, "vault-backup.zip").then(() => notify("已下载无密钥备份 ZIP")).catch((e) => notify(e.message, "error"))}
                className="btn-ghost inline-flex items-center gap-1 px-2.5 py-1.5 text-xs"
              >
                <Download className="h-3.5 w-3.5" /> 备份
              </button>
            )}
            <button
              onClick={() => loadData().then(() => notify("已刷新数据"))}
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
              isAdmin={isAdmin}
              onSelectSkill={setDetailSkillId}
              onCompareSelected={(ids) => {
                setCompareIds(ids);
                setNav("compare");
              }}
              onAiTriage={async () => {
                try {
                  const job = await apiRequest("/api/v1/ai/triage", { method: "POST" });
                  trackJob(job);
                  notify("已提交 AI 快筛 Inbox 任务");
                } catch (e: any) {
                  notify(e.message, "error");
                }
              }}
              onRefresh={loadData}
            />
          )}
          {nav === "intake" && (
            <IntakeView categories={categories} isAdmin={isAdmin} onChanged={loadData} onTrackJob={trackJob} onNotify={notify} />
          )}
          {nav === "compare" && (
            <CompareView
              skills={skills}
              initialSelected={compareIds}
              isAdmin={isAdmin}
              onChanged={loadData}
              onTrackJob={trackJob}
              onNotify={notify}
            />
          )}
          {nav === "recommend" && (
            <RecommendView isAdmin={isAdmin} onSelectSkill={setDetailSkillId} onTrackJob={trackJob} onNotify={notify} />
          )}
          {nav === "deploy" && <DeployView isAdmin={isAdmin} onNotify={notify} />}
          {nav === "ops" && <OpsView isAdmin={isAdmin} onChanged={loadData} onNotify={notify} />}
        </main>
      </div>

      {detailSkillId && (
        <SkillDetailDrawer
          skillId={detailSkillId}
          categories={categories}
          isAdmin={isAdmin}
          onClose={() => setDetailSkillId(null)}
          onChanged={loadData}
          onNotify={notify}
        />
      )}

      {/* Actor / Team Admin Token Modal */}
      {authModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4">
          <div className="panel w-full max-w-sm space-y-3 p-5 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">操作人身份与权限</h3>
              <button onClick={() => setAuthModalOpen(false)} aria-label="关闭"><X className="h-4 w-4" /></button>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">操作人署名（写入审计日志）</label>
              <input value={actorInput} onChange={(e) => setActorInput(e.target.value)} placeholder="如：zhangsan" className="field w-full px-3 py-1.5 text-sm" />
            </div>
            {session?.mode === "team" && (
              <div>
                <label className="mb-1 block text-xs font-medium">管理员口令（Admin Token，可选）</label>
                <input
                  type="password"
                  value={adminTokInput}
                  onChange={(e) => setAdminTokInput(e.target.value)}
                  placeholder="解锁审批 / 策略 / 导入管理权限"
                  className="field w-full px-3 py-1.5 text-sm"
                />
              </div>
            )}
            <div className="flex justify-end gap-2 pt-1">
              <button className="btn-ghost px-3 py-1.5 text-xs" onClick={() => setAuthModalOpen(false)}>取消</button>
              <button
                className="btn-primary px-3 py-1.5 text-xs"
                onClick={async () => {
                  setStoredActor(actorInput);
                  if (adminTokInput.trim()) {
                    setStoredAdminToken(adminTokInput.trim());
                    await apiRequest("/api/v1/auth/exchange", {
                      method: "POST",
                      body: JSON.stringify({ token: adminTokInput.trim() }),
                    }).catch(() => {});
                  }
                  setAuthModalOpen(false);
                  await loadData();
                  notify("已更新身份设置");
                }}
              >
                保存
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Toast */}
      {toast && (
        <div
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
