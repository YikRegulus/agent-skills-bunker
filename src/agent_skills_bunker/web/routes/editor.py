"""Controlled file editor, 3-way diff, customization, report editor, and bilingual wrapper routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from ...paths import WorkspacePaths
from ...services.customize_service import customize_skill, diff_skill, mark_merged, reset_custom
from ...services.editor_service import (
    apply_bilingual_wrapper,
    list_skill_files,
    read_skill_file,
    read_report_file,
    write_custom_file,
    write_report_file,
)
from ...services.governance_service import record_audit_event
from ..schemas import BilingualWrapperRequest, DeleteConfirmRequest, FileSaveRequest, ReportSaveRequest
from ..security import AdminDep, IdentityDep

router = APIRouter(prefix="/api/v1/skills/{skill_id}", tags=["editor"])


def _ws(request: Request) -> WorkspacePaths:
    return request.app.state.workspace


@router.get("/files")
def get_files(skill_id: str, request: Request, _: IdentityDep, variant: str = "active") -> dict[str, Any]:
    return list_skill_files(_ws(request), skill_id, variant=variant)


@router.get("/file")
def get_file(skill_id: str, path: str, request: Request, _: IdentityDep, variant: str = "active") -> dict[str, Any]:
    return read_skill_file(_ws(request), skill_id, variant, path)


@router.put("/custom-file")
def put_custom_file(skill_id: str, body: FileSaveRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    return write_custom_file(_ws(request), skill_id, body.path, body.content, actor=identity.actor)


@router.get("/reports/{report_name}")
def get_report(skill_id: str, report_name: str, request: Request, _: IdentityDep) -> dict[str, Any]:
    return read_report_file(_ws(request), skill_id, report_name)


@router.put("/reports/{report_name}")
def put_report(
    skill_id: str, report_name: str, body: ReportSaveRequest, request: Request, identity: AdminDep
) -> dict[str, Any]:
    return write_report_file(_ws(request), skill_id, report_name, body.content, actor=identity.actor)


@router.post("/customize")
def fork_custom(skill_id: str, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = customize_skill(ws, skill_id)
    record_audit_event(ws, "skill.customize", actor=identity.actor, target=skill_id)
    return res


@router.get("/diff")
def get_diff(skill_id: str, request: Request, _: IdentityDep, mode: str = "upstream-custom") -> dict[str, Any]:
    return diff_skill(_ws(request), skill_id, mode=mode)


@router.post("/mark-merged")
def post_mark_merged(skill_id: str, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = mark_merged(ws, skill_id)
    record_audit_event(ws, "skill.mark_merged", actor=identity.actor, target=skill_id)
    return res


@router.post("/reset-custom")
def post_reset_custom(
    skill_id: str, body: DeleteConfirmRequest, request: Request, identity: AdminDep
) -> dict[str, Any]:
    ws = _ws(request)
    res = reset_custom(ws, skill_id, confirm_name=body.confirm_name)
    if not res.get("dry_run"):
        record_audit_event(ws, "skill.reset_custom", actor=identity.actor, target=skill_id)
    return res


@router.post("/bilingual-wrapper")
def post_bilingual_wrapper(
    skill_id: str, body: BilingualWrapperRequest, request: Request, identity: AdminDep
) -> dict[str, Any]:
    return apply_bilingual_wrapper(
        _ws(request),
        skill_id,
        zh_keywords=body.zh_keywords,
        language_rule=body.language_rule,
        apply=body.apply,
        actor=identity.actor,
    )
