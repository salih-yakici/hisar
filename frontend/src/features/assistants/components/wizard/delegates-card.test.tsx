/** Yetenekler › Alt asistanlar (ATA Kabul 3): seçim sınırı kurumdan, arama, sunucunun bağ hataları bu bölümde,
 * "İşi alt görevlere böl" aynı bölümde (K2). */
import { useEffect } from "react"
import { act, render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useForm, useWatch } from "react-hook-form"
import { afterEach, describe, expect, it, vi } from "vitest"

import { DelegatesCard } from "@/features/assistants/components/wizard/delegates-card"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import type { WizardValues } from "@/features/assistants/schemas"
import type { Assistant } from "@/features/assistants/types"
import {
  SERVER_ERROR_FIELDS,
  SERVER_FIELDS,
  SERVER_FIELD_MESSAGES,
  fromAssistant,
} from "@/features/assistants/wizard-values"
import { ApiError } from "@/lib/api-error"
import { applyServerError } from "@/lib/form-errors"
import { TENANT_LIMITS_DEFAULT } from "@/lib/tenant-limits/defaults"

const pub = (slug: string, name: string, description: string, definition: object = {}) => ({
  slug,
  name,
  description,
  published_version: 1,
  definition: { model: "strong", system_prompt: "x", tools: [], ...definition },
})
const ASSISTANTS = [
  pub("vpn", "Ağ ve VPN uzmanı", "VPN ve Wi-Fi sorunları"),
  pub("hw", "Donanım envanteri", "Zimmet ve garanti"),
  pub("lic", "Lisans takibi", "Yazılım lisansları", { mcp: ["jira"], mcp_write: true }),
  pub("ik", "İK politikası", "İzin ve yan haklar"),
  { ...pub("taslak", "Taslak asistan", "Yayında değil"), published_version: null },
  pub("kendi", "Kendisi", "Düzenlenen asistan"),
]
vi.mock("@/features/assistants/hooks/use-assistants", () => ({
  useAssistants: () => ({ isPending: false, isError: false, isSuccess: true, data: ASSISTANTS }),
}))
let delegatesMax = 2
vi.mock("@/lib/tenant-limits/hooks", () => ({
  useTenantLimits: () => ({ ...TENANT_LIMITS_DEFAULT, delegates_per_assistant: delegatesMax }),
}))

let form: Form | undefined
let latest: WizardValues | undefined
function Harness({ delegates }: { delegates: string[] }) {
  const base = fromAssistant({
    name: "BT",
    slug: "kendi",
    collection_ids: [],
    definition: {
      model: "strong",
      system_prompt: "x",
      tools: [],
      delegates: delegates.map((assistant) => ({ assistant, when: "" })),
    },
  } as unknown as Assistant)
  const f = useForm<WizardValues>({ defaultValues: base }) as Form
  const values = useWatch({ control: f.control }) as WizardValues
  useEffect(() => {
    form = f
    latest = values
  }, [f, values])
  return <DelegatesCard form={f} self="kendi" />
}

async function renderCard(delegates: string[] = [], open = true) {
  render(<Harness delegates={delegates} />)
  const user = userEvent.setup()
  if (open) await user.click(screen.getByRole("button", { name: /Alt asistanlar/ }))
  return user
}

afterEach(() => {
  delegatesMax = 2
  form = undefined
  latest = undefined
})

describe("sihirbaz › Alt asistanlar (ATA)", () => {
  it("seçenekler yayınlanmış ve kendisi olmayan asistanlar; başlıkta adlar ve kurum sınırıyla sayaç", async () => {
    await renderCard(["vpn"])
    const head = screen.getByRole("button", { name: /Alt asistanlar/ })
    expect(head).toHaveTextContent("Ağ ve VPN uzmanı")
    expect(head).toHaveTextContent("1/2")
    const ask = screen.getByRole("group", { name: "Başka asistana sor" })
    expect(
      within(ask)
        .getAllByRole("checkbox")
        .map((c) => c.getAttribute("id"))
    ).toEqual([
      "wz-alt-pick-vpn", // açılışta seçili üstte
      "wz-alt-pick-hw",
      "wz-alt-pick-ik",
      "wz-alt-pick-lic",
    ])
    expect(screen.getByText("Onaylı yazma açık: yazma işlemleri onayına gelir")).toBeInTheDocument()
    expect(screen.getByRole("textbox", { name: "Ne zaman sorulsun?" })).toBeInTheDocument()
  })

  it("sınır kurumdan: 2'de üçüncü seçilemez, “Sınır doldu” yazar; seçili olan kaldırılabilir", async () => {
    const user = await renderCard(["vpn", "hw"])
    const ik = screen.getByRole("checkbox", { name: "İK politikası" })
    expect(ik).toBeDisabled()
    expect(ik.closest("label")).toHaveTextContent("Sınır doldu")
    await user.click(screen.getByRole("checkbox", { name: "Ağ ve VPN uzmanı" }))
    expect(ik).toBeEnabled()
    expect(ik.closest("label")).not.toHaveTextContent("Sınır doldu")
  })

  it("sınır kurumdan: 4'te üçüncü de seçilir (sabit 3 yok)", async () => {
    delegatesMax = 4
    const user = await renderCard(["vpn", "hw", "lic"])
    const ik = screen.getByRole("checkbox", { name: "İK politikası" })
    expect(ik).toBeEnabled()
    await user.click(ik)
    expect(latest?.delegates.map((d) => d.assistant)).toEqual(["vpn", "hw", "lic", "ik"])
    expect(screen.getByRole("button", { name: /Alt asistanlar/ })).toHaveTextContent("4/4")
  })

  it("arama ad ve açıklamada; seçili olan aramada da görünür; eşleşme yoksa yönlendiren metin", async () => {
    const user = await renderCard(["vpn"])
    const search = screen.getByRole("searchbox", { name: "Asistanlarda ara" })
    await user.type(search, "zimmet")
    const ids = () =>
      within(screen.getByRole("group", { name: "Başka asistana sor" }))
        .getAllByRole("checkbox")
        .map((c) => c.getAttribute("id"))
    expect(ids()).toEqual(["wz-alt-pick-vpn", "wz-alt-pick-hw"])
    await user.clear(search)
    await user.type(search, "muhasebe")
    expect(ids()).toEqual(["wz-alt-pick-vpn"])
    expect(screen.getByText(/“muhasebe” ile eşleşen yayınlanmış asistan yok/)).toBeInTheDocument()
  })

  it("sunucunun iki yönlü bağ ve geçersiz seçim hatası bu bölümde; bölüm kapalıysa açılır", async () => {
    await renderCard(["vpn"], false)
    const head = screen.getByRole("button", { name: /Alt asistanlar/ })
    expect(head).toHaveAttribute("aria-expanded", "false")
    act(() =>
      applyServerError(
        form as Form,
        new ApiError(422, "delegate_cycle", "r1"),
        SERVER_ERROR_FIELDS,
        SERVER_FIELDS,
        SERVER_FIELD_MESSAGES
      )
    )
    expect(head).toHaveAttribute("aria-expanded", "true")
    expect(screen.getByText("Seçtiğin asistan zaten bu asistana soruyor; iki yönlü bağ kurulamaz.")).toBeInTheDocument()
    expect(form?.formState.errors.root).toBeUndefined()

    act(() =>
      applyServerError(
        form as Form,
        new ApiError(422, "delegate_invalid", "r2"),
        SERVER_ERROR_FIELDS,
        SERVER_FIELDS,
        SERVER_FIELD_MESSAGES
      )
    )
    expect(screen.getByText("Alt asistan kurumunda yayınlanmış başka bir asistan olmalı.")).toBeInTheDocument()
  })

  it("sunucunun sınır aşımı (alansız validation_error) formun altına düşer; ekran sınırı kurumdan tutar", async () => {
    await renderCard(["vpn"])
    act(() =>
      applyServerError(
        form as Form,
        new ApiError(422, "validation_error", "r3"),
        SERVER_ERROR_FIELDS,
        SERVER_FIELDS,
        SERVER_FIELD_MESSAGES
      )
    )
    expect(form?.formState.errors.delegates).toBeUndefined()
    expect(form?.formState.errors.root).toBeDefined()
  })

  it("“İşi alt görevlere böl” bu bölümde; seçilince başlık özetine girer", async () => {
    const user = await renderCard()
    const group = screen.getByRole("group", { name: "Alt görevler" })
    await user.click(within(group).getByRole("checkbox", { name: /İşi alt görevlere böl/ }))
    expect(latest?.subtasks).toBe(true)
    expect(screen.getByRole("button", { name: /Alt asistanlar/ })).toHaveTextContent("alt görevlere böler")
  })
})
