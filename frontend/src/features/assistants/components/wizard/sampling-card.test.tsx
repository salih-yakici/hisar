import { useEffect } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useForm, useWatch } from "react-hook-form"
import { afterEach, describe, expect, it, vi } from "vitest"

import { SamplingCard } from "@/features/assistants/components/wizard/sampling-card"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import type { WizardValues } from "@/features/assistants/schemas"
import { fromAssistant } from "@/features/assistants/wizard-values"
import { apiError, PENDING, stubApi } from "@/test/app-router"

const topK = { name: "top_k", integer: true, low: 1, high: 100, default: 20 }
const topP = { name: "top_p", integer: false, low: 0.05, high: 1, default: 0.8, step: 0.05 }
const MODELS = [
  { role: "strong", name: "hisar-qwen3.8-27b", context: 65536, sampling: [topK, topP] },
  { role: "medium", name: "hisar-qwen2.5-7b", context: 32768, sampling: [{ ...topK, high: 40 }] },
  { role: "judge", name: "hisar-yargic", context: 8192, sampling: [] },
]

let latest: WizardValues["sampling"] | undefined
function Harness({ model, sampling }: { model: string; sampling: WizardValues["sampling"] }) {
  const base = fromAssistant({
    name: "İK",
    collection_ids: [],
    definition: { model, system_prompt: "x", tools: [] },
  } as never)
  const form = useForm<WizardValues>({ defaultValues: { ...base, sampling } }) as Form
  const values = useWatch({ control: form.control, name: "sampling" })
  useEffect(() => {
    latest = values
  }, [values])
  return (
    <>
      <button type="button" onClick={() => form.setValue("model", "medium")}>
        orta
      </button>
      <SamplingCard form={form} />
    </>
  )
}

function renderCard(model: string, sampling: WizardValues["sampling"] = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <Harness model={model} sampling={sampling} />
    </QueryClientProvider>
  )
}

describe("Davranış › Gelişmiş (MAY adım 4b)", () => {
  afterEach(() => vi.unstubAllGlobals())

  it("yükleniyor: iskelet", () => {
    stubApi({ "/models": PENDING })
    renderCard("strong")
    expect(screen.getByRole("status")).toHaveTextContent("Yükleniyor…")
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ "/models": apiError(500, "internal_error") })
    renderCard("strong")
    expect(await screen.findByRole("alert")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("alanlar seçili modelin şemasından: etiket, aralık ve önerilen değer", async () => {
    stubApi({ "/models": MODELS })
    renderCard("strong")
    const topKInput = await screen.findByLabelText("Aday sayısı (top_k)")
    expect(topKInput).toHaveAttribute("placeholder", "Önerilen: 20")
    expect(topKInput).toHaveAccessibleDescription(/Aralık 1–100\./)
    expect(screen.getByLabelText("Olasılık eşiği (top_p)")).toHaveAttribute("placeholder", "Önerilen: 0,8")
    expect(screen.getByLabelText("Olasılık eşiği (top_p)")).toHaveAccessibleDescription(/Aralık 0,05–1\./)
    expect(screen.queryByLabelText(/min_p/)).not.toBeInTheDocument()
  })

  it("parametresi olmayan modelde yönlendiren metin", async () => {
    stubApi({ "/models": MODELS })
    renderCard("judge")
    expect(await screen.findByText("Bu model için ayarlanabilir parametre yok.")).toBeInTheDocument()
  })

  it("model değişince yeni modelde olmayan ve aralık dışı kalan değer düşer", async () => {
    stubApi({ "/models": MODELS })
    renderCard("strong", { top_k: 80, top_p: 0.9 })
    expect(await screen.findByLabelText("Aday sayısı (top_k)")).toHaveValue(80)
    await userEvent.click(screen.getByRole("button", { name: "orta" }))
    await waitFor(() => expect(latest).toEqual({ top_k: null, top_p: null }))
    expect(screen.getByLabelText("Aday sayısı (top_k)")).toHaveValue(null)
    expect(screen.queryByLabelText("Olasılık eşiği (top_p)")).not.toBeInTheDocument()
  })

  it("model değişince yeni modelde geçerli değer kalır", async () => {
    stubApi({ "/models": MODELS })
    renderCard("strong", { top_k: 30, top_p: 0.9 })
    await screen.findByLabelText("Aday sayısı (top_k)")
    await userEvent.click(screen.getByRole("button", { name: "orta" }))
    await waitFor(() => expect(latest).toEqual({ top_k: 30, top_p: null }))
  })

  it("değer yazılır; Önerilene dön alanı boşaltır (modele gitmez)", async () => {
    stubApi({ "/models": MODELS })
    renderCard("strong")
    const input = await screen.findByLabelText("Aday sayısı (top_k)")
    await userEvent.type(input, "40")
    await waitFor(() => expect(latest).toMatchObject({ top_k: 40 }))
    await userEvent.click(screen.getByRole("button", { name: "Önerilene dön" }))
    await waitFor(() => expect(latest).toMatchObject({ top_k: null }))
    expect(input).toHaveValue(null)
    // Düğme kaybolur; odak boşalan girdiye döner (sayfaya düşmez)
    expect(screen.queryByRole("button", { name: "Önerilene dön" })).not.toBeInTheDocument()
    expect(input).toHaveFocus()
  })

  it("sayaç yalnızca modele gidecek değeri sayar (aralık dışı sayılmaz)", async () => {
    stubApi({ "/models": MODELS })
    renderCard("strong", { top_k: 500, top_p: 0.9 })
    expect(await screen.findByText("· 1 ayar değiştirildi")).toBeInTheDocument()
  })
})
