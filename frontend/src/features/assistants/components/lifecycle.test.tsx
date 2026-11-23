import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { Assistant } from "../types"
import { LifecycleStrip } from "@/features/assistants/components/lifecycle-strip"

const ASSISTANT = {
  id: "a1",
  slug: "ik",
  name: "İK",
  published_version: 2,
  published_at: "2026-11-01T10:00:00Z",
  test_version: 3,
  has_unpublished_changes: true,
} as unknown as Assistant

function wrap(canPublish: boolean) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() =>
      Promise.resolve(
        new Response(JSON.stringify({ has_changes: true, can_publish: true, rules: [], skill_updates: [] }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
    )
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <LifecycleStrip assistant={ASSISTANT} canPublish={canPublish} formDirty={false} />
    </QueryClientProvider>
  )
}

afterEach(() => vi.unstubAllGlobals())

describe("yaşam döngüsü şeridi (YT3 K8)", () => {
  it("yayınlayabilen (düzenler kademesi olmasa da yayın izni): Yayınla, Teste yayınla, Üretime al görünür", () => {
    wrap(true)
    expect(screen.getByRole("button", { name: "Yayınla" })).toBeEnabled()
    expect(screen.getByRole("button", { name: "Teste yayınla" })).toBeEnabled()
    expect(screen.getByRole("button", { name: "Üretime al" })).toBeInTheDocument()
  })

  it("yayınlayamayan: durum görünür, yayın düğmesi yok", () => {
    wrap(false)
    expect(screen.getByText("Yayında: v2")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Yayınla" })).toBeNull()
    expect(screen.queryByRole("button", { name: "Üretime al" })).toBeNull()
  })
})
