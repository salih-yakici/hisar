/** Değerlendir adımı (SAS): kayıtsız asistanda yönlendiren not; kayıtlıda yayın kuralları kutusu (yayın penceresiyle
 * aynı bileşen) ve değerlendirme yuvası; yuvaya kirli formda taslak, temizde null gider. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { cleanup, render, screen, waitFor, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { type EvaluationSlot, StepEvaluate } from "@/features/assistants/components/wizard/step-evaluate"
import type { Assistant, AssistantCard } from "@/features/assistants/types"
import type { WizardValues } from "@/features/assistants/schemas"
import { assistantsQueryOptions } from "@/lib/assistants/api"
import { fromAssistant } from "@/features/assistants/wizard-values"
import { apiError, stubApi } from "@/test/app-router"

const ASSISTANT = {
  id: "a1",
  name: "İK",
  collection_ids: ["c1"],
  definition: { model: "strong", system_prompt: "Kaynak göster.", tools: [] },
} as unknown as Assistant
const VALUES = fromAssistant(ASSISTANT)
const CHECK = {
  can_publish: false,
  has_changes: true,
  needs_approval: false,
  last_eval: null,
  skill_updates: [],
  rules: [
    { rule: "require_eval", ok: false, detail: "" },
    { rule: "min_eval_score", ok: false, detail: "" },
  ],
}

function renderStep(
  over: {
    assistant?: Assistant
    dirty?: boolean
    canManage?: boolean
    canPublish?: boolean
    values?: Partial<WizardValues>
    webSearch?: boolean
    browser?: boolean
    list?: unknown
  } = {},
  slot = vi.fn(({ draft, notes, compareNotes }: EvaluationSlot) => (
    <div>
      <p>{draft ? "yuva: taslak" : "yuva: kayıtlı"}</p>
      {notes}
      <section aria-label="kurma">{compareNotes}</section>
    </div>
  ))
) {
  const fetch = stubApi({ "/assistants/a1/publish-check": CHECK, "/models": [], "/assistants": over.list ?? [] })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <StepEvaluate
        assistant={"assistant" in over ? over.assistant : ASSISTANT}
        values={{ ...VALUES, ...over.values }}
        dirty={over.dirty ?? false}
        canManage={over.canManage ?? true}
        canPublish={over.canPublish ?? true}
        webSearchAvailable={over.webSearch ?? true}
        browserAvailable={over.browser ?? true}
        evaluation={slot}
      />
    </QueryClientProvider>
  )
  return Object.assign(slot, { fetch, client })
}

afterEach(() => vi.unstubAllGlobals())

describe("sihirbaz › Değerlendir adımı (SAS)", () => {
  it("kayıtsız asistan: yönlendiren not; kurallar kutusu ve yuva yok", () => {
    const slot = renderStep({ assistant: undefined })
    expect(screen.getByRole("heading", { name: "Değerlendir" })).toBeInTheDocument()
    expect(screen.getByText(/Oluşturduktan sonra bu adımda kurumunun soru setiyle/)).toBeInTheDocument()
    expect(screen.queryByRole("list", { name: "Yayın kuralları" })).toBeNull()
    expect(slot).not.toHaveBeenCalled()
  })

  it("düzenleyen ve yayınlayan: yayın kuralları ve değerlendirme yuvası", async () => {
    renderStep()
    const rules = await screen.findByRole("list", { name: "Yayın kuralları" })
    expect(rules).toHaveTextContent("Değerlendirme zorunlu")
    expect(rules).toHaveTextContent("Asgari değerlendirme skoru")
    expect(screen.getByText("yuva: kayıtlı")).toBeInTheDocument()
  })

  it("yalnızca yayınlayan: kutu var, yuva yok", async () => {
    const slot = renderStep({ canManage: false })
    expect(await screen.findByRole("list", { name: "Yayın kuralları" })).toBeInTheDocument()
    expect(slot).not.toHaveBeenCalled()
  })

  it("ikisi de değil: yönlendiren metin, kutu ve yuva yok", () => {
    const slot = renderStep({ canManage: false, canPublish: false })
    expect(screen.getByText("Değerlendirmeyi asistanı düzenleyebilenler çalıştırır.")).toBeInTheDocument()
    expect(screen.queryByRole("list", { name: "Yayın kuralları" })).toBeNull()
    expect(slot).not.toHaveBeenCalled()
  })

  it("kirli formda yuvaya taslak gider, temizde null", () => {
    const slot = renderStep({ dirty: true })
    expect(screen.getByText("yuva: taslak")).toBeInTheDocument()
    const { draft } = slot.mock.calls[0][0]
    expect(draft?.collection_ids).toEqual(["c1"])
    expect(draft?.definition.system_prompt).toBe("Kaynak göster.")
  })
})

describe("sihirbaz › Değerlendir adımı › uyarılar (DAK)", () => {
  const CODE = "Değerlendirmede kod internete çıkmaz; internetten veri isteyen sorular geçmeyebilir."
  const WEB = "Web aramaları gerçek yapılır ve aylık haktan düşer."
  const delegates = [{ assistant: "politika", when: "Politika soruları" }]
  const listed = (over: object) => [{ id: "a2", slug: "politika", name: "Politika", access: "view", ...over }]
  const definition = (over: object) => ({
    definition: { model: "strong", code_exec: true, code_network: true, ...over },
  })

  it("ayarlar kapalıyken uyarı yok; asistan listesi istenmez", () => {
    const { fetch } = renderStep({ values: { code_exec: true, code_network: false } })
    expect(screen.queryByText(CODE)).toBeNull()
    expect(screen.queryByText(WEB)).toBeNull()
    expect(fetch.mock.calls.map(([url]) => url)).not.toContain("/api/assistants")
  })

  it("asistanda kod internete çıkabiliyorsa kod uyarısı; kod çalıştırma kapalıysa yok", () => {
    renderStep({ values: { code_exec: true, code_network: true } })
    expect(screen.getByText(CODE)).toBeInTheDocument()
    expect(screen.queryByText(WEB)).toBeNull()
    cleanup()
    renderStep({ values: { code_exec: false, code_network: true } })
    expect(screen.queryByText(CODE)).toBeNull()
  })

  it("web araması seçiliyse hak uyarısı; kurulumda kapalıysa arama yapılmaz, uyarı yok", () => {
    renderStep({ values: { tools: ["web_search"] } })
    expect(screen.getAllByText(WEB)).toHaveLength(2) // koşu çubuğu ve yan yana kurma
    expect(screen.queryByText(CODE)).toBeNull()
    cleanup()
    renderStep({ values: { tools: ["web_search"] }, webSearch: false })
    expect(screen.queryByText(WEB)).toBeNull()
  })

  it("doğrudan alt asistanda açıksa kod uyarısı", async () => {
    renderStep({ values: { delegates }, list: listed(definition({})) })
    expect(await screen.findByText(CODE)).toBeInTheDocument()
  })

  it("doğrudan alt asistanda web araması seçiliyse hak uyarısı; kurulumda kapalıysa yok", async () => {
    const list = listed(definition({ tools: ["web_search"] }))
    renderStep({ values: { delegates }, list })
    expect(await screen.findAllByText(WEB)).toHaveLength(2)
    cleanup()
    renderStep({ values: { delegates }, list, webSearch: false })
    await screen.findByText(CODE)
    expect(screen.queryByText(WEB)).toBeNull()
  })

  it.each([
    ["alt asistanda kapalı", listed(definition({ code_network: false }))],
    ["seçili olmayan asistanda açık", listed({ ...definition({}), slug: "baska" })],
    ["listede tanım yok (yalnızca kullanır)", listed({ access: "use" })],
    ["alt asistan listede yok", []],
    ["liste okunamadı", apiError(500, "internal_error")],
  ])("%s: uyarı yok, ekran hata vermez", async (_, list) => {
    const { client } = renderStep({ values: { delegates }, list })
    await waitFor(() =>
      expect(client.getQueryState<AssistantCard[]>(assistantsQueryOptions.queryKey)?.status).toMatch(/success|error/)
    )
    expect(screen.getByText("yuva: kayıtlı")).toBeInTheDocument()
    expect(screen.queryByText(CODE)).toBeNull()
    expect(screen.queryByRole("alert")).toBeNull()
  })
})

describe("sihirbaz › Değerlendir adımı › yan yana koşu (IAK)", () => {
  const BROWSER = "Tarayıcı sayfa açmaz, kayıtlı yanıt kullanılır."
  const last = (slot: ReturnType<typeof renderStep>) => slot.mock.lastCall![0]

  it("değişmemiş formda da formun tanımı yuvaya gider", () => {
    const slot = renderStep()
    expect(last(slot).draft).toBeNull()
    expect(last(slot).form.definition.system_prompt).toBe("Kaynak göster.")
    expect(last(slot).form.collection_ids).toEqual(["c1"])
  })

  it("tarayıcı uyarısı yalnız kurmada; kurulumda tarayıcı yoksa ya da kapalıysa yok", () => {
    const slot = renderStep({ values: { browser: true } })
    expect(within(screen.getByRole("region", { name: "kurma" })).getByText(BROWSER)).toBeInTheDocument()
    expect(last(slot).browser).toBe(true)
    cleanup()
    expect(last(renderStep({ values: { browser: true }, browser: false })).browser).toBe(false)
    expect(screen.queryByText(BROWSER)).toBeNull()
    cleanup()
    expect(last(renderStep()).browser).toBe(false)
  })

  it("yalnız alt asistanda açıksa uyarı ve kayıt paneli cümlesi yok: alt asistana tarayıcı verilmez", async () => {
    const slot = renderStep({
      values: { delegates: [{ assistant: "politika", when: "Politika soruları" }] },
      list: [
        {
          id: "a2",
          slug: "politika",
          access: "view",
          definition: { model: "strong", browser: true, code_exec: true, code_network: true },
        },
      ],
    })
    await screen.findByText(/Değerlendirmede kod internete çıkmaz/) // liste geldi
    expect(screen.queryByText(BROWSER)).toBeNull()
    expect(last(slot).browser).toBe(false)
  })
})
