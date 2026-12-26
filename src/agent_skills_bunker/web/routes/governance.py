"""Enterprise governance, policy, audit log, CI check, team registries, lockfile, and offline bundle routes."""

from __future__ import annotations

from pathlib import Path
import tempfile
from typing import Any

from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from ...paths import WorkspacePaths
from ...services.governance_service import (
    get_enterprise_insights,
    get_policy,
    list_audit_events,
    run_ci_check,
    update_policy,
)
from ...services.registry_service import (
    export_enterprise_bundle,
    generate_lockfile,
    import_enterprise_bundle,
    registry_add,
    registry_list,
    registry_remove,
    registry_sync,
    verify_lockfile,
)
from ..schemas import BundleExportRequest, RegistryAddRequest
from ..security import AdminDep, IdentityDep

router = APIRouter(prefix="/api/v1", tags=["governance"])


def _ws(request: Request) -> WorkspacePaths:
    return request.app.state.workspace


@router.get("/governance/insights")
def get_insights(request: Request, _: IdentityDep) -> dict[str, Any]:
    return get_enterprise_insights(_ws(request))


@router.get("/policy")
def read_policy(request: Request, _: IdentityDep) -> dict[str, Any]:
    return get_policy(_ws(request))


@router.put("/policy")
def put_policy(patch: dict[str, Any], request: Request, identity: AdminDep) -> dict[str, Any]:
    return update_policy(_ws(request), patch, actor=identity.actor)


@router.get("/audit-log")
def get_audit_log(
    request: Request,
    _: IdentityDep,
    limit: int = 100,
    action: str | None = None,
    actor: str | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    return list_audit_events(_ws(request), limit=limit, action=action, actor=actor, target=target)


@router.post("/ci-check")
def post_ci_check(
    request: Request,
    _: IdentityDep,
    profile: str | None = None,
    strict: bool = False,
) -> dict[str, Any]:
    return run_ci_check(_ws(request), profile=profile, strict=strict)


@router.get("/registries")
def get_registries(request: Request, _: IdentityDep) -> dict[str, Any]:
    return registry_list(_ws(request))


@router.post("/registries")
def post_registry(body: RegistryAddRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    return registry_add(
        _ws(request),
        body.name,
        body.source,
        kind=body.kind,
        ref=body.ref,
        description=body.description,
        actor=identity.actor,
    )


@router.delete("/registries/{name}")
def delete_registry(name: str, request: Request, identity: AdminDep) -> dict[str, Any]:
    return registry_remove(_ws(request), name, actor=identity.actor)


@router.post("/registries/sync")
def post_registry_sync(
    request: Request,
    identity: AdminDep,
    name: str | None = None,
    auto_adopt: bool = False,
    sync: bool = Query(default=False),
) -> Any:
    ws = _ws(request)
    if sync:
        return registry_sync(ws, name=name, auto_adopt=auto_adopt, actor=identity.actor)
    job = request.app.state.jobs.submit(
        "registry_sync",
        f"同步企业源: {name or '全部'}",
        lambda: registry_sync(ws, name=name, auto_adopt=auto_adopt, actor=identity.actor),
    )
    return JSONResponse(status_code=202, content=job.to_dict())


@router.post("/lock/generate")
def post_lock_generate(request: Request, _: AdminDep, profile: str | None = None) -> dict[str, Any]:
    return generate_lockfile(_ws(request), profile_name=profile)


@router.get("/lock/verify")
def get_lock_verify(request: Request, _: IdentityDep) -> dict[str, Any]:
    return verify_lockfile(_ws(request))


@router.post("/bundle/export")
def post_bundle_export(body: BundleExportRequest, request: Request, identity: IdentityDep) -> FileResponse:
    res = export_enterprise_bundle(
        _ws(request),
        profile_name=body.profile_name,
        include_policy=body.include_policy,
        include_reports=body.include_reports,
        actor=identity.actor,
    )
    return FileResponse(res["bundle_path"], filename=Path(res["bundle_path"]).name, media_type="application/zip")


@router.post("/bundle/import")
async def post_bundle_import(
    request: Request,
    identity: AdminDep,
    file: UploadFile = File(...),
    overwrite_profiles: bool = Form(default=False),
    apply_policy: bool = Form(default=False),
) -> dict[str, Any]:
    ws = _ws(request)
    raw = await file.read()
    with tempfile.TemporaryDirectory(prefix="bunker_bundle_up_") as tmp:
        bpath = Path(tmp) / (file.filename or "bundle.zip")
        bpath.write_bytes(raw)
        return import_enterprise_bundle(
            ws,
            bpath,
            overwrite_profiles=overwrite_profiles,
            apply_policy=apply_policy,
            actor=identity.actor,
        )
