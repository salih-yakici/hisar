import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { Assistant } from "../../types"
import { TemplateUpdate } from "@/features/assistants/components/lifecycle/template-update"

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }))

const DEF = { model: "strong", system_prompt: "Kısa cevap ver.", tools: ["search_documents"], temperature: 0.2 }
const ASSISTANT = {
  id: "a1",
  slug: "satin",
  name: "Satın",
  template_slug: "satin-alma",
  template_name: "Satın alma",
  template_update: 2,
  collection_ids: [],
  definition: DEF,
} as unknown as Assistant
const UPDATE = {
  template_slug: "satin-alma",
  template_name: "Satın alma",
  from_version: 1,
  to_version: 2,
  current: DEF,
  proposed: { ...DEF, system_prompt: "Tablo ver.", tools: ["search_documents", "calculate"] },
}

const json = (status: number, body: unknown) =>
  new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  })

function stub() {
  const fetch = vi.fn((url: string, init?: RequestInit) => {
    if (url.endsWith("/template-update") && init?.method === "POST")
      return Promise.resolve(json(200, { ...ASSISTANT, template_update: null }))
    if (url.endsWith("/template-update/dismiss")) return Promise.resolve(json(204, null))
    if (url.endsWith("/template-update")) return Promise.resolve(json(200, UPDATE))
    return Promise.resolve(json(200, []))
  })
  vi.stubGlobal("fetch", fetch)
  return (suffix: string) =>
    fetch.mock.calls
      .filter(([u, i]) => String(u).endsWith(suffix) && i?.method === "POST")
      .map(([, i]) => JSON.parse(i!.body as string))
}

function renderBanner(formDirty = false, assistant = ASSISTANT) {
  const onApplied = vi.fn()
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false }, queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <TemplateUpdate assistant={assistant} formDirty={formDirty} onApplied={onApplied} />
    </QueryClientProvider>
  )
  return onApplied
}

afterEach(() => vi.unstubAllGlobals())

describe("TemplateUpdate (SK)", () => {
  it("yeni sürüm yoksa görünmez", () => {
    renderBanner(false, { ...ASSISTANT, template_update: null } as Assistant)
    expect(screen.queryByRole("status")).toBeNull()
  })

  it("fark açılır; taslağa uygula o sürümü gönderir ve formu yeniler", async () => {
    const posts = stub()
    const onApplied = renderBanner()
    expect(screen.getByRole("status")).toHaveTextContent("Satın alma şablonunun yeni sürümü var (v2)")
    await userEvent.click(screen.getByRole("button", { name: "Farkı gör" }))
    expect(await screen.findByText("Satın alma: v1 → v2")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Taslağa uygula" }))
    await waitFor(() => expect(onApplied).toHaveBeenCalled())
    expect(posts("/template-update")).toEqual([{ version: 2 }])
  })

  it("kaydedilmemiş değişiklik varken uygulanmaz; şimdilik değil o sürümü kapatır", async () => {
    const posts = stub()
    renderBanner(true)
    await userEvent.click(screen.getByRole("button", { name: "Farkı gör" }))
    expect(await screen.findByRole("button", { name: "Taslağa uygula" })).toBeDisabled()
    await userEvent.click(screen.getByRole("button", { name: "Şimdilik değil" }))
    await waitFor(() => expect(posts("/template-update/dismiss")).toEqual([{ version: 2 }]))
  })
})
