"""Hybrid Profiles (explicit + hierarchical category prefix rules), curated export + ATTRIBUTIONS, and Skill Pack sharing."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import shutil
from typing import Any
import uuid

from ..analyzer import compute_budget, detect_collisions
from ..auditor import check_local_cli_availability
from ..fs_utils import atomic_write_json, atomic_write_text, copy_directory, read_json, remove_mount
from ..models import DuplicateSkillError, SkillBunkerError, category_matches, now_iso, slugify
from ..paths import WorkspacePaths
from ..templates import default_bunker_config, default_enterprise_profiles, default_profiles_config
from .activate_service import enforce_security_gate
from .index_service import load_all_metas
from .library_service import import_git, import_local, import_npx, import_url, update_meta


BUILTIN_PROFILES = frozenset({"curated-all", "life-assistant", "work-essentials", "engineering-core"})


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


def _snapshot_profiles_to_trash(ws: WorkspacePaths, profile_name: str) -> str | None:
    if not ws.profiles_config.is_file():
        return None
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    trash_id = f"profile-delete-{slugify(profile_name)}-{stamp}-{uuid.uuid4().hex[:6]}"
    entry_dir = ws.trash_dir / trash_id
    payload_dir = entry_dir / "payload"
    payload_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ws.profiles_config, payload_dir / "profiles.json")
    manifest = {
        "trash_id": trash_id,
        "action": "profile-delete",
        "skill_id": profile_name,
        "original_path": str(ws.profiles_config.resolve()),
        "is_file": True,
        "file_name": "profiles.json",
        "was_link_mount": False,
        "link_target": "",
        "size_bytes": ws.profiles_config.stat().st_size,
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
    force_builtin: bool = False,
) -> dict[str, Any]:
    """Conservatively delete a Profile: dry-run preview, exact name confirm, builtin lock, and .trash/ snapshot backup."""
    profiles = load_profiles(ws)
    if name not in profiles:
        raise SkillBunkerError(f"Profile not found: `{name}`.")

    is_builtin = name in BUILTIN_PROFILES
    resolved = resolve_profile(ws, name)

    if confirm_name is None:
        return {
            "dry_run": True,
            "deleted": False,
            "name": name,
            "is_builtin": is_builtin,
            "resolved_skill_count": len(resolved["skills"]),
            "requires_exact_confirm": name,
            "hint": (
                f"仅预览未删除。确认删除 Profile `{name}`（会先备份 profiles.json 到 vault/.trash/），请传入 `--confirm {name}`。"
            ),
        }

    if confirm_name != name:
        raise SkillBunkerError(
            f"确认名称不匹配：需要精确输入 Profile 名称 `{name}`，实际收到 `{confirm_name}`。未删除。"
        )
    if is_builtin and not force_builtin:
        raise SkillBunkerError(
            f"`{name}` 是内置预设 Profile，默认受保护防误删。如确实要移除请加 `--force-builtin`。"
        )

    backup_trash_id = _snapshot_profiles_to_trash(ws, name)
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

    if m_statuses or m_categories or m_tags:
        for sid, m in sorted(all_metas.items()):
            if sid in exclude_set or sid in selected_ids:
                continue
            if m_statuses and m.get("status") not in m_statuses:
                continue
            if m_categories and not any(category_matches(m.get("category", ""), pat) for pat in m_categories):
                continue
            if m_tags:
                skill_tags = {t.lower() for t in (m.get("tags") or [])}
                if not (m_tags & skill_tags):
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
    resolved = resolve_profile(ws, profile_name)
    bunker_cfg = read_json(ws.bunker_config, default_bunker_config()) or default_bunker_config()
    metas = [item["meta"] for item in resolved["skills"]]

    budget = compute_budget(
        metas,
        single_desc_warn=int(bunker_cfg.get("single_description_token_warn", 150)),
        total_metadata_warn=int(bunker_cfg.get("profile_metadata_token_warn", 2500)),
    )
    collisions = detect_collisions(
        metas,
        warn_threshold=float(bunker_cfg.get("collision_jaccard_warn", 0.25)),
        high_threshold=float(bunker_cfg.get("collision_jaccard_high", 0.45)),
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
    out_dir: str | Path | None = None,
    clean: bool = True,
    allow_high_risk: bool = False,
) -> dict[str, Any]:
    """Export flattened curated skill folders + ATTRIBUTIONS.md for offline archiving or external sync workflows."""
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
        enforce_security_gate(ws, m, v, allow_high_risk=allow_high_risk)
        src_dir = ws.skill_variant_dir(sid, v)
        copy_directory(src_dir, dest / sid)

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


def pack_export(
    ws: WorkspacePaths,
    profile_name: str,
    *,
    output_path: str | Path,
    pack_title: str = "",
    author: str = "",
) -> dict[str, Any]:
    """Export a copyright-safe declarative Skill Pack JSON manifest (sources, notes, ratings, caveats — NO 3rd-party code)."""
    resolved = resolve_profile(ws, profile_name)
    items: list[dict[str, Any]] = []

    for entry in resolved["skills"]:
        m = entry["meta"]
        src = m.get("source") or {}
        items.append(
            {
                "id": m["id"],
                "name": m.get("name", m["id"]),
                "category": m.get("category", "other/uncategorized"),
                "tags": m.get("tags", []),
                "summary": m.get("summary", ""),
                "eval_level": m.get("eval_level", "L0"),
                "rating": m.get("rating") or {},
                "applicability": m.get("applicability") or {},
                "caveats": m.get("caveats", []),
                "source": {
                    "type": src.get("type", "local"),
                    "url": src.get("url", ""),
                    "package": src.get("package", ""),
                    "subpath": src.get("subpath", ""),
                    "ref": src.get("ref", ""),
                    "license": src.get("license", "Unknown"),
                },
            }
        )

    pack = {
        "schema_version": 1,
        "kind": "skill-bunker-pack",
        "title": pack_title or f"Skill Pack: {profile_name}",
        "description": resolved["description"],
        "author": author,
        "exported_at": now_iso(),
        "skill_count": len(items),
        "skills": items,
    }
    out = Path(output_path).expanduser().resolve()
    atomic_write_json(out, pack)
    return {"output_path": str(out), "skill_count": len(items), "title": pack["title"]}


def pack_import(ws: WorkspacePaths, pack_path: str | Path, *, force: bool = False) -> dict[str, Any]:
    """Import a shared Skill Pack manifest by fetching each skill from its original upstream source and applying curated metadata."""
    path = Path(pack_path).expanduser().resolve()
    data = read_json(path)
    if not isinstance(data, dict) or data.get("kind") != "skill-bunker-pack":
        raise SkillBunkerError(f"Invalid Skill Pack manifest: {path}")

    imported: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []

    for item in data.get("skills", []):
        src = item.get("source") or {}
        stype = src.get("type", "")
        desired_id = item.get("id")
        try:
            if stype == "git" and src.get("url"):
                res = import_git(
                    ws,
                    src["url"],
                    subpath=src.get("subpath") or None,
                    ref=src.get("ref") or None,
                    skill_id=desired_id,
                    category=item.get("category"),
                    force=force,
                )
                actual_id = res["imported"][0]["id"]
            elif stype == "url" and src.get("url"):
                res = import_url(ws, src["url"], skill_id=desired_id, category=item.get("category"), force=force)
                actual_id = res["id"]
            elif stype == "npx" and src.get("package"):
                res = import_npx(ws, src["package"], skill_id=desired_id, category=item.get("category"), force=force)
                actual_id = res["imported"][0]["id"]
            elif stype == "local" and src.get("url") and Path(src["url"]).exists():
                res = import_local(ws, src["url"], skill_id=desired_id, category=item.get("category"), force=force)
                actual_id = res["id"]
            else:
                failed.append({"id": desired_id, "error": f"Unsupported or unreachable source: {src}"})
                continue

            # Inherit curated metadata from the pack (keep status as analyzed so user still reviews locally)
            update_meta(
                ws,
                actual_id,
                summary=item.get("summary") or None,
                category=item.get("category") or None,
                tags=item.get("tags") or None,
                applicability=item.get("applicability") or None,
                caveats=item.get("caveats") or None,
                notes=f"Imported from Skill Pack: {data.get('title', path.name)}",
            )
            imported.append({"id": actual_id, "from_pack_id": desired_id})
        except DuplicateSkillError as exc:
            skipped.append({"id": desired_id, "duplicate_of": exc.details.get("duplicate_of")})
        except Exception as exc:
            failed.append({"id": desired_id, "error": str(exc)})

    return {
        "pack_title": data.get("title", path.name),
        "imported_count": len(imported),
        "skipped_count": len(skipped),
        "failed_count": len(failed),
        "imported": imported,
        "skipped": skipped,
        "failed": failed,
    }
