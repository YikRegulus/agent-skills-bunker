"""System, auth, doctor, backup, and trash routes for local Web Workbench."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ... import __version__
from ...fs_utils import read_json
from ...services.doctor_service import run_doctor
from ...services.trash_service import backup_vault, empty_trash, restore_from_trash, trash_list
from ...templates import default_categories_config
from ..schemas import TokenExchangeRequest, TrashEmptyRequest
from ..security import AdminDep, IdentityDep, SESSION_COOKIE_NAME, _token_matches, get_ws as _ws

router = APIRouter(prefix="/api/v1", tags=["system"])


@router.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "version": __version__, "mode": "local"}


@router.post("/auth/exchange")
def exchange_token(body: TokenExchangeRequest, request: Request, response: Response) -> dict[str, Any]:
    cfg = request.app.state.auth_config
    if not _token_matches(body.token, cfg.session_token):
        response.status_code = 401
        return {"ok": False, "error": "Invalid session token"}
    response.set_cookie(SESSION_COOKIE_NAME, cfg.session_token, httponly=True, samesite="strict", path="/")
    return {"ok": True, "mode": "local", "actor": "local"}


@router.get("/auth/session")
def get_session(identity: IdentityDep, request: Request) -> dict[str, Any]:
    return {"mode": "local", "actor": identity.actor, "workspace": str(_ws(request).root)}


@router.get("/categories")
def get_categories(request: Request, _: IdentityDep) -> dict[str, Any]:
    return read_json(_ws(request).categories_config, default_categories_config())


@router.post("/backup")
def create_backup(request: Request, _: AdminDep) -> FileResponse:
    res = backup_vault(_ws(request))
    bpath = Path(res["backup_path"])
    return FileResponse(
        str(bpath),
        filename=bpath.name,
        media_type="application/zip",
        background=BackgroundTask(lambda: bpath.unlink(missing_ok=True)),
    )


@router.get("/doctor")
def doctor_check(request: Request, _: IdentityDep) -> dict[str, Any]:
    return run_doctor(_ws(request), fix=False)


@router.post("/doctor/fix")
def doctor_fix(request: Request, _: AdminDep) -> dict[str, Any]:
    return run_doctor(_ws(request), fix=True)


@router.get("/trash")
def get_trash(request: Request, _: IdentityDep) -> dict[str, Any]:
    return trash_list(_ws(request))


@router.post("/trash/{trash_id}/restore")
def restore_trash(trash_id: str, request: Request, _: AdminDep) -> dict[str, Any]:
    return restore_from_trash(_ws(request), trash_id)


@router.post("/trash/empty")
def empty_trash_route(body: TrashEmptyRequest, request: Request, _: AdminDep) -> dict[str, Any]:
    return empty_trash(_ws(request), confirm_token=body.confirm_token)
