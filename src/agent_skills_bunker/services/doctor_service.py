"""Workspace health checker and auto-repair (skill-bunker doctor [--fix])."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..frontmatter import parse_skill_md
from ..fs_utils import atomic_write_json, read_json
from ..paths import WorkspacePaths, is_protected_meta_skill
from .deploy_service import check_deployments
from .index_service import load_all_metas, load_comparisons, rebuild_index
from .library_service import _save_meta, inspect_variant_dir


def run_doctor(ws: WorkspacePaths, *, fix: bool = False) -> dict[str, Any]:
    """Audit vault consistency and optionally auto-fix stale hashes/metrics, dangling links, and stale mounts."""
    issues: list[dict[str, Any]] = []
    fixes: list[str] = []

    metas = load_all_metas(ws)
    meta_by_id = {m["id"]: m for m in metas}
    valid_comp_slugs = {c["slug"] for c in load_comparisons(ws)}

    # 1. Check each skill's hashes, metrics, security, and cross-references
    for meta in metas:
        sid = meta["id"]
        dirty = False
        for variant in ("upstream", "custom"):
            vdir = ws.skill_variant_dir(sid, variant)
            if not vdir.exists():
                continue
            insp = inspect_variant_dir(ws, vdir)
            key = "upstream_hash" if variant == "upstream" else "custom_hash"
            recorded = (meta.get("fingerprints") or {}).get(key)
            if recorded != insp["dir_hash"]:
                issues.append(
                    {
                        "kind": "stale_variant_hash",
                        "skill_id": sid,
                        "variant": variant,
                        "message": f"`{sid}/{variant}` files changed on disk since last scan.",
                    }
                )
                if fix:
                    meta["fingerprints"][key] = insp["dir_hash"]
                    if variant == "upstream":
                        meta["fingerprints"]["upstream_content_hash"] = insp["content_hash"]
                    meta["metrics"][variant] = insp["metrics"]
                    meta["environment"][variant] = insp["environment"]
                    meta["security"][variant] = insp["security"]
                    if variant == meta.get("active_variant") and (vdir / "SKILL.md").is_file():
                        fm = parse_skill_md(vdir / "SKILL.md")
                        if fm.description:
                            meta["description"] = fm.description
                    dirty = True
                    fixes.append(f"Refreshed hashes, metrics, and security scan for `{sid}/{variant}`.")

        # Dangling curation references
        cur = meta.setdefault("curation", {})
        sup = cur.get("superseded_by")
        if sup and sup not in meta_by_id:
            issues.append(
                {
                    "kind": "dangling_superseded_by",
                    "skill_id": sid,
                    "message": f"`{sid}` references missing superseded_by `{sup}`.",
                }
            )
            if fix:
                cur["superseded_by"] = None
                dirty = True
                fixes.append(f"Cleared dangling superseded_by `{sup}` on `{sid}`.")

        bad_comps = [c for c in (cur.get("compared_in") or []) if c not in valid_comp_slugs]
        if bad_comps:
            issues.append(
                {
                    "kind": "dangling_comparison",
                    "skill_id": sid,
                    "message": f"`{sid}` references missing comparison report(s): {', '.join(bad_comps)}.",
                }
            )
            if fix:
                cur["compared_in"] = [c for c in (cur.get("compared_in") or []) if c in valid_comp_slugs]
                dirty = True
                fixes.append(f"Removed dangling compared_in entries on `{sid}`.")

        if dirty:
            _save_meta(ws, sid, meta)

    # 2. Check active.json vs .agents/skills/
    active_state = read_json(ws.active_json, {"active": {}}) or {"active": {}}
    active_map: dict[str, Any] = dict(active_state.get("active") or {})
    stale_active = [sid for sid in active_map if not (ws.agents_skills_dir / sid).exists()]
    for sid in stale_active:
        issues.append(
            {
                "kind": "stale_active_record",
                "skill_id": sid,
                "message": f"`{sid}` is listed in active.json but missing from .agents/skills/.",
            }
        )
        if fix:
            active_map.pop(sid, None)
            fixes.append(f"Removed stale active.json entry `{sid}`.")
    if fix and stale_active:
        atomic_write_json(ws.active_json, {"active": active_map})

    # Detect unmanaged wild skills sitting inside .agents/skills/
    dep_report = check_deployments(ws)
    managed_agent_paths: set[str] = set()
    for d in dep_report["deployments"]:
        if d.get("state") != "missing" and d.get("target_path"):
            try:
                managed_agent_paths.add(str(Path(d["target_path"]).expanduser().resolve()))
            except OSError:
                managed_agent_paths.add(str(d["target_path"]))

    if ws.agents_skills_dir.exists():
        for child in sorted(ws.agents_skills_dir.iterdir(), key=lambda p: p.name.lower()):
            if not child.is_dir() or not (child / "SKILL.md").is_file():
                continue
            if is_protected_meta_skill(child.name) or child.name in active_map:
                continue
            try:
                resolved_child = str(child.resolve())
            except OSError:
                resolved_child = str(child)
            if resolved_child in managed_agent_paths:
                continue
            issues.append(
                {
                    "kind": "unmanaged_agent_skill",
                    "skill_id": child.name,
                    "message": f"Unmanaged skill `{child.name}` found in .agents/skills/. Run `skill-bunker ingest` to move it into cold storage.",
                }
            )

    # 3. Check missing deployment targets
    for d in dep_report["deployments"]:
        if d["state"] in ("missing", "source_missing", "drifted"):
            issues.append(
                {
                    "kind": f"deployment_{d['state']}",
                    "skill_id": d["skill_id"],
                    "target_alias": d["target_alias"],
                    "message": f"Deployment `{d['skill_id']}` -> `{d['target_alias']}` is `{d['state']}` ({d['target_path']}).",
                }
            )

    if fix:
        rebuild_index(ws)

    return {
        "healthy": len(issues) == 0,
        "issue_count": len(issues),
        "issues": issues,
        "fixed_count": len(fixes),
        "fixes": fixes,
    }
