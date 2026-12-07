/**
 * Typed client for the FastAPI backend.
 *
 * All network access goes through here so error shapes, base URL and future
 * auth headers are handled in one place.
 */

import { readVisitorKey } from "@/lib/visitorKey";
import type {
  GeometryReport,
  ThicknessMap,
  AnalysisConfigPayload,
  AnalysisJob,
  ApiErrorBody,
  Capabilities,
  HealthResponse,
  UploadRecord,
} from "@/types/api";

/** The signed-in account, as `/auth/me` returns it. */
export interface AuthUser {
  id: string;
  name: string;
  email: string;
}

/**
 * Fired when the backend says nobody is signed in (session expired, signed
 * out in another tab). The auth provider listens and sends the visitor to the
 * sign-in page instead of leaving every screen showing an error.
 */
export const UNAUTHENTICATED_EVENT = "aieda:unauthenticated";

function announceUnauthenticated(path: string) {
  // `/auth/me` answering 401 is the normal "signed out" state, not an event.
  if (typeof window !== "undefined" && !path.startsWith("/auth/")) {
    window.dispatchEvent(new Event(UNAUTHENTICATED_EVENT));
  }
}

/**
 * Where the browser sends API calls.
 *
 * Local development talks to uvicorn on :8000 (set in `.env.local`). A hosted
 * build leaves it unset and calls its own origin: `next.config.ts` proxies
 * `/api/*` to the backend, so the session cookie stays first-party.
 */
export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  (process.env.NODE_ENV === "production" ? "" : "http://localhost:8000");

const API_PREFIX = "/api/v1";

/** An error the backend described, or a transport failure we could not reach past. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly detail?: string;

  constructor(message: string, status: number, code: string, detail?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.detail = detail;
  }

  /** True when the backend could not be reached at all. */
  get isNetworkError() {
    return this.status === 0;
  }
}

async function toApiError(response: Response): Promise<ApiError> {
  let message = `Request failed with status ${response.status}.`;
  let code = "http_error";
  let detail: string | undefined;

  try {
    const body = (await response.json()) as ApiErrorBody & { detail?: unknown };
    if (body?.error) {
      message = body.error.message;
      code = body.error.code;
      detail = body.error.detail ?? undefined;
    } else if (Array.isArray(body?.detail)) {
      // FastAPI's own request-validation shape.
      code = "validation_error";
      message = "The request was rejected as invalid.";
      detail = body.detail
        .map((d: { msg?: string }) => d?.msg)
        .filter(Boolean)
        .join("; ");
    }
  } catch {
    // Non-JSON error body; keep the generic message.
  }

  return new ApiError(message, response.status, code, detail);
}

/**
 * The visitor's own key, when they have set one.
 *
 * Attached only to requests that trigger an AI review, so a key is never sent
 * to endpoints that have no use for it.
 */
function aiHeaders(): Record<string, string> {
  if (typeof window === "undefined") return {};
  const key = readVisitorKey();
  return key ? { "X-AI-Api-Key": key } : {};
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${API_PREFIX}${path}`, {
      ...init,
      // The session is an HttpOnly cookie set by the API; send it along.
      credentials: "include",
      headers: {
        Accept: "application/json",
        ...(init?.headers ?? {}),
      },
    });
  } catch {
    throw new ApiError(
      "Could not reach the analysis backend.",
      0,
      "network_error",
      `Check that the API is running at ${API_BASE_URL || "this site's /api proxy"}.`,
    );
  }

  if (response.status === 401) announceUnauthenticated(path);
  if (!response.ok) throw await toApiError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  health: () => request<HealthResponse>("/health"),

  me: () => request<AuthUser>("/auth/me"),

  signIn: (email: string, password: string) =>
    request<AuthUser>("/auth/login", json({ email, password })),

  signUp: (name: string, email: string, password: string) =>
    request<AuthUser>("/auth/signup", json({ name, email, password })),

  signOut: () => request<void>("/auth/logout", { method: "POST" }),

  capabilities: () => request<Capabilities>("/capabilities"),

  listUploads: () => request<UploadRecord[]>("/uploads"),

  getUpload: (id: string) => request<UploadRecord>(`/uploads/${id}`),

  /** Wall thickness per triangle of the viewer mesh. */
  getThickness: (id: string) => request<ThicknessMap>(`/uploads/${id}/thickness`),

  /** Binary STL of a stored model for the 3D viewer. */
  meshUrl: (id: string) => `${API_BASE_URL}${API_PREFIX}/uploads/${id}/mesh`,

  /** Measure a stored model with the OCCT engine (cached server-side). */
  getGeometry: (id: string) => request<GeometryReport>(`/uploads/${id}/geometry`),

  deleteUpload: (id: string) =>
    request<void>(`/uploads/${id}`, { method: "DELETE" }),

  listAnalyses: () => request<AnalysisJob[]>("/analyses"),

  getAnalysis: (id: string) => request<AnalysisJob>(`/analyses/${id}`),

  /** PDF engineering report for an analysis, built from its stored results. */
  reportUrl: (id: string) => `${API_BASE_URL}${API_PREFIX}/analyses/${id}/report`,

  createAnalysis: (payload: {
    upload_id: string;
    name?: string | null;
    config: AnalysisConfigPayload;
  }) =>
    request<AnalysisJob>("/analyses", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...aiHeaders() },
      body: JSON.stringify(payload),
    }),
};

/**
 * Hosts cap one request body (Vercel: 4.5 MB). Files up to this size go in one
 * request; larger ones are sent in parts of this size and joined by the API.
 */
const MAX_REQUEST_BYTES = 4_000_000;

type XhrResult = { status: number; body: unknown };

/** One request with upload progress; rejects only when the network fails. */
function sendWithProgress(
  method: string,
  url: string,
  body: XMLHttpRequestBodyInit,
  options: {
    headers?: Record<string, string>;
    onProgress?: (loaded: number) => void;
    signal?: AbortSignal;
  } = {},
): Promise<XhrResult> {
  return new Promise<XhrResult>((resolve, reject) => {
    if (options.signal?.aborted) {
      reject(new ApiError("Upload cancelled.", 0, "aborted"));
      return;
    }
    const xhr = new XMLHttpRequest();
    xhr.open(method, url);
    xhr.responseType = "json";
    xhr.withCredentials = true;
    for (const [name, value] of Object.entries(options.headers ?? {})) {
      xhr.setRequestHeader(name, value);
    }

    xhr.upload.addEventListener("progress", (event) => {
      if (event.lengthComputable) options.onProgress?.(event.loaded);
    });
    xhr.addEventListener("load", () => resolve({ status: xhr.status, body: xhr.response }));
    xhr.addEventListener("error", () =>
      reject(
        new ApiError(
          "Could not reach the analysis backend.",
          0,
          "network_error",
          `Check that the API is running at ${API_BASE_URL || "this site's /api proxy"}.`,
        ),
      ),
    );
    xhr.addEventListener("abort", () => reject(new ApiError("Upload cancelled.", 0, "aborted")));

    options.signal?.addEventListener("abort", () => xhr.abort());
    xhr.send(body);
  });
}

/** Turn a non-2xx upload response into the error the UI shows. */
function uploadError(result: XhrResult, path: string): ApiError {
  const body = result.body as ApiErrorBody | null;
  if (result.status === 401) announceUnauthenticated(path);
  if (result.status === 413 && !body?.error) {
    // Rejected by the host before reaching the API, so there is no JSON body.
    return new ApiError(
      "The file is too large for a single request.",
      413,
      "payload_too_large",
    );
  }
  return new ApiError(
    body?.error?.message ?? `Upload failed with status ${result.status}.`,
    result.status,
    body?.error?.code ?? "http_error",
    body?.error?.detail ?? undefined,
  );
}

const ok = (result: XhrResult) => result.status >= 200 && result.status < 300;

/** A random id for one multi-part upload (32 hex characters). */
function newUploadSession(): string {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

/**
 * Upload a CAD file with progress reporting.
 *
 * Uses XMLHttpRequest rather than fetch because upload progress events are not
 * available on fetch in browsers. Progress here is genuine bytes-sent, not an
 * animation. Files over `MAX_REQUEST_BYTES` are sent in parts, one after
 * another, and progress covers the whole file.
 */
export async function uploadCadFile(
  file: File,
  handlers: {
    onProgress?: (percent: number) => void;
    signal?: AbortSignal;
  } = {},
): Promise<UploadRecord> {
  const { onProgress, signal } = handlers;
  const report = (sent: number) =>
    onProgress?.(Math.min(99, Math.round((sent / Math.max(1, file.size)) * 100)));

  if (file.size <= MAX_REQUEST_BYTES) {
    const form = new FormData();
    form.append("file", file);
    const result = await sendWithProgress("POST", `${API_BASE_URL}${API_PREFIX}/uploads`, form, {
      onProgress: report,
      signal,
    });
    if (!ok(result)) throw uploadError(result, "/uploads");
    onProgress?.(100);
    return result.body as UploadRecord;
  }

  const session = newUploadSession();
  const partsUrl = `${API_BASE_URL}${API_PREFIX}/uploads/parts/${session}`;
  const count = Math.ceil(file.size / MAX_REQUEST_BYTES);

  for (let index = 0; index < count; index += 1) {
    const start = index * MAX_REQUEST_BYTES;
    const part = file.slice(start, start + MAX_REQUEST_BYTES);
    const result = await sendWithProgress("PUT", `${partsUrl}/${index}`, part, {
      headers: { "Content-Type": "application/octet-stream" },
      onProgress: (loaded) => report(start + loaded),
      signal,
    });
    if (!ok(result)) throw uploadError(result, "/uploads");
  }

  const done = await sendWithProgress(
    "POST",
    `${partsUrl}/complete`,
    JSON.stringify({ filename: file.name, parts: count }),
    { headers: { "Content-Type": "application/json" }, signal },
  );
  if (!ok(done)) throw uploadError(done, "/uploads");
  onProgress?.(100);
  return done.body as UploadRecord;
}
