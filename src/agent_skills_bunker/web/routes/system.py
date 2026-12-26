"""System, auth, workspace, doctor, trash, LLM, and audit rules routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import FileResponse

from ... import __version__
from ...fs_utils import atomic_write_json, read_json
from ...paths import WorkspacePaths, resolve_workspace
from ...services.ai_service import llm_configure, llm_show_config, llm_test_connection
from ...services.doctor_service import run_doctor
from ...services.init_service import create_demo_workspace, init_workspace, show_workspace_status, use_workspace
from ...services.library_service import backup_vault, empty_trash, restore_from_trash, trash_list
from ...services.profile_service import init_enterprise_profiles
from ...templates import default_audit_rules_config, default_categories_config
from ..schemas import (
    AuditRulesRequest,
    LlmConfigRequest,
    TokenExchangeRequest,
    TrashEmptyRequest,
    WorkspaceInitRequest,
    WorkspaceSwitchRequest,
)
from ..security import AdminDep, IdentityDep, SESSION_COOKIE_NAME, _token_matches

router = APIRouter(prefix="/api/v1", tags=["system"])


def _ws(request: Request) -> WorkspacePaths:
    return request.app.state.workspace


@router.get("/health")
def health(request: Request) -> dict[str, Any]:
    cfg = request.app.state.auth_config
    ws = _ws(request)
    return {
        "ok": True,
        "version": __version__,
        "mode": cfg.mode,
        "workspace": str(ws.root),
        "admin_protected": bool(cfg.mode == "team" and cfg.admin_token),
    }


@router.post("/auth/exchange")
def exchange_token(body: TokenExchangeRequest, request: Request, response: Response) -> dict[str, Any]:
    cfg = request.app.state.auth_config
    if cfg.mode == "local":
        ok = _token_matches(body.token, cfg.session_token)
        if not ok:
            response.status_code = 401
            return {"ok": False, "error": "Invalid session token"}
        response.set_cookie(
            SESSION_COOKIE_NAME,
            cfg.session_token,
            httponly=True,
            samesite="strict",
            path="/",
        )
        return {"ok": True, "mode": "local", "role": "admin"}

    # Team mode optional admin login
    if not cfg.admin_token:
        return {"ok": True, "mode": "team", "role": "admin"}
    is_admin = _token_matches(body.token, cfg.admin_token)
    if is_admin:
        response.set_cookie(
            SESSION_COOKIE_NAME,
            cfg.admin_token,
            httponly=True,
            samesite="strict",
            path="/",
        )
        return {"ok": True, "mode": "team", "role": "admin"}
    return {"ok": True, "mode": "team", "role": "member"}


@router.get("/auth/session")
def get_session(identity: IdentityDep, request: Request) -> dict[str, Any]:
    cfg = request.app.state.auth_config
    return {
        "mode": cfg.mode,
        "role": identity.role,
        "actor": identity.actor,
        "admin_protected": bool(cfg.mode == "team" and cfg.admin_token),
        "workspace": str(_ws(request).root),
    }


@router.get("/categories")
def get_categories(request: Request, _: IdentityDep) -> dict[str, Any]:
    ws = _ws(request)
    return read_json(ws.categories_config, default_categories_config()) or default_categories_config()


@router.get("/workspace")
def workspace_show(request: Request, _: IdentityDep) -> dict[str, Any]:
    return show_workspace_status(_ws(request).root)


@router.post("/workspace/use")
def workspace_use(body: WorkspaceSwitchRequest, request: Request, _: AdminDep) -> dict[str, Any]:
    res = use_workspace(body.directory)
    request.app.state.workspace = resolve_workspace(res["default_workspace"])
    return res


@router.post("/workspace/init")
def workspace_init(body: WorkspaceInitRequest, request: Request, _: AdminDep) -> dict[str, Any]:
    res = init_workspace(body.directory, set_default=body.set_default, init_git=body.init_git)
    new_ws = resolve_workspace(res["workspace"])
    if body.enterprise_profiles:
        init_enterprise_profiles(new_ws)
    request.app.state.workspace = new_ws
    return res


@router.post("/workspace/demo")
def workspace_demo(body: WorkspaceSwitchRequest, _: AdminDep) -> dict[str, Any]:
    return create_demo_workspace(body.directory)


@router.post("/backup")
def create_backup(request: Request, _: AdminDep) -> FileResponse:
    res = backup_vault(_ws(request))
    return FileResponse(res["backup_path"], filename=res["backup_path"].split("\\")[-1].split("/")[-1], media_type="application/zip")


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


@router.get("/llm")
def get_llm(request: Request, _: IdentityDep) -> dict[str, Any]:
    return llm_show_config(_ws(request))


@router.put("/llm")
def put_llm(body: LlmConfigRequest, request: Request, _: AdminDep) -> dict[str, Any]:
    return llm_configure(
        _ws(request),
        preset=body.preset,
        base_url=body.base_url,
        api_key=body.api_key,
        model=body.model,
        timeout=body.timeout,
        temperature=body.temperature,
    )


@router.post("/llm/test")
def test_llm(request: Request, _: AdminDep) -> dict[str, Any]:
    return llm_test_connection(_ws(request))


@router.get("/audit-rules")
def get_audit_rules(request: Request, _: IdentityDep) -> dict[str, Any]:
    ws = _ws(request)
    return read_json(ws.audit_rules_config, default_audit_rules_config()) or default_audit_rules_config()


@router.put("/audit-rules")
def put_audit_rules(body: AuditRulesRequest, request: Request, _: AdminDep) -> dict[str, Any]:
    ws = _ws(request)
    payload = {"disabled_rules": body.disabled_rules, "custom_rules": body.custom_rules}
    atomic_write_json(ws.audit_rules_config, payload)
    return payload
