"""FastAPI app factory for agent-skills-bunker Web Workbench."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import __version__
from ..models import (
    DuplicateSkillError,
    SecurityGateError,
    SkillBunkerError,
    SkillNotFoundError,
    WorkspaceNotFoundError,
)
from ..paths import resolve_workspace
from .jobs import JobManager
from .routes import compare, deploy, editor, governance, intake, jobs, skills, system
from .security import AuthConfig, SESSION_COOKIE_NAME, _token_matches

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(
    workspace_path: str | Path | None = None,
    *,
    session_token: str = "",
    require_origin_check: bool = True,
) -> FastAPI:
    ws = resolve_workspace(workspace_path) if workspace_path else resolve_workspace()
    auth_cfg = AuthConfig(session_token=session_token, require_origin_check=require_origin_check)

    @asynccontextmanager
    async def _lifespan(application: FastAPI):
        try:
            yield
        finally:
            application.state.jobs.shutdown(wait=True)

    app = FastAPI(
        title="Agent Skills 调度台 (agent-skills-bunker)",
        version=__version__,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        lifespan=_lifespan,
    )

    app.state.workspace = ws
    app.state.auth_config = auth_cfg
    app.state.jobs = JobManager()

    @app.exception_handler(SkillNotFoundError)
    def _not_found(_: Request, exc: SkillNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"error": exc.message, "code": "NOT_FOUND", "details": exc.details})

    @app.exception_handler(SecurityGateError)
    def _sec_gate(_: Request, exc: SecurityGateError) -> JSONResponse:
        return JSONResponse(status_code=403, content={"error": exc.message, "code": "SECURITY_GATE", "details": exc.details})

    @app.exception_handler(DuplicateSkillError)
    def _duplicate(_: Request, exc: DuplicateSkillError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"error": exc.message, "code": "DUPLICATE", "details": exc.details})

    @app.exception_handler(WorkspaceNotFoundError)
    def _ws_missing(_: Request, exc: WorkspaceNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=412, content={"error": exc.message, "code": "WORKSPACE_NOT_FOUND", "details": exc.details})

    @app.exception_handler(SkillBunkerError)
    def _bunker_err(_: Request, exc: SkillBunkerError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"error": exc.message, "code": "BUNKER_ERROR", "details": exc.details})

    for mod in (system, skills, editor, intake, compare, deploy, governance, jobs):
        app.include_router(mod.router)

    assets_dir = STATIC_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    def _serve_spa(request: Request):
        index_html = STATIC_DIR / "index.html"
        resp = (
            FileResponse(index_html, media_type="text/html; charset=utf-8")
            if index_html.is_file()
            else HTMLResponse("<h1>Agent Skills 调度台</h1><p>请先在 <code>web/</code> 下运行 <code>npm run build</code>。</p>")
        )
        cfg: AuthConfig = request.app.state.auth_config
        q_token = request.query_params.get("token") or ""
        if q_token and _token_matches(q_token, cfg.session_token):
            resp.set_cookie(SESSION_COOKIE_NAME, cfg.session_token, httponly=True, samesite="strict", path="/")
        return resp

    @app.get("/", include_in_schema=False)
    def spa_root(request: Request):
        return _serve_spa(request)

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str, request: Request):
        if full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"error": "API route not found", "code": "NOT_FOUND"})
        candidate = (STATIC_DIR / full_path).resolve()
        try:
            candidate.relative_to(STATIC_DIR.resolve())
            if candidate.is_file():
                return FileResponse(candidate)
        except ValueError:
            pass
        return _serve_spa(request)

    return app
