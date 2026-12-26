"""Hybrid Profiles (explicit + hierarchical category prefix rules) and curated export + ATTRIBUTIONS."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import shutil
from typing import Any
import uuid

from ..analyzer import compute_budget, detect_collisions
from ..auditor import check_local_cli_availability
from ..fs_utils import atomic_write_json, atomic_write_text, copy_directory, read_json, read_json_strict, remove_mount
from ..models import SkillBunkerError, category_matches, now_iso, slugify
from ..paths import WorkspacePaths
from ..templates import default_bunker_config, default_enterprise_profiles, default_profiles_config
from .activate_service import enforce_security_gate
from .index_service import load_all_metas


BUILTIN_PROFILES = frozenset({"curated-all", "work-essentials", "engineering-core"})


def load_profiles(ws: WorkspacePaths) -> dict[str, Any]:
    data = read_json(ws.profiles_config, default_profiles_config()) or default_profiles_config()
    return dict(data.get("profiles") or {})


def init_enterprise_profiles(ws: WorkspacePaths, *, overwrite: bool = False) -> dict[str, Any]:
    """Inject the 5 enterprise role blueprint profiles into config/profiles.json."""
    profiles = load_profiles(ws)
    presets = default_enterprise_profiles()
    added: list[str] = []
    skipped: list[str] = []
    for name, cfg in presets.items():
        if name in profiles and not overwrite:
            skipped.append(name)
            continue
        profiles[name] = cfg
        added.append(name)
    _save_profiles(ws, profiles)
    return {"added": added, "skipped": skipped, "total_profiles": len(profiles)}


def _save_profiles(ws: WorkspacePaths, profiles: dict[str, Any]) -> None:
    atomic_write_json(ws.profiles_config, {"profiles": profiles})


def _snapshot_profiles_to_trash(ws: WorkspacePaths, profile_name: str, profile_cfg: dict[str, Any]) -> str:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    trash_id = f"profile-delete-{slugify(profile_name)}-{stamp}-{uuid.uuid4().hex[:6]}"
    entry_dir = ws.trash_dir / trash_id
    payload_dir = entry_dir / "payload"
    payload_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(payload_dir / "profile.json", {"name": profile_name, "config": profile_cfg})
    manifest = {
        "trash_id": trash_id,
        "action": "profile-delete",
        "skill_id": profile_name,
        "original_path": str(ws.profiles_config.resolve()),
        "is_file": True,
        "file_name": "profile.json",
        "was_link_mount": False,
        "link_target": "",
        "size_bytes": (payload_dir / "profile.json").stat().st_size,
        "created_at": now_iso(),
        "metadata": {"deleted_profile": profile_name},
    }
    atomic_write_json(entry_dir / "manifest.json", manifest)
    return trash_id


def create_profile(
    ws: WorkspacePaths,
    name: str,
    *,
    description: str = "",
    include: list[str] | None = None,
    exclude: list[str] | None = None,
    statuses: list[str] | None = None,
    categories: list[str] | None = None,
    tags: list[str] | None = None,
    variant_preference: str = "custom_first",
    overwrite: bool = False,
) -> dict[str, Any]:
    """Create a new hybrid Profile in config/profiles.json with skill ID validation."""
    slug = slugify(name)
    if not slug:
        raise SkillBunkerError(f"Invalid profile name: `{name}`.")
    if variant_preference not in ("custom_first", "upstream"):
        raise SkillBunkerError("variant_preference must be `custom_first` or `upstream`.")

    profiles = load_profiles(ws)
    if slug in profiles and not overwrite:
        raise SkillBunkerError(f"Profile `{slug}` already exists. Use `profile edit {slug}` to modify it.")

    all_ids = {m["id"] for m in load_all_metas(ws)}
    clean_include = [s.strip() for s in (include or []) if s.strip()]
    missing_inc = [s for s in clean_include if s not in all_ids]
    if missing_inc:
        raise SkillBunkerError(f"Profile include references unknown skill(s): {', '.join(missing_inc)}")

    clean_exclude = [s.strip() for s in (exclude or []) if s.strip()]
    clean_statuses = [s.strip() for s in (statuses or []) if s.strip()]
    clean_categories = [c.strip() for c in (categories or []) if c.strip()]
    clean_tags = [t.strip().lower() for t in (tags or []) if t.strip()]

    profiles[slug] = {
        "description": description.strip() or f"Custom profile: {slug}",
        "variant_preference": variant_preference,
        "include": sorted(dict.fromkeys(clean_include)),
        "exclude": sorted(dict.fromkeys(clean_exclude)),
        "match": {
            "statuses": clean_statuses,
            "categories": clean_categories,
            "tags": clean_tags,
        },
    }
    _save_profiles(ws, profiles)
    resolved = resolve_profile(ws, slug)
    return {
        "name": slug,
        "created": True,
        "config": profiles[slug],
        "resolved_skill_count": len(resolved["skills"]),
        "resolved_skill_ids": [s["id"] for s in resolved["skills"]],
    }


def edit_profile(
    ws: WorkspacePaths,
    name: str,
    *,
    description: str | None = None,
    add_skills: list[str] | None = None,
    remove_skills: list[str] | None = None,
    exclude_skills: list[str] | None = None,
    statuses: list[str] | None = None,
    categories: list[str] | None = None,
    tags: list[str] | None = None,
    variant_preference: str | None = None,
) -> dict[str, Any]:
    """Update an existing Profile's description, explicit include/exclude lists, or match rules."""
    profiles = load_profiles(ws)
    if name not in profiles:
        raise SkillBunkerError(f"Profile not found: `{name}`. Available: {', '.join(sorted(profiles.keys()))}")

    cfg = dict(profiles[name])
    all_ids = {m["id"] for m in load_all_metas(ws)}

    if description is not None:
        cfg["description"] = description.strip()
    if variant_preference is not None:
        if variant_preference not in ("custom_first", "upstream"):
            raise SkillBunkerError("variant_preference must be `custom_first` or `upstream`.")
        cfg["variant_preference"] = variant_preference

    inc = list(cfg.get("include") or [])
    exc = list(cfg.get("exclude") or [])
    if add_skills:
        clean_add = [s.strip() for s in add_skills if s.strip()]
        missing = [s for s in clean_add if s not in all_ids]
        if missing:
            raise SkillBunkerError(f"Unknown skill(s) in --add: {', '.join(missing)}")
        for s in clean_add:
            if s not in inc:
                inc.append(s)
            exc = [x for x in exc if x != s]
    if remove_skills:
        rem_set = {s.strip() for s in remove_skills if s.strip()}
        inc = [s for s in inc if s not in rem_set]
    if exclude_skills is not None:
        exc = sorted({s.strip() for s in exclude_skills if s.strip()})
        inc = [s for s in inc if s not in set(exc)]

    cfg["include"] = inc
    cfg["exclude"] = exc

    match_cfg = dict(cfg.get("match") or {"statuses": [], "categories": [], "tags": []})
    if statuses is not None:
        match_cfg["statuses"] = [s.strip() for s in statuses if s.strip()]
    if categories is not None:
        match_cfg["categories"] = [c.strip() for c in categories if c.strip()]
    if tags is not None:
        match_cfg["tags"] = [t.strip().lower() for t in tags if t.strip()]
    cfg["match"] = match_cfg

    profiles[name] = cfg
    _save_profiles(ws, profiles)
    resolved = resolve_profile(ws, name)
    return {
        "name": name,
        "updated": True,
        "config": cfg,
        "resolved_skill_count": len(resolved["skills"]),
        "resolved_skill_ids": [s["id"] for s in resolved["skills"]],
    }


def delete_profile(
    ws: WorkspacePaths,
    name: str,
    *,
    confirm_name: str | None = None,
    dry_run: bool = False,
    force_builtin: bool = False,
) -> dict[str, Any]:
    """Soft-delete a Profile (saves single profile JSON into vault/.trash/ for reliable restore)."""
    profiles = load_profiles(ws)
    if name not in profiles:
        raise SkillBunkerError(f"Profile not found: `{name}`.")

    is_builtin = name in BUILTIN_PROFILES
    resolved = resolve_profile(ws, name)

    if dry_run:
        return {
            "dry_run": True,
            "deleted": False,
            "name": name,
            "is_builtin": is_builtin,
            "resolved_skill_count": len(resolved["skills"]),
            "requires_exact_confirm": name,
            "hint": f"仅预览未删除。执行 `profile delete {name}` 将可恢复移入 vault/.trash/。",
        }

    if confirm_name is not None and confirm_name != name:
        raise SkillBunkerError(
            f"确认名称不匹配：需要精确输入 Profile 名称 `{name}`，实际收到 `{confirm_name}`。未删除。"
        )
    if is_builtin and not force_builtin:
        raise SkillBunkerError(
            f"`{name}` 是内置预设 Profile，默认受保护防误删。如确实要移除请加 `--force-builtin`。"
        )

    backup_trash_id = _snapshot_profiles_to_trash(ws, name, profiles[name])
    profiles.pop(name, None)
    _save_profiles(ws, profiles)
    return {
        "dry_run": False,
        "deleted": True,
        "name": name,
        "backup_trash_id": backup_trash_id,
    }


def list_profiles(ws: WorkspacePaths) -> list[dict[str, Any]]:
    profiles = load_profiles(ws)
    out = []
    for name, cfg in sorted(profiles.items()):
        resolved = resolve_profile(ws, name)
        out.append(
            {
                "name": name,
                "description": cfg.get("description", ""),
                "variant_preference": cfg.get("variant_preference", "custom_first"),
                "skill_count": len(resolved["skills"]),
                "skill_ids": [s["id"] for s in resolved["skills"]],
            }
        )
    return out


def resolve_profile(ws: WorkspacePaths, profile_name: str) -> dict[str, Any]:
    """Resolve hybrid profile (explicit include + match rules - exclude) into ordered skill metas + variants."""
    profiles = load_profiles(ws)
    if profile_name not in profiles:
        raise SkillBunkerError(
            f"Profile not found: `{profile_name}`. Available: {', '.join(sorted(profiles.keys())) or 'none'}"
        )
    cfg = profiles[profile_name]
    all_metas = {m["id"]: m for m in load_all_metas(ws)}
    exclude_set = set(cfg.get("exclude") or [])
    pref = cfg.get("variant_preference", "custom_first")

    selected_ids: list[str] = []
    for sid in cfg.get("include") or []:
        if sid in all_metas and sid not in exclude_set and sid not in selected_ids:
            selected_ids.append(sid)

    match_cfg = cfg.get("match") or {}
    m_statuses = set(match_cfg.get("statuses") or [])
    m_categories = list(match_cfg.get("categories") or [])
    m_tags = {t.lower() for t in (match_cfg.get("tags") or [])}
    m_roles = {r.lower() for r in (match_cfg.get("roles") or [])}

    if m_statuses or m_categories or m_tags or m_roles:
        for sid, m in sorted(all_metas.items()):
            if sid in exclude_set or sid in selected_ids:
                continue
            if m_statuses and m.get("status") not in m_statuses:
                continue
            role_matched = False
            if m_roles:
                skill_roles = {r.lower() for r in ((m.get("governance") or {}).get("roles") or [])}
                role_matched = bool(m_roles & skill_roles)
            cat_matched = (not m_categories) or any(category_matches(m.get("category", ""), pat) for pat in m_categories)
            tag_matched = (not m_tags) or bool(m_tags & {t.lower() for t in (m.get("tags") or [])})
            if m_roles and role_matched:
                selected_ids.append(sid)
                continue
            if m_categories and not cat_matched:
                continue
            if m_tags and not tag_matched:
                continue
            if not m_categories and not m_tags and m_roles and not role_matched:
                continue
            selected_ids.append(sid)

    skills: list[dict[str, Any]] = []
    for sid in selected_ids:
        m = all_metas[sid]
        has_custom = ws.skill_variant_dir(sid, "custom").exists()
        if pref == "upstream" and ws.skill_variant_dir(sid, "upstream").exists():
            variant = "upstream"
        elif pref == "custom_first" and has_custom:
            variant = "custom"
        else:
            variant = m.get("active_variant", "upstream")
        skills.append({"id": sid, "variant": variant, "meta": m})

    return {
        "name": profile_name,
        "description": cfg.get("description", ""),
        "variant_preference": pref,
        "skills": skills,
    }


def check_profile(ws: WorkspacePaths, profile_name: str) -> dict[str, Any]:
    """Run integrated health check (security, 3-tier token budget, trigger collisions, local CLI deps) on a Profile."""
    from .governance_service import get_policy

    resolved = resolve_profile(ws, profile_name)
    bunker_cfg = read_json(ws.bunker_config, default_bunker_config())
    pol = get_policy(ws)
    metas = [item["meta"] for item in resolved["skills"]]

    budget = compute_budget(
        metas,
        single_desc_warn=int(bunker_cfg.get("single_description_token_warn", 150)),
        total_metadata_warn=int(pol.get("max_profile_metadata_tokens", 2500)),
    )
    collisions = detect_collisions(
        metas,
        warn_threshold=float(bunker_cfg.get("collision_jaccard_warn", 0.25)),
        high_threshold=float(pol.get("max_collision_jaccard", 0.45)),
    )

    high_risk_skills: list[str] = []
    cli_tools: set[str] = set()
    members: list[dict[str, Any]] = []
    for item in resolved["skills"]:
        m = item["meta"]
        v = item["variant"]
        sec = (m.get("security") or {}).get(v) or (m.get("security") or {}).get("upstream") or {}
        env = (m.get("environment") or {}).get(v) or (m.get("environment") or {}).get("upstream") or {}
        risk = sec.get("risk_level", "low")
        reviewed = bool((m.get("security") or {}).get("reviewed", False))
        if risk == "high" and not reviewed:
            high_risk_skills.append(m["id"])
        cli_tools.update(env.get("detected_cli_tools") or [])
        members.append(
            {
                "id": m["id"],
                "variant": v,
                "category": m.get("category"),
                "status": m.get("status"),
                "eval_level": m.get("eval_level", "L0"),
                "risk_level": risk,
                "os_compat": env.get("os_compat", "cross_platform"),
            }
        )

    cli_status = check_local_cli_availability(sorted(cli_tools))
    return {
        "profile": profile_name,
        "description": resolved["description"],
        "skill_count": len(members),
        "members": members,
        "high_risk_unreviewed": high_risk_skills,
        "budget": budget,
        "collisions": collisions,
        "local_cli": cli_status,
    }


def export_curated(
    ws: WorkspacePaths,
    *,
    profile_name: str = "curated-all",
    skill_id: str | None = None,
    out_dir: str | Path | None = None,
    clean: bool = True,
    allow_high_risk: bool = False,
) -> dict[str, Any]:
    """Export flattened curated skill folders (profile or single skill) + ATTRIBUTIONS.md."""
    from .governance_service import enforce_enterprise_export_policy, get_policy
    from .library_service import _load_meta_or_raise

    pol = get_policy(ws)
    eff_allow_high = False if (pol.get("mode") == "enterprise" and pol.get("block_high_risk_override")) else allow_high_risk

    if skill_id:
        m = _load_meta_or_raise(ws, skill_id)
        v = m.get("active_variant", "upstream")
        resolved = {"name": f"skill:{skill_id}", "skills": [{"id": skill_id, "variant": v, "meta": m}]}
    else:
        resolved = resolve_profile(ws, profile_name)
    dest = Path(out_dir).expanduser().resolve() if out_dir else (ws.dist_dir / "curated").resolve()
    if clean and dest.exists():
        remove_mount(dest)
    dest.mkdir(parents=True, exist_ok=True)

    exported: list[dict[str, Any]] = []
    attr_lines = [
        f"# Attributions & Licenses (`{profile_name}`)",
        "",
        f"> Exported by `skill-bunker` at {now_iso()}",
        "",
        "| Skill ID | Variant | Category | License | Source |",
        "| :--- | :---: | :--- | :---: | :--- |",
    ]

    for item in resolved["skills"]:
        sid = item["id"]
        v = item["variant"]
        m = item["meta"]
        insp = enforce_security_gate(ws, m, v, allow_high_risk=eff_allow_high)
        enforce_enterprise_export_policy(ws, m, v, policy=pol, live_hash=insp["dir_hash"])
        src_dir = ws.skill_variant_dir(sid, v)
        copy_directory(src_dir, dest / sid)
        # Preserve LICENSE/NOTICE files if present at skill root or sibling upstream/
        up_dir = ws.skill_variant_dir(sid, "upstream")
        if v != "upstream" and up_dir.is_dir():
            for lic_name in ("LICENSE", "LICENSE.md", "LICENSE.txt", "NOTICE", "NOTICE.md", "COPYING"):
                if (up_dir / lic_name).is_file() and not (dest / sid / lic_name).exists():
                    shutil.copy2(up_dir / lic_name, dest / sid / lic_name)

        src = m.get("source") or {}
        src_ref = src.get("url") or src.get("package") or src.get("type", "local")
        lic = src.get("license", "Unknown")
        attr_lines.append(f"| `{sid}` | `{v}` | `{m.get('category', '')}` | `{lic}` | {src_ref} |")
        exported.append({"id": sid, "variant": v, "license": lic})

    attr_path = dest / "ATTRIBUTIONS.md"
    atomic_write_text(attr_path, "\n".join(attr_lines) + "\n")
    return {
        "profile": profile_name,
        "out_dir": str(dest),
        "exported_count": len(exported),
        "exported": exported,
        "attributions_file": str(attr_path),
    }
