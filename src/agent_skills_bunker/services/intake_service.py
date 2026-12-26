"""Intake service: multi-channel import (local/zip/git/url/npx/text/ingest/new), dedup, and wishlist."""

from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any
from urllib.parse import urlparse
import urllib.request
import zipfile

from ..analyzer import compute_variant_metrics
from ..auditor import detect_environment, scan_security
from ..frontmatter import parse_skill_md
from ..fs_utils import (
    atomic_write_json,
    atomic_write_text,
    copy_directory,
    detect_license,
    hash_directory,
    hash_normalized_content,
    move_to_trash,
    read_json,
    safe_extract_zip,
    safe_fetch_url,
    workspace_lock,
)
from ..models import (
    DuplicateSkillError,
    SCHEMA_VERSION,
    SkillBunkerError,
    now_iso,
    slugify,
)
from ..paths import WorkspacePaths, is_protected_meta_skill
from ..templates import (
    default_bunker_config,
    render_new_skill_md,
)
from .index_service import load_all_metas, rebuild_index
from .library_service import _save_meta, inspect_variant_dir, update_meta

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
    rebuild_index(ws, only_skill_id=chosen_id)
    from .governance_service import record_audit_event

    record_audit_event(
        ws,
        f"intake.{source_record.get('type', 'local')}",
        actor="local",
        target=chosen_id,
        details={"risk_level": insp["security"]["risk_level"], "license": license_name},
    )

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
    """Safely extract a zip archive preventing Zip-Slip, symlinks, and Zip Bombs, unwrapping single top-level folder."""
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        safe_extract_zip(zf, dest_resolved)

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
    env_api_base = os.environ.get("SKILL_BUNKER_GITHUB_API_BASE", "").strip()
    api_base = (env_api_base or "https://api.github.com").rstrip("/")
    allowed_hosts: set[str] = set()
    allow_http = False
    if env_api_base:
        parsed_api = urlparse(api_base)
        if parsed_api.hostname:
            allowed_hosts.add(parsed_api.hostname.lower())
        allow_http = parsed_api.scheme.lower() == "http"
    headers = _github_api_headers()
    target_ref = ref
    try:
        if not target_ref:
            raw_repo = safe_fetch_url(
                f"{api_base}/repos/{owner}/{repo}",
                allow_http=allow_http,
                allowed_hosts=allowed_hosts,
                max_bytes=2 * 1024 * 1024,
                timeout=8,
                headers=headers,
            )
            data = json.loads(raw_repo.decode("utf-8", errors="replace"))
            if isinstance(data, dict) and data.get("default_branch"):
                target_ref = str(data["default_branch"])
        if target_ref:
            raw_commit = safe_fetch_url(
                f"{api_base}/repos/{owner}/{repo}/commits/{target_ref}",
                allow_http=allow_http,
                allowed_hosts=allowed_hosts,
                max_bytes=2 * 1024 * 1024,
                timeout=8,
                headers=headers,
            )
            cdata = json.loads(raw_commit.decode("utf-8", errors="replace"))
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
            "Install Git or download the repo as a .zip and run `skill-bunker add <file.zip>`."
        )
    archive_base = _resolve_github_archive_base(ws)
    parsed_archive = urlparse(archive_base)
    allowed_hosts: set[str] = set()
    allow_http = False
    if os.environ.get("SKILL_BUNKER_GITHUB_ARCHIVE_BASE") or archive_base != "https://github.com":
        if parsed_archive.hostname:
            allowed_hosts.add(parsed_archive.hostname.lower())
        allow_http = parsed_archive.scheme.lower() == "http"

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
                payload = safe_fetch_url(
                    zip_url,
                    allow_http=allow_http,
                    allowed_hosts=allowed_hosts,
                    max_bytes=100 * 1024 * 1024,
                    timeout=30,
                    headers={"User-Agent": "skill-bunker/0.2"},
                )
                zip_file.write_bytes(payload)
                extracted = _safe_extract_zip(zip_file, Path(tmp) / "extracted")
                copy_directory(extracted, dest)
                matched_commit = api_commit if (api_commit and (cand_ref == api_ref or cand_ref == ref)) else ""
                return (cand_ref, matched_commit)
            except Exception as exc:
                last_err = exc
                continue
    raise SkillBunkerError(
        f"Failed to download GitHub ZIP archive for {repo_url}: {last_err}. "
        "如在受限网络环境下，可在 config/bunker.json 配置 github_archive_base 镜像或直接下载 .zip 后用 `add <file.zip>` 导入。"
    )


def _validate_git_clone_args(repo_url: str, ref: str | None = None) -> None:
    url = (repo_url or "").strip()
    if not url or url.startswith("-"):
        raise SkillBunkerError(f"Blocked unsafe Git repository URL (leading `-` or empty): {repo_url!r}")
    if ref is not None and (ref.startswith("-") or "\n" in ref or "\r" in ref):
        raise SkillBunkerError(f"Blocked unsafe Git ref/branch argument: {ref!r}")
    lower = url.lower()
    if lower.startswith("ext::"):
        raise SkillBunkerError(f"Blocked disallowed Git transport protocol in URL: {repo_url}")
    is_local_dir = False
    try:
        is_local_dir = Path(url).expanduser().is_dir()
    except OSError:
        is_local_dir = False
    if not is_local_dir and not (
        lower.startswith(("https://", "http://", "ssh://"))
        or re.match(r"^[A-Za-z0-9._-]+@[A-Za-z0-9._-]+:", url)
    ):
        raise SkillBunkerError(
            f"Unsupported or disallowed Git repository URL scheme: {repo_url} (expected https://, http://, ssh://, git@, or local dir)."
        )


def _git_clone_shallow(
    repo_url: str,
    dest: Path,
    ref: str | None = None,
    *,
    ws: WorkspacePaths | None = None,
) -> tuple[str, str]:
    _validate_git_clone_args(repo_url, ref=ref)
    git_bin = shutil.which("git")
    owner, repo = _extract_github_owner_repo(repo_url)

    if not git_bin:
        return _download_github_zip(repo_url, dest, ref=ref, ws=ws)

    cmd = [
        git_bin,
        "-c",
        "protocol.ext.allow=never",
        "-c",
        "credential.interactive=never",
        "clone",
        "--depth",
        "1",
    ]
    if ref:
        cmd.extend(["--branch", ref])
    cmd.extend(["--", repo_url, str(dest)])
    git_env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    try:
        proc = subprocess.run(
            cmd,
            env=git_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
    except subprocess.TimeoutExpired as exc:
        if owner and repo:
            try:
                return _download_github_zip(repo_url, dest, ref=ref, ws=ws)
            except SkillBunkerError:
                pass
        raise SkillBunkerError(f"git clone timed out for {repo_url}") from exc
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
    if subpath:
        norm_parts = Path(subpath.replace("\\", "/")).parts
        if Path(subpath).is_absolute() or subpath.startswith(("/", "\\")) or ".." in norm_parts:
            raise SkillBunkerError(f"Blocked path traversal in repository subpath: {subpath}")

    owner, repo = _extract_github_owner_repo(repo_url)
    with tempfile.TemporaryDirectory(prefix="skill_bunker_git_") as tmp:
        clone_dir = (Path(tmp) / "repo").resolve()
        actual_ref, commit = _git_clone_shallow(repo_url, clone_dir, ref=ref, ws=ws)

        targets: list[Path] = []
        if subpath:
            raw_cand = clone_dir / subpath
            if raw_cand.is_symlink():
                raise SkillBunkerError(f"Blocked symlink subpath in repository: {subpath}")
            candidate = raw_cand.resolve()
            try:
                candidate.relative_to(clone_dir.resolve())
            except ValueError as exc:
                raise SkillBunkerError(f"Blocked path traversal in repository subpath: {subpath}") from exc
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


def _split_owner_repo(repo_path: str) -> tuple[str, str]:
    parts = [p for p in repo_path.strip("/").split("/") if p]
    return ("/".join(parts[:-1]) if len(parts) > 1 else "", parts[-1] if parts else repo_path)


def _tree_source(kind: str, repo_url: str, owner: str, repo: str, ref: str, subpath: str | None) -> dict[str, Any]:
    return {
        "kind": kind,
        "owner": owner,
        "repo": repo,
        "repo_url": repo_url,
        "ref": ref,
        "subpath": (subpath or "").strip("/"),
    }


def _blob_source(
    kind: str,
    repo_url: str,
    owner: str,
    repo: str,
    ref: str,
    file_path: str,
    raw_url: str,
    original_url: str,
) -> dict[str, Any]:
    norm_fp = file_path.strip("/")
    return {
        "kind": kind,
        "owner": owner,
        "repo": repo,
        "repo_url": repo_url,
        "ref": ref,
        "file_path": norm_fp,
        "parent_subpath": norm_fp.rsplit("/", 1)[0] if "/" in norm_fp else "",
        "is_skill_md": norm_fp.lower() == "skill.md" or norm_fp.lower().endswith("/skill.md"),
        "raw_url": raw_url,
        "original_url": original_url,
    }


def parse_url_source(url: str) -> dict[str, Any]:
    """Classify a pasted URL into skills_sh, github_*, git_*, or raw_url."""
    cleaned = url.strip()

    if m := re.match(r"^https?://skills\.sh/([^/]+)/([^/]+)/([^/?#]+)(?:[/?#].*)?$", cleaned, re.IGNORECASE):
        owner, repo, skill = m.groups()
        return {
            "kind": "skills_sh",
            "owner": owner,
            "repo": repo,
            "skill": skill,
            "repo_url": f"https://github.com/{owner}/{repo}.git",
            "original_url": cleaned,
        }

    if m := re.match(r"^https?://github\.com/([^/]+)/([^/]+)/tree/([^/]+)(?:/(.*))?$", cleaned, re.IGNORECASE):
        owner, repo, ref, subpath = m.groups()
        return _tree_source("github_tree", f"https://github.com/{owner}/{repo}.git", owner, repo, ref, subpath)

    if m := re.match(r"^https?://github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.+)$", cleaned, re.IGNORECASE):
        owner, repo, ref, fp = m.groups()
        raw = f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{fp.strip('/')}"
        return _blob_source("github_blob", f"https://github.com/{owner}/{repo}.git", owner, repo, ref, fp, raw, cleaned)

    if m := re.match(r"^https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$", cleaned, re.IGNORECASE):
        owner, repo = m.groups()
        return {"kind": "github_repo", "owner": owner, "repo": repo, "repo_url": f"https://github.com/{owner}/{repo}.git"}

    if m := re.match(r"^https?://([^/]+)/(.+?)/-/tree/([^/]+)(?:/(.*))?$", cleaned, re.IGNORECASE):
        host, repo_path, ref, subpath = m.groups()
        owner, repo = _split_owner_repo(repo_path)
        return _tree_source("git_tree", f"https://{host}/{repo_path.strip('/')}.git", owner, repo, ref, subpath)

    if m := re.match(r"^https?://([^/]+)/(.+?)/-/blob/([^/]+)/(.+)$", cleaned, re.IGNORECASE):
        host, repo_path, ref, fp = m.groups()
        repo_path = repo_path.strip("/")
        owner, repo = _split_owner_repo(repo_path)
        raw = f"https://{host}/{repo_path}/-/raw/{ref}/{fp.strip('/')}"
        return _blob_source("git_blob", f"https://{host}/{repo_path}.git", owner, repo, ref, fp, raw, cleaned)

    if m := re.match(r"^https?://([^/]+)/([^/]+/[^/]+)/tree/([^/]+)(?:/(.*))?$", cleaned, re.IGNORECASE):
        host, repo_path, ref, subpath = m.groups()
        owner, repo = repo_path.split("/", 1)
        return _tree_source("git_tree", f"https://{host}/{repo_path}.git", owner, repo, ref, subpath)

    if m := re.match(r"^https?://([^/]+)/([^/]+/[^/]+)/blob/([^/]+)/(.+)$", cleaned, re.IGNORECASE):
        host, repo_path, ref, fp = m.groups()
        owner, repo = repo_path.split("/", 1)
        raw = f"https://{host}/{repo_path}/raw/{ref}/{fp.strip('/')}"
        return _blob_source("git_blob", f"https://{host}/{repo_path}.git", owner, repo, ref, fp, raw, cleaned)

    if m := re.match(r"^https?://([^/]+)/(.+?)\.git/?$", cleaned, re.IGNORECASE):
        host, repo_path = m.groups()
        owner, repo = _split_owner_repo(repo_path)
        return {"kind": "git_repo", "owner": owner, "repo": repo, "repo_url": f"https://{host}/{repo_path.strip('/')}.git"}

    if m := re.match(r"^https?://(gitlab\.com|gitee\.com)/([^/]+)/([^/?#]+?)(?:\.git)?/?$", cleaned, re.IGNORECASE):
        host, owner, repo = m.groups()
        return {"kind": "git_repo", "owner": owner, "repo": repo, "repo_url": f"https://{host}/{owner}/{repo}.git"}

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

    if kind == "skills_sh":
        return import_git(
            ws,
            parsed["repo_url"],
            skills=[parsed["skill"]],
            skill_id=skill_id,
            category=category,
            force=force,
        )
    if kind in ("github_tree", "git_tree"):
        return import_git(
            ws,
            parsed["repo_url"],
            subpath=parsed["subpath"] or None,
            ref=parsed["ref"],
            skill_id=skill_id,
            category=category,
            force=force,
        )
    if kind in ("github_repo", "git_repo"):
        return import_git(ws, parsed["repo_url"], skill_id=skill_id, category=category, force=force)

    fallback_warning: str | None = None
    if kind in ("github_blob", "git_blob") and parsed.get("is_skill_md"):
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
                f"Full directory fetch for Git SKILL.md failed ({exc.message}); "
                "fell back to single SKILL.md download (sibling scripts/references may be missing)."
            )

    raw_url = parsed["raw_url"]
    with tempfile.TemporaryDirectory(prefix="skill_bunker_url_") as tmp:
        skill_dir = Path(tmp) / "skill"
        skill_dir.mkdir(parents=True, exist_ok=True)
        try:
            raw_bytes = safe_fetch_url(
                raw_url,
                allow_http=False,
                max_bytes=10 * 1024 * 1024,
                timeout=30,
                headers={"User-Agent": "skill-bunker/0.2"},
            )
            prefix = raw_bytes[:512].lstrip().lower()
            if prefix.startswith((b"<!doctype html", b"<html")):
                raise SkillBunkerError(
                    f"目标链接返回的是 HTML 网页而非原始 SKILL.md 或 Git 仓库：{raw_url}。"
                    "请改用原始文件 raw URL、Git 仓库地址（含 .git / tree / blob）或下载 .zip 后使用 `add <file.zip>` 导入。"
                )
            content = raw_bytes.decode("utf-8", errors="replace")
        except SkillBunkerError:
            raise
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
            "未检测到 `npx`（需要安装 Node.js 才能导入 `npx` 包）。"
            "你可以先安装 Node.js，或直接把 GitHub 仓库链接粘贴给 `skill-bunker add <url>`（无需 Node.js 和 Git）。"
        )
    with tempfile.TemporaryDirectory(prefix="skill_bunker_npx_") as tmp:
        sandbox = Path(tmp)
        skills_root = sandbox / ".agents" / "skills"
        skills_root.mkdir(parents=True, exist_ok=True)
        before = set(p.name for p in skills_root.iterdir() if p.is_dir())

        try:
            proc = subprocess.run(
                [npx_bin, "--yes", "skills", "add", package_spec, "-y"],
                cwd=str(sandbox),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
        except subprocess.TimeoutExpired as exc:
            raise SkillBunkerError(
                f"npx skills add timed out after 120s for {package_spec}. "
                "如在受限网络环境下，请改用 `skill-bunker add <url>` 或下载 .zip 后使用 `add <file.zip>`。"
            ) from exc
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
                    "url": f"https://github.com/{owner}/{repo_part}.git" if owner and repo_part else "",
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
        targets_cfg = read_json(ws.targets_local, {"targets": {}})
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

    active_ids = set((read_json(ws.active_json, {"active": {}})["active"] or {}).keys())
    deployments_list: list[dict[str, Any]] = list(read_json(ws.deployments_json, {"deployments": []})["deployments"] or [])
    managed_agent_paths: set[str] = set()
    for d in deployments_list:
        tp = d.get("target_path")
        if tp:
            try:
                managed_agent_paths.add(str(Path(tp).expanduser().resolve()))
            except OSError:
                managed_agent_paths.add(str(tp))

    imported: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    registered_deployments: int = 0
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
            if str(child.resolve()) in managed_agent_paths:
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


def add_skill(
    ws: WorkspacePaths,
    source: str | None = None,
    *,
    text: str | None = None,
    scan: bool = False,
    skill_id: str | None = None,
    name: str | None = None,
    description: str | None = None,
    category: str | None = None,
    ref: str | None = None,
    subpath: str | None = None,
    skills: list[str] | None = None,
    import_all: bool = False,
    note: str = "",
    force: bool = False,
) -> dict[str, Any]:
    """Unified smart intake entrypoint: auto-detects text, URL/Git/skills.sh, local dir/.zip, or npx package."""
    if text is not None:
        return import_text(
            ws,
            text,
            skill_id=skill_id,
            name=name,
            description=description,
            category=category,
            source_url=source or "",
            note=note,
            force=force,
        )
    if not source or not source.strip():
        raise SkillBunkerError("Provide a source (URL, Git repo, skills.sh link, local folder/.zip, owner/repo@skill) or --text.")
    src = source.strip()
    if scan:
        return scan_git(ws, src, ref=ref)
    if src.startswith(("http://", "https://", "git@", "ssh://")):
        if skills or import_all or subpath or ref:
            parsed = parse_url_source(src)
            repo_url = parsed.get("repo_url", src)
            return import_git(
                ws,
                repo_url,
                subpath=subpath or parsed.get("subpath") or None,
                ref=ref or parsed.get("ref") or None,
                skills=skills or ([parsed["skill"]] if parsed.get("kind") == "skills_sh" else None),
                import_all=import_all,
                skill_id=skill_id,
                category=category,
                force=force,
            )
        return import_url(ws, src, skill_id=skill_id, category=category, force=force)
    if Path(src).expanduser().exists():
        return import_local(ws, src, skill_id=skill_id, category=category, import_all=import_all, force=force)
    if re.match(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+(?:@[A-Za-z0-9._-]+)?$", src):
        return import_npx(ws, src, skill_id=skill_id, category=category, force=force)
    raise SkillBunkerError(
        f"Unable to recognize skill source `{src}`. Pass a URL, Git repo, existing local path/.zip, owner/repo@skill, or --text."
    )
