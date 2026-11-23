import { screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { health, healthRow, usage } from "@/test/fixtures/analytics"
import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const ADMIN = me(["analytics.view"])
const PAGE = "/analytics"

afterEach(() => vi.unstubAllGlobals())

describe("Analitik sayfası", () => {
  it("yükleniyor: başlık, görünüm seçici ve iskelet", async () => {
    stubApi({ "/usage": PENDING, "/usage/assistant-health": PENDING })
    await renderRoute(PAGE, ADMIN)
    expect(await screen.findByRole("heading", { level: 1, name: "Analitik" })).toBeInTheDocument()
    const page = await content()
    expect(page.getByLabelText("Görünüm")).toHaveValue("")
    expect(page.getByRole("status")).toHaveTextContent("Yükleniyor…")
  })

  it("boş: dönemde çağrı yoksa söylenir", async () => {
    stubApi({ "/usage": usage(), "/usage/assistant-health": health() })
    await renderRoute(PAGE, ADMIN)
    expect((await screen.findAllByText("Bu dönemde asistan çağrısı yok.")).length).toBeGreaterThan(0)
    expect(screen.queryByText(/tek başına/)).toBeNull()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ "/usage": apiError(403, "forbidden"), "/usage/assistant-health": health() })
    await renderRoute(PAGE, ADMIN)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("dolu: asistan kırılımı ve özet göstergeler", async () => {
    stubApi({
      "/usage": usage(),
      "/usage/assistant-health": health({
        assistants: [healthRow({ slug: "ik", name: "İK asistanı", runs: 10, answered: 9 })],
      }),
    })
    await renderRoute(PAGE, ADMIN)
    expect(await screen.findByRole("region", { name: "Özet göstergeler" })).toBeInTheDocument()
    expect(screen.getByText(/tek başına İK asistanı üzerinden/)).toBeInTheDocument()
  })

  it("yetkisiz: kimin göreceği söylenir", async () => {
    stubApi({})
    await renderRoute(PAGE, me([]))
    expect(await screen.findByText("Kullanım ve harcama bilgisini kurum yöneticileri görür.")).toBeInTheDocument()
  })
})
