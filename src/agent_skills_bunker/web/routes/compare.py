"""Compare, comparisons CRUD, supersede, scenario recommendation, and optional standalone AI routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse

from ...paths import WorkspacePaths
from ...services.ai_service import ai_analyze_skill, ai_compare_skills, ai_recommend, ai_triage_inbox
from ...services.compare_service import compare_skills, list_comparisons, supersede_skill
from ...services.editor_service import read_comparison_file, write_comparison_file
from ...services.governance_service import record_audit_event
from ...services.recommend_service import recommend_for_scenario
from ..schemas import CompareRequest, RecommendRequest, ReportSaveRequest, SupersedeRequest
from ..security import AdminDep, IdentityDep

router = APIRouter(prefix="/api/v1", tags=["compare"])


def _ws(request: Request) -> WorkspacePaths:
    return request.app.state.workspace


@router.post("/compare")
def post_compare(body: CompareRequest, request: Request, _: IdentityDep) -> dict[str, Any]:
    return compare_skills(_ws(request), body.skill_ids, save_slug=body.save_slug, title=body.title)


@router.get("/comparisons")
def get_comparisons(request: Request, _: IdentityDep) -> dict[str, Any]:
    items = list_comparisons(_ws(request))
    return {"count": len(items), "comparisons": items}


@router.get("/comparisons/{slug}")
def get_comparison(slug: str, request: Request, _: IdentityDep) -> dict[str, Any]:
    return read_comparison_file(_ws(request), slug)


@router.put("/comparisons/{slug}")
def put_comparison(slug: str, body: ReportSaveRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    return write_comparison_file(_ws(request), slug, body.content, actor=identity.actor)


@router.post("/supersede")
def post_supersede(body: SupersedeRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = supersede_skill(ws, body.old_id, body.winner_id, reason=body.reason, comparison_slug=body.comparison_slug)
    record_audit_event(ws, "skill.supersede", actor=identity.actor, target=f"{body.old_id}->{body.winner_id}")
    return res


@router.post("/recommend")
def post_recommend(body: RecommendRequest, request: Request, _: IdentityDep) -> dict[str, Any]:
    return recommend_for_scenario(
        _ws(request),
        body.query,
        alt_query=body.alt_query,
        top_n=body.top_n,
        stage=body.stage,
        stack=body.stack,
        include_inbox=body.include_inbox,
    )


@router.post("/ai/analyze/{skill_id}")
def post_ai_analyze(skill_id: str, request: Request, _: AdminDep, sync: bool = Query(default=False)) -> Any:
    ws = _ws(request)
    if sync:
        return ai_analyze_skill(ws, skill_id)
    job = request.app.state.jobs.submit("ai_analyze", f"AI 拆解: {skill_id}", lambda: ai_analyze_skill(ws, skill_id))
    return JSONResponse(status_code=202, content=job.to_dict())


@router.post("/ai/triage")
def post_ai_triage(
    request: Request,
    _: AdminDep,
    limit: int = 20,
    auto_reject: bool = False,
    sync: bool = Query(default=False),
) -> Any:
    ws = _ws(request)
    if sync:
        return ai_triage_inbox(ws, limit=limit, auto_reject=auto_reject)
    job = request.app.state.jobs.submit("ai_triage", "AI 快筛 Inbox", lambda: ai_triage_inbox(ws, limit=limit, auto_reject=auto_reject))
    return JSONResponse(status_code=202, content=job.to_dict())


@router.post("/ai/compare")
def post_ai_compare(body: CompareRequest, request: Request, _: AdminDep, sync: bool = Query(default=False)) -> Any:
    ws = _ws(request)
    if sync:
        return ai_compare_skills(ws, body.skill_ids, save_slug=body.save_slug, title=body.title)
    job = request.app.state.jobs.submit("ai_compare", f"AI 横评: {', '.join(body.skill_ids)}", lambda: ai_compare_skills(ws, body.skill_ids, save_slug=body.save_slug, title=body.title))
    return JSONResponse(status_code=202, content=job.to_dict())


@router.post("/ai/recommend")
def post_ai_recommend(body: RecommendRequest, request: Request, _: IdentityDep, sync: bool = Query(default=False)) -> Any:
    ws = _ws(request)
    if sync:
        return ai_recommend(ws, body.query, top_n=body.top_n)
    job = request.app.state.jobs.submit("ai_recommend", "AI 场景推荐", lambda: ai_recommend(ws, body.query, top_n=body.top_n))
    return JSONResponse(status_code=202, content=job.to_dict())
