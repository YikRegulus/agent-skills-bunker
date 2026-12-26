"""Lightweight in-memory background job runner with async SSE progress streaming and graceful shutdown."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import json
import logging
import threading
import time
from typing import Any, AsyncIterator, Callable
import uuid

from ..models import SkillBunkerError, now_iso

logger = logging.getLogger("agent_skills_bunker.jobs")


@dataclass
class JobRecord:
    job_id: str
    kind: str
    label: str
    status: str = "queued"  # queued | running | succeeded | failed
    created_at: str = field(default_factory=now_iso)
    started_at: str = ""
    finished_at: str = ""
    result: Any = None
    error: str = ""
    error_code: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "kind": self.kind,
            "label": self.label,
            "status": self.status,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "result": self.result,
            "error": self.error,
            "error_code": self.error_code,
        }


class JobManager:
    def __init__(self, max_workers: int = 4) -> None:
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="bunker-job")
        self._lock = threading.Lock()
        self._jobs: dict[str, JobRecord] = {}
        self._order: list[str] = []

    def _evict_completed_locked(self) -> None:
        if len(self._order) <= 100:
            return
        remaining: list[str] = []
        excess = len(self._order) - 100
        for jid in self._order:
            rec = self._jobs.get(jid)
            if excess > 0 and rec is not None and rec.status in ("succeeded", "failed"):
                self._jobs.pop(jid, None)
                excess -= 1
            else:
                remaining.append(jid)
        self._order = remaining

    def submit(self, kind: str, label: str, fn: Callable[[], Any]) -> JobRecord:
        job_id = f"job-{uuid.uuid4().hex[:10]}"
        rec = JobRecord(job_id=job_id, kind=kind, label=label)
        with self._lock:
            self._jobs[job_id] = rec
            self._order.append(job_id)
            self._evict_completed_locked()

        def _runner() -> None:
            with self._lock:
                rec.status = "running"
                rec.started_at = now_iso()
            try:
                res = fn()
                with self._lock:
                    rec.status = "succeeded"
                    rec.result = res
                    rec.finished_at = now_iso()
            except SkillBunkerError as exc:
                with self._lock:
                    rec.status = "failed"
                    rec.error = exc.message
                    rec.error_code = str(exc.exit_code)
                    rec.result = exc.details or None
                    rec.finished_at = now_iso()
            except Exception as exc:
                logger.exception("Background job %s (%s) failed unexpectedly", job_id, kind)
                with self._lock:
                    rec.status = "failed"
                    rec.error = str(exc)
                    rec.error_code = "1"
                    rec.finished_at = now_iso()

        self._pool.submit(_runner)
        return rec

    def shutdown(self, *, wait: bool = True) -> None:
        self._pool.shutdown(wait=wait)

    def get(self, job_id: str) -> JobRecord | None:
        with self._lock:
            return self._jobs.get(job_id)

    def list_recent(self, limit: int = 30) -> list[dict[str, Any]]:
        capped = max(1, min(200, int(limit)))
        with self._lock:
            ids = list(reversed(self._order[-capped:]))
            return [self._jobs[jid].to_dict() for jid in ids if jid in self._jobs]

    async def stream_sse_async(self, job_id: str, timeout_s: float = 120.0) -> AsyncIterator[str]:
        deadline = time.monotonic() + timeout_s
        last_status = ""
        while time.monotonic() < deadline:
            rec = self.get(job_id)
            if rec is None:
                yield f"event: error\ndata: {json.dumps({'error': 'Job not found'}, ensure_ascii=False)}\n\n"
                return
            if rec.status != last_status:
                last_status = rec.status
                yield f"event: status\ndata: {json.dumps(rec.to_dict(), ensure_ascii=False)}\n\n"
            if rec.status in ("succeeded", "failed"):
                yield f"event: done\ndata: {json.dumps(rec.to_dict(), ensure_ascii=False)}\n\n"
                return
            await asyncio.sleep(0.25)
        yield f"event: timeout\ndata: {json.dumps({'job_id': job_id, 'status': 'timeout'}, ensure_ascii=False)}\n\n"
