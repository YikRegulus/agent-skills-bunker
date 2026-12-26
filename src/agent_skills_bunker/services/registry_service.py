"""Enterprise Team Registry subscription, deterministic Lockfile, and air-gapped offline bundle service."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import shutil
import tempfile
from typing import Any
import urllib.request
import zipfile

from ..fs_utils import (
    atomic_write_json,
    copy_directory,
    hash_directory,
    hash_normalized_content,
    iter_skill_files,
    read_json,
)
from ..models import DuplicateSkillError, SkillBunkerError, now_iso, slugify
from ..paths import WorkspacePaths
from .governance_service import get_policy, record_audit_event, update_policy
from .index_service import load_all_metas, rebuild_index
from .library_service import import_git, import_local
from .profile_service import load_profiles, resolve_profile


def _load_registries(ws: WorkspacePaths) -> list[dict[str, Any]]:
    data = read_json(ws.registries_config, {"registries": []}) or {"registries": []}
    return list(data.get("registries") or [])


def _save_registries(ws: WorkspacePaths, registries: list[dict[str, Any]]) -> None:
    atomic_write_json(ws.registries_config, {"registries": registries})


def _infer_registry_kind(source: str) -> str:
    s = source.strip()
    if s.lower().endswith(".zip"):
        return "bundle"
    if s.startswith("http://") or s.startswith("https://") or s.startswith("git@") or s.endswith(".git"):
        return "git"
    p = Path(s).expanduser()
    if p.exists() and (p / "library").is_dir():
        return "local_vault"
    return "local_vault"


def registry_list(ws: WorkspacePaths) -> dict[str, Any]:
    items = _load_registries(ws)
    return {"count": len(items), "registries": items}


def registry_add(
    ws: WorkspacePaths,
    name: str,
    source: str,
    *,
    kind: str = "auto",
    ref: str = "",
    description: str = "",
    actor: str = "local",
) -> dict[str, Any]:
    slug = slugify(name)
    if not slug:
        raise SkillBunkerError(f"Invalid registry name: `{name}`.")
    eff_kind = _infer_registry_kind(source) if kind == "auto" else kind
    if eff_kind not in ("local_vault", "git", "bundle"):
        raise SkillBunkerError("registry kind must be one of: auto, local_vault, git, bundle")

    items = _load_registries(ws)
    items = [r for r in items if r.get("name") != slug]
    entry = {
        "name": slug,
        "source": source.strip(),
        "kind": eff_kind,
        "ref": ref.strip(),
        "description": description.strip(),
        "added_at": now_iso(),
        "last_synced_at": "",
        "last_result": "",
    }
    items.append(entry)
    _save_registries(ws, items)
    record_audit_event(ws, "registry.add", actor=actor, target=slug, details={"kind": eff_kind, "source": source})
    return entry


def registry_remove(ws: WorkspacePaths, name: str, *, actor: str = "local") -> dict[str, Any]:
    slug = slugify(name)
    items = _load_registries(ws)
    remaining = [r for r in items if r.get("name") != slug]
    if len(remaining) == len(items):
        raise SkillBunkerError(f"Registry not found: `{slug}`.")
    _save_registries(ws, remaining)
    record_audit_event(ws, "registry.remove", actor=actor, target=slug)
    return {"removed": slug, "remaining": len(remaining)}


def _sync_from_local_vault(
    ws: WorkspacePaths,
    src_root: Path,
    *,
    auto_adopt: bool = False,
) -> dict[str, Any]:
    if not src_root.is_dir() or not (src_root / "library").is_dir():
        raise SkillBunkerError(f"Source directory is not a valid skill-bunker vault: {src_root}")

    imported: list[str] = []
    skipped: list[dict[str, str]] = []
    for child in sorted((src_root / "library").iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir():
            continue
        meta = read_json(child / "meta.json", {}) or {}
        if not meta:
            continue
        variant = meta.get("active_variant", "upstream")
        vdir = child / variant
        if not (vdir / "SKILL.md").is_file():
            vdir = child / "upstream"
        if not (vdir / "SKILL.md").is_file():
            continue
        try:
            res = import_local(ws, vdir, skill_id=meta.get("id") or child.name, category=meta.get("category"))
            sid = res["id"]
            imported.append(sid)
            # Carry over enterprise curation metadata
            local_meta = read_json(ws.skill_meta(sid), {}) or {}
            for key in ("summary", "tags", "applicability", "caveats", "governance"):
                if meta.get(key):
                    local_meta[key] = meta[key]
            if auto_adopt and local_meta.get("status") == "inbox":
                local_meta["status"] = "adopted"
            atomic_write_json(ws.skill_meta(sid), local_meta)
        except DuplicateSkillError as exc:
            skipped.append({"id": child.name, "reason": f"duplicate_of:{exc.details.get('duplicate_of')}"})
        except SkillBunkerError as exc:
            skipped.append({"id": child.name, "reason": exc.message})

    # Merge profiles non-destructively
    src_profiles = (read_json(src_root / "config" / "profiles.json", {}) or {}).get("profiles") or {}
    local_profiles = load_profiles(ws)
    merged_profiles = 0
    for pname, pcfg in src_profiles.items():
        if pname not in local_profiles:
            local_profiles[pname] = pcfg
            merged_profiles += 1
    if merged_profiles:
        atomic_write_json(ws.profiles_config, {"profiles": local_profiles})

    rebuild_index(ws)
    return {
        "imported_count": len(imported),
        "imported": imported,
        "skipped": skipped,
        "merged_profiles": merged_profiles,
    }


def registry_sync(
    ws: WorkspacePaths,
    name: str | None = None,
    *,
    auto_adopt: bool = False,
    actor: str = "local",
) -> dict[str, Any]:
    registries = _load_registries(ws)
    if name:
        slug = slugify(name)
        targets = [r for r in registries if r.get("name") == slug]
        if not targets:
            raise SkillBunkerError(f"Registry not found: `{slug}`.")
    else:
        targets = list(registries)

    results: list[dict[str, Any]] = []
    for reg in targets:
        rname = reg["name"]
        kind = reg.get("kind", "local_vault")
        src = str(reg.get("source", ""))
        try:
            if kind == "local_vault":
                res = _sync_from_local_vault(ws, Path(src).expanduser().resolve(), auto_adopt=auto_adopt)
            elif kind == "bundle":
                if src.startswith("http://") or src.startswith("https://"):
                    with tempfile.TemporaryDirectory(prefix="bunker_reg_bundle_") as tmp:
                        local_zip = Path(tmp) / "bundle.zip"
                        urllib.request.urlretrieve(src, local_zip)
                        res = import_enterprise_bundle(ws, local_zip, actor=actor)
                else:
                    res = import_enterprise_bundle(ws, Path(src).expanduser().resolve(), actor=actor)
            elif kind == "git":
                git_res = import_git(ws, src, ref=reg.get("ref") or None, import_all=True)
                res = {
                    "imported_count": git_res.get("imported_count", 0),
                    "imported": [x["id"] for x in git_res.get("imported", [])],
                    "skipped": git_res.get("skipped", []),
                }
            else:
                raise SkillBunkerError(f"Unsupported registry kind: {kind}")

            reg["last_synced_at"] = now_iso()
            reg["last_result"] = f"ok (+{res.get('imported_count', 0)})"
            results.append({"name": rname, "kind": kind, "status": "ok", **res})
        except Exception as exc:
            reg["last_synced_at"] = now_iso()
            reg["last_result"] = f"error: {exc}"
            results.append({"name": rname, "kind": kind, "status": "error", "error": str(exc)})

    _save_registries(ws, registries)
    record_audit_event(ws, "registry.sync", actor=actor, target=name or "*", details={"count": len(results)})
    return {"synced_count": len(results), "results": results}


def generate_lockfile(
    ws: WorkspacePaths,
    *,
    profile_name: str | None = None,
    output_path: str | Path | None = None,
) -> dict[str, Any]:
    """Generate deterministic `bunker.lock.json` recording exact SHA-256 hashes for reproducible team installs."""
    if profile_name:
        resolved = resolve_profile(ws, profile_name)
        entries_src = [(item["meta"], item["variant"]) for item in resolved["skills"]]
    else:
        entries_src = [(m, m.get("active_variant", "upstream")) for m in load_all_metas(ws)]

    skills_lock: dict[str, dict[str, Any]] = {}
    for meta, variant in sorted(entries_src, key=lambda x: x[0]["id"]):
        sid = meta["id"]
        vdir = ws.skill_variant_dir(sid, variant)
        if not vdir.exists():
            continue
        gov = meta.get("governance") or {}
        src = meta.get("source") or {}
        skills_lock[sid] = {
            "variant": variant,
            "dir_hash": hash_directory(vdir),
            "content_hash": hash_normalized_content(vdir),
            "approved_hash": gov.get("approved_hash", ""),
            "approval_status": gov.get("approval_status", "draft"),
            "source_url": src.get("url", ""),
            "source_type": src.get("type", "local"),
            "license": src.get("license", "Unknown"),
        }

    lock_data = {
        "schema_version": 1,
        "generated_at": now_iso(),
        "profile": profile_name or "all",
        "skill_count": len(skills_lock),
        "skills": skills_lock,
    }
    target_path = Path(output_path).expanduser().resolve() if output_path else ws.lockfile_path
    atomic_write_json(target_path, lock_data)
    return {"lockfile_path": str(target_path), "skill_count": len(skills_lock), "lock": lock_data}


def verify_lockfile(ws: WorkspacePaths, lock_path: str | Path | None = None) -> dict[str, Any]:
    path = Path(lock_path).expanduser().resolve() if lock_path else ws.lockfile_path
    if not path.is_file():
        raise SkillBunkerError(f"Lockfile not found: {path}. Run `lock generate` first.")
    lock_data = read_json(path, {}) or {}
    expected: dict[str, dict[str, Any]] = dict(lock_data.get("skills") or {})
    metas_by_id = {m["id"]: m for m in load_all_metas(ws)}

    matched: list[str] = []
    mismatched: list[dict[str, str]] = []
    missing: list[str] = []

    for sid, spec in sorted(expected.items()):
        meta = metas_by_id.get(sid)
        if not meta:
            missing.append(sid)
            continue
        variant = spec.get("variant", meta.get("active_variant", "upstream"))
        vdir = ws.skill_variant_dir(sid, variant)
        if not vdir.exists():
            missing.append(sid)
            continue
        actual_hash = hash_directory(vdir)
        if actual_hash == spec.get("dir_hash"):
            matched.append(sid)
        else:
            mismatched.append(
                {
                    "skill_id": sid,
                    "expected_hash": str(spec.get("dir_hash", "")),
                    "actual_hash": actual_hash,
                }
            )

    extra = sorted(set(metas_by_id.keys()) - set(expected.keys()))
    ok = not mismatched and not missing
    return {
        "ok": ok,
        "lockfile_path": str(path),
        "matched": matched,
        "mismatched": mismatched,
        "missing": missing,
        "extra": extra,
    }


def export_enterprise_bundle(
    ws: WorkspacePaths,
    *,
    profile_name: str = "curated-all",
    output_path: str | Path | None = None,
    include_policy: bool = True,
    include_reports: bool = True,
    actor: str = "local",
) -> dict[str, Any]:
    """Export an air-gapped self-contained `.bunker-bundle.zip` (zero secrets, SHA-256 verified)."""
    resolved = resolve_profile(ws, profile_name)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    if output_path:
        out_zip = Path(output_path).expanduser().resolve()
    else:
        ws.dist_dir.mkdir(parents=True, exist_ok=True)
        out_zip = ws.dist_dir / f"bunker-bundle-{slugify(profile_name)}-{stamp}.zip"
    out_zip.parent.mkdir(parents=True, exist_ok=True)

    manifest_skills: dict[str, dict[str, Any]] = {}
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in resolved["skills"]:
            meta = item["meta"]
            sid = meta["id"]
            variant = item["variant"]
            vdir = ws.skill_variant_dir(sid, variant)
            if not vdir.exists():
                continue
            dhash = hash_directory(vdir)
            manifest_skills[sid] = {
                "variant": variant,
                "dir_hash": dhash,
                "category": meta.get("category", "other/uncategorized"),
                "status": meta.get("status", "adopted"),
                "summary": meta.get("summary", ""),
                "governance": meta.get("governance") or {},
            }
            zf.writestr(f"skills/{sid}/meta.json", json.dumps(meta, ensure_ascii=False, indent=2))
            for fpath in iter_skill_files(vdir):
                rel = fpath.relative_to(vdir).as_posix()
                zf.write(fpath, f"skills/{sid}/files/{rel}")
            if include_reports:
                rdir = ws.skill_reports_dir(sid)
                if rdir.is_dir():
                    for rname in ("analysis.md", "trials.md", "eval_cases.json"):
                        rp = rdir / rname
                        if rp.is_file():
                            zf.write(rp, f"skills/{sid}/reports/{rname}")

        profiles_all = load_profiles(ws)
        bundle_profiles = {profile_name: profiles_all[profile_name]} if profile_name in profiles_all else {}
        zf.writestr("config/profiles.json", json.dumps({"profiles": bundle_profiles}, ensure_ascii=False, indent=2))
        if include_policy:
            zf.writestr("config/policy.json", json.dumps(get_policy(ws), ensure_ascii=False, indent=2))

        manifest = {
            "schema_version": 1,
            "format": "agent-skills-bunker-bundle",
            "profile": profile_name,
            "created_at": now_iso(),
            "created_by": actor,
            "skill_count": len(manifest_skills),
            "skills": manifest_skills,
        }
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

    record_audit_event(
        ws,
        "bundle.export",
        actor=actor,
        target=profile_name,
        details={"output": str(out_zip), "skill_count": len(manifest_skills)},
    )
    return {
        "bundle_path": str(out_zip),
        "profile": profile_name,
        "skill_count": len(manifest_skills),
        "size_bytes": out_zip.stat().st_size,
    }


def _safe_extract_zip(zf: zipfile.ZipFile, dest_dir: Path) -> None:
    dest_resolved = dest_dir.resolve()
    for info in zf.infolist():
        name = info.filename
        if name.startswith("/") or name.startswith("\\") or ".." in Path(name).parts:
            raise SkillBunkerError(f"Unsafe path detected inside bundle archive: `{name}`")
        target = (dest_resolved / name).resolve()
        try:
            target.relative_to(dest_resolved)
        except ValueError as exc:
            raise SkillBunkerError(f"Zip slip attempt blocked: `{name}`") from exc
        if info.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)


def import_enterprise_bundle(
    ws: WorkspacePaths,
    bundle_path: str | Path,
    *,
    overwrite_profiles: bool = False,
    apply_policy: bool = False,
    actor: str = "local",
) -> dict[str, Any]:
    """Verify and offline-import an air-gapped `.bunker-bundle.zip` into the local vault."""
    bpath = Path(bundle_path).expanduser().resolve()
    if not bpath.is_file():
        raise SkillBunkerError(f"Bundle archive not found: {bpath}")

    with tempfile.TemporaryDirectory(prefix="bunker_bundle_imp_") as tmp:
        ext_dir = Path(tmp)
        try:
            with zipfile.ZipFile(bpath, "r") as zf:
                _safe_extract_zip(zf, ext_dir)
        except zipfile.BadZipFile as exc:
            raise SkillBunkerError(f"Invalid zip bundle archive: {bpath}") from exc

        manifest = read_json(ext_dir / "manifest.json", {}) or {}
        if manifest.get("format") != "agent-skills-bunker-bundle":
            raise SkillBunkerError("Archive is not a valid agent-skills-bunker offline bundle (missing manifest format).")

        imported: list[str] = []
        skipped: list[dict[str, str]] = []
        for sid, spec in sorted((manifest.get("skills") or {}).items()):
            s_root = ext_dir / "skills" / sid
            files_dir = s_root / "files"
            if not (files_dir / "SKILL.md").is_file():
                skipped.append({"id": sid, "reason": "missing_skill_md"})
                continue
            expected_hash = str(spec.get("dir_hash") or "")
            if expected_hash and hash_directory(files_dir) != expected_hash:
                raise SkillBunkerError(f"Integrity check failed for `{sid}` inside bundle (SHA-256 mismatch).")

            src_meta = read_json(s_root / "meta.json", {}) or {}
            try:
                res = import_local(ws, files_dir, skill_id=sid, category=src_meta.get("category"))
                new_id = res["id"]
                imported.append(new_id)
                local_meta = read_json(ws.skill_meta(new_id), {}) or {}
                for k in ("summary", "tags", "applicability", "caveats", "governance"):
                    if src_meta.get(k):
                        local_meta[k] = src_meta[k]
                if local_meta.get("status") == "inbox" and src_meta.get("status") in ("adopted", "customized"):
                    local_meta["status"] = "adopted"
                atomic_write_json(ws.skill_meta(new_id), local_meta)

                rep_src = s_root / "reports"
                if rep_src.is_dir():
                    rep_dst = ws.skill_reports_dir(new_id)
                    rep_dst.mkdir(parents=True, exist_ok=True)
                    for rname in ("analysis.md", "trials.md", "eval_cases.json"):
                        if (rep_src / rname).is_file():
                            shutil.copy2(rep_src / rname, rep_dst / rname)
            except DuplicateSkillError as exc:
                skipped.append({"id": sid, "reason": f"duplicate_of:{exc.details.get('duplicate_of')}"})
            except SkillBunkerError as exc:
                skipped.append({"id": sid, "reason": exc.message})

        # Merge profiles
        prof_file = ext_dir / "config" / "profiles.json"
        merged_profiles = 0
        if prof_file.is_file():
            incoming = (read_json(prof_file, {}) or {}).get("profiles") or {}
            local_p = load_profiles(ws)
            for pname, pcfg in incoming.items():
                if pname not in local_p or overwrite_profiles:
                    local_p[pname] = pcfg
                    merged_profiles += 1
            if merged_profiles:
                atomic_write_json(ws.profiles_config, {"profiles": local_p})

        policy_applied = False
        pol_file = ext_dir / "config" / "policy.json"
        if apply_policy and pol_file.is_file():
            pol_data = read_json(pol_file, {}) or {}
            if isinstance(pol_data, dict):
                update_policy(ws, pol_data, actor=actor)
                policy_applied = True

    rebuild_index(ws)
    record_audit_event(
        ws,
        "bundle.import",
        actor=actor,
        target=str(bpath.name),
        details={"imported_count": len(imported), "skipped_count": len(skipped), "policy_applied": policy_applied},
    )
    return {
        "bundle_path": str(bpath),
        "imported_count": len(imported),
        "imported": imported,
        "skipped": skipped,
        "merged_profiles": merged_profiles,
        "policy_applied": policy_applied,
    }
