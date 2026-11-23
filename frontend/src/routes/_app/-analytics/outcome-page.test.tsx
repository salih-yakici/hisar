import { screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { health, healthRow, patterns } from "@/test/fixtures/analytics"
import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const ADMIN = me(["analytics.view"])
const PAGE = "/analytics/outcome/not_found"
const HEALTH = "/usage/assistant-health"
const PATTERNS = "/usage/patterns"

afterEach(() => vi.unstubAllGlobals())

describe("Soru sonucu sayfası", () => {
  it("yükleniyor: iskelet", async () => {
    stubApi({ [HEALTH]: PENDING, [PATTERNS]: PENDING })
    await renderRoute(PAGE, ADMIN)
    expect((await content()).getByRole("status")).toHaveTextContent("Yükleniyor…")
    expect(screen.queryByRole("heading", { level: 1 })).toBeNull()
  })

  it("boş: çağrı ve konu yoksa ne olacağını söyler", async () => {
    stubApi({ [HEALTH]: health(), [PATTERNS]: patterns() })
    await renderRoute(PAGE, ADMIN)
    expect(await screen.findByRole("heading", { level: 1, name: "0 soru kaynak bulamadı" })).toBeInTheDocument()
    expect(screen.getByText("Bu dönemde asistan çağrısı yok.")).toBeInTheDocument()
    expect(screen.getByText(/Konular henüz hesaplanmadı/)).toBeInTheDocument()
    expect(screen.queryByRole("table")).toBeNull()
  })

  it("boş: konu kırılımı kapalıysa nereden açılacağını söyler", async () => {
    stubApi({ [HEALTH]: health(), [PATTERNS]: patterns({ topics_enabled: false }) })
    await renderRoute(PAGE, ADMIN)
    expect(await screen.findByText(/Soru konuları kapalı/)).toBeInTheDocument()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ [HEALTH]: apiError(403, "forbidden"), [PATTERNS]: PENDING })
    await renderRoute(PAGE, ADMIN)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("dolu: sayı başlıkta, temsilci sorular tabloda, koleksiyona yönlendirir", async () => {
    stubApi({
      [HEALTH]: health({
        assistants: [healthRow({ slug: "ik", name: "İK asistanı", runs: 10, not_found: 3 })],
        daily: [{ day: "2026-11-22", slug: "ik", runs: 10, errors: 0, not_found: 3, p95_ms: 900 }],
      }),
      [PATTERNS]: patterns({
        topics: [
          {
            assistant_slug: "ik",
            assistant_name: "İK asistanı",
            label: "Yıllık izin",
            questions: 5,
            not_found: 3,
            people: 4,
          },
        ],
      }),
    })
    await renderRoute(PAGE, ADMIN)
    expect(await screen.findByRole("heading", { level: 1, name: "3 soru kaynak bulamadı" })).toBeInTheDocument()
    const table = await screen.findByRole("table")
    expect(within(table).getByRole("cell", { name: "Yıllık izin" })).toBeInTheDocument()
    expect((await content()).getByRole("link", { name: "Koleksiyona belge ekle" })).toHaveAttribute(
      "href",
      "/collections"
    )
  })
})
