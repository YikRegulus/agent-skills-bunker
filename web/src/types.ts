export interface SessionInfo {
  mode: "local" | "team";
  role: "admin" | "member";
  actor: string;
  admin_protected: boolean;
  workspace: string;
}

export interface CategoryDef {
  id: string;
  group: string;
  label: string;
  description: string;
}

export interface CategoriesConfig {
  groups: { id: string; label: string; en_label?: string }[];
  categories: CategoryDef[];
}

export interface SkillFinding {
  rule_id: string;
  severity: "low" | "medium" | "high";
  file: string;
  line: number;
  is_script: boolean;
  message: string;
  plain_explanation: string;
  snippet: string;
}

export interface SkillMeta {
  id: string;
  name: string;
  description: string;
  summary: string;
  category: string;
  category_label?: string;
  tags: string[];
  status: string;
  eval_level: string;
  pinned: boolean;
  pruned?: boolean;
  is_active?: boolean;
  deployed_targets?: string[];
  active_variant: "upstream" | "custom";
  has_custom: boolean;
  upstream_updated: boolean;
  policy_compliant?: boolean;
  policy_violations?: { code: string; severity: string; message: string }[];
  applicability?: {
    use_when?: string[];
    avoid_when?: string[];
    tech_stack?: string[];
    workflow_stage?: string[];
    skill_type?: string;
  };
  caveats?: string[];
  rating?: {
    overall?: number | null;
    safety?: number | null;
    quality?: number | null;
    reliability?: number | null;
    cost?: number | null;
  };
  curation?: {
    superseded_by?: string | null;
    supersedes?: string[];
    compared_in?: string[];
    pairs_with?: string[];
    conflicts_with?: string[];
    rejection_reason?: string;
  };
  governance?: {
    owner?: string;
    department?: string;
    roles?: string[];
    visibility?: "private" | "team" | "enterprise";
    approval_status?: "draft" | "pending_review" | "approved" | "deprecated";
    approved_hash?: string;
    approved_by?: string;
    approved_at?: string;
    approval_note?: string;
    approval_stale?: boolean;
  };
  source?: {
    type?: string;
    url?: string;
    package?: string;
    license?: string;
    imported_at?: string;
  };
  metrics?: Record<string, { metadata_tokens?: number; skill_md_tokens?: number; total_bundle_tokens?: number; file_count?: number } | null>;
  environment?: Record<string, { os_compat?: string; language?: string; detected_cli_tools?: string[]; mentions_mcp?: boolean } | null>;
  security?: {
    upstream?: { risk_level?: string; findings_count?: number; findings?: SkillFinding[] } | null;
    custom?: { risk_level?: string; findings_count?: number; findings?: SkillFinding[] } | null;
    reviewed?: boolean;
    reviewed_note?: string;
    reviewed_by?: string;
    reviewed_at?: string;
    approval_stale?: boolean;
  };
  notes?: string;
}

export interface JobRecord {
  job_id: string;
  kind: string;
  label: string;
  status: "queued" | "running" | "succeeded" | "failed";
  created_at: string;
  started_at: string;
  finished_at: string;
  result: any;
  error: string;
}

export const ROLE_LABELS: Record<string, string> = {
  "ai-dev": "AI 编程研发",
  "ai-pm": "AI 产品落地",
  "qa-devops": "测试与运维",
  "data-ops": "数据与运营",
  "design-docs": "设计与文档",
};

export const STATUS_LABELS: Record<string, string> = {
  inbox: "待调研",
  analyzed: "已分析",
  trialing: "试用中",
  adopted: "已采纳",
  customized: "已定制",
  rejected: "已淘汰",
  archived: "已归档",
};

export const APPROVAL_LABELS: Record<string, string> = {
  draft: "草稿",
  pending_review: "待审批",
  approved: "企业已批准",
  deprecated: "已废弃",
};
