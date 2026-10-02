/**
 * portal-api'ye TEK giriş noktası (docs/14 › Frontend kural 4).
 *
 * - Aynı köken: /api/* → portal-api (Vite proxy yerelde, ters proxy sunucuda); çerez otomatik.
 * - GET dışı her istekte X-Hisar-CSRF (docs/03 › Oturum ve CSRF).
 * - Hata gövdesi standart biçimden ApiError'a çevrilir; ham mesaj kullanıcıya gösterilmez,
 *   Türkçe karşılık lib/errors.ts'ten gelir.
 */
export const API_BASE = "/api"

export interface ApiErrorBody {
  error: { code: string; message: string; request_id: string; details?: { field: string; issue: string }[] }
}

export class ApiError extends Error {
  readonly code: string
  readonly status: number
  readonly requestId: string | null
  readonly details: { field: string; issue: string }[]

  constructor(status: number, code: string, requestId: string | null, details: ApiError["details"] = []) {
    super(code)
    this.name = "ApiError"
    this.status = status
    this.code = code
    this.requestId = requestId
    this.details = details
  }
}

type Method = "GET" | "POST" | "PATCH" | "PUT" | "DELETE"

export interface RequestOptions {
  body?: unknown
  headers?: Record<string, string>
  signal?: AbortSignal
}

export async function apiRequest<T>(method: Method, path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json", ...options.headers }
  if (method !== "GET") headers["X-Hisar-CSRF"] = "1"
  if (options.body !== undefined) headers["Content-Type"] = "application/json"

  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      credentials: "same-origin",
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: options.signal,
    })
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause
    throw new ApiError(0, "network_error", null)
  }

  if (response.status === 204) return undefined as T
  const payload: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const body = payload as Partial<ApiErrorBody> | null
    throw new ApiError(
      response.status,
      body?.error?.code ?? "unexpected_error",
      body?.error?.request_id ?? response.headers.get("x-request-id"),
      body?.error?.details ?? [],
    )
  }
  return payload as T
}

export const api = {
  get: <T>(path: string, o?: RequestOptions) => apiRequest<T>("GET", path, o),
  post: <T>(path: string, body?: unknown, o?: RequestOptions) => apiRequest<T>("POST", path, { ...o, body }),
  patch: <T>(path: string, body?: unknown, o?: RequestOptions) => apiRequest<T>("PATCH", path, { ...o, body }),
  delete: <T>(path: string, o?: RequestOptions) => apiRequest<T>("DELETE", path, o),
}

/** Keycloak girişine tam sayfa yönlendirme; dönüşte aynı yere gelinir. */
export function loginUrl(next: string = window.location.pathname + window.location.search, register = false) {
  return `${API_BASE}/auth/${register ? "register" : "login"}?next=${encodeURIComponent(next)}`
}
