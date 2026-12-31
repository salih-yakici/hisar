import { act, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { PENDING, apiError, me, renderRoute, stubApi } from "@/test/app-router"

const ADMIN = me(["studio.assistants.manage"])

afterEach(() => {
  vi.unstubAllGlobals()
  sessionStorage.clear()
})

describe("sihirbaz › yeni asistanın arama kipi (AKK)", () => {
  it("boş sihirbaz “Model karar versin” (auto) ile başlar; Önerilen rozeti auto'da", async () => {
    // Katalog boş döner; öteki uçlar beklemede kalır (kartın görünmesi için gerekmez)
    stubApi({ "/catalog/assistants": [] })
    await renderRoute("/assistants/new?from=blank&step=knowledge", ADMIN)
    const user = userEvent.setup()
    // Belge araçları ve arama kipi Bilgi tabanı adımında (ATA K1)
    await user.click(await screen.findByRole("checkbox", { name: /Dokümanlarda ara/ }))

    const auto = screen.getByRole("radio", { name: /Model karar versin/ })
    expect(auto).toBeChecked()
    expect(auto.closest("label")).toHaveTextContent("Önerilen")
    expect(screen.getByRole("radio", { name: /Her soruda ara/ })).not.toBeChecked()
    const group = screen.getByRole("radiogroup", { name: "Arama kipi" })
    expect(within(group).getAllByRole("radio", { checked: true })).toEqual([auto])
  })
})

describe("sihirbaz › Değerlendir adımı (SAS)", () => {
  it("dış form yok; İleri form göndermeden Dene ve yayınla'ya geçer", async () => {
    stubApi({ "/catalog/assistants": [] })
    const { router } = await renderRoute("/assistants/new?from=blank&step=evaluate", ADMIN)
    const user = userEvent.setup()
    const heading = await screen.findByRole("heading", { name: "Değerlendir" })
    expect(heading.closest("form")).toBeNull()
    await user.click(screen.getByRole("button", { name: /İleri/ }))
    expect(await screen.findByRole("heading", { name: "Dene ve yayınla" })).toBeInTheDocument()
    expect(router.state.location.search).toMatchObject({ step: "try" })
    // Yeni asistanda kaydetme altta kalır, şerit yok (TPD)
    expect(screen.getByRole("button", { name: "Taslak olarak oluştur" })).toBeEnabled()
    expect(screen.queryByRole("button", { name: "Taslağı kaydet" })).toBeNull()
  })
})

const template = (slug: string, name: string) => ({
  category: "Genel",
  document_types: [],
  evaluation: null,
  example_questions: [],
  task_prompt: "",
  version: 1,
  slug,
  name,
  description: "Sorular.",
  verified: false,
  definition: { model: "strong", system_prompt: "Yardım et.", tools: [] },
})

describe("sihirbaz › yeni asistanda sunucu hatası (TPD)", () => {
  it("adreste şablon değişince form yeni şablonla kurulur", async () => {
    stubApi({ "/catalog/assistants": [template("ik", "İK asistanı"), template("bt", "BT asistanı")] })
    const { router } = await renderRoute("/assistants/new?template=ik", ADMIN)
    expect(await screen.findByRole("textbox", { name: "Asistanın adı" })).toHaveValue("İK asistanı")
    await act(() => router.navigate({ to: "/assistants/new", search: { template: "bt" } }))
    await waitFor(() => expect(screen.getByRole("textbox", { name: "Asistanın adı" })).toHaveValue("BT asistanı"))
  })

  it("son adımda ada bağlı hata ilk adımı açar; şablon paneli gelse de hata kalır ve ad odaklanır", async () => {
    const fetch = stubApi({
      "/catalog/assistants": [template("ik", "İK asistanı")],
      "/assistants": () => {
        const init = (fetch.mock.lastCall as unknown as [string, RequestInit?])[1]
        return init?.method === "POST" ? apiError(409, "assistant_limit_reached") : []
      },
    })
    await renderRoute("/assistants/new?template=ik&step=try", ADMIN)
    await userEvent.click(await screen.findByRole("button", { name: "Taslak olarak oluştur" }))
    const name = await screen.findByRole("textbox", { name: "Asistanın adı" })
    await waitFor(() => expect(name).toHaveFocus())
    expect(name).toHaveAttribute("aria-invalid", "true")
    expect(name).toHaveValue("İK asistanı")
  })
})

describe("sihirbaz › Koruma adımı yok (SAS)", () => {
  it("eski ?step=guard ilk adımı açar; koruma profili Davranış'ın sonunda", async () => {
    stubApi({ "/catalog/assistants": [] })
    await renderRoute("/assistants/new?from=blank&step=guard", ADMIN)
    expect(await screen.findByRole("heading", { name: "Temel bilgiler" })).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: /Koruma/ })).toBeNull()
  })

  it("Davranış adımının sonunda Koruma bölümü ve guard yuvası", async () => {
    stubApi({ "/catalog/assistants": [], "/guardrails/profiles": PENDING })
    await renderRoute("/assistants/new?from=blank&step=behavior", ADMIN)
    const section = await screen.findByRole("region", { name: "Koruma" })
    // Yuva rota katmanından (GuardProfileField): profiller yüklenirken iskelet
    expect(within(section).getByRole("status")).toHaveTextContent("Yükleniyor…")
  })
})
