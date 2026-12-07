import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { renderHook, waitFor } from "@testing-library/react"
import type { ReactNode } from "react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { useModelLabel } from "@/lib/models/hooks"
import { apiError, PENDING, stubApi } from "@/test/app-router"

const wrapper = ({ children }: { children: ReactNode }) => (
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    {children}
  </QueryClientProvider>
)

const MODELS = [{ role: "strong", name: "hisar-qwen3.8-27b", context: 65536 }]

describe("useModelLabel (MAY adım 4a): ekranda rol adı yok", () => {
  afterEach(() => vi.unstubAllGlobals())

  it("rolün modelinin adını gösterir", async () => {
    stubApi({ "/models": MODELS })
    const { result } = renderHook(() => useModelLabel(), { wrapper })
    await waitFor(() => expect(result.current("strong")).toBe("hisar-qwen3.8-27b"))
  })

  it("liste yüklenirken boş, rol adı değil", () => {
    stubApi({ "/models": PENDING })
    const { result } = renderHook(() => useModelLabel(), { wrapper })
    expect(result.current("strong")).toBe("")
  })

  it('kurumda olmayan rolde "Kullanılamayan model"', async () => {
    stubApi({ "/models": MODELS })
    const { result } = renderHook(() => useModelLabel(), { wrapper })
    await waitFor(() => expect(result.current("strong")).toBe("hisar-qwen3.8-27b"))
    expect(result.current("medium")).toBe("Kullanılamayan model")
  })

  it('liste alınamazsa "Kullanılamayan model", rol adı değil', async () => {
    stubApi({ "/models": apiError(500, "internal_error") })
    const { result } = renderHook(() => useModelLabel(), { wrapper })
    await waitFor(() => expect(result.current("strong")).toBe("Kullanılamayan model"))
  })
})
