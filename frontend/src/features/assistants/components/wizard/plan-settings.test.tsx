/** Davranış › Plan (PY): plan modu, Kapalı modda pasif plan onayı (K1), iş akışı satırları ve kurumun satır sınırı (K2). */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useEffect } from "react"
import { useForm } from "react-hook-form"
import { afterEach, describe, expect, it, vi } from "vitest"

import { PlanSettings, usePlanSummary } from "@/features/assistants/components/wizard/plan-settings"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import type { WizardValues } from "@/features/assistants/schemas"
import { definitionOf, fromAssistant } from "@/features/assistants/wizard-values"
import { stubApi } from "@/test/app-router"

let form: Form | undefined
const values = () => form?.getValues()

function Harness({ over, onForm }: { over: Partial<WizardValues>; onForm: (f: Form) => void }) {
  const base = fromAssistant({
    name: "Zafiyet",
    collection_ids: [],
    definition: { model: "strong", system_prompt: "x", tools: [] },
  } as never)
  const f = useForm<WizardValues>({ defaultValues: { ...base, ...over } }) as Form
  useEffect(() => {
    onForm(f)
  }, [f, onForm])
  const summary = usePlanSummary(f)
  return (
    <>
      <p data-testid="summary">{summary}</p>
      <PlanSettings form={f} />
    </>
  )
}

function renderPlan(over: Partial<WizardValues> = {}, maxRows = 8) {
  stubApi({ "/tenants/me": { limits: { plan_steps_per_run: maxRows }, timezone: "UTC" } })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <Harness
        over={over}
        onForm={(f) => {
          form = f
        }}
      />
    </QueryClientProvider>
  )
  return userEvent.setup()
}

const approval = () => screen.getByRole("checkbox", { name: /Planı önce bana sor/ })
const mode = (name: string) => screen.getByRole("radio", { name: new RegExp(`^${name}`) })

afterEach(() => {
  vi.unstubAllGlobals()
  form = undefined
})

describe("sihirbaz › Plan (PY)", () => {
  it("planı olmayan asistan Kapalı: plan onayı pasif, iş akışı düzenleyicisi yok", () => {
    renderPlan()
    expect(mode("Kapalı")).toBeChecked()
    expect(approval()).toBeDisabled()
    expect(approval()).not.toBeChecked()
    expect(screen.getByText("İş akışı, plan modu açıkken tanımlanır.")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Satır ekle" })).toBeNull()
    expect(screen.getByTestId("summary")).toHaveTextContent("Kapalı")
  })

  it("Gerektiğinde seçilince plan onayı açılabilir, boş iş akışı yönlendirir", async () => {
    const user = renderPlan()
    await user.click(mode("Gerektiğinde"))
    expect(approval()).toBeEnabled()
    await user.click(approval())
    expect(approval()).toBeChecked()
    expect(screen.getByText(/Satır yok: asistan planı kendisi kurar/)).toBeInTheDocument()
    expect(screen.getByTestId("summary")).toHaveTextContent("Gerektiğinde · plan onayı")
  })

  it("klavyeyle mod değişir (ok tuşları), Tab sırası mod → plan onayı", async () => {
    const user = renderPlan({ plan_mode: "when_needed" })
    // Radix odağı bir sonraki tikte taşır ve basılı ok tuşuyla seçer (retrieval-card deseni)
    const press = async (key: string, name: string) => {
      await user.keyboard(`{${key}>}`)
      await waitFor(() => expect(mode(name)).toBeChecked())
      await user.keyboard(`{/${key}}`)
      expect(mode(name)).toHaveFocus()
    }
    mode("Gerektiğinde").focus()
    await press("ArrowDown", "Her zaman")
    expect(values()?.plan_mode).toBe("always")
    await press("ArrowUp", "Gerektiğinde")
    await user.tab()
    expect(approval()).toHaveFocus()
  })

  it("satır ekle, zorunlu işaretle, sırala, sil; özet satır ve zorunlu sayısını yazar", async () => {
    const user = renderPlan({ plan_mode: "always" })
    await user.click(screen.getByRole("button", { name: "Satır ekle" }))
    await user.type(screen.getByRole("textbox", { name: "İş akışı satırı 1" }), "Bülteni oku")
    await user.click(screen.getByRole("button", { name: "Satır ekle" }))
    await user.type(screen.getByRole("textbox", { name: "İş akışı satırı 2" }), "Rapor yaz")
    const rows = screen.getAllByRole("listitem")
    await user.click(within(rows[1]).getByRole("checkbox", { name: "Zorunlu" }))
    expect(screen.getByTestId("summary")).toHaveTextContent("Her zaman · 2 satırlık iş akışı (1 zorunlu)")

    expect(screen.getByRole("button", { name: "Satır 1: yukarı taşı" })).toBeDisabled()
    expect(screen.getByRole("button", { name: "Satır 2: aşağı taşı" })).toBeDisabled()
    await user.click(screen.getByRole("button", { name: "Satır 2: yukarı taşı" }))
    expect(values()?.workflow).toEqual([
      { text: "Rapor yaz", required: true },
      { text: "Bülteni oku", required: false },
    ])
    await user.click(screen.getByRole("button", { name: "Satır 2: sil" }))
    expect(values()?.workflow).toEqual([{ text: "Rapor yaz", required: true }])
  })

  it("satır sayısı kurumun plan adımı sınırında durur", async () => {
    const user = renderPlan({ plan_mode: "when_needed" }, 2)
    const add = screen.getByRole("button", { name: "Satır ekle" })
    await vi.waitFor(() => expect(screen.getByText("0 / 2 satır (kurumun plan adımı sınırı)")).toBeInTheDocument())
    await user.click(add)
    await user.click(add)
    expect(add).toBeDisabled()
  })

  it("Kapalı moda dönünce satırlar formda kalır, kaydedilmeyeceği yazılır; tanıma gitmez (teslim notu 8)", async () => {
    const rows = [{ text: "Bülteni oku", required: true }]
    const user = renderPlan({ plan_mode: "when_needed", plan_approval: true, workflow: rows })
    await user.click(mode("Kapalı"))
    expect(screen.getByText("Plan modu kapalı: iş akışındaki 1 satır kaydedilmez.")).toBeInTheDocument()
    expect(approval()).not.toBeChecked()
    expect(values()?.workflow).toEqual(rows)
    const v = values()
    const d = v && definitionOf(v, null)
    expect(d).toMatchObject({ plan_mode: "off", planning: false, plan_approval: false, workflow: [] })
  })
})
