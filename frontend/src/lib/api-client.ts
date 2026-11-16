/**
 * portal-api'ye TEK giriş noktası (ANAYASA §4.1 kural 4).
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
      body?.error?.details ?? []
    )
  }
  return payload as T
}

/** Metin dönen GET (ör. YAML indirme): başarıda gövde metni; hata apiRequest ile aynı biçimde ApiError. */
export async function apiText(path: string): Promise<string> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, { credentials: "same-origin" })
  } catch {
    throw new ApiError(0, "network_error", null)
  }
  if (response.ok) return response.text()
  const body = (await response.json().catch(() => null)) as Partial<ApiErrorBody> | null
  throw new ApiError(
    response.status,
    body?.error?.code ?? "unexpected_error",
    body?.error?.request_id ?? response.headers.get("x-request-id"),
    body?.error?.details ?? []
  )
}

/** İkili yanıt dönen POST (ör. seslendirme): başarıda gövde Blob; hata apiRequest ile aynı biçimde ApiError. */
export async function apiBlob(path: string, body: unknown, signal?: AbortSignal): Promise<Blob> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Hisar-CSRF": "1" },
      credentials: "same-origin",
      body: JSON.stringify(body),
      signal,
    })
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause
    throw new ApiError(0, "network_error", null)
  }
  if (response.ok) return response.blob()
  const payload = (await response.json().catch(() => null)) as Partial<ApiErrorBody> | null
  const fallback = response.status >= 502 && response.status <= 504 ? "service_unavailable" : "unexpected_error"
  throw new ApiError(
    response.status,
    payload?.error?.code ?? fallback,
    payload?.error?.request_id ?? response.headers.get("x-request-id"),
    payload?.error?.details ?? []
  )
}

export const api = {
  get: <T>(path: string, o?: RequestOptions) => apiRequest<T>("GET", path, o),
  post: <T>(path: string, body?: unknown, o?: RequestOptions) => apiRequest<T>("POST", path, { ...o, body }),
  patch: <T>(path: string, body?: unknown, o?: RequestOptions) => apiRequest<T>("PATCH", path, { ...o, body }),
  put: <T>(path: string, body?: unknown, o?: RequestOptions) => apiRequest<T>("PUT", path, { ...o, body }),
  delete: <T>(path: string, o?: RequestOptions) => apiRequest<T>("DELETE", path, o),
}

/**
 * Çok parçalı dosya yükleme, ilerleme bildirimiyle (fetch yükleme ilerlemesi vermez → XHR).
 * apiRequest ile aynı kurallar: CSRF başlığı, aynı köken çerezi, hata → ApiError.
 */
export function apiUpload<T>(
  path: string,
  file: File,
  options: {
    onProgress?: (fraction: number) => void
    signal?: AbortSignal
    headers?: Record<string, string>
    /** Dosyanın yanında gönderilecek metin alanları (çok parçalı gövde) */
    fields?: Record<string, string>
  } = {}
): Promise<T> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open("POST", `${API_BASE}${path}`)
    xhr.withCredentials = true
    xhr.setRequestHeader("X-Hisar-CSRF", "1")
    xhr.setRequestHeader("Accept", "application/json")
    for (const [name, value] of Object.entries(options.headers ?? {})) xhr.setRequestHeader(name, value)
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) options.onProgress?.(e.loaded / e.total)
    }
    xhr.onerror = () => reject(new ApiError(0, "network_error", null))
    xhr.onabort = () => reject(new DOMException("Yükleme iptal edildi", "AbortError"))
    xhr.onload = () => {
      let payload: unknown
      try {
        payload = xhr.responseText ? JSON.parse(xhr.responseText) : null
      } catch {
        payload = null
      }
      if (xhr.status >= 200 && xhr.status < 300) return resolve(payload as T)
      const body = payload as Partial<ApiErrorBody> | null
      const fallback = xhr.status >= 502 && xhr.status <= 504 ? "service_unavailable" : "unexpected_error"
      reject(
        new ApiError(
          xhr.status,
          body?.error?.code ?? fallback,
          body?.error?.request_id ?? null,
          body?.error?.details ?? []
        )
      )
    }
    options.signal?.addEventListener("abort", () => xhr.abort(), { once: true })
    const form = new FormData()
    for (const [name, value] of Object.entries(options.fields ?? {})) form.append(name, value)
    form.append("file", file, file.name)
    xhr.send(form)
  })
}

/** Akış olayları (portal-api SSE, docs/03 › Akış). Son olay `done` (yetkili cevap) ya da `error`. */
export type StreamEvent =
  | { type: "delta"; text: string }
  | {
      type: "step"
      tool: string
      ok: boolean
      arguments: Record<string, unknown>
      error?: string | null
      pending?: boolean
      message?: string | null
      count?: number | null
      empty?: boolean
      dry_run?: boolean
      link?: string | null
      output?: string | null
      duration_ms?: number | null
      catalog?: string | null
      title?: string | null
    }
  | { type: "queued"; position: number } // ADR-087: kurumun kapısı dolu, koşu sırada
  | { type: "status"; text: string } // araç başladı: kurumun bekleme ifadesinden durum satırı (göç 0096)
  | ({ type: "done" } & Record<string, unknown>)
  | { type: "error"; code: string; message: string; details?: { field: string; issue: string }[] }

/**
 * POST + SSE: olaylar geldikçe `onEvent`; `done` gövdesini döner. Akış başlamadan hata → ApiError (aynı
 * eşleme); akış ortasındaki `error` olayı → ApiError(502, kod).
 */
export async function apiStream<T>(
  path: string,
  body: unknown,
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal
): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: { Accept: "text/event-stream", "Content-Type": "application/json", "X-Hisar-CSRF": "1" },
      credentials: "same-origin",
      body: JSON.stringify(body),
      signal,
    })
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause
    throw new ApiError(0, "network_error", null)
  }
  if (!response.ok || !response.body) {
    const payload = (await response.json().catch(() => null)) as Partial<ApiErrorBody> | null
    const fallback = response.status >= 502 && response.status <= 504 ? "service_unavailable" : "unexpected_error"
    throw new ApiError(
      response.status,
      payload?.error?.code ?? fallback,
      payload?.error?.request_id ?? response.headers.get("x-request-id"),
      payload?.error?.details ?? []
    )
  }
  const requestId = response.headers.get("x-request-id")
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ""
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += value
    let cut: number
    while ((cut = buffer.indexOf("\n\n")) >= 0) {
      const block = buffer.slice(0, cut)
      buffer = buffer.slice(cut + 2)
      if (!block.startsWith("data: ")) continue
      const event = JSON.parse(block.slice(6)) as StreamEvent
      if (event.type === "error") throw new ApiError(502, event.code, requestId, event.details ?? [])
      onEvent(event)
      if (event.type === "done") return event as unknown as T // `type` alanı ChatOut'ta yok sayılır
    }
  }
  throw new ApiError(502, "assistant_unavailable", requestId)
}
