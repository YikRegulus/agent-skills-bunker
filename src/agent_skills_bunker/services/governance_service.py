"""Enterprise governance service: policy enforcement, append-only audit log, approval workflow, and CI gate."""

from __future__ import annotations

import json
import re
import sys
from typing import Any
from urllib.parse import urlparse

from ..analyzer import compute_budget, detect_collisions
from ..frontmatter import parse_skill_md
from ..fs_utils import atomic_write_json, hash_directory, read_json, read_json_strict, workspace_lock
from ..models import SkillBunkerError, now_iso
from ..paths import WorkspacePaths
from ..templates import default_policy_config
from .doctor_service import run_doctor
from .index_service import load_all_metas, rebuild_index
from .library_service import _load_meta_or_raise, _save_meta
from .profile_service import resolve_profile

VALID_APPROVAL_STATUSES = ("draft", "pending_review", "approved", "deprecated")

DEFAULT_GOVERNANCE: dict[str, Any] = {
    "owner": "",
    "department": "",
    "roles": [],
    "approval_status": "draft",
    "approved_hash": "",
    "approved_hashes": {},
    "approved_by": "",
    "approved_at": "",
    "approval_note": "",
    "approval_stale": False,
}


def record_audit_event(
    ws: WorkspacePaths,
    action: str,
    *,
    actor: str = "local",
    target: str = "",
    details: dict[str, Any] | None = None,
    status: str = "ok",
) -> dict[str, Any]:
    """Append a plain JSONL audit log record to `.skill-bunker/audit_log.jsonl`."""
    entry: dict[str, Any] = {
        "timestamp": now_iso(),
        "action": str(action),
        "actor": (actor or "local").strip()[:80],
        "target": str(target),
        "status": str(status),
        "details": details or {},
    }
    try:
        with workspace_lock(ws.root, name="audit"):
            ws.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
            with ws.audit_log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as exc:
        print(f"WARNING: Failed to append audit log `{ws.audit_log_path}`: {exc}", file=sys.stderr)
    return entry


def list_audit_events(
    ws: WorkspacePaths,
    *,
    limit: int = 100,
    action: str | None = None,
    actor: str | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    """Read audit events in reverse chronological order with optional filtering."""
    if not ws.audit_log_path.is_file():
        return {"count": 0, "events": []}
    events: list[dict[str, Any]] = []
    try:
        lines = ws.audit_log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return {"count": 0, "events": []}

    action_f = (action or "").strip().lower()
    actor_f = (actor or "").strip().lower()
    target_f = (target or "").strip().lower()

    for line in reversed(lines):
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(item, dict):
            continue
        if action_f and action_f not in str(item.get("action", "")).lower():
            continue
        if actor_f and actor_f not in str(item.get("actor", "")).lower():
            continue
        if target_f and target_f not in str(item.get("target", "")).lower():
            continue
        events.append(item)
        if len(events) >= max(1, limit):
            break

    return {"count": len(events), "events": events}


def get_policy(ws: WorkspacePaths) -> dict[str, Any]:
    base = default_policy_config()
    saved = read_json_strict(ws.policy_config, {}) or {}
    if isinstance(saved, dict):
        base.update(saved)
    return base


def update_policy(ws: WorkspacePaths, patch: dict[str, Any], *, actor: str = "local") -> dict[str, Any]:
    allowed_keys = set(default_policy_config().keys()) - {"schema_version"}
    with workspace_lock(ws.root):
        current = get_policy(ws)
        for k, v in patch.items():
            if k not in allowed_keys:
                continue
            if k in ("allowed_source_domains", "blocked_source_domains", "blocked_licenses"):
                if isinstance(v, list):
                    current[k] = sorted({str(x).strip().lower() for x in v if str(x).strip()})
            elif k in ("require_review_for_medium", "block_high_risk_override", "require_approved_for_deploy", "block_unknown_licenses"):
                current[k] = bool(v)
            elif k == "max_profile_metadata_tokens":
                current[k] = max(100, int(v))
            elif k == "max_collision_jaccard":
                current[k] = max(0.05, min(1.0, float(v)))
            elif k == "mode":
                if v not in ("personal", "enterprise"):
                    raise SkillBunkerError("policy mode must be 'personal' or 'enterprise'.")
                current[k] = v
            else:
                current[k] = str(v).strip()
        atomic_write_json(ws.policy_config, current)
    record_audit_event(ws, "policy.update", actor=actor, target="config/policy.json", details=patch)
    return current


def _extract_source_domain(url: str) -> str:
    if not url:
        return ""
    if "://" not in url:
        if url.startswith("git@") and ":" in url:
            return url.split("@", 1)[1].split(":", 1)[0].strip().lower()
        return ""
    return (urlparse(url).hostname or "").strip().lower()


def _is_approval_stale(
    ws: WorkspacePaths,
    meta: dict[str, Any],
    *,
    variant: str | None = None,
    live_hash: str | None = None,
    use_recorded_hash: bool = False,
) -> tuple[bool, bool]:
    """Return (security_review_stale, governance_approval_stale) for the requested variant."""
    v = variant or meta.get("active_variant", "upstream")
    sec = meta.get("security") or {}
    gov = meta.get("governance") or {}
    rev_hashes = sec.get("reviewed_hashes") or {}
    app_hashes = gov.get("approved_hashes") or {}

    rev_hash = str(rev_hashes.get(v) or (sec.get("reviewed_hash") if v == meta.get("active_variant", "upstream") else "") or "")
    app_hash = str(app_hashes.get(v) or (gov.get("approved_hash") if v == meta.get("active_variant", "upstream") else "") or "")

    if live_hash is not None:
        cur_hash = live_hash
    elif use_recorded_hash:
        fp_key = "custom_hash" if v == "custom" else "upstream_hash"
        cur_hash = str((meta.get("fingerprints") or {}).get(fp_key) or "")
    else:
        vdir = ws.skill_variant_dir(meta["id"], v)
        cur_hash = hash_directory(vdir) if vdir.exists() else ""

    sec_stale = bool(sec.get("reviewed") and rev_hash and cur_hash and rev_hash != cur_hash)
    gov_stale = bool(gov.get("approval_status") == "approved" and (not app_hash or (cur_hash and app_hash != cur_hash)))
    if not use_recorded_hash and not live_hash:
        return sec_stale, gov_stale
    return bool(sec.get("approval_stale")) or sec_stale, bool(gov.get("approval_stale")) or gov_stale


def evaluate_skill_policy(
    ws: WorkspacePaths,
    meta: dict[str, Any],
    *,
    variant: str | None = None,
    policy: dict[str, Any] | None = None,
    live_hash: str | None = None,
    use_recorded_hash: bool = False,
) -> dict[str, Any]:
    pol = policy or get_policy(ws)
    violations: list[dict[str, str]] = []

    sid = meta.get("id", "")
    v = variant or meta.get("active_variant", "upstream")
    src = meta.get("source") or {}
    domain = _extract_source_domain(str(src.get("url") or ""))
    lic = str(src.get("license") or "").strip().lower()

    allowed = [d.lower() for d in (pol.get("allowed_source_domains") or [])]
    blocked = [d.lower() for d in (pol.get("blocked_source_domains") or [])]
    if domain and any(domain == b or domain.endswith("." + b) for b in blocked):
        violations.append({"code": "SOURCE_DOMAIN_BLOCKED", "severity": "high", "message": f"来源域名 `{domain}` 在企业黑名单中。"})
    if allowed and (not domain or not any(domain == a or domain.endswith("." + a) for a in allowed)):
        violations.append(
            {
                "code": "SOURCE_DOMAIN_NOT_ALLOWED",
                "severity": "high",
                "message": f"来源域名 `{domain or 'local/unknown'}` 不在企业白名单（{', '.join(allowed)}）中。",
            }
        )

    blocked_lics = {x.lower() for x in (pol.get("blocked_licenses") or []) if x}
    lic_tokens = [t for t in re.split(r"[\s()]+", lic) if t and t not in ("or", "and", "with")]
    if (not lic or lic == "unknown") and pol.get("block_unknown_licenses"):
        violations.append({"code": "LICENSE_UNKNOWN", "severity": "high", "message": "许可证缺失或为 Unknown，已被企业策略拦截。"})
    elif blocked_lics and any((tok == b or tok.startswith(b + "-")) for tok in lic_tokens for b in blocked_lics):
        violations.append({"code": "LICENSE_BLOCKED", "severity": "high", "message": f"许可证 `{src.get('license')}` 被企业策略禁止使用。"})

    sec_map = meta.get("security") or {}
    sec_v = sec_map.get(v) or sec_map.get("upstream") or {}
    risk = str(sec_v.get("risk_level", "low"))
    sec_stale, gov_stale = _is_approval_stale(ws, meta, variant=v, live_hash=live_hash, use_recorded_hash=use_recorded_hash)
    effectively_reviewed = bool(sec_map.get("reviewed", False)) and not sec_stale

    if sec_stale:
        violations.append(
            {
                "code": "SECURITY_REVIEW_STALE",
                "severity": "high",
                "message": "文件变更后哈希不匹配，原安全审批已自动失效，请重新审核。",
            }
        )
    if gov_stale:
        violations.append(
            {
                "code": "GOVERNANCE_APPROVAL_STALE",
                "severity": "high",
                "message": "文件变更后哈希不匹配，原企业批准状态已失效，请重新审批。",
            }
        )
    if risk == "high" and not effectively_reviewed:
        violations.append(
            {
                "code": "HIGH_RISK_UNREVIEWED",
                "severity": "high",
                "message": f"`{sid}` 存在未审批的高危安全命中项。",
            }
        )
    if pol.get("require_review_for_medium") and risk == "medium" and not effectively_reviewed:
        violations.append(
            {
                "code": "MEDIUM_RISK_UNREVIEWED",
                "severity": "medium",
                "message": f"企业策略要求中危 Skill `{sid}` 必须经人工安全审批。",
            }
        )

    gov = meta.get("governance") or {}
    app_status = str(gov.get("approval_status", "draft"))
    if pol.get("require_approved_for_deploy") and app_status != "approved":
        violations.append(
            {
                "code": "APPROVAL_REQUIRED",
                "severity": "medium",
                "message": f"企业策略要求部署前完成批准（当前状态：`{app_status}`）。",
            }
        )

    return {
        "skill_id": sid,
        "compliant": len(violations) == 0,
        "violations": violations,
    }


ENTERPRISE_BLOCKING_POLICY_CODES = frozenset(
    {
        "SOURCE_DOMAIN_BLOCKED",
        "SOURCE_DOMAIN_NOT_ALLOWED",
        "LICENSE_BLOCKED",
        "LICENSE_UNKNOWN",
        "GOVERNANCE_APPROVAL_STALE",
        "SECURITY_REVIEW_STALE",
    }
)


def enforce_enterprise_export_policy(
    ws: WorkspacePaths,
    meta: dict[str, Any],
    variant: str,
    *,
    policy: dict[str, Any] | None = None,
    live_hash: str | None = None,
) -> None:
    """Shared enterprise compliance gate for deploy, curated export, and offline bundle export."""
    from ..models import SecurityGateError

    pol = policy if policy is not None else get_policy(ws)
    if pol.get("mode") != "enterprise":
        return

    sid = str(meta.get("id", ""))
    eval_res = evaluate_skill_policy(ws, meta, variant=variant, policy=pol, live_hash=live_hash)
    gov = meta.get("governance") or {}
    blocking = [v for v in eval_res.get("violations", []) if v.get("code") in ENTERPRISE_BLOCKING_POLICY_CODES]
    if blocking:
        summary_msg = "; ".join(str(v.get("message") or v.get("code")) for v in blocking)
        raise SecurityGateError(
            f"Enterprise policy blocks `{sid}`: {summary_msg}",
            details={"skill_id": sid, "reason": "POLICY_VIOLATION", "violations": blocking},
        )
    if pol.get("require_approved_for_deploy") and gov.get("approval_status") != "approved":
        raise SecurityGateError(
            f"Enterprise policy blocks `{sid}` before it is approved (status={gov.get('approval_status', 'draft')}).",
            details={"skill_id": sid, "reason": "APPROVAL_REQUIRED", "approval_stale": False},
        )


def update_governance(
    ws: WorkspacePaths,
    skill_id: str,
    *,
    owner: str | None = None,
    department: str | None = None,
    roles: list[str] | None = None,
    approval_status: str | None = None,
    reviewer: str = "",
    review_note: str = "",
    actor: str = "local",
) -> dict[str, Any]:
    """Update enterprise ownership, role tags, and per-variant hash-bound approval status."""
    meta = _load_meta_or_raise(ws, skill_id)
    gov = {**DEFAULT_GOVERNANCE, **(meta.get("governance") or {})}

    if owner is not None:
        gov["owner"] = owner.strip()
    if department is not None:
        gov["department"] = department.strip()
    if roles is not None:
        gov["roles"] = sorted({r.strip().lower() for r in roles if r.strip()})
    if approval_status is not None:
        if approval_status not in VALID_APPROVAL_STATUSES:
            raise SkillBunkerError(
                f"Invalid approval_status `{approval_status}`. Must be one of: {', '.join(VALID_APPROVAL_STATUSES)}"
            )
        gov["approval_status"] = approval_status
        if approval_status == "approved":
            v = meta.get("active_variant", "upstream")
            vdir = ws.skill_variant_dir(skill_id, v)
            if not vdir.exists():
                raise SkillBunkerError(f"Cannot approve `{skill_id}`: variant `{v}` directory does not exist.")
            approved_hashes: dict[str, str] = {}
            for var in ("upstream", "custom"):
                vd = ws.skill_variant_dir(skill_id, var)
                if vd.exists():
                    approved_hashes[var] = hash_directory(vd)
            gov["approved_hashes"] = approved_hashes
            gov["approved_hash"] = approved_hashes.get(v, "")
            gov["approved_by"] = (reviewer or actor or "local").strip()
            gov["approved_at"] = now_iso()
            gov["approval_note"] = review_note.strip()
            gov["approval_stale"] = False
        elif approval_status in ("draft", "pending_review", "deprecated"):
            gov["approved_hash"] = ""
            gov["approved_hashes"] = {}
            gov["approval_stale"] = False
            if review_note:
                gov["approval_note"] = review_note.strip()

    meta["governance"] = gov
    _save_meta(ws, skill_id, meta)
    rebuild_index(ws, only_skill_id=skill_id)
    record_audit_event(
        ws,
        "governance.update",
        actor=actor,
        target=skill_id,
        details={"approval_status": gov["approval_status"], "roles": gov["roles"], "owner": gov["owner"]},
    )
    return {"id": skill_id, "governance": gov}


def run_ci_check(
    ws: WorkspacePaths,
    *,
    profile: str | None = None,
    strict: bool = False,
) -> dict[str, Any]:
    """Enterprise CI/CD gate: validate frontmatter, security, policy, token budget, collisions, and doctor state."""
    pol = get_policy(ws)
    failures: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    if profile:
        resolved = resolve_profile(ws, profile)
        metas = [item["meta"] for item in resolved["skills"]]
    else:
        metas = [m for m in load_all_metas(ws) if m.get("status") not in ("rejected", "archived")]

    # 1. Frontmatter + Policy + Hash-bound approval
    for meta in metas:
        sid = meta["id"]
        v = meta.get("active_variant", "upstream")
        skill_md = ws.skill_variant_dir(sid, v) / "SKILL.md"
        if not skill_md.is_file():
            failures.append({"code": "MISSING_SKILL_MD", "skill_id": sid, "message": f"`{sid}/{v}/SKILL.md` missing."})
            continue
        fm = parse_skill_md(skill_md)
        if not fm.name or not fm.description:
            warnings.append({"code": "INCOMPLETE_FRONTMATTER", "skill_id": sid, "message": f"`{sid}` missing name or description in frontmatter."})

        pcheck = evaluate_skill_policy(ws, meta, policy=pol)
        for v_item in pcheck["violations"]:
            target_list = failures if (v_item["severity"] == "high" or strict) else warnings
            target_list.append({"code": v_item["code"], "skill_id": sid, "message": v_item["message"]})

    # 2. Token budget
    limit_tokens = int(pol.get("max_profile_metadata_tokens", 2500))
    budget = compute_budget(
        metas,
        single_desc_warn=150,
        total_metadata_warn=limit_tokens,
    )
    if budget.get("total_metadata_tokens", 0) > limit_tokens:
        msg = f"Metadata token budget ({budget['total_metadata_tokens']}) exceeds limit ({limit_tokens})."
        (failures if strict else warnings).append({"code": "TOKEN_BUDGET_EXCEEDED", "skill_id": profile or "*", "message": msg})

    # 3. Collisions
    max_j = float(pol.get("max_collision_jaccard", 0.45))
    colls = detect_collisions(metas, warn_threshold=0.25, high_threshold=max_j)
    for pair in colls:
        if pair["severity"] == "high":
            (failures if strict else warnings).append(
                {
                    "code": "HIGH_COLLISION",
                    "skill_id": f"{pair['skill_a']} vs {pair['skill_b']}",
                    "message": f"Trigger overlap Jaccard={pair['similarity']} >= {max_j} ({pair['match_channel']}).",
                }
            )

    # 4. Doctor consistency
    doc = run_doctor(ws, fix=False)
    for iss in doc["issues"]:
        warnings.append({"code": f"DOCTOR_{iss['kind'].upper()}", "skill_id": iss.get("skill_id", "*"), "message": iss["message"]})

    passed = len(failures) == 0
    return {
        "passed": passed,
        "profile": profile,
        "strict": strict,
        "checked_skills": len(metas),
        "failure_count": len(failures),
        "warning_count": len(warnings),
        "failures": failures,
        "warnings": warnings,
        "budget": budget,
    }
