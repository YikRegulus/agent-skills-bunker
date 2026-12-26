"""FastAPI app factory for agent-skills-bunker Web Workbench."""

from __future__ import annotations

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
from ..paths import WorkspacePaths, resolve_workspace
from .jobs import JobManager
from .routes import compare, deploy, editor, governance, intake, jobs, skills, system
from .security import AuthConfig, SESSION_COOKIE_NAME, _token_matches

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(
    workspace_path: str | Path | None = None,
    *,
    mode: str = "local",
    session_token: str = "",
    admin_token: str = "",
    require_origin_check: bool = True,
) -> FastAPI:
    app = FastAPI(
        title="Agent Skills 调度台 (agent-skills-bunker)",
        version=__version__,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )

    ws = resolve_workspace(workspace_path) if workspace_path else resolve_workspace()
    app.state.workspace = ws
    app.state.auth_config = AuthConfig(
        mode=mode,
        session_token=session_token,
        admin_token=admin_token,
        require_origin_check=require_origin_check,
    )
    app.state.jobs = JobManager()

    # Map domain exceptions to clean HTTP status codes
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

    # Register API routers
    app.include_router(system.router)
    app.include_router(skills.router)
    app.include_router(editor.router)
    app.include_router(intake.router)
    app.include_router(compare.router)
    app.include_router(deploy.router)
    app.include_router(governance.router)
    app.include_router(jobs.router)

    # Static assets (built React SPA inside src/agent_skills_bunker/web/static/)
    assets_dir = STATIC_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    def _serve_spa(request: Request):
        index_html = STATIC_DIR / "index.html"
        if index_html.is_file():
            resp = FileResponse(index_html, media_type="text/html; charset=utf-8")
        else:
            resp = HTMLResponse(
                "<h1>Agent Skills 调度台 Web 工作台</h1><p>前端静态资源尚未构建，请在 <code>web/</code> 下运行 <code>npm run build</code>，或访问 <a href='/api/docs'>/api/docs</a>。</p>"
            )
        cfg: AuthConfig = request.app.state.auth_config
        q_token = request.query_params.get("token") or ""
        if cfg.mode == "local" and q_token and _token_matches(q_token, cfg.session_token):
            resp.set_cookie(
                SESSION_COOKIE_NAME,
                cfg.session_token,
                httponly=True,
                samesite="strict",
                path="/",
            )
        return resp

    @app.get("/", include_in_schema=False)
    def spa_root(request: Request):
        return _serve_spa(request)

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str, request: Request):
        if full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"error": "API route not found"})
        candidate = (STATIC_DIR / full_path).resolve()
        try:
            candidate.relative_to(STATIC_DIR.resolve())
            if candidate.is_file():
                return FileResponse(candidate)
        except ValueError:
            pass
        return _serve_spa(request)

    return app
