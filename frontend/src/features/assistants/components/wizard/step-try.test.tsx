/** Dene ve yayınla › API ile kullan (MH K5): örnekler anahtarı Fabreon adlı ortam değişkeninden okur. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { createMemoryHistory, createRootRoute, createRouter, RouterProvider } from "@tanstack/react-router"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { StepTry } from "@/features/assistants/components/wizard/step-try"
import type { Assistant } from "@/features/assistants/types"
import { stubApi } from "@/test/app-router"

const ASSISTANT = {
  id: "a1",
  name: "İK",
  model_name: "assistant:ik-asistani",
  published_version: 3,
  test_version: null,
  collection_ids: [],
  definition: { model: "strong", system_prompt: "x", tools: [], voice: null },
} as unknown as Assistant

async function renderStep(assistant: Assistant) {
  stubApi({})
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const rootRoute = createRootRoute({
    component: () => (
      <QueryClientProvider client={client}>
        <StepTry assistant={assistant} dirty={false} canManage={false} canPublish={false} />
      </QueryClientProvider>
    ),
  })
  const router = createRouter({ routeTree: rootRoute, history: createMemoryHistory({ initialEntries: ["/"] }) })
  render(<RouterProvider router={router} />)
  await screen.findByRole("tab", { name: "API ile kullan" })
}

afterEach(() => vi.unstubAllGlobals())

describe("sihirbaz › Dene ve yayınla › API ile kullan", () => {
  it("örneklerde FABREON_API_KEY; HISAR_API_KEY ve örnek görünümlü anahtar yok, yer tutucu sk-…", async () => {
    await renderStep(ASSISTANT)
    expect(screen.getByRole("tab", { name: "API ile kullan", selected: true })).toBeInTheDocument()
    const blocks = [...document.querySelectorAll("pre")].map((p) => p.textContent ?? "")
    const code = blocks.join("\n")
    expect(code).toContain('export FABREON_API_KEY="sk-…"')
    expect(code).toContain("Bearer $FABREON_API_KEY")
    expect(code).toContain("assistant:ik-asistani")
    expect(code).not.toContain("HISAR_API_KEY")
    expect(code).not.toMatch(/sk-[A-Za-z0-9]/)
  })
})

describe("sihirbaz › Dene ve yayınla › Sesli dene", () => {
  it("başlangıçta ve mikrofon hatasında bugünkü düzen: tek düğme, Sohbet'in ortalanmış ekranı yok (GDS not 17)", async () => {
    const definition = { ...ASSISTANT.definition, voice: {} } as unknown as Assistant["definition"]
    await renderStep({ ...ASSISTANT, definition })
    await userEvent.click(screen.getByRole("tab", { name: "Sesli dene" }))
    const start = await screen.findByRole("button", { name: "Görüşmeyi başlat" })
    expect(screen.queryByRole("heading", { name: /sesli görüşme$/ })).toBeNull()
    await userEvent.click(start)
    expect(await screen.findByRole("alert")).toHaveTextContent("Mikrofon bulunamadı")
    expect(screen.queryByRole("heading", { name: /sesli görüşme$/ })).toBeNull()
    expect(screen.queryByRole("button", { name: "Yazılı sohbete dön" })).toBeNull()
  })
})
