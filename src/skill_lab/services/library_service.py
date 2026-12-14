"""Library service: intake (local/git/url/npx/ingest/new), dedup, audit, meta, check-updates, prune, wishlist, catalog-brief."""

from __future__ import annotations

from datetime import datetime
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

from ..analyzer import compute_variant_metrics
from ..auditor import check_local_cli_availability, detect_environment, scan_security
from ..frontmatter import parse_skill_md
from ..fs_utils import (
    atomic_write_json,
    atomic_write_text,
    copy_directory,
    detect_license,
    hash_directory,
    hash_normalized_content,
    read_json,
    remove_mount,
)
from ..models import (
    DuplicateSkillError,
    SCHEMA_VERSION,
    SkillLabError,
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
        raise SkillLabError(f"Corrupted meta.json for skill: {skill_id}")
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
            raise SkillLabError(f"Skill ID already exists: {sid}")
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
        raise SkillLabError(f"Directory does not contain SKILL.md: {src_dir}")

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
                raise SkillLabError(f"Unsafe path in zip archive: {member.filename}")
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
        raise SkillLabError(f"Source path does not exist: {path}")
    if path.is_file() and path.suffix.lower() == ".zip":
        with tempfile.TemporaryDirectory(prefix="skill_lab_zip_") as tmp:
            extracted_root = _safe_extract_zip(path, Path(tmp) / "unzipped")
            found = _find_skill_dirs_in_tree(extracted_root)
            if not found:
                raise SkillLabError(f"No SKILL.md found inside zip archive: {path}")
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
                raise SkillLabError(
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


def _download_github_zip(repo_url: str, dest: Path, ref: str | None = None) -> tuple[str, str]:
    """Zero-Git fallback: download GitHub repo archive ZIP via stdlib urllib + zipfile."""
    owner, repo = _extract_github_owner_repo(repo_url)
    if not owner or not repo:
        raise SkillLabError(
            f"Git is not installed and `{repo_url}` is not a standard GitHub URL for ZIP fallback. "
            "Install Git or download the repo as a .zip and run `skill-lab import-local <file.zip>`."
        )
    archive_base = os.environ.get("SKILL_LAB_GITHUB_ARCHIVE_BASE", "https://github.com").rstrip("/")
    candidate_refs = [ref] if ref else ["main", "master"]
    last_err: Exception | None = None

    with tempfile.TemporaryDirectory(prefix="skill_lab_ghzip_") as tmp:
        zip_file = Path(tmp) / "repo.zip"
        for cand_ref in candidate_refs:
            zip_url = f"{archive_base}/{owner}/{repo}/archive/refs/heads/{cand_ref}.zip"
            try:
                req = urllib.request.Request(zip_url, headers={"User-Agent": "skill-lab/0.1"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    zip_file.write_bytes(resp.read())
                extracted = _safe_extract_zip(zip_file, Path(tmp) / "extracted")
                copy_directory(extracted, dest)
                return (cand_ref, "")
            except Exception as exc:
                last_err = exc
                continue
    raise SkillLabError(f"Failed to download GitHub ZIP archive for {repo_url}: {last_err}")


def _git_clone_shallow(repo_url: str, dest: Path, ref: str | None = None) -> tuple[str, str]:
    has_git = shutil.which("git") is not None
    owner, repo = _extract_github_owner_repo(repo_url)

    if not has_git:
        return _download_github_zip(repo_url, dest, ref=ref)

    cmd = ["git", "clone", "--depth", "1"]
    if ref:
        cmd.extend(["--branch", ref])
    cmd.extend([repo_url, str(dest)])
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        if owner and repo:
            try:
                return _download_github_zip(repo_url, dest, ref=ref)
            except SkillLabError:
                pass
        raise SkillLabError(f"git clone failed for {repo_url}: {(proc.stderr or proc.stdout).strip()}")

    commit_proc = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=str(dest), capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    commit = commit_proc.stdout.strip() if commit_proc.returncode == 0 else ""

    branch_proc = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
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
    with tempfile.TemporaryDirectory(prefix="skill_lab_scan_") as tmp:
        clone_dir = (Path(tmp) / "repo").resolve()
        actual_ref, commit = _git_clone_shallow(repo_url, clone_dir, ref=ref)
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
    with tempfile.TemporaryDirectory(prefix="skill_lab_git_") as tmp:
        clone_dir = (Path(tmp) / "repo").resolve()
        actual_ref, commit = _git_clone_shallow(repo_url, clone_dir, ref=ref)

        targets: list[Path] = []
        if subpath:
            candidate = (clone_dir / subpath).resolve()
            if not candidate.exists():
                raise SkillLabError(f"Subpath not found in repo: {subpath}")
            if (candidate / "SKILL.md").is_file():
                targets = [candidate]
            else:
                targets = _find_skill_dirs_in_tree(candidate)
        else:
            all_found = _find_skill_dirs_in_tree(clone_dir)
            if not all_found:
                raise SkillLabError(f"No SKILL.md found in repository: {repo_url}")
            if skills:
                wanted = {s.strip().lower() for s in skills if s.strip()}
                for d in all_found:
                    fm = parse_skill_md(d / "SKILL.md")
                    if d.name.lower() in wanted or fm.name.lower() in wanted:
                        targets.append(d)
                if not targets:
                    raise SkillLabError(f"None of requested skills {sorted(wanted)} were found in {repo_url}")
            elif import_all or len(all_found) == 1:
                targets = all_found
            else:
                names = [parse_skill_md(d / "SKILL.md").name or d.name for d in all_found[:15]]
                raise SkillLabError(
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
        return {
            "kind": "github_blob",
            "owner": owner,
            "repo": repo,
            "ref": ref,
            "file_path": file_path,
            "raw_url": f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{file_path}",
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

    raw_url = parsed["raw_url"]
    with tempfile.TemporaryDirectory(prefix="skill_lab_url_") as tmp:
        skill_dir = Path(tmp) / "skill"
        skill_dir.mkdir(parents=True, exist_ok=True)
        try:
            req = urllib.request.Request(raw_url, headers={"User-Agent": "skill-lab/0.1"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                content = resp.read().decode("utf-8", errors="replace")
        except Exception as exc:
            raise SkillLabError(f"Failed to download URL {raw_url}: {exc}") from exc

        atomic_write_text(skill_dir / "SKILL.md", content)
        fallback_name = Path(urlparse(raw_url).path).parent.name or "imported-skill"
        if fallback_name in ("", "/"):
            fallback_name = "imported-skill"
        return _import_from_prepared_dir(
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


def import_npx(
    ws: WorkspacePaths,
    package_spec: str,
    *,
    skill_id: str | None = None,
    category: str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Run `npx skills add <pkg> -y` in an isolated sandbox and capture installed skill directories via diff."""
    with tempfile.TemporaryDirectory(prefix="skill_lab_npx_") as tmp:
        sandbox = Path(tmp)
        skills_root = sandbox / ".agents" / "skills"
        skills_root.mkdir(parents=True, exist_ok=True)
        before = set(p.name for p in skills_root.iterdir() if p.is_dir())

        proc = subprocess.run(
            ["npx", "--yes", "skills", "add", package_spec, "-y"],
            cwd=str(sandbox),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            raise SkillLabError(
                f"npx skills add failed for {package_spec}: {(proc.stderr or proc.stdout).strip()}"
            )

        after_dirs = [p for p in skills_root.iterdir() if p.is_dir() and p.name not in before]
        if not after_dirs:
            after_dirs = _find_skill_dirs_in_tree(sandbox)
        if not after_dirs:
            raise SkillLabError(f"No skills were captured after running `npx skills add {package_spec}`.")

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
            raise SkillLabError(f"Unknown target alias: {target_alias}")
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
                    remove_mount(child)
            except DuplicateSkillError as exc:
                skipped.append({"path": str(child), "reason": f"duplicate_of:{exc.details.get('duplicate_of')}"})
                if is_workspace_agents:
                    remove_mount(child)
            except SkillLabError as exc:
                skipped.append({"path": str(child), "reason": exc.message})

    return {"imported_count": len(imported), "imported": imported, "skipped": skipped}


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
        raise SkillLabError(f"Skill ID already exists: {sid}")
    with tempfile.TemporaryDirectory(prefix="skill_lab_new_") as tmp:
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
    """Fast remote commit check via `git ls-remote` without cloning repositories."""
    metas = [_load_meta_or_raise(ws, skill_id)] if skill_id else load_all_metas(ws)
    checked: list[dict[str, Any]] = []
    updates_available: list[dict[str, Any]] = []

    for meta in metas:
        src = meta.get("source") or {}
        if src.get("type") != "git" or not src.get("url"):
            continue
        url = src["url"]
        ref = src.get("ref") or "HEAD"
        local_commit = src.get("commit", "")
        proc = subprocess.run(
            ["git", "ls-remote", url, ref],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            # Fallback to HEAD
            proc = subprocess.run(
                ["git", "ls-remote", url, "HEAD"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        remote_commit = ""
        if proc.returncode == 0 and proc.stdout.strip():
            remote_commit = proc.stdout.strip().splitlines()[0].split()[0]

        has_update = bool(remote_commit and local_commit and remote_commit != local_commit)
        entry = {
            "id": meta["id"],
            "url": url,
            "ref": ref,
            "local_commit": local_commit,
            "remote_commit": remote_commit,
            "has_update": has_update,
            "error": None if remote_commit else (proc.stderr.strip() or "Unable to query remote"),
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
        raise SkillLabError(f"Skill `{skill_id}` has source type `{stype}` which does not support upstream update.")

    old_hash = (meta.get("fingerprints") or {}).get("upstream_hash")
    upstream_dir = ws.skill_variant_dir(skill_id, "upstream")

    with tempfile.TemporaryDirectory(prefix="skill_lab_upd_") as tmp:
        tmp_path = Path(tmp)
        new_commit = src.get("commit", "")
        if stype == "git":
            clone_dir = (tmp_path / "repo").resolve()
            ref, new_commit = _git_clone_shallow(src["url"], clone_dir, ref=src.get("ref") or None)
            subpath = src.get("subpath") or ""
            new_src = (clone_dir / subpath).resolve() if subpath else clone_dir
            if not (new_src / "SKILL.md").is_file():
                raise SkillLabError(f"SKILL.md no longer exists at subpath `{subpath}` in {src['url']}")
            copy_directory(new_src, upstream_dir)
            src["ref"] = ref
            src["commit"] = new_commit
        elif stype == "url":
            parsed = parse_url_source(src["url"])
            raw_url = parsed.get("raw_url", src["url"])
            req = urllib.request.Request(raw_url, headers={"User-Agent": "skill-lab/0.1"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                content = resp.read().decode("utf-8", errors="replace")
            upstream_dir.mkdir(parents=True, exist_ok=True)
            atomic_write_text(upstream_dir / "SKILL.md", content)
        elif stype == "local":
            local_src = Path(src["url"])
            if not local_src.exists():
                raise SkillLabError(f"Original local path no longer exists: {local_src}")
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
    """Remove upstream/ source payloads of rejected skills while preserving meta.json fingerprints and reports."""
    pruned_ids: list[str] = []
    freed_bytes = 0

    for meta in load_all_metas(ws):
        if meta.get("status") != "rejected" or meta.get("pruned"):
            continue
        sid = meta["id"]
        up_dir = ws.skill_variant_dir(sid, "upstream")
        if not up_dir.exists():
            continue
        size = sum(p.stat().st_size for p in up_dir.rglob("*") if p.is_file())
        freed_bytes += size
        pruned_ids.append(sid)
        if not dry_run:
            remove_mount(up_dir)
            meta["pruned"] = True
            _save_meta(ws, sid, meta)

    if not dry_run and pruned_ids:
        rebuild_index(ws)
    return {
        "dry_run": dry_run,
        "pruned_count": len(pruned_ids),
        "pruned_ids": pruned_ids,
        "freed_bytes": freed_bytes,
    }


def audit_skill(ws: WorkspacePaths, skill_id: str, *, variant: str | None = None) -> dict[str, Any]:
    meta = _load_meta_or_raise(ws, skill_id)
    v = variant or meta.get("active_variant", "upstream")
    vdir = ws.skill_variant_dir(skill_id, v)
    if not vdir.exists():
        raise SkillLabError(f"Variant `{v}` does not exist for skill `{skill_id}`.")

    insp = inspect_variant_dir(ws, vdir)
    meta["metrics"][v] = insp["metrics"]
    meta["environment"][v] = insp["environment"]
    meta["security"][v] = insp["security"]
    if v == "upstream":
        meta["fingerprints"]["upstream_hash"] = insp["dir_hash"]
        meta["fingerprints"]["upstream_content_hash"] = insp["content_hash"]
    elif v == "custom":
        meta["fingerprints"]["custom_hash"] = insp["dir_hash"]

    _save_meta(ws, skill_id, meta)
    rebuild_index(ws)

    cli_check = check_local_cli_availability(insp["environment"].get("detected_cli_tools", []))
    return {
        "id": skill_id,
        "variant": v,
        "security": insp["security"],
        "reviewed": bool(meta["security"].get("reviewed", False)),
        "environment": insp["environment"],
        "local_cli": cli_check,
        "metrics": insp["metrics"],
    }


def review_risk(ws: WorkspacePaths, skill_id: str, *, approved: bool = True, note: str = "") -> dict[str, Any]:
    meta = _load_meta_or_raise(ws, skill_id)
    meta["security"]["reviewed"] = bool(approved)
    meta["security"]["reviewed_note"] = note
    _save_meta(ws, skill_id, meta)
    rebuild_index(ws)
    return {
        "id": skill_id,
        "reviewed": meta["security"]["reviewed"],
        "reviewed_note": note,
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
            raise SkillLabError(f"Invalid status `{status}`. Allowed: {', '.join(VALID_STATUSES)}")
        meta["status"] = status
    if eval_level is not None:
        lvl = eval_level.upper()
        if lvl not in VALID_EVAL_LEVELS:
            raise SkillLabError(f"Invalid eval_level `{eval_level}`. Allowed: {', '.join(VALID_EVAL_LEVELS)}")
        meta["eval_level"] = lvl
    if rating is not None:
        cur = meta.setdefault("rating", {})
        for k, val in rating.items():
            if k not in ("overall", "safety", "quality", "reliability", "cost"):
                raise SkillLabError(f"Unknown rating key: {k}")
            if val is not None and not (1.0 <= float(val) <= 5.0):
                raise SkillLabError(f"Rating `{k}` must be between 1 and 5, got {val}")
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
                        raise SkillLabError(f"Invalid workflow_stage: {invalid}. Allowed: {', '.join(VALID_STAGES)}")
                app[k] = vals
        if "skill_type" in applicability and applicability["skill_type"] is not None:
            st = str(applicability["skill_type"]).strip()
            if st and st not in VALID_SKILL_TYPES:
                raise SkillLabError(f"Invalid skill_type `{st}`. Allowed: {', '.join(VALID_SKILL_TYPES)}")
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
            raise SkillLabError("active_variant must be `upstream` or `custom`.")
        if active_variant == "custom" and not ws.skill_variant_dir(skill_id, "custom").exists():
            raise SkillLabError(f"Skill `{skill_id}` has no custom/ variant yet. Run `skill-lab customize {skill_id}`.")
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


def export_catalog_brief(ws: WorkspacePaths, *, include_rejected: bool = False) -> dict[str, Any]:
    """Return a compact, LLM-context-friendly capability digest of the vault for semantic ranking."""
    metas = load_all_metas(ws)
    brief_items: list[dict[str, Any]] = []
    rejected_notes: list[dict[str, Any]] = []

    for m in metas:
        status = m.get("status", "inbox")
        v = m.get("active_variant", "upstream")
        sec = (m.get("security") or {}).get(v) or (m.get("security") or {}).get("upstream") or {}
        metrics = (m.get("metrics") or {}).get(v) or (m.get("metrics") or {}).get("upstream") or {}
        curation = m.get("curation") or {}

        if status == "rejected":
            rejected_notes.append(
                {
                    "id": m["id"],
                    "category": m.get("category"),
                    "summary": m.get("summary") or m.get("description", "")[:100],
                    "rejection_reason": curation.get("rejection_reason", ""),
                    "superseded_by": curation.get("superseded_by"),
                }
            )
            if not include_rejected:
                continue

        brief_items.append(
            {
                "id": m["id"],
                "pinned": bool(m.get("pinned", False)),
                "category": m.get("category", "other/uncategorized"),
                "status": status,
                "eval_level": m.get("eval_level", "L0"),
                "variant": v,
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
        )

    return {
        "skill_count": len(brief_items),
        "skills": brief_items,
        "rejected_pitfalls": rejected_notes,
    }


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
        raise SkillLabError("Pasted content is empty.")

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

    with tempfile.TemporaryDirectory(prefix="skill_lab_text_") as tmp:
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
        ".skill-lab/",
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
        f"# skill-lab 个人技能库备份恢复清单（{now_iso()}）",
        "",
        f"- 技能总数：{len(metas)}",
        "- 安全说明：本备份已自动剔除 `config/llm.local.json`（API 密钥）与 `config/targets.local.json`（旧电脑本地路径），可安全保存或迁移到新电脑。",
        "",
        "## 新电脑 2 步恢复",
        "1. 下载新版 `skill-lab` 压缩包并解压；",
        "2. 将本备份压缩包内的 `vault/` 整个解压到新版目录中（覆盖空 `vault/`），运行 `python skill_lab.py target init` 与 `python skill_lab.py dashboard` 即可恢复！",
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
                if d not in (".git", "__pycache__", ".venv", ".skill-lab", "dist")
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
        raise SkillLabError(f"Wishlist item not found: {url_or_index}")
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
