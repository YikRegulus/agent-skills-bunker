"""3-tier token budgeting, bilingual tokenization, trigger collision radar, and overlap metrics."""

from __future__ import annotations

import math
from pathlib import Path
import re
from typing import Any

from .frontmatter import parse_skill_md
from .fs_utils import is_probably_text_file, iter_skill_files

EN_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for",
    "from", "has", "have", "help", "helps", "how", "if", "in", "into", "is", "it",
    "its", "may", "more", "not", "of", "on", "or", "our", "out", "should", "skill",
    "skills", "such", "task", "tasks", "that", "the", "their", "them", "then", "this",
    "to", "use", "used", "user", "users", "using", "via", "want", "wants", "when",
    "where", "which", "who", "will", "with", "work", "working", "you", "your",
}

ZH_STOPWORDS = {
    "用于", "使用", "可以", "进行", "或者", "以及", "一个", "这个", "那个", "需要",
    "帮助", "用户", "相关", "处理", "支持", "实现", "功能", "工具", "技能", "时候",
    "我们", "你的", "我的", "如果", "通过", "基于", "提供", "包括", "适合",
}


def estimate_tokens(text: str) -> int:
    """Estimate token count for mixed English/CJK text without external tokenizers."""
    if not text:
        return 0
    cjk_chars = len(re.findall(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]", text))
    other_chars = max(0, len(text) - cjk_chars)
    return int(math.ceil(cjk_chars / 1.5 + other_chars / 4.0))


def compute_variant_metrics(skill_dir: Path) -> dict[str, Any]:
    """Compute 3-tier token metrics (metadata / SKILL.md / total bundle) and structural flags."""
    files = iter_skill_files(skill_dir)
    skill_md_path = skill_dir / "SKILL.md"

    skill_md_bytes = 0
    metadata_tokens = 0
    skill_md_tokens = 0
    if skill_md_path.is_file():
        raw_bytes = skill_md_path.read_bytes()
        skill_md_bytes = len(raw_bytes)
        fm = parse_skill_md(skill_md_path)
        metadata_tokens = estimate_tokens(f"{fm.name}\n{fm.description}")
        skill_md_tokens = estimate_tokens(fm.raw_text)

    total_bundle_tokens = 0
    has_scripts = False
    has_references = False
    for fpath in files:
        rel_parts = fpath.relative_to(skill_dir).parts
        if rel_parts and rel_parts[0].lower() == "scripts":
            has_scripts = True
        if rel_parts and rel_parts[0].lower() in ("references", "docs", "resources", "examples"):
            has_references = True
        if is_probably_text_file(fpath):
            try:
                total_bundle_tokens += estimate_tokens(fpath.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                pass

    return {
        "skill_md_bytes": skill_md_bytes,
        "metadata_tokens": metadata_tokens,
        "skill_md_tokens": skill_md_tokens,
        "total_bundle_tokens": max(skill_md_tokens, total_bundle_tokens),
        "has_scripts": has_scripts,
        "has_references": has_references,
        "file_count": len(files),
    }


def extract_terms(text: str) -> set[str]:
    """Extract normalized English words and CJK bigrams for collision radar & retrieval."""
    if not text:
        return set()
    terms: set[str] = set()

    # English/alphanumeric tokens (preserve hyphenated tech names & split parts)
    for token in re.findall(r"[A-Za-z][A-Za-z0-9_+#.-]{1,}", text.lower()):
        cleaned = token.strip("._-")
        if len(cleaned) >= 2 and cleaned not in EN_STOPWORDS:
            terms.add(cleaned)
        if "-" in cleaned or "_" in cleaned or "." in cleaned:
            for part in re.split(r"[-_.]", cleaned):
                if len(part) >= 2 and part not in EN_STOPWORDS:
                    terms.add(part)

    # CJK contiguous spans -> bigrams (and singletons for 2-char phrases)
    for span in re.findall(r"[\u4e00-\u9fff]{2,}", text):
        if len(span) <= 4 and span not in ZH_STOPWORDS:
            terms.add(span)
        for idx in range(len(span) - 1):
            bg = span[idx : idx + 2]
            if bg not in ZH_STOPWORDS:
                terms.add(bg)

    return terms


def jaccard_similarity(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def score_text_overlap(query: str, document: str) -> float:
    """Bilingual recall-biased overlap score between a user prompt and a skill descriptor."""
    q_terms = extract_terms(query)
    d_terms = extract_terms(document)
    if not q_terms or not d_terms:
        return 0.0
    inter = len(q_terms & d_terms)
    if inter == 0:
        return 0.0
    recall = inter / len(q_terms)
    jac = inter / len(q_terms | d_terms)
    return 0.7 * recall + 0.3 * jac


def detect_collisions(
    skill_metas: list[dict[str, Any]],
    *,
    warn_threshold: float = 0.25,
    high_threshold: float = 0.45,
) -> list[dict[str, Any]]:
    """Detect pairwise trigger collisions using dual channels:

    - Channel A (`raw_description`): name + raw description (catches same-language direct trigger overlap)
    - Channel B (`normalized_intent`): summary + use_when + tags (catches cross-language ZH vs EN functional overlap)
    """
    prepared: list[tuple[str, set[str], set[str]]] = []
    for meta in skill_metas:
        sid = meta["id"]
        app = meta.get("applicability") or {}
        raw_text = f"{meta.get('name', '')} {meta.get('description', '')}"
        intent_text = " ".join(
            [
                meta.get("summary", ""),
                " ".join(app.get("use_when") or []),
                " ".join(meta.get("tags") or []),
            ]
        )
        prepared.append((sid, extract_terms(raw_text), extract_terms(intent_text)))

    collisions: list[dict[str, Any]] = []
    for i in range(len(prepared)):
        id_a, raw_a, intent_a = prepared[i]
        for j in range(i + 1, len(prepared)):
            id_b, raw_b, intent_b = prepared[j]
            sim_raw = jaccard_similarity(raw_a, raw_b)
            shared_raw = sorted(raw_a & raw_b)
            sim_intent = jaccard_similarity(intent_a, intent_b) if (intent_a and intent_b) else 0.0
            shared_intent = sorted(intent_a & intent_b) if (intent_a and intent_b) else []

            raw_hit = sim_raw >= warn_threshold or (len(shared_raw) >= 5 and sim_raw >= warn_threshold * 0.7)
            intent_hit = sim_intent >= warn_threshold or (len(shared_intent) >= 4 and sim_intent >= warn_threshold * 0.7)

            if raw_hit or intent_hit:
                score = max(sim_raw, sim_intent)
                if raw_hit and intent_hit:
                    channel = "both"
                    shared = sorted(set(shared_raw) | set(shared_intent))
                elif intent_hit:
                    channel = "normalized_intent"
                    shared = shared_intent
                else:
                    channel = "raw_description"
                    shared = shared_raw
                severity = "high" if score >= high_threshold else "medium"
                collisions.append(
                    {
                        "skill_a": id_a,
                        "skill_b": id_b,
                        "similarity": round(score, 3),
                        "raw_similarity": round(sim_raw, 3),
                        "intent_similarity": round(sim_intent, 3),
                        "match_channel": channel,
                        "severity": severity,
                        "shared_terms": shared[:12],
                    }
                )

    collisions.sort(key=lambda item: (-item["similarity"], item["skill_a"], item["skill_b"]))
    return collisions


def compute_budget(
    skill_metas: list[dict[str, Any]],
    *,
    single_desc_warn: int = 150,
    total_metadata_warn: int = 2500,
) -> dict[str, Any]:
    """Compute aggregate token budget and warnings for a set of skills."""
    total_meta = 0
    total_skill_md = 0
    total_bundle = 0
    per_skill: list[dict[str, Any]] = []
    warnings: list[str] = []

    for meta in skill_metas:
        variant = meta.get("active_variant", "upstream")
        metrics_map = meta.get("metrics") or {}
        m = metrics_map.get(variant) or metrics_map.get("upstream") or metrics_map.get("custom") or {}
        m_tok = int(m.get("metadata_tokens", 0) or 0)
        s_tok = int(m.get("skill_md_tokens", 0) or 0)
        b_tok = int(m.get("total_bundle_tokens", 0) or 0)

        total_meta += m_tok
        total_skill_md += s_tok
        total_bundle += b_tok

        item = {
            "id": meta["id"],
            "variant": variant,
            "metadata_tokens": m_tok,
            "skill_md_tokens": s_tok,
            "total_bundle_tokens": b_tok,
        }
        per_skill.append(item)
        if m_tok > single_desc_warn:
            warnings.append(
                f"{meta['id']}: metadata description is ~{m_tok} tokens (threshold: {single_desc_warn}); consider tightening description."
            )

    if total_meta > total_metadata_warn:
        warnings.append(
            f"Combined always-on metadata is ~{total_meta} tokens across {len(skill_metas)} skills (threshold: {total_metadata_warn})."
        )

    per_skill.sort(key=lambda x: -x["metadata_tokens"])
    return {
        "skill_count": len(skill_metas),
        "total_metadata_tokens": total_meta,
        "total_skill_md_tokens": total_skill_md,
        "total_bundle_tokens": total_bundle,
        "thresholds": {
            "single_description_token_warn": single_desc_warn,
            "profile_metadata_token_warn": total_metadata_warn,
        },
        "warnings": warnings,
        "skills": per_skill,
    }
