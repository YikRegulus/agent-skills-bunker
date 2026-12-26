"""Profiles, targets, project scanning, deploy/sync/undeploy/installed/pull-back, and pack sharing routes."""

from __future__ import annotations

from pathlib import Path
import tempfile
from typing import Any

from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import FileResponse

from ...paths import WorkspacePaths
from ...services.deploy_service import (
    check_deployments,
    deploy_profile,
    deploy_skill,
    list_installed,
    pull_back,
    scan_project,
    sync_deployments,
    target_add,
    target_add_project,
    target_init,
    target_list,
    undeploy_skill,
)
from ...services.governance_service import record_audit_event
from ...services.profile_service import (
    check_profile,
    create_profile,
    delete_profile,
    edit_profile,
    export_curated,
    init_enterprise_profiles,
    list_profiles,
    pack_export,
    pack_import,
)
from ..schemas import (
    DeleteConfirmRequest,
    DeployProfileRequest,
    DeployRequest,
    PackExportRequest,
    ProfileCreateRequest,
    ProfileEditRequest,
    PullBackRequest,
    ScanProjectRequest,
    TargetAddProjectRequest,
    TargetAddRequest,
    UndeployRequest,
)
from ..security import AdminDep, IdentityDep

router = APIRouter(prefix="/api/v1", tags=["deploy"])


def _ws(request: Request) -> WorkspacePaths:
    return request.app.state.workspace


@router.get("/profiles")
def get_profiles(request: Request, _: IdentityDep) -> dict[str, Any]:
    items = list_profiles(_ws(request))
    return {"count": len(items), "profiles": items}


@router.post("/profiles")
def post_profile(body: ProfileCreateRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = create_profile(
        ws,
        body.name,
        description=body.description,
        include=body.include,
        exclude=body.exclude,
        statuses=body.statuses,
        categories=body.categories,
        tags=body.tags,
        variant_preference=body.variant_preference,
        overwrite=body.overwrite,
    )
    record_audit_event(ws, "profile.create", actor=identity.actor, target=res["name"])
    return res


@router.post("/profiles/init-enterprise")
def post_init_enterprise_profiles(request: Request, identity: AdminDep, overwrite: bool = False) -> dict[str, Any]:
    ws = _ws(request)
    res = init_enterprise_profiles(ws, overwrite=overwrite)
    record_audit_event(ws, "profile.init_enterprise", actor=identity.actor, target="*", details=res)
    return res


@router.patch("/profiles/{name}")
def patch_profile(name: str, body: ProfileEditRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = edit_profile(
        ws,
        name,
        description=body.description,
        add_skills=body.add_skills,
        remove_skills=body.remove_skills,
        exclude_skills=body.exclude_skills,
        statuses=body.statuses,
        categories=body.categories,
        tags=body.tags,
        variant_preference=body.variant_preference,
    )
    record_audit_event(ws, "profile.edit", actor=identity.actor, target=name)
    return res


@router.post("/profiles/{name}/delete")
def post_delete_profile(name: str, body: DeleteConfirmRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = delete_profile(ws, name, confirm_name=body.confirm_name, force_builtin=body.force_unlock)
    if not res.get("dry_run"):
        record_audit_event(ws, "profile.delete", actor=identity.actor, target=name)
    return res


@router.get("/profiles/{name}/check")
def get_profile_check(name: str, request: Request, _: IdentityDep) -> dict[str, Any]:
    return check_profile(_ws(request), name)


@router.get("/targets")
def get_targets(request: Request, _: IdentityDep) -> dict[str, Any]:
    items = target_list(_ws(request))
    return {"count": len(items), "targets": items}


@router.post("/targets/init")
def post_targets_init(request: Request, _: AdminDep) -> dict[str, Any]:
    return target_init(_ws(request))


@router.post("/targets")
def post_target_add(body: TargetAddRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = target_add(ws, body.alias, body.paths, mode=body.mode, scope=body.scope, description=body.description)
    record_audit_event(ws, "target.add", actor=identity.actor, target=body.alias)
    return res


@router.post("/targets/project")
def post_target_add_project(body: TargetAddProjectRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = target_add_project(
        ws,
        body.alias,
        body.project_dir,
        ides=body.ides,
        mode=body.mode,
        description=body.description,
    )
    record_audit_event(ws, "target.add_project", actor=identity.actor, target=body.alias)
    return res


@router.post("/scan-project")
def post_scan_project(body: ScanProjectRequest, _: IdentityDep) -> dict[str, Any]:
    return scan_project(body.project_dir)


@router.post("/deploy")
def post_deploy(body: DeployRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = deploy_skill(
        ws,
        body.skill_id,
        body.target_alias,
        variant=body.variant,
        mode=body.mode,
        local_only=body.local_only,
        trial=body.trial,
        allow_high_risk=body.allow_high_risk,
    )
    record_audit_event(ws, "deploy.skill", actor=identity.actor, target=f"{body.skill_id}->{body.target_alias}")
    return res


@router.post("/deploy-profile")
def post_deploy_profile(body: DeployProfileRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = deploy_profile(
        ws,
        body.profile_name,
        body.target_alias,
        mode=body.mode,
        local_only=body.local_only,
        allow_high_risk=body.allow_high_risk,
    )
    record_audit_event(ws, "deploy.profile", actor=identity.actor, target=f"{body.profile_name}->{body.target_alias}")
    return res


@router.post("/undeploy")
def post_undeploy(body: UndeployRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = undeploy_skill(ws, body.skill_id, body.target_alias, force=body.force)
    record_audit_event(ws, "deploy.undeploy", actor=identity.actor, target=f"{body.skill_id}@{body.target_alias}")
    return res


@router.get("/installed")
def get_installed(request: Request, _: IdentityDep, target_alias: str | None = None) -> dict[str, Any]:
    return list_installed(_ws(request), target_alias=target_alias)


@router.get("/deploy-status")
def get_deploy_status(request: Request, _: IdentityDep) -> dict[str, Any]:
    return check_deployments(_ws(request))


@router.post("/sync")
def post_sync(
    request: Request,
    identity: AdminDep,
    target_alias: str | None = None,
    skill_id: str | None = None,
    force: bool = False,
    allow_high_risk: bool = False,
) -> dict[str, Any]:
    ws = _ws(request)
    res = sync_deployments(ws, target_alias=target_alias, skill_id=skill_id, force=force, allow_high_risk=allow_high_risk)
    record_audit_event(ws, "deploy.sync", actor=identity.actor, target=target_alias or "*")
    return res


@router.post("/pull-back")
def post_pull_back(body: PullBackRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = pull_back(
        ws,
        body.skill_id,
        body.target_alias,
        apply=body.apply,
        exact_path=body.exact_path,
        sync_siblings=body.sync_siblings,
    )
    if body.apply:
        record_audit_event(ws, "deploy.pull_back", actor=identity.actor, target=f"{body.skill_id}<-{body.target_alias}")
    return res


@router.post("/export-curated")
def post_export_curated(request: Request, _: AdminDep, profile: str = "curated-all") -> dict[str, Any]:
    return export_curated(_ws(request), profile_name=profile)


@router.post("/pack/export")
def post_pack_export(body: PackExportRequest, request: Request, _: IdentityDep) -> FileResponse:
    ws = _ws(request)
    out = ws.dist_dir / f"pack-{body.profile_name}.json"
    res = pack_export(ws, body.profile_name, output_path=out, pack_title=body.pack_title, author=body.author)
    return FileResponse(res["output_path"], filename=Path(res["output_path"]).name, media_type="application/json")


@router.post("/pack/import")
async def post_pack_import(request: Request, identity: AdminDep, file: UploadFile = File(...), force: bool = False) -> dict[str, Any]:
    ws = _ws(request)
    raw = await file.read()
    with tempfile.TemporaryDirectory(prefix="bunker_pack_") as tmp:
        ppath = Path(tmp) / (file.filename or "pack.json")
        ppath.write_bytes(raw)
        res = pack_import(ws, ppath, force=force)
    record_audit_event(ws, "pack.import", actor=identity.actor, target=file.filename or "pack.json")
    return res
