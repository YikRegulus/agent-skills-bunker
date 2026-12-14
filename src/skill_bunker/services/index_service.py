"""Index aggregation (index/catalog.json), CATALOG.md rendering, and offline HTML dashboard."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..analyzer import compute_variant_metrics
from ..auditor import detect_environment, scan_security
from ..frontmatter import parse_skill_md
from ..fs_utils import atomic_write_json, atomic_write_text, hash_directory, hash_normalized_content, read_json
from ..models import now_iso
from ..paths import WorkspacePaths
from ..templates import default_categories_config, render_dashboard_html


def load_all_metas(ws: WorkspacePaths) -> list[dict[str, Any]]:
    if not ws.library_dir.exists():
        return []
    metas: list[dict[str, Any]] = []
    for child in sorted(ws.library_dir.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir():
            continue
        meta_file = child / "meta.json"
        if not meta_file.is_file():
            continue
        meta = read_json(meta_file)
        if isinstance(meta, dict) and meta.get("id"):
            metas.append(meta)
    return metas


def load_comparisons(ws: WorkspacePaths) -> list[dict[str, Any]]:
    if not ws.comparisons_dir.exists():
        return []
    items: list[dict[str, Any]] = []
    for fpath in sorted(ws.comparisons_dir.glob("*.md"), key=lambda p: p.name.lower()):
        title = fpath.stem
        try:
            first_line = fpath.read_text(encoding="utf-8", errors="replace").splitlines()[0]
            if first_line.startswith("#"):
                title = first_line.lstrip("#").strip()
        except (OSError, IndexError):
            pass
        items.append(
            {
                "slug": fpath.stem,
                "title": title,
                "file": f"comparisons/{fpath.name}",
            }
        )
    return items


def _first_sample_prompt(ws: WorkspacePaths, skill_id: str) -> str:
    ec_path = ws.skill_reports_dir(skill_id) / "eval_cases.json"
    ec = read_json(ec_path, {}) or {}
    triggers = ec.get("should_trigger") or []
    if triggers and isinstance(triggers[0], str):
        return triggers[0].strip()
    return ""


def _active_variant_summary(
    ws: WorkspacePaths,
    meta: dict[str, Any],
    cat_labels: dict[str, str],
    group_labels: dict[str, str],
    active_ids: set[str],
    deployed_by_skill: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    variant = meta.get("active_variant", "upstream")
    metrics_map = meta.get("metrics") or {}
    m = metrics_map.get(variant) or metrics_map.get("upstream") or metrics_map.get("custom") or {}
    sec_map = meta.get("security") or {}
    s = sec_map.get(variant) or sec_map.get("upstream") or sec_map.get("custom") or {}
    env_map = meta.get("environment") or {}
    e = env_map.get(variant) or env_map.get("upstream") or env_map.get("custom") or {}
    rating = meta.get("rating") or {}
    curation = meta.get("curation") or {}
    source = meta.get("source") or {}
    cat_id = meta.get("category", "other/uncategorized")
    grp_id = cat_id.split("/", 1)[0] if "/" in cat_id else "other"
    grp_cn = group_labels.get(grp_id, grp_id)
    cat_cn = cat_labels.get(cat_id, cat_id.split("/")[-1])
    dep_list = deployed_by_skill.get(meta["id"], [])
    dep_targets = sorted({str(d.get("target_alias", "")) for d in dep_list if d.get("target_alias")})

    return {
        "id": meta["id"],
        "name": meta.get("name", meta["id"]),
        "summary": meta.get("summary", ""),
        "description": meta.get("description", ""),
        "sample_prompt": _first_sample_prompt(ws, meta["id"]),
        "category": cat_id,
        "category_label": f"{grp_cn} · {cat_cn}" if grp_cn != cat_cn else cat_cn,
        "tags": meta.get("tags", []),
        "status": meta.get("status", "inbox"),
        "eval_level": meta.get("eval_level", "L0"),
        "pinned": bool(meta.get("pinned", False)),
        "is_active": meta["id"] in active_ids,
        "deployed_targets": dep_targets,
        "pruned": bool(meta.get("pruned", False)),
        "active_variant": variant,
        "has_custom": bool(meta.get("has_custom", False)),
        "upstream_updated": bool(meta.get("upstream_updated", False)),
        "overall_rating": rating.get("overall"),
        "rating": rating,
        "applicability": meta.get("applicability") or {},
        "caveats": meta.get("caveats") or [],
        "superseded_by": curation.get("superseded_by"),
        "supersedes": curation.get("supersedes") or [],
        "compared_in": curation.get("compared_in") or [],
        "pairs_with": curation.get("pairs_with") or [],
        "conflicts_with": curation.get("conflicts_with") or [],
        "rejection_reason": curation.get("rejection_reason", ""),
        "risk_level": s.get("risk_level", "low"),
        "risk_reviewed": bool(sec_map.get("reviewed", False)),
        "metadata_tokens": int(m.get("metadata_tokens", 0) or 0),
        "skill_md_tokens": int(m.get("skill_md_tokens", 0) or 0),
        "total_bundle_tokens": int(m.get("total_bundle_tokens", 0) or 0),
        "os_compat": e.get("os_compat", "cross_platform"),
        "language": e.get("language", "en"),
        "license": source.get("license", "Unknown"),
        "source_type": source.get("type", "local"),
    }


def _read_capped_text(path: Path, max_chars: int = 12000) -> str:
    if not path.is_file():
        return ""
    try:
        txt = path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""
    if len(txt) > max_chars:
        return txt[:max_chars] + "\n\n...（正文较长，已截断，完整内容请打开对应 Markdown 文件查看）"
    return txt


def _refresh_dirty_active_variant(ws: WorkspacePaths, meta: dict[str, Any]) -> dict[str, Any]:
    """Lightweight dirty-hash check so manual edits to custom/ or upstream/ immediately refresh meta & dashboard."""
    sid = meta.get("id")
    if not sid:
        return meta
    v = meta.get("active_variant", "upstream")
    if v not in ("upstream", "custom"):
        return meta
    vdir = ws.skill_variant_dir(sid, v)
    if not vdir.exists():
        return meta

    cur_hash = hash_directory(vdir)
    fp_key = "custom_hash" if v == "custom" else "upstream_hash"
    fps = meta.setdefault("fingerprints", {})
    env_map = meta.setdefault("environment", {})
    v_env = env_map.get(v) or {}
    needs_lang_backfill = "language" not in v_env

    if fps.get(fp_key) == cur_hash and not needs_lang_backfill:
        return meta

    fps[fp_key] = cur_hash
    if v == "upstream":
        fps["upstream_content_hash"] = hash_normalized_content(vdir)
    meta.setdefault("metrics", {})[v] = compute_variant_metrics(vdir)
    meta.setdefault("environment", {})[v] = detect_environment(vdir)
    meta.setdefault("security", {})[v] = scan_security(vdir, ws.audit_rules_config)
    skill_md = vdir / "SKILL.md"
    if skill_md.is_file():
        fm = parse_skill_md(skill_md)
        if fm.description:
            meta["description"] = fm.description
    atomic_write_json(ws.skill_meta(sid), meta)
    return meta


def _render_catalog_md(ws: WorkspacePaths, catalog: dict[str, Any]) -> str:
    skills = catalog["skills"]
    comparisons = catalog["comparisons"]
    active_state = read_json(ws.active_json, {"active": {}}) or {"active": {}}
    active_ids = set((active_state.get("active") or {}).keys())

    cat_cfg = read_json(ws.categories_config, default_categories_config()) or default_categories_config()
    group_labels = {g["id"]: g["label"] for g in cat_cfg.get("groups", [])}

    adopted_cnt = sum(1 for s in skills if s["status"] in ("adopted", "customized"))
    inbox_cnt = sum(1 for s in skills if s["status"] == "inbox")
    high_risk = [s for s in skills if s["risk_level"] == "high" and not s["risk_reviewed"]]
    upd_list = [s for s in skills if s["upstream_updated"]]

    lines = [
        f"# Agent Skills 调度台 总览仪表盘（{ws.root.name}）",
        "",
        f"> 自动生成于 {catalog['generated_at']} · 运行 `skill-bunker reindex` 刷新 · 运行 `skill-bunker dashboard` 生成离线交互 HTML 看板",
        "",
        "## 统计总览",
        "",
        "| 总计 Skill | 已采纳 / 自改 | 待调研 (inbox) | 当前试用激活 | 高危待核验 | 上游待合并 | 横评报告 |",
        "| :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        f"| **{len(skills)}** | **{adopted_cnt}** | **{inbox_cnt}** | **{len(active_ids)}** | **{len(high_risk)}** | **{len(upd_list)}** | **{len(comparisons)}** |",
        "",
    ]

    if high_risk or upd_list:
        lines.append("## 待处理提醒")
        lines.append("")
        for s in high_risk:
            lines.append(f"- ⚠️ **高危未核验**：`{s['id']}`（运行 `skill-bunker audit {s['id']}` 查看人话风险解读）")
        for s in upd_list:
            lines.append(f"- 🔄 **上游有更新待合并**：`{s['id']}`（运行 `skill-bunker diff {s['id']} --mode 3way` 查看三方差异）")
        lines.append("")

    # Group by level-1 category group
    grouped: dict[str, list[dict[str, Any]]] = {}
    for s in skills:
        cat = s.get("category", "other/uncategorized")
        grp = cat.split("/", 1)[0] if "/" in cat else "other"
        grouped.setdefault(grp, []).append(s)

    if not skills:
        lines.extend(
            [
                "## 技能库",
                "",
                "当前冷库为空。快速开始：",
                "- 导入单个或合集仓库：`skill-bunker import-url <github-url>` 或 `skill-bunker import-git <repo> --scan`",
                "- 收编电脑已有 Skill：`skill-bunker ingest --from global-agents`",
                "",
            ]
        )
    else:
        ordered_groups = [g["id"] for g in cat_cfg.get("groups", [])]
        for grp in grouped:
            if grp not in ordered_groups:
                ordered_groups.append(grp)
        for grp in ordered_groups:
            items = grouped.get(grp)
            if not items:
                continue
            label = group_labels.get(grp, grp)
            lines.append(f"## {label} (`{grp}/*`)")
            lines.append("")
            lines.append("| Skill ID | 子分类 | 状态 | 证据 | 评分 | 变体 | 风险 | 常驻 Token | 简介 / 替代说明 |")
            lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |")
            for s in sorted(items, key=lambda x: (x["category"], x["id"])):
                score = str(s["overall_rating"]) if s["overall_rating"] is not None else "-"
                active_mark = " 🟢" if s["id"] in active_ids else ""
                note = s["summary"] or (s["description"][:60] + ("..." if len(s["description"]) > 60 else ""))
                if s["superseded_by"]:
                    note = f"↳ 已被 `{s['superseded_by']}` 替代；{note}"
                note = note.replace("|", "\\|").replace("\n", " ")
                lines.append(
                    f"| `{s['id']}`{active_mark} | `{s['category']}` | `{s['status']}` | `{s['eval_level']}` | {score} | `{s['active_variant']}` | `{s['risk_level']}` | ~{s['metadata_tokens']} | {note} |"
                )
            lines.append("")

    if comparisons:
        lines.append("## 同类横向对比与择优专栏（`comparisons/`）")
        lines.append("")
        for c in comparisons:
            lines.append(f"- [`{c['slug']}`](./{c['file']}) — {c['title']}")
        lines.append("")

    return "\n".join(lines)


def rebuild_index(ws: WorkspacePaths, *, generate_dashboard: bool = True) -> dict[str, Any]:
    metas = [_refresh_dirty_active_variant(ws, m) for m in load_all_metas(ws)]
    comparisons = load_comparisons(ws)
    cat_cfg = read_json(ws.categories_config, default_categories_config()) or default_categories_config()
    group_labels = {g["id"]: g["label"] for g in cat_cfg.get("groups", [])}
    cat_labels = {c["id"]: c["label"] for c in cat_cfg.get("categories", [])}

    active_state = read_json(ws.active_json, {"active": {}}) or {"active": {}}
    active_ids = set((active_state.get("active") or {}).keys())

    deps_state = read_json(ws.deployments_json, {"deployments": []}) or {"deployments": []}
    deployed_by_skill: dict[str, list[dict[str, Any]]] = {}
    for d in deps_state.get("deployments", []):
        sid = d.get("skill_id")
        if sid:
            deployed_by_skill.setdefault(sid, []).append(d)

    skills = [
        _active_variant_summary(ws, m, cat_labels, group_labels, active_ids, deployed_by_skill)
        for m in metas
    ]
    skills.sort(key=lambda s: (not s["pinned"], s["id"]))

    pending_actions = {
        "high_risk_unreviewed": [s["id"] for s in skills if s["risk_level"] == "high" and not s["risk_reviewed"]],
        "upstream_updated": [s["id"] for s in skills if s["upstream_updated"]],
        "inbox_count": sum(1 for s in skills if s["status"] == "inbox"),
    }

    catalog = {
        "schema_version": 1,
        "workspace_name": ws.root.name,
        "generated_at": now_iso(),
        "skill_count": len(skills),
        "comparison_count": len(comparisons),
        "pending_actions": pending_actions,
        "skills": skills,
        "comparisons": comparisons,
    }
    atomic_write_json(ws.catalog_json, catalog)
    atomic_write_text(ws.catalog_md, _render_catalog_md(ws, catalog))

    result: dict[str, Any] = {
        "catalog_json": str(ws.catalog_json),
        "catalog_md": str(ws.catalog_md),
        "skill_count": len(skills),
        "comparison_count": len(comparisons),
    }
    if generate_dashboard:
        # Attach capped Markdown previews strictly to the HTML dashboard payload (keeps catalog.json lean)
        dash_skills: list[dict[str, Any]] = []
        for s in skills:
            sid = s["id"]
            v = s.get("active_variant", "upstream")
            vdir = ws.skill_variant_dir(sid, v)
            if not vdir.exists():
                vdir = ws.skill_variant_dir(sid, "upstream")
            rdir = ws.skill_reports_dir(sid)
            dash_skills.append(
                {
                    **s,
                    "analysis_md": _read_capped_text(rdir / "analysis.md"),
                    "trials_md": _read_capped_text(rdir / "trials.md"),
                    "skill_md_preview": _read_capped_text(vdir / "SKILL.md"),
                }
            )
        dash_comps: list[dict[str, Any]] = []
        for c in comparisons:
            cpath = ws.root / c["file"]
            dash_comps.append({**c, "content_md": _read_capped_text(cpath, max_chars=18000)})
        dash_payload = {**catalog, "skills": dash_skills, "comparisons": dash_comps}
        atomic_write_text(ws.dashboard_html, render_dashboard_html(dash_payload))
        result["dashboard_html"] = str(ws.dashboard_html)
    return result


def generate_dashboard(ws: WorkspacePaths) -> dict[str, Any]:
    return rebuild_index(ws, generate_dashboard=True)
