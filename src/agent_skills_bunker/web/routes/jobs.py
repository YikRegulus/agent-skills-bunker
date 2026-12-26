"""Background jobs inspection and SSE progress stream routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from ..security import IdentityDep

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


@router.get("")
def list_jobs(request: Request, _: IdentityDep, limit: int = 30) -> dict[str, Any]:
    items = request.app.state.jobs.list_recent(limit=limit)
    return {"count": len(items), "jobs": items}


@router.get("/{job_id}")
def get_job(job_id: str, request: Request, _: IdentityDep) -> dict[str, Any]:
    rec = request.app.state.jobs.get(job_id)
    if rec is None:
        raise HTTPException(status_code=404, detail={"error": f"Job not found: {job_id}"})
    return rec.to_dict()


@router.get("/{job_id}/events")
def stream_job_events(job_id: str, request: Request, _: IdentityDep) -> StreamingResponse:
    gen = request.app.state.jobs.stream_sse(job_id)
    return StreamingResponse(gen, media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
