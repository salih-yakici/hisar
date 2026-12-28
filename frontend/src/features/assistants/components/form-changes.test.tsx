/** Formdaki ayarın tabandan farkı (IAK, Ş6 / Ş7): değer yalnız izin listesindeki ayarda; içerik ve bilinmeyen alan yalnız
 * adıyla; taban okunamazsa fark bilinmiyor. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { cleanup, render, screen, waitFor } from "@testing-library/react"
import { afterEach, expect, it, vi } from "vitest"

import { DEFINITION_FIELDS } from "@/lib/definition-fields"
import { apiError, stubApi } from "@/test/app-router"
import { changedSettings, changesBetween, diffDefinitions } from "../lifecycle"
import type { Assistant, Definition } from "../types"
import { definitionOf, fromAssistant } from "../wizard-values"
import { type EvaluationBase, FormChanges } from "./form-changes"

const DEFINITION = {
  model: "strong",
  system_prompt: "GIZLI eski talimat",
  temperature: 0.2,
  tools: ["search_documents"],
  output_format: "markdown",
  stream: true,
  code_exec: false,
  max_tool_calls: 8,
  api_write: "off",
} as unknown as Definition
const ASSISTANT = {
  id: "a1",
  definition: DEFINITION,
  collection_ids: ["c1"],
  published_version: 4,
  test_version: null,
} as unknown as Assistant

function renderChanges(next: Partial<Definition>, base: EvaluationBase = "draft", version: unknown = null) {
  const fetch = stubApi({
    "/models": [{ role: "strong", name: "Güçlü" }],
    "/assistants/a1/versions/4": version ?? { definition: DEFINITION, collection_ids: ["c1"] },
  })
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <FormChanges
        assistant={ASSISTANT}
        form={{ definition: { ...DEFINITION, ...next }, collection_ids: ["c1"] }}
        base={base}
      >
        {(changes) => (
          <output>{changes ? changes.map((c) => `${c.name}=${c.value ?? ""}`).join("|") : "bilinmiyor"}</output>
        )}
      </FormChanges>
    </QueryClientProvider>
  )
  return { fetch, output: screen.getByRole("status") }
}

afterEach(() => vi.unstubAllGlobals())

it("kısa ayarda ad ve değer; talimatta yalnız ad", () => {
  const { output } = renderChanges({ reasoning_effort: "high", system_prompt: "GIZLI yeni talimat", stream: false })
  expect(output).toHaveTextContent("Talimat=|Düşünme=Model varsayılanı → Yüksek|Akış=Açık → Kapalı")
  expect(output).not.toHaveTextContent("GIZLI")
})

it("içerik taşıyan alanların metni ekrana çıkmaz; profil kimliği yazılmaz", () => {
  const { output } = renderChanges({
    outcome: { enabled: true, name: "GIZLI", fields: [], record_when: null },
    voice: { greeting: "GIZLI" } as Definition["voice"],
    delegates: [{ assistant: "GIZLI", when: "GIZLI" }],
    workflow: [{ text: "GIZLI", required: true }],
    guard_profile: "3f0c0000-0000-4000-8000-000000000000",
    max_tool_calls: 12,
  })
  for (const name of [
    "Görüşme sonucu",
    "Sesli görüşme",
    "Alt asistanlar",
    "İş akışı",
    "Koruma profili",
    "Araç turu sınırı",
  ])
    expect(output).toHaveTextContent(`${name}=`)
  expect(output).not.toHaveTextContent(/GIZLI|3f0c|→/)
})

it("izin listesinde olmayan yeni ayar değerini taşımaz", () => {
  const diff = diffDefinitions({ definition: DEFINITION }, { definition: DEFINITION })
  const settings = [{ field: "yeni_alan", from: "GIZLI", to: "GIZLI 2" }] as unknown as typeof diff.settings
  expect(changedSettings({ ...diff, settings })).toEqual([{ field: "yeni_alan" }])
})

it("taban yayındaysa sürümün tanımıyla karşılaştırır; taslakta sürüm istenmez", async () => {
  const published = { definition: { ...DEFINITION, browser: true }, collection_ids: ["c1"] }
  const { output } = renderChanges({}, "production", published)
  await waitFor(() => expect(output).toHaveTextContent("Web tarayıcısı=Açık → Kapalı"))
  cleanup()
  expect(renderChanges({}).fetch.mock.calls.map(([url]) => url)).not.toContain("/api/assistants/a1/versions/4")
})

it.each([403, 404])("taban okunamazsa (%i) fark bilinmiyor, ekran çökmez", async (status) => {
  const { fetch, output } = renderChanges({ stream: false }, "production", apiError(status, "forbidden"))
  await waitFor(() => expect(fetch.mock.calls.map(([url]) => url)).toContain("/api/assistants/a1/versions/4"))
  await new Promise((done) => setTimeout(done))
  expect(output).toHaveTextContent("bilinmiyor")
})

it("dokunulmamış form kayıtlı taslaktan farksız (eksik alan = varsayılan)", () => {
  const form = definitionOf(fromAssistant(ASSISTANT), null)
  expect(changesBetween(ASSISTANT, { definition: form, collection_ids: ["c1"] })).toEqual([])
})

it("iş akışında yalnız sıra değişince de ayar değişmiş sayılır", () => {
  const steps = [
    { text: "Oku", required: false },
    { text: "Yaz", required: false },
  ]
  const [before, after] = [steps, [...steps].reverse()].map((workflow) => ({ definition: { ...DEFINITION, workflow } }))
  expect(changesBetween(before, after)).toEqual([{ field: "workflow" }])
})

it("tanımın her alanı farkta görünür (sözlükteki her ad)", () => {
  const changed: Record<string, unknown> = {
    ...Object.fromEntries(Object.keys(DEFINITION_FIELDS).map((f) => [f, true])),
    model: "medium",
    system_prompt: "x",
    temperature: 1,
    output_format: "text",
    max_tool_calls: 3,
    context_keep_pct: 30,
    retrieval_mode: "routed",
    plan_mode: "always",
    api_write: "auto",
    reasoning_effort: "high",
    sampling: { top_k: 3 },
    tools: ["calculate"],
    skills: ["s"],
    mcp: ["jira"],
    mcp_write_connections: ["jira"],
    api_auto_tools: ["x"],
    delegates: [{ assistant: "a", when: "b" }],
    workflow: [{ text: "a", required: false }],
    stream: false,
    guard_enabled: false,
    semantic_guard: false,
    guard_profile: "p",
    voice: { greeting: "a" },
    outcome: { name: "a" },
  }
  const fields = changesBetween(
    { definition: DEFINITION, collection_ids: [] },
    { definition: changed as unknown as Definition, collection_ids: ["c"] }
  ).map((c) => c.field)
  // mcp_write, yazılabilen sistem listesiyle birlikte tek satırdır
  expect(fields.toSorted()).toEqual(
    Object.keys(DEFINITION_FIELDS)
      .filter((f) => f !== "mcp_write")
      .toSorted()
  )
})
