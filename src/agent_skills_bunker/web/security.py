"""Security layer for Web Workbench: local session token + CSRF Origin check, and enterprise team RBAC."""

from __future__ import annotations

from dataclasses import dataclass
import secrets
from typing import Annotated
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, Request, status

SESSION_COOKIE_NAME = "bunker_session"
LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


@dataclass
class AuthConfig:
    mode: str = "local"  # "local" or "team"
    session_token: str = ""
    admin_token: str = ""
    require_origin_check: bool = True

    def __post_init__(self) -> None:
        if self.mode == "local" and not self.session_token:
            self.session_token = secrets.token_hex(24)


@dataclass
class RequestIdentity:
    role: str  # "admin" or "member"
    actor: str


def _get_auth_config(request: Request) -> AuthConfig:
    return request.app.state.auth_config


def _is_local_origin(origin: str) -> bool:
    try:
        parsed = urlparse(origin)
        host = (parsed.hostname or "").lower()
        return host in LOCAL_HOSTS
    except Exception:
        return False


def _extract_actor(request: Request, role: str) -> str:
    raw = (request.headers.get("x-bunker-actor") or "").strip()
    if raw:
        return raw[:64]
    return "local" if request.app.state.auth_config.mode == "local" else role


def _token_matches(provided: str, expected: str) -> bool:
    if not provided or not expected:
        return False
    return secrets.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def get_identity(request: Request) -> RequestIdentity:
    cfg: AuthConfig = _get_auth_config(request)

    # CSRF protection for state-changing calls in local mode
    if cfg.mode == "local" and cfg.require_origin_check and request.method in ("POST", "PUT", "PATCH", "DELETE"):
        origin = request.headers.get("origin") or request.headers.get("referer")
        if origin and not _is_local_origin(origin):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"error": "Cross-origin write request blocked.", "code": "CSRF_BLOCKED"},
            )

    header_token = request.headers.get("x-bunker-token") or ""
    auth_header = request.headers.get("authorization") or ""
    if not header_token and auth_header.lower().startswith("bearer "):
        header_token = auth_header[7:].strip()
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME) or ""
    query_token = request.query_params.get("token") or ""
    candidate = header_token or cookie_token or query_token

    if cfg.mode == "local":
        if not _token_matches(candidate, cfg.session_token):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error": "Missing or invalid session token.", "code": "UNAUTHORIZED"},
            )
        return RequestIdentity(role="admin", actor=_extract_actor(request, "local"))

    # Team mode: everyone can browse as member; admin token unlocks governance/write operations
    admin_hdr = request.headers.get("x-bunker-admin-token") or candidate
    if cfg.admin_token and _token_matches(admin_hdr, cfg.admin_token):
        return RequestIdentity(role="admin", actor=_extract_actor(request, "admin"))
    if not cfg.admin_token:
        # Unconfigured admin token allows open intranet team usage
        return RequestIdentity(role="admin", actor=_extract_actor(request, "member"))
    return RequestIdentity(role="member", actor=_extract_actor(request, "member"))


IdentityDep = Annotated[RequestIdentity, Depends(get_identity)]


def require_admin(identity: IdentityDep) -> RequestIdentity:
    if identity.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": "需要管理员口令（Admin Token）才能执行此操作。",
                "code": "ADMIN_REQUIRED",
            },
        )
    return identity


AdminDep = Annotated[RequestIdentity, Depends(require_admin)]
