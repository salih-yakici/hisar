import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, expect, test, vi } from "vitest"

import { api } from "@/lib/api-client"
import { MemoryNotes } from "./memory-notes"

const note = { key: "k 1", note: "Rapor kısa olsun", updated_at: "2026-11-01T10:00:00Z" }

function show(assistantId: string | null = null) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MemoryNotes assistantId={assistantId} emptyText="Boş metni" />
    </QueryClientProvider>
  )
}

beforeEach(() => vi.restoreAllMocks())

test("boş durum ne yapılacağını söyler", async () => {
  vi.spyOn(api, "get").mockResolvedValue([])
  show()
  expect(await screen.findByText("Boş metni")).toBeInTheDocument()
})

test("not düzeltilir ve kapsamın adresine gider", async () => {
  vi.spyOn(api, "get").mockResolvedValue([note])
  const put = vi.spyOn(api, "put").mockResolvedValue(undefined)
  show("a1")
  await userEvent.click(await screen.findByRole("button", { name: "Notu düzelt" }))
  const box = screen.getByRole("textbox", { name: "Notu düzelt" })
  await userEvent.clear(box)
  await userEvent.type(box, "Çok kısa")
  await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
  await waitFor(() => expect(put).toHaveBeenCalledWith("/assistants/a1/memory/k%201", { note: "Çok kısa" }))
})

test("not silinir", async () => {
  vi.spyOn(api, "get").mockResolvedValue([note])
  const del = vi.spyOn(api, "delete").mockResolvedValue(undefined)
  show()
  await userEvent.click(await screen.findByRole("button", { name: "Notu sil" }))
  await waitFor(() => expect(del).toHaveBeenCalledWith("/memory/k%201"))
})
