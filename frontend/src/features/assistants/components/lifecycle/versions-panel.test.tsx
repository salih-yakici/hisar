/** Sürümler (IAK, denetmen notu 4): bellek, koruma ve ses değişikliği de sürüm farkında görünür. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import { afterEach, expect, it, vi } from "vitest"

import type { Assistant } from "@/features/assistants/types"
import { stubApi } from "@/test/app-router"
import { VersionsPanel } from "./versions-panel"

afterEach(() => vi.unstubAllGlobals())

it("sürümle taslağın farkında bellek, koruma, alt görev ve ses satırı; içerik yazılmaz", async () => {
  const definition = { model: "strong", system_prompt: "", tools: [], voice: { greeting: "GIZLI" } }
  stubApi({
    "/assistants/a1/versions": [{ version: 3, active: true, note: "İlk", published_at: "2026-12-20T10:00:00Z" }],
    "/assistants/a1/versions/3": { version: 3, active: true, definition, collection_ids: [] },
    "/models": [],
    "/skills": [],
    "/mcp/connections": [],
    "/collections": [],
  })
  const draft = { ...definition, voice: null, user_memory: true, guard_enabled: false, subtasks: true }
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <VersionsPanel assistant={{ id: "a1", definition: draft, collection_ids: [] } as unknown as Assistant} />
    </QueryClientProvider>
  )
  const section = await screen.findByRole("region", { name: /v3 → şimdiki taslak/ })
  expect(section).toHaveTextContent("Kullanıcı belleği: Kapalı → Açık")
  expect(section).toHaveTextContent("Koruma: Açık → Kapalı")
  expect(section).toHaveTextContent("İşi alt görevlere böl: Kapalı → Açık")
  expect(section).toHaveTextContent("Sesli görüşme değişti")
  expect(section).not.toHaveTextContent("GIZLI")
})
