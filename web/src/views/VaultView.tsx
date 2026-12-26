import React, { useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  GitCompare,
  Pin,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import {
  APPROVAL_LABELS,
  ROLE_LABELS,
  STATUS_LABELS,
  type CategoriesConfig,
  type SkillMeta,
} from "../types";
import { Badge } from "../components/Badge";

interface Props {
  skills: SkillMeta[];
  categories: CategoriesConfig | null;
  isAdmin: boolean;
  onSelectSkill: (id: string) => void;
  onCompareSelected: (ids: string[]) => void;
  onAiTriage: () => void;
  onRefresh: () => void;
}

export const VaultView: React.FC<Props> = ({
  skills,
  categories,
  isAdmin,
  onSelectSkill,
  onCompareSelected,
  onAiTriage,
}) => {
  const [group, setGroup] = useState("all");
  const [roleFilter, setRoleFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [riskFilter, setRiskFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [onlyPinned, setOnlyPinned] = useState(false);
  const [selected, setSelected] = useState<string[]>([]);

  const stats = useMemo(() => {
    const adopted = skills.filter((s) => s.status === "adopted" || s.status === "customized").length;
    const approved = skills.filter((s) => s.governance?.approval_status === "approved" && !s.governance?.approval_stale).length;
    const inbox = skills.filter((s) => s.status === "inbox").length;
    const riskyOrStale = skills.filter((s) => {
      const v = s.active_variant || "upstream";
      const risk = s.security?.[v]?.risk_level || "low";
      const stale = Boolean(s.security?.approval_stale || s.governance?.approval_stale);
      return (risk === "high" && !s.security?.reviewed) || stale;
    }).length;
    const updated = skills.filter((s) => s.upstream_updated).length;
    return { total: skills.length, adopted, approved, inbox, riskyOrStale, updated };
  }, [skills]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return skills.filter((s) => {
      if (group !== "all") {
        const g = (s.category || "other").split("/")[0];
        if (g !== group) return false;
      }
      if (roleFilter !== "all" && !(s.governance?.roles || []).includes(roleFilter)) return false;
      if (statusFilter !== "all" && s.status !== statusFilter) return false;
      if (riskFilter !== "all") {
        const v = s.active_variant || "upstream";
        const risk = s.security?.[v]?.risk_level || "low";
        if (riskFilter === "stale") {
          if (!s.security?.approval_stale && !s.governance?.approval_stale) return false;
        } else if (risk !== riskFilter) {
          return false;
        }
      }
      if (onlyPinned && !s.pinned) return false;
      if (q) {
        const hay = [
          s.id,
          s.name,
          s.summary,
          s.description,
          (s.tags || []).join(" "),
          (s.applicability?.use_when || []).join(" "),
        ]
          .join(" ")
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [skills, group, roleFilter, statusFilter, riskFilter, onlyPinned, search]);

  const toggleSelect = (id: string) => {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const groups = categories?.groups || [
    { id: "engineering", label: "研发工程" },
    { id: "work", label: "职场办公" },
    { id: "agent", label: "Agent 生态" },
    { id: "life", label: "个人生活" },
  ];

  return (
    <div className="space-y-4">
      {/* KPI strip */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-6">
        {[
          { label: "冷库总计", val: stats.total, tone: "var(--ink)", onClick: () => { setStatusFilter("all"); setRiskFilter("all"); } },
          { label: "已采纳 / 定制", val: stats.adopted, tone: "var(--primary)", onClick: () => setStatusFilter("adopted") },
          { label: "企业已批准", val: stats.approved, tone: "var(--ok)", onClick: () => setStatusFilter("all") },
          { label: "待调研 Inbox", val: stats.inbox, tone: "var(--warn)", onClick: () => setStatusFilter("inbox") },
          { label: "高危 / 审批失效", val: stats.riskyOrStale, tone: stats.riskyOrStale > 0 ? "var(--danger)" : "var(--ink-muted)", onClick: () => setRiskFilter(stats.riskyOrStale > 0 ? "stale" : "high") },
          { label: "上游待合并", val: stats.updated, tone: "var(--primary)", onClick: () => setStatusFilter("all") },
        ].map((k) => (
          <button
            key={k.label}
            onClick={k.onClick}
            className="panel p-3.5 text-left transition-colors hover:border-[var(--primary-border)]"
          >
            <div className="text-xs font-medium" style={{ color: "var(--ink-muted)" }}>
              {k.label}
            </div>
            <div className="mt-1 text-2xl font-bold tracking-tight" style={{ color: k.tone }}>
              {k.val}
            </div>
          </button>
        ))}
      </div>

      {stats.riskyOrStale > 0 && (
        <div
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border px-4 py-2.5 text-sm"
          style={{ background: "var(--danger-soft)", borderColor: "var(--danger-border)", color: "var(--danger)" }}
        >
          <div className="flex items-center gap-2 font-medium">
            <ShieldAlert className="h-4 w-4 shrink-0" />
            <span>检测到 {stats.riskyOrStale} 个高危未核验或哈希变更导致审批失效的 Skill，请优先审计处理。</span>
          </div>
          <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => setRiskFilter("high")}>
            仅看高危项
          </button>
        </div>
      )}

      {/* Group & role filter tabs */}
      <div className="flex flex-wrap items-center gap-2">
        <button
          onClick={() => setGroup("all")}
          className={group === "all" ? "btn-primary px-3 py-1.5 text-xs" : "btn-ghost px-3 py-1.5 text-xs"}
        >
          全部分组 ({skills.length})
        </button>
        {groups.map((g) => {
          const cnt = skills.filter((s) => (s.category || "other").split("/")[0] === g.id).length;
          if (cnt === 0 && g.id === "other") return null;
          return (
            <button
              key={g.id}
              onClick={() => setGroup(g.id)}
              className={group === g.id ? "btn-primary px-3 py-1.5 text-xs" : "btn-ghost px-3 py-1.5 text-xs"}
            >
              {g.label} ({cnt})
            </button>
          );
        })}
        <span className="mx-1 h-4 w-px bg-[var(--border-strong)]" />
        <select
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
          className="field px-2.5 py-1.5 text-xs"
          aria-label="按企业岗位筛选"
        >
          <option value="all">所有企业岗位</option>
          {Object.entries(ROLE_LABELS).map(([k, v]) => (
            <option key={k} value={k}>
              岗位：{v}
            </option>
          ))}
        </select>
      </div>

      {/* Search & facets */}
      <div className="panel flex flex-wrap items-center gap-2.5 p-3">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2" style={{ color: "var(--ink-muted)" }} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="搜索技能 ID、中文说明、标签或适用场景..."
            className="field w-full py-1.5 pr-3 pl-9"
          />
        </div>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="field px-2.5 py-1.5 text-xs" aria-label="状态筛选">
          <option value="all">全部状态</option>
          {Object.entries(STATUS_LABELS).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <select value={riskFilter} onChange={(e) => setRiskFilter(e.target.value)} className="field px-2.5 py-1.5 text-xs" aria-label="风险筛选">
          <option value="all">全部风险</option>
          <option value="low">低风险</option>
          <option value="medium">中风险</option>
          <option value="high">高风险</option>
          <option value="stale">审批已失效</option>
        </select>
        <button
          onClick={() => setOnlyPinned((p) => !p)}
          className={onlyPinned ? "btn-primary inline-flex items-center gap-1 px-2.5 py-1.5 text-xs" : "btn-ghost inline-flex items-center gap-1 px-2.5 py-1.5 text-xs"}
        >
          <Pin className="h-3.5 w-3.5" /> 置顶主力
        </button>
        {isAdmin && stats.inbox > 0 && (
          <button onClick={onAiTriage} className="btn-ghost inline-flex items-center gap-1 px-2.5 py-1.5 text-xs">
            <Sparkles className="h-3.5 w-3.5" /> AI 快筛 Inbox
          </button>
        )}
      </div>

      {/* Multi-select action bar */}
      {selected.length > 0 && (
        <div
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border px-4 py-2.5 text-sm"
          style={{ background: "var(--primary-soft)", borderColor: "var(--primary-border)", color: "var(--primary)" }}
        >
          <span className="font-medium">已勾选 {selected.length} 个 Skill</span>
          <div className="flex items-center gap-2">
            {selected.length >= 2 && (
              <button className="btn-primary inline-flex items-center gap-1 px-3 py-1 text-xs" onClick={() => onCompareSelected(selected)}>
                <GitCompare className="h-3.5 w-3.5" /> 一键横向对比
              </button>
            )}
            <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => setSelected([])}>
              清空勾选
            </button>
          </div>
        </div>
      )}

      {/* Grid */}
      {filtered.length === 0 ? (
        <div className="panel p-12 text-center" style={{ color: "var(--ink-muted)" }}>
          <p className="text-sm">当前筛选条件下没有匹配的 Skill。</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((s) => {
            const v = s.active_variant || "upstream";
            const risk = s.security?.[v]?.risk_level || "low";
            const met = s.metrics?.[v] || s.metrics?.upstream;
            const lang = s.environment?.[v]?.language || "en";
            const appStatus = s.governance?.approval_status || "draft";
            const isStale = Boolean(s.security?.approval_stale || s.governance?.approval_stale);
            const isSel = selected.includes(s.id);

            return (
              <div
                key={s.id}
                className="panel flex flex-col gap-3 p-4"
                style={isSel ? { borderColor: "var(--primary)", boxShadow: "0 0 0 2px var(--primary-soft)" } : undefined}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex min-w-0 items-center gap-2">
                    <input
                      type="checkbox"
                      checked={isSel}
                      onChange={() => toggleSelect(s.id)}
                      aria-label={`勾选 ${s.id}`}
                      className="h-4 w-4 accent-[var(--primary)]"
                    />
                    <button
                      onClick={() => onSelectSkill(s.id)}
                      className="truncate text-left text-[15px] font-semibold hover:text-[var(--primary)]"
                    >
                      {s.id}
                    </button>
                    {s.pinned && <Pin className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--primary)" }} />}
                  </div>
                  <Badge tone={risk === "high" ? "danger" : risk === "medium" ? "warn" : "ok"}>
                    {risk === "high" ? <ShieldAlert className="h-3 w-3" /> : <ShieldCheck className="h-3 w-3" />}
                    {risk === "high" ? "高危" : risk === "medium" ? "中危" : "安全"}
                  </Badge>
                </div>

                <p className="line-clamp-2 text-sm leading-relaxed" style={{ color: "var(--ink-secondary)" }}>
                  {s.summary || s.description || "暂无简介，点击详情补充大白话说明。"}
                </p>

                <div className="flex flex-wrap gap-1.5">
                  <Badge tone="neutral">{STATUS_LABELS[s.status] || s.status}</Badge>
                  <Badge tone="primary">{s.eval_level || "L0"}</Badge>
                  {appStatus === "approved" && !isStale && (
                    <Badge tone="ok">
                      <CheckCircle2 className="h-3 w-3" /> {APPROVAL_LABELS.approved}
                    </Badge>
                  )}
                  {isStale && (
                    <Badge tone="danger">
                      <AlertTriangle className="h-3 w-3" /> 审批失效
                    </Badge>
                  )}
                  {s.has_custom && <Badge tone="primary">custom</Badge>}
                  {(s.deployed_targets || []).length > 0 && (
                    <Badge tone="ok">已部署 {s.deployed_targets?.length}</Badge>
                  )}
                  {s.curation?.superseded_by && (
                    <Badge tone="warn">已被 {s.curation.superseded_by} 替代</Badge>
                  )}
                </div>

                {(s.governance?.roles || []).length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {s.governance?.roles?.map((r) => (
                      <span
                        key={r}
                        className="rounded px-1.5 py-0.5 text-[11px]"
                        style={{ background: "var(--surface-muted)", color: "var(--ink-muted)" }}
                      >
                        {ROLE_LABELS[r] || r}
                      </span>
                    ))}
                  </div>
                )}

                <div
                  className="mt-auto flex items-center justify-between border-t pt-2.5 text-xs"
                  style={{ borderColor: "var(--border)", color: "var(--ink-muted)" }}
                >
                  <div className="flex items-center gap-3">
                    <span>{met?.metadata_tokens || 0} tok</span>
                    <span>{lang === "zh" ? "中文" : lang === "bilingual" ? "双语" : "英文"}</span>
                    {s.rating?.overall != null && <span>★ {s.rating.overall}</span>}
                  </div>
                  <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => onSelectSkill(s.id)}>
                    打开详情
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
