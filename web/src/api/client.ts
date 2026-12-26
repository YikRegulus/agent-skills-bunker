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

const ACTOR_KEY = "bunker_actor";
const ADMIN_TOKEN_KEY = "bunker_admin_token";

export function getStoredActor(): string {
  try {
    return localStorage.getItem(ACTOR_KEY) || "";
  } catch {
    return "";
  }
}

export function setStoredActor(actor: string): void {
  try {
    localStorage.setItem(ACTOR_KEY, actor.trim());
  } catch {
    // ignore storage errors
  }
}

export function getStoredAdminToken(): string {
  try {
    return sessionStorage.getItem(ADMIN_TOKEN_KEY) || "";
  } catch {
    return "";
  }
}

export function setStoredAdminToken(token: string): void {
  try {
    if (token) sessionStorage.setItem(ADMIN_TOKEN_KEY, token);
    else sessionStorage.removeItem(ADMIN_TOKEN_KEY);
  } catch {
    // ignore
  }
}

function buildHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...(extra || {}) };
  const actor = getStoredActor();
  if (actor) headers["X-Bunker-Actor"] = actor;
  const adminTok = getStoredAdminToken();
  if (adminTok) headers["X-Bunker-Admin-Token"] = adminTok;
  return headers;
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
    const detail = payload?.detail || payload;
    const msg = detail?.error || payload?.error || `请求失败 (${res.status})`;
    const code = detail?.code || payload?.code || "HTTP_ERROR";
    throw new ApiError(msg, res.status, code, detail?.details || payload?.details);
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
    try {
      const p = await res.json();
      msg = p?.error || p?.detail?.error || msg;
    } catch {
      // ignore
    }
    throw new ApiError(msg, res.status);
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
      es.close();
    }
  });
  es.addEventListener("error", () => {
    es.close();
  });
  return () => es.close();
}
