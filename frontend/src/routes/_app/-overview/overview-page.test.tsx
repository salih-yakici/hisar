import { screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { health, healthRow, usage } from "@/test/fixtures/analytics"
import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const ADMIN = me(["analytics.view"])
const HEALTH = "/usage/assistant-health"

/** Yeni kurum: liste uçları boş döner. */
const EMPTY_LISTS = { "/api-keys": [], "/collections": [], "/assistants": [] }

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe("Panel (genel bakış) sayfası", () => {
  it("yükleniyor: özet iskeleti, sayı yok; ilerleme kartı liste gelmeden çizilmez", async () => {
    stubApi({ "/usage": PENDING, [HEALTH]: PENDING })
    await renderRoute("/", ADMIN)
    const summary = await screen.findByRole("complementary", { name: "Özet" })
    expect(within(summary).queryByText("Bu ay harcama")).toBeNull()
    expect(screen.queryByText("Başlarken")).toBeNull()
  })

  it("boş: yeni kurumda başlangıç kılavuzu ilk adıma yönlendirir", async () => {
    stubApi({ ...EMPTY_LISTS, "/usage": usage(), [HEALTH]: health() })
    await renderRoute("/", ADMIN)
    expect(await screen.findByText(/0\/3 tamamlandı/)).toBeInTheDocument()
    expect((await content()).getByRole("link", { name: "Anahtar oluştur" })).toHaveAttribute(
      "href",
      "/api-keys?create=true"
    )
    expect(screen.getByText("Eşik aşan yok").previousElementSibling).toHaveClass("text-success")
  })

  it("hata: okunamayan sorgu boş görünmez, Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ ...EMPTY_LISTS, "/api-keys": apiError(403, "forbidden"), "/usage": usage(), [HEALTH]: health() })
    await renderRoute("/", ADMIN)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
    expect(screen.queryByText(/tamamlandı/)).toBeNull()
  })

  it("dolu: eşik aşan asistan uyarı tonuyla, memnuniyet oranı", async () => {
    stubApi({
      ...EMPTY_LISTS,
      "/usage": usage(),
      [HEALTH]: health({
        assistants: [healthRow({ slug: "ik", name: "İK asistanı", runs: 20, errors: 10, liked: 3, disliked: 1 })],
      }),
    })
    await renderRoute("/", ADMIN)
    const summary = await screen.findByRole("complementary", { name: "Özet" })
    expect(await within(summary).findByText("Hata ya da bulamadım eşiği aşıldı")).toBeInTheDocument()
    const flagged = within(summary).getByText("Dikkat isteyen asistan").nextElementSibling
    expect(flagged).toHaveTextContent("1")
    expect(flagged).toHaveClass("text-warning")
    expect(within(summary).getByText("%75")).toBeInTheDocument()
  })
})
