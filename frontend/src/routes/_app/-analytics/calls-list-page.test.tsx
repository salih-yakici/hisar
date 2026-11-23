import { screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const ADMIN = me(["voice.calls.view"])
const PAGE = "/analytics/calls/list"
const LIST = "/voice/calls"
const CALL_ID = "0b6a9f3e-1c2d-4e5f-8a9b-0c1d2e3f4a5b"

const call = {
  id: CALL_ID,
  actor: "ayse@ornek.com",
  analysis_status: "done",
  assistant: "ik",
  created_at: "2026-11-22T10:00:00Z",
  duration_s: 95,
  end_reason: "client_left",
  errors: ["stt"],
  interruptions: 0,
  latency_avg_ms: 800,
  quality_score: 0.7,
  sentiment: null,
  turns: 4,
}

afterEach(() => vi.unstubAllGlobals())

describe("Görüşme kayıtları sayfası", () => {
  it("yükleniyor: liste iskeleti ve seçim ipucu", async () => {
    stubApi({ [LIST]: PENDING })
    await renderRoute(PAGE, ADMIN)
    expect(await screen.findByRole("heading", { level: 1, name: "Görüşmeler" })).toBeInTheDocument()
    const page = await content()
    expect(page.getByRole("status")).toHaveTextContent("Yükleniyor…")
    expect(page.getByText(/Bir görüşme seç/)).toBeInTheDocument()
  })

  it("boş: süzgeçsizken Playground'a yönlendirir", async () => {
    stubApi({ [LIST]: { items: [], total: 0, retention_days: 30 } })
    await renderRoute(PAGE, ADMIN)
    expect(await screen.findByText(/Bu dönemde sesli görüşme yok/)).toBeInTheDocument()
    expect((await content()).getByRole("link", { name: "Playground'a git" })).toBeInTheDocument()
  })

  it("boş: süzgeçliyken süzgeci değiştirmeyi önerir; süzgeç çip olarak görünür", async () => {
    stubApi({ [LIST]: { items: [], total: 0, retention_days: 30 } })
    await renderRoute(`${PAGE}?errors=true`, ADMIN)
    expect(await screen.findByText(/Bu süzgeçle görüşme yok/)).toBeInTheDocument()
    expect(screen.getByRole("heading", { level: 1, name: "Hatalı görüşmeler" })).toBeInTheDocument()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ [LIST]: apiError(403, "forbidden") })
    await renderRoute(PAGE, ADMIN)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("dolu: satır seçilebilir; seçilen görüşmenin ayrıntısı istenir", async () => {
    stubApi({ [LIST]: { items: [call], total: 1, retention_days: 30 }, [`${LIST}/${CALL_ID}`]: PENDING })
    await renderRoute(`${PAGE}?call=${CALL_ID}`, ADMIN)
    const list = await screen.findByRole("list", { name: "Görüşmeler" })
    const row = within(list).getByRole("button", { pressed: true })
    expect(row).toHaveTextContent("1 hata")
    expect(row).toHaveTextContent("4 soru-cevap")
    expect(screen.queryByText(/Bir görüşme seç/)).toBeNull()
  })
})
