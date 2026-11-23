import { screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { health, usage } from "@/test/fixtures/analytics"
import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const ADMIN = me(["analytics.view"])
const PAGE = "/analytics/records"
const HEALTH = "/usage/assistant-health"

const METRICS = { completion_tokens: 10, failed: 0, prompt_tokens: 20, requests: 7, spend: 1.5, tokens: 30 }

afterEach(() => vi.unstubAllGlobals())

describe("Kayıtlar sayfası", () => {
  it("yükleniyor: başlık ve iskelet; CSV düğmesi veri gelmeden yok", async () => {
    stubApi({ "/usage": PENDING, [HEALTH]: PENDING })
    await renderRoute(PAGE, ADMIN)
    expect(await screen.findByRole("heading", { level: 1, name: "Kayıtlar" })).toBeInTheDocument()
    const page = await content()
    expect(page.getAllByRole("status").length).toBeGreaterThan(0)
    expect(page.queryByRole("button", { name: "CSV olarak indir" })).toBeNull()
  })

  it("boş: kırılım sekmesi dönemde çağrı olmadığını söyler", async () => {
    stubApi({ "/usage": usage(), [HEALTH]: health() })
    await renderRoute(PAGE, ADMIN)
    expect((await screen.findAllByText("Bu dönemde asistan çağrısı yok.")).length).toBeGreaterThan(0)
    expect(screen.getByRole("tab", { name: /Asistanlar/ })).toHaveAttribute("aria-selected", "true")
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ "/usage": apiError(403, "forbidden"), [HEALTH]: PENDING })
    await renderRoute(PAGE, ADMIN)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("dolu: asistan satırı ve CSV düğmesi", async () => {
    stubApi({
      "/usage": usage({ by_assistant: [{ kind: "portal", name: "İK asistanı", ref: "ik", metrics: METRICS }] }),
      [HEALTH]: health(),
    })
    await renderRoute(PAGE, ADMIN)
    expect(await screen.findByRole("button", { name: /İK asistanı/ })).toBeEnabled()
    expect((await content()).getByRole("button", { name: "CSV olarak indir" })).toBeInTheDocument()
  })
})
