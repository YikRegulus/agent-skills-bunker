"""Library service: intake (local/git/url/npx/ingest/new), dedup, audit, meta, check-updates, prune, wishlist, catalog-brief."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
from typing import Any
from urllib.parse import urlparse
import urllib.request
import zipfile

from ..analyzer import compute_variant_metrics, estimate_tokens
from ..auditor import check_local_cli_availability, detect_environment, scan_security
from ..frontmatter import parse_skill_md
from ..fs_utils import (
    assert_safe_child_dir,
    atomic_write_json,
    atomic_write_text,
    compute_path_size,
    copy_directory,
    detect_license,
    hash_directory,
    hash_normalized_content,
    list_trash_entries,
    move_to_trash,
    read_json,
    remove_mount,
    safe_remove_child,
)
from ..models import (
    DuplicateSkillError,
    SCHEMA_VERSION,
    SkillBunkerError,
    SkillNotFoundError,
    VALID_EVAL_LEVELS,
    VALID_SKILL_TYPES,
    VALID_STAGES,
    VALID_STATUSES,
    category_matches,
    now_iso,
    slugify,
)
from ..paths import WorkspacePaths, is_protected_meta_skill
from ..templates import (
    default_bunker_config,
    default_profiles_config,
    render_analysis_template,
    render_eval_cases_template,
    render_new_skill_md,
    render_trials_template,
)
from .index_service import load_all_metas, rebuild_index


def _load_meta_or_raise(ws: WorkspacePaths, skill_id: str) -> dict[str, Any]:
    path = ws.skill_meta(skill_id)
    if not path.is_file():
        raise SkillNotFoundError(f"Skill not found in vault: {skill_id}")
    data = read_json(path)
    if not isinstance(data, dict):
        raise SkillBunkerError(f"Corrupted meta.json for skill: {skill_id}")
    return data


def _save_meta(ws: WorkspacePaths, skill_id: str, meta: dict[str, Any]) -> None:
    atomic_write_json(ws.skill_meta(skill_id), meta)


def inspect_variant_dir(ws: WorkspacePaths, variant_dir: Path) -> dict[str, Any]:
    """Compute hashes, metrics, security audit, and environment metadata for a variant dir."""
    return {
        "dir_hash": hash_directory(variant_dir),
        "content_hash": hash_normalized_content(variant_dir),
        "metrics": compute_variant_metrics(variant_dir),
        "security": scan_security(variant_dir, ws.audit_rules_config),
        "environment": detect_environment(variant_dir),
    }


def _find_duplicate_by_content_hash(ws: WorkspacePaths, content_hash: str) -> str | None:
    for meta in load_all_metas(ws):
        fps = meta.get("fingerprints") or {}
        if fps.get("upstream_content_hash") == content_hash:
            return meta["id"]
    return None


def _choose_skill_id(ws: WorkspacePaths, base_name: str, owner: str = "", explicit_id: str | None = None) -> str:
    if explicit_id:
        sid = slugify(explicit_id)
        if ws.skill_dir(sid).exists():
            raise SkillBunkerError(f"Skill ID already exists: {sid}")
        return sid

    base = slugify(base_name)
    if not ws.skill_dir(base).exists():
        return base

    if owner:
        candidate = f"{base}--{slugify(owner)}"
        if not ws.skill_dir(candidate).exists():
            return candidate

    idx = 2
    while ws.skill_dir(f"{base}-{idx}").exists():
        idx += 1
    return f"{base}-{idx}"


def _find_skill_dirs_in_tree(root: Path) -> list[Path]:
    """Find all directories inside root that contain SKILL.md."""
    found: list[Path] = []
    if (root / "SKILL.md").is_file():
        found.append(root)
        return found
    for p in sorted(root.rglob("SKILL.md")):
        if ".git" in p.parts or "node_modules" in p.parts:
            continue
        found.append(p.parent)
    return found


def _extract_github_owner_repo(url: str) -> tuple[str, str]:
    m = re.search(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?(?:/|$)", url, re.IGNORECASE)
    if m:
        return (m.group(1), m.group(2))
    return ("", "")


def _import_from_prepared_dir(
    ws: WorkspacePaths,
    src_dir: Path,
    *,
    source: dict[str, Any],
    skill_id: str | None = None,
    category: str | None = None,
    force: bool = False,
    extra_license_roots: list[Path] | None = None,
    create_as_original: bool = False,
) -> dict[str, Any]:
    skill_md = src_dir / "SKILL.md"
    if not skill_md.is_file():
        raise SkillBunkerError(f"Directory does not contain SKILL.md: {src_dir}")

    fm = parse_skill_md(skill_md)
    insp = inspect_variant_dir(ws, src_dir)

    if not force:
        dup_id = _find_duplicate_by_content_hash(ws, insp["content_hash"])
        if dup_id:
            raise DuplicateSkillError(
                f"Identical skill content already exists in vault as `{dup_id}`. Pass --force to import anyway.",
                details={"duplicate_of": dup_id, "content_hash": insp["content_hash"]},
            )

    owner = str(source.get("owner", "") or "")
    chosen_id = _choose_skill_id(ws, fm.name or src_dir.name, owner=owner, explicit_id=skill_id)
    license_name = detect_license(
        src_dir,
        fallback_frontmatter_license=fm.license,
        extra_roots=extra_license_roots,
    )

    skill_root = ws.skill_dir(chosen_id)
    reports_dir = ws.skill_reports_dir(chosen_id)
    reports_dir.mkdir(parents=True, exist_ok=True)

    ts = now_iso()
    source_record = {
        "type": source.get("type", "local"),
        "owner": owner,
        "repo": source.get("repo", ""),
        "url": source.get("url", ""),
        "package": source.get("package", ""),
        "subpath": source.get("subpath", ""),
        "ref": source.get("ref", ""),
        "commit": source.get("commit", ""),
        "license": license_name,
        "imported_at": ts,
        "updated_at": ts,
    }

    if create_as_original:
        custom_dir = ws.skill_variant_dir(chosen_id, "custom")
        copy_directory(src_dir, custom_dir)
        active_variant = "custom"
        has_custom = True
        fingerprints = {
            "upstream_hash": None,
            "upstream_content_hash": insp["content_hash"],
            "custom_base_hash": None,
            "custom_base_commit": None,
            "custom_hash": insp["dir_hash"],
        }
        metrics_block = {"upstream": None, "custom": insp["metrics"]}
        env_block = {"upstream": None, "custom": insp["environment"]}
        sec_block = {"upstream": None, "custom": insp["security"], "reviewed": False, "reviewed_note": ""}
    else:
        upstream_dir = ws.skill_variant_dir(chosen_id, "upstream")
        copy_directory(src_dir, upstream_dir)
        active_variant = "upstream"
        has_custom = False
        fingerprints = {
            "upstream_hash": insp["dir_hash"],
            "upstream_content_hash": insp["content_hash"],
            "custom_base_hash": None,
            "custom_base_commit": None,
            "custom_hash": None,
        }
        metrics_block = {"upstream": insp["metrics"], "custom": None}
        env_block = {"upstream": insp["environment"], "custom": None}
        sec_block = {"upstream": insp["security"], "custom": None, "reviewed": False, "reviewed_note": ""}

    meta: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "id": chosen_id,
        "name": fm.name or chosen_id,
        "description": fm.description,
        "summary": "",
        "category": category or "other/uncategorized",
        "tags": [],
        "status": "customized" if create_as_original else "inbox",
        "eval_level": "L0",
        "pinned": False,
        "pruned": False,
        "applicability": {
            "use_when": [],
            "avoid_when": [],
            "tech_stack": [],
            "workflow_stage": [],
            "skill_type": "",
        },
        "caveats": [],
        "rating": {
            "overall": None,
            "safety": None,
            "quality": None,
            "reliability": None,
            "cost": None,
        },
        "curation": {
            "superseded_by": None,
            "supersedes": [],
            "compared_in": [],
            "pairs_with": [],
            "conflicts_with": [],
            "rejection_reason": "",
        },
        "active_variant": active_variant,
        "has_custom": has_custom,
        "upstream_updated": False,
        "source": source_record,
        "fingerprints": fingerprints,
        "metrics": metrics_block,
        "environment": env_block,
        "security": sec_block,
        "notes": "",
    }

    _save_meta(ws, chosen_id, meta)
    atomic_write_text(reports_dir / "analysis.md", render_analysis_template(meta))
    atomic_write_text(reports_dir / "trials.md", render_trials_template(meta))
    atomic_write_json(reports_dir / "eval_cases.json", render_eval_cases_template(meta))
    rebuild_index(ws)

    return {
        "id": chosen_id,
        "name": meta["name"],
        "category": meta["category"],
        "license": license_name,
        "risk_level": insp["security"]["risk_level"],
        "findings_count": insp["security"]["findings_count"],
        "os_compat": insp["environment"]["os_compat"],
        "metadata_tokens": insp["metrics"]["metadata_tokens"],
        "total_bundle_tokens": insp["metrics"]["total_bundle_tokens"],
        "frontmatter_warnings": fm.warnings,
        "skill_dir": str(skill_root),
    }


def _safe_extract_zip(zip_path: Path, dest_dir: Path) -> Path:
    """Safely extract a zip archive preventing Zip-Slip path traversal, unwrapping single top-level folder."""
    dest_resolved = dest_dir.resolve()
    dest_resolved.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            member_path = (dest_resolved / member.filename).resolve()
            if dest_resolved != member_path and dest_resolved not in member_path.parents:
                raise SkillBunkerError(f"Unsafe path in zip archive: {member.filename}")
        zf.extractall(dest_resolved)

    entries = [p for p in dest_resolved.iterdir() if p.name != "__MACOSX"]
    if len(entries) == 1 and entries[0].is_dir():
        return entries[0]
    return dest_resolved


def import_local(
    ws: WorkspacePaths,
    src_path: str | Path,
    *,
    skill_id: str | None = None,
    category: str | None = None,
    import_all: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    path = Path(src_path).expanduser().resolve()
    if not path.exists():
        raise SkillBunkerError(f"Source path does not exist: {path}")
    if path.is_file() and path.suffix.lower() == ".zip":
        with tempfile.TemporaryDirectory(prefix="skill_bunker_zip_") as tmp:
            extracted_root = _safe_extract_zip(path, Path(tmp) / "unzipped")
            found = _find_skill_dirs_in_tree(extracted_root)
            if not found:
                raise SkillBunkerError(f"No SKILL.md found inside zip archive: {path}")
            if len(found) == 1:
                return _import_from_prepared_dir(
                    ws,
                    found[0],
                    source={"type": "local", "url": str(path)},
                    skill_id=skill_id,
                    category=category,
                    force=force,
                    extra_license_roots=[extracted_root],
                )
            if not import_all:
                names = [parse_skill_md(d / "SKILL.md").name or d.name for d in found[:15]]
                raise SkillBunkerError(
                    f"Zip archive contains {len(found)} skills ({', '.join(names)}...). "
                    "Pass --all to batch import all skills from this zip."
                )
            imported: list[dict[str, Any]] = []
            skipped: list[dict[str, Any]] = []
            for sdir in found:
                try:
                    imported.append(
                        _import_from_prepared_dir(
                            ws,
                            sdir,
                            source={"type": "local", "url": str(path)},
                            category=category,
                            force=force,
                            extra_license_roots=[extracted_root],
                        )
                    )
                except DuplicateSkillError as exc:
                    skipped.append({"path": sdir.name, "duplicate_of": exc.details.get("duplicate_of")})
            return {"source_zip": str(path), "imported_count": len(imported), "imported": imported, "skipped_duplicates": skipped}

    if path.is_file() and path.name == "SKILL.md":
        path = path.parent
    return _import_from_prepared_dir(
        ws,
        path,
        source={"type": "local", "url": str(path)},
        skill_id=skill_id,
        category=category,
        force=force,
    )


def _github_api_headers() -> dict[str, str]:
    headers = {
        "User-Agent": "skill-bunker/0.1",
        "Accept": "application/vnd.github+json",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token.strip()}"
    return headers


def _fetch_github_head_commit(owner: str, repo: str, ref: str | None = None) -> tuple[str | None, str]:
    """Pure-Python GitHub REST probe for default branch & HEAD commit SHA (zero-Git support)."""
    api_base = os.environ.get("SKILL_BUNKER_GITHUB_API_BASE", "https://api.github.com").rstrip("/")
    headers = _github_api_headers()
    target_ref = ref
    try:
        if not target_ref:
            req_repo = urllib.request.Request(f"{api_base}/repos/{owner}/{repo}", headers=headers)
            with urllib.request.urlopen(req_repo, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            if isinstance(data, dict) and data.get("default_branch"):
                target_ref = str(data["default_branch"])
        if target_ref:
            req_commit = urllib.request.Request(
                f"{api_base}/repos/{owner}/{repo}/commits/{target_ref}", headers=headers
            )
            with urllib.request.urlopen(req_commit, timeout=8) as resp:
                cdata = json.loads(resp.read().decode("utf-8", errors="replace"))
            if isinstance(cdata, dict) and cdata.get("sha"):
                return (target_ref, str(cdata["sha"]))
    except Exception:
        return (target_ref, "")
    return (target_ref, "")


def _resolve_github_archive_base(ws: WorkspacePaths | None = None) -> str:
    env_base = os.environ.get("SKILL_BUNKER_GITHUB_ARCHIVE_BASE")
    if env_base:
        return env_base.rstrip("/")
    if ws is not None:
        cfg = read_json(ws.bunker_config, default_bunker_config()) or default_bunker_config()
        cfg_base = str(cfg.get("github_archive_base") or "").strip()
        if cfg_base:
            return cfg_base.rstrip("/")
    return "https://github.com"


def _download_github_zip(
    repo_url: str,
    dest: Path,
    ref: str | None = None,
    *,
    ws: WorkspacePaths | None = None,
) -> tuple[str, str]:
    """Zero-Git fallback: download GitHub repo archive ZIP via stdlib urllib + zipfile."""
    owner, repo = _extract_github_owner_repo(repo_url)
    if not owner or not repo:
        raise SkillBunkerError(
            f"Git is not installed and `{repo_url}` is not a standard GitHub URL for ZIP fallback. "
            "Install Git or download the repo as a .zip and run `skill-bunker import-local <file.zip>`."
        )
    archive_base = _resolve_github_archive_base(ws)

    # Probe real default branch & commit SHA via GitHub REST API when using default GitHub or explicit API base
    api_ref: str | None = None
    api_commit = ""
    if os.environ.get("SKILL_BUNKER_GITHUB_API_BASE") or archive_base == "https://github.com":
        api_ref, api_commit = _fetch_github_head_commit(owner, repo, ref=ref)

    candidate_refs: list[str] = []
    for cand in (ref, api_ref, "main", "master"):
        if cand and cand not in candidate_refs:
            candidate_refs.append(cand)
    last_err: Exception | None = None

    with tempfile.TemporaryDirectory(prefix="skill_bunker_ghzip_") as tmp:
        zip_file = Path(tmp) / "repo.zip"
        for cand_ref in candidate_refs:
            zip_url = f"{archive_base}/{owner}/{repo}/archive/refs/heads/{cand_ref}.zip"
            try:
                req = urllib.request.Request(zip_url, headers={"User-Agent": "skill-bunker/0.1"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    zip_file.write_bytes(resp.read())
                extracted = _safe_extract_zip(zip_file, Path(tmp) / "extracted")
                copy_directory(extracted, dest)
                matched_commit = api_commit if (api_commit and (cand_ref == api_ref or cand_ref == ref)) else ""
                return (cand_ref, matched_commit)
            except Exception as exc:
                last_err = exc
                continue
    raise SkillBunkerError(
        f"Failed to download GitHub ZIP archive for {repo_url}: {last_err}. "
        "如在受限网络环境下，可在 config/bunker.json 配置 github_archive_base 镜像或直接下载 .zip 后用 import-local 导入。"
    )


def _git_clone_shallow(
    repo_url: str,
    dest: Path,
    ref: str | None = None,
    *,
    ws: WorkspacePaths | None = None,
) -> tuple[str, str]:
    git_bin = shutil.which("git")
    owner, repo = _extract_github_owner_repo(repo_url)

    if not git_bin:
        return _download_github_zip(repo_url, dest, ref=ref, ws=ws)

    cmd = [git_bin, "clone", "--depth", "1"]
    if ref:
        cmd.extend(["--branch", ref])
    cmd.extend([repo_url, str(dest)])
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        if owner and repo:
            try:
                return _download_github_zip(repo_url, dest, ref=ref, ws=ws)
            except SkillBunkerError:
                pass
        raise SkillBunkerError(f"git clone failed for {repo_url}: {(proc.stderr or proc.stdout).strip()}")

    commit_proc = subprocess.run(
        [git_bin, "rev-parse", "HEAD"], cwd=str(dest), capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    commit = commit_proc.stdout.strip() if commit_proc.returncode == 0 else ""

    branch_proc = subprocess.run(
        [git_bin, "rev-parse", "--abbrev-ref", "HEAD"],
        cwd=str(dest),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    actual_ref = ref or (branch_proc.stdout.strip() if branch_proc.returncode == 0 else "main")
    return (actual_ref, commit)


def scan_git(ws: WorkspacePaths, repo_url: str, *, ref: str | None = None) -> dict[str, Any]:
    """Shallow-clone a git repo into a temp dir and preview all candidate skills before importing."""
    with tempfile.TemporaryDirectory(prefix="skill_bunker_scan_") as tmp:
        clone_dir = (Path(tmp) / "repo").resolve()
        actual_ref, commit = _git_clone_shallow(repo_url, clone_dir, ref=ref, ws=ws)
        skill_dirs = _find_skill_dirs_in_tree(clone_dir)
        candidates: list[dict[str, Any]] = []
        for sdir in skill_dirs:
            rel = sdir.relative_to(clone_dir).as_posix()
            fm = parse_skill_md(sdir / "SKILL.md")
            insp = inspect_variant_dir(ws, sdir)
            dup = _find_duplicate_by_content_hash(ws, insp["content_hash"])
            candidates.append(
                {
                    "name": fm.name or sdir.name,
                    "subpath": "" if rel == "." else rel,
                    "description": fm.description[:140],
                    "metadata_tokens": insp["metrics"]["metadata_tokens"],
                    "total_bundle_tokens": insp["metrics"]["total_bundle_tokens"],
                    "risk_level": insp["security"]["risk_level"],
                    "os_compat": insp["environment"]["os_compat"],
                    "duplicate_of": dup,
                }
            )
        return {
            "repo_url": repo_url,
            "ref": actual_ref,
            "commit": commit,
            "count": len(candidates),
            "candidates": candidates,
        }


def import_git(
    ws: WorkspacePaths,
    repo_url: str,
    *,
    subpath: str | None = None,
    ref: str | None = None,
    skills: list[str] | None = None,
    import_all: bool = False,
    skill_id: str | None = None,
    category: str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    owner, repo = _extract_github_owner_repo(repo_url)
    with tempfile.TemporaryDirectory(prefix="skill_bunker_git_") as tmp:
        clone_dir = (Path(tmp) / "repo").resolve()
        actual_ref, commit = _git_clone_shallow(repo_url, clone_dir, ref=ref, ws=ws)

        targets: list[Path] = []
        if subpath:
            candidate = (clone_dir / subpath).resolve()
            if not candidate.exists():
                raise SkillBunkerError(f"Subpath not found in repo: {subpath}")
            if (candidate / "SKILL.md").is_file():
                targets = [candidate]
            else:
                targets = _find_skill_dirs_in_tree(candidate)
        else:
            all_found = _find_skill_dirs_in_tree(clone_dir)
            if not all_found:
                raise SkillBunkerError(f"No SKILL.md found in repository: {repo_url}")
            if skills:
                wanted = {s.strip().lower() for s in skills if s.strip()}
                for d in all_found:
                    fm = parse_skill_md(d / "SKILL.md")
                    if d.name.lower() in wanted or fm.name.lower() in wanted:
                        targets.append(d)
                if not targets:
                    raise SkillBunkerError(f"None of requested skills {sorted(wanted)} were found in {repo_url}")
            elif import_all or len(all_found) == 1:
                targets = all_found
            else:
                names = [parse_skill_md(d / "SKILL.md").name or d.name for d in all_found[:15]]
                raise SkillBunkerError(
                    f"Repository contains {len(all_found)} skills ({', '.join(names)}...). "
                    "Use --scan to preview, --skill <name> to select, --subpath <dir>, or --all to batch import."
                )

        imported: list[dict[str, Any]] = []
        skipped_duplicates: list[dict[str, Any]] = []
        for sdir in targets:
            rel = sdir.relative_to(clone_dir).as_posix()
            sub = "" if rel == "." else rel
            try:
                res = _import_from_prepared_dir(
                    ws,
                    sdir,
                    source={
                        "type": "git",
                        "owner": owner,
                        "repo": repo,
                        "url": repo_url,
                        "subpath": sub,
                        "ref": actual_ref,
                        "commit": commit,
                    },
                    skill_id=skill_id if len(targets) == 1 else None,
                    category=category,
                    force=force,
                    extra_license_roots=[clone_dir],
                )
                imported.append(res)
            except DuplicateSkillError as exc:
                if len(targets) == 1:
                    raise
                skipped_duplicates.append({"subpath": sub, "duplicate_of": exc.details.get("duplicate_of")})

        return {
            "repo_url": repo_url,
            "ref": actual_ref,
            "commit": commit,
            "imported_count": len(imported),
            "imported": imported,
            "skipped_duplicates": skipped_duplicates,
        }


def parse_url_source(url: str) -> dict[str, Any]:
    """Classify a pasted URL into github_tree, github_blob, github_repo, or raw_url."""
    cleaned = url.strip()
    m_tree = re.match(r"^https?://github\.com/([^/]+)/([^/]+)/tree/([^/]+)(?:/(.*))?$", cleaned, re.IGNORECASE)
    if m_tree:
        owner, repo, ref, subpath = m_tree.groups()
        return {
            "kind": "github_tree",
            "owner": owner,
            "repo": repo,
            "repo_url": f"https://github.com/{owner}/{repo}.git",
            "ref": ref,
            "subpath": (subpath or "").strip("/"),
        }

    m_blob = re.match(r"^https?://github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.+)$", cleaned, re.IGNORECASE)
    if m_blob:
        owner, repo, ref, file_path = m_blob.groups()
        norm_fp = file_path.strip("/")
        is_skill_md = norm_fp.lower() == "skill.md" or norm_fp.lower().endswith("/skill.md")
        parent_subpath = norm_fp.rsplit("/", 1)[0] if "/" in norm_fp else ""
        return {
            "kind": "github_blob",
            "owner": owner,
            "repo": repo,
            "repo_url": f"https://github.com/{owner}/{repo}.git",
            "ref": ref,
            "file_path": norm_fp,
            "parent_subpath": parent_subpath,
            "is_skill_md": is_skill_md,
            "raw_url": f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{norm_fp}",
            "original_url": cleaned,
        }

    m_repo = re.match(r"^https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$", cleaned, re.IGNORECASE)
    if m_repo:
        owner, repo = m_repo.groups()
        return {
            "kind": "github_repo",
            "owner": owner,
            "repo": repo,
            "repo_url": f"https://github.com/{owner}/{repo}.git",
        }

    return {"kind": "raw_url", "raw_url": cleaned, "original_url": cleaned}


def import_url(
    ws: WorkspacePaths,
    url: str,
    *,
    skill_id: str | None = None,
    category: str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    parsed = parse_url_source(url)
    kind = parsed["kind"]

    if kind == "github_tree":
        return import_git(
            ws,
            parsed["repo_url"],
            subpath=parsed["subpath"] or None,
            ref=parsed["ref"],
            skill_id=skill_id,
            category=category,
            force=force,
        )
    if kind == "github_repo":
        return import_git(ws, parsed["repo_url"], skill_id=skill_id, category=category, force=force)

    fallback_warning: str | None = None
    if kind == "github_blob" and parsed.get("is_skill_md"):
        # Capture the entire parent directory (preserving scripts/ and references/) instead of only SKILL.md
        try:
            return import_git(
                ws,
                parsed["repo_url"],
                subpath=parsed.get("parent_subpath") or None,
                ref=parsed.get("ref") or None,
                skill_id=skill_id,
                category=category,
                force=force,
            )
        except DuplicateSkillError:
            raise
        except SkillBunkerError as exc:
            fallback_warning = (
                f"Full directory fetch for GitHub SKILL.md failed ({exc.message}); "
                "fell back to single SKILL.md download (sibling scripts/references may be missing)."
            )

    raw_url = parsed["raw_url"]
    with tempfile.TemporaryDirectory(prefix="skill_bunker_url_") as tmp:
        skill_dir = Path(tmp) / "skill"
        skill_dir.mkdir(parents=True, exist_ok=True)
        try:
            req = urllib.request.Request(raw_url, headers={"User-Agent": "skill-bunker/0.1"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                content = resp.read().decode("utf-8", errors="replace")
        except Exception as exc:
            raise SkillBunkerError(f"Failed to download URL {raw_url}: {exc}") from exc

        atomic_write_text(skill_dir / "SKILL.md", content)
        fallback_name = Path(urlparse(raw_url).path).parent.name or "imported-skill"
        if fallback_name in ("", "/"):
            fallback_name = "imported-skill"
        res = _import_from_prepared_dir(
            ws,
            skill_dir,
            source={
                "type": "url",
                "owner": parsed.get("owner", ""),
                "repo": parsed.get("repo", ""),
                "url": parsed.get("original_url", raw_url),
                "ref": parsed.get("ref", ""),
            },
            skill_id=skill_id,
            category=category,
            force=force,
        )
        if fallback_warning:
            res["warning"] = fallback_warning
        return res


def import_npx(
    ws: WorkspacePaths,
    package_spec: str,
    *,
    skill_id: str | None = None,
    category: str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Run `npx skills add <pkg> -y` in an isolated sandbox and capture installed skill directories via diff."""
    npx_bin = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx_bin:
        raise SkillBunkerError(
            "未检测到 `npx`（需要安装 Node.js 才能运行 `import-npx`）。"
            "你可以先安装 Node.js，或直接把 GitHub 仓库链接粘贴给 `import-url` / `import-git`（无需 Node.js 和 Git）。"
        )
    with tempfile.TemporaryDirectory(prefix="skill_bunker_npx_") as tmp:
        sandbox = Path(tmp)
        skills_root = sandbox / ".agents" / "skills"
        skills_root.mkdir(parents=True, exist_ok=True)
        before = set(p.name for p in skills_root.iterdir() if p.is_dir())

        proc = subprocess.run(
            [npx_bin, "--yes", "skills", "add", package_spec, "-y"],
            cwd=str(sandbox),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            raise SkillBunkerError(
                f"npx skills add failed for {package_spec}: {(proc.stderr or proc.stdout).strip()}"
            )

        after_dirs = [p for p in skills_root.iterdir() if p.is_dir() and p.name not in before]
        if not after_dirs:
            after_dirs = _find_skill_dirs_in_tree(sandbox)
        if not after_dirs:
            raise SkillBunkerError(f"No skills were captured after running `npx skills add {package_spec}`.")

        owner = package_spec.split("/", 1)[0] if "/" in package_spec else ""
        repo_part = package_spec.split("/", 1)[1].split("@", 1)[0] if "/" in package_spec else ""
        imported: list[dict[str, Any]] = []
        for sdir in after_dirs:
            res = _import_from_prepared_dir(
                ws,
                sdir,
                source={
                    "type": "npx",
                    "owner": owner,
                    "repo": repo_part,
                    "package": package_spec,
                    "url": f"https://github.com/{owner}/{repo_part}" if owner and repo_part else "",
                },
                skill_id=skill_id if len(after_dirs) == 1 else None,
                category=category,
                force=force,
            )
            imported.append(res)
        return {"package": package_spec, "imported_count": len(imported), "imported": imported}


def ingest_skills(
    ws: WorkspacePaths,
    *,
    from_path: str | Path | None = None,
    target_alias: str | None = None,
    clean_source: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    """Ingest unmanaged skills from .agents/skills/ or any external path / target alias."""
    scan_dirs: list[Path] = []
    is_workspace_agents = False

    if target_alias:
        targets_cfg = read_json(ws.targets_local, {"targets": {}}) or {"targets": {}}
        tinfo = (targets_cfg.get("targets") or {}).get(target_alias)
        if not tinfo:
            raise SkillBunkerError(f"Unknown target alias: {target_alias}")
        for p in tinfo.get("paths", []):
            scan_dirs.append(Path(p).expanduser().resolve())
    elif from_path:
        scan_dirs.append(Path(from_path).expanduser().resolve())
    else:
        scan_dirs.append(ws.agents_skills_dir)
        is_workspace_agents = True

    active_state = read_json(ws.active_json, {"active": {}}) or {"active": {}}
    active_ids = set((active_state.get("active") or {}).keys())

    imported: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    registered_deployments: int = 0
    deployments_state = read_json(ws.deployments_json, {"deployments": []}) or {"deployments": []}
    deployments_list: list[dict[str, Any]] = list(deployments_state.get("deployments") or [])
    deployments_dirty = False

    def _register_existing_deployment(sid: str, disk_dir: Path) -> None:
        nonlocal deployments_dirty, registered_deployments
        if not target_alias:
            return
        dst_str = str(disk_dir.resolve())
        already = any(
            d.get("skill_id") == sid and d.get("target_alias") == target_alias and d.get("target_path") == dst_str
            for d in deployments_list
        )
        if already:
            return
        cur_hash = hash_directory(disk_dir)
        deployments_list.append(
            {
                "skill_id": sid,
                "target_alias": target_alias,
                "target_path": dst_str,
                "variant": "upstream",
                "mode": "copy",
                "local_only": False,
                "git_excluded": False,
                "trial": False,
                "source_hash": cur_hash,
                "deployed_hash": cur_hash,
                "deployed_at": now_iso(),
                "ingested": True,
            }
        )
        deployments_dirty = True
        registered_deployments += 1

    for root in scan_dirs:
        if not root.exists():
            continue
        for child in sorted(root.iterdir(), key=lambda p: p.name.lower()):
            if not child.is_dir() or not (child / "SKILL.md").is_file():
                continue
            if is_protected_meta_skill(child.name):
                continue
            if is_workspace_agents and child.name in active_ids:
                continue
            try:
                res = import_local(ws, child, force=force)
                imported.append(res)
                if clean_source or is_workspace_agents:
                    move_to_trash(
                        ws.trash_dir,
                        child,
                        allowed_parent=root,
                        action="ingest-clean",
                        skill_id=res["id"],
                        metadata={"ingested_from": str(child)},
                    )
                elif target_alias:
                    _register_existing_deployment(res["id"], child)
            except DuplicateSkillError as exc:
                dup_id = exc.details.get("duplicate_of")
                skipped.append({"path": str(child), "reason": f"duplicate_of:{dup_id}"})
                if is_workspace_agents:
                    move_to_trash(
                        ws.trash_dir,
                        child,
                        allowed_parent=root,
                        action="ingest-dup-clean",
                        skill_id=str(dup_id or child.name),
                        metadata={"ingested_from": str(child)},
                    )
                elif target_alias and dup_id:
                    _register_existing_deployment(str(dup_id), child)
            except SkillBunkerError as exc:
                skipped.append({"path": str(child), "reason": exc.message})

    if deployments_dirty:
        atomic_write_json(ws.deployments_json, {"deployments": deployments_list})
        rebuild_index(ws)

    return {
        "imported_count": len(imported),
        "imported": imported,
        "skipped": skipped,
        "registered_deployments": registered_deployments,
    }


def create_new_skill(
    ws: WorkspacePaths,
    skill_id: str,
    *,
    description: str = "",
    category: str = "other/uncategorized",
    license_name: str = "MIT",
) -> dict[str, Any]:
    sid = slugify(skill_id)
    if ws.skill_dir(sid).exists():
        raise SkillBunkerError(f"Skill ID already exists: {sid}")
    with tempfile.TemporaryDirectory(prefix="skill_bunker_new_") as tmp:
        sdir = Path(tmp) / sid
        sdir.mkdir(parents=True, exist_ok=True)
        atomic_write_text(sdir / "SKILL.md", render_new_skill_md(sid, description, license_name))
        return _import_from_prepared_dir(
            ws,
            sdir,
            source={"type": "original", "license": license_name},
            skill_id=sid,
            category=category,
            force=True,
            create_as_original=True,
        )


def check_updates(ws: WorkspacePaths, *, skill_id: str | None = None) -> dict[str, Any]:
    """Fast remote commit check via `git ls-remote` (or GitHub REST API when Git is unavailable)."""
    metas = [_load_meta_or_raise(ws, skill_id)] if skill_id else load_all_metas(ws)
    checked: list[dict[str, Any]] = []
    updates_available: list[dict[str, Any]] = []
    git_bin = shutil.which("git")

    for meta in metas:
        src = meta.get("source") or {}
        if src.get("type") != "git" or not src.get("url"):
            continue
        url = src["url"]
        ref = src.get("ref") or "HEAD"
        local_commit = src.get("commit", "")
        remote_commit = ""
        err_msg: str | None = None

        if git_bin:
            proc = subprocess.run(
                [git_bin, "ls-remote", url, ref],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if proc.returncode != 0 or not proc.stdout.strip():
                proc = subprocess.run(
                    [git_bin, "ls-remote", url, "HEAD"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
            if proc.returncode == 0 and proc.stdout.strip():
                remote_commit = proc.stdout.strip().splitlines()[0].split()[0]
            else:
                err_msg = proc.stderr.strip() or "Unable to query remote via git ls-remote"
        else:
            owner, repo = _extract_github_owner_repo(url)
            if owner and repo:
                api_ref = None if ref == "HEAD" else ref
                _resolved_ref, remote_commit = _fetch_github_head_commit(owner, repo, ref=api_ref)
                if not remote_commit:
                    err_msg = "Unable to query GitHub API for latest commit (check network or GITHUB_TOKEN)."
            else:
                err_msg = "Git is not installed and source URL is not a GitHub repository."

        has_update = bool(remote_commit and local_commit and remote_commit != local_commit)
        baseline_unknown = bool(remote_commit and not local_commit)
        entry = {
            "id": meta["id"],
            "url": url,
            "ref": ref,
            "local_commit": local_commit,
            "remote_commit": remote_commit,
            "has_update": has_update,
            "baseline_unknown": baseline_unknown,
            "error": None if remote_commit else err_msg,
        }
        checked.append(entry)
        if has_update:
            updates_available.append(entry)

    return {
        "checked_count": len(checked),
        "updates_count": len(updates_available),
        "updates": updates_available,
        "results": checked,
    }


def update_upstream(ws: WorkspacePaths, skill_id: str) -> dict[str, Any]:
    """Re-fetch upstream snapshot for a skill without overwriting custom/ or base/."""
    meta = _load_meta_or_raise(ws, skill_id)
    src = meta.get("source") or {}
    stype = src.get("type")
    if stype not in ("git", "url", "local"):
        raise SkillBunkerError(f"Skill `{skill_id}` has source type `{stype}` which does not support upstream update.")

    old_hash = (meta.get("fingerprints") or {}).get("upstream_hash")
    upstream_dir = ws.skill_variant_dir(skill_id, "upstream")

    with tempfile.TemporaryDirectory(prefix="skill_bunker_upd_") as tmp:
        tmp_path = Path(tmp)
        new_commit = src.get("commit", "")
        if stype == "git":
            clone_dir = (tmp_path / "repo").resolve()
            ref, new_commit = _git_clone_shallow(src["url"], clone_dir, ref=src.get("ref") or None, ws=ws)
            subpath = src.get("subpath") or ""
            new_src = (clone_dir / subpath).resolve() if subpath else clone_dir
            if not (new_src / "SKILL.md").is_file():
                raise SkillBunkerError(f"SKILL.md no longer exists at subpath `{subpath}` in {src['url']}")
            copy_directory(new_src, upstream_dir)
            src["ref"] = ref
            src["commit"] = new_commit
        elif stype == "url":
            parsed = parse_url_source(src["url"])
            raw_url = parsed.get("raw_url", src["url"])
            req = urllib.request.Request(raw_url, headers={"User-Agent": "skill-bunker/0.1"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                content = resp.read().decode("utf-8", errors="replace")
            upstream_dir.mkdir(parents=True, exist_ok=True)
            atomic_write_text(upstream_dir / "SKILL.md", content)
        elif stype == "local":
            local_src = Path(src["url"])
            if not local_src.exists():
                raise SkillBunkerError(f"Original local path no longer exists: {local_src}")
            copy_directory(local_src, upstream_dir)

    fm = parse_skill_md(upstream_dir / "SKILL.md")
    insp = inspect_variant_dir(ws, upstream_dir)
    changed = insp["dir_hash"] != old_hash

    meta["pruned"] = False
    if not meta.get("has_custom"):
        meta["description"] = fm.description or meta.get("description", "")
    meta["source"]["updated_at"] = now_iso()
    meta["fingerprints"]["upstream_hash"] = insp["dir_hash"]
    meta["fingerprints"]["upstream_content_hash"] = insp["content_hash"]
    meta["metrics"]["upstream"] = insp["metrics"]
    meta["environment"]["upstream"] = insp["environment"]
    meta["security"]["upstream"] = insp["security"]

    if meta.get("has_custom"):
        base_hash = meta["fingerprints"].get("custom_base_hash")
        meta["upstream_updated"] = bool(base_hash and insp["dir_hash"] != base_hash)
    else:
        meta["upstream_updated"] = False

    _save_meta(ws, skill_id, meta)
    rebuild_index(ws)
    return {
        "id": skill_id,
        "changed": changed,
        "upstream_updated": meta["upstream_updated"],
        "old_hash": old_hash,
        "new_hash": insp["dir_hash"],
        "commit": meta["source"].get("commit", ""),
        "risk_level": insp["security"]["risk_level"],
    }


def prune_rejected(ws: WorkspacePaths, *, dry_run: bool = False) -> dict[str, Any]:
    """Conservatively move upstream/ source payloads of rejected skills into vault/.trash/ while preserving meta & reports."""
    pruned_ids: list[str] = []
    trashed_ids: list[str] = []
    freed_bytes = 0

    for meta in load_all_metas(ws):
        if meta.get("status") != "rejected" or meta.get("pruned"):
            continue
        sid = meta["id"]
        up_dir = ws.skill_variant_dir(sid, "upstream")
        if not up_dir.exists():
            continue
        size = compute_path_size(up_dir)
        freed_bytes += size
        pruned_ids.append(sid)
        if not dry_run:
            t = move_to_trash(
                ws.trash_dir,
                up_dir,
                allowed_parent=ws.skill_dir(sid),
                action="prune-rejected",
                skill_id=sid,
                metadata={"variant": "upstream"},
            )
            trashed_ids.append(t["trash_id"])
            meta["pruned"] = True
            _save_meta(ws, sid, meta)

    if not dry_run and pruned_ids:
        rebuild_index(ws)
    return {
        "dry_run": dry_run,
        "pruned_count": len(pruned_ids),
        "pruned_ids": pruned_ids,
        "trashed": trashed_ids,
        "freed_bytes": freed_bytes,
    }


def delete_skill(
    ws: WorkspacePaths,
    skill_id: str,
    *,
    confirm_name: str | None = None,
    force_unlock: bool = False,
    purge: bool = False,
) -> dict[str, Any]:
    """Ultra-defensive skill deletion: dry-run preview by default, exact ID confirmation, hard locks, and .trash/ soft-delete.

    NEVER removes externally deployed directories (global or project copies).
    """
    if is_protected_meta_skill(skill_id):
        raise SkillBunkerError(f"拒绝删除内置保护元 Skill：`{skill_id}`。")

    meta = _load_meta_or_raise(ws, skill_id)
    skill_dir = ws.skill_dir(skill_id)
    size_bytes = compute_path_size(skill_dir)

    active_state = read_json(ws.active_json, {"active": {}}) or {"active": {}}
    active_map: dict[str, Any] = dict(active_state.get("active") or {})
    is_active = skill_id in active_map

    deps_state = read_json(ws.deployments_json, {"deployments": []}) or {"deployments": []}
    deployments = [d for d in (deps_state.get("deployments") or []) if d.get("skill_id") == skill_id]
    deployed_targets = sorted({str(d.get("target_alias", "")) for d in deployments if d.get("target_alias")})

    profiles_cfg = (read_json(ws.profiles_config, default_profiles_config()) or default_profiles_config()).get("profiles") or {}
    ref_profiles = sorted(
        pname for pname, pcfg in profiles_cfg.items() if skill_id in (pcfg.get("include") or [])
    )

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
        blockers.append(f"`{skill_id}` 是⭐主力星标 Skill，请先取消星标（`meta {skill_id} --unpin`）或显式传 `--force-unlock`。")
    if has_custom:
        blockers.append(f"`{skill_id}` 包含本地 `custom/` 微调心血，请确认后再传 `--force-unlock`。")
    if deployed_targets:
        blockers.append(
            f"`{skill_id}` 仍处于外部已部署状态（{', '.join(deployed_targets)}）。请先逐一 `undeploy` 卸载"
            "——为防误删，delete 绝不会自动删除任何外部目录里的副本。"
        )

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

    # 1. Dry-run preview when confirm_name is omitted
    if confirm_name is None:
        return {
            "dry_run": True,
            "deleted": False,
            "skill_id": skill_id,
            "requires_exact_confirm": skill_id,
            "blockers": blockers,
            "impact": impact,
            "hint": (
                f"仅预览影响清单，未删除任何文件。确认将该 Skill 移入回收站 vault/.trash/（可随时 restore 还原），"
                f"请执行 `delete {skill_id} --confirm {skill_id}`"
                + (" --force-unlock" if blockers else "")
                + "。"
            ),
        }

    # 2. Exact skill ID verification
    if confirm_name != skill_id:
        raise SkillBunkerError(
            f"确认名称不匹配：为防手滑误删，必须精确输入 `{skill_id}`，实际收到 `{confirm_name}`。未删除任何文件。"
        )

    # 3. High-value asset hard locks
    if blockers and not force_unlock:
        raise SkillBunkerError(
            "触发高价值资产防误删硬锁，已中止删除：\n- " + "\n- ".join(blockers) + "\n未删除任何文件。"
        )

    # 4. Safely unmount local trial activation (only inside workspace .agents/skills/)
    if is_active:
        mount_path = ws.agents_skills_dir / skill_id
        if mount_path.exists() or mount_path.is_symlink():
            safe_remove_child(mount_path, ws.agents_skills_dir)
        active_map.pop(skill_id, None)
        active_state["active"] = active_map
        atomic_write_json(ws.active_json, active_state)

    # 5. Clean dangling curation cross-references (saved in trash manifest for restore)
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

    # 6. Soft-delete to vault/.trash/ by default; permanent purge only when explicitly requested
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
    elif action == "prune-rejected" and ws.skill_meta(sid).is_file():
        meta = _load_meta_or_raise(ws, sid)
        meta["pruned"] = False
        _save_meta(ws, sid, meta)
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


def audit_skill(ws: WorkspacePaths, skill_id: str, *, variant: str | None = None) -> dict[str, Any]:
    meta = _load_meta_or_raise(ws, skill_id)
    v = variant or meta.get("active_variant", "upstream")
    vdir = ws.skill_variant_dir(skill_id, v)
    if not vdir.exists():
        raise SkillBunkerError(f"Variant `{v}` does not exist for skill `{skill_id}`.")

    insp = inspect_variant_dir(ws, vdir)
    meta["metrics"][v] = insp["metrics"]
    meta["environment"][v] = insp["environment"]
    meta["security"][v] = insp["security"]
    if v == "upstream":
        meta["fingerprints"]["upstream_hash"] = insp["dir_hash"]
        meta["fingerprints"]["upstream_content_hash"] = insp["content_hash"]
    elif v == "custom":
        meta["fingerprints"]["custom_hash"] = insp["dir_hash"]

    reviewed = bool(meta["security"].get("reviewed", False))
    reviewed_hash = str(meta["security"].get("reviewed_hash") or "")
    approval_stale = bool(reviewed and reviewed_hash and reviewed_hash != insp["dir_hash"])
    meta["security"]["approval_stale"] = approval_stale

    gov = meta.get("governance") or {}
    approved_hash = str(gov.get("approved_hash") or "")
    if gov.get("approval_status") == "approved" and approved_hash and approved_hash != insp["dir_hash"]:
        gov["approval_stale"] = True
        meta["governance"] = gov

    _save_meta(ws, skill_id, meta)
    rebuild_index(ws)

    cli_check = check_local_cli_availability(insp["environment"].get("detected_cli_tools", []))
    return {
        "id": skill_id,
        "variant": v,
        "security": insp["security"],
        "reviewed": reviewed and not approval_stale,
        "approval_stale": approval_stale,
        "reviewed_hash": reviewed_hash,
        "reviewed_by": meta["security"].get("reviewed_by", ""),
        "reviewed_at": meta["security"].get("reviewed_at", ""),
        "environment": insp["environment"],
        "local_cli": cli_check,
        "metrics": insp["metrics"],
    }


def review_risk(
    ws: WorkspacePaths,
    skill_id: str,
    *,
    approved: bool = True,
    note: str = "",
    reviewer: str = "local",
) -> dict[str, Any]:
    meta = _load_meta_or_raise(ws, skill_id)
    v = meta.get("active_variant", "upstream")
    reviewed_hashes: dict[str, str] = {}
    if approved:
        for var in ("upstream", "custom"):
            vdir = ws.skill_variant_dir(skill_id, var)
            if vdir.exists():
                reviewed_hashes[var] = hash_directory(vdir)
    current_hash = reviewed_hashes.get(v, "")
    ts = now_iso()
    meta["security"]["reviewed"] = bool(approved)
    meta["security"]["reviewed_note"] = note
    meta["security"]["reviewed_hash"] = current_hash if approved else ""
    meta["security"]["reviewed_hashes"] = reviewed_hashes if approved else {}
    meta["security"]["reviewed_by"] = reviewer if approved else ""
    meta["security"]["reviewed_at"] = ts if approved else ""
    meta["security"]["approval_stale"] = False
    _save_meta(ws, skill_id, meta)
    rebuild_index(ws)
    return {
        "id": skill_id,
        "reviewed": meta["security"]["reviewed"],
        "reviewed_note": note,
        "reviewed_hash": meta["security"]["reviewed_hash"],
        "reviewed_hashes": meta["security"]["reviewed_hashes"],
        "reviewed_by": meta["security"]["reviewed_by"],
        "reviewed_at": meta["security"]["reviewed_at"],
    }


def update_meta(
    ws: WorkspacePaths,
    skill_id: str,
    *,
    summary: str | None = None,
    category: str | None = None,
    tags: list[str] | None = None,
    status: str | None = None,
    eval_level: str | None = None,
    pinned: bool | None = None,
    pairs_with: list[str] | None = None,
    conflicts_with: list[str] | None = None,
    rating: dict[str, float | None] | None = None,
    applicability: dict[str, Any] | None = None,
    caveats: list[str] | None = None,
    notes: str | None = None,
    active_variant: str | None = None,
) -> dict[str, Any]:
    meta = _load_meta_or_raise(ws, skill_id)

    if summary is not None:
        meta["summary"] = summary.strip()
    if category is not None:
        meta["category"] = category.strip()
    if tags is not None:
        meta["tags"] = sorted({t.strip().lower() for t in tags if t.strip()})
    if status is not None:
        if status not in VALID_STATUSES:
            raise SkillBunkerError(f"Invalid status `{status}`. Allowed: {', '.join(VALID_STATUSES)}")
        meta["status"] = status
    if eval_level is not None:
        lvl = eval_level.upper()
        if lvl not in VALID_EVAL_LEVELS:
            raise SkillBunkerError(f"Invalid eval_level `{eval_level}`. Allowed: {', '.join(VALID_EVAL_LEVELS)}")
        meta["eval_level"] = lvl
    if rating is not None:
        cur = meta.setdefault("rating", {})
        for k, val in rating.items():
            if k not in ("overall", "safety", "quality", "reliability", "cost"):
                raise SkillBunkerError(f"Unknown rating key: {k}")
            if val is not None and not (1.0 <= float(val) <= 5.0):
                raise SkillBunkerError(f"Rating `{k}` must be between 1 and 5, got {val}")
            cur[k] = round(float(val), 2) if val is not None else None
        # Auto-compute overall if sub-ratings provided and overall not explicitly set
        if "overall" not in rating and cur.get("overall") is None:
            sub_vals = [cur.get(k) for k in ("safety", "quality", "reliability", "cost") if cur.get(k) is not None]
            if sub_vals:
                cur["overall"] = round(sum(sub_vals) / len(sub_vals), 2)
    if applicability is not None:
        app = meta.setdefault("applicability", {})
        for k in ("use_when", "avoid_when", "tech_stack", "workflow_stage"):
            if k in applicability and applicability[k] is not None:
                vals = [str(v).strip() for v in applicability[k] if str(v).strip()]
                if k == "workflow_stage":
                    invalid = [v for v in vals if v not in VALID_STAGES]
                    if invalid:
                        raise SkillBunkerError(f"Invalid workflow_stage: {invalid}. Allowed: {', '.join(VALID_STAGES)}")
                app[k] = vals
        if "skill_type" in applicability and applicability["skill_type"] is not None:
            st = str(applicability["skill_type"]).strip()
            if st and st not in VALID_SKILL_TYPES:
                raise SkillBunkerError(f"Invalid skill_type `{st}`. Allowed: {', '.join(VALID_SKILL_TYPES)}")
            app["skill_type"] = st
    if caveats is not None:
        meta["caveats"] = [c.strip() for c in caveats if c.strip()]
    if pinned is not None:
        meta["pinned"] = bool(pinned)
    if pairs_with is not None:
        cur = meta.setdefault("curation", {})
        cur["pairs_with"] = sorted({p.strip() for p in pairs_with if p.strip() and p.strip() != skill_id})
    if conflicts_with is not None:
        cur = meta.setdefault("curation", {})
        cur["conflicts_with"] = sorted({c.strip() for c in conflicts_with if c.strip() and c.strip() != skill_id})
    if notes is not None:
        meta["notes"] = notes
    if active_variant is not None:
        if active_variant not in ("upstream", "custom"):
            raise SkillBunkerError("active_variant must be `upstream` or `custom`.")
        if active_variant == "custom" and not ws.skill_variant_dir(skill_id, "custom").exists():
            raise SkillBunkerError(f"Skill `{skill_id}` has no custom/ variant yet. Run `skill-bunker customize {skill_id}`.")
        meta["active_variant"] = active_variant

    _save_meta(ws, skill_id, meta)
    rebuild_index(ws)
    return meta


def list_skills(
    ws: WorkspacePaths,
    *,
    category: str | None = None,
    status: str | None = None,
    tag: str | None = None,
    risk: str | None = None,
    eval_level: str | None = None,
    query: str | None = None,
) -> list[dict[str, Any]]:
    metas = load_all_metas(ws)
    out: list[dict[str, Any]] = []
    q = (query or "").strip().lower()
    t_filter = (tag or "").strip().lower()

    for m in metas:
        if category and not category_matches(m.get("category", ""), category):
            continue
        if status and m.get("status") != status:
            continue
        if eval_level and m.get("eval_level", "L0").upper() != eval_level.upper():
            continue
        if t_filter and t_filter not in [x.lower() for x in m.get("tags", [])]:
            continue
        v = m.get("active_variant", "upstream")
        sec = (m.get("security") or {}).get(v) or (m.get("security") or {}).get("upstream") or {}
        if risk and sec.get("risk_level") != risk.lower():
            continue
        if q:
            app = m.get("applicability") or {}
            hay = " ".join(
                [
                    m.get("id", ""),
                    m.get("name", ""),
                    m.get("summary", ""),
                    m.get("description", ""),
                    m.get("category", ""),
                    " ".join(m.get("tags", [])),
                    " ".join(app.get("use_when", [])),
                    " ".join(app.get("tech_stack", [])),
                ]
            ).lower()
            if q not in hay:
                continue
        out.append(m)
    return out


def get_skill_detail(ws: WorkspacePaths, skill_id: str) -> dict[str, Any]:
    meta = _load_meta_or_raise(ws, skill_id)
    v = meta.get("active_variant", "upstream")
    env = (meta.get("environment") or {}).get(v) or (meta.get("environment") or {}).get("upstream") or {}
    cli_check = check_local_cli_availability(env.get("detected_cli_tools", []))
    active_state = read_json(ws.active_json, {"active": {}}) or {"active": {}}
    active_entry = (active_state.get("active") or {}).get(skill_id)
    deps_state = read_json(ws.deployments_json, {"deployments": []}) or {"deployments": []}
    deployments = [d for d in deps_state.get("deployments", []) if d.get("skill_id") == skill_id]

    reports_dir = ws.skill_reports_dir(skill_id)
    return {
        "meta": meta,
        "local_cli": cli_check,
        "active": active_entry,
        "deployments": deployments,
        "reports": {
            "analysis": str(reports_dir / "analysis.md"),
            "trials": str(reports_dir / "trials.md"),
            "eval_cases": str(reports_dir / "eval_cases.json"),
        },
    }


def export_catalog_brief(
    ws: WorkspacePaths,
    *,
    include_rejected: bool = False,
    category_prefix: str | None = None,
    statuses: list[str] | None = None,
    pinned_only: bool = False,
    compact: bool = False,
) -> dict[str, Any]:
    """Return a compact, LLM-context-friendly capability digest of the vault with optional group/status filters."""
    metas = load_all_metas(ws)
    brief_items: list[dict[str, Any]] = []
    rejected_notes: list[dict[str, Any]] = []
    category_counts: dict[str, int] = {}
    status_filter = {s.strip().lower() for s in (statuses or []) if s.strip()}

    for m in metas:
        status = m.get("status", "inbox")
        cat = m.get("category", "other/uncategorized")
        grp = cat.split("/", 1)[0] if "/" in cat else "other"
        if status != "rejected":
            category_counts[grp] = category_counts.get(grp, 0) + 1

        if category_prefix and not category_matches(cat, category_prefix):
            continue
        if pinned_only and not bool(m.get("pinned", False)):
            continue

        v = m.get("active_variant", "upstream")
        sec = (m.get("security") or {}).get(v) or (m.get("security") or {}).get("upstream") or {}
        env = (m.get("environment") or {}).get(v) or (m.get("environment") or {}).get("upstream") or {}
        metrics = (m.get("metrics") or {}).get(v) or (m.get("metrics") or {}).get("upstream") or {}
        curation = m.get("curation") or {}

        if status == "rejected":
            rejected_notes.append(
                {
                    "id": m["id"],
                    "category": cat,
                    "summary": m.get("summary") or m.get("description", "")[:100],
                    "rejection_reason": curation.get("rejection_reason", ""),
                    "superseded_by": curation.get("superseded_by"),
                }
            )
            if not include_rejected:
                continue

        if status_filter and status.lower() not in status_filter:
            continue

        if compact:
            item: dict[str, Any] = {
                "id": m["id"],
                "pinned": bool(m.get("pinned", False)),
                "category": cat,
                "status": status,
                "eval_level": m.get("eval_level", "L0"),
                "language": env.get("language", "en"),
                "overall_rating": (m.get("rating") or {}).get("overall"),
                "summary": m.get("summary") or m.get("description", "")[:90],
                "use_when": ((m.get("applicability") or {}).get("use_when") or [])[:3],
                "avoid_when": ((m.get("applicability") or {}).get("avoid_when") or [])[:2],
            }
        else:
            item = {
                "id": m["id"],
                "pinned": bool(m.get("pinned", False)),
                "category": cat,
                "status": status,
                "eval_level": m.get("eval_level", "L0"),
                "variant": v,
                "language": env.get("language", "en"),
                "overall_rating": (m.get("rating") or {}).get("overall"),
                "risk_level": sec.get("risk_level", "low"),
                "metadata_tokens": metrics.get("metadata_tokens", 0),
                "summary": m.get("summary") or m.get("description", "")[:140],
                "applicability": m.get("applicability") or {},
                "tags": m.get("tags", []),
                "caveats": m.get("caveats", []),
                "compared_in": curation.get("compared_in", []),
                "pairs_with": curation.get("pairs_with", []),
                "conflicts_with": curation.get("conflicts_with", []),
            }
        brief_items.append(item)

    payload = {
        "skill_count": len(brief_items),
        "total_vault_active": sum(category_counts.values()),
        "category_counts": category_counts,
        "filters": {
            "category": category_prefix,
            "statuses": sorted(status_filter) if status_filter else [],
            "pinned_only": pinned_only,
            "compact": compact,
        },
        "skills": brief_items,
        "rejected_pitfalls": rejected_notes,
    }
    payload["estimated_tokens"] = estimate_tokens(json.dumps(payload, ensure_ascii=False))
    return payload


def import_text(
    ws: WorkspacePaths,
    content: str,
    *,
    skill_id: str | None = None,
    name: str | None = None,
    description: str | None = None,
    category: str | None = None,
    source_url: str = "",
    note: str = "",
    force: bool = False,
) -> dict[str, Any]:
    """Import a skill directly from pasted text or prompt (auto-wraps YAML frontmatter if missing)."""
    text = content.strip()
    if not text:
        raise SkillBunkerError("Pasted content is empty.")

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    has_frontmatter = normalized.startswith("---\n") and "\n---" in normalized[4:]
    if not has_frontmatter:
        derived_name = slugify(name or skill_id or "pasted-skill")
        derived_desc = (description or "").strip() or f"Imported skill from pasted notes ({derived_name})."
        wrapped = (
            f"---\nname: {derived_name}\ndescription: >-\n  {derived_desc}\n---\n\n{normalized}\n"
        )
    else:
        wrapped = normalized + "\n"

    with tempfile.TemporaryDirectory(prefix="skill_bunker_text_") as tmp:
        sdir = Path(tmp) / (slugify(skill_id or name or "pasted-skill"))
        sdir.mkdir(parents=True, exist_ok=True)
        atomic_write_text(sdir / "SKILL.md", wrapped)
        res = _import_from_prepared_dir(
            ws,
            sdir,
            source={"type": "local", "url": source_url or "pasted-text"},
            skill_id=skill_id,
            category=category,
            force=force,
        )
        if note:
            update_meta(ws, res["id"], notes=note)
        return res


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
    }

    # Build a helpful restore checklist inside the backup archive
    deps_state = read_json(ws.deployments_json, {"deployments": []}) or {"deployments": []}
    metas = load_all_metas(ws)
    checklist_lines = [
        f"# skill-bunker 个人技能库备份恢复清单（{now_iso()}）",
        "",
        f"- 技能总数：{len(metas)}",
        "- 安全说明：本备份已自动剔除 `config/llm.local.json`（API 密钥）与 `config/targets.local.json`（旧电脑本地路径），可安全保存或迁移到新电脑。",
        "",
        "## 新电脑 2 步恢复",
        "1. 下载新版 `skill-bunker` 压缩包并解压；",
        "2. 将本备份压缩包内的 `vault/` 整个解压到新版目录中（覆盖空 `vault/`），运行 `python skill_bunker.py target init` 与 `python skill_bunker.py dashboard` 即可恢复！",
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
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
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

    return {
        "backup_path": str(out),
        "file_count": file_count,
        "size_bytes": out.stat().st_size,
        "excluded_secrets": sorted(excluded_exact),
    }


# --- Wishlist helpers ---


def wish_list(ws: WorkspacePaths) -> list[dict[str, Any]]:
    data = read_json(ws.wishlist_config, {"items": []}) or {"items": []}
    return list(data.get("items", []))


def wish_add(ws: WorkspacePaths, url: str, *, note: str = "", category: str = "") -> dict[str, Any]:
    items = wish_list(ws)
    cleaned = url.strip()
    for it in items:
        if it.get("url") == cleaned:
            it["note"] = note or it.get("note", "")
            if category:
                it["category"] = category
            atomic_write_json(ws.wishlist_config, {"items": items})
            return it
    entry = {
        "url": cleaned,
        "note": note.strip(),
        "category": category.strip(),
        "added_at": now_iso(),
    }
    items.append(entry)
    atomic_write_json(ws.wishlist_config, {"items": items})
    return entry


def wish_remove(ws: WorkspacePaths, url_or_index: str) -> dict[str, Any]:
    items = wish_list(ws)
    removed = None
    if url_or_index.isdigit():
        idx = int(url_or_index) - 1
        if 0 <= idx < len(items):
            removed = items.pop(idx)
    else:
        for i, it in enumerate(items):
            if it.get("url") == url_or_index:
                removed = items.pop(i)
                break
    if removed is None:
        raise SkillBunkerError(f"Wishlist item not found: {url_or_index}")
    atomic_write_json(ws.wishlist_config, {"items": items})
    return removed


def wish_import_all(ws: WorkspacePaths, *, force: bool = False) -> dict[str, Any]:
    items = wish_list(ws)
    imported: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    remaining: list[dict[str, Any]] = []

    for it in items:
        url = it["url"]
        cat = it.get("category") or None
        try:
            if url.startswith(("http://", "https://", "git@")):
                res = import_url(ws, url, category=cat, force=force)
            elif Path(url).expanduser().exists():
                res = import_local(ws, url, category=cat, force=force)
            else:
                res = import_npx(ws, url, category=cat, force=force)
            imported.append({"url": url, "result": res})
        except DuplicateSkillError as exc:
            failed.append({"url": url, "error": exc.message, "duplicate_of": exc.details.get("duplicate_of")})
        except Exception as exc:
            failed.append({"url": url, "error": str(exc)})
            remaining.append(it)

    atomic_write_json(ws.wishlist_config, {"items": remaining})
    return {
        "imported_count": len(imported),
        "failed_count": len(failed),
        "imported": imported,
        "failed": failed,
        "remaining_count": len(remaining),
    }
