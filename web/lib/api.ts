// The one HTTP client. Unwraps the backend's {data, error, meta} envelope, attaches the
// bearer token, and on an expired token refreshes once and retries.

import { clearTokens, getAccessToken, getRefreshToken, saveTokens } from "./auth";
import type { Envelope, TokenPair } from "./types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8080/api/v1";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details?: unknown,
  ) {
    super(message);
  }
}

export interface ApiResult<T> {
  data: T;
  meta: Record<string, unknown>;
}

type Method = "GET" | "POST" | "PUT" | "DELETE";

let refreshing: Promise<boolean> | null = null;

async function refreshTokens(): Promise<boolean> {
  const refresh = getRefreshToken();
  if (!refresh) return false;
  // One refresh at a time: parallel 401s share the same attempt.
  refreshing ??= fetch(`${API_URL}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
  })
    .then(async (res) => {
      if (!res.ok) return false;
      const body = (await res.json()) as Envelope<TokenPair>;
      if (!body.data) return false;
      saveTokens(body.data);
      return true;
    })
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

async function send(method: Method, path: string, body?: unknown): Promise<Response> {
  const token = getAccessToken();
  return fetch(`${API_URL}${path}`, {
    method,
    headers: {
      ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
}

export async function request<T>(method: Method, path: string, body?: unknown): Promise<ApiResult<T>> {
  let res: Response;
  try {
    res = await send(method, path, body);
    if (res.status === 401 && getRefreshToken() && (await refreshTokens())) {
      res = await send(method, path, body);
    }
  } catch {
    throw new ApiError(0, "network_error", "Server bilan aloqa yoʻq. Internetni tekshiring.");
  }

  let envelope: Envelope<T> | null = null;
  try {
    envelope = (await res.json()) as Envelope<T>;
  } catch {
    // non-JSON body (proxy error page etc.)
  }

  if (!res.ok || !envelope || envelope.error) {
    if (res.status === 401) {
      clearTokens();
      if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
        // Deliberately a full reload (not router.push): this module is not a component, and
        // a reload also drops every cached patient record from memory after logout/expiry.
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination
        window.location.assign("/login");
      }
    }
    const err = envelope?.error;
    throw new ApiError(res.status, err?.code ?? "http_error", err?.message ?? res.statusText, err?.details);
  }
  return { data: envelope.data as T, meta: envelope.meta ?? {} };
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  put: <T>(path: string, body: unknown) => request<T>("PUT", path, body),
};

/** First human-readable message from a 422 validation error, else the error message. */
export function errorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return "Kutilmagan xatolik yuz berdi.";
  if (error.code === "validation_error" && Array.isArray(error.details)) {
    const first = error.details[0] as { msg?: string; loc?: unknown[] } | undefined;
    if (first?.msg) return first.msg.replace(/^Value error, /, "");
  }
  return error.message;
}
