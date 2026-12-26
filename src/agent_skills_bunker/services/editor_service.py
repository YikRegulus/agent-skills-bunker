"""Controlled file editor for custom/ variants, evaluation reports, comparisons, and bilingual wrapper helper."""

from __future__ import annotations

import difflib
import json
from pathlib import Path
from typing import Any

from ..frontmatter import parse_skill_md
from ..fs_utils import atomic_write_text, is_probably_text_file, iter_skill_files, read_json
from ..models import SkillBunkerError
from ..paths import WorkspacePaths
from .customize_service import customize_skill
from .governance_service import record_audit_event
from .index_service import rebuild_index
from .library_service import _load_meta_or_raise, _save_meta, inspect_variant_dir

ALLOWED_REPORT_FILES = frozenset({"analysis.md", "trials.md"})


def _resolve_safe_rel_path(base_dir: Path, rel_path: str) -> Path:
    clean = (rel_path or "").replace("\\", "/").strip("/")
    if not clean or ".." in clean.split("/") or clean.startswith("/"):
        raise SkillBunkerError(f"Unsafe relative file path rejected: `{rel_path}`")
    base_resolved = base_dir.resolve()
    target = (base_resolved / clean).resolve()
    try:
        target.relative_to(base_resolved)
    except ValueError as exc:
        raise SkillBunkerError(f"Path escapes allowed directory: `{rel_path}`") from exc
    return target


def list_skill_files(ws: WorkspacePaths, skill_id: str, *, variant: str = "active") -> dict[str, Any]:
    meta = _load_meta_or_raise(ws, skill_id)
    v = meta.get("active_variant", "upstream") if variant == "active" else variant
    if v not in ("upstream", "base", "custom"):
        raise SkillBunkerError(f"Invalid variant `{variant}`. Must be active, upstream, base, or custom.")
    vdir = ws.skill_variant_dir(skill_id, v)
    if not vdir.exists():
        return {"id": skill_id, "variant": v, "exists": False, "readonly": v != "custom", "files": []}

    items: list[dict[str, Any]] = []
    for fpath in iter_skill_files(vdir):
        rel = fpath.relative_to(vdir).as_posix()
        try:
            size = fpath.stat().st_size
        except OSError:
            size = 0
        items.append(
            {
                "path": rel,
                "size_bytes": size,
                "is_text": is_probably_text_file(fpath),
            }
        )
    return {
        "id": skill_id,
        "variant": v,
        "exists": True,
        "readonly": v != "custom",
        "files": items,
    }


def read_skill_file(ws: WorkspacePaths, skill_id: str, variant: str, rel_path: str) -> dict[str, Any]:
    meta = _load_meta_or_raise(ws, skill_id)
    v = meta.get("active_variant", "upstream") if variant == "active" else variant
    if v not in ("upstream", "base", "custom"):
        raise SkillBunkerError(f"Invalid variant `{variant}`.")
    vdir = ws.skill_variant_dir(skill_id, v)
    if not vdir.exists():
        raise SkillBunkerError(f"Variant `{v}` does not exist for `{skill_id}`.")
    target = _resolve_safe_rel_path(vdir, rel_path)
    if not target.is_file():
        raise SkillBunkerError(f"File not found: `{v}/{rel_path}`")
    if not is_probably_text_file(target):
        raise SkillBunkerError(f"Binary file cannot be edited as text: `{rel_path}`")
    return {
        "id": skill_id,
        "variant": v,
        "path": target.relative_to(vdir.resolve()).as_posix(),
        "readonly": v != "custom",
        "content": target.read_text(encoding="utf-8", errors="replace"),
    }


def write_custom_file(
    ws: WorkspacePaths,
    skill_id: str,
    rel_path: str,
    content: str,
    *,
    actor: str = "local",
) -> dict[str, Any]:
    """Strictly allow editing files inside `custom/` only; auto-refresh metrics, security audit, and stale approval flags."""
    meta = _load_meta_or_raise(ws, skill_id)
    custom_dir = ws.skill_variant_dir(skill_id, "custom")
    if not custom_dir.exists():
        raise SkillBunkerError(
            f"Skill `{skill_id}` has no custom/ directory yet. Fork it first via `customize {skill_id}`."
        )
    target = _resolve_safe_rel_path(custom_dir, rel_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(target, content)

    insp = inspect_variant_dir(ws, custom_dir)
    meta.setdefault("fingerprints", {})["custom_hash"] = insp["dir_hash"]
    meta.setdefault("metrics", {})["custom"] = insp["metrics"]
    meta.setdefault("environment", {})["custom"] = insp["environment"]
    meta.setdefault("security", {})["custom"] = insp["security"]

    # Update stale approval flags per variant when custom/ changes
    sec = meta.setdefault("security", {})
    rev_hashes = sec.get("reviewed_hashes") or {}
    rev_hash = str(rev_hashes.get("custom") or (sec.get("reviewed_hash") if meta.get("active_variant", "upstream") == "custom" else "") or "")
    sec_stale = bool(sec.get("reviewed") and rev_hash and rev_hash != insp["dir_hash"])
    sec["approval_stale"] = sec_stale

    gov = meta.get("governance") or {}
    app_hashes = gov.get("approved_hashes") or {}
    app_hash = str(app_hashes.get("custom") or (gov.get("approved_hash") if meta.get("active_variant", "upstream") == "custom" else "") or "")
    if gov.get("approval_status") == "approved" and app_hash and app_hash != insp["dir_hash"]:
        gov["approval_stale"] = True
        meta["governance"] = gov

    if meta.get("active_variant") == "custom" and (custom_dir / "SKILL.md").is_file():
        fm = parse_skill_md(custom_dir / "SKILL.md")
        if fm.description:
            meta["description"] = fm.description

    _save_meta(ws, skill_id, meta)
    rebuild_index(ws, only_skill_id=skill_id)
    norm_rel = target.relative_to(custom_dir.resolve()).as_posix()
    record_audit_event(
        ws,
        "editor.save_custom",
        actor=actor,
        target=f"{skill_id}/custom/{norm_rel}",
        details={"risk_level": insp["security"].get("risk_level"), "approval_stale": sec_stale},
    )
    return {
        "id": skill_id,
        "path": norm_rel,
        "custom_hash": insp["dir_hash"],
        "security": insp["security"],
        "metrics": insp["metrics"],
        "approval_stale": sec_stale,
    }


def read_report_file(ws: WorkspacePaths, skill_id: str, report_name: str) -> dict[str, Any]:
    _load_meta_or_raise(ws, skill_id)
    if report_name not in ALLOWED_REPORT_FILES:
        raise SkillBunkerError(f"Unsupported report file `{report_name}`. Allowed: {', '.join(sorted(ALLOWED_REPORT_FILES))}")
    rpath = ws.skill_reports_dir(skill_id) / report_name
    content = rpath.read_text(encoding="utf-8", errors="replace") if rpath.is_file() else ""
    return {"id": skill_id, "report_name": report_name, "exists": rpath.is_file(), "content": content}


def write_report_file(
    ws: WorkspacePaths,
    skill_id: str,
    report_name: str,
    content: str,
    *,
    actor: str = "local",
) -> dict[str, Any]:
    _load_meta_or_raise(ws, skill_id)
    if report_name not in ALLOWED_REPORT_FILES:
        raise SkillBunkerError(f"Unsupported report file `{report_name}`. Allowed: {', '.join(sorted(ALLOWED_REPORT_FILES))}")
    if report_name == "eval_cases.json":
        try:
            parsed = json.loads(content)
            if not isinstance(parsed, dict):
                raise SkillBunkerError("eval_cases.json must be a JSON object.")
        except json.JSONDecodeError as exc:
            raise SkillBunkerError(f"Invalid JSON in eval_cases.json: {exc}") from exc
    rpath = ws.skill_reports_dir(skill_id) / report_name
    rpath.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(rpath, content)
    rebuild_index(ws)
    record_audit_event(ws, "editor.save_report", actor=actor, target=f"{skill_id}/reports/{report_name}")
    return {"id": skill_id, "report_name": report_name, "saved": True}


def read_comparison_file(ws: WorkspacePaths, slug: str) -> dict[str, Any]:
    if not slug or "/" in slug or "\\" in slug or ".." in slug:
        raise SkillBunkerError(f"Invalid comparison slug: `{slug}`")
    cpath = ws.comparisons_dir / f"{slug}.md"
    if not cpath.is_file():
        raise SkillBunkerError(f"Comparison report not found: `{slug}`")
    return {"slug": slug, "content": cpath.read_text(encoding="utf-8", errors="replace")}


def write_comparison_file(ws: WorkspacePaths, slug: str, content: str, *, actor: str = "local") -> dict[str, Any]:
    if not slug or "/" in slug or "\\" in slug or ".." in slug:
        raise SkillBunkerError(f"Invalid comparison slug: `{slug}`")
    cpath = ws.comparisons_dir / f"{slug}.md"
    cpath.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(cpath, content)
    rebuild_index(ws)
    record_audit_event(ws, "editor.save_comparison", actor=actor, target=f"comparisons/{slug}.md")
    return {"slug": slug, "saved": True}


def _build_bilingual_wrapped_text(raw: str, zh_keywords: str, language_rule: str) -> str:
    lines = raw.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        header = f"> **语言规范**：{language_rule}\n\n"
        return header + raw

    end_idx = -1
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx == -1:
        return f"> **语言规范**：{language_rule}\n\n" + raw

    fm_lines = lines[1:end_idx]
    body_lines = lines[end_idx + 1 :]

    kw = zh_keywords.strip()
    if kw:
        updated_fm: list[str] = []
        desc_patched = False
        idx = 0
        while idx < len(fm_lines):
            ln = fm_lines[idx]
            if not desc_patched and ln.lstrip().startswith("description:"):
                stripped = ln.rstrip("\r\n")
                eol = ln[len(stripped) :] or "\n"
                if stripped.endswith((">-", "|", ">", "|-", ">+", "|+")):
                    updated_fm.append(ln)
                    block_lines: list[str] = []
                    idx += 1
                    while idx < len(fm_lines):
                        sub = fm_lines[idx]
                        if sub.strip() == "" or sub.startswith((" ", "\t")):
                            block_lines.append(sub)
                            idx += 1
                        else:
                            break
                    block_text = "".join(block_lines)
                    if kw not in block_text:
                        last_content_idx = -1
                        for b_i in range(len(block_lines) - 1, -1, -1):
                            if block_lines[b_i].strip():
                                last_content_idx = b_i
                                break
                        if last_content_idx >= 0:
                            orig = block_lines[last_content_idx].rstrip("\r\n")
                            b_eol = block_lines[last_content_idx][len(orig) :] or "\n"
                            block_lines[last_content_idx] = f"{orig} {kw}{b_eol}"
                        else:
                            block_lines.insert(0, f"  {kw}\n")
                    updated_fm.extend(block_lines)
                    desc_patched = True
                    continue
                if kw not in stripped:
                    if stripped.endswith(('"', "'")) and len(stripped) > 2:
                        q = stripped[-1]
                        stripped = stripped[:-1] + f" {kw}{q}"
                    else:
                        stripped = stripped + f" {kw}"
                updated_fm.append(stripped + eol)
                desc_patched = True
            else:
                updated_fm.append(ln)
            idx += 1
        fm_lines = updated_fm

    body = "".join(body_lines)
    if "语言规范" not in body[:400]:
        body = f"\n> **语言规范**：{language_rule}\n" + body
    return lines[0] + "".join(fm_lines) + lines[end_idx] + body


def apply_bilingual_wrapper(
    ws: WorkspacePaths,
    skill_id: str,
    *,
    zh_keywords: str | None = None,
    language_rule: str | None = None,
    apply: bool = False,
    actor: str = "local",
) -> dict[str, Any]:
    """Preview or apply a lightweight bilingual wrapper to custom/SKILL.md without full translation."""
    meta = _load_meta_or_raise(ws, skill_id)
    custom_dir = ws.skill_variant_dir(skill_id, "custom")
    src_skill_md = (custom_dir / "SKILL.md") if custom_dir.exists() else (ws.skill_variant_dir(skill_id, "upstream") / "SKILL.md")
    if not src_skill_md.is_file():
        raise SkillBunkerError(f"No SKILL.md found for `{skill_id}`.")

    raw = src_skill_md.read_text(encoding="utf-8", errors="replace")
    default_kw = (meta.get("summary") or "适用于中文日常与专业任务场景").strip()
    kw = (zh_keywords if zh_keywords is not None else default_kw).strip()
    rule = (
        language_rule
        or "默认遵循用户提问语言自然回复；中文提问请使用清晰、自然、无翻译腔的中文。"
    ).strip()
    wrapped = _build_bilingual_wrapped_text(raw, kw, rule)
    diff = "".join(
        difflib.unified_diff(
            raw.splitlines(keepends=True),
            wrapped.splitlines(keepends=True),
            fromfile="before/SKILL.md",
            tofile="custom/SKILL.md",
        )
    )

    if not apply:
        return {
            "id": skill_id,
            "applied": False,
            "diff": diff,
            "zh_keywords": kw,
            "language_rule": rule,
        }

    if not custom_dir.exists():
        customize_skill(ws, skill_id)
    res = write_custom_file(ws, skill_id, "SKILL.md", wrapped, actor=actor)
    meta2 = _load_meta_or_raise(ws, skill_id)
    if meta2.get("status") in ("inbox", "analyzed", "adopted"):
        meta2["status"] = "customized"
        _save_meta(ws, skill_id, meta2)
        rebuild_index(ws)
    return {
        "id": skill_id,
        "applied": True,
        "diff": diff,
        "save_result": res,
    }
