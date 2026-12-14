"""Filesystem helpers: deterministic hashing, atomic JSON, cross-platform links, and .git/info/exclude."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from typing import Any

IGNORE_DIR_NAMES = {".git", "__pycache__", ".venv", "node_modules", ".pytest_cache"}
IGNORE_FILE_NAMES = {".DS_Store", "Thumbs.db"}
TEXT_EXTENSIONS = {
    ".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf",
    ".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs",
    ".sh", ".bash", ".zsh", ".ps1", ".psm1", ".bat", ".cmd",
    ".html", ".css", ".scss", ".xml", ".csv", ".sql", ".env",
}


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(content, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def atomic_write_json(path: Path, data: Any) -> None:
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    atomic_write_text(path, text)


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def iter_skill_files(root: Path) -> list[Path]:
    """Return all relevant files inside a skill directory sorted by relative POSIX path."""
    if not root.exists():
        return []
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORE_DIR_NAMES)
        for fname in sorted(filenames):
            if fname in IGNORE_FILE_NAMES:
                continue
            files.append(Path(dirpath) / fname)
    files.sort(key=lambda p: p.relative_to(root).as_posix())
    return files


def is_probably_text_file(path: Path) -> bool:
    if path.suffix.lower() in TEXT_EXTENSIONS:
        return True
    try:
        chunk = path.read_bytes()[:2048]
    except OSError:
        return False
    return b"\x00" not in chunk


def hash_directory(root: Path) -> str:
    """Deterministic SHA-256 fingerprint of all files and relative paths in a directory."""
    h = hashlib.sha256()
    for fpath in iter_skill_files(root):
        rel = fpath.relative_to(root).as_posix().encode("utf-8")
        h.update(rel)
        h.update(b"\x00")
        h.update(fpath.read_bytes())
        h.update(b"\x00")
    return f"sha256:{h.hexdigest()}"


def hash_normalized_content(root: Path) -> str:
    """Normalized SHA-256 ignoring CRLF/trailing spaces in text files for duplicate detection."""
    h = hashlib.sha256()
    for fpath in iter_skill_files(root):
        rel = fpath.relative_to(root).as_posix().encode("utf-8")
        h.update(rel)
        h.update(b"\x00")
        if is_probably_text_file(fpath):
            text = fpath.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff")
            text = text.replace("\r\n", "\n").replace("\r", "\n")
            lines = [line.rstrip() for line in text.split("\n")]
            normalized = "\n".join(lines).strip()
            h.update(normalized.encode("utf-8"))
        else:
            h.update(fpath.read_bytes())
        h.update(b"\x00")
    return f"sha256:{h.hexdigest()}"


def is_link_mount(path: Path) -> bool:
    """Detect whether path is a symlink or a Windows NTFS Directory Junction."""
    if not path.exists() and not path.is_symlink():
        return False
    if path.is_symlink():
        return True
    isjunction = getattr(os.path, "isjunction", None)
    if callable(isjunction):
        try:
            if isjunction(path):
                return True
        except OSError:
            pass
    if sys.platform == "win32":
        try:
            st = os.lstat(path)
            attrs = getattr(st, "st_file_attributes", 0)
            if attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400):
                return True
        except OSError:
            pass
    return False


def remove_mount(path: Path) -> None:
    """Safely remove a copied folder OR a link/junction without ever deleting the link target's files."""
    if not path.exists() and not path.is_symlink():
        return
    if is_link_mount(path):
        if sys.platform == "win32":
            # For Windows junctions & directory symlinks, os.rmdir removes only the link entry.
            try:
                os.rmdir(path)
            except OSError:
                os.unlink(path)
        else:
            os.unlink(path)
        return
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink()


def copy_directory(src: Path, dst: Path) -> None:
    """Copy a skill directory cleanly to dst, replacing any prior mount safely."""
    remove_mount(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns(*IGNORE_DIR_NAMES, *IGNORE_FILE_NAMES),
    )


def create_link_mount(src: Path, dst: Path) -> tuple[str, str | None]:
    """Create a cross-platform directory link (Windows NTFS Junction / POSIX Symlink).

    Falls back cleanly to `copy` if linking fails (e.g. non-NTFS drive or permissions).
    Returns (actual_mode, optional_warning).
    """
    src_resolved = src.resolve()
    remove_mount(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)

    if sys.platform == "win32":
        proc = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(dst), str(src_resolved)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode == 0 and is_link_mount(dst):
            return ("link", None)
        # Clean up any partial artifact and fall back to copy
        remove_mount(dst)
        copy_directory(src_resolved, dst)
        reason = (proc.stderr or proc.stdout or "mklink /J failed").strip()
        return ("copy", f"Junction creation failed ({reason}); automatically fell back to copy mode.")

    try:
        os.symlink(src_resolved, dst, target_is_directory=True)
        return ("link", None)
    except OSError as exc:
        remove_mount(dst)
        copy_directory(src_resolved, dst)
        return ("copy", f"Symlink creation failed ({exc}); automatically fell back to copy mode.")


def normalize_deploy_mode(mode: str | None, default: str = "copy") -> str:
    val = (mode or default).strip().lower()
    if val in ("link", "junction", "symlink"):
        return "link"
    if val == "copy":
        return "copy"
    raise ValueError(f"Unsupported deploy/activate mode: {mode}. Use 'copy' or 'link'.")


def find_git_dir(path: Path) -> Path | None:
    """Locate the .git metadata directory for a target path (supports standard repos and worktrees)."""
    cur = path.expanduser().resolve()
    if cur.is_file():
        cur = cur.parent
    for candidate in (cur, *cur.parents):
        dot_git = candidate / ".git"
        if dot_git.is_dir():
            return dot_git
        if dot_git.is_file():
            try:
                content = dot_git.read_text(encoding="utf-8").strip()
                if content.startswith("gitdir:"):
                    raw_dir = content.split(":", 1)[1].strip()
                    resolved = (candidate / raw_dir).resolve()
                    if resolved.is_dir():
                        return resolved
            except OSError:
                return None
    return None


def _git_exclude_marker(skill_id: str) -> str:
    return f"# skill-lab:local-only:{skill_id}"


def add_git_exclude(deployed_path: Path, skill_id: str) -> tuple[bool, str | None]:
    """Add deployed_path to the target repository's .git/info/exclude without touching .gitignore."""
    git_dir = find_git_dir(deployed_path.parent)
    if git_dir is None:
        return (False, "Target path is not inside a Git repository; skipped .git/info/exclude.")

    repo_root = git_dir.parent if git_dir.name == ".git" else deployed_path.parent
    try:
        rel_path = deployed_path.resolve().relative_to(repo_root.resolve()).as_posix().rstrip("/") + "/"
    except ValueError:
        return (False, "Could not resolve relative path against target Git repository root.")

    exclude_file = git_dir / "info" / "exclude"
    exclude_file.parent.mkdir(parents=True, exist_ok=True)
    existing = exclude_file.read_text(encoding="utf-8", errors="replace") if exclude_file.exists() else ""
    lines = existing.splitlines()
    marker = _git_exclude_marker(skill_id)

    # Check if already managed for the same path
    for idx, line in enumerate(lines):
        if line.strip() == marker and idx + 1 < len(lines) and lines[idx + 1].strip() == rel_path:
            return (True, str(exclude_file))

    if lines and lines[-1].strip() != "":
        lines.append("")
    lines.append(marker)
    lines.append(rel_path)
    atomic_write_text(exclude_file, "\n".join(lines) + "\n")
    return (True, str(exclude_file))


def remove_git_exclude(deployed_path: Path, skill_id: str) -> bool:
    """Remove the managed skill-lab entry from .git/info/exclude if present."""
    git_dir = find_git_dir(deployed_path.parent)
    if git_dir is None:
        return False
    exclude_file = git_dir / "info" / "exclude"
    if not exclude_file.exists():
        return False

    repo_root = git_dir.parent if git_dir.name == ".git" else deployed_path.parent
    try:
        rel_path = deployed_path.resolve().relative_to(repo_root.resolve()).as_posix().rstrip("/") + "/"
    except ValueError:
        rel_path = None

    lines = exclude_file.read_text(encoding="utf-8", errors="replace").splitlines()
    marker = _git_exclude_marker(skill_id)
    new_lines: list[str] = []
    removed = False
    i = 0
    while i < len(lines):
        if lines[i].strip() == marker:
            next_line = lines[i + 1].strip() if i + 1 < len(lines) else None
            if rel_path is None or next_line == rel_path:
                removed = True
                i += 2
                continue
        new_lines.append(lines[i])
        i += 1

    if removed:
        while new_lines and new_lines[-1].strip() == "":
            new_lines.pop()
        atomic_write_text(exclude_file, ("\n".join(new_lines) + "\n") if new_lines else "")
    return removed


def detect_license(skill_dir: Path, *, fallback_frontmatter_license: str = "", extra_roots: list[Path] | None = None) -> str:
    """Detect SPDX-like license identifier from frontmatter or LICENSE files."""
    if fallback_frontmatter_license:
        return fallback_frontmatter_license.strip()

    candidates: list[Path] = []
    search_dirs = [skill_dir] + (extra_roots or [])
    for d in search_dirs:
        if not d or not d.exists():
            continue
        for fname in ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING", "COPYING.md"):
            p = d / fname
            if p.is_file():
                candidates.append(p)

    for lic_file in candidates:
        text = lic_file.read_text(encoding="utf-8", errors="replace")[:4000]
        lower = text.lower()
        if "mit license" in lower or "permission is hereby granted, free of charge" in lower:
            return "MIT"
        if "apache license" in lower and "version 2.0" in lower:
            return "Apache-2.0"
        if "gnu general public license" in lower:
            return "GPL-3.0" if "version 3" in lower else "GPL"
        if "mozilla public license" in lower:
            return "MPL-2.0"
        if "bsd 3-clause" in lower or "neither the name of" in lower:
            return "BSD-3-Clause"
        if "bsd 2-clause" in lower:
            return "BSD-2-Clause"
        if "isc license" in lower:
            return "ISC"
        if "creative commons" in lower or "cc0 1.0" in lower:
            return "CC0-1.0" if "cc0" in lower else "CC-BY"
        if "unlicense" in lower:
            return "Unlicense"
        return "Custom"

    return "Unknown"
