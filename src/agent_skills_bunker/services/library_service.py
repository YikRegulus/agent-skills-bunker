"""Core library service: metadata CRUD, security audit, risk review, upstream updates, and catalog brief."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Any

from ..analyzer import compute_variant_metrics, estimate_tokens
from ..auditor import check_local_cli_availability, detect_environment, scan_security
from ..frontmatter import parse_skill_md
from ..fs_utils import (
    atomic_write_json,
    atomic_write_text,
    copy_directory,
    hash_directory,
    hash_normalized_content,
    read_json,
    safe_fetch_url,
)
from ..models import (
    SkillBunkerError,
    SkillNotFoundError,
    VALID_EVAL_LEVELS,
    VALID_SKILL_TYPES,
    VALID_STAGES,
    VALID_STATUSES,
    active_variant_section,
    category_matches,
    now_iso,
)
from ..paths import WorkspacePaths
from .index_service import load_all_metas, rebuild_index

def _load_meta_or_raise(ws: WorkspacePaths, skill_id: str) -> dict[str, Any]:
    path = ws.skill_meta(skill_id)
    if not path.is_file():
        raise SkillNotFoundError(f"Skill not found in vault: {skill_id}")
    data = read_json(path)
    if not isinstance(data, dict):
        raise SkillBunkerError(f"Corrupted meta.json for skill: {skill_id}")
    return data


def _save_meta(ws: WorkspacePaths, skill_id: str, meta: dict[str, Any]) -> None:
    atomic_write_json(ws.skill_meta(skill_id), meta)


def inspect_variant_dir(ws: WorkspacePaths, variant_dir: Path) -> dict[str, Any]:
    """Compute hashes, metrics, security audit, and environment metadata for a variant dir."""
    return {
        "dir_hash": hash_directory(variant_dir),
        "content_hash": hash_normalized_content(variant_dir),
        "metrics": compute_variant_metrics(variant_dir),
        "security": scan_security(variant_dir, ws.audit_rules_config),
        "environment": detect_environment(variant_dir),
    }


def check_updates(ws: WorkspacePaths, *, skill_id: str | None = None) -> dict[str, Any]:
    """Fast remote commit check via `git ls-remote` (or GitHub REST API when Git is unavailable)."""
    from .intake_service import _extract_github_owner_repo, _fetch_github_head_commit

    metas = [_load_meta_or_raise(ws, skill_id)] if skill_id else load_all_metas(ws)
    checked: list[dict[str, Any]] = []
    updates_available: list[dict[str, Any]] = []
    git_bin = shutil.which("git")

    for meta in metas:
        src = meta.get("source") or {}
        if src.get("type") not in ("git", "npx") or not src.get("url"):
            continue
        url = src["url"]
        ref = src.get("ref") or "HEAD"
        local_commit = src.get("commit", "")
        remote_commit = ""
        err_msg: str | None = None

        if git_bin:
            git_env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
            try:
                proc = subprocess.run(
                    [git_bin, "-c", "credential.interactive=never", "ls-remote", url, ref],
                    env=git_env,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=30,
                )
                if proc.returncode != 0 or not proc.stdout.strip():
                    proc = subprocess.run(
                        [git_bin, "-c", "credential.interactive=never", "ls-remote", url, "HEAD"],
                        env=git_env,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=30,
                    )
                if proc.returncode == 0 and proc.stdout.strip():
                    remote_commit = proc.stdout.strip().splitlines()[0].split()[0]
                else:
                    err_msg = proc.stderr.strip() or "Unable to query remote via git ls-remote"
            except subprocess.TimeoutExpired:
                err_msg = "git ls-remote timed out"
        else:
            owner, repo = _extract_github_owner_repo(url)
            if owner and repo:
                api_ref = None if ref == "HEAD" else ref
                _resolved_ref, remote_commit = _fetch_github_head_commit(owner, repo, ref=api_ref)
                if not remote_commit:
                    err_msg = "Unable to query GitHub API for latest commit (check network or GITHUB_TOKEN)."
            else:
                err_msg = "Git is not installed and source URL is not a GitHub repository."

        has_update = bool(remote_commit and local_commit and remote_commit != local_commit)
        baseline_unknown = bool(remote_commit and not local_commit)
        entry = {
            "id": meta["id"],
            "url": url,
            "ref": ref,
            "local_commit": local_commit,
            "remote_commit": remote_commit,
            "has_update": has_update,
            "baseline_unknown": baseline_unknown,
            "error": None if remote_commit else err_msg,
        }
        checked.append(entry)
        if has_update:
            updates_available.append(entry)

    return {
        "checked_count": len(checked),
        "updates_count": len(updates_available),
        "updates": updates_available,
        "results": checked,
    }


def update_upstream(ws: WorkspacePaths, skill_id: str) -> dict[str, Any]:
    """Re-fetch upstream snapshot for a skill without overwriting custom/ or base/."""
    from .intake_service import _git_clone_shallow, parse_url_source

    meta = _load_meta_or_raise(ws, skill_id)
    src = meta.get("source") or {}
    stype = src.get("type")
    if stype not in ("git", "url", "local"):
        raise SkillBunkerError(f"Skill `{skill_id}` has source type `{stype}` which does not support upstream update.")

    old_hash = (meta.get("fingerprints") or {}).get("upstream_hash")
    upstream_dir = ws.skill_variant_dir(skill_id, "upstream")

    with tempfile.TemporaryDirectory(prefix="skill_bunker_upd_") as tmp:
        tmp_path = Path(tmp)
        new_commit = src.get("commit", "")
        if stype == "git":
            clone_dir = (tmp_path / "repo").resolve()
            ref, new_commit = _git_clone_shallow(src["url"], clone_dir, ref=src.get("ref") or None, ws=ws)
            subpath = src.get("subpath") or ""
            new_src = (clone_dir / subpath).resolve() if subpath else clone_dir
            if not (new_src / "SKILL.md").is_file():
                raise SkillBunkerError(f"SKILL.md no longer exists at subpath `{subpath}` in {src['url']}")
            copy_directory(new_src, upstream_dir)
            src["ref"] = ref
            src["commit"] = new_commit
        elif stype == "url":
            parsed = parse_url_source(src["url"])
            raw_url = parsed.get("raw_url", src["url"])
            raw_bytes = safe_fetch_url(
                raw_url,
                allow_http=False,
                max_bytes=10 * 1024 * 1024,
                timeout=30,
                headers={"User-Agent": "skill-bunker/0.2"},
            )
            content = raw_bytes.decode("utf-8", errors="replace")
            prefix = raw_bytes[:512].lstrip().lower()
            if prefix.startswith((b"<!doctype html", b"<html")):
                raise SkillBunkerError(
                    f"目标链接返回的是 HTML 网页而非原始 SKILL.md：{raw_url}"
                )
            upstream_dir.mkdir(parents=True, exist_ok=True)
            atomic_write_text(upstream_dir / "SKILL.md", content)
        elif stype == "local":
            local_src = Path(src["url"])
            if not local_src.exists():
                raise SkillBunkerError(f"Original local path no longer exists: {local_src}")
            copy_directory(local_src, upstream_dir)

    fm = parse_skill_md(upstream_dir / "SKILL.md")
    insp = inspect_variant_dir(ws, upstream_dir)
    changed = insp["dir_hash"] != old_hash

    meta["pruned"] = False
    if not meta.get("has_custom"):
        meta["description"] = fm.description or meta.get("description", "")
    meta["source"]["updated_at"] = now_iso()
    meta["fingerprints"]["upstream_hash"] = insp["dir_hash"]
    meta["fingerprints"]["upstream_content_hash"] = insp["content_hash"]
    meta["metrics"]["upstream"] = insp["metrics"]
    meta["environment"]["upstream"] = insp["environment"]
    meta["security"]["upstream"] = insp["security"]

    if meta.get("has_custom"):
        base_hash = meta["fingerprints"].get("custom_base_hash")
        meta["upstream_updated"] = bool(base_hash and insp["dir_hash"] != base_hash)
    else:
        meta["upstream_updated"] = False

    _save_meta(ws, skill_id, meta)
    rebuild_index(ws)
    return {
        "id": skill_id,
        "changed": changed,
        "upstream_updated": meta["upstream_updated"],
        "old_hash": old_hash,
        "new_hash": insp["dir_hash"],
        "commit": meta["source"].get("commit", ""),
        "risk_level": insp["security"]["risk_level"],
    }


def audit_skill(ws: WorkspacePaths, skill_id: str, *, variant: str | None = None) -> dict[str, Any]:
    meta = _load_meta_or_raise(ws, skill_id)
    v = variant or meta.get("active_variant", "upstream")
    vdir = ws.skill_variant_dir(skill_id, v)
    if not vdir.exists():
        raise SkillBunkerError(f"Variant `{v}` does not exist for skill `{skill_id}`.")

    insp = inspect_variant_dir(ws, vdir)
    meta["metrics"][v] = insp["metrics"]
    meta["environment"][v] = insp["environment"]
    meta["security"][v] = insp["security"]
    if v == "upstream":
        meta["fingerprints"]["upstream_hash"] = insp["dir_hash"]
        meta["fingerprints"]["upstream_content_hash"] = insp["content_hash"]
    elif v == "custom":
        meta["fingerprints"]["custom_hash"] = insp["dir_hash"]

    reviewed = bool(meta["security"].get("reviewed", False))
    rev_hashes = meta["security"].get("reviewed_hashes") or {}
    reviewed_hash = str(rev_hashes.get(v) or (meta["security"].get("reviewed_hash") if v == meta.get("active_variant", "upstream") else "") or "")
    approval_stale = bool(reviewed and reviewed_hash and reviewed_hash != insp["dir_hash"])
    meta["security"]["approval_stale"] = approval_stale

    gov = meta.get("governance") or {}
    app_hashes = gov.get("approved_hashes") or {}
    approved_hash = str(app_hashes.get(v) or (gov.get("approved_hash") if v == meta.get("active_variant", "upstream") else "") or "")
    if gov.get("approval_status") == "approved" and approved_hash and approved_hash != insp["dir_hash"]:
        gov["approval_stale"] = True
        meta["governance"] = gov

    _save_meta(ws, skill_id, meta)
    rebuild_index(ws, only_skill_id=skill_id)

    cli_check = check_local_cli_availability(insp["environment"].get("detected_cli_tools", []))
    return {
        "id": skill_id,
        "variant": v,
        "security": insp["security"],
        "reviewed": reviewed and not approval_stale,
        "approval_stale": approval_stale,
        "reviewed_hash": reviewed_hash,
        "reviewed_by": meta["security"].get("reviewed_by", ""),
        "reviewed_at": meta["security"].get("reviewed_at", ""),
        "environment": insp["environment"],
        "local_cli": cli_check,
        "metrics": insp["metrics"],
    }


def review_risk(
    ws: WorkspacePaths,
    skill_id: str,
    *,
    approved: bool = True,
    note: str = "",
    reviewer: str = "local",
) -> dict[str, Any]:
    meta = _load_meta_or_raise(ws, skill_id)
    v = meta.get("active_variant", "upstream")
    reviewed_hashes: dict[str, str] = {}
    if approved:
        for var in ("upstream", "custom"):
            vdir = ws.skill_variant_dir(skill_id, var)
            if vdir.exists():
                reviewed_hashes[var] = hash_directory(vdir)
    current_hash = reviewed_hashes.get(v, "")
    ts = now_iso()
    meta["security"]["reviewed"] = bool(approved)
    meta["security"]["reviewed_note"] = note
    meta["security"]["reviewed_hash"] = current_hash if approved else ""
    meta["security"]["reviewed_hashes"] = reviewed_hashes if approved else {}
    meta["security"]["reviewed_by"] = reviewer if approved else ""
    meta["security"]["reviewed_at"] = ts if approved else ""
    meta["security"]["approval_stale"] = False
    _save_meta(ws, skill_id, meta)
    rebuild_index(ws, only_skill_id=skill_id)
    from .governance_service import record_audit_event

    record_audit_event(
        ws,
        "skill.risk_review",
        actor=reviewer or "local",
        target=skill_id,
        details={"approved": bool(approved), "note": note},
    )
    return {
        "id": skill_id,
        "reviewed": meta["security"]["reviewed"],
        "reviewed_note": note,
        "reviewed_hash": meta["security"]["reviewed_hash"],
        "reviewed_hashes": meta["security"]["reviewed_hashes"],
        "reviewed_by": meta["security"]["reviewed_by"],
        "reviewed_at": meta["security"]["reviewed_at"],
    }


def update_meta(
    ws: WorkspacePaths,
    skill_id: str,
    *,
    summary: str | None = None,
    category: str | None = None,
    tags: list[str] | None = None,
    status: str | None = None,
    eval_level: str | None = None,
    pinned: bool | None = None,
    pairs_with: list[str] | None = None,
    conflicts_with: list[str] | None = None,
    rating: dict[str, float | None] | None = None,
    applicability: dict[str, Any] | None = None,
    caveats: list[str] | None = None,
    notes: str | None = None,
    active_variant: str | None = None,
) -> dict[str, Any]:
    meta = _load_meta_or_raise(ws, skill_id)

    if summary is not None:
        meta["summary"] = summary.strip()
    if category is not None:
        meta["category"] = category.strip()
    if tags is not None:
        meta["tags"] = sorted({t.strip().lower() for t in tags if t.strip()})
    if status is not None:
        if status not in VALID_STATUSES:
            raise SkillBunkerError(f"Invalid status `{status}`. Allowed: {', '.join(VALID_STATUSES)}")
        meta["status"] = status
    if eval_level is not None:
        lvl = eval_level.upper()
        if lvl not in VALID_EVAL_LEVELS:
            raise SkillBunkerError(f"Invalid eval_level `{eval_level}`. Allowed: {', '.join(VALID_EVAL_LEVELS)}")
        meta["eval_level"] = lvl
    if rating is not None:
        cur = meta.setdefault("rating", {})
        for k, val in rating.items():
            if k not in ("overall", "safety", "quality", "reliability", "cost"):
                raise SkillBunkerError(f"Unknown rating key: {k}")
            if val is not None and not (1.0 <= float(val) <= 5.0):
                raise SkillBunkerError(f"Rating `{k}` must be between 1 and 5, got {val}")
            cur[k] = round(float(val), 2) if val is not None else None
        # Auto-compute overall if sub-ratings provided and overall not explicitly set
        if "overall" not in rating and cur.get("overall") is None:
            sub_vals = [cur.get(k) for k in ("safety", "quality", "reliability", "cost") if cur.get(k) is not None]
            if sub_vals:
                cur["overall"] = round(sum(sub_vals) / len(sub_vals), 2)
        elif "overall" in rating and rating["overall"] is None:
            cur["overall"] = None
    if applicability is not None:
        app = meta.setdefault("applicability", {})
        for k in ("use_when", "avoid_when", "tech_stack", "workflow_stage"):
            if k in applicability and applicability[k] is not None:
                vals = [str(v).strip() for v in applicability[k] if str(v).strip()]
                if k == "workflow_stage":
                    invalid = [v for v in vals if v not in VALID_STAGES]
                    if invalid:
                        raise SkillBunkerError(f"Invalid workflow_stage: {invalid}. Allowed: {', '.join(VALID_STAGES)}")
                app[k] = vals
        if "skill_type" in applicability and applicability["skill_type"] is not None:
            st = str(applicability["skill_type"]).strip()
            if st and st not in VALID_SKILL_TYPES:
                raise SkillBunkerError(f"Invalid skill_type `{st}`. Allowed: {', '.join(VALID_SKILL_TYPES)}")
            app["skill_type"] = st
    if caveats is not None:
        meta["caveats"] = [c.strip() for c in caveats if c.strip()]
    if pinned is not None:
        meta["pinned"] = bool(pinned)
    if pairs_with is not None:
        cur = meta.setdefault("curation", {})
        cur["pairs_with"] = sorted({p.strip() for p in pairs_with if p.strip() and p.strip() != skill_id})
    if conflicts_with is not None:
        cur = meta.setdefault("curation", {})
        cur["conflicts_with"] = sorted({c.strip() for c in conflicts_with if c.strip() and c.strip() != skill_id})
    if notes is not None:
        meta["notes"] = notes
    if active_variant is not None:
        if active_variant not in ("upstream", "custom"):
            raise SkillBunkerError("active_variant must be `upstream` or `custom`.")
        if active_variant == "custom" and not ws.skill_variant_dir(skill_id, "custom").exists():
            raise SkillBunkerError(f"Skill `{skill_id}` has no custom/ variant yet. Run `skill-bunker customize {skill_id}`.")
        meta["active_variant"] = active_variant

    _save_meta(ws, skill_id, meta)
    rebuild_index(ws, only_skill_id=skill_id)
    return meta


def list_skills(
    ws: WorkspacePaths,
    *,
    category: str | None = None,
    status: str | None = None,
    tag: str | None = None,
    risk: str | None = None,
    eval_level: str | None = None,
    query: str | None = None,
) -> list[dict[str, Any]]:
    metas = load_all_metas(ws)
    out: list[dict[str, Any]] = []
    q = (query or "").strip().lower()
    t_filter = (tag or "").strip().lower()

    for m in metas:
        if category and not category_matches(m.get("category", ""), category):
            continue
        if status and m.get("status") != status:
            continue
        if eval_level and m.get("eval_level", "L0").upper() != eval_level.upper():
            continue
        if t_filter and t_filter not in [x.lower() for x in m.get("tags", [])]:
            continue
        if risk and active_variant_section(m, "security").get("risk_level") != risk.lower():
            continue
        if q:
            app = m.get("applicability") or {}
            hay = " ".join(
                [
                    m.get("id", ""),
                    m.get("name", ""),
                    m.get("summary", ""),
                    m.get("description", ""),
                    m.get("category", ""),
                    " ".join(m.get("tags", [])),
                    " ".join(app.get("use_when", [])),
                    " ".join(app.get("tech_stack", [])),
                ]
            ).lower()
            if q not in hay:
                continue
        out.append(m)
    return out


def get_skill_detail(ws: WorkspacePaths, skill_id: str) -> dict[str, Any]:
    meta = _load_meta_or_raise(ws, skill_id)
    env = active_variant_section(meta, "environment")
    cli_check = check_local_cli_availability(env.get("detected_cli_tools", []))
    active_entry = (read_json(ws.active_json, {"active": {}})["active"] or {}).get(skill_id)
    deployments = [d for d in (read_json(ws.deployments_json, {"deployments": []})["deployments"] or []) if d.get("skill_id") == skill_id]

    reports_dir = ws.skill_reports_dir(skill_id)
    return {
        "meta": meta,
        "local_cli": cli_check,
        "active": active_entry,
        "deployments": deployments,
        "reports": {
            "analysis": str(reports_dir / "analysis.md"),
            "trials": str(reports_dir / "trials.md"),
            "eval_cases": str(reports_dir / "eval_cases.json"),
        },
    }


def export_catalog_brief(
    ws: WorkspacePaths,
    *,
    include_rejected: bool = False,
    category_prefix: str | None = None,
    statuses: list[str] | None = None,
    pinned_only: bool = False,
    compact: bool = False,
) -> dict[str, Any]:
    """Return a compact, LLM-context-friendly capability digest of the vault with optional group/status filters."""
    metas = load_all_metas(ws)
    brief_items: list[dict[str, Any]] = []
    rejected_notes: list[dict[str, Any]] = []
    category_counts: dict[str, int] = {}
    status_filter = {s.strip().lower() for s in (statuses or []) if s.strip()}

    for m in metas:
        status = m.get("status", "inbox")
        cat = m.get("category", "other/uncategorized")
        grp = cat.split("/", 1)[0] if "/" in cat else "other"
        if status != "rejected":
            category_counts[grp] = category_counts.get(grp, 0) + 1

        if category_prefix and not category_matches(cat, category_prefix):
            continue
        if pinned_only and not bool(m.get("pinned", False)):
            continue

        v = m.get("active_variant", "upstream")
        sec = active_variant_section(m, "security")
        env = active_variant_section(m, "environment")
        metrics = active_variant_section(m, "metrics")
        curation = m.get("curation") or {}

        if status == "rejected":
            rejected_notes.append(
                {
                    "id": m["id"],
                    "category": cat,
                    "summary": m.get("summary") or m.get("description", "")[:100],
                    "rejection_reason": curation.get("rejection_reason", ""),
                    "superseded_by": curation.get("superseded_by"),
                }
            )
            if not include_rejected:
                continue

        if status_filter and status.lower() not in status_filter:
            continue

        if compact:
            item: dict[str, Any] = {
                "id": m["id"],
                "pinned": bool(m.get("pinned", False)),
                "category": cat,
                "status": status,
                "eval_level": m.get("eval_level", "L0"),
                "language": env.get("language", "en"),
                "overall_rating": (m.get("rating") or {}).get("overall"),
                "summary": m.get("summary") or m.get("description", "")[:90],
                "use_when": ((m.get("applicability") or {}).get("use_when") or [])[:3],
                "avoid_when": ((m.get("applicability") or {}).get("avoid_when") or [])[:2],
            }
        else:
            item = {
                "id": m["id"],
                "pinned": bool(m.get("pinned", False)),
                "category": cat,
                "status": status,
                "eval_level": m.get("eval_level", "L0"),
                "variant": v,
                "language": env.get("language", "en"),
                "overall_rating": (m.get("rating") or {}).get("overall"),
                "risk_level": sec.get("risk_level", "low"),
                "metadata_tokens": metrics.get("metadata_tokens", 0),
                "summary": m.get("summary") or m.get("description", "")[:140],
                "applicability": m.get("applicability") or {},
                "tags": m.get("tags", []),
                "caveats": m.get("caveats", []),
                "compared_in": curation.get("compared_in", []),
                "pairs_with": curation.get("pairs_with", []),
                "conflicts_with": curation.get("conflicts_with", []),
            }
        brief_items.append(item)

    payload = {
        "skill_count": len(brief_items),
        "total_vault_active": sum(category_counts.values()),
        "category_counts": category_counts,
        "filters": {
            "category": category_prefix,
            "statuses": sorted(status_filter) if status_filter else [],
            "pinned_only": pinned_only,
            "compact": compact,
        },
        "skills": brief_items,
        "rejected_pitfalls": rejected_notes,
    }
    payload["estimated_tokens"] = estimate_tokens(json.dumps(payload, ensure_ascii=False))
    return payload
