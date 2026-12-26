import type { JobRecord } from "../types";

export class ApiError extends Error {
  status: number;
  code: string;
  details: any;

  constructor(message: string, status: number, code = "ERROR", details: any = null) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

function buildHeaders(extra?: Record<string, string>): Record<string, string> {
  return { ...(extra || {}) };
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const isForm = options.body instanceof FormData;
  const baseHeaders: Record<string, string> = isForm ? {} : { "Content-Type": "application/json" };
  const res = await fetch(path, {
    ...options,
    credentials: "include",
    headers: buildHeaders({
      ...baseHeaders,
      ...(options.headers as Record<string, string> | undefined),
    }),
  });

  if (!res.ok) {
    let payload: any = null;
    try {
      payload = await res.json();
    } catch {
      payload = { error: res.statusText };
    }
    const detail = payload?.detail ?? payload;
    let msg: string;
    if (Array.isArray(detail)) {
      msg = detail.map((d: any) => `${(d.loc || []).slice(1).join(".")}: ${d.msg}`).join("; ") || `请求参数错误 (${res.status})`;
    } else {
      msg = detail?.error || payload?.error || `请求失败 (${res.status})`;
    }
    const code = (!Array.isArray(detail) && (detail?.code || payload?.code)) || "HTTP_ERROR";
    throw new ApiError(msg, res.status, code, !Array.isArray(detail) ? (detail?.details || payload?.details) : detail);
  }

  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    return (await res.json()) as T;
  }
  return (await res.blob()) as unknown as T;
}

export async function apiDownload(path: string, body: any, fallbackFilename: string): Promise<void> {
  const res = await fetch(path, {
    method: "POST",
    credentials: "include",
    headers: buildHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    let msg = `导出失败 (${res.status})`;
    let code = "HTTP_ERROR";
    let details: any = null;
    try {
      const p = await res.json();
      const detail = p?.detail || p;
      msg = detail?.error || p?.error || msg;
      code = detail?.code || p?.code || code;
      details = detail?.details || p?.details || null;
    } catch {
      // ignore
    }
    throw new ApiError(msg, res.status, code, details);
  }
  const blob = await res.blob();
  const cd = res.headers.get("content-disposition") || "";
  const m = cd.match(/filename="?([^"]+)"?/i);
  const filename = m?.[1] || fallbackFilename;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function watchJob(
  jobId: string,
  onUpdate: (job: JobRecord) => void,
  onDone: (job: JobRecord) => void
): () => void {
  let closed = false;
  let pollTimer: ReturnType<typeof setInterval> | null = null;
  const stopAll = () => {
    closed = true;
    es.close();
    if (pollTimer !== null) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
  };
  const fallbackPoll = () => {
    if (closed || pollTimer !== null) return;
    let attempts = 0;
    pollTimer = setInterval(async () => {
      attempts += 1;
      try {
        const rec = await apiRequest<JobRecord>(`/api/v1/jobs/${jobId}`);
        onUpdate(rec);
        if (rec.status === "succeeded" || rec.status === "failed") {
          stopAll();
          onDone(rec);
          return;
        }
      } catch {
        // ignore transient error
      }
      if (attempts >= 24) {
        stopAll();
        onDone({ job_id: jobId, kind: "timeout", label: "后台任务", status: "failed", created_at: "", started_at: "", finished_at: "", result: null, error: "任务状态轮询超时，请稍后刷新页面查看。" });
      }
    }, 1500);
  };

  const es = new EventSource(`/api/v1/jobs/${jobId}/events`, { withCredentials: true });
  es.addEventListener("status", (ev) => {
    try {
      onUpdate(JSON.parse((ev as MessageEvent).data));
    } catch {
      // ignore
    }
  });
  es.addEventListener("done", (ev) => {
    try {
      const rec = JSON.parse((ev as MessageEvent).data);
      onUpdate(rec);
      onDone(rec);
    } finally {
      stopAll();
    }
  });
  es.addEventListener("timeout", () => {
    stopAll();
    onDone({ job_id: jobId, kind: "timeout", label: "后台任务", status: "failed", created_at: "", started_at: "", finished_at: "", result: null, error: "后台任务超时，请稍后刷新查看。" });
  });
  es.addEventListener("error", () => {
    es.close();
    fallbackPoll();
  });
  return stopAll;
}

export function getErrorMessage(err: unknown): string {
  return err instanceof Error ? err.message : String(err);
}

export async function runWithNotify<T>(
  fn: () => Promise<T>,
  onNotify: (msg: string, tone?: "ok" | "error") => void,
  successMsg?: string | ((res: T) => string)
): Promise<T | undefined> {
  try {
    const res = await fn();
    if (successMsg) {
      onNotify(typeof successMsg === "function" ? successMsg(res) : successMsg);
    }
    return res;
  } catch (err) {
    onNotify(getErrorMessage(err), "error");
    return undefined;
  }
}
