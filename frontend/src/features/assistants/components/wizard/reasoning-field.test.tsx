/** Düşünme seçimi (RE): Davranış'ta Model'in yanında ve ses kartında; seçenekler modelin yeteneğinden, yeteneksiz
 * modelde alan yok. Yeni asistan modelin önerisiyle açılır, kayıtlı asistan boş kalır; model değişince temizlik. */
import { useEffect } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useForm, useWatch } from "react-hook-form"
import { afterEach, describe, expect, it, vi } from "vitest"

import { useReasoningSync, VoiceReasoningField } from "@/features/assistants/components/wizard/reasoning-field"
import { StepBehavior } from "@/features/assistants/components/wizard/step-behavior"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import type { WizardValues } from "@/features/assistants/schemas"
import { definitionOf, fromAssistant, newAssistantValues } from "@/features/assistants/wizard-values"
import type { ReasoningSpec } from "@/lib/models/reasoning"
import { PENDING, stubApi } from "@/test/app-router"

const SPEC: ReasoningSpec = { levels: ["none", "low", "high", "xhigh"], default: "none", suggested: "high" }
const QWEN4 = { role: "strong", name: "hisar-qwen4-35b-a3b", context: 65536, sampling: [], reasoning: SPEC }
// Yerel model: düşünme tablosu yok (`reasoning` yok)
const PLAIN = { role: "medium", name: "hisar-qwen2.5-14b", context: 32768, sampling: [] }

type OnValues = (v: WizardValues) => void

function Harness({ start, fresh, onValues }: { start: WizardValues; fresh: boolean; onValues: OnValues }) {
  const form = useForm<WizardValues>({ defaultValues: start }) as Form
  useReasoningSync(form, fresh)
  const values = useWatch({ control: form.control, compute: (v) => v })
  useEffect(() => onValues(values), [onValues, values])
  return (
    <>
      <StepBehavior form={form} templates={[]} />
      <VoiceReasoningField form={form} />
    </>
  )
}

function renderStep(start: WizardValues, fresh: boolean, models: unknown = [QWEN4, PLAIN]) {
  stubApi({ "/models": models, "/playground/models": [], "/guardrails/profiles": PENDING })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const onValues = vi.fn<OnValues>()
  render(
    <QueryClientProvider client={client}>
      <Harness start={start} fresh={fresh} onValues={onValues} />
    </QueryClientProvider>
  )
  // Formun son değeri (her değişimde çağrılır)
  const seen = {
    get current() {
      return onValues.mock.lastCall?.[0]
    },
  }
  return { user: userEvent.setup(), seen }
}

const saved = (definition: Record<string, unknown> = {}) =>
  fromAssistant({
    name: "İK",
    collection_ids: [],
    definition: { model: "strong", system_prompt: "Kaynak göster.", tools: [], ...definition },
  } as never)

const thinking = () => screen.findByRole("combobox", { name: "Düşünme" })
const options = (select: HTMLElement) =>
  within(select)
    .getAllByRole("option")
    .map((o) => o.textContent)

afterEach(() => vi.unstubAllGlobals())

describe("sihirbaz › Davranış › Düşünme (RE)", () => {
  it("yetenekli modelde Model'in yanında; seçenekler modelden, boş = model varsayılanı", async () => {
    renderStep(saved(), false)
    const select = await thinking()
    expect(options(select)).toEqual(["Model varsayılanı (Kapalı)", "Kapalı", "Düşük", "Yüksek", "Çok yüksek"])
    expect(screen.getByText("Yüksek seviye daha uzun sürer ve daha çok jeton harcar.")).toBeInTheDocument()
    // Aynı ızgarada Model'den hemen sonra
    const model = screen.getByRole("combobox", { name: "Model" })
    const grid = model.closest(".grid")
    expect(grid).toContainElement(select)
    expect(within(grid as HTMLElement).getAllByRole("combobox")[1]).toBe(select)
  })

  it("yeteneği olmayan modelde ve liste yüklenmemişken alan yok", async () => {
    renderStep(saved({ model: "medium" }), false)
    await screen.findByRole("option", { name: "hisar-qwen2.5-14b" })
    expect(screen.queryByRole("combobox", { name: "Düşünme" })).toBeNull()
    expect(screen.queryByRole("combobox", { name: "Seste düşünme" })).toBeNull()
  })

  it("liste beklerken alan yok", () => {
    renderStep(saved(), false, PENDING)
    expect(screen.queryByRole("combobox", { name: "Düşünme" })).toBeNull()
  })

  it("yeni asistan modelin önerisiyle açılır (K1) ve seviye tanıma gider", async () => {
    const { seen } = renderStep(newAssistantValues(), true)
    expect(await thinking()).toHaveValue("high")
    await waitFor(() => expect(seen.current?.reasoning_effort).toBe("high"))
    expect(seen.current && definitionOf(seen.current, null, SPEC).reasoning_effort).toBe("high")
  })

  it("kayıtlı asistan boş kalır: tanıma alan gitmez (K1)", async () => {
    const { seen } = renderStep(saved(), false)
    expect(await thinking()).toHaveValue("")
    expect(seen.current?.reasoning_effort).toBe("")
  })

  it("model değişince: yeteneksiz modelde ikisi de boşalır; geri dönünce kayıtlı asistanda boş kalır", async () => {
    const start = saved({ reasoning_effort: "xhigh", voice: { voice: "default", reasoning_effort: "low" } })
    const { user, seen } = renderStep({ ...start, voice: { ...start.voice, enabled: true } }, false)
    expect(await thinking()).toHaveValue("xhigh")
    expect(screen.getByRole("combobox", { name: "Seste düşünme" })).toHaveValue("low")

    await user.selectOptions(screen.getByRole("combobox", { name: "Model" }), "medium")
    await waitFor(() => expect(screen.queryByRole("combobox", { name: "Düşünme" })).toBeNull())
    expect(seen.current?.reasoning_effort).toBe("")
    expect(seen.current?.voice.reasoning_effort).toBe("")

    await user.selectOptions(screen.getByRole("combobox", { name: "Model" }), "strong")
    expect(await thinking()).toHaveValue("")
  })

  it("yeni asistanda model geri gelince ön değer yeniden gelir", async () => {
    const { user } = renderStep(newAssistantValues(), true)
    expect(await thinking()).toHaveValue("high")
    await user.selectOptions(screen.getByRole("combobox", { name: "Model" }), "medium")
    await waitFor(() => expect(screen.queryByRole("combobox", { name: "Düşünme" })).toBeNull())
    await user.selectOptions(screen.getByRole("combobox", { name: "Model" }), "strong")
    expect(await thinking()).toHaveValue("high")
  })
})

describe("sihirbaz › ses kanalı › Seste düşünme (RE)", () => {
  it("varsayılanı model varsayılanı (Kapalı); yeni asistanda da öneri almaz", async () => {
    const { seen } = renderStep(newAssistantValues(), true)
    const select = await screen.findByRole("combobox", { name: "Seste düşünme" })
    expect(select).toHaveValue("")
    expect(options(select)[0]).toBe("Model varsayılanı (Kapalı)")
    expect(screen.getByText("Açmak cevabı geciktirir; seste Kapalı önerilir.")).toBeInTheDocument()
    expect(seen.current?.voice.reasoning_effort).toBe("")
  })
})
