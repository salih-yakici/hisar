/** Önizleme notu (KGD): kod önizlemede internete çıkmaz; koşul kayıtlı tanımdan ve doğrudan alt asistandan okunur. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, render, screen, waitFor } from "@testing-library/react"
import { afterEach, expect, it, vi } from "vitest"

import { assistantsQueryOptions } from "@/lib/assistants/api"
import { setLanguage } from "@/lib/i18n"
import { apiError, PENDING, stubApi } from "@/test/app-router"
import type { Assistant } from "../types"
import { EmbedPreview } from "./embed-preview"

const NOTE =
  "Önizlemede kod internete çıkmaz; internetten veri isteyen cevaplar eksik kalabilir. İnternetle denemek için asistanı test ortamına yayınla."
const ONLINE = { code_exec: true, code_network: true }
const delegates = [{ assistant: "politika", when: "Politika soruları" }]
const listed = (over: object) => [{ id: "a2", slug: "politika", name: "Politika", access: "view", ...over }]

function renderPreview(definition: object, list: unknown = []) {
  const fetch = stubApi({
    "/assistants": list,
    "/assistants/a1/embed": PENDING,
    "/assistants/a1/embed/preview": PENDING,
  })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const assistant = { id: "a1", name: "İK", definition: { model: "strong", ...definition } } as unknown as Assistant
  render(
    <QueryClientProvider client={client}>
      <EmbedPreview assistant={assistant} />
    </QueryClientProvider>
  )
  return { client, fetch }
}

afterEach(() => vi.unstubAllGlobals())

it("kayıtlı tanımda kod internete çıkabiliyorsa not görünür; İngilizcesi", async () => {
  renderPreview(ONLINE)
  expect(screen.getByText(NOTE)).toHaveAttribute("role", "note")
  await act(() => setLanguage("en"))
  expect(screen.getByText(/^In the preview, code does not access the internet;/)).toBeInTheDocument()
  await act(() => setLanguage("tr"))
})

it.each([
  ["internet kapalı", { code_exec: true, code_network: false }],
  ["kod çalıştırma kapalı", { code_exec: false, code_network: true }],
])("%s: not yok, asistan listesi istenmez", (_, definition) => {
  const { fetch } = renderPreview(definition)
  expect(screen.queryByText(NOTE)).toBeNull()
  expect(fetch.mock.calls.map(([url]) => url)).not.toContain("/api/assistants")
})

it("doğrudan alt asistanda açıksa not görünür", async () => {
  renderPreview({ delegates }, listed({ definition: ONLINE }))
  expect(await screen.findByText(NOTE)).toBeInTheDocument()
})

it.each([
  ["alt asistanda kapalı", listed({ definition: { code_exec: true } })],
  ["alt asistanın tanımı görünmüyor", listed({ access: "use" })],
  ["liste okunamadı", apiError(500, "internal_error")],
])("%s: not yok", async (_, list) => {
  const { client } = renderPreview({ delegates }, list)
  await waitFor(() => expect(client.getQueryState(assistantsQueryOptions.queryKey)?.status).toMatch(/success|error/))
  expect(screen.queryByText(NOTE)).toBeNull()
})
