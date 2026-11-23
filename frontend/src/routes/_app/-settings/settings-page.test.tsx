import { screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

/** Yalnızca "Belleğim" bölümünü gören üye: bölümün verisi `/memory` ve `/memory/settings`. */
const MEMBER = me(["harness.memory.personal"])
const PAGE = "/settings"

afterEach(() => vi.unstubAllGlobals())

describe("Ayarlar sayfası", () => {
  it("yükleniyor: arama, bölüm gezinmesi ve bölüm iskeleti", async () => {
    stubApi({ "/memory": PENDING, "/memory/settings": PENDING })
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { level: 1, name: "Ayarlar" })).toBeInTheDocument()
    const page = await content()
    expect(page.getByRole("searchbox", { name: "Ayarlarda ara" })).toHaveAttribute(
      "aria-keyshortcuts",
      "Control+K Meta+K"
    )
    expect(page.getByRole("navigation", { name: "Ayar bölümleri" })).toBeInTheDocument()
    expect(page.getByRole("status")).toHaveTextContent("Yükleniyor…")
  })

  it("boş: hiçbir bölüm görünmüyorsa söylenir", async () => {
    stubApi({})
    await renderRoute(PAGE, me([]))
    expect(await screen.findByText("Bu hesapla değiştirebileceğin bir ayar yok.")).toBeInTheDocument()
    expect(screen.queryByRole("navigation", { name: "Ayar bölümleri" })).toBeNull()
  })

  it("boş: aramada sonuç yoksa başka sözcük önerir", async () => {
    stubApi({})
    await renderRoute(`${PAGE}?q=zzzz`, MEMBER)
    expect(await screen.findByText(/“zzzz” için ayar bulunamadı/)).toBeInTheDocument()
  })

  it("hata: bölüm verisi okunamazsa Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ "/memory": apiError(403, "forbidden"), "/memory/settings": { off: false } })
    await renderRoute(PAGE, MEMBER)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("dolu: bölümün notları ve arama sonucu", async () => {
    stubApi({
      "/memory": [{ key: "dil", note: "Kısa cevap ister", updated_at: "2026-11-20T10:00:00Z" }],
      "/memory/settings": { off: false },
    })
    const view = await renderRoute(PAGE, MEMBER)
    expect(await screen.findByText("Kısa cevap ister")).toBeInTheDocument()
    expect(screen.getByRole("heading", { level: 2, name: "Belleğim" })).toBeInTheDocument()

    view.unmount()
    await renderRoute(`${PAGE}?q=bellek`, MEMBER)
    const results = await screen.findByRole("list", { name: "Arama sonuçları" })
    expect(within(results).getByRole("button", { name: /Belleğim/ })).toBeInTheDocument()
  })
})
