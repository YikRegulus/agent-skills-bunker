"""Air-gapped enterprise offline bundle export/import service (.bunker-bundle.zip)."""

from __future__ import annotations

from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
from typing import Any
import zipfile

from .. import __version__
from ..auditor import scan_security
from ..fs_utils import (
    atomic_write_json,
    atomic_write_text,
    hash_directory,
    iter_skill_files,
    move_to_trash,
    read_json,
    read_json_strict,
    safe_extract_zip,
)
from ..models import DuplicateSkillError, SCHEMA_VERSION, SecurityGateError, SkillBunkerError, now_iso, slugify
from ..paths import WorkspacePaths
from .activate_service import enforce_security_gate
from .governance_service import (
    enforce_enterprise_export_policy,
    evaluate_skill_policy,
    get_policy,
    record_audit_event,
    update_policy,
)
from .index_service import rebuild_index
from .intake_service import import_local
from .profile_service import load_profiles, resolve_profile

_SAFE_SKILL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def _is_policy_downgrade(current: dict[str, Any], incoming: dict[str, Any]) -> list[str]:
    reasons: list[str] = []
    if current.get("mode") == "enterprise" and incoming.get("mode") == "personal":
        reasons.append("mode: enterprise -> personal")
    for bool_key in ("require_approved_for_deploy", "block_high_risk_override", "require_review_for_medium", "block_unknown_licenses"):
        if current.get(bool_key) and incoming.get(bool_key) is False:
            reasons.append(f"{bool_key}: true -> false")
    if "max_profile_metadata_tokens" in incoming and int(incoming["max_profile_metadata_tokens"]) > int(current.get("max_profile_metadata_tokens", 2500)):
        reasons.append(f"max_profile_metadata_tokens raised: {current.get('max_profile_metadata_tokens')} -> {incoming['max_profile_metadata_tokens']}")
    for list_key in ("blocked_licenses", "blocked_source_domains"):
        cur_set = {str(x).lower() for x in (current.get(list_key) or [])}
        if list_key in incoming and cur_set:
            inc_set = {str(x).lower() for x in (incoming.get(list_key) or [])}
            removed = sorted(cur_set - inc_set)
            if removed:
                reasons.append(f"{list_key} removed: {', '.join(removed)}")
    return reasons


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

    pol = get_policy(ws)
    manifest_skills: dict[str, dict[str, Any]] = {}
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in resolved["skills"]:
            meta = item["meta"]
            sid = meta["id"]
            variant = item["variant"]
            vdir = ws.skill_variant_dir(sid, variant)
            if not vdir.exists():
                continue
            insp = enforce_security_gate(ws, meta, variant, allow_high_risk=False)
            enforce_enterprise_export_policy(ws, meta, variant, policy=pol, live_hash=insp["dir_hash"])
            # Ensure exported bundles never accidentally leak hardcoded secrets
            sec = insp["security"]
            secret_hits = [f for f in sec.get("findings", []) if f.get("rule_id") == "HARDCODED_SECRET_TOKEN"]
            if secret_hits:
                raise SecurityGateError(
                    f"Blocked exporting `{sid}` in offline bundle: detected potential hardcoded secret token.",
                    details={"skill_id": sid, "findings": secret_hits},
                )
            dhash = insp["dir_hash"]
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
            "schema_version": SCHEMA_VERSION,
            "engine_version": __version__,
            "min_engine_version": "0.2.0",
            "format": "agent-skills-bunker-bundle",
            "profile": profile_name,
            "created_at": now_iso(),
            "created_by": actor,
            "skill_count": len(manifest_skills),
            "skills": manifest_skills,
        }
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

    # Write a lightweight detached SHA-256 checksum file alongside the archive
    h = hashlib.sha256()
    with out_zip.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    bundle_sha256 = h.hexdigest()
    sha_file = out_zip.with_name(out_zip.name + ".sha256")
    atomic_write_text(sha_file, f"{bundle_sha256}  {out_zip.name}\n")

    record_audit_event(
        ws,
        "bundle.export",
        actor=actor,
        target=profile_name,
        details={"output": str(out_zip), "skill_count": len(manifest_skills), "sha256": bundle_sha256},
    )
    return {
        "bundle_path": str(out_zip),
        "sha256_file": str(sha_file),
        "bundle_sha256": bundle_sha256,
        "profile": profile_name,
        "skill_count": len(manifest_skills),
        "size_bytes": out_zip.stat().st_size,
    }


def import_enterprise_bundle(
    ws: WorkspacePaths,
    bundle_path: str | Path,
    *,
    overwrite_profiles: bool = False,
    apply_policy: bool = False,
    allow_policy_downgrade: bool = False,
    update_existing: bool = False,
    actor: str = "local",
) -> dict[str, Any]:
    """Verify and offline-import an air-gapped `.bunker-bundle.zip` into the local vault.

    Never trusts external `governance.approval_*` flags (forces local review) and blocks policy downgrades.
    """
    bpath = Path(bundle_path).expanduser().resolve()
    if not bpath.is_file():
        raise SkillBunkerError(f"Bundle archive not found: {bpath}")

    local_policy = get_policy(ws)

    with tempfile.TemporaryDirectory(prefix="bunker_bundle_imp_") as tmp:
        ext_dir = Path(tmp)
        try:
            with zipfile.ZipFile(bpath, "r") as zf:
                safe_extract_zip(zf, ext_dir)
        except zipfile.BadZipFile as exc:
            raise SkillBunkerError(f"Invalid zip bundle archive: {bpath}") from exc

        manifest = read_json_strict(ext_dir / "manifest.json", {}) or {}
        if manifest.get("format") != "agent-skills-bunker-bundle":
            raise SkillBunkerError("Archive is not a valid agent-skills-bunker offline bundle (missing manifest format).")
        sv = int(manifest.get("schema_version", 1) or 1)
        if sv > SCHEMA_VERSION:
            raise SkillBunkerError(
                f"Bundle schema_version={sv} is newer than this engine ({SCHEMA_VERSION}). Upgrade skill-bunker first."
            )

        skills_base = (ext_dir / "skills").resolve()
        imported: list[str] = []
        skipped: list[dict[str, str]] = []
        policy_warnings: list[dict[str, Any]] = []
        for sid, spec in sorted((manifest.get("skills") or {}).items()):
            if not _SAFE_SKILL_ID_RE.match(str(sid)):
                raise SkillBunkerError(f"Unsafe skill ID in bundle manifest: `{sid}`.")
            s_root = (skills_base / sid).resolve()
            try:
                s_root.relative_to(skills_base)
            except ValueError as exc:
                raise SkillBunkerError(f"Blocked path traversal in bundle skill ID: `{sid}`.") from exc
            files_dir = s_root / "files"
            if not (files_dir / "SKILL.md").is_file():
                skipped.append({"id": sid, "reason": "missing_skill_md"})
                continue
            expected_hash = str(spec.get("dir_hash") or "")
            if expected_hash and hash_directory(files_dir) != expected_hash:
                raise SkillBunkerError(f"Integrity check failed for `{sid}` inside bundle (SHA-256 mismatch).")

            src_meta = read_json(s_root / "meta.json", {}) or {}
            # Always evaluate incoming skill against LOCAL policy before trusting it
            sec_chk = scan_security(files_dir, ws.audit_rules_config)
            pseudo_meta = {
                "id": sid,
                "source": src_meta.get("source") or {"type": "bundle"},
                "active_variant": "upstream",
                "security": {"upstream": sec_chk, "reviewed": False},
                "governance": {"approval_status": "draft"},
            }
            pol_eval = evaluate_skill_policy(ws, pseudo_meta, policy=local_policy)
            intake_blocking = [
                v
                for v in pol_eval.get("violations", [])
                if v.get("code")
                in (
                    "SOURCE_DOMAIN_BLOCKED",
                    "SOURCE_DOMAIN_NOT_ALLOWED",
                    "LICENSE_BLOCKED",
                    "LICENSE_UNKNOWN",
                    "HIGH_RISK_UNREVIEWED",
                )
            ]
            if intake_blocking:
                policy_warnings.append({"skill_id": sid, "violations": intake_blocking})
                if local_policy.get("mode") == "enterprise":
                    reason_txt = ";".join(str(v.get("code") or v.get("message") or v) for v in intake_blocking)
                    skipped.append({"id": sid, "reason": f"policy_violation:{reason_txt}"})
                    continue

            try:
                trash_manifest = None
                if update_existing and ws.skill_dir(sid).exists():
                    trash_manifest = move_to_trash(
                        ws.trash_dir,
                        ws.skill_dir(sid),
                        allowed_parent=ws.library_dir,
                        action="bundle-update",
                        skill_id=sid,
                        metadata={"bundle": bpath.name},
                    )
                try:
                    res = import_local(ws, files_dir, skill_id=sid, category=src_meta.get("category"), force=update_existing)
                except Exception:
                    if trash_manifest is not None:
                        from .trash_service import restore_from_trash

                        restore_from_trash(ws, trash_manifest["trash_id"])
                    raise
                new_id = res["id"]
                imported.append(new_id)
                local_meta = read_json(ws.skill_meta(new_id), {})
                for k in ("summary", "tags", "applicability", "caveats"):
                    if src_meta.get(k):
                        local_meta[k] = src_meta[k]
                # Preserve non-approval governance metadata ONLY; NEVER trust external approval flags
                inc_gov = src_meta.get("governance") if isinstance(src_meta.get("governance"), dict) else {}
                cur_gov = local_meta.get("governance") if isinstance(local_meta.get("governance"), dict) else {}
                for gk in ("owner", "department", "roles"):
                    if inc_gov.get(gk):
                        cur_gov[gk] = inc_gov[gk]
                cur_gov["approval_status"] = "draft"
                cur_gov["approved_hash"] = ""
                cur_gov["approved_hashes"] = {}
                cur_gov["approved_by"] = ""
                cur_gov["approved_at"] = ""
                cur_gov["approval_note"] = ""
                cur_gov["approval_stale"] = False
                local_meta["governance"] = cur_gov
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
            pol_data = read_json_strict(pol_file, {}) or {}
            if isinstance(pol_data, dict):
                downgrades = _is_policy_downgrade(local_policy, pol_data)
                if downgrades and not allow_policy_downgrade:
                    raise SkillBunkerError(
                        "Blocked policy downgrade from incoming bundle: "
                        + "; ".join(downgrades)
                        + " (pass --allow-policy-downgrade if intentional)."
                    )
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
        "policy_warnings": policy_warnings,
        "merged_profiles": merged_profiles,
        "policy_applied": policy_applied,
    }
