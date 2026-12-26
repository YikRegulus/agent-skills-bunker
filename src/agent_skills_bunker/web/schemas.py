"""Pydantic v2 request schemas for agent-skills-bunker Web Workbench API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class TokenExchangeRequest(BaseModel):
    token: str = ""


class WorkspaceSwitchRequest(BaseModel):
    directory: str


class WorkspaceInitRequest(BaseModel):
    directory: str
    set_default: bool = True
    init_git: bool = False
    enterprise_profiles: bool = False


class SkillMetaPatchRequest(BaseModel):
    summary: str | None = None
    category: str | None = None
    tags: list[str] | None = None
    status: str | None = None
    eval_level: str | None = None
    pinned: bool | None = None
    pairs_with: list[str] | None = None
    conflicts_with: list[str] | None = None
    rating: dict[str, float | None] | None = None
    applicability: dict[str, Any] | None = None
    caveats: list[str] | None = None
    notes: str | None = None
    active_variant: str | None = None


class GovernancePatchRequest(BaseModel):
    owner: str | None = None
    department: str | None = None
    roles: list[str] | None = None
    visibility: str | None = None
    approval_status: str | None = None
    review_note: str = ""


class RiskReviewRequest(BaseModel):
    approved: bool = True
    note: str = ""


class ActivateRequest(BaseModel):
    variant: str | None = None
    mode: str | None = None
    allow_high_risk: bool = False


class DeleteConfirmRequest(BaseModel):
    confirm_name: str | None = None
    force_unlock: bool = False
    purge: bool = False


class TrashEmptyRequest(BaseModel):
    confirm_token: str | None = None


class FileSaveRequest(BaseModel):
    path: str
    content: str


class ReportSaveRequest(BaseModel):
    content: str


class BilingualWrapperRequest(BaseModel):
    zh_keywords: str | None = None
    language_rule: str | None = None
    apply: bool = False


class ImportUrlRequest(BaseModel):
    url: str
    skill_id: str | None = None
    category: str | None = None
    force: bool = False


class ImportGitRequest(BaseModel):
    url: str
    ref: str | None = None
    subpath: str | None = None
    skills: list[str] | None = None
    import_all: bool = False
    category: str | None = None
    force: bool = False


class ImportNpxRequest(BaseModel):
    package: str
    skill_id: str | None = None
    category: str | None = None
    force: bool = False


class ImportTextRequest(BaseModel):
    text: str
    name: str | None = None
    skill_id: str | None = None
    description: str | None = None
    category: str | None = None
    source_url: str = ""
    note: str = ""
    force: bool = False


class ImportLocalRequest(BaseModel):
    path: str
    skill_id: str | None = None
    category: str | None = None
    import_all: bool = False
    force: bool = False


class IngestRequest(BaseModel):
    from_path: str | None = None
    target_alias: str | None = None
    clean_source: bool = False
    force: bool = False


class NewSkillRequest(BaseModel):
    skill_id: str
    description: str = ""
    category: str = "other/uncategorized"
    license_name: str = "MIT"


class WishAddRequest(BaseModel):
    url: str
    note: str = ""
    category: str = ""


class CompareRequest(BaseModel):
    skill_ids: list[str] = Field(min_length=2)
    save_slug: str | None = None
    title: str | None = None


class SupersedeRequest(BaseModel):
    old_id: str
    winner_id: str
    reason: str = ""
    comparison_slug: str | None = None


class RecommendRequest(BaseModel):
    query: str
    alt_query: str | None = None
    top_n: int = 5
    stage: str | None = None
    stack: str | None = None
    include_inbox: bool = True


class ProfileCreateRequest(BaseModel):
    name: str
    description: str = ""
    include: list[str] = Field(default_factory=list)
    exclude: list[str] = Field(default_factory=list)
    statuses: list[str] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    variant_preference: str = "custom_first"
    overwrite: bool = False


class ProfileEditRequest(BaseModel):
    description: str | None = None
    add_skills: list[str] | None = None
    remove_skills: list[str] | None = None
    exclude_skills: list[str] | None = None
    statuses: list[str] | None = None
    categories: list[str] | None = None
    tags: list[str] | None = None
    variant_preference: str | None = None


class TargetAddRequest(BaseModel):
    alias: str
    paths: list[str] = Field(min_length=1)
    mode: str = "copy"
    scope: str = "project"
    description: str = ""


class TargetAddProjectRequest(BaseModel):
    alias: str
    project_dir: str
    ides: list[str] | None = None
    mode: str = "copy"
    description: str = ""


class ScanProjectRequest(BaseModel):
    project_dir: str


class DeployRequest(BaseModel):
    skill_id: str
    target_alias: str
    variant: str | None = None
    mode: str | None = None
    local_only: bool = False
    trial: bool = False
    allow_high_risk: bool = False


class DeployProfileRequest(BaseModel):
    profile_name: str
    target_alias: str
    mode: str | None = None
    local_only: bool = False
    allow_high_risk: bool = False


class UndeployRequest(BaseModel):
    skill_id: str
    target_alias: str
    force: bool = False


class PullBackRequest(BaseModel):
    skill_id: str
    target_alias: str
    apply: bool = False
    exact_path: str | None = None
    sync_siblings: bool = False


class LlmConfigRequest(BaseModel):
    preset: str | None = None
    base_url: str | None = None
    api_key: str | None = None
    model: str | None = None
    timeout: int | None = None
    temperature: float | None = None


class AuditRulesRequest(BaseModel):
    disabled_rules: list[str] = Field(default_factory=list)
    custom_rules: list[dict[str, Any]] = Field(default_factory=list)


class RegistryAddRequest(BaseModel):
    name: str
    source: str
    kind: str = "auto"
    ref: str = ""
    description: str = ""


class BundleExportRequest(BaseModel):
    profile_name: str = "curated-all"
    include_policy: bool = True
    include_reports: bool = True


class PackExportRequest(BaseModel):
    profile_name: str
    pack_title: str = ""
    author: str = ""
