"""Standalone AI-powered analysis, fast triage, multi-skill comparison, and scenario recommendation service."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..fs_utils import atomic_write_json, atomic_write_text, iter_skill_files, read_json
from ..llm_client import (
    LLM_PRESETS,
    chat_completion,
    extract_json_object,
    load_llm_config,
    mask_api_key,
    save_llm_config,
)
from ..models import SkillBunkerError, VALID_SKILL_TYPES, VALID_STAGES, now_iso
from ..paths import WorkspacePaths
from ..templates import default_categories_config
from .compare_service import compare_skills
from .index_service import load_all_metas, rebuild_index
from .library_service import _load_meta_or_raise, export_catalog_brief, update_meta
from .recommend_service import recommend_for_scenario


def llm_show_config(ws: WorkspacePaths) -> dict[str, Any]:
    cfg = load_llm_config(ws)
    return {
        "configured": cfg["configured"],
        "base_url": cfg["base_url"],
        "model": cfg["model"],
        "api_key_masked": mask_api_key(cfg["api_key"]),
        "timeout": cfg["timeout"],
        "temperature": cfg["temperature"],
        "config_path": cfg["config_path"],
        "available_presets": LLM_PRESETS,
    }


def llm_configure(
    ws: WorkspacePaths,
    *,
    preset: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    timeout: int | None = None,
    temperature: float | None = None,
) -> dict[str, Any]:
    return save_llm_config(
        ws,
        preset=preset,
        base_url=base_url,
        api_key=api_key,
        model=model,
        timeout=timeout,
        temperature=temperature,
    )


def llm_test_connection(ws: WorkspacePaths) -> dict[str, Any]:
    resp = chat_completion(
        ws,
        [
            {"role": "system", "content": "You are a connectivity check. Reply with exactly: OK"},
            {"role": "user", "content": "ping"},
        ],
        temperature=0.0,
        max_tokens=16,
    )
    return {
        "ok": True,
        "model": resp["model"],
        "reply": resp["content"],
        "usage": resp["usage"],
    }


def _load_valid_categories(ws: WorkspacePaths) -> list[str]:
    cfg = read_json(ws.categories_config, default_categories_config()) or default_categories_config()
    return [c["id"] for c in cfg.get("categories", []) if c.get("id")]


def _read_skill_excerpt(skill_dir: Path, max_chars: int = 9000) -> str:
    parts: list[str] = []
    total = 0
    skill_md = skill_dir / "SKILL.md"
    if skill_md.is_file():
        txt = skill_md.read_text(encoding="utf-8", errors="replace")[:6000]
        parts.append(f"=== SKILL.md ===\n{txt}")
        total += len(txt)

    other_files = [p for p in iter_skill_files(skill_dir) if p.name != "SKILL.md"]
    if other_files:
        parts.append("=== Other Files ===\n" + "\n".join(p.relative_to(skill_dir).as_posix() for p in other_files[:40]))
    for p in other_files[:5]:
        if total >= max_chars:
            break
        if p.suffix.lower() in (".md", ".py", ".sh", ".ps1", ".js", ".ts", ".json"):
            chunk = p.read_text(encoding="utf-8", errors="replace")[:1200]
            parts.append(f"=== {p.relative_to(skill_dir).as_posix()} ===\n{chunk}")
            total += len(chunk)
    return "\n\n".join(parts)


def ai_analyze_skill(
    ws: WorkspacePaths,
    skill_id: str,
    *,
    variant: str | None = None,
    apply: bool = True,
) -> dict[str, Any]:
    """Use configured standalone LLM to analyze a skill, write analysis.md + eval_cases.json, and update meta.json."""
    meta = _load_meta_or_raise(ws, skill_id)
    v = variant or meta.get("active_variant", "upstream")
    vdir = ws.skill_variant_dir(skill_id, v)
    if not vdir.exists():
        raise SkillBunkerError(f"Variant `{v}` does not exist for `{skill_id}`.")

    valid_cats = _load_valid_categories(ws)
    excerpt = _read_skill_excerpt(vdir)
    sec = (meta.get("security") or {}).get(v) or {}
    env = (meta.get("environment") or {}).get(v) or {}

    system_prompt = (
        "You are an expert AI Agent Skill researcher writing for everyday Chinese users (both developers and non-technical users). "
        "Write in natural, plain, spoken Chinese — strictly avoid stiff bureaucratic jargon or literal English translations!\n"
        "Return ONLY a single valid JSON object with these keys:\n"
        "- summary (string, 15-28 Chinese chars, conversational 'what it does for you' pitch like recommending to a friend)\n"
        "- category (string, MUST be one of the provided category IDs)\n"
        "- tags (list of 3-6 concise lowercase strings)\n"
        "- use_when (list of 2-3 short plain Chinese phrases, <=12 chars each, e.g. '写周报', '整理会议纪要')\n"
        "- avoid_when (list of 1-2 short plain Chinese phrases, <=12 chars each)\n"
        "- tech_stack (list of lowercase tools/tech names, empty list if general)\n"
        "- workflow_stage (list chosen ONLY from allowed stages)\n"
        "- skill_type (one of: guidelines, workflow, tool-wrapper, template, audit)\n"
        "- caveats (list of 0-2 plain-Chinese one-line warnings/limitations; if original skill is English and likely to reply in English or miss Chinese triggers, explicitly mention it here!)\n"
        "- should_trigger (list of 4 realistic user prompts mixing pure Chinese + Chinese-English/English phrasings to test cross-lingual triggering)\n"
        "- should_not_trigger (list of 3 realistic near-miss prompts that should NOT trigger this skill)\n"
        "- task_prompts (list of 1-2 objects: {name, prompt, expected_signals: [...]})\n"
        "- analysis_markdown (string: concise, friendly plain-Chinese notes covering strengths, weaknesses, Chinese usability/output-language tendency, and how to try it)"
    )

    user_prompt = (
        f"Skill ID: {skill_id}\n"
        f"Allowed categories: {json.dumps(valid_cats, ensure_ascii=False)}\n"
        f"Allowed workflow_stage: {json.dumps(list(VALID_STAGES))}\n"
        f"Security audit summary: risk={sec.get('risk_level', 'low')}, findings={sec.get('findings_count', 0)}\n"
        f"Environment summary: {json.dumps(env, ensure_ascii=False)}\n\n"
        f"{excerpt}"
    )

    resp = chat_completion(ws, [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}])
    parsed = extract_json_object(resp["content"])

    chosen_cat = parsed.get("category") if parsed.get("category") in valid_cats else meta.get("category", "other/uncategorized")
    stages = [s for s in (parsed.get("workflow_stage") or []) if s in VALID_STAGES]
    skill_type = parsed.get("skill_type") if parsed.get("skill_type") in VALID_SKILL_TYPES else ""

    if apply:
        update_meta(
            ws,
            skill_id,
            summary=str(parsed.get("summary", "")).strip() or None,
            category=chosen_cat,
            tags=list(parsed.get("tags") or []),
            status="analyzed" if meta.get("status") == "inbox" else None,
            eval_level="L1" if meta.get("eval_level", "L0") == "L0" else None,
            applicability={
                "use_when": list(parsed.get("use_when") or []),
                "avoid_when": list(parsed.get("avoid_when") or []),
                "tech_stack": list(parsed.get("tech_stack") or []),
                "workflow_stage": stages,
                "skill_type": skill_type,
            },
            caveats=list(parsed.get("caveats") or []),
        )

        reports_dir = ws.skill_reports_dir(skill_id)
        reports_dir.mkdir(parents=True, exist_ok=True)
        eval_cases = {
            "skill_id": skill_id,
            "should_trigger": list(parsed.get("should_trigger") or []),
            "should_not_trigger": list(parsed.get("should_not_trigger") or []),
            "task_prompts": list(parsed.get("task_prompts") or []),
        }
        atomic_write_json(reports_dir / "eval_cases.json", eval_cases)

        analysis_md = (
            f"# 静态调研分析：`{skill_id}`（AI 自动拆解）\n\n"
            f"> 生成时间：{now_iso()} | 模型：`{resp['model']}` | 分类：`{chosen_cat}` | 风险：`{sec.get('risk_level', 'low')}`\n\n"
            f"## 1. 一句话定位\n- {parsed.get('summary', '')}\n\n"
            f"## 2. 适用场景与不适用边界\n"
            + "\n".join(f"- ✅ 适用：{x}" for x in (parsed.get("use_when") or []))
            + "\n"
            + "\n".join(f"- ❌ 避免：{x}" for x in (parsed.get("avoid_when") or []))
            + "\n\n## 3. 触发正反例（已同步写入 `eval_cases.json`）\n"
            + "\n".join(f"- [正例] {x}" for x in eval_cases["should_trigger"])
            + "\n"
            + "\n".join(f"- [反例] {x}" for x in eval_cases["should_not_trigger"])
            + "\n\n## 4. 深度拆解与试用建议\n"
            + str(parsed.get("analysis_markdown", "")).strip()
            + "\n"
        )
        atomic_write_text(reports_dir / "analysis.md", analysis_md)
        rebuild_index(ws)

    return {
        "id": skill_id,
        "model": resp["model"],
        "applied": apply,
        "category": chosen_cat,
        "summary": parsed.get("summary", ""),
        "analysis": parsed,
    }


def ai_triage_inbox(
    ws: WorkspacePaths,
    *,
    limit: int = 20,
    apply: bool = True,
    auto_reject: bool = False,
) -> dict[str, Any]:
    """Fast-triage inbox skills in batch via standalone LLM (80/20 filter)."""
    inbox = [m for m in load_all_metas(ws) if m.get("status") == "inbox"][:limit]
    if not inbox:
        return {"processed_count": 0, "results": []}

    valid_cats = _load_valid_categories(ws)
    compact = []
    for m in inbox:
        v = m.get("active_variant", "upstream")
        sec = (m.get("security") or {}).get(v) or {}
        metrics = (m.get("metrics") or {}).get(v) or {}
        compact.append(
            {
                "id": m["id"],
                "description": m.get("description", "")[:400],
                "risk_level": sec.get("risk_level", "low"),
                "tokens": metrics.get("total_bundle_tokens", 0),
                "has_scripts": metrics.get("has_scripts", False),
            }
        )

    system_prompt = (
        "Perform fast 80/20 triage on these inbox AI Agent Skills using plain, natural spoken Chinese (no stiff jargon). "
        "Return ONLY a JSON object: {\"items\": [{\"id\": ..., \"summary\": \"15-25字大白话能帮你干嘛\", \"category\": \"...\", "
        "\"verdict\": \"worth_trying\" | \"reject\", \"reason\": \"简短大白话原因\"}]}. "
        f"Category MUST be chosen from: {json.dumps(valid_cats, ensure_ascii=False)}"
    )
    resp = chat_completion(
        ws,
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(compact, ensure_ascii=False)},
        ],
    )
    parsed = extract_json_object(resp["content"])
    items = parsed.get("items") or []

    results = []
    for item in items:
        sid = item.get("id")
        if not sid or not ws.skill_meta(sid).is_file():
            continue
        cat = item.get("category") if item.get("category") in valid_cats else None
        verdict = item.get("verdict", "worth_trying")
        if apply:
            new_status = "rejected" if (auto_reject and verdict == "reject") else None
            update_meta(
                ws,
                sid,
                summary=str(item.get("summary", "")).strip() or None,
                category=cat,
                status=new_status,
                notes=f"[AI Triage: {verdict}] {item.get('reason', '')}".strip(),
            )
        results.append(item)

    return {"model": resp["model"], "processed_count": len(results), "applied": apply, "results": results}


def ai_compare_skills(
    ws: WorkspacePaths,
    skill_ids: list[str],
    *,
    save_slug: str | None = None,
    title: str | None = None,
) -> dict[str, Any]:
    """Run structured pre-comparison + standalone LLM deep head-to-head comparison and recommendation."""
    base = compare_skills(ws, skill_ids, save_slug=save_slug, title=title)
    snippets = []
    for sid in base["skills"]:
        m = _load_meta_or_raise(ws, sid)
        v = m.get("active_variant", "upstream")
        vdir = ws.skill_variant_dir(sid, v)
        snippets.append(f"### Skill `{sid}` (status={m.get('status')}, eval={m.get('eval_level')})\n{_read_skill_excerpt(vdir, max_chars=2500)}")

    system_prompt = (
        "You are comparing multiple AI Agent Skills head-to-head. "
        "Output a clear Chinese Markdown report containing:\n"
        "1. 细分能力子项对照表（强/中/弱/无）\n"
        "2. 核心相似点与关键差异\n"
        "3. 各自最佳适用场景\n"
        "4. 关系判定（明确选择 strict_dominance / complementary / merge_recommended 之一）与具体择优/融合行动建议。"
    )
    user_prompt = (
        f"Structured metrics:\n{json.dumps(base['rows'], ensure_ascii=False)}\n\n"
        f"Common terms: {base['common_terms']}\nUnique terms: {base['unique_terms']}\n\n"
        + "\n\n".join(snippets)
    )
    resp = chat_completion(ws, [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}])

    if base.get("saved_file"):
        path = Path(base["saved_file"])
        existing = path.read_text(encoding="utf-8", errors="replace")
        updated = existing + f"\n\n---\n\n## AI 深度横评与择优建议（模型：`{resp['model']}`）\n\n{resp['content']}\n"
        atomic_write_text(path, updated)

    return {
        **base,
        "model": resp["model"],
        "ai_report_markdown": resp["content"],
    }


def ai_recommend(ws: WorkspacePaths, query: str, *, top_n: int = 5) -> dict[str, Any]:
    """Use full-vault catalog-brief + standalone LLM to perform cross-lingual multi-slot scenario recommendation."""
    brief = export_catalog_brief(ws, include_rejected=False)
    alt_query: str | None = None
    # When vault is large or mixed-language, translate/expand search keywords to the other language for fair offline prefilter
    if brief["skill_count"] > 0:
        try:
            q_resp = chat_completion(
                ws,
                [
                    {
                        "role": "system",
                        "content": (
                            "Extract 5-8 concise search keywords in the OTHER language (Chinese->English or English->Chinese) "
                            "for matching AI Agent Skills. Output ONLY space-separated keywords, nothing else."
                        ),
                    },
                    {"role": "user", "content": query[:600]},
                ],
                temperature=0.0,
                max_tokens=64,
            )
            alt_query = str(q_resp.get("content", "")).strip() or None
        except Exception:
            alt_query = None
    offline = recommend_for_scenario(ws, query, alt_query=alt_query, top_n=top_n)

    system_prompt = (
        "You are the skill-bunker Scenario Recommender. The user may EITHER paste a complete, detailed task prompt "
        "OR describe a new/existing project's domain, business purpose, and long-term goals asking which skill(s) fit it. "
        "NEVER execute the pasted task itself — strictly analyze it as a requirement.\n"
        "Given the input and their private curated skill vault digest:\n"
        "1. Identify whether this is a one-off task prompt or a long-term project/domain setup. Decompose into 2-5 capability slots "
        "(for a project/domain, separate 'Always-On Core' vs 'On-Demand Stage' slots to protect context budget).\n"
        "2. For each slot, pick the best skill(s) from the private vault (strictly respect avoid_when, prioritize L3 > L2 > L1 > L0, "
        "always mention eval_level and caveats). If a slot needs no extra skill beyond a base LLM, explicitly say so.\n"
        "3. Warn about any relevant rejected_pitfalls and point to superseded_by alternatives.\n"
        "4. Clearly state any missing capability gaps not covered by the vault and suggest search keywords for skills.sh / GitHub.\n"
        "5. Provide ready-to-run `skill-bunker deploy` / `deploy-profile` commands (suggesting a Profile name for long-term projects and `--local-only` for team repos).\n"
        "Respond concisely in Chinese Markdown."
    )
    user_prompt = (
        f"User requirement: {query}\n\n"
        f"Private vault brief:\n{json.dumps(brief, ensure_ascii=False)}\n\n"
        f"Offline health/prefilter reference:\n{json.dumps({'bundle_health': offline['bundle_health'], 'related_comparisons': offline['related_comparisons']}, ensure_ascii=False)}"
    )
    resp = chat_completion(ws, [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}])

    return {
        "query": query,
        "model": resp["model"],
        "recommendation_markdown": resp["content"],
        "offline_reference": offline,
    }
