"""Enterprise governance, policy, audit log, CI check, and offline bundle routes."""

from __future__ import annotations

from pathlib import Path
import tempfile
from typing import Any

from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from ...services.bundle_service import (
    export_enterprise_bundle,
    import_enterprise_bundle,
)
from ...services.governance_service import (
    get_policy,
    list_audit_events,
    run_ci_check,
    update_policy,
)
from ..schemas import BundleExportRequest, PolicyPatchRequest
from ..security import AdminDep, IdentityDep, get_ws as _ws, read_bounded_upload

router = APIRouter(prefix="/api/v1", tags=["governance"])


@router.get("/policy")
def read_policy(request: Request, _: IdentityDep) -> dict[str, Any]:
    return get_policy(_ws(request))


@router.put("/policy")
def put_policy(patch: PolicyPatchRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    return update_policy(_ws(request), patch.model_dump(exclude_none=True), actor=identity.actor)


@router.get("/audit-log")
def get_audit_log(
    request: Request,
    _: IdentityDep,
    limit: int = Query(default=100, ge=1, le=1000),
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


@router.post("/bundle/export")
def post_bundle_export(body: BundleExportRequest, request: Request, identity: AdminDep) -> FileResponse:
    res = export_enterprise_bundle(
        _ws(request),
        profile_name=body.profile_name,
        include_policy=body.include_policy,
        include_reports=body.include_reports,
        actor=identity.actor,
    )
    bpath = Path(res["bundle_path"])
    sha_path = Path(res["sha256_file"])

    def _cleanup() -> None:
        bpath.unlink(missing_ok=True)
        sha_path.unlink(missing_ok=True)

    return FileResponse(str(bpath), filename=bpath.name, media_type="application/zip", background=BackgroundTask(_cleanup))


@router.post("/bundle/import")
async def post_bundle_import(
    request: Request,
    identity: AdminDep,
    file: UploadFile = File(...),
    overwrite_profiles: bool = Form(default=False),
    apply_policy: bool = Form(default=False),
    allow_policy_downgrade: bool = Form(default=False),
    update_existing: bool = Form(default=False),
) -> dict[str, Any]:
    ws = _ws(request)
    raw = await read_bounded_upload(file)
    with tempfile.TemporaryDirectory(prefix="bunker_bundle_up_") as tmp:
        bpath = Path(tmp) / "bundle.zip"
        bpath.write_bytes(raw)
        return await run_in_threadpool(
            import_enterprise_bundle,
            ws,
            bpath,
            overwrite_profiles=overwrite_profiles,
            apply_policy=apply_policy,
            allow_policy_downgrade=allow_policy_downgrade,
            update_existing=update_existing,
            actor=identity.actor,
        )
