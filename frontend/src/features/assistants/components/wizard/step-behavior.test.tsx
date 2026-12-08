/** Davranış adımı (SAS): açıkta Model, Çıktı biçimi, Talimat; Çalışma biçimi ve Gelişmiş katlı, başlıkta güncel özet;
 * değer girilmiş ya da hatalı kat açık gelir. */
import { useEffect } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useForm } from "react-hook-form"
import { afterEach, describe, expect, it, vi } from "vitest"

import { StepBehavior } from "@/features/assistants/components/wizard/step-behavior"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import type { WizardValues } from "@/features/assistants/schemas"
import { fromAssistant } from "@/features/assistants/wizard-values"
import { stubApi } from "@/test/app-router"

const MODELS = [
  {
    role: "strong",
    name: "hisar-qwen3.8-27b",
    context: 65536,
    sampling: [{ name: "top_k", integer: true, low: 1, high: 100, default: 20 }],
  },
]

function Harness({ over, turnsError }: { over: Partial<WizardValues>; turnsError?: string }) {
  const base = fromAssistant({
    name: "İK",
    collection_ids: [],
    definition: { model: "strong", system_prompt: "Kaynak göster.", tools: [] },
  } as never)
  const form = useForm<WizardValues>({ defaultValues: { ...base, ...over } }) as Form
  useEffect(() => {
    if (turnsError) form.setError("max_tool_calls", { message: turnsError })
  }, [form, turnsError])
  return <StepBehavior form={form} templates={[]} />
}

function renderStep(over: Partial<WizardValues> = {}, turnsError?: string) {
  stubApi({ "/models": MODELS, "/playground/models": [] })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <Harness over={over} turnsError={turnsError} />
    </QueryClientProvider>
  )
  return userEvent.setup()
}

const advanced = () => screen.getByRole("button", { name: /Gelişmiş/ })

afterEach(() => vi.unstubAllGlobals())

describe("sihirbaz › Davranış: katlı bölümler (SAS)", () => {
  it("açıkta Model, Çıktı biçimi, Talimat; Çalışma biçimi kapalı, başlığa tıklayınca anahtarlar görünür", async () => {
    const user = renderStep()
    expect(screen.getByRole("combobox", { name: "Model" })).toBeInTheDocument()
    expect(screen.getByRole("combobox", { name: "Çıktı biçimi" })).toBeInTheDocument()
    expect(screen.getByRole("textbox", { name: "Talimat (sistem promptu)" })).toBeInTheDocument()
    expect(screen.queryByRole("checkbox", { name: /Uzun işte plan yap/ })).toBeNull()

    const work = screen.getByRole("button", { name: /Çalışma biçimi/ })
    expect(work).toHaveAttribute("aria-expanded", "false")
    expect(work).toHaveTextContent("1 / 6 seçili") // akış varsayılan açık
    await user.click(work)
    expect(screen.getByRole("checkbox", { name: /Uzun işte plan yap/ })).toBeInTheDocument()
  })

  it("Gelişmiş başlığında güncel değerler; kapalıyken yaratıcılık ve tur alanı yok", () => {
    renderStep()
    expect(advanced()).toHaveTextContent("Yaratıcılık 0,2 · 8 araç turu · model önerisiyle")
    expect(advanced()).toHaveAttribute("aria-expanded", "false")
    expect(screen.queryByRole("spinbutton", { name: "Araç turu sınırı" })).toBeNull()
  })

  it("örnekleme değeri girilmişse Gelişmiş açık gelir ve sayaç başlıkta", async () => {
    renderStep({ sampling: { top_k: 40 } })
    expect(advanced()).toHaveAttribute("aria-expanded", "true")
    expect(advanced()).toHaveTextContent("1 örnekleme ayarı")
    expect(await screen.findByRole("spinbutton", { name: "Aday sayısı (top_k)" })).toHaveValue(40)
  })

  it("araç turu hatasında Gelişmiş açılır ve hata görünür", async () => {
    renderStep({}, "1 ile 64 arasında bir sayı yaz.")
    expect(await screen.findByRole("spinbutton", { name: "Araç turu sınırı" })).toBeVisible()
    expect(advanced()).toHaveAttribute("aria-expanded", "true")
    const section = advanced().closest("section")
    expect(section).not.toBeNull()
    if (section) expect(within(section).getAllByText("1 ile 64 arasında bir sayı yaz.").length).toBeGreaterThan(0)
  })

  it("kod çalıştırma açık ve tur 16'dan azsa başlıkta öneri", () => {
    renderStep({ code_exec: true })
    expect(advanced()).toHaveTextContent("kod için en az 16 tur önerilir")
  })
})
