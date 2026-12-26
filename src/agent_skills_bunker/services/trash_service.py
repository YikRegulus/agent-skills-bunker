"""Trash & backup service: conservative soft-delete, trash lifecycle, and secret-free vault backup/restore."""

from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import tempfile
from typing import Any
import zipfile

from ..fs_utils import (
    add_git_exclude,
    assert_safe_child_dir,
    atomic_write_json,
    compute_path_size,
    list_trash_entries,
    move_to_trash,
    read_json,
    safe_extract_zip,
    safe_remove_child,
    workspace_lock,
)
from ..models import SkillBunkerError, now_iso
from ..paths import WorkspacePaths, is_protected_meta_skill
from ..templates import default_profiles_config
from .index_service import load_all_metas, rebuild_index
from .library_service import _load_meta_or_raise, _save_meta, inspect_variant_dir


def delete_skill(
    ws: WorkspacePaths,
    skill_id: str,
    *,
    confirm_name: str | None = None,
    dry_run: bool = False,
    force_unlock: bool = False,
    purge: bool = False,
    actor: str = "local",
) -> dict[str, Any]:
    """Soft-delete a skill into vault/.trash/ directly (reversible); exact confirm required only for --purge."""
    if is_protected_meta_skill(skill_id):
        raise SkillBunkerError(f"拒绝删除内置保护元 Skill：`{skill_id}`。")

    meta = _load_meta_or_raise(ws, skill_id)
    skill_dir = ws.skill_dir(skill_id)
    size_bytes = compute_path_size(skill_dir)

    active_state = read_json(ws.active_json, {"active": {}})
    active_map: dict[str, Any] = dict(active_state.get("active") or {})
    is_active = skill_id in active_map

    deps_state = read_json(ws.deployments_json, {"deployments": []})
    deployments = [d for d in (deps_state.get("deployments") or []) if d.get("skill_id") == skill_id]
    deployed_targets = sorted({str(d.get("target_alias", "")) for d in deployments if d.get("target_alias")})

    profiles_cfg = read_json(ws.profiles_config, default_profiles_config()).get("profiles") or {}
    ref_profiles = sorted(pname for pname, pcfg in profiles_cfg.items() if skill_id in (pcfg.get("include") or []))

    ref_skills: list[dict[str, str]] = []
    for other in load_all_metas(ws):
        if other["id"] == skill_id:
            continue
        cur = other.get("curation") or {}
        if cur.get("superseded_by") == skill_id:
            ref_skills.append({"skill_id": other["id"], "field": "superseded_by"})
        if skill_id in (cur.get("supersedes") or []):
            ref_skills.append({"skill_id": other["id"], "field": "supersedes"})
        if skill_id in (cur.get("pairs_with") or []):
            ref_skills.append({"skill_id": other["id"], "field": "pairs_with"})
        if skill_id in (cur.get("conflicts_with") or []):
            ref_skills.append({"skill_id": other["id"], "field": "conflicts_with"})

    pinned = bool(meta.get("pinned", False))
    has_custom = bool(meta.get("has_custom", False)) or ws.skill_variant_dir(skill_id, "custom").exists()

    blockers: list[str] = []
    if pinned:
        blockers.append(f"`{skill_id}` 是⭐主力星标 Skill，请先取消星标或传 `--force-unlock`。")
    if has_custom:
        blockers.append(f"`{skill_id}` 包含本地 `custom/` 微调，请确认后再传 `--force-unlock`。")
    if deployed_targets:
        blockers.append(f"`{skill_id}` 仍处于外部已部署状态（{', '.join(deployed_targets)}），请先 `undeploy` 或传 `--force-unlock`。")

    impact = {
        "skill_id": skill_id,
        "skill_dir": str(skill_dir),
        "size_bytes": size_bytes,
        "pinned": pinned,
        "has_custom": has_custom,
        "is_active": is_active,
        "deployed_targets": deployed_targets,
        "referenced_by_profiles": ref_profiles,
        "referenced_by_skills": ref_skills,
    }

    if dry_run or (purge and confirm_name is None):
        return {
            "dry_run": True,
            "deleted": False,
            "skill_id": skill_id,
            "requires_exact_confirm": skill_id,
            "blockers": blockers,
            "impact": impact,
            "hint": (
                f"仅预览未删除。确认永久清除请执行 `delete {skill_id} --purge --confirm {skill_id}`。"
                if purge
                else f"仅预览未删除。确认移入回收站请执行 `delete {skill_id}`。"
            ),
        }

    if confirm_name is not None and confirm_name != skill_id:
        raise SkillBunkerError(f"确认名称不匹配：必须精确输入 `{skill_id}`，实际收到 `{confirm_name}`。未删除。")

    if purge and blockers and not force_unlock:
        raise SkillBunkerError("触发高价值资产防误删硬锁，已中止永久清除：\n- " + "\n- ".join(blockers))

    if is_active:
        mount_path = ws.agents_skills_dir / skill_id
        if mount_path.exists() or mount_path.is_symlink():
            safe_remove_child(mount_path, ws.agents_skills_dir)
        active_map.pop(skill_id, None)
        active_state["active"] = active_map
        atomic_write_json(ws.active_json, active_state)

    for ref in ref_skills:
        other_id = ref["skill_id"]
        other_meta = _load_meta_or_raise(ws, other_id)
        cur = other_meta.setdefault("curation", {})
        field = ref["field"]
        if field == "superseded_by" and cur.get("superseded_by") == skill_id:
            cur["superseded_by"] = None
        elif field in ("supersedes", "pairs_with", "conflicts_with"):
            cur[field] = [x for x in (cur.get(field) or []) if x != skill_id]
        _save_meta(ws, other_id, other_meta)

    # Clean dangling profile include & deployment records
    if ref_profiles:
        p_all = read_json(ws.profiles_config, default_profiles_config())
        p_map = p_all.get("profiles") or {}
        for pname in ref_profiles:
            if pname in p_map:
                p_map[pname]["include"] = [x for x in (p_map[pname].get("include") or []) if x != skill_id]
        atomic_write_json(ws.profiles_config, p_all)

    if deployments:
        kept_deps = [d for d in (deps_state.get("deployments") or []) if d.get("skill_id") != skill_id]
        atomic_write_json(ws.deployments_json, {"deployments": kept_deps})

    trash_id: str | None = None
    if purge:
        safe_remove_child(skill_dir, ws.library_dir)
    else:
        manifest = move_to_trash(
            ws.trash_dir,
            skill_dir,
            allowed_parent=ws.library_dir,
            action="delete",
            skill_id=skill_id,
            metadata={"cleaned_refs": ref_skills, "had_deployed_targets": deployed_targets},
        )
        trash_id = manifest["trash_id"]

    rebuild_index(ws)
    from .governance_service import record_audit_event

    record_audit_event(ws, "skill.delete", actor=actor, target=skill_id, details={"purge": bool(purge), "trash_id": trash_id})
    return {
        "dry_run": False,
        "deleted": True,
        "purged": bool(purge),
        "skill_id": skill_id,
        "trash_id": trash_id,
        "unmounted_trial": is_active,
        "untouched_external_targets": deployed_targets,
        "cleaned_references": len(ref_skills),
        "restore_hint": (
            f"已安全移入回收站（{trash_id}），可随时执行 `trash restore {trash_id}` 一键完整恢复。"
            if trash_id
            else "已按 --purge 永久清除（无法恢复）。"
        ),
    }


def trash_list(ws: WorkspacePaths) -> dict[str, Any]:
    entries = list_trash_entries(ws.trash_dir)
    total_bytes = sum(int(e.get("size_bytes", 0) or 0) for e in entries)
    return {
        "count": len(entries),
        "total_bytes": total_bytes,
        "trash_dir": str(ws.trash_dir),
        "entries": entries,
    }


def restore_from_trash(ws: WorkspacePaths, trash_id: str) -> dict[str, Any]:
    """Restore a soft-deleted skill, pruned upstream, reset custom/base, undeployed copy, or profile snapshot."""
    if not trash_id or "/" in trash_id or "\\" in trash_id or trash_id in (".", ".."):
        raise SkillBunkerError(f"Invalid trash_id: {trash_id}")
    entry_dir = assert_safe_child_dir(ws.trash_dir / trash_id, ws.trash_dir)
    manifest_file = entry_dir / "manifest.json"
    if not manifest_file.is_file():
        raise SkillBunkerError(f"Trash entry not found: `{trash_id}`. Run `trash list` to inspect available items.")
    manifest = read_json(manifest_file)
    if not isinstance(manifest, dict):
        raise SkillBunkerError(f"Corrupted trash manifest: `{trash_id}`.")

    action = str(manifest.get("action", ""))
    sid = str(manifest.get("skill_id", ""))
    orig_path = Path(str(manifest.get("original_path", "")))
    payload_dir = entry_dir / "payload"
    is_file = bool(manifest.get("is_file", False))

    if manifest.get("was_link_mount"):
        raise SkillBunkerError(
            f"Trash entry `{trash_id}` was a symlink/junction pointing to `{manifest.get('link_target')}`; "
            "re-run activate/deploy to re-link cleanly."
        )

    if action == "profile-delete":
        src_file = payload_dir / str(manifest.get("file_name", "profile.json"))
        saved = read_json(src_file, {})
        pname = str(saved.get("name") or sid)
        pcfg = saved.get("config")
        if not isinstance(pcfg, dict):
            raise SkillBunkerError(f"Trash payload missing profile config for `{trash_id}`.")
        p_all = read_json(ws.profiles_config, default_profiles_config())
        p_map = p_all.setdefault("profiles", {})
        if pname in p_map:
            raise SkillBunkerError(f"拒绝覆盖恢复：Profile `{pname}` 已存在。")
        p_map[pname] = pcfg
        atomic_write_json(ws.profiles_config, p_all)
        safe_remove_child(entry_dir, ws.trash_dir)
        return {"restored": True, "trash_id": trash_id, "action": action, "skill_id": pname, "restored_to": str(ws.profiles_config)}

    if orig_path.exists():
        raise SkillBunkerError(
            f"拒绝覆盖恢复：原路径已存在 `{orig_path}`。请先移走或备份当前文件后再执行 restore。"
        )

    if is_file:
        src_file = payload_dir / str(manifest.get("file_name", orig_path.name))
        if not src_file.is_file():
            raise SkillBunkerError(f"Trash payload file missing for `{trash_id}`.")
        orig_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, orig_path)
    elif action == "reset-custom" and (payload_dir / "custom").is_dir():
        orig_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(payload_dir / "custom", orig_path, symlinks=True)
        base_src = payload_dir / "base"
        base_dst = orig_path.parent / "base"
        if base_src.is_dir() and not base_dst.exists():
            shutil.copytree(base_src, base_dst, symlinks=True)
    else:
        if not payload_dir.is_dir():
            raise SkillBunkerError(f"Trash payload directory missing for `{trash_id}`.")
        orig_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(payload_dir, orig_path, symlinks=True)

    # Restore state metadata according to action type
    if action == "delete":
        cleaned_refs = (manifest.get("metadata") or {}).get("cleaned_refs") or []
        for ref in cleaned_refs:
            other_id = ref.get("skill_id")
            if not other_id or not ws.skill_meta(other_id).is_file():
                continue
            other_meta = _load_meta_or_raise(ws, other_id)
            cur = other_meta.setdefault("curation", {})
            field = ref.get("field")
            if field == "superseded_by" and not cur.get("superseded_by"):
                cur["superseded_by"] = sid
            elif field in ("supersedes", "pairs_with", "conflicts_with"):
                vals = list(cur.get(field) or [])
                if sid not in vals:
                    vals.append(sid)
                cur[field] = sorted(vals)
            _save_meta(ws, other_id, other_meta)
    elif action == "undeploy":
        dep_rec = (manifest.get("metadata") or {}).get("deployment_record")
        if isinstance(dep_rec, dict) and dep_rec.get("target_path"):
            with workspace_lock(ws.root):
                deps_state = read_json(ws.deployments_json, {"deployments": []})
                deps_list = list(deps_state.get("deployments") or [])
                deps_list.append(dep_rec)
                atomic_write_json(ws.deployments_json, {"deployments": deps_list})
            if dep_rec.get("local_only"):
                add_git_exclude(orig_path, sid)
    elif action == "reset-custom" and ws.skill_meta(sid).is_file():
        meta = _load_meta_or_raise(ws, sid)
        insp = inspect_variant_dir(ws, orig_path)
        meta["has_custom"] = True
        meta["active_variant"] = "custom"
        meta["fingerprints"]["custom_hash"] = insp["dir_hash"]
        meta["metrics"]["custom"] = insp["metrics"]
        meta["environment"]["custom"] = insp["environment"]
        meta["security"]["custom"] = insp["security"]
        _save_meta(ws, sid, meta)

    # Remove trash entry ONLY AFTER restoration succeeded
    safe_remove_child(entry_dir, ws.trash_dir)
    rebuild_index(ws)
    return {
        "restored": True,
        "trash_id": trash_id,
        "action": action,
        "skill_id": sid,
        "restored_to": str(orig_path),
    }


def empty_trash(ws: WorkspacePaths, *, confirm_token: str | None = None) -> dict[str, Any]:
    """Dry-run preview by default; permanently empties vault/.trash/ ONLY with exact `--confirm EMPTY-TRASH`."""
    entries = list_trash_entries(ws.trash_dir)
    total_bytes = sum(int(e.get("size_bytes", 0) or 0) for e in entries)

    if confirm_token is None:
        return {
            "dry_run": True,
            "emptied": False,
            "count": len(entries),
            "total_bytes": total_bytes,
            "entry_ids": [e["trash_id"] for e in entries],
            "hint": (
                "仅预览回收站内容，未删除任何文件。确认永久清空不可恢复，请执行 `trash empty --confirm EMPTY-TRASH`。"
            ),
        }

    if confirm_token != "EMPTY-TRASH":
        raise SkillBunkerError(
            f"确认口令不匹配：永久清空回收站必须精确输入 `--confirm EMPTY-TRASH`，实际收到 `{confirm_token}`。未删除任何文件。"
        )

    removed_ids: list[str] = []
    for e in entries:
        edir = Path(e["trash_dir"])
        safe_remove_child(edir, ws.trash_dir)
        removed_ids.append(e["trash_id"])

    return {
        "dry_run": False,
        "emptied": True,
        "removed_count": len(removed_ids),
        "freed_bytes": total_bytes,
        "removed_ids": removed_ids,
    }


def backup_vault(ws: WorkspacePaths, *, output_path: str | Path | None = None) -> dict[str, Any]:
    """Create a clean, secret-free ZIP backup of the entire vault with a human-readable restore checklist."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = (
        Path(output_path).expanduser().resolve()
        if output_path
        else (ws.dist_dir / f"vault-backup-{stamp}.zip").resolve()
    )
    out.parent.mkdir(parents=True, exist_ok=True)

    excluded_rel_prefixes = (
        ".git/",
        ".skill-bunker/",
        ".trash/",
        "dist/",
        "playground/",
        "__pycache__/",
    )
    excluded_exact = {
        "config/llm.local.json",
        "config/targets.local.json",
        "config/tokens.local.json",
    }

    with workspace_lock(ws.root):
        deps_state = read_json(ws.deployments_json, {"deployments": []}) or {"deployments": []}
        metas = load_all_metas(ws)
        checklist_lines = [
            f"# skill-bunker 个人技能库备份恢复清单（{now_iso()}）",
            "",
            f"- 技能总数：{len(metas)}",
            "- 安全说明：本备份已自动剔除 `config/llm.local.json`（API 密钥）、`config/tokens.local.json`（管理员口令）与 `config/targets.local.json`（旧电脑本地路径），可安全保存或迁移；同时保留 `.skill-bunker/audit_log.jsonl` 合规审计记录。",
            "",
            "## 新电脑 2 步恢复",
            "1. 下载新版 `skill-bunker` 压缩包并解压（或运行 `python skill_bunker.py restore-vault <备份.zip> <目标目录>`）；",
            "2. 运行 `python skill_bunker.py reindex` 与 `python skill_bunker.py web` 即可恢复！",
            "",
            "## 备份前的外部安装记录（供新电脑参考重装）",
        ]
        if deps_state.get("deployments"):
            for d in deps_state["deployments"]:
                checklist_lines.append(
                    f"- `{d.get('skill_id')}` ({d.get('variant')}) → `{d.get('target_alias')}` (`{d.get('target_path')}`)"
                )
        else:
            checklist_lines.append("- （暂无外部安装记录）")
        checklist_text = "\n".join(checklist_lines) + "\n"

        file_count = 0
        tmp_zip = out.with_name(f".{out.name}.{os.getpid()}.tmp")
        try:
            with zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("RESTORE_CHECKLIST.md", checklist_text.encode("utf-8"))
                for root_dir, dirnames, filenames in os.walk(ws.root):
                    rel_root = Path(root_dir).relative_to(ws.root).as_posix()
                    rel_prefix = "" if rel_root == "." else rel_root + "/"
                    dirnames[:] = sorted(
                        d
                        for d in dirnames
                        if d not in (".git", "__pycache__", ".venv", ".skill-bunker", ".trash", "dist")
                        and not (rel_prefix + d + "/").startswith(excluded_rel_prefixes)
                    )
                    for fname in sorted(filenames):
                        if fname in (".DS_Store", "Thumbs.db"):
                            continue
                        rel_file = rel_prefix + fname
                        if rel_file in excluded_exact:
                            continue
                        if rel_file.startswith(excluded_rel_prefixes) and rel_file != "playground/README.md":
                            continue
                        if rel_file.startswith(".agents/skills/"):
                            parts = rel_file.split("/")
                            if len(parts) >= 3 and not is_protected_meta_skill(parts[2]):
                                continue
                        full_path = Path(root_dir) / fname
                        zf.write(full_path, arcname=f"vault/{rel_file}")
                        file_count += 1
                if ws.audit_log_path.is_file():
                    zf.write(ws.audit_log_path, arcname="vault/.skill-bunker/audit_log.jsonl")
                    file_count += 1

            with zipfile.ZipFile(tmp_zip, "r") as zf_chk:
                bad_member = zf_chk.testzip()
                if bad_member:
                    raise SkillBunkerError(f"Backup archive integrity check failed on `{bad_member}`.")
            os.replace(tmp_zip, out)
        finally:
            if tmp_zip.exists():
                try:
                    tmp_zip.unlink()
                except OSError:
                    pass

    return {
        "backup_path": str(out),
        "file_count": file_count,
        "size_bytes": out.stat().st_size,
        "excluded_secrets": sorted(excluded_exact),
    }


def restore_vault(backup_zip: str | Path, target_dir: str | Path, *, force: bool = False) -> dict[str, Any]:
    """Safely restore a `backup_vault()` ZIP archive into `target_dir` and rebuild indexes."""
    bpath = Path(backup_zip).expanduser().resolve()
    if not bpath.is_file():
        raise SkillBunkerError(f"Backup archive not found: {bpath}")
    dest = Path(target_dir).expanduser().resolve()
    if dest.exists() and any(dest.iterdir()) and not force:
        raise SkillBunkerError(f"Target directory is not empty: {dest}. Pass --force to restore over it.")
    dest.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="bunker_restore_") as tmp:
        ext_root = Path(tmp) / "extracted"
        try:
            with zipfile.ZipFile(bpath, "r") as zf:
                bad_member = zf.testzip()
                if bad_member:
                    raise SkillBunkerError(f"Corrupted backup archive entry: `{bad_member}`.")
                safe_extract_zip(zf, ext_root)
        except zipfile.BadZipFile as exc:
            raise SkillBunkerError(f"Invalid backup ZIP archive: {bpath}") from exc

        src_vault = ext_root / "vault"
        if not src_vault.is_dir():
            raise SkillBunkerError("Backup archive does not contain a `vault/` root directory.")

        restored_files = 0
        for root_dir, _dirnames, filenames in os.walk(src_vault):
            for fname in filenames:
                src_file = Path(root_dir) / fname
                rel = src_file.relative_to(src_vault)
                dst_file = dest / rel
                dst_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_file, dst_file)
                restored_files += 1

    restored_ws = WorkspacePaths(root=dest)
    rebuild_index(restored_ws)
    return {
        "backup_path": str(bpath),
        "restored_to": str(dest),
        "file_count": restored_files,
    }
