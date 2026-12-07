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
 * Upload a CAD file with progress reporting.
 *
 * Uses XMLHttpRequest rather than fetch because upload progress events are not
 * available on fetch in browsers. Progress here is genuine bytes-sent, not an
 * animation.
 */
export function uploadCadFile(
  file: File,
  handlers: {
    onProgress?: (percent: number) => void;
    signal?: AbortSignal;
  } = {},
): Promise<UploadRecord> {
  const { onProgress, signal } = handlers;

  return new Promise<UploadRecord>((resolve, reject) => {
    const form = new FormData();
    form.append("file", file);

    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}${API_PREFIX}/uploads`);
    xhr.responseType = "json";
    xhr.withCredentials = true;

    xhr.upload.addEventListener("progress", (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    });

    xhr.addEventListener("load", () => {
      const body = xhr.response as (ApiErrorBody & UploadRecord) | null;
      if (xhr.status === 401) announceUnauthenticated("/uploads");
      if (xhr.status >= 200 && xhr.status < 300) {
        onProgress?.(100);
        resolve(body as UploadRecord);
        return;
      }
      reject(
        new ApiError(
          body?.error?.message ?? `Upload failed with status ${xhr.status}.`,
          xhr.status,
          body?.error?.code ?? "http_error",
          body?.error?.detail ?? undefined,
        ),
      );
    });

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

    xhr.addEventListener("abort", () =>
      reject(new ApiError("Upload cancelled.", 0, "aborted")),
    );

    signal?.addEventListener("abort", () => xhr.abort());
    xhr.send(form);
  });
}
