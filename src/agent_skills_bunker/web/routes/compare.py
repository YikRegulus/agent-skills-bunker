"""Compare, comparisons CRUD, supersede, and scenario recommendation routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from ...services.compare_service import compare_skills, list_comparisons, supersede_skill
from ...services.editor_service import read_comparison_file, write_comparison_file
from ...services.governance_service import record_audit_event
from ...services.recommend_service import recommend_for_scenario
from ..schemas import CompareRequest, RecommendRequest, ReportSaveRequest, SupersedeRequest
from ..security import AdminDep, IdentityDep, get_ws as _ws

router = APIRouter(prefix="/api/v1", tags=["compare"])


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
