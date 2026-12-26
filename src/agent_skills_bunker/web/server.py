"""Uvicorn launcher for agent-skills-bunker Web Workbench."""

from __future__ import annotations

import os
from pathlib import Path
import secrets
import socket
import threading
import time
import webbrowser

from ..models import SkillBunkerError


def _pick_free_port(host: str, preferred_port: int) -> int:
    for p in range(preferred_port, preferred_port + 25):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host, p))
                return p
            except OSError:
                continue
    return preferred_port


def run_web_server(
    *,
    workspace_path: str | Path,
    host: str | None = None,
    port: int = 8765,
    mode: str = "local",
    admin_token: str | None = None,
    open_browser: bool = True,
) -> None:
    try:
        import uvicorn
    except ImportError as exc:
        raise SkillBunkerError(
            "Web 工作台依赖未安装。请运行 `python -m pip install -e \".[web]\"` 安装 FastAPI 与 Uvicorn 后重试。"
        ) from exc

    from .app import create_app

    eff_host = host or ("127.0.0.1" if mode == "local" else "0.0.0.0")
    eff_port = _pick_free_port(eff_host, port)
    session_token = secrets.token_hex(24) if mode == "local" else ""
    eff_admin = admin_token or os.environ.get("SKILL_BUNKER_ADMIN_TOKEN", "")

    app = create_app(
        workspace_path=workspace_path,
        mode=mode,
        session_token=session_token,
        admin_token=eff_admin,
    )

    display_host = "127.0.0.1" if eff_host in ("0.0.0.0", "") else eff_host
    url = (
        f"http://{display_host}:{eff_port}/?token={session_token}"
        if mode == "local"
        else f"http://{display_host}:{eff_port}/"
    )
    print(f"🚀 Agent Skills 调度台 Web 工作台启动中（模式：{mode}）")
    print(f"   工作区：{Path(workspace_path).resolve()}")
    print(f"   访问地址：{url}")
    if mode == "team":
        print(f"   管理口令：{'已启用 (ADMIN TOKEN)' if eff_admin else '未设置（内网开放模式）'}")

    if open_browser:
        def _open() -> None:
            time.sleep(0.9)
            try:
                webbrowser.open(url)
            except Exception:
                pass

        threading.Thread(target=_open, daemon=True).start()

    uvicorn.run(app, host=eff_host, port=eff_port, log_level="warning")
