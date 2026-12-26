"""Skills CRUD, governance, security audit/review, activation, and deletion routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse

from ...fs_utils import read_json
from ...services.activate_service import activate_skill, deactivate_skill, list_active
from ...services.governance_service import (
    evaluate_skill_policy,
    record_audit_event,
    update_governance,
)
from ...services.index_service import rebuild_index
from ...services.library_service import (
    audit_skill,
    check_updates,
    get_skill_detail,
    list_skills,
    review_risk,
    update_meta,
    update_upstream,
)
from ...services.trash_service import delete_skill
from ..schemas import (
    ActivateRequest,
    DeleteConfirmRequest,
    GovernancePatchRequest,
    RiskReviewRequest,
    SkillMetaPatchRequest,
)
from ..security import AdminDep, IdentityDep, get_ws as _ws

router = APIRouter(prefix="/api/v1", tags=["skills"])


@router.get("/skills")
def get_skills(
    request: Request,
    _: IdentityDep,
    category: str | None = None,
    status: str | None = None,
    tag: str | None = None,
    risk: str | None = None,
    eval_level: str | None = None,
    q: str | None = None,
) -> dict[str, Any]:
    ws = _ws(request)
    if not ws.catalog_json.is_file():
        rebuild_index(ws)
    catalog = read_json(ws.catalog_json, {"skills": []}) or {"skills": []}
    items = list_skills(
        ws,
        category=category,
        status=status,
        tag=tag,
        risk=risk,
        eval_level=eval_level,
        query=q,
    )
    active_ids = {a["id"] for a in list_active(ws)["active"]}
    by_id = {s["id"]: s for s in catalog.get("skills", [])}
    enriched = []
    for m in items:
        cat_item = by_id.get(m["id"], {})
        enriched.append(
            {
                **m,
                "is_active": m["id"] in active_ids,
                "deployed_targets": cat_item.get("deployed_targets", []),
                "category_label": cat_item.get("category_label", m.get("category", "")),
            }
        )
    return {"count": len(enriched), "skills": enriched}


@router.get("/active")
def get_active(request: Request, _: IdentityDep) -> dict[str, Any]:
    return list_active(_ws(request))


@router.post("/active/deactivate-all")
def deactivate_all(request: Request, identity: AdminDep) -> dict[str, Any]:
    return deactivate_skill(_ws(request), all_skills=True, actor=identity.actor)


@router.get("/skills/{skill_id}")
def skill_detail(skill_id: str, request: Request, _: IdentityDep) -> dict[str, Any]:
    ws = _ws(request)
    detail = get_skill_detail(ws, skill_id)
    pol = evaluate_skill_policy(ws, detail["meta"])
    active_ids = {a["id"] for a in list_active(ws)["active"]}
    return {**detail, "is_active": skill_id in active_ids, "policy": pol}


@router.patch("/skills/{skill_id}")
def patch_skill_meta(skill_id: str, body: SkillMetaPatchRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = update_meta(
        ws,
        skill_id,
        summary=body.summary,
        category=body.category,
        tags=body.tags,
        status=body.status,
        eval_level=body.eval_level,
        pinned=body.pinned,
        pairs_with=body.pairs_with,
        conflicts_with=body.conflicts_with,
        rating=body.rating,
        applicability=body.applicability,
        caveats=body.caveats,
        notes=body.notes,
        active_variant=body.active_variant,
    )
    record_audit_event(ws, "skill.update_meta", actor=identity.actor, target=skill_id)
    return res


@router.patch("/skills/{skill_id}/governance")
def patch_skill_governance(
    skill_id: str, body: GovernancePatchRequest, request: Request, identity: AdminDep
) -> dict[str, Any]:
    return update_governance(
        _ws(request),
        skill_id,
        owner=body.owner,
        department=body.department,
        roles=body.roles,
        approval_status=body.approval_status,
        reviewer=identity.actor,
        review_note=body.review_note,
        actor=identity.actor,
    )


@router.post("/skills/{skill_id}/audit")
def run_audit(
    skill_id: str,
    request: Request,
    _: AdminDep,
    variant: str | None = None,
) -> dict[str, Any]:
    return audit_skill(_ws(request), skill_id, variant=variant)


@router.post("/skills/{skill_id}/risk-review")
def submit_risk_review(
    skill_id: str, body: RiskReviewRequest, request: Request, identity: AdminDep
) -> dict[str, Any]:
    return review_risk(_ws(request), skill_id, approved=body.approved, note=body.note, reviewer=identity.actor)


@router.post("/skills/{skill_id}/activate")
def activate(skill_id: str, body: ActivateRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    return activate_skill(
        _ws(request),
        skill_id,
        variant=body.variant,
        mode=body.mode,
        allow_high_risk=body.allow_high_risk,
        actor=identity.actor,
    )


@router.post("/skills/{skill_id}/deactivate")
def deactivate(skill_id: str, request: Request, identity: AdminDep) -> dict[str, Any]:
    return deactivate_skill(_ws(request), skill_id, actor=identity.actor)


@router.post("/skills/{skill_id}/delete")
def delete_skill_route(
    skill_id: str, body: DeleteConfirmRequest, request: Request, identity: AdminDep
) -> dict[str, Any]:
    return delete_skill(
        _ws(request),
        skill_id,
        confirm_name=body.confirm_name,
        force_unlock=body.force_unlock,
        purge=body.purge,
        actor=identity.actor,
    )


@router.post("/skills/check-updates")
def check_updates_all(
    request: Request,
    _: AdminDep,
    sync: bool = Query(default=False),
) -> Any:
    ws = _ws(request)
    if sync:
        return check_updates(ws)
    job = request.app.state.jobs.submit("check_updates", "检查全库上游更新", lambda: check_updates(ws))
    return JSONResponse(status_code=202, content=job.to_dict())


@router.post("/skills/{skill_id}/update")
def update_skill_route(skill_id: str, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = update_upstream(ws, skill_id)
    record_audit_event(ws, "skill.update_upstream", actor=identity.actor, target=skill_id)
    return res
