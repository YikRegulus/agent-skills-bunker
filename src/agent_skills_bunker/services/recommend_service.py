"""Scenario-based skill recommender with L0-L3 confidence weighting, avoid_when filtering, pitfalls, and bundle health."""

from __future__ import annotations

from typing import Any

from ..analyzer import compute_budget, detect_collisions, extract_terms
from ..auditor import check_local_cli_availability
from ..fs_utils import read_json
from ..paths import WorkspacePaths
from ..templates import default_bunker_config
from .index_service import load_all_metas, load_comparisons

STATUS_WEIGHT = {
    "customized": 1.35,
    "adopted": 1.30,
    "trialing": 1.05,
    "analyzed": 0.95,
    "inbox": 0.75,
    "archived": 0.40,
    "rejected": 0.0,
}

EVAL_LEVEL_WEIGHT = {
    "L3": 1.30,
    "L2": 1.15,
    "L1": 0.95,
    "L0": 0.80,
}


def _read_analysis_excerpt(ws: WorkspacePaths, skill_id: str) -> str:
    p = ws.skill_reports_dir(skill_id) / "analysis.md"
    if not p.is_file():
        return ""
    try:
        return p.read_text(encoding="utf-8", errors="replace")[:2500]
    except OSError:
        return ""


def _compute_single_track_relevance(
    meta: dict[str, Any],
    q_lower: str,
    q_terms: set[str],
    hv_terms: set[str],
    desc_terms: set[str],
    an_terms: set[str],
) -> tuple[float, set[str]]:
    if not q_lower and not q_terms:
        return (0.0, set())
    app = meta.get("applicability") or {}
    hv_overlap = q_terms & hv_terms
    desc_overlap = (q_terms & desc_terms) - hv_overlap
    an_overlap = (q_terms & an_terms) - hv_overlap - desc_overlap

    rel = len(hv_overlap) * 2.2 + len(desc_overlap) * 1.2 + len(an_overlap) * 0.4
    # Direct substring boost for short phrases / Chinese terms
    for phrase in (app.get("use_when") or []) + (meta.get("tags") or []):
        p_low = phrase.lower().strip()
        if len(p_low) >= 2 and p_low in q_lower:
            rel += 2.5
    return (rel, hv_overlap | desc_overlap | an_overlap)


def _score_skill_for_query(
    ws: WorkspacePaths,
    meta: dict[str, Any],
    query: str,
    query_terms: set[str],
    *,
    alt_query: str | None = None,
    alt_terms: set[str] | None = None,
    stage: str | None = None,
    stack: str | None = None,
) -> dict[str, Any]:
    app = meta.get("applicability") or {}
    q_lower = query.lower()
    alt_lower = (alt_query or "").lower()
    alt_t = alt_terms or set()

    # Negative filter: avoid_when checked against BOTH original and translated queries
    avoid_hits: list[str] = []
    for av in app.get("avoid_when") or []:
        av_low = av.lower()
        av_terms = extract_terms(av)
        orig_hit = av_low in q_lower or (av_terms and len(av_terms & query_terms) >= max(2, int(len(av_terms) * 0.6)))
        alt_hit = bool(
            alt_lower
            and (av_low in alt_lower or (av_terms and len(av_terms & alt_t) >= max(2, int(len(av_terms) * 0.6))))
        )
        if orig_hit or alt_hit:
            avoid_hits.append(av)

    # Hard optional filters
    if stage:
        stages = [s.lower() for s in (app.get("workflow_stage") or [])]
        if stages and stage.lower() not in stages:
            return {"score": 0.0, "avoid_hits": avoid_hits, "matched_terms": []}
    if stack:
        stacks = [s.lower() for s in (app.get("tech_stack") or [])]
        hay_stack = f"{meta.get('name', '')} {meta.get('description', '')} {' '.join(meta.get('tags', []))}".lower()
        if stack.lower() not in stacks and stack.lower() not in hay_stack:
            return {"score": 0.0, "avoid_hits": avoid_hits, "matched_terms": []}

    # Weighted field matching
    use_when_text = " ".join(app.get("use_when") or [])
    high_value_text = " ".join(
        [
            meta.get("name", ""),
            meta.get("summary", ""),
            use_when_text,
            " ".join(meta.get("tags") or []),
            " ".join(app.get("tech_stack") or []),
            meta.get("category", "").replace("/", " "),
        ]
    )
    desc_text = meta.get("description", "")
    analysis_text = _read_analysis_excerpt(ws, meta["id"])

    hv_terms = extract_terms(high_value_text)
    desc_terms = extract_terms(desc_text)
    an_terms = extract_terms(analysis_text)

    rel_orig, matched_orig = _compute_single_track_relevance(meta, q_lower, query_terms, hv_terms, desc_terms, an_terms)
    rel_alt, matched_alt = _compute_single_track_relevance(meta, alt_lower, alt_t, hv_terms, desc_terms, an_terms)

    # Fair dual-track scoring: prevents already-translated bilingual skills from unfairly doubling score over pure EN/ZH skills
    base_rel = max(rel_orig, rel_alt) + 0.15 * min(rel_orig, rel_alt)

    if base_rel <= 0.0:
        return {"score": 0.0, "avoid_hits": avoid_hits, "matched_terms": []}

    status = meta.get("status", "inbox")
    eval_level = meta.get("eval_level", "L0")
    overall = (meta.get("rating") or {}).get("overall")
    v = meta.get("active_variant", "upstream")
    sec = (meta.get("security") or {}).get(v) or (meta.get("security") or {}).get("upstream") or {}
    risk = sec.get("risk_level", "low")
    reviewed = bool((meta.get("security") or {}).get("reviewed", False))

    status_w = STATUS_WEIGHT.get(status, 0.8) if status != "rejected" else 1.0
    eval_w = EVAL_LEVEL_WEIGHT.get(eval_level, 0.85)
    quality_w = (0.7 + 0.12 * float(overall)) if overall is not None else 1.0
    safety_w = 0.45 if (risk == "high" and not reviewed) else (0.9 if risk == "medium" else 1.0)
    avoid_penalty = 0.05 if avoid_hits else 1.0

    final_score = round(base_rel * status_w * eval_w * quality_w * safety_w * avoid_penalty, 3)
    matched_terms = sorted(matched_orig | matched_alt)[:12]
    return {"score": final_score, "avoid_hits": avoid_hits, "matched_terms": matched_terms}


def recommend_for_scenario(
    ws: WorkspacePaths,
    query: str,
    *,
    alt_query: str | None = None,
    top_n: int = 5,
    stage: str | None = None,
    stack: str | None = None,
    include_inbox: bool = True,
) -> dict[str, Any]:
    """Recommend verified skills from private vault, warn on rejected pitfalls, and audit bundle health."""
    query_terms = extract_terms(query)
    alt_terms = extract_terms(alt_query or "")
    metas = load_all_metas(ws)
    bunker_cfg = read_json(ws.bunker_config, default_bunker_config()) or default_bunker_config()

    verified_hits: list[tuple[float, dict[str, Any], dict[str, Any]]] = []
    candidate_hits: list[tuple[float, dict[str, Any], dict[str, Any]]] = []
    rejected_hits: list[tuple[float, dict[str, Any], dict[str, Any]]] = []
    avoided_notes: list[dict[str, Any]] = []

    for meta in metas:
        scored = _score_skill_for_query(
            ws,
            meta,
            query,
            query_terms,
            alt_query=alt_query,
            alt_terms=alt_terms,
            stage=stage,
            stack=stack,
        )
        if scored["avoid_hits"]:
            avoided_notes.append({"id": meta["id"], "avoid_when_matched": scored["avoid_hits"]})
            continue
        if scored["score"] <= 0:
            continue

        status = meta.get("status", "inbox")
        if status == "rejected":
            rejected_hits.append((scored["score"], meta, scored))
        elif status in ("adopted", "customized"):
            verified_hits.append((scored["score"], meta, scored))
        elif include_inbox or status in ("analyzed", "trialing"):
            candidate_hits.append((scored["score"], meta, scored))

    verified_hits.sort(key=lambda x: -x[0])
    candidate_hits.sort(key=lambda x: -x[0])
    rejected_hits.sort(key=lambda x: -x[0])

    def _format_rec(score: float, m: dict[str, Any], scored: dict[str, Any]) -> dict[str, Any]:
        v = m.get("active_variant", "upstream")
        sec = (m.get("security") or {}).get(v) or (m.get("security") or {}).get("upstream") or {}
        metrics = (m.get("metrics") or {}).get(v) or (m.get("metrics") or {}).get("upstream") or {}
        curation = m.get("curation") or {}
        return {
            "id": m["id"],
            "score": score,
            "pinned": bool(m.get("pinned", False)),
            "category": m.get("category"),
            "status": m.get("status"),
            "eval_level": m.get("eval_level", "L0"),
            "variant": v,
            "overall_rating": (m.get("rating") or {}).get("overall"),
            "risk_level": sec.get("risk_level", "low"),
            "metadata_tokens": metrics.get("metadata_tokens", 0),
            "summary": m.get("summary") or m.get("description", "")[:140],
            "caveats": m.get("caveats", []),
            "pairs_with": curation.get("pairs_with") or [],
            "conflicts_with": curation.get("conflicts_with") or [],
            "matched_terms": scored["matched_terms"],
        }

    top_verified = verified_hits[:top_n]
    top_candidates = candidate_hits[:top_n]

    # Bundle health check on the recommended set (fall back to top candidates if verified empty)
    bundle_metas = [m for _, m, _ in top_verified] or [m for _, m, _ in top_candidates[:3]]
    collisions = detect_collisions(
        bundle_metas,
        warn_threshold=float(bunker_cfg.get("collision_jaccard_warn", 0.25)),
        high_threshold=float(bunker_cfg.get("collision_jaccard_high", 0.45)),
    )
    budget = compute_budget(
        bundle_metas,
        single_desc_warn=int(bunker_cfg.get("single_description_token_warn", 150)),
        total_metadata_warn=int(bunker_cfg.get("profile_metadata_token_warn", 2500)),
    )
    cli_tools: set[str] = set()
    for m in bundle_metas:
        v = m.get("active_variant", "upstream")
        env = (m.get("environment") or {}).get(v) or (m.get("environment") or {}).get("upstream") or {}
        cli_tools.update(env.get("detected_cli_tools") or [])
    cli_status = check_local_cli_availability(sorted(cli_tools))

    # Surface declared pairs_with suggestions and conflicts_with warnings
    bundle_id_set = {m["id"] for m in bundle_metas}
    declared_conflicts: list[dict[str, str]] = []
    suggested_partners: list[dict[str, str]] = []
    for m in bundle_metas:
        cur = m.get("curation") or {}
        for c_id in cur.get("conflicts_with") or []:
            if c_id in bundle_id_set and m["id"] < c_id:
                declared_conflicts.append({"skill_a": m["id"], "skill_b": c_id})
        for p_id in cur.get("pairs_with") or []:
            if p_id not in bundle_id_set:
                suggested_partners.append({"from": m["id"], "partner": p_id})

    # Related comparisons
    involved_ids = {m["id"] for _, m, _ in (top_verified + top_candidates + rejected_hits[:3])}
    related_slugs: set[str] = set()
    for m in metas:
        if m["id"] in involved_ids:
            related_slugs.update((m.get("curation") or {}).get("compared_in") or [])
    all_comps = {c["slug"]: c for c in load_comparisons(ws)}
    related_comparisons = [all_comps[s] for s in sorted(related_slugs) if s in all_comps]

    rejected_warnings = []
    for score, m, scored in rejected_hits[:5]:
        cur = m.get("curation") or {}
        rejected_warnings.append(
            {
                "id": m["id"],
                "rejection_reason": cur.get("rejection_reason", ""),
                "superseded_by": cur.get("superseded_by"),
                "matched_terms": scored["matched_terms"],
            }
        )

    return {
        "query": query,
        "alt_query": alt_query,
        "filters": {"stage": stage, "stack": stack},
        "recommended": [_format_rec(s, m, sc) for s, m, sc in top_verified],
        "vault_candidates": [_format_rec(s, m, sc) for s, m, sc in top_candidates],
        "rejected_warnings": rejected_warnings,
        "excluded_by_avoid_when": avoided_notes,
        "related_comparisons": related_comparisons,
        "bundle_health": {
            "checked_skills": [m["id"] for m in bundle_metas],
            "budget": budget,
            "collisions": collisions,
            "declared_conflicts": declared_conflicts,
            "suggested_partners": suggested_partners,
            "missing_cli_tools": cli_status["missing"],
        },
        "gap_hint": (
            "No adopted/customized skills matched this query yet; consider trialing vault_candidates or searching external sources (`npx skills find` / GitHub)."
            if not top_verified
            else None
        ),
    }
