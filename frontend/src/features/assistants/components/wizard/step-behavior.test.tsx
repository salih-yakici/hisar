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
import { definitionOf, fromAssistant } from "@/features/assistants/wizard-values"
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
  return (
    <>
      <button type="button" onClick={() => form.clearErrors("max_tool_calls")}>
        hatayı temizle
      </button>
      <StepBehavior form={form} templates={[]} />
    </>
  )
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
    expect(screen.queryByRole("checkbox", { name: /Kullanıcı belleği/ })).toBeNull()

    const work = screen.getByRole("button", { name: /Çalışma biçimi/ })
    expect(work).toHaveAttribute("aria-expanded", "false")
    expect(work).toHaveTextContent("1 / 3 seçili") // akış varsayılan açık; plan ayrı bölümde (PY), alt görevler Yetenekler'de (ATA K2)
    await user.click(work)
    expect(screen.getByRole("checkbox", { name: /Kullanıcı belleği/ })).toBeInTheDocument()
    expect(screen.queryByRole("checkbox", { name: /İşi alt görevlere böl/ })).toBeNull()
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
    // Başlık altında ve alanın altında birer kez
    expect(screen.getAllByText("1 ile 64 arasında bir sayı yaz.")).toHaveLength(2)
    const fields = screen.getByRole("group", { name: "Gelişmiş" })
    expect(within(fields).getByText("1 ile 64 arasında bir sayı yaz.")).toBeInTheDocument()
  })

  it("hata düzelince Gelişmiş açık kalır; hata varken başlıkla kapatılabilir", async () => {
    const user = renderStep({}, "1 ile 64 arasında bir sayı yaz.")
    await screen.findByRole("spinbutton", { name: "Araç turu sınırı" })
    await user.click(screen.getByRole("button", { name: "hatayı temizle" }))
    expect(screen.queryByText("1 ile 64 arasında bir sayı yaz.")).toBeNull()
    expect(advanced()).toHaveAttribute("aria-expanded", "true")
    expect(screen.getByRole("spinbutton", { name: "Araç turu sınırı" })).toBeVisible()
  })

  it("hata varken başlığa tıklayınca kat kapanır", async () => {
    const user = renderStep({}, "1 ile 64 arasında bir sayı yaz.")
    await screen.findByRole("spinbutton", { name: "Araç turu sınırı" })
    await user.click(advanced())
    expect(advanced()).toHaveAttribute("aria-expanded", "false")
    expect(screen.queryByRole("spinbutton", { name: "Araç turu sınırı" })).toBeNull()
  })

  it("kod çalıştırma açık ve tur 16'dan azsa başlıkta öneri", () => {
    renderStep({ code_exec: true })
    expect(advanced()).toHaveTextContent("kod için en az 16 tur önerilir")
  })
})

describe("sihirbaz › Davranış › Koruma yuvası (KS)", () => {
  function GuardHarness({
    onValues,
  }: {
    onValues: (v: Pick<WizardValues, "guard_profile" | "semantic_guard">) => void
  }) {
    const base = fromAssistant({
      name: "İK",
      collection_ids: [],
      definition: { model: "strong", system_prompt: "Kaynak göster.", tools: [] },
    } as never)
    const form = useForm<WizardValues>({ defaultValues: base }) as Form
    useEffect(() => {
      form.setError("semantic_guard", { message: "taban istiyor" })
    }, [form])
    return (
      <>
        <button type="button" onClick={() => onValues(form.getValues())}>
          değerleri oku
        </button>
        <StepBehavior
          form={form}
          templates={[]}
          guard={(slot) => (
            <div>
              <span>profil: {slot.profile || "varsayılan"}</span>
              <span>anlamsal: {String(slot.semantic)}</span>
              <span>hata: {slot.semanticError}</span>
              <button type="button" onClick={() => slot.onProfile("p2")}>
                profil seç
              </button>
              <button type="button" onClick={() => slot.onSemantic(false)}>
                anlamsalı kapat
              </button>
              <button type="button" onClick={() => slot.onSemanticSync(false)}>
                kilit düzelt
              </button>
              <span>kirli: {String(form.formState.isDirty)}</span>
            </div>
          )}
        />
      </>
    )
  }

  it("yuva form değerini ve hatasını alır; seçim ve anahtar forma yazılır", async () => {
    stubApi({ "/models": MODELS, "/playground/models": [] })
    const onValues = vi.fn()
    render(
      <QueryClientProvider client={new QueryClient()}>
        <GuardHarness onValues={onValues} />
      </QueryClientProvider>
    )
    const user = userEvent.setup()
    expect(screen.getByText("profil: varsayılan")).toBeInTheDocument()
    expect(await screen.findByText("hata: taban istiyor")).toBeInTheDocument()
    // Kilit düzeltmesi formu kirletmez
    await user.click(screen.getByRole("button", { name: "kilit düzelt" }))
    expect(screen.getByText("anlamsal: false")).toBeInTheDocument()
    expect(screen.getByText("kirli: false")).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "profil seç" }))
    await user.click(screen.getByRole("button", { name: "anlamsalı kapat" }))
    expect(screen.getByText("profil: p2")).toBeInTheDocument()
    expect(screen.getByText("anlamsal: false")).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "değerleri oku" }))
    expect(onValues).toHaveBeenCalledWith(expect.objectContaining({ guard_profile: "p2", semantic_guard: false }))
  })
})

describe("sihirbaz › Davranış › Koruma kapalı (KYR)", () => {
  function OffHarness({ onValues }: { onValues: (v: WizardValues) => void }) {
    const base = fromAssistant({
      name: "İK",
      collection_ids: [],
      definition: { model: "strong", system_prompt: "Kaynak göster.", tools: [], guard_profile: "p2" },
    } as never)
    const form = useForm<WizardValues>({ defaultValues: base }) as Form
    return (
      <>
        <button type="button" onClick={() => onValues(form.getValues())}>
          değerleri oku
        </button>
        <StepBehavior
          form={form}
          templates={[]}
          guard={(slot) => (
            <div>
              <span>profil: {slot.profile || "boş"}</span>
              <span>açık: {String(slot.enabled)}</span>
              <button type="button" onClick={() => slot.onEnabled(false)}>
                korumayı kapat
              </button>
              <span>kirli: {String(form.formState.isDirty)}</span>
            </div>
          )}
        />
      </>
    )
  }

  it("kapatınca profil alanı boşalır, form kirlenir; tanımda profil yok", async () => {
    stubApi({ "/models": MODELS, "/playground/models": [] })
    const onValues = vi.fn()
    render(
      <QueryClientProvider client={new QueryClient()}>
        <OffHarness onValues={onValues} />
      </QueryClientProvider>
    )
    const user = userEvent.setup()
    expect(screen.getByText("profil: p2")).toBeInTheDocument()
    expect(screen.getByText("açık: true")).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "korumayı kapat" }))
    expect(screen.getByText("profil: boş")).toBeInTheDocument()
    expect(screen.getByText("açık: false")).toBeInTheDocument()
    expect(screen.getByText("kirli: true")).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "değerleri oku" }))
    const values = onValues.mock.calls[0][0] as WizardValues
    expect(values).toMatchObject({ guard_enabled: false, guard_profile: "" })
    expect(definitionOf(values, null)).toMatchObject({ guard_enabled: false, guard_profile: null })
  })
})
