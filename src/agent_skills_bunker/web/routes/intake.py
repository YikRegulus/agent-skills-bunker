"""Multi-channel intake (URL/Git/npx/ZIP upload/text/local/ingest/new) and wishlist routes."""

from __future__ import annotations

from pathlib import Path
import tempfile
from typing import Any

from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import JSONResponse

from ...paths import WorkspacePaths
from ...services.governance_service import record_audit_event
from ...services.library_service import (
    create_new_skill,
    import_git,
    import_local,
    import_npx,
    import_text,
    import_url,
    ingest_skills,
    scan_git,
    wish_add,
    wish_import_all,
    wish_list,
    wish_remove,
)
from ..schemas import (
    ImportGitRequest,
    ImportLocalRequest,
    ImportNpxRequest,
    ImportTextRequest,
    ImportUrlRequest,
    IngestRequest,
    NewSkillRequest,
    WishAddRequest,
)
from ..security import AdminDep, IdentityDep

router = APIRouter(prefix="/api/v1", tags=["intake"])


def _ws(request: Request) -> WorkspacePaths:
    return request.app.state.workspace


@router.post("/intake/url")
def intake_url(body: ImportUrlRequest, request: Request, identity: AdminDep, sync: bool = Query(default=False)) -> Any:
    ws = _ws(request)

    def _run() -> dict[str, Any]:
        res = import_url(ws, body.url, skill_id=body.skill_id, category=body.category, force=body.force)
        record_audit_event(ws, "intake.url", actor=identity.actor, target=res.get("id", body.url))
        return res

    if sync:
        return _run()
    return JSONResponse(status_code=202, content=request.app.state.jobs.submit("intake_url", f"导入链接: {body.url}", _run).to_dict())


@router.post("/intake/git/scan")
def intake_git_scan(body: ImportGitRequest, request: Request, _: AdminDep, sync: bool = Query(default=False)) -> Any:
    ws = _ws(request)
    if sync:
        return scan_git(ws, body.url, ref=body.ref)
    job = request.app.state.jobs.submit("git_scan", f"扫描仓库: {body.url}", lambda: scan_git(ws, body.url, ref=body.ref))
    return JSONResponse(status_code=202, content=job.to_dict())


@router.post("/intake/git/import")
def intake_git_import(body: ImportGitRequest, request: Request, identity: AdminDep, sync: bool = Query(default=False)) -> Any:
    ws = _ws(request)

    def _run() -> dict[str, Any]:
        res = import_git(
            ws,
            body.url,
            subpath=body.subpath,
            ref=body.ref,
            skills=body.skills,
            import_all=body.import_all,
            category=body.category,
            force=body.force,
        )
        record_audit_event(ws, "intake.git", actor=identity.actor, target=body.url, details={"imported_count": res.get("imported_count", 0)})
        return res

    if sync:
        return _run()
    return JSONResponse(status_code=202, content=request.app.state.jobs.submit("intake_git", f"导入仓库: {body.url}", _run).to_dict())


@router.post("/intake/npx")
def intake_npx(body: ImportNpxRequest, request: Request, identity: AdminDep, sync: bool = Query(default=False)) -> Any:
    ws = _ws(request)

    def _run() -> dict[str, Any]:
        res = import_npx(ws, body.package, skill_id=body.skill_id, category=body.category, force=body.force)
        record_audit_event(ws, "intake.npx", actor=identity.actor, target=body.package)
        return res

    if sync:
        return _run()
    return JSONResponse(status_code=202, content=request.app.state.jobs.submit("intake_npx", f"导入 npx: {body.package}", _run).to_dict())


@router.post("/intake/text")
def intake_text(body: ImportTextRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = import_text(
        ws,
        body.text,
        skill_id=body.skill_id,
        name=body.name,
        description=body.description,
        category=body.category,
        source_url=body.source_url,
        note=body.note,
        force=body.force,
    )
    record_audit_event(ws, "intake.text", actor=identity.actor, target=res.get("id", ""))
    return res


@router.post("/intake/local")
def intake_local(body: ImportLocalRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = import_local(ws, body.path, skill_id=body.skill_id, category=body.category, import_all=body.import_all, force=body.force)
    record_audit_event(ws, "intake.local", actor=identity.actor, target=body.path)
    return res


@router.post("/intake/upload-zip")
async def intake_upload_zip(
    request: Request,
    identity: AdminDep,
    file: UploadFile = File(...),
    category: str | None = Form(default=None),
    import_all: bool = Form(default=True),
    force: bool = Form(default=False),
) -> dict[str, Any]:
    ws = _ws(request)
    raw = await file.read()
    with tempfile.TemporaryDirectory(prefix="bunker_upload_") as tmp:
        zpath = Path(tmp) / (file.filename or "upload.zip")
        zpath.write_bytes(raw)
        res = import_local(ws, zpath, category=category, import_all=import_all, force=force)
    record_audit_event(ws, "intake.upload_zip", actor=identity.actor, target=file.filename or "upload.zip")
    return res


@router.post("/intake/ingest")
def intake_ingest(body: IngestRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = ingest_skills(ws, from_path=body.from_path, target_alias=body.target_alias, clean_source=body.clean_source, force=body.force)
    record_audit_event(ws, "intake.ingest", actor=identity.actor, target=body.target_alias or body.from_path or ".agents/skills")
    return res


@router.post("/intake/new")
def intake_new(body: NewSkillRequest, request: Request, identity: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    res = create_new_skill(ws, body.skill_id, description=body.description, category=body.category, license_name=body.license_name)
    record_audit_event(ws, "intake.new", actor=identity.actor, target=res.get("id", body.skill_id))
    return res


@router.get("/wishlist")
def get_wishlist(request: Request, _: IdentityDep) -> dict[str, Any]:
    return wish_list(_ws(request))


@router.post("/wishlist")
def post_wishlist(body: WishAddRequest, request: Request, identity: IdentityDep) -> dict[str, Any]:
    # Team members are allowed to suggest wishlist items for admin triage!
    ws = _ws(request)
    res = wish_add(ws, body.url, note=body.note, category=body.category)
    record_audit_event(ws, "wishlist.add", actor=identity.actor, target=body.url)
    return res


@router.delete("/wishlist/{target}")
def delete_wishlist(target: str, request: Request, _: AdminDep) -> dict[str, Any]:
    return wish_remove(_ws(request), target)


@router.post("/wishlist/import-all")
def import_wishlist(request: Request, identity: AdminDep, sync: bool = Query(default=False)) -> Any:
    ws = _ws(request)

    def _run() -> dict[str, Any]:
        res = wish_import_all(ws)
        record_audit_event(ws, "wishlist.import_all", actor=identity.actor, target="*")
        return res

    if sync:
        return _run()
    return JSONResponse(status_code=202, content=request.app.state.jobs.submit("wish_import", "批量导入收藏夹", _run).to_dict())
