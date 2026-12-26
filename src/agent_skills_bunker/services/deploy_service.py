"""Multi-target deployment (copy/link, multi-IDE path groups, --local-only stealth, --trial), sync, undeploy, and pull-back."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..analyzer import compute_variant_metrics
from ..frontmatter import parse_skill_md
from ..fs_utils import (
    add_git_exclude,
    assert_safe_child_dir,
    atomic_write_json,
    copy_directory,
    create_link_mount,
    find_git_dir,
    hash_directory,
    is_link_mount,
    move_to_trash,
    normalize_deploy_mode,
    read_json,
    read_json_strict,
    remove_git_exclude,
    safe_remove_child,
    workspace_lock,
)
from ..models import SkillBunkerError, now_iso, slugify
from ..paths import WorkspacePaths, is_protected_meta_skill
from .activate_service import enforce_security_gate
from .customize_service import _diff_two_dirs, customize_skill
from .index_service import rebuild_index
from .init_service import detect_local_agent_targets
from .library_service import _load_meta_or_raise, _save_meta, inspect_variant_dir
from .profile_service import resolve_profile


def _safe_read_text(path: Path, limit: int) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")[:limit]
    except OSError:
        return ""


def _load_targets(ws: WorkspacePaths, *, auto_init: bool = False) -> dict[str, Any]:
    if auto_init and not ws.targets_local.exists():
        return {}
    return dict(read_json(ws.targets_local, {"targets": {}})["targets"] or {})


def _save_targets(ws: WorkspacePaths, targets: dict[str, Any]) -> None:
    atomic_write_json(ws.targets_local, {"targets": targets})


def _load_deployments(ws: WorkspacePaths) -> list[dict[str, Any]]:
    return list(read_json(ws.deployments_json, {"deployments": []})["deployments"] or [])


def _save_deployments(ws: WorkspacePaths, deployments: list[dict[str, Any]]) -> None:
    atomic_write_json(ws.deployments_json, {"deployments": deployments})


def target_init(ws: WorkspacePaths) -> dict[str, Any]:
    targets = _load_targets(ws)
    detected = detect_local_agent_targets()
    added: list[str] = []
    all_global_paths: list[str] = []
    for item in detected:
        alias = item["alias"]
        if item["exists"] or item.get("has_real_config") or alias == "global-agents":
            if item["raw_path"] not in all_global_paths:
                all_global_paths.append(item["raw_path"])
            if alias not in targets:
                targets[alias] = {
                    "scope": "global",
                    "mode": "copy",
                    "paths": [item["raw_path"]],
                    "description": item["description"],
                }
                added.append(alias)
    if all_global_paths:
        if "global-all" not in targets:
            added.append("global-all")
        targets["global-all"] = {
            "scope": "global",
            "mode": "copy",
            "paths": all_global_paths,
            "description": "All detected local AI Agent global directories at once",
        }
    _save_targets(ws, targets)
    return {"added": added, "total_targets": len(targets), "targets": targets}


PROJECT_IDE_DIRS: tuple[tuple[str, str, str], ...] = (
    ("agents", ".agents", ".agents/skills"),
    ("antigravity", ".gemini", ".gemini/skills"),
    ("claude", ".claude", ".claude/skills"),
    ("cursor", ".cursor", ".cursor/skills"),
    ("codex", ".codex", ".codex/skills"),
    ("windsurf", ".windsurf", ".windsurf/skills"),
)


SCAN_PROJECT_BOUNDARY_NOTICE = (
    "SHALLOW_SCAN_ONLY: This output is the ONLY permitted inspection of the target project "
    "from the skill-bunker control desk. Do NOT read target project source files, do NOT audit "
    "code or vulnerabilities, and do NOT output architecture diagnoses or evolution/refactoring "
    "roadmaps. Use ONLY this shallow profile + the user's intent to decompose capability slots, "
    "recommend skills/profiles, warn about pitfalls, and provide deployment commands."
)

_SKIP_TOP_LEVEL_DIRS = frozenset({"node_modules", "__pycache__", "venv", "dist", "build", "vault"})

_JS_DEP_STACK_MAP: dict[str, str] = {
    "react": "react",
    "next": "nextjs",
    "vue": "vue",
    "nuxt": "nuxt",
    "svelte": "svelte",
    "typescript": "typescript",
    "tailwindcss": "tailwindcss",
    "vite": "vite",
    "playwright": "playwright",
    "@playwright/test": "playwright",
    "vitest": "vitest",
    "jest": "jest",
    "express": "express",
    "@nestjs/core": "nestjs",
    "prisma": "prisma",
    "electron": "electron",
    "astro": "astro",
}


def _inspect_package_json_stack(pkg_path: Path, stack: set[str]) -> bool:
    """Inspect dependency names in a package.json manifest (no source files read). Returns True if `bin` exists."""
    if not pkg_path.is_file():
        return False
    pkg_data = read_json(pkg_path, {}) or {}
    if not isinstance(pkg_data, dict):
        return False
    stack.add("node")
    all_deps: dict[str, Any] = {}
    for key in ("dependencies", "devDependencies", "peerDependencies"):
        block = pkg_data.get(key)
        if isinstance(block, dict):
            all_deps.update(block)
    dep_names = {k.lower() for k in all_deps.keys()}
    for dep, label in _JS_DEP_STACK_MAP.items():
        if dep in dep_names:
            stack.add(label)
    return bool(pkg_data.get("bin"))


def scan_project(project_dir: str | Path) -> dict[str, Any]:
    """Read-only shallow inspection of any local project folder: tech stack, signals, Git status, AI IDE dirs, and existing skills."""
    root = Path(project_dir).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise SkillBunkerError(f"Project directory does not exist: {root}")

    is_git = find_git_dir(root) is not None
    stack: set[str] = set()

    # 1. package.json inspection (root + shallow embedded frontend manifests, zero source code read)
    has_pkg_bin = _inspect_package_json_stack(root / "package.json", stack)
    has_embedded_frontend = False
    for sub in ("web", "frontend", "client", "ui"):
        sub_pkg = root / sub / "package.json"
        if sub_pkg.is_file():
            has_embedded_frontend = True
            _inspect_package_json_stack(sub_pkg, stack)

    # 2. Python project manifests
    py_text_parts: list[str] = []
    for fname in ("pyproject.toml", "requirements.txt", "requirements-dev.txt", "Pipfile"):
        fp = root / fname
        if fp.is_file():
            stack.add("python")
            py_text_parts.append(_safe_read_text(fp, 12000).lower())
    py_hay = "\n".join(py_text_parts)
    if py_hay:
        for kw in (
            "fastapi", "django", "flask", "pytest", "pydantic", "sqlalchemy",
            "pandas", "numpy", "torch", "langchain", "streamlit", "playwright",
        ):
            if kw in py_hay:
                stack.add(kw)

    # 3. Other common language / infra markers
    marker_checks = (
        ("tsconfig.json", "typescript"),
        ("Cargo.toml", "rust"),
        ("go.mod", "go"),
        ("pom.xml", "java"),
        ("build.gradle", "java"),
        ("build.gradle.kts", "kotlin"),
        ("Gemfile", "ruby"),
        ("Dockerfile", "docker"),
        ("docker-compose.yml", "docker"),
        ("docker-compose.yaml", "docker"),
        ("compose.yml", "docker"),
        ("Chart.yaml", "kubernetes"),
    )
    for fname, label in marker_checks:
        if (root / fname).exists():
            stack.add(label)
    if (root / ".github" / "workflows").is_dir():
        stack.add("github-actions")
    try:
        if any(root.glob("*.tf")):
            stack.add("terraform")
    except OSError:
        pass

    # 3b. Depth-1 immediate child directory names (no recursion, no source reads)
    top_level_dirs: list[str] = []
    try:
        for child in sorted(root.iterdir(), key=lambda p: p.name.lower()):
            if not child.is_dir():
                continue
            name = child.name
            if name.startswith(".") or name in _SKIP_TOP_LEVEL_DIRS:
                continue
            top_level_dirs.append(name)
            if len(top_level_dirs) >= 20:
                break
    except OSError:
        top_level_dirs = []

    # 4. Detect existing AI client directories & already-installed skills in the project
    detected_ide_dirs: list[dict[str, Any]] = []
    recommended_skill_paths: list[str] = []
    existing_skills: list[dict[str, Any]] = []
    seen_skill_keys: set[tuple[str, str]] = set()

    for key, parent_rel, skills_rel in PROJECT_IDE_DIRS:
        parent_dir = root / parent_rel
        skills_dir = root / skills_rel
        parent_exists = parent_dir.is_dir()
        skills_exists = skills_dir.is_dir()
        if key == "agents" or parent_exists or skills_exists:
            recommended_skill_paths.append(str(skills_dir))
        detected_ide_dirs.append(
            {
                "ide": key,
                "parent_dir": str(parent_dir),
                "skills_dir": str(skills_dir),
                "parent_exists": parent_exists,
                "skills_exists": skills_exists,
            }
        )
        if skills_exists:
            try:
                children = sorted(skills_dir.iterdir(), key=lambda p: p.name.lower())
            except OSError:
                children = []
            for child in children:
                if not child.is_dir() or not (child / "SKILL.md").is_file():
                    continue
                if is_protected_meta_skill(child.name):
                    continue
                resolved_str = str(child.resolve())
                if (child.name, resolved_str) in seen_skill_keys:
                    continue
                seen_skill_keys.add((child.name, resolved_str))
                fm = parse_skill_md(child / "SKILL.md")
                metrics = compute_variant_metrics(child)
                existing_skills.append(
                    {
                        "name": child.name,
                        "ide": key,
                        "path": resolved_str,
                        "metadata_tokens": int(metrics.get("metadata_tokens", 0) or 0),
                        "description": (fm.description or "")[:140],
                    }
                )

    # 5. Read short README excerpt for domain context
    readme_excerpt = ""
    for rname in ("README.zh-CN.md", "README.md", "readme.md"):
        rp = root / rname
        if rp.is_file():
            readme_excerpt = _safe_read_text(rp, 800).strip()
            if readme_excerpt:
                break

    # 6. Zero-source-read shallow project signals derived strictly from manifests, top-level dirs & stack
    project_signals: set[str] = set()
    if has_embedded_frontend or any(t in stack for t in ("react", "vue", "nextjs", "nuxt", "svelte", "astro", "vite", "tailwindcss")):
        project_signals.add("web-frontend")
    if any(t in stack for t in ("fastapi", "django", "flask", "express", "nestjs", "go", "rust", "java")):
        project_signals.add("backend-api")
    if "[project.scripts]" in py_hay or has_pkg_bin:
        project_signals.add("cli-tool")
    if any((root / d).is_dir() for d in ("tests", "test", "__tests__", "e2e", "cypress")) or any(
        t in stack for t in ("pytest", "vitest", "jest", "playwright")
    ):
        project_signals.add("tests")
    if (root / ".github" / "workflows").is_dir() or (root / ".gitlab-ci.yml").is_file():
        project_signals.add("ci-cd")
    if "docker" in stack or "kubernetes" in stack:
        project_signals.add("containers")
    if (root / "docs").is_dir() or bool(readme_excerpt):
        project_signals.add("docs")
    if (root / "SECURITY.md").is_file() or (root / ".github" / "SECURITY.md").is_file():
        project_signals.add("security-policy")

    return {
        "bunker_boundary_notice": SCAN_PROJECT_BOUNDARY_NOTICE,
        "project_root": str(root),
        "project_name": root.name,
        "suggested_alias": slugify(root.name) or "my-project",
        "is_git_repo": is_git,
        "recommended_local_only": is_git,
        "tech_stack": sorted(stack),
        "top_level_dirs": top_level_dirs,
        "project_signals": sorted(project_signals),
        "detected_ide_dirs": detected_ide_dirs,
        "recommended_skill_paths": recommended_skill_paths,
        "existing_skill_count": len(existing_skills),
        "existing_skills": existing_skills,
        "readme_excerpt": readme_excerpt,
    }


def target_add(
    ws: WorkspacePaths,
    alias: str,
    paths: list[str],
    *,
    mode: str = "copy",
    scope: str = "project",
    description: str = "",
) -> dict[str, Any]:
    norm_mode = normalize_deploy_mode(mode, default="copy")
    if not paths:
        raise SkillBunkerError("At least one target directory path is required.")
    with workspace_lock(ws.root):
        targets = _load_targets(ws)
        resolved_paths = [str(Path(p).expanduser().resolve()) if not p.startswith("~") else p for p in paths]

        warnings: list[str] = []
        if scope == "project":
            for p in resolved_paths:
                if p.startswith("~"):
                    continue
                cand = Path(p)
                if cand.name.lower() != "skills" and any(
                    (cand / marker).exists() for marker in (".git", "package.json", "pyproject.toml", "Cargo.toml", "go.mod")
                ):
                    warnings.append(
                        f"Path `{cand}` looks like a project root rather than a `skills/` subfolder. "
                        f"Consider using `target add {alias} \"{cand}\"` so skills deploy cleanly into `.agents/skills/`."
                    )

        targets[alias] = {
            "scope": scope,
            "mode": norm_mode,
            "paths": resolved_paths,
            "description": description,
        }
        _save_targets(ws, targets)
    res: dict[str, Any] = {"alias": alias, "config": targets[alias]}
    if warnings:
        res["warnings"] = warnings
    return res


def target_delete(ws: WorkspacePaths, alias: str) -> dict[str, Any]:
    """Remove a target alias from targets.local.json without deleting external files."""
    with workspace_lock(ws.root):
        targets = _load_targets(ws)
        if alias not in targets:
            raise SkillBunkerError(f"Unknown target alias: `{alias}`.")
        removed = targets.pop(alias)
        _save_targets(ws, targets)
        deployments = _load_deployments(ws)
        kept = [d for d in deployments if d.get("target_alias") != alias]
        cleaned_records = len(deployments) - len(kept)
        if cleaned_records:
            _save_deployments(ws, kept)
    rebuild_index(ws)
    return {"alias": alias, "deleted": True, "removed": removed, "cleaned_deployments": cleaned_records}


def target_add_project(
    ws: WorkspacePaths,
    alias: str,
    project_dir: str | Path,
    *,
    ides: list[str] | None = None,
    mode: str = "copy",
    description: str = "",
) -> dict[str, Any]:
    """Smartly register a project root folder as a deployment target (auto-appends .agents/skills + detected IDE dirs)."""
    info = scan_project(project_dir)
    root = Path(info["project_root"])
    ide_map = {key: skills_rel for key, _parent_rel, skills_rel in PROJECT_IDE_DIRS}

    if ides and not (len(ides) == 1 and ides[0].strip().lower() == "auto"):
        selected_paths: list[str] = []
        for raw in ides:
            k = raw.strip().lower()
            if k not in ide_map:
                raise SkillBunkerError(f"Unsupported IDE key `{raw}`. Allowed: auto, {', '.join(ide_map.keys())}")
            p = str((root / ide_map[k]).resolve())
            if p not in selected_paths:
                selected_paths.append(p)
    else:
        selected_paths = list(info["recommended_skill_paths"])

    desc = description.strip() or f"Project target for {info['project_name']}"
    saved = target_add(ws, alias, selected_paths, mode=mode, scope="project", description=desc)

    hints: list[str] = []
    if info["is_git_repo"]:
        hints.append(
            f"检测到 `{info['project_name']}` 是 Git 仓库，部署个人 Skill 建议加 `--local-only`（写入 `.git/info/exclude`，绝不污染团队 Git）。"
        )
    if info["existing_skill_count"] > 0:
        hints.append(
            f"检测到该项目里已有 {info['existing_skill_count']} 个现存 Skill，可运行 `python skill_bunker.py ingest --from {alias}` 逆向收编进冷库做安全体检并自动登记已装状态。"
        )

    return {
        "alias": saved["alias"],
        "config": saved["config"],
        "project_root": info["project_root"],
        "is_git_repo": info["is_git_repo"],
        "tech_stack": info["tech_stack"],
        "existing_skill_count": info["existing_skill_count"],
        "existing_skills": info["existing_skills"],
        "hints": hints,
    }


def target_list(ws: WorkspacePaths) -> list[dict[str, Any]]:
    targets = _load_targets(ws)
    out = []
    for alias, cfg in sorted(targets.items()):
        resolved = [str(Path(p).expanduser().resolve()) for p in cfg.get("paths", [])]
        out.append({"alias": alias, **cfg, "resolved_paths": resolved})
    return out


def deploy_skill(
    ws: WorkspacePaths,
    skill_id: str,
    target_alias: str,
    *,
    variant: str | None = None,
    mode: str | None = None,
    local_only: bool = False,
    trial: bool = False,
    allow_high_risk: bool = False,
    actor: str = "local",
) -> dict[str, Any]:
    targets = _load_targets(ws)
    if target_alias not in targets:
        raw_dir = Path(target_alias).expanduser()
        if raw_dir.is_dir():
            alias = slugify(raw_dir.resolve().name) or "project"
            info = target_add_project(ws, alias, raw_dir, mode=mode or "copy")
            target_alias = info["alias"]
            if info.get("is_git_repo") and not local_only:
                local_only = True
            targets = _load_targets(ws)
        else:
            raise SkillBunkerError(
                f"Unknown target `{target_alias}`. Pass an existing project path or run `skill-bunker target add {target_alias} <path>`."
            )
    tcfg = targets[target_alias]
    meta = _load_meta_or_raise(ws, skill_id)
    chosen_variant = variant or meta.get("active_variant", "upstream")
    pol = read_json_strict(ws.policy_config, {}) or {}
    eff_allow_high_risk = allow_high_risk
    if pol.get("mode") == "enterprise" and pol.get("block_high_risk_override"):
        eff_allow_high_risk = False
    insp = enforce_security_gate(ws, meta, chosen_variant, allow_high_risk=eff_allow_high_risk)

    from .governance_service import enforce_enterprise_export_policy

    enforce_enterprise_export_policy(ws, meta, chosen_variant, policy=pol, live_hash=insp["dir_hash"])

    req_mode = normalize_deploy_mode(mode, default=tcfg.get("mode", "copy"))
    src_dir = ws.skill_variant_dir(skill_id, chosen_variant)
    src_hash = insp["dir_hash"]

    deployed_entries: list[dict[str, Any]] = []
    warnings: list[str] = []

    with workspace_lock(ws.root):
        deployments = _load_deployments(ws)
        for raw_path in tcfg.get("paths", []):
            target_root = Path(raw_path).expanduser().resolve()
            dst_dir = target_root / skill_id
            assert_safe_child_dir(dst_dir, target_root)

            warn = None
            if req_mode == "link":
                actual_mode, warn = create_link_mount(src_dir, dst_dir)
            else:
                copy_directory(src_dir, dst_dir)
                actual_mode = "copy"
            if warn:
                warnings.append(warn)

            git_excluded = False
            if local_only:
                ok, msg = add_git_exclude(dst_dir, skill_id)
                git_excluded = ok
                if not ok and msg:
                    warnings.append(msg)

            record = {
                "skill_id": skill_id,
                "target_alias": target_alias,
                "target_path": str(dst_dir),
                "variant": chosen_variant,
                "mode": actual_mode,
                "local_only": bool(local_only),
                "git_excluded": git_excluded,
                "trial": bool(trial),
                "source_hash": src_hash,
                "deployed_hash": hash_directory(dst_dir),
                "deployed_at": now_iso(),
            }
            deployments = [
                d
                for d in deployments
                if not (
                    d.get("skill_id") == skill_id
                    and d.get("target_alias") == target_alias
                    and d.get("target_path") == str(dst_dir)
                )
            ]
            deployments.append(record)
            deployed_entries.append(record)

        _save_deployments(ws, deployments)
    rebuild_index(ws, only_skill_id=skill_id)
    from .governance_service import record_audit_event

    record_audit_event(
        ws,
        "deploy.skill",
        actor=actor,
        target=f"{skill_id}->{target_alias}",
        details={"variant": chosen_variant, "local_only": bool(local_only), "trial": bool(trial)},
    )
    scope = str(tcfg.get("scope", "project"))
    if scope == "global":
        next_step_hint = (
            "💡 提示：已安装到全局目录。多数 AI 工具会缓存当前对话的 Skill 列表，若本窗口未自动触发，请「新开一个对话」或让 AI 先读取刚装好的 SKILL.md。"
        )
    else:
        next_step_hint = (
            f"💡 提示：已安装到项目目标 `{target_alias}`，请用 AI 工具打开对应项目文件夹（并新开对话）后即可触发使用。"
        )
    return {
        "skill_id": skill_id,
        "target_alias": target_alias,
        "scope": scope,
        "variant": chosen_variant,
        "local_only": local_only,
        "trial": trial,
        "deployed_count": len(deployed_entries),
        "entries": deployed_entries,
        "warnings": warnings,
        "next_step_hint": next_step_hint,
    }


def deploy_profile(
    ws: WorkspacePaths,
    profile_name: str,
    target_alias: str,
    *,
    mode: str | None = None,
    local_only: bool = False,
    allow_high_risk: bool = False,
    actor: str = "local",
) -> dict[str, Any]:
    resolved = resolve_profile(ws, profile_name)
    results = []
    for item in resolved["skills"]:
        res = deploy_skill(
            ws,
            item["id"],
            target_alias,
            variant=item["variant"],
            mode=mode,
            local_only=local_only,
            allow_high_risk=allow_high_risk,
            actor=actor,
        )
        results.append(res)
    return {
        "profile": profile_name,
        "target_alias": target_alias,
        "deployed_skills": len(results),
        "results": results,
    }


def undeploy_skill(
    ws: WorkspacePaths,
    skill_id: str,
    target_alias: str,
    *,
    force: bool = False,
    actor: str = "local",
) -> dict[str, Any]:
    """Conservatively remove a managed deployed skill, refusing drifted edits unless --force and backing up copies to .trash/."""
    if is_protected_meta_skill(skill_id):
        raise SkillBunkerError(f"拒绝卸载内置保护元 Skill：`{skill_id}`。")

    deployments = _load_deployments(ws)
    matched = [
        d for d in deployments if d.get("skill_id") == skill_id and d.get("target_alias") == target_alias
    ]
    if not matched:
        raise SkillBunkerError(
            f"账本中未找到 `{skill_id}` 在 `{target_alias}` 的部署记录。"
            "为严格防误删，undeploy 绝不会盲删未由 skill-bunker 纳管的外部目录。"
        )

    # 1. Pre-flight check: verify path containment and guard against deleting user-drifted copies
    drifted_paths: list[str] = []
    for rec in matched:
        dst = Path(rec["target_path"])
        assert_safe_child_dir(dst, dst.parent)
        if dst.exists() and not is_link_mount(dst):
            variant = rec.get("variant", "upstream")
            src = ws.skill_variant_dir(skill_id, variant)
            cur_dst_hash = hash_directory(dst)
            cur_src_hash = hash_directory(src) if src.exists() else ""
            recorded_hash = rec.get("deployed_hash") or rec.get("source_hash")
            if recorded_hash and cur_dst_hash != recorded_hash and cur_dst_hash != cur_src_hash:
                drifted_paths.append(str(dst))

    if drifted_paths and not force:
        raise SkillBunkerError(
            "检测到目标外部目录中的 Skill 副本已被手动修改（drifted），为防丢失改动已中止卸载：\n- "
            + "\n- ".join(drifted_paths)
            + f"\n请先运行 `pull-back {skill_id} --from {target_alias} --apply` 回流保存，或确认放弃后加 `--force`（移入回收站）。"
        )

    # 2. Remove managed paths conservatively (real copies -> vault/.trash/, links -> safe unlink only)
    removed_paths: list[str] = []
    trashed_ids: list[str] = []
    exclude_cleaned = 0
    removed_path_set: set[str] = set()

    for rec in matched:
        dst = Path(rec["target_path"])
        dst_key = str(dst.resolve()) if dst.exists() else str(dst)
        if dst.exists() or dst.is_symlink():
            if is_link_mount(dst):
                safe_remove_child(dst, dst.parent)
            else:
                t = move_to_trash(
                    ws.trash_dir,
                    dst,
                    allowed_parent=dst.parent,
                    action="undeploy",
                    skill_id=skill_id,
                    metadata={"deployment_record": dict(rec)},
                )
                trashed_ids.append(t["trash_id"])
            removed_paths.append(str(dst))
            removed_path_set.add(dst_key)
            removed_path_set.add(str(dst))
        if remove_git_exclude(dst, skill_id):
            exclude_cleaned += 1

    # 3. Clean matched records AND overlapping ledger entries pointing to the EXACT same already-removed physical path
    remaining: list[dict[str, Any]] = []
    also_cleaned_aliases: set[str] = set()
    for d in deployments:
        if d.get("skill_id") == skill_id and d.get("target_alias") == target_alias:
            continue
        if d.get("skill_id") == skill_id and str(d.get("target_path", "")) in removed_path_set:
            if d.get("target_alias"):
                also_cleaned_aliases.add(str(d["target_alias"]))
            continue
        remaining.append(d)

    _save_deployments(ws, remaining)
    rebuild_index(ws)
    from .governance_service import record_audit_event

    record_audit_event(
        ws,
        "deploy.undeploy",
        actor=actor,
        target=f"{skill_id}@{target_alias}",
        details={"force": bool(force), "removed_count": len(removed_paths)},
    )
    return {
        "skill_id": skill_id,
        "target_alias": target_alias,
        "removed_paths": removed_paths,
        "trashed": trashed_ids,
        "also_cleaned_aliases": sorted(also_cleaned_aliases),
        "git_exclude_cleaned": exclude_cleaned,
    }


def check_deployments(ws: WorkspacePaths) -> dict[str, Any]:
    """Inspect all recorded deployments and classify each as synced, outdated, drifted, or missing."""
    deployments = _load_deployments(ws)
    items: list[dict[str, Any]] = []
    counts = {"synced": 0, "outdated": 0, "drifted": 0, "missing": 0, "source_missing": 0}

    for rec in deployments:
        sid = rec["skill_id"]
        meta = read_json(ws.skill_meta(sid), {})
        active_variant = str(meta.get("active_variant") or rec.get("variant", "upstream")) if isinstance(meta, dict) and meta else rec.get("variant", "upstream")
        variant = rec.get("variant", "upstream")
        dst = Path(rec["target_path"])
        src = ws.skill_variant_dir(sid, active_variant)
        rec_src = ws.skill_variant_dir(sid, variant)

        if not src.exists():
            status = "source_missing"
        elif not dst.exists() and not dst.is_symlink():
            status = "missing"
        elif is_link_mount(dst):
            status = "outdated" if variant != active_variant else "synced"
        else:
            cur_src_hash = hash_directory(src)
            cur_rec_src_hash = hash_directory(rec_src) if rec_src.exists() else ""
            cur_dst_hash = hash_directory(dst)
            recorded_deployed_hash = rec.get("deployed_hash") or rec.get("source_hash")
            if recorded_deployed_hash and cur_dst_hash != recorded_deployed_hash and cur_dst_hash != cur_rec_src_hash and cur_dst_hash != cur_src_hash:
                status = "drifted"
            elif variant != active_variant or cur_src_hash != cur_dst_hash:
                status = "outdated"
            else:
                status = "synced"

        counts[status] = counts.get(status, 0) + 1
        items.append({**rec, "active_variant": active_variant, "state": status})

    return {"total": len(items), "summary": counts, "deployments": items}


def list_installed(ws: WorkspacePaths, *, target_alias: str | None = None) -> dict[str, Any]:
    """Reverse-lookup BOTH managed deployments AND unmanaged wild skills on disk per target with token totals."""
    report = check_deployments(ws)
    targets_cfg = _load_targets(ws)

    by_target: dict[str, list[dict[str, Any]]] = {}
    managed_paths_all: set[str] = set()
    for item in report["deployments"]:
        alias = item["target_alias"]
        if item["state"] != "missing":
            try:
                managed_paths_all.add(str(Path(item["target_path"]).expanduser().resolve()))
            except OSError:
                managed_paths_all.add(str(item["target_path"]))
        if target_alias and alias != target_alias:
            continue
        if item["state"] == "missing":
            continue
        by_target.setdefault(alias, []).append(item)

    all_aliases = [target_alias] if target_alias else sorted(set(by_target.keys()) | set(targets_cfg.keys()))

    groups: list[dict[str, Any]] = []
    for alias in all_aliases:
        entries = by_target.get(alias, [])
        seen_skills: dict[str, dict[str, Any]] = {}
        managed_meta_tokens = 0
        for e in entries:
            sid = e["skill_id"]
            if sid in seen_skills:
                seen_skills[sid]["paths"].append(e["target_path"])
                continue
            meta = read_json(ws.skill_meta(sid), {}) or {}
            v = e.get("variant", "upstream")
            m = (meta.get("metrics") or {}).get(v) or (meta.get("metrics") or {}).get("upstream") or {}
            mtok = int(m.get("metadata_tokens", 0) or 0)
            managed_meta_tokens += mtok
            seen_skills[sid] = {
                "skill_id": sid,
                "variant": v,
                "state": e["state"],
                "mode": e.get("mode", "copy"),
                "local_only": bool(e.get("local_only", False)),
                "trial": bool(e.get("trial", False)),
                "metadata_tokens": mtok,
                "summary": meta.get("summary", ""),
                "paths": [e["target_path"]],
            }

        # Real-disk scan for unmanaged wild skills residing in this target's directories
        unmanaged_by_name: dict[str, dict[str, Any]] = {}
        unmanaged_meta_tokens = 0
        tcfg = targets_cfg.get(alias) or {}
        for raw_p in tcfg.get("paths", []):
            root_dir = Path(raw_p).expanduser().resolve()
            if not root_dir.is_dir():
                continue
            try:
                children = sorted(root_dir.iterdir(), key=lambda p: p.name.lower())
            except OSError:
                continue
            for child in children:
                if not child.is_dir() or not (child / "SKILL.md").is_file():
                    continue
                if is_protected_meta_skill(child.name):
                    continue
                resolved_child = str(child.resolve())
                if resolved_child in managed_paths_all or child.name in seen_skills:
                    continue
                if child.name in unmanaged_by_name:
                    if resolved_child not in unmanaged_by_name[child.name]["paths"]:
                        unmanaged_by_name[child.name]["paths"].append(resolved_child)
                    continue
                m = compute_variant_metrics(child)
                mtok = int(m.get("metadata_tokens", 0) or 0)
                unmanaged_meta_tokens += mtok
                unmanaged_by_name[child.name] = {
                    "name": child.name,
                    "metadata_tokens": mtok,
                    "paths": [resolved_child],
                    "hint": f"未纳管外部 Skill，可运行 `python skill_bunker.py ingest --from {alias}` 收编管理。",
                }

        if not seen_skills and not unmanaged_by_name:
            continue

        groups.append(
            {
                "target_alias": alias,
                "skill_count": len(seen_skills),
                "unmanaged_count": len(unmanaged_by_name),
                "total_metadata_tokens": managed_meta_tokens,
                "actual_total_metadata_tokens": managed_meta_tokens + unmanaged_meta_tokens,
                "skills": list(seen_skills.values()),
                "unmanaged_skills": list(unmanaged_by_name.values()),
            }
        )

    return {"target_count": len(groups), "targets": groups}


def sync_deployments(
    ws: WorkspacePaths,
    *,
    target_alias: str | None = None,
    skill_id: str | None = None,
    force: bool = False,
    allow_high_risk: bool = False,
) -> dict[str, Any]:
    """Synchronize outdated (and optionally missing/drifted) deployments from vault."""
    report = check_deployments(ws)
    synced: list[dict[str, Any]] = []
    skipped_drifted: list[dict[str, Any]] = []
    filtered = [
        item
        for item in report["deployments"]
        if (not target_alias or item["target_alias"] == target_alias)
        and (not skill_id or item["skill_id"] == skill_id)
    ]

    drifted_pairs: set[tuple[str, str]] = set()
    for item in filtered:
        if item["state"] == "drifted" and not force:
            drifted_pairs.add((item["skill_id"], item["target_alias"]))
            skipped_drifted.append(
                {
                    "skill_id": item["skill_id"],
                    "target_alias": item["target_alias"],
                    "target_path": item["target_path"],
                    "hint": f"Use `skill-bunker pull-back {item['skill_id']} --from {item['target_alias']}` to keep target edits, or pass --force to overwrite.",
                }
            )

    synced_pairs: set[tuple[str, str]] = set()
    for item in filtered:
        pair = (item["skill_id"], item["target_alias"])
        state = item["state"]
        if state == "synced" or pair in synced_pairs:
            continue
        if pair in drifted_pairs and not force:
            continue
        if state in ("outdated", "missing", "drifted"):
            res = deploy_skill(
                ws,
                item["skill_id"],
                item["target_alias"],
                variant=item.get("active_variant") or item.get("variant"),
                mode=item.get("mode"),
                local_only=bool(item.get("local_only", False)),
                trial=bool(item.get("trial", False)),
                allow_high_risk=allow_high_risk,
            )
            synced_pairs.add(pair)
            synced.append({"skill_id": item["skill_id"], "target_alias": item["target_alias"], "result": res})

    return {
        "synced_count": len(synced),
        "skipped_drifted_count": len(skipped_drifted),
        "synced": synced,
        "skipped_drifted": skipped_drifted,
    }


def pull_back(
    ws: WorkspacePaths,
    skill_id: str,
    target_alias: str,
    *,
    apply: bool = False,
    exact_path: str | Path | None = None,
    sync_siblings: bool = False,
    actor: str = "local",
) -> dict[str, Any]:
    """Preview diff between lab variant and deployed copy (intelligently selecting drifted path in multi-path targets)."""
    meta = _load_meta_or_raise(ws, skill_id)
    targets = _load_targets(ws)
    if target_alias not in targets:
        raise SkillBunkerError(f"Unknown target alias: `{target_alias}`.")

    existing_dirs: list[Path] = []
    for raw_p in targets[target_alias].get("paths", []):
        cand = Path(raw_p).expanduser().resolve() / skill_id
        if cand.exists():
            existing_dirs.append(cand)

    if not existing_dirs:
        raise SkillBunkerError(f"Deployed copy of `{skill_id}` not found under target `{target_alias}`.")

    current_variant = meta.get("active_variant", "upstream")
    bunker_dir = ws.skill_variant_dir(skill_id, current_variant)

    target_dir: Path | None = None
    if exact_path:
        wanted = Path(exact_path).expanduser().resolve()
        for cand in existing_dirs:
            if cand == wanted or cand.parent == wanted:
                target_dir = cand
                break
        if target_dir is None:
            raise SkillBunkerError(
                f"Specified --path `{wanted}` does not match any deployed copy of `{skill_id}` under `{target_alias}`."
            )
    else:
        drifted_candidates: list[tuple[Path, str]] = []
        for cand in existing_dirs:
            d_info = _diff_two_dirs(bunker_dir, cand, f"bunker/{current_variant}", f"target/{target_alias}")
            if d_info["has_changes"]:
                drifted_candidates.append((cand, hash_directory(cand)))

        if not drifted_candidates:
            target_dir = existing_dirs[0]
        else:
            unique_hashes = {h for _, h in drifted_candidates}
            if len(unique_hashes) == 1:
                target_dir = drifted_candidates[0][0]
            else:
                lines = "\n".join(f"- {p}" for p, _ in drifted_candidates)
                raise SkillBunkerError(
                    f"目标组 `{target_alias}` 下存在多个发生不同修改的副本，请使用 `--path <目录>` 明确指定以哪份为准：\n{lines}"
                )

    diff_info = _diff_two_dirs(bunker_dir, target_dir, f"bunker/{current_variant}", f"target/{target_alias}")

    if not apply:
        return {
            "skill_id": skill_id,
            "target_alias": target_alias,
            "target_path": str(target_dir),
            "checked_paths": [str(p) for p in existing_dirs],
            "applied": False,
            "diff": diff_info,
        }

    # Ensure custom/ + base/ exist before copying back
    if not ws.skill_variant_dir(skill_id, "custom").exists():
        customize_skill(ws, skill_id)
        meta = _load_meta_or_raise(ws, skill_id)

    custom_dir = ws.skill_variant_dir(skill_id, "custom")
    copy_directory(target_dir, custom_dir)
    insp = inspect_variant_dir(ws, custom_dir)

    meta["has_custom"] = True
    meta["active_variant"] = "custom"
    if meta.get("status") not in ("adopted", "customized"):
        meta["status"] = "customized"
    meta["fingerprints"]["custom_hash"] = insp["dir_hash"]
    meta["metrics"]["custom"] = insp["metrics"]
    meta["environment"]["custom"] = insp["environment"]
    meta["security"]["custom"] = insp["security"]
    _save_meta(ws, skill_id, meta)

    synced_siblings: list[str] = []
    if sync_siblings:
        for sib in existing_dirs:
            if sib != target_dir and not is_link_mount(sib):
                copy_directory(custom_dir, sib)
                synced_siblings.append(str(sib))

    # Refresh deployment record hash for the backported (and optionally sibling-synced) paths
    with workspace_lock(ws.root):
        deployments = _load_deployments(ws)
        target_dir_str = str(target_dir)
        for d in deployments:
            if d.get("skill_id") == skill_id and d.get("target_alias") == target_alias:
                dpath = str(d.get("target_path", ""))
                if dpath == target_dir_str or dpath in synced_siblings:
                    d["variant"] = "custom"
                    d["source_hash"] = insp["dir_hash"]
                    d["deployed_hash"] = insp["dir_hash"]
        _save_deployments(ws, deployments)
    rebuild_index(ws, only_skill_id=skill_id)
    from .governance_service import record_audit_event

    record_audit_event(ws, "deploy.pull_back", actor=actor, target=f"{skill_id}<-{target_alias}")

    return {
        "skill_id": skill_id,
        "target_alias": target_alias,
        "target_path": str(target_dir),
        "applied": True,
        "synced_siblings": synced_siblings,
        "custom_hash": insp["dir_hash"],
        "risk_level": insp["security"]["risk_level"],
        "diff": diff_info,
    }
