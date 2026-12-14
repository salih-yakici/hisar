import { afterEach, describe, expect, it, vi } from "vitest"

import { api } from "@/lib/api-client"
import { ApiError } from "@/lib/api-error"

function mockFetch(status: number, body: unknown, headers: Record<string, string> = {}) {
  const fn = vi.fn().mockResolvedValue(
    new Response(body === null ? null : JSON.stringify(body), {
      status,
      headers: { "content-type": "application/json", ...headers },
    })
  )
  vi.stubGlobal("fetch", fn)
  return fn
}

afterEach(() => vi.unstubAllGlobals())

describe("api-client", () => {
  it("GET: CSRF başlığı yok, /api öneki, aynı köken çerezi", async () => {
    const fetch = mockFetch(200, { ok: 1 })
    await api.get("/tenants/me")
    const [url, init] = fetch.mock.calls[0]
    expect(url).toBe("/api/tenants/me")
    expect(init.credentials).toBe("same-origin")
    expect(init.headers["X-Hisar-CSRF"]).toBeUndefined()
  })

  it("GET dışı istekler CSRF başlığı taşır", async () => {
    const fetch = mockFetch(201, { id: 1 })
    await api.post("/api-keys", { name: "prod" }, { headers: { "Idempotency-Key": "abcdefgh1" } })
    const [, init] = fetch.mock.calls[0]
    expect(init.headers["X-Hisar-CSRF"]).toBe("1")
    expect(init.headers["Idempotency-Key"]).toBe("abcdefgh1")
    expect(JSON.parse(init.body)).toEqual({ name: "prod" })
  })

  it("standart hata biçimi ApiError'a çevrilir", async () => {
    mockFetch(409, { error: { code: "slug_taken", message: "x", request_id: "r1" } })
    await expect(api.post("/signup", {})).rejects.toMatchObject({ status: 409, code: "slug_taken", requestId: "r1" })
  })

  it("sunucu iletisi ApiError'da taşınır (gösterimi lib/errors.ts'in işi, KYR)", async () => {
    mockFetch(400, {
      error: {
        code: "content_blocked",
        message: "Yardımcı olamıyorum.",
        request_id: "r",
        details: [{ field: "message", issue: "tenant" }],
      },
    })
    const err = (await api.post("/x", {}).catch((e: unknown) => e)) as ApiError
    expect(err.serverMessage).toBe("Yardımcı olamıyorum.")
    mockFetch(409, { error: { code: "slug_taken", request_id: "r" } })
    const bare = (await api.post("/x", {}).catch((e: unknown) => e)) as ApiError
    expect(bare.serverMessage).toBeNull()
  })

  it("doğrulama ayrıntıları taşınır", async () => {
    mockFetch(422, {
      error: { code: "validation_error", message: "x", request_id: "r", details: [{ field: "slug", issue: "x" }] },
    })
    const err = (await api.post("/signup", {}).catch((e: unknown) => e)) as ApiError
    expect(err).toBeInstanceOf(ApiError)
    expect(err.details).toEqual([{ field: "slug", issue: "x" }])
  })

  it("biçimsiz yanıt ve ağ hatası güvenli kodlara düşer", async () => {
    mockFetch(502, null, { "x-request-id": "r9" })
    await expect(api.get("/x")).rejects.toMatchObject({ code: "service_unavailable", requestId: "r9" })
    mockFetch(500, null)
    await expect(api.get("/x")).rejects.toMatchObject({ code: "unexpected_error" })
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")))
    await expect(api.get("/x")).rejects.toMatchObject({ code: "network_error", status: 0 })
  })

  it("hata gövdesinde biçimsiz alan yok sayılır: kod yedeğe, istek kimliği başlığa düşer", async () => {
    mockFetch(503, { error: { code: 7, request_id: ["x"], details: "y" } }, { "x-request-id": "r7" })
    await expect(api.get("/x")).rejects.toMatchObject({ code: "service_unavailable", requestId: "r7", details: [] })
  })

  it("204 gövdesiz yanıt", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 204 })))
    await expect(api.delete("/users/1")).resolves.toBeUndefined()
  })
})
