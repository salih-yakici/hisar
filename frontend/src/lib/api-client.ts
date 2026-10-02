/**
 * portal-api'ye TEK giriş noktası (docs/14 › Frontend kural 4).
 *
 * - Aynı köken: /api/* → portal-api (Vite proxy yerelde, ters proxy sunucuda); çerez otomatik.
 * - GET dışı her istekte X-Hisar-CSRF (docs/03 › Oturum ve CSRF).
 * - Hata gövdesi standart biçimden ApiError'a çevrilir; ham mesaj kullanıcıya gösterilmez,
 *   Türkçe karşılık lib/errors.ts'ten gelir.
 */
import { API_BASE } from "@/lib/auth-urls"
import { ApiError, type ApiErrorBody } from "@/lib/api-error"

export { ApiError }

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
    // Gövdesiz 502/503/504: proxy arka uca ulaşamadı (servis kapalı / yeniden başlıyor)
    const fallback = response.status >= 502 && response.status <= 504 ? "service_unavailable" : "unexpected_error"
    throw new ApiError(
      response.status,
      body?.error?.code ?? fallback,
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
