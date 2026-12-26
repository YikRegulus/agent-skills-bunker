"""Workspace path discovery and global configuration pointer (~/.skill-bunker/config.json)."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Any

from .models import BUILTIN_META_SKILLS, WorkspaceNotFoundError

HOME_ENV = "SKILL_BUNKER_HOME"
GLOBAL_CONFIG_ENV = "SKILL_BUNKER_GLOBAL_CONFIG"
ROOT_MARKER = ".skill-bunker-root"


def global_config_path() -> Path:
    override = os.environ.get(GLOBAL_CONFIG_ENV)
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / ".skill-bunker" / "config.json").resolve()


def load_global_config() -> dict[str, Any]:
    path = global_config_path()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_global_config(data: dict[str, Any]) -> Path:
    path = global_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def set_default_workspace(workspace_dir: Path) -> Path:
    cfg = load_global_config()
    resolved = workspace_dir.expanduser().resolve()
    cfg["default_workspace"] = str(resolved)
    history = [str(Path(p).resolve()) for p in cfg.get("recent_workspaces", []) if p]
    resolved_str = str(resolved)
    history = [resolved_str] + [p for p in history if p != resolved_str]
    cfg["recent_workspaces"] = history[:10]
    save_global_config(cfg)
    return resolved


def is_protected_meta_skill(name: str) -> bool:
    return name in BUILTIN_META_SKILLS or name.startswith("bunker-")


@dataclass(frozen=True)
class WorkspacePaths:
    root: Path

    @property
    def marker(self) -> Path:
        return self.root / ROOT_MARKER

    @property
    def config_dir(self) -> Path:
        return self.root / "config"

    @property
    def bunker_config(self) -> Path:
        return self.config_dir / "bunker.json"

    @property
    def categories_config(self) -> Path:
        return self.config_dir / "categories.json"

    @property
    def profiles_config(self) -> Path:
        return self.config_dir / "profiles.json"

    @property
    def audit_rules_config(self) -> Path:
        return self.config_dir / "audit_rules.json"

    @property
    def wishlist_config(self) -> Path:
        return self.config_dir / "wishlist.json"

    @property
    def policy_config(self) -> Path:
        return self.config_dir / "policy.json"

    @property
    def registries_config(self) -> Path:
        return self.config_dir / "registries.json"

    @property
    def targets_example(self) -> Path:
        return self.config_dir / "targets.example.json"

    @property
    def targets_local(self) -> Path:
        return self.config_dir / "targets.local.json"

    @property
    def library_dir(self) -> Path:
        return self.root / "library"

    @property
    def comparisons_dir(self) -> Path:
        return self.root / "comparisons"

    @property
    def index_dir(self) -> Path:
        return self.root / "index"

    @property
    def catalog_json(self) -> Path:
        return self.index_dir / "catalog.json"

    @property
    def dashboard_html(self) -> Path:
        return self.index_dir / "dashboard.html"

    @property
    def catalog_md(self) -> Path:
        return self.root / "CATALOG.md"

    @property
    def agents_md(self) -> Path:
        return self.root / "AGENTS.md"

    @property
    def playground_dir(self) -> Path:
        return self.root / "playground"

    @property
    def dist_dir(self) -> Path:
        return self.root / "dist"

    @property
    def state_dir(self) -> Path:
        return self.root / ".skill-bunker"

    @property
    def trash_dir(self) -> Path:
        return self.root / ".trash"

    @property
    def active_json(self) -> Path:
        return self.state_dir / "active.json"

    @property
    def deployments_json(self) -> Path:
        return self.state_dir / "deployments.json"

    @property
    def audit_log_path(self) -> Path:
        return self.state_dir / "audit_log.jsonl"

    @property
    def lockfile_path(self) -> Path:
        return self.root / "bunker.lock.json"

    @property
    def agents_skills_dir(self) -> Path:
        # When vault/ lives inside an unzipped/engine folder that already has skill_bunker.py + .agents/skills,
        # mount trial skills in the parent .agents/skills so the opened Agent sees them without switching folders.
        parent = self.root.parent
        if (
            self.root.name == "vault"
            and (parent / "skill_bunker.py").is_file()
            and (parent / ".agents" / "skills").is_dir()
        ):
            return parent / ".agents" / "skills"
        return self.root / ".agents" / "skills"

    def skill_dir(self, skill_id: str) -> Path:
        return self.library_dir / skill_id

    def skill_meta(self, skill_id: str) -> Path:
        return self.skill_dir(skill_id) / "meta.json"

    def skill_variant_dir(self, skill_id: str, variant: str) -> Path:
        if variant not in ("upstream", "base", "custom"):
            raise ValueError(f"Unknown variant: {variant}")
        return self.skill_dir(skill_id) / variant

    def skill_reports_dir(self, skill_id: str) -> Path:
        return self.skill_dir(skill_id) / "reports"


def is_workspace_root(path: Path) -> bool:
    return (path / ROOT_MARKER).exists() or (
        (path / "config" / "bunker.json").exists() and (path / "library").exists()
    )


def discover_upward(start: Path) -> Path | None:
    cur = start.expanduser().resolve()
    if cur.is_file():
        cur = cur.parent
    for candidate in (cur, *cur.parents):
        if is_workspace_root(candidate):
            return candidate
        nested_vault = candidate / "vault"
        if is_workspace_root(nested_vault):
            return nested_vault
    return None


def resolve_workspace(explicit: str | Path | None = None, *, cwd: Path | None = None) -> WorkspacePaths:
    """Resolve active skill-bunker workspace using 4-level priority:

    1. Explicit --workspace argument
    2. SKILL_BUNKER_HOME environment variable
    3. Upward discovery from current working directory (.skill-bunker-root / config/bunker.json)
    4. Default workspace stored in ~/.skill-bunker/config.json
    """
    if explicit:
        root = Path(explicit).expanduser().resolve()
        if not is_workspace_root(root):
            raise WorkspaceNotFoundError(
                f"Specified workspace is not initialized: {root}. Run `skill-bunker init \"{root}\"` first."
            )
        return WorkspacePaths(root=root)

    env_home = os.environ.get(HOME_ENV)
    if env_home:
        root = Path(env_home).expanduser().resolve()
        if not is_workspace_root(root):
            raise WorkspaceNotFoundError(
                f"SKILL_BUNKER_HOME points to an uninitialized directory: {root}. Run `skill-bunker init \"{root}\"`."
            )
        return WorkspacePaths(root=root)

    upward = discover_upward(cwd or Path.cwd())
    if upward is not None:
        return WorkspacePaths(root=upward)

    global_cfg = load_global_config()
    default_ws = global_cfg.get("default_workspace")
    if default_ws:
        root = Path(default_ws).expanduser().resolve()
        if is_workspace_root(root):
            return WorkspacePaths(root=root)
        raise WorkspaceNotFoundError(
            f"默认工作区路径已不存在或未初始化（配置位于 {global_config_path()}）：{root}\n"
            "如果你之前移动或重命名了 skill-bunker 文件夹，请在新目录内运行 `python skill_bunker.py workspace use ./vault` 重新绑定，或运行 `skill-bunker init` 新建工作区。"
        )

    raise WorkspaceNotFoundError(
        "No skill-bunker workspace found. Run `skill-bunker init` to choose and initialize your skills folder."
    )
