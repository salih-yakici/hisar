import { act, renderHook } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { ApiError } from "@/lib/api-error"
import { useIdempotencyKey } from "./use-idempotency-key"

/** Hatadan sonra anahtar değişti mi */
function renews(error: unknown) {
  const { result } = renderHook(() => useIdempotencyKey())
  const first = result.current.key
  act(() => result.current.afterError(error))
  return result.current.key !== first
}
const api = (status: number, code = "x") => new ApiError(status, code, null)

describe("useIdempotencyKey", () => {
  it("anahtar yeniden çizimde aynı kalır; yenileme yeni anahtarı hemen döner", () => {
    const { result, rerender } = renderHook(() => useIdempotencyKey())
    const first = result.current.key
    rerender()
    expect(result.current.key).toBe(first)
    let next = ""
    act(() => void (next = result.current.renew()))
    expect(next).not.toBe(first)
    expect(result.current.key).toBe(next)
  })

  it.each([
    ["ağ hatası", api(0, "network_error")],
    ["500", api(500)],
    ["503", api(503, "service_unavailable")],
    ["408", api(408)],
    ["429", api(429, "rate_limited")],
    ["ilk istek sürüyor", api(409, "idempotency_in_progress")],
    ["API hatası olmayan", new Error("x")],
  ])("sonuç belirsiz, aynı anahtar: %s", (_, error) => expect(renews(error)).toBe(false))

  it.each([
    ["400", api(400)],
    ["başka 409", api(409, "key_name_taken")],
    ["422", api(422, "validation_error")],
    ["anahtar başka gövdeyle kullanılmış", api(422, "idempotency_key_reused")],
  ])("sunucu kesin reddetti, yeni anahtar: %s", (_, error) => expect(renews(error)).toBe(true))
})
