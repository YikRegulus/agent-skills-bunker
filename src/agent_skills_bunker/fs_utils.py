"""Filesystem helpers: deterministic hashing, atomic JSON, cross-platform links, and .git/info/exclude."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
from typing import Any, Iterator
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile

from .models import SkillBunkerError, now_iso, slugify

_THREAD_LOCKS_GUARD = threading.Lock()
_THREAD_LOCKS: dict[str, threading.RLock] = {}
_LOCK_DEPTH = threading.local()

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
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=str(path.parent),
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as fh:
            tmp_path = Path(fh.name)
            fh.write(content)
            fh.flush()
        os.replace(tmp_path, path)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def atomic_write_json(path: Path, data: Any) -> None:
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    atomic_write_text(path, text)


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return default if data is None and default is not None else data
    except (OSError, json.JSONDecodeError):
        return default


def read_json_strict(path: Path, default: Any = None) -> Any:
    """Read JSON file strictly: return `default` ONLY when missing; raise SkillBunkerError on corruption or I/O error."""
    if not path.exists():
        return default
    try:
        raw = path.read_text(encoding="utf-8")
        return json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        raise SkillBunkerError(
            f"配置文件读取或 JSON 解析失败（已拒绝静默降级以防安全策略失效）：{path} ({exc})"
        ) from exc


def _get_thread_lock(key: str) -> threading.RLock:
    with _THREAD_LOCKS_GUARD:
        lock = _THREAD_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _THREAD_LOCKS[key] = lock
        return lock


@contextmanager
def workspace_lock(ws_root: Path, name: str = "vault") -> Iterator[None]:
    """Reentrant cross-thread and cross-process advisory lock inside `<ws_root>/.skill-bunker/.<name>.lock`."""
    state_dir = ws_root.resolve() / ".skill-bunker"
    state_dir.mkdir(parents=True, exist_ok=True)
    lock_file = state_dir / f".{name}.lock"
    key = str(lock_file)
    tlock = _get_thread_lock(key)
    depths: dict[str, int] = getattr(_LOCK_DEPTH, "map", None) or {}
    _LOCK_DEPTH.map = depths

    with tlock:
        depth = depths.get(key, 0)
        if depth > 0:
            depths[key] = depth + 1
            try:
                yield
            finally:
                depths[key] = depth
            return

        depths[key] = 1
        fh = open(lock_file, "a+b")
        try:
            if os.name == "nt":
                import msvcrt

                fh.seek(0, os.SEEK_END)
                if fh.tell() == 0:
                    fh.write(b"\n")
                    fh.flush()
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
                try:
                    yield
                finally:
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        finally:
            fh.close()
            depths[key] = 0


def safe_extract_zip(
    zf: zipfile.ZipFile,
    dest: Path,
    *,
    max_files: int = 2000,
    max_total_bytes: int = 100 * 1024 * 1024,
) -> Path:
    """Safely extract a ZIP archive blocking Zip Slip, symlink entries, and Zip Bombs."""
    dest.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest.resolve()
    infos = zf.infolist()
    if len(infos) > max_files:
        raise SkillBunkerError(f"ZIP archive contains too many entries ({len(infos)} > {max_files}).")

    total_written = 0
    for info in infos:
        member = info.filename
        if member.startswith(("/", "\\")) or ".." in Path(member).parts:
            raise SkillBunkerError(f"Blocked unsafe path inside ZIP archive: {member}")
        # Reject POSIX symlink entries (mode 0120000)
        unix_mode = (info.external_attr >> 16) & 0o170000
        if unix_mode == stat.S_IFLNK:
            raise SkillBunkerError(f"Blocked symlink entry inside ZIP archive: {member}")

        target = (dest_resolved / member).resolve()
        try:
            target.relative_to(dest_resolved)
        except ValueError as exc:
            raise SkillBunkerError(f"Blocked Zip Slip traversal entry: {member}") from exc

        if info.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue

        if info.file_size < 0 or (total_written + info.file_size) > max_total_bytes:
            raise SkillBunkerError(
                f"ZIP archive exceeds maximum allowed uncompressed size ({max_total_bytes} bytes)."
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        with zf.open(info, "r") as src, target.open("wb") as dst:
            while True:
                chunk = src.read(65536)
                if not chunk:
                    break
                total_written += len(chunk)
                if total_written > max_total_bytes:
                    raise SkillBunkerError(
                        f"ZIP archive exceeded maximum allowed uncompressed size ({max_total_bytes} bytes)."
                    )
                dst.write(chunk)
    return dest_resolved


def _validate_fetch_url(url: str, *, allow_http: bool, allowed_hosts: set[str]) -> str:
    parsed = urllib.parse.urlparse(url)
    scheme = (parsed.scheme or "").lower()
    allowed_schemes = ("https", "http") if allow_http else ("https",)
    if scheme not in allowed_schemes:
        raise SkillBunkerError(
            f"Blocked disallowed URL scheme `{scheme or 'none'}` in `{url}` (only {', '.join(allowed_schemes)} allowed)."
        )
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise SkillBunkerError(f"URL is missing a valid hostname: {url}")
    if host in allowed_hosts:
        return url

    try:
        addr_infos = socket.getaddrinfo(host, parsed.port or (443 if scheme == "https" else 80), type=socket.SOCK_STREAM)
    except OSError as exc:
        raise SkillBunkerError(f"Failed to resolve host `{host}`: {exc}") from exc

    for info in addr_infos:
        ip_str = info[4][0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            raise SkillBunkerError(
                f"Blocked SSRF attempt targeting non-public IP `{ip_str}` (host `{host}`)."
            )
    return url


def safe_fetch_url(
    url: str,
    *,
    allow_http: bool = False,
    allowed_hosts: set[str] | None = None,
    max_bytes: int = 20 * 1024 * 1024,
    timeout: int = 30,
    headers: dict[str, str] | None = None,
) -> bytes:
    """Fetch a remote URL safely with scheme allowlist, DNS/IP SSRF guard, redirect re-validation, and size cap."""
    norm_allowed = {h.strip().lower() for h in (allowed_hosts or set()) if h.strip()}
    _validate_fetch_url(url, allow_http=allow_http, allowed_hosts=norm_allowed)

    class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req: urllib.request.Request, fp: Any, code: int, msg: str, hdrs: Any, newurl: str) -> Any:
            _validate_fetch_url(newurl, allow_http=allow_http, allowed_hosts=norm_allowed)
            return super().redirect_request(req, fp, code, msg, hdrs, newurl)

    opener = urllib.request.build_opener(_SafeRedirectHandler())
    req_headers = {"User-Agent": "agent-skills-bunker/0.2"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)

    with opener.open(req, timeout=timeout) as resp:
        buf = bytearray()
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            buf.extend(chunk)
            if len(buf) > max_bytes:
                raise SkillBunkerError(
                    f"Downloaded payload from `{url}` exceeded maximum allowed size ({max_bytes} bytes)."
                )
        return bytes(buf)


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


def dir_stat_signature(root: Path) -> str:
    """Lightweight stat-only signature (relative path, size, mtime_ns) to avoid full-file SHA-256 reads."""
    h = hashlib.sha256()
    for fpath in iter_skill_files(root):
        if fpath.is_file():
            st = fpath.stat()
            h.update(f"{fpath.relative_to(root).as_posix()}\0{st.st_size}\0{st.st_mtime_ns}\n".encode("utf-8"))
    return f"stat:{h.hexdigest()[:24]}"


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


def compute_path_size(path: Path) -> int:
    """Compute total file size in bytes without following symlinks/junctions."""
    if not path.exists() or is_link_mount(path):
        return 0
    if path.is_file():
        return path.stat().st_size
    total = 0
    for dirpath, _dirnames, filenames in os.walk(path, followlinks=False):
        for fname in filenames:
            fp = Path(dirpath) / fname
            if fp.is_file():
                total += fp.stat().st_size
    return total


def assert_safe_child_dir(
    target: Path,
    allowed_parent: Path,
    *,
    allow_nested: bool = False,
) -> Path:
    """Path Containment Fence: refuse any destructive operation outside allowed_parent.

    Never deletes filesystem roots, user home, workspace roots, allowed_parent itself,
    or paths escaping via `..`. For symlinks/junctions, checks the link entry's parent
    rather than following the link.
    """
    parent_res = allowed_parent.expanduser().resolve()
    raw_target = target.expanduser()
    if not raw_target.name or raw_target.name in (".", ".."):
        raise SkillBunkerError(f"Refused unsafe target path: {target}")

    # Resolve parent lexically/physically without following a leaf symlink/junction
    leaf_parent_res = raw_target.parent.resolve()
    lexical_target = leaf_parent_res / raw_target.name
    home_res = Path.home().resolve()

    if lexical_target == lexical_target.parent or lexical_target == home_res or lexical_target == parent_res:
        raise SkillBunkerError(f"Refused destructive operation on protected path: {lexical_target}")

    if allow_nested:
        if leaf_parent_res != parent_res and parent_res not in leaf_parent_res.parents:
            raise SkillBunkerError(
                f"Refused path outside allowed parent `{parent_res}`: `{lexical_target}`"
            )
    else:
        if leaf_parent_res != parent_res:
            raise SkillBunkerError(
                f"Refused path not directly inside allowed parent `{parent_res}`: `{lexical_target}`"
            )

    # For non-link real directories/files, also verify resolved path stays inside parent_res
    if not is_link_mount(lexical_target) and lexical_target.exists():
        real_target = lexical_target.resolve()
        if real_target == parent_res or parent_res not in real_target.parents:
            raise SkillBunkerError(
                f"Refused resolved path escaping allowed parent `{parent_res}`: `{real_target}`"
            )
    return lexical_target


def safe_remove_child(
    target: Path,
    allowed_parent: Path,
    *,
    allow_nested: bool = False,
) -> None:
    """Validate path containment fence before removing a directory, file, or link mount."""
    checked = assert_safe_child_dir(target, allowed_parent, allow_nested=allow_nested)
    remove_mount(checked)


def move_to_trash(
    trash_root: Path,
    source_path: Path,
    *,
    allowed_parent: Path,
    action: str,
    skill_id: str,
    metadata: dict[str, Any] | None = None,
    allow_nested: bool = False,
) -> dict[str, Any]:
    """Conservatively move a file or folder into vault/.trash/ with a manifest for 1-step restore.

    Uses copy-verify-manifest-then-remove so an interruption never causes data loss.
    """
    checked = assert_safe_child_dir(source_path, allowed_parent, allow_nested=allow_nested)
    if not checked.exists() and not checked.is_symlink():
        raise SkillBunkerError(f"Path does not exist and cannot be moved to trash: {checked}")

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    token = uuid.uuid4().hex[:6]
    safe_action = slugify(action)
    safe_sid = slugify(skill_id)
    trash_id = f"{safe_action}-{safe_sid}-{stamp}-{token}"

    entry_dir = trash_root / trash_id
    payload_dir = entry_dir / "payload"
    entry_dir.mkdir(parents=True, exist_ok=True)

    was_link = is_link_mount(checked)
    size_bytes = 0
    is_file_payload = False
    link_target = ""

    if was_link:
        try:
            link_target = str(checked.resolve())
        except OSError:
            link_target = ""
    elif checked.is_dir():
        size_bytes = compute_path_size(checked)
        shutil.copytree(checked, payload_dir, symlinks=True)
        if not payload_dir.is_dir():
            raise SkillBunkerError(f"Trash backup verification failed for {checked}; original was NOT removed.")
    else:
        is_file_payload = True
        size_bytes = compute_path_size(checked)
        payload_dir.mkdir(parents=True, exist_ok=True)
        dst_file = payload_dir / checked.name
        shutil.copy2(checked, dst_file)
        if not dst_file.is_file():
            raise SkillBunkerError(f"Trash backup verification failed for {checked}; original was NOT removed.")

    manifest: dict[str, Any] = {
        "trash_id": trash_id,
        "action": action,
        "skill_id": skill_id,
        "original_path": str(checked),
        "is_file": is_file_payload,
        "file_name": checked.name if is_file_payload else "",
        "was_link_mount": was_link,
        "link_target": link_target,
        "size_bytes": size_bytes,
        "created_at": now_iso(),
        "metadata": metadata or {},
    }
    atomic_write_json(entry_dir / "manifest.json", manifest)

    # Remove original ONLY AFTER payload + manifest are durably written
    remove_mount(checked)
    return manifest


def list_trash_entries(trash_root: Path) -> list[dict[str, Any]]:
    """List recoverable soft-deleted entries inside vault/.trash/ newest first."""
    if not trash_root.exists():
        return []
    entries: list[dict[str, Any]] = []
    for child in sorted(trash_root.iterdir(), key=lambda p: p.name.lower(), reverse=True):
        if not child.is_dir():
            continue
        manifest = read_json(child / "manifest.json")
        if isinstance(manifest, dict) and manifest.get("trash_id"):
            entries.append({**manifest, "trash_dir": str(child)})
    entries.sort(key=lambda x: str(x.get("created_at", "")), reverse=True)
    return entries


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


def _find_git_info(path: Path) -> tuple[Path, Path] | None:
    """Locate (worktree_root, common_git_dir) for standard repos and Git worktrees."""
    cur = path.expanduser().resolve()
    if cur.is_file():
        cur = cur.parent
    for candidate in (cur, *cur.parents):
        dot_git = candidate / ".git"
        if dot_git.is_dir():
            return (candidate, dot_git)
        if dot_git.is_file():
            try:
                content = dot_git.read_text(encoding="utf-8").strip()
                if content.startswith("gitdir:"):
                    raw_dir = content.split(":", 1)[1].strip()
                    git_dir = (candidate / raw_dir).resolve()
                    if not git_dir.is_dir():
                        return None
                    common_file = git_dir / "commondir"
                    if common_file.is_file():
                        common_raw = common_file.read_text(encoding="utf-8").strip()
                        common_dir = (git_dir / common_raw).resolve()
                        return (candidate, common_dir if common_dir.is_dir() else git_dir)
                    return (candidate, git_dir)
            except OSError:
                return None
    return None


def find_git_dir(path: Path) -> Path | None:
    """Locate the .git metadata directory for a target path (supports standard repos and worktrees)."""
    info = _find_git_info(path)
    return info[1] if info else None


def _git_exclude_marker(skill_id: str) -> str:
    return f"# skill-bunker:local-only:{skill_id}"


def add_git_exclude(deployed_path: Path, skill_id: str) -> tuple[bool, str | None]:
    """Add deployed_path to the target repository's .git/info/exclude without touching .gitignore."""
    info = _find_git_info(deployed_path.parent)
    if info is None:
        return (False, "Target path is not inside a Git repository; skipped .git/info/exclude.")
    repo_root, git_dir = info
    try:
        rel_path = deployed_path.resolve().relative_to(repo_root.resolve()).as_posix().rstrip("/") + "/"
    except ValueError:
        return (False, "Could not resolve relative path against target Git repository root.")

    exclude_file = git_dir / "info" / "exclude"
    exclude_file.parent.mkdir(parents=True, exist_ok=True)
    existing = exclude_file.read_text(encoding="utf-8", errors="replace") if exclude_file.exists() else ""
    lines = existing.splitlines()
    marker = _git_exclude_marker(skill_id)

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
    """Remove the managed skill-bunker entry from .git/info/exclude if present."""
    info = _find_git_info(deployed_path.parent)
    if info is None:
        return False
    repo_root, git_dir = info
    exclude_file = git_dir / "info" / "exclude"
    if not exclude_file.exists():
        return False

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
        text = lic_file.read_text(encoding="utf-8", errors="replace")[:16000]
        lower = text.lower()
        if "gnu affero general public license" in lower or "agpl" in lower:
            return "AGPL-3.0" if "version 3" in lower else "AGPL"
        if "gnu lesser general public license" in lower:
            if "version 3" in lower:
                return "LGPL-3.0"
            if "version 2.1" in lower:
                return "LGPL-2.1"
            return "LGPL"
        if "server side public license" in lower:
            return "SSPL-1.0"
        if "business source license" in lower:
            return "BUSL-1.1"
        if "commons clause" in lower:
            return "Commons-Clause"
        if "elastic license" in lower:
            return "Elastic-2.0"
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
