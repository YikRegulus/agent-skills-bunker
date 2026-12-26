"""Security layer for local single-machine Web Workbench: session token, CSRF Origin check, and upload bounds."""

from __future__ import annotations

from dataclasses import dataclass
import secrets
from typing import Annotated
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, Request, UploadFile, status

from ..paths import WorkspacePaths

SESSION_COOKIE_NAME = "bunker_session"
LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
MAX_UPLOAD_BYTES = 50 * 1024 * 1024


@dataclass
class AuthConfig:
    session_token: str = ""
    require_origin_check: bool = True

    def __post_init__(self) -> None:
        if not self.session_token:
            self.session_token = secrets.token_hex(24)


@dataclass
class RequestIdentity:
    actor: str = "local"


def _is_local_origin(origin: str) -> bool:
    try:
        host = (urlparse(origin).hostname or "").lower()
        return host in LOCAL_HOSTS
    except Exception:
        return False


def _token_matches(provided: str, expected: str) -> bool:
    if not provided or not expected:
        return False
    return secrets.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def get_identity(request: Request) -> RequestIdentity:
    cfg: AuthConfig = request.app.state.auth_config

    if cfg.require_origin_check and request.method in ("POST", "PUT", "PATCH", "DELETE"):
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

    # If caller explicitly provided a header token, validate ONLY that header (never fall back to cookie)
    if header_token:
        if _token_matches(header_token, cfg.session_token):
            return RequestIdentity(actor="local")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "Invalid session token.", "code": "UNAUTHORIZED"},
        )

    cookie_token = request.cookies.get(SESSION_COOKIE_NAME) or ""
    if _token_matches(cookie_token, cfg.session_token):
        return RequestIdentity(actor="local")
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"error": "Missing or invalid session token.", "code": "UNAUTHORIZED"},
    )


IdentityDep = Annotated[RequestIdentity, Depends(get_identity)]
AdminDep = IdentityDep


def get_ws(request: Request) -> WorkspacePaths:
    return request.app.state.workspace


async def read_bounded_upload(file: UploadFile, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
    """Stream-read an uploaded file with a hard byte cap."""
    buf = bytearray()
    while True:
        chunk = await file.read(65536)
        if not chunk:
            break
        buf.extend(chunk)
        if len(buf) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail={"error": f"上传文件超过最大允许体积（{max_bytes // (1024 * 1024)} MB）。", "code": "PAYLOAD_TOO_LARGE"},
            )
    return bytes(buf)
