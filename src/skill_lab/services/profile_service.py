"""Hybrid Profiles (explicit + hierarchical category prefix rules), curated export + ATTRIBUTIONS, and Skill Pack sharing."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..analyzer import compute_budget, detect_collisions
from ..auditor import check_local_cli_availability
from ..fs_utils import atomic_write_json, atomic_write_text, copy_directory, read_json, remove_mount
from ..models import DuplicateSkillError, SkillLabError, category_matches, now_iso
from ..paths import WorkspacePaths
from ..templates import default_lab_config, default_profiles_config
from .activate_service import enforce_security_gate
from .index_service import load_all_metas
from .library_service import import_git, import_local, import_npx, import_url, update_meta


def load_profiles(ws: WorkspacePaths) -> dict[str, Any]:
    data = read_json(ws.profiles_config, default_profiles_config()) or default_profiles_config()
    return dict(data.get("profiles") or {})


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
        raise SkillLabError(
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
    lab_cfg = read_json(ws.lab_config, default_lab_config()) or default_lab_config()
    metas = [item["meta"] for item in resolved["skills"]]

    budget = compute_budget(
        metas,
        single_desc_warn=int(lab_cfg.get("single_description_token_warn", 150)),
        total_metadata_warn=int(lab_cfg.get("profile_metadata_token_warn", 2500)),
    )
    collisions = detect_collisions(
        metas,
        warn_threshold=float(lab_cfg.get("collision_jaccard_warn", 0.25)),
        high_threshold=float(lab_cfg.get("collision_jaccard_high", 0.45)),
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
    """Export flattened curated skill folders + ATTRIBUTIONS.md for bridging to skillshare / Skills-Manager."""
    resolved = resolve_profile(ws, profile_name)
    dest = Path(out_dir).expanduser().resolve() if out_dir else (ws.dist_dir / "curated").resolve()
    if clean and dest.exists():
        remove_mount(dest)
    dest.mkdir(parents=True, exist_ok=True)

    exported: list[dict[str, Any]] = []
    attr_lines = [
        f"# Attributions & Licenses (`{profile_name}`)",
        "",
        f"> Exported by `skill-lab` at {now_iso()}",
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
        "kind": "skill-lab-pack",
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
    if not isinstance(data, dict) or data.get("kind") != "skill-lab-pack":
        raise SkillLabError(f"Invalid Skill Pack manifest: {path}")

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
