import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { Collection } from "../types"
import { CollectionArchiveControls } from "@/features/collections/components/collection-archive-controls"

const BASE: Collection = {
  id: "c1",
  name: "Sözleşmeler",
  description: null,
  allowed_groups: [],
  view_groups: null,
  edit_groups: null,
  delete_groups: null,
  access: "delete",
  api_access: false,
  archived_at: "2026-11-20T10:00:00Z",
  document_count: 3,
  ready_count: 3,
  failed_count: 0,
  total_bytes: 10,
  created_at: "2026-11-01T00:00:00Z",
  updated_at: "2026-11-20T10:00:00Z",
}
const IMPACT = {
  assistants: ["İK Asistanı"],
  documents: 3,
  busy_documents: 0,
  trashed_documents: 1,
  searches_30d: null,
}

function json(status: number, body: unknown) {
  return new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  })
}

function setup(collection: Collection, deleteResponse = () => json(204, null), canArchive = true) {
  const fetch = vi.fn((url: string, init?: RequestInit) =>
    Promise.resolve(
      init?.method === "DELETE"
        ? deleteResponse()
        : url.endsWith("/archive-impact")
          ? json(200, IMPACT)
          : json(204, null)
    )
  )
  vi.stubGlobal("fetch", fetch)
  const onDeleted = vi.fn()
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <CollectionArchiveControls
        collection={collection}
        canArchive={canArchive}
        canDelete={collection.access === "delete"}
        onDeleted={onDeleted}
      />
    </QueryClientProvider>
  )
  return { fetch, onDeleted }
}

afterEach(() => vi.unstubAllGlobals())

describe("koleksiyon arşivi ve kalıcı silme (YT3 K12, K13)", () => {
  it("yalnızca silme izni: arşivden çıkar yok, kalıcı sil var (karar 10)", () => {
    setup(BASE, undefined, false)
    expect(screen.queryByRole("button", { name: /Arşivden çıkar/ })).toBeNull()
    expect(screen.getByRole("button", { name: /Kalıcı sil/ })).toBeTruthy()
  })

  it("silme izniyle arşivde olmayan koleksiyonda düğme çizilmez", () => {
    setup({ ...BASE, archived_at: null }, undefined, false)
    expect(screen.queryByRole("button")).toBeNull()
  })

  it("arşivde değilse yalnızca Arşivle; etki listesi gösterilir", async () => {
    const { fetch } = setup({ ...BASE, archived_at: null })
    const user = userEvent.setup()
    expect(screen.queryByRole("button", { name: "Kalıcı sil" })).toBeNull()
    await user.click(screen.getByRole("button", { name: "Arşivle" }))
    expect(await screen.findByText(/Bağlı asistanlar: İK Asistanı/)).toBeInTheDocument()
    await user.click(screen.getAllByRole("button", { name: "Arşivle" }).at(-1)!)
    expect(
      fetch.mock.calls.some(([url, init]) => url === "/api/collections/c1/archive" && init?.method === "POST")
    ).toBe(true)
  })

  it("kalıcı silme ad yazılınca açılır; 202 onaya gönderildi, sayfadan çıkılmaz", async () => {
    const { fetch, onDeleted } = setup(BASE, () => json(202, { change_request: { id: "r1" } }))
    const user = userEvent.setup()
    await user.click(screen.getByRole("button", { name: "Kalıcı sil" }))
    const confirm = await screen.findByRole("button", { name: "Kalıcı olarak sil" })
    expect(confirm).toBeDisabled()
    await user.type(screen.getByLabelText(/Onaylamak için adını yaz/), "Sözleşme")
    expect(confirm).toBeDisabled()
    await user.type(screen.getByLabelText(/Onaylamak için adını yaz/), "ler")
    await user.click(confirm)
    expect(fetch.mock.calls.some(([, init]) => init?.method === "DELETE")).toBe(true)
    expect(onDeleted).not.toHaveBeenCalled()
  })

  it("düzenleyen (siler kademesi yok) arşivdekini kalıcı silemez", () => {
    setup({ ...BASE, access: "edit" })
    expect(screen.getByRole("button", { name: "Arşivden çıkar" })).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Kalıcı sil" })).toBeNull()
  })
})
