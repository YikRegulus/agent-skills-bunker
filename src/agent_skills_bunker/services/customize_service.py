"""3-way customization service: fork base/+custom/, structured unified diffs, mark-merged, reset."""

from __future__ import annotations

import difflib
from pathlib import Path
import shutil
from typing import Any
import uuid

from ..frontmatter import parse_skill_md
from ..fs_utils import (
    assert_safe_child_dir,
    atomic_write_json,
    compute_path_size,
    copy_directory,
    is_probably_text_file,
    iter_skill_files,
    move_to_trash,
    remove_mount,
)
from ..models import SkillBunkerError, now_iso, slugify
from ..paths import WorkspacePaths
from .index_service import rebuild_index
from .library_service import _load_meta_or_raise, _save_meta, inspect_variant_dir


def customize_skill(ws: WorkspacePaths, skill_id: str) -> dict[str, Any]:
    """Fork upstream/ into read-only base/ and editable custom/ for true offline 3-way diffs."""
    meta = _load_meta_or_raise(ws, skill_id)
    upstream_dir = ws.skill_variant_dir(skill_id, "upstream")
    base_dir = ws.skill_variant_dir(skill_id, "base")
    custom_dir = ws.skill_variant_dir(skill_id, "custom")

    if custom_dir.exists():
        meta["has_custom"] = True
        meta["active_variant"] = "custom"
        _save_meta(ws, skill_id, meta)
        rebuild_index(ws)
        return {
            "id": skill_id,
            "created": False,
            "custom_dir": str(custom_dir),
            "base_dir": str(base_dir) if base_dir.exists() else None,
        }

    if not upstream_dir.exists():
        raise SkillBunkerError(f"Skill `{skill_id}` has no upstream/ directory to fork from (pruned={meta.get('pruned')}).")

    copy_directory(upstream_dir, base_dir)
    copy_directory(upstream_dir, custom_dir)

    insp = inspect_variant_dir(ws, custom_dir)
    up_hash = (meta.get("fingerprints") or {}).get("upstream_hash") or insp["dir_hash"]

    meta["has_custom"] = True
    meta["active_variant"] = "custom"
    meta["upstream_updated"] = False
    meta["fingerprints"]["custom_base_hash"] = up_hash
    meta["fingerprints"]["custom_base_commit"] = (meta.get("source") or {}).get("commit", "")
    meta["fingerprints"]["custom_hash"] = insp["dir_hash"]
    meta["metrics"]["custom"] = insp["metrics"]
    meta["environment"]["custom"] = insp["environment"]
    meta["security"]["custom"] = insp["security"]

    _save_meta(ws, skill_id, meta)
    rebuild_index(ws)
    return {
        "id": skill_id,
        "created": True,
        "custom_dir": str(custom_dir),
        "base_dir": str(base_dir),
        "custom_base_hash": up_hash,
    }


def _diff_two_dirs(dir_a: Path, dir_b: Path, label_a: str, label_b: str) -> dict[str, Any]:
    files_a = {p.relative_to(dir_a).as_posix(): p for p in iter_skill_files(dir_a)} if dir_a.exists() else {}
    files_b = {p.relative_to(dir_b).as_posix(): p for p in iter_skill_files(dir_b)} if dir_b.exists() else {}

    all_keys = sorted(set(files_a.keys()) | set(files_b.keys()))
    added: list[str] = []
    removed: list[str] = []
    modified: list[str] = []
    file_diffs: list[dict[str, Any]] = []

    for rel in all_keys:
        pa = files_a.get(rel)
        pb = files_b.get(rel)
        if pa is None and pb is not None:
            added.append(rel)
            diff_text = ""
            if is_probably_text_file(pb):
                b_lines = pb.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
                diff_text = "".join(
                    difflib.unified_diff([], b_lines, fromfile="/dev/null", tofile=f"{label_b}/{rel}")
                )
            file_diffs.append({"file": rel, "status": "added", "diff": diff_text})
        elif pb is None and pa is not None:
            removed.append(rel)
            diff_text = ""
            if is_probably_text_file(pa):
                a_lines = pa.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
                diff_text = "".join(
                    difflib.unified_diff(a_lines, [], fromfile=f"{label_a}/{rel}", tofile="/dev/null")
                )
            file_diffs.append({"file": rel, "status": "removed", "diff": diff_text})
        elif pa is not None and pb is not None:
            if pa.read_bytes() == pb.read_bytes():
                continue
            modified.append(rel)
            if is_probably_text_file(pa) and is_probably_text_file(pb):
                a_lines = pa.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
                b_lines = pb.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
                diff_text = "".join(
                    difflib.unified_diff(a_lines, b_lines, fromfile=f"{label_a}/{rel}", tofile=f"{label_b}/{rel}")
                )
            else:
                diff_text = f"Binary files {label_a}/{rel} and {label_b}/{rel} differ\n"
            file_diffs.append({"file": rel, "status": "modified", "diff": diff_text})

    return {
        "from": label_a,
        "to": label_b,
        "has_changes": bool(added or removed or modified),
        "added": added,
        "removed": removed,
        "modified": modified,
        "files": file_diffs,
    }


def diff_skill(ws: WorkspacePaths, skill_id: str, *, mode: str = "upstream-custom") -> dict[str, Any]:
    """Compute structured file & line unified diffs in 2-way or true 3-way mode."""
    meta = _load_meta_or_raise(ws, skill_id)
    up_dir = ws.skill_variant_dir(skill_id, "upstream")
    base_dir = ws.skill_variant_dir(skill_id, "base")
    custom_dir = ws.skill_variant_dir(skill_id, "custom")

    if mode not in ("upstream-custom", "base-upstream", "base-custom", "3way"):
        raise SkillBunkerError("mode must be one of: upstream-custom, base-upstream, base-custom, 3way")

    if mode in ("upstream-custom", "base-custom", "3way") and not custom_dir.exists():
        raise SkillBunkerError(f"Skill `{skill_id}` has no custom/ directory. Run `skill-bunker customize {skill_id}` first.")

    if mode in ("base-upstream", "base-custom", "3way") and not base_dir.exists():
        raise SkillBunkerError(f"Skill `{skill_id}` has no base/ snapshot directory.")

    if mode == "upstream-custom":
        return {"id": skill_id, "mode": mode, "upstream_updated": meta.get("upstream_updated", False), "diff": _diff_two_dirs(up_dir, custom_dir, "upstream", "custom")}
    if mode == "base-upstream":
        return {"id": skill_id, "mode": mode, "upstream_updated": meta.get("upstream_updated", False), "diff": _diff_two_dirs(base_dir, up_dir, "base", "upstream")}
    if mode == "base-custom":
        return {"id": skill_id, "mode": mode, "upstream_updated": meta.get("upstream_updated", False), "diff": _diff_two_dirs(base_dir, custom_dir, "base", "custom")}

    return {
        "id": skill_id,
        "mode": "3way",
        "upstream_updated": meta.get("upstream_updated", False),
        "base_to_upstream": _diff_two_dirs(base_dir, up_dir, "base", "upstream"),
        "base_to_custom": _diff_two_dirs(base_dir, custom_dir, "base", "custom"),
        "upstream_to_custom": _diff_two_dirs(up_dir, custom_dir, "upstream", "custom"),
    }


def mark_merged(ws: WorkspacePaths, skill_id: str) -> dict[str, Any]:
    """Advance base/ to current upstream/ and clear upstream_updated after merging changes into custom/."""
    meta = _load_meta_or_raise(ws, skill_id)
    up_dir = ws.skill_variant_dir(skill_id, "upstream")
    base_dir = ws.skill_variant_dir(skill_id, "base")
    custom_dir = ws.skill_variant_dir(skill_id, "custom")

    if not custom_dir.exists() or not up_dir.exists():
        raise SkillBunkerError(f"Skill `{skill_id}` requires both upstream/ and custom/ to mark merged.")

    copy_directory(up_dir, base_dir)
    up_insp = inspect_variant_dir(ws, up_dir)
    cu_insp = inspect_variant_dir(ws, custom_dir)

    meta["upstream_updated"] = False
    meta["fingerprints"]["upstream_hash"] = up_insp["dir_hash"]
    meta["fingerprints"]["custom_base_hash"] = up_insp["dir_hash"]
    meta["fingerprints"]["custom_base_commit"] = (meta.get("source") or {}).get("commit", "")
    meta["fingerprints"]["custom_hash"] = cu_insp["dir_hash"]
    meta["metrics"]["custom"] = cu_insp["metrics"]
    meta["environment"]["custom"] = cu_insp["environment"]
    meta["security"]["custom"] = cu_insp["security"]
    if (custom_dir / "SKILL.md").is_file():
        fm = parse_skill_md(custom_dir / "SKILL.md")
        if fm.description:
            meta["description"] = fm.description

    _save_meta(ws, skill_id, meta)
    rebuild_index(ws)
    return {
        "id": skill_id,
        "custom_base_hash": up_insp["dir_hash"],
        "custom_hash": cu_insp["dir_hash"],
        "upstream_updated": False,
    }


def reset_custom(
    ws: WorkspacePaths,
    skill_id: str,
    *,
    confirm_name: str | None = None,
    dry_run: bool = False,
    confirm: bool = False,
) -> dict[str, Any]:
    """Soft-delete custom/ and base/ together into a single vault/.trash/ entry and switch back to upstream."""
    meta = _load_meta_or_raise(ws, skill_id)
    up_dir = ws.skill_variant_dir(skill_id, "upstream")
    custom_dir = ws.skill_variant_dir(skill_id, "custom")
    base_dir = ws.skill_variant_dir(skill_id, "base")

    if not up_dir.exists():
        raise SkillBunkerError(f"Cannot reset `{skill_id}` because upstream/ does not exist.")

    if confirm_name is not None and confirm_name != skill_id:
        raise SkillBunkerError(
            f"确认名称不匹配：需要精确输入技能 ID `{skill_id}`，实际收到 `{confirm_name}`。未删除任何本地微调。"
        )

    if dry_run:
        return {
            "id": skill_id,
            "dry_run": True,
            "reset": False,
            "requires_exact_confirm": skill_id,
            "custom_exists": custom_dir.exists(),
            "base_exists": base_dir.exists(),
            "custom_size_bytes": compute_path_size(custom_dir) if custom_dir.exists() else 0,
            "hint": f"仅预览未删除。执行 `reset-custom {skill_id}` 将移入回收站（可随时 restore 完整恢复 custom/ 与 base/）。",
        }

    trashed_ids: list[str] = []
    skill_root = ws.skill_dir(skill_id)
    if custom_dir.exists() or base_dir.exists():
        stamp = __import__("datetime").datetime.now().strftime("%Y%m%d-%H%M%S")
        trash_id = f"reset-custom-{slugify(skill_id)}-{stamp}-{uuid.uuid4().hex[:6]}"
        entry_dir = ws.trash_dir / trash_id
        payload_dir = entry_dir / "payload"
        payload_dir.mkdir(parents=True, exist_ok=True)
        size_bytes = 0
        if custom_dir.exists():
            size_bytes += compute_path_size(custom_dir)
            shutil.copytree(custom_dir, payload_dir / "custom", symlinks=True)
        if base_dir.exists():
            size_bytes += compute_path_size(base_dir)
            shutil.copytree(base_dir, payload_dir / "base", symlinks=True)
        atomic_write_json(
            entry_dir / "manifest.json",
            {
                "trash_id": trash_id,
                "action": "reset-custom",
                "skill_id": skill_id,
                "original_path": str(custom_dir),
                "is_file": False,
                "file_name": "",
                "was_link_mount": False,
                "link_target": "",
                "size_bytes": size_bytes,
                "created_at": now_iso(),
                "metadata": {"has_base": base_dir.exists(), "has_custom": custom_dir.exists()},
            },
        )
        if custom_dir.exists():
            remove_mount(custom_dir)
        if base_dir.exists():
            remove_mount(base_dir)
        trashed_ids.append(trash_id)

    meta["has_custom"] = False
    meta["active_variant"] = "upstream"
    meta["upstream_updated"] = False
    meta["fingerprints"]["custom_base_hash"] = None
    meta["fingerprints"]["custom_base_commit"] = None
    meta["fingerprints"]["custom_hash"] = None
    meta["metrics"]["custom"] = None
    meta["environment"]["custom"] = None
    meta["security"]["custom"] = None
    if (up_dir / "SKILL.md").is_file():
        fm = parse_skill_md(up_dir / "SKILL.md")
        meta["description"] = fm.description

    _save_meta(ws, skill_id, meta)
    rebuild_index(ws, only_skill_id=skill_id)
    return {
        "id": skill_id,
        "dry_run": False,
        "reset": True,
        "active_variant": "upstream",
        "trashed": trashed_ids,
        "restore_hint": "如需找回刚重置的自定义副本，运行 `trash list` 与 `trash restore <trash-id>`。",
    }
