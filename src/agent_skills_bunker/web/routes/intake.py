"""Unified intake routes (add / URL / Git / npx / ZIP / text / ingest)."""

from __future__ import annotations

from pathlib import Path
import tempfile
from typing import Any

from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from ...services.intake_service import (
    add_skill,
    import_git,
    import_local,
    import_npx,
    import_text,
    import_url,
    ingest_skills,
    scan_git,
)
from ..schemas import (
    AddSkillRequest,
    ImportGitRequest,
    ImportNpxRequest,
    ImportTextRequest,
    ImportUrlRequest,
    IngestRequest,
)
from ..security import AdminDep, get_ws as _ws, read_bounded_upload

router = APIRouter(prefix="/api/v1", tags=["intake"])


@router.post("/intake/add")
def intake_add(body: AddSkillRequest, request: Request, _: AdminDep, sync: bool = Query(default=False)) -> Any:
    ws = _ws(request)

    def _run() -> dict[str, Any]:
        return add_skill(
            ws,
            body.source,
            text=body.text,
            scan=body.scan,
            skill_id=body.skill_id,
            name=body.name,
            description=body.description,
            category=body.category,
            ref=body.ref,
            subpath=body.subpath,
            skills=body.skills,
            import_all=body.import_all,
            note=body.note,
            force=body.force,
        )

    if sync or body.text is not None or body.scan:
        return _run()
    return JSONResponse(
        status_code=202,
        content=request.app.state.jobs.submit("intake_add", f"收录: {body.source or body.name or 'text'}", _run).to_dict(),
    )


@router.post("/intake/url")
def intake_url(body: ImportUrlRequest, request: Request, _: AdminDep, sync: bool = Query(default=False)) -> Any:
    ws = _ws(request)
    _run = lambda: import_url(ws, body.url, skill_id=body.skill_id, category=body.category, force=body.force)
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
def intake_git_import(body: ImportGitRequest, request: Request, _: AdminDep, sync: bool = Query(default=False)) -> Any:
    ws = _ws(request)
    _run = lambda: import_git(ws, body.url, subpath=body.subpath, ref=body.ref, skills=body.skills, import_all=body.import_all, category=body.category, force=body.force)
    if sync:
        return _run()
    return JSONResponse(status_code=202, content=request.app.state.jobs.submit("intake_git", f"导入仓库: {body.url}", _run).to_dict())


@router.post("/intake/npx")
def intake_npx(body: ImportNpxRequest, request: Request, _: AdminDep, sync: bool = Query(default=False)) -> Any:
    ws = _ws(request)
    _run = lambda: import_npx(ws, body.package, skill_id=body.skill_id, category=body.category, force=body.force)
    if sync:
        return _run()
    return JSONResponse(status_code=202, content=request.app.state.jobs.submit("intake_npx", f"导入 npx: {body.package}", _run).to_dict())


@router.post("/intake/text")
def intake_text(body: ImportTextRequest, request: Request, _: AdminDep) -> dict[str, Any]:
    return import_text(_ws(request), body.text, skill_id=body.skill_id, name=body.name, description=body.description, category=body.category, source_url=body.source_url, note=body.note, force=body.force)


@router.post("/intake/upload-zip")
async def intake_upload_zip(
    request: Request,
    _: AdminDep,
    file: UploadFile = File(...),
    category: str | None = Form(default=None),
    import_all: bool = Form(default=True),
    force: bool = Form(default=False),
) -> dict[str, Any]:
    ws = _ws(request)
    raw = await read_bounded_upload(file)
    with tempfile.TemporaryDirectory(prefix="bunker_upload_") as tmp:
        zpath = Path(tmp) / "upload.zip"
        zpath.write_bytes(raw)
        return await run_in_threadpool(import_local, ws, zpath, category=category, import_all=import_all, force=force)


@router.post("/intake/ingest")
def intake_ingest(body: IngestRequest, request: Request, _: AdminDep) -> dict[str, Any]:
    return ingest_skills(_ws(request), from_path=body.from_path, target_alias=body.target_alias, clean_source=body.clean_source, force=body.force)
