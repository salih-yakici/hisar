/** Dene ve yayınla › API ile kullan (MH K5): örnekler anahtarı Fabreon adlı ortam değişkeninden okur. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { createMemoryHistory, createRootRoute, createRouter, RouterProvider } from "@tanstack/react-router"
import { render, screen } from "@testing-library/react"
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

async function renderApiTab() {
  stubApi({})
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const rootRoute = createRootRoute({
    component: () => (
      <QueryClientProvider client={client}>
        <StepTry assistant={ASSISTANT} dirty={false} canManage={false} canPublish={false} />
      </QueryClientProvider>
    ),
  })
  const router = createRouter({ routeTree: rootRoute, history: createMemoryHistory({ initialEntries: ["/"] }) })
  render(<RouterProvider router={router} />)
  await screen.findByRole("tab", { name: "API ile kullan", selected: true })
}

afterEach(() => vi.unstubAllGlobals())

describe("sihirbaz › Dene ve yayınla › API ile kullan", () => {
  it("örneklerde FABREON_API_KEY; HISAR_API_KEY ve örnek görünümlü anahtar yok, yer tutucu sk-…", async () => {
    await renderApiTab()
    const blocks = [...document.querySelectorAll("pre")].map((p) => p.textContent ?? "")
    const code = blocks.join("\n")
    expect(code).toContain('export FABREON_API_KEY="sk-…"')
    expect(code).toContain("Bearer $FABREON_API_KEY")
    expect(code).toContain("assistant:ik-asistani")
    expect(code).not.toContain("HISAR_API_KEY")
    expect(code).not.toMatch(/sk-[A-Za-z0-9]/)
  })
})
