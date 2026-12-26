"""On-demand trial activation/deactivation in .agents/skills/ with Security Gate and bunker-* protection."""

from __future__ import annotations

from typing import Any

from ..fs_utils import (
    atomic_write_json,
    copy_directory,
    create_link_mount,
    normalize_deploy_mode,
    read_json,
    read_json_strict,
    safe_remove_child,
)
from ..models import SecurityGateError, SkillBunkerError, now_iso
from ..paths import WorkspacePaths, is_protected_meta_skill
from ..templates import default_bunker_config
from .index_service import rebuild_index
from .library_service import _load_meta_or_raise, inspect_variant_dir


def enforce_security_gate(
    ws: WorkspacePaths,
    meta: dict[str, Any],
    variant: str,
    *,
    allow_high_risk: bool = False,
) -> dict[str, Any]:
    """Re-scan target variant and enforce security gate + enterprise policy (block_high_risk_override, live approval hash)."""
    vdir = ws.skill_variant_dir(meta["id"], variant)
    if not vdir.exists():
        raise SkillBunkerError(
            f"Variant `{variant}` directory does not exist for skill `{meta['id']}` (pruned={meta.get('pruned')})."
        )
    insp = inspect_variant_dir(ws, vdir)
    from .governance_service import get_policy

    pol = get_policy(ws)
    eff_allow_high = allow_high_risk
    if allow_high_risk and pol.get("block_high_risk_override"):
        eff_allow_high = False

    sec = insp["security"]
    sec_meta = meta.get("security") or {}
    reviewed = bool(sec_meta.get("reviewed", False))
    rev_hashes = sec_meta.get("reviewed_hashes") or {}
    reviewed_hash = str(rev_hashes.get(variant) or sec_meta.get("reviewed_hash") or "")
    approval_stale = bool(reviewed and reviewed_hash and reviewed_hash != insp["dir_hash"])
    effective_reviewed = reviewed and not approval_stale
    if sec["risk_level"] == "high" and not effective_reviewed and not eff_allow_high:
        high_findings = [f for f in sec["findings"] if f["severity"] == "high"]
        reason = (
            "Previously approved hash no longer matches current files on disk (approval stale)."
            if approval_stale
            else f"{len(high_findings)} high-risk finding(s)."
        )
        override_note = (
            " Enterprise policy `block_high_risk_override` forbids --allow-high-risk."
            if (allow_high_risk and pol.get("block_high_risk_override"))
            else " or pass --allow-high-risk."
        )
        raise SecurityGateError(
            f"Security gate blocked `{meta['id']}` ({variant}): {reason} "
            f"Inspect via `skill-bunker audit {meta['id']}`, fix in custom/, run `skill-bunker risk-review {meta['id']} --approved`,{override_note}",
            details={
                "skill_id": meta["id"],
                "variant": variant,
                "risk_level": "high",
                "approval_stale": approval_stale,
                "findings": high_findings,
            },
        )
    if pol.get("require_review_for_medium") and sec["risk_level"] == "medium" and not effective_reviewed:
        raise SecurityGateError(
            f"Policy gate blocked `{meta['id']}` ({variant}): medium-risk skill requires manual review (`risk-review`).",
            details={"skill_id": meta["id"], "variant": variant, "risk_level": "medium", "reason": "MEDIUM_RISK_UNREVIEWED"},
        )
    return insp


def list_active(ws: WorkspacePaths) -> dict[str, Any]:
    state = read_json(ws.active_json, {"active": {}}) or {"active": {}}
    active = state.get("active") or {}
    items = []
    for sid, entry in sorted(active.items()):
        mount_path = ws.agents_skills_dir / sid
        items.append({**entry, "id": sid, "present_on_disk": mount_path.exists()})
    return {"count": len(items), "active": items}


def activate_skill(
    ws: WorkspacePaths,
    skill_id: str,
    *,
    variant: str | None = None,
    mode: str | None = None,
    allow_high_risk: bool = False,
    actor: str = "local",
) -> dict[str, Any]:
    if is_protected_meta_skill(skill_id):
        raise SkillBunkerError(f"`{skill_id}` is a built-in permanent lab meta-skill and is always active.")

    meta = _load_meta_or_raise(ws, skill_id)
    chosen_variant = variant or meta.get("active_variant", "upstream")
    enforce_security_gate(ws, meta, chosen_variant, allow_high_risk=allow_high_risk)

    bunker_cfg = read_json(ws.bunker_config, default_bunker_config()) or default_bunker_config()
    req_mode = normalize_deploy_mode(mode, default=bunker_cfg.get("default_activate_mode", "copy"))

    src_dir = ws.skill_variant_dir(skill_id, chosen_variant)
    dst_dir = ws.agents_skills_dir / skill_id

    warning = None
    if req_mode == "link":
        actual_mode, warning = create_link_mount(src_dir, dst_dir)
    else:
        copy_directory(src_dir, dst_dir)
        actual_mode = "copy"

    state = read_json(ws.active_json, {"active": {}}) or {"active": {}}
    state.setdefault("active", {})[skill_id] = {
        "variant": chosen_variant,
        "mode": actual_mode,
        "mount_path": str(dst_dir),
        "activated_at": now_iso(),
    }
    atomic_write_json(ws.active_json, state)
    rebuild_index(ws, only_skill_id=skill_id)
    from .governance_service import record_audit_event

    record_audit_event(ws, "skill.activate", actor=actor, target=skill_id, details={"variant": chosen_variant})

    return {
        "id": skill_id,
        "variant": chosen_variant,
        "mode": actual_mode,
        "mount_path": str(dst_dir),
        "warning": warning,
        "note": "💡 提示：已挂载到实验室 .agents/skills/ 试用区。多数 AI 工具会缓存当前会话的 Skill 列表，若本对话未自动触发，请「新开一个对话」或让 AI 先读取刚挂载的 SKILL.md。",
    }


def deactivate_skill(
    ws: WorkspacePaths,
    skill_id: str | None = None,
    *,
    all_skills: bool = False,
    actor: str = "local",
) -> dict[str, Any]:
    state = read_json(ws.active_json, {"active": {}}) or {"active": {}}
    active_map: dict[str, Any] = dict(state.get("active") or {})

    if not all_skills and not skill_id:
        raise SkillBunkerError("Provide a skill_id or pass --all to deactivate all trial skills.")

    if skill_id and is_protected_meta_skill(skill_id):
        raise SkillBunkerError(f"Refused to deactivate protected built-in meta-skill: `{skill_id}`.")

    to_remove = list(active_map.keys()) if all_skills else [skill_id]  # type: ignore[list-item]
    removed: list[str] = []
    for sid in to_remove:
        if is_protected_meta_skill(sid):
            continue
        mount_path = ws.agents_skills_dir / sid
        if mount_path.exists() or mount_path.is_symlink():
            safe_remove_child(mount_path, ws.agents_skills_dir)
        active_map.pop(sid, None)
        removed.append(sid)

    state["active"] = active_map
    atomic_write_json(ws.active_json, state)
    rebuild_index(ws, only_skill_id=None if all_skills else skill_id)
    from .governance_service import record_audit_event

    record_audit_event(
        ws,
        "skill.deactivate_all" if all_skills else "skill.deactivate",
        actor=actor,
        target="*" if all_skills else str(skill_id),
    )
    return {"deactivated_count": len(removed), "deactivated": removed}
