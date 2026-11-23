import { screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { callStats } from "@/test/fixtures/analytics"
import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const ADMIN = me(["voice.calls.view"])
const PAGE = "/analytics/calls"
const SUMMARY = "/voice/calls/summary"

const busy = (p: Parameters<typeof callStats>[0] = {}) =>
  callStats({
    calls: 40,
    analyzed: 30,
    avg_quality: 0.8,
    daily: [
      { day: "2026-11-22", calls: 20, errored: 1, left: 2 },
      { day: "2026-11-23", calls: 20, errored: 1, left: 2 },
    ],
    funnel: { started: 40, user_spoke: 38, answered: 36, clean: 34, positive: 20 },
    checks: [
      { item: "Kimlik doğrulandı", met: 5, failed: 5, not_applicable: 0 },
      { item: "Selamlandı", met: 10, failed: 0, not_applicable: 0 },
    ],
    topics: [["Fatura", 12]],
    ...p,
  })

afterEach(() => vi.unstubAllGlobals())

describe("Sesli görüşmeler sayfası", () => {
  it("yükleniyor: başlık ve iskelet", async () => {
    stubApi({ [SUMMARY]: PENDING })
    await renderRoute(PAGE, ADMIN)
    expect(await screen.findByRole("heading", { level: 1, name: "Sesli görüşmeler" })).toBeInTheDocument()
    expect((await content()).getByRole("status")).toHaveTextContent("Yükleniyor…")
  })

  it("boş: görüşme yoksa Playground'a yönlendirir", async () => {
    stubApi({ [SUMMARY]: callStats() })
    await renderRoute(PAGE, ADMIN)
    expect(await screen.findByText(/Bu dönemde sesli görüşme yok/)).toBeInTheDocument()
    expect((await content()).getByRole("link", { name: "Playground'a git" })).toHaveAttribute("href", "/playground")
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ [SUMMARY]: apiError(403, "forbidden") })
    await renderRoute(PAGE, ADMIN)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("dolu, eşik üstü hata oranı: kötü tonlu “yüksek” rozeti ve hedef altı madde", async () => {
    stubApi({ [SUMMARY]: busy({ error_rate: 0.2 }) })
    await renderRoute(PAGE, ADMIN)
    const kpis = await screen.findByRole("region", { name: "Özet göstergeler" })
    expect(within(kpis).getByText("40")).toBeInTheDocument()
    const badge = within(kpis).getByText("yüksek")
    expect(badge).toHaveClass("text-destructive")
    expect(screen.getByText("1 madde hedefin (%90) altında.")).toBeInTheDocument()
    expect(screen.getByText("En sık konu: Fatura.")).toBeInTheDocument()
  })

  it("dolu, eşik altı hata oranı: nötr “normal” rozeti", async () => {
    stubApi({ [SUMMARY]: busy({ error_rate: 0.01 }) })
    await renderRoute(PAGE, ADMIN)
    const kpis = await screen.findByRole("region", { name: "Özet göstergeler" })
    const badge = within(kpis).getByText("normal")
    expect(badge).toHaveClass("text-muted-foreground")
    expect(badge).not.toHaveClass("text-destructive")
  })

  it("yetkisiz: veri istenmez, kimin göreceği söylenir", async () => {
    const fetch = stubApi({})
    await renderRoute(PAGE, me([]))
    expect(await screen.findByText("Sesli görüşmeleri kurum yöneticileri görür.")).toBeInTheDocument()
    expect(fetch.mock.calls.some(([url]) => String(url).includes(SUMMARY))).toBe(false)
  })
})
