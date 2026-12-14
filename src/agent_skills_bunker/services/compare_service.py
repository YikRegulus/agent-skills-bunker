"""Multi-skill head-to-head comparison and supersede curation service."""

from __future__ import annotations

from typing import Any

from ..analyzer import extract_terms, jaccard_similarity
from ..fs_utils import atomic_write_text
from ..models import SkillBunkerError, now_iso, slugify
from ..paths import WorkspacePaths
from ..templates import render_comparison_markdown
from .index_service import load_comparisons, rebuild_index
from .library_service import _load_meta_or_raise, _save_meta


def compare_skills(
    ws: WorkspacePaths,
    skill_ids: list[str],
    *,
    save_slug: str | None = None,
    title: str | None = None,
) -> dict[str, Any]:
    """Compare 2+ skills side-by-side (metrics, shared/unique trigger terms, pairwise overlap) and optionally save report."""
    unique_ids = list(dict.fromkeys(skill_ids))
    if len(unique_ids) < 2:
        raise SkillBunkerError("Please provide at least 2 distinct skill IDs to compare.")

    metas = [_load_meta_or_raise(ws, sid) for sid in unique_ids]
    rows: list[dict[str, Any]] = []
    term_sets: dict[str, set[str]] = {}
    raw_sets: dict[str, set[str]] = {}
    intent_sets: dict[str, set[str]] = {}

    for m in metas:
        v = m.get("active_variant", "upstream")
        metrics = (m.get("metrics") or {}).get(v) or (m.get("metrics") or {}).get("upstream") or {}
        sec = (m.get("security") or {}).get(v) or (m.get("security") or {}).get("upstream") or {}
        env = (m.get("environment") or {}).get(v) or (m.get("environment") or {}).get("upstream") or {}
        rating = m.get("rating") or {}
        app = m.get("applicability") or {}

        rows.append(
            {
                "id": m["id"],
                "category": m.get("category", "other/uncategorized"),
                "status": m.get("status", "inbox"),
                "eval_level": m.get("eval_level", "L0"),
                "active_variant": v,
                "overall": rating.get("overall"),
                "rating": rating,
                "metadata_tokens": int(metrics.get("metadata_tokens", 0) or 0),
                "skill_md_tokens": int(metrics.get("skill_md_tokens", 0) or 0),
                "total_bundle_tokens": int(metrics.get("total_bundle_tokens", 0) or 0),
                "has_scripts": bool(metrics.get("has_scripts", False)),
                "has_references": bool(metrics.get("has_references", False)),
                "risk_level": sec.get("risk_level", "low"),
                "os_compat": env.get("os_compat", "cross_platform"),
                "language": env.get("language", "en"),
                "summary": m.get("summary", ""),
                "use_when": app.get("use_when", []),
                "avoid_when": app.get("avoid_when", []),
            }
        )
        raw_text = f"{m.get('name', '')} {m.get('description', '')}"
        intent_text = " ".join(
            [
                m.get("summary", ""),
                " ".join(app.get("use_when", [])),
                " ".join(m.get("tags", [])),
            ]
        )
        raw_sets[m["id"]] = extract_terms(raw_text)
        intent_sets[m["id"]] = extract_terms(intent_text)
        term_sets[m["id"]] = raw_sets[m["id"]] | intent_sets[m["id"]]

    sets_list = list(term_sets.values())
    common_terms = sorted(set.intersection(*sets_list)) if sets_list else []
    unique_terms: dict[str, list[str]] = {}
    for sid, tset in term_sets.items():
        others = set().union(*(v for k, v in term_sets.items() if k != sid))
        unique_terms[sid] = sorted(tset - others)

    pairwise: list[dict[str, Any]] = []
    for i in range(len(unique_ids)):
        for j in range(i + 1, len(unique_ids)):
            a, b = unique_ids[i], unique_ids[j]
            sim_raw = jaccard_similarity(raw_sets[a], raw_sets[b])
            sim_intent = jaccard_similarity(intent_sets[a], intent_sets[b]) if (intent_sets[a] and intent_sets[b]) else 0.0
            sim = max(sim_raw, sim_intent)
            channel = "normalized_intent" if sim_intent > sim_raw else "raw_description"
            pairwise.append(
                {
                    "skill_a": a,
                    "skill_b": b,
                    "similarity": round(sim, 3),
                    "raw_similarity": round(sim_raw, 3),
                    "intent_similarity": round(sim_intent, 3),
                    "match_channel": channel,
                    "shared_terms": sorted(term_sets[a] & term_sets[b])[:15],
                }
            )

    saved_file = None
    if save_slug:
        slug = slugify(save_slug)
        report_title = title or " vs ".join(unique_ids)
        md = render_comparison_markdown(
            slug=slug,
            title=report_title,
            rows=rows,
            common_terms=common_terms,
            unique_terms=unique_terms,
            pairwise=pairwise,
            created_at=now_iso(),
        )
        ws.comparisons_dir.mkdir(parents=True, exist_ok=True)
        out_path = ws.comparisons_dir / f"{slug}.md"
        atomic_write_text(out_path, md)
        saved_file = str(out_path)

        # Back-link compared_in on every participating skill
        for m in metas:
            cur = m.setdefault("curation", {})
            comp_list = list(cur.get("compared_in") or [])
            if slug not in comp_list:
                comp_list.append(slug)
            cur["compared_in"] = comp_list
            _save_meta(ws, m["id"], m)
        rebuild_index(ws)

    return {
        "skills": unique_ids,
        "rows": rows,
        "common_terms": common_terms,
        "unique_terms": unique_terms,
        "pairwise": pairwise,
        "saved_slug": slugify(save_slug) if save_slug else None,
        "saved_file": saved_file,
    }


def supersede_skill(
    ws: WorkspacePaths,
    old_id: str,
    winner_id: str,
    *,
    reason: str = "",
    comparison_slug: str | None = None,
) -> dict[str, Any]:
    """Mark old_id as rejected & superseded_by winner_id, and record reverse supersedes link."""
    if old_id == winner_id:
        raise SkillBunkerError("A skill cannot supersede itself.")

    old_meta = _load_meta_or_raise(ws, old_id)
    win_meta = _load_meta_or_raise(ws, winner_id)

    old_meta["status"] = "rejected"
    old_cur = old_meta.setdefault("curation", {})
    old_cur["superseded_by"] = winner_id
    if reason:
        old_cur["rejection_reason"] = reason.strip()
    if comparison_slug:
        slug = slugify(comparison_slug)
        if slug not in old_cur.setdefault("compared_in", []):
            old_cur["compared_in"].append(slug)

    win_cur = win_meta.setdefault("curation", {})
    supersedes = list(win_cur.get("supersedes") or [])
    if old_id not in supersedes:
        supersedes.append(old_id)
    win_cur["supersedes"] = supersedes
    if comparison_slug:
        slug = slugify(comparison_slug)
        if slug not in win_cur.setdefault("compared_in", []):
            win_cur["compared_in"].append(slug)

    _save_meta(ws, old_id, old_meta)
    _save_meta(ws, winner_id, win_meta)
    rebuild_index(ws)

    return {
        "superseded": old_id,
        "winner": winner_id,
        "reason": old_cur.get("rejection_reason", ""),
        "comparison_slug": slugify(comparison_slug) if comparison_slug else None,
    }


def list_comparisons(ws: WorkspacePaths) -> list[dict[str, Any]]:
    return load_comparisons(ws)
