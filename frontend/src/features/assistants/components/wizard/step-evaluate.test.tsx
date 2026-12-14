/** Değerlendir adımı (SAS): kayıtsız asistanda yönlendiren not; kayıtlıda yayın kuralları kutusu (yayın penceresiyle
 * aynı bileşen) ve değerlendirme yuvası; yuvaya kirli formda taslak, temizde null gider. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { StepEvaluate } from "@/features/assistants/components/wizard/step-evaluate"
import type { Assistant, AssistantDraft } from "@/features/assistants/types"
import { fromAssistant } from "@/features/assistants/wizard-values"
import { stubApi } from "@/test/app-router"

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
  over: { assistant?: Assistant; dirty?: boolean; canManage?: boolean; canPublish?: boolean } = {},
  slot = vi.fn((draft: AssistantDraft | null) => <p>{draft ? "yuva: taslak" : "yuva: kayıtlı"}</p>)
) {
  stubApi({ "/assistants/a1/publish-check": CHECK, "/models": [] })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <StepEvaluate
        assistant={"assistant" in over ? over.assistant : ASSISTANT}
        values={VALUES}
        dirty={over.dirty ?? false}
        canManage={over.canManage ?? true}
        canPublish={over.canPublish ?? true}
        evaluation={slot}
      />
    </QueryClientProvider>
  )
  return slot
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
    const draft = slot.mock.calls[0][0]
    expect(draft?.collection_ids).toEqual(["c1"])
    expect(draft?.definition.system_prompt).toBe("Kaynak göster.")
  })
})
