"""Enterprise governance service: policy enforcement, append-only audit log, approval workflow, offline trigger eval, and CI gate."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from ..analyzer import compute_budget, detect_collisions, score_text_overlap
from ..frontmatter import parse_skill_md
from ..fs_utils import atomic_write_json, hash_directory, read_json
from ..models import SkillBunkerError, now_iso
from ..paths import WorkspacePaths
from .activate_service import enforce_security_gate
from .doctor_service import run_doctor
from .index_service import load_all_metas, rebuild_index
from .library_service import _load_meta_or_raise, _save_meta
from .profile_service import resolve_profile

VALID_APPROVAL_STATUSES = ("draft", "pending_review", "approved", "deprecated")
VALID_VISIBILITIES = ("private", "team", "enterprise")

ENTERPRISE_ROLES = (
    "ai-dev",
    "ai-pm",
    "qa-devops",
    "data-ops",
    "design-docs",
)


def default_policy_config() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "mode": "personal",
        "org_name": "",
        "allowed_source_domains": [],
        "blocked_source_domains": [],
        "blocked_licenses": [],
        "require_review_for_medium": False,
        "block_high_risk_override": False,
        "require_approved_for_deploy": False,
        "max_profile_metadata_tokens": 2500,
        "max_collision_jaccard": 0.45,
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
    """Append an immutable audit log record to `.skill-bunker/audit_log.jsonl`."""
    entry = {
        "timestamp": now_iso(),
        "action": str(action),
        "actor": (actor or "local").strip()[:80],
        "target": str(target),
        "status": str(status),
        "details": details or {},
    }
    try:
        ws.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        with ws.audit_log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        # Audit logging should never crash core CLI workflows on read-only mounts
        pass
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
    saved = read_json(ws.policy_config, {}) or {}
    if isinstance(saved, dict):
        base.update(saved)
    return base


def update_policy(ws: WorkspacePaths, patch: dict[str, Any], *, actor: str = "local") -> dict[str, Any]:
    current = get_policy(ws)
    allowed_keys = set(default_policy_config().keys()) - {"schema_version"}
    for k, v in patch.items():
        if k not in allowed_keys:
            continue
        if k in ("allowed_source_domains", "blocked_source_domains", "blocked_licenses"):
            if isinstance(v, list):
                current[k] = sorted({str(x).strip().lower() for x in v if str(x).strip()})
        elif k in ("require_review_for_medium", "block_high_risk_override", "require_approved_for_deploy"):
            current[k] = bool(v)
        elif k == "max_profile_metadata_tokens":
            current[k] = max(100, int(v))
        elif k == "max_collision_jaccard":
            val = float(v)
            current[k] = max(0.05, min(1.0, val))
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
    parsed = urlparse(url)
    return (parsed.hostname or "").strip().lower()


def _is_approval_stale(ws: WorkspacePaths, meta: dict[str, Any]) -> tuple[bool, bool]:
    """Return (security_review_stale, governance_approval_stale)."""
    v = meta.get("active_variant", "upstream")
    vdir = ws.skill_variant_dir(meta["id"], v)
    cur_hash = hash_directory(vdir) if vdir.exists() else ""

    sec = meta.get("security") or {}
    rev_hash = str(sec.get("reviewed_hash") or "")
    sec_stale = bool(sec.get("reviewed") and rev_hash and cur_hash and rev_hash != cur_hash)

    gov = meta.get("governance") or {}
    app_hash = str(gov.get("approved_hash") or "")
    gov_stale = bool(gov.get("approval_status") == "approved" and app_hash and cur_hash and app_hash != cur_hash)
    return sec_stale, gov_stale


def evaluate_skill_policy(ws: WorkspacePaths, meta: dict[str, Any], *, policy: dict[str, Any] | None = None) -> dict[str, Any]:
    pol = policy or get_policy(ws)
    violations: list[dict[str, str]] = []

    sid = meta.get("id", "")
    v = meta.get("active_variant", "upstream")
    src = meta.get("source") or {}
    url = str(src.get("url") or "")
    domain = _extract_source_domain(url)
    lic = str(src.get("license") or "").strip().lower()

    allowed = [d.lower() for d in (pol.get("allowed_source_domains") or [])]
    blocked = [d.lower() for d in (pol.get("blocked_source_domains") or [])]
    if domain:
        if any(domain == b or domain.endswith("." + b) for b in blocked):
            violations.append(
                {
                    "code": "SOURCE_DOMAIN_BLOCKED",
                    "severity": "high",
                    "message": f"来源域名 `{domain}` 在企业黑名单中。",
                }
            )
        if allowed and not any(domain == a or domain.endswith("." + a) for a in allowed):
            violations.append(
                {
                    "code": "SOURCE_DOMAIN_NOT_ALLOWED",
                    "severity": "high",
                    "message": f"来源域名 `{domain}` 不在企业白名单（{', '.join(allowed)}）中。",
                }
            )

    blocked_lics = [x.lower() for x in (pol.get("blocked_licenses") or [])]
    if lic and any(b in lic for b in blocked_lics):
        violations.append(
            {
                "code": "LICENSE_BLOCKED",
                "severity": "high",
                "message": f"许可证 `{src.get('license')}` 被企业策略禁止使用。",
            }
        )

    sec_map = meta.get("security") or {}
    sec_v = sec_map.get(v) or sec_map.get("upstream") or {}
    risk = str(sec_v.get("risk_level", "low"))
    sec_stale, gov_stale = _is_approval_stale(ws, meta)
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


def update_governance(
    ws: WorkspacePaths,
    skill_id: str,
    *,
    owner: str | None = None,
    department: str | None = None,
    roles: list[str] | None = None,
    visibility: str | None = None,
    approval_status: str | None = None,
    reviewer: str = "",
    review_note: str = "",
    actor: str = "local",
) -> dict[str, Any]:
    """Update enterprise ownership, role tags, visibility, and hash-bound approval status."""
    meta = _load_meta_or_raise(ws, skill_id)
    gov = dict(meta.get("governance") or {})
    gov.setdefault("owner", "")
    gov.setdefault("department", "")
    gov.setdefault("roles", [])
    gov.setdefault("visibility", "private")
    gov.setdefault("approval_status", "draft")
    gov.setdefault("approved_hash", "")
    gov.setdefault("approved_by", "")
    gov.setdefault("approved_at", "")
    gov.setdefault("approval_note", "")
    gov.setdefault("approval_stale", False)

    if owner is not None:
        gov["owner"] = owner.strip()
    if department is not None:
        gov["department"] = department.strip()
    if roles is not None:
        gov["roles"] = sorted({r.strip().lower() for r in roles if r.strip()})
    if visibility is not None:
        if visibility not in VALID_VISIBILITIES:
            raise SkillBunkerError(f"Invalid visibility `{visibility}`. Must be one of: {', '.join(VALID_VISIBILITIES)}")
        gov["visibility"] = visibility
    if approval_status is not None:
        if approval_status not in VALID_APPROVAL_STATUSES:
            raise SkillBunkerError(
                f"Invalid approval_status `{approval_status}`. Must be one of: {', '.join(VALID_APPROVAL_STATUSES)}"
            )
        gov["approval_status"] = approval_status
        if approval_status == "approved":
            v = meta.get("active_variant", "upstream")
            vdir = ws.skill_variant_dir(skill_id, v)
            gov["approved_hash"] = hash_directory(vdir) if vdir.exists() else ""
            gov["approved_by"] = (reviewer or actor or "local").strip()
            gov["approved_at"] = now_iso()
            gov["approval_note"] = review_note.strip()
            gov["approval_stale"] = False
        elif approval_status in ("draft", "pending_review", "deprecated"):
            gov["approved_hash"] = ""
            gov["approval_stale"] = False
            if review_note:
                gov["approval_note"] = review_note.strip()

    meta["governance"] = gov
    _save_meta(ws, skill_id, meta)
    rebuild_index(ws)
    record_audit_event(
        ws,
        "governance.update",
        actor=actor,
        target=skill_id,
        details={"approval_status": gov["approval_status"], "roles": gov["roles"], "owner": gov["owner"]},
    )
    return {"id": skill_id, "governance": gov}


def _skill_trigger_doc(meta: dict[str, Any]) -> str:
    app = meta.get("applicability") or {}
    parts = [
        meta.get("id", ""),
        meta.get("name", ""),
        meta.get("description", ""),
        meta.get("summary", ""),
        " ".join(meta.get("tags") or []),
        " ".join(app.get("use_when") or []),
        " ".join(app.get("tech_stack") or []),
    ]
    return " ".join(p for p in parts if p)


def eval_skill_triggers(ws: WorkspacePaths, skill_id: str | None = None) -> dict[str, Any]:
    """Offline trigger simulator: test eval_cases.json prompts against the entire vault using bilingual token scoring."""
    all_metas = load_all_metas(ws)
    targets = [_load_meta_or_raise(ws, skill_id)] if skill_id else all_metas
    corpus = [
        (m["id"], _skill_trigger_doc(m))
        for m in all_metas
        if m.get("status") not in ("rejected", "archived") or (skill_id and m["id"] == skill_id)
    ]

    results: list[dict[str, Any]] = []
    total_pos = 0
    total_pos_hit = 0
    total_neg = 0
    total_neg_pass = 0

    for meta in targets:
        sid = meta["id"]
        ec_path = ws.skill_reports_dir(sid) / "eval_cases.json"
        ec = read_json(ec_path, {}) or {}
        should_trigger = [str(x).strip() for x in (ec.get("should_trigger") or []) if str(x).strip()]
        should_not = [str(x).strip() for x in (ec.get("should_not_trigger") or []) if str(x).strip()]
        if not should_trigger and not should_not:
            results.append(
                {
                    "skill_id": sid,
                    "has_cases": False,
                    "positive_total": 0,
                    "positive_hits": 0,
                    "negative_total": 0,
                    "negative_passes": 0,
                    "pass_rate": None,
                    "details": [],
                }
            )
            continue

        pos_hits = 0
        neg_passes = 0
        details: list[dict[str, Any]] = []

        for prompt in should_trigger:
            scored = sorted(
                ((other_id, round(score_text_overlap(prompt, doc), 4)) for other_id, doc in corpus),
                key=lambda x: x[1],
                reverse=True,
            )
            self_score = next((s for oid, s in scored if oid == sid), 0.0)
            top_id, top_score = scored[0] if scored else ("", 0.0)
            hit = self_score > 0 and (top_id == sid or self_score >= top_score * 0.7)
            stolen_by = top_id if (top_id and top_id != sid and top_score > self_score * 1.15) else None
            if hit:
                pos_hits += 1
            details.append(
                {
                    "type": "should_trigger",
                    "prompt": prompt,
                    "passed": hit,
                    "self_score": self_score,
                    "top_match": top_id,
                    "top_score": top_score,
                    "stolen_by": stolen_by,
                }
            )

        for prompt in should_not:
            scored = sorted(
                ((other_id, round(score_text_overlap(prompt, doc), 4)) for other_id, doc in corpus),
                key=lambda x: x[1],
                reverse=True,
            )
            self_score = next((s for oid, s in scored if oid == sid), 0.0)
            top_id, top_score = scored[0] if scored else ("", 0.0)
            false_positive = self_score >= 0.18 and top_id == sid
            if not false_positive:
                neg_passes += 1
            details.append(
                {
                    "type": "should_not_trigger",
                    "prompt": prompt,
                    "passed": not false_positive,
                    "self_score": self_score,
                    "top_match": top_id,
                    "top_score": top_score,
                    "stolen_by": None,
                }
            )

        total_cases = len(should_trigger) + len(should_not)
        passed_cases = pos_hits + neg_passes
        total_pos += len(should_trigger)
        total_pos_hit += pos_hits
        total_neg += len(should_not)
        total_neg_pass += neg_passes

        results.append(
            {
                "skill_id": sid,
                "has_cases": True,
                "positive_total": len(should_trigger),
                "positive_hits": pos_hits,
                "negative_total": len(should_not),
                "negative_passes": neg_passes,
                "pass_rate": round(passed_cases / total_cases, 3) if total_cases else None,
                "details": details,
            }
        )

    grand_total = total_pos + total_neg
    grand_pass = total_pos_hit + total_neg_pass
    return {
        "skill_count": len(results),
        "positive_total": total_pos,
        "positive_hits": total_pos_hit,
        "negative_total": total_neg,
        "negative_passes": total_neg_pass,
        "overall_pass_rate": round(grand_pass / grand_total, 3) if grand_total else None,
        "results": results,
    }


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


def get_enterprise_insights(ws: WorkspacePaths) -> dict[str, Any]:
    """Aggregate enterprise governance KPIs, role coverage, approval funnel, token hotspots, and recent audit trail."""
    metas = load_all_metas(ws)
    pol = get_policy(ws)

    funnel = {"draft": 0, "pending_review": 0, "approved": 0, "deprecated": 0, "stale": 0}
    role_counts: dict[str, int] = {r: 0 for r in ENTERPRISE_ROLES}
    compliant_count = 0
    rated_scores: list[float] = []
    token_items: list[dict[str, Any]] = []
    risk_counts = {"low": 0, "medium": 0, "high": 0}

    for m in metas:
        gov = m.get("governance") or {}
        st = str(gov.get("approval_status", "draft"))
        if st in funnel:
            funnel[st] += 1
        sec_stale, gov_stale = _is_approval_stale(ws, m)
        if sec_stale or gov_stale:
            funnel["stale"] += 1
        for r in gov.get("roles") or []:
            role_counts[r] = role_counts.get(r, 0) + 1

        if evaluate_skill_policy(ws, m, policy=pol)["compliant"]:
            compliant_count += 1

        ov = (m.get("rating") or {}).get("overall")
        if ov is not None:
            try:
                rated_scores.append(float(ov))
            except (TypeError, ValueError):
                pass

        v = m.get("active_variant", "upstream")
        sec = (m.get("security") or {}).get(v) or (m.get("security") or {}).get("upstream") or {}
        risk = str(sec.get("risk_level", "low"))
        risk_counts[risk] = risk_counts.get(risk, 0) + 1

        met = (m.get("metrics") or {}).get(v) or (m.get("metrics") or {}).get("upstream") or {}
        token_items.append(
            {
                "id": m["id"],
                "metadata_tokens": int(met.get("metadata_tokens", 0) or 0),
                "total_bundle_tokens": int(met.get("total_bundle_tokens", 0) or 0),
                "category": m.get("category", "other/uncategorized"),
                "status": m.get("status", "inbox"),
            }
        )

    token_items.sort(key=lambda x: x["metadata_tokens"], reverse=True)
    compliance_rate = round(compliant_count / len(metas), 3) if metas else 1.0
    avg_rating = round(sum(rated_scores) / len(rated_scores), 2) if rated_scores else None
    recent_audit = list_audit_events(ws, limit=20)["events"]

    return {
        "total_skills": len(metas),
        "policy_mode": pol.get("mode", "personal"),
        "org_name": pol.get("org_name", ""),
        "compliance_rate": compliance_rate,
        "compliant_count": compliant_count,
        "avg_rating": avg_rating,
        "risk_counts": risk_counts,
        "approval_funnel": funnel,
        "role_coverage": role_counts,
        "top_token_skills": token_items[:10],
        "recent_audit_events": recent_audit,
    }
