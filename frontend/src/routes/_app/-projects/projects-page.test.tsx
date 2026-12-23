/** Tüm projeler (KPA, PJY): kendi adresinde dört durum, sınır dolu, kapalı kurum ekranları. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { apiError, content, PENDING, renderRoute, stubApi } from "@/test/app-router"
import { asksProjects, generalOff, limits, MEMBER, PID, routes, TENANT } from "./projects.fixture"

const PAGE = "/projects"

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Tüm projeler › dört durum", () => {
  it("yükleniyor: iskelet", async () => {
    stubApi(routes({ "/projects": PENDING }))
    await renderRoute(PAGE, MEMBER)
    const page = await content()
    expect(await page.findByRole("heading", { name: "Projeler" })).toBeInTheDocument()
    expect(page.getByRole("status")).toHaveTextContent("Yükleniyor…")
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi(routes({ "/projects": apiError(500, "internal_error") }))
    await renderRoute(PAGE, MEMBER)
    const alert = await screen.findByRole("alert")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("boş: yönlendiren cümle ve ilk proje düğmesi", async () => {
    stubApi(routes({ "/projects": [] }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByText(/Henüz projen yok/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "İlk projeni aç" })).toBeEnabled()
  })

  it("dolu: kartlar talimatın ilk satırı ve sohbet sayısıyla; karta basınca proje sayfası", async () => {
    stubApi(routes())
    const { router } = await renderRoute(PAGE, MEMBER)
    const card = await screen.findByRole("button", { name: /Çeyrek satış raporu/ })
    expect(card).toHaveTextContent("Cevaplarını yönetim kurulu diliyle yaz.")
    expect(card).toHaveTextContent("1 sohbet")
    expect(screen.getByRole("button", { name: /Tedarikçi sözleşmeleri/ })).toHaveTextContent("Talimat yok")
    expect(screen.getByText("2 / 20 proje")).toBeInTheDocument()
    await userEvent.click(card)
    await waitFor(() => expect(router.state.location.pathname).toBe(`/projects/${PID}`))
  })

  it("sınır dolu: Yeni proje pasif, nedeni yazılı", async () => {
    stubApi(routes({ "/tenants/me": { ...TENANT, limits: limits({ projects_per_user: 2 }) } }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByText(/Proje sınırın doldu \(2 \/ 2\)/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Yeni proje" })).toBeDisabled()
  })
})

describe("Tüm projeler › sayfa", () => {
  it("tek h1 ve sekme başlığı Projeler; geri tuşu projeden listeye döner", async () => {
    stubApi(routes())
    const { router } = await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { level: 1, name: "Projeler" })).toBeInTheDocument()
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1)
    expect(document.title).toContain("Projeler")
    await userEvent.click(await screen.findByRole("button", { name: /Çeyrek satış raporu/ }))
    expect(await screen.findByRole("heading", { name: "Çeyrek satış raporu" })).toBeInTheDocument()
    router.history.back()
    expect(await screen.findByText("2 / 20 proje")).toBeInTheDocument()
  })
})

describe("Tüm projeler › kurumda kapalı", () => {
  it("kısıt 0: adres 403 ekranı, proje isteği atılmaz; düğme genel sohbete", async () => {
    const fetch = stubApi(routes({ "/tenants/me": { ...TENANT, limits: limits({ projects_per_user: 0 }) } }))
    const { router } = await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Projeler kurumunda kapalı" })).toBeInTheDocument()
    expect(asksProjects(fetch)).toBe(false)
    await userEvent.click(screen.getByRole("button", { name: "Genel sohbete dön" }))
    await waitFor(() => expect(router.state.location.pathname).toBe("/chat"))
    expect(router.state.location.search).toEqual({ assistant: "general" })
  })

  it("genel sohbet kapalı: nedeni o olan ekran, proje isteği yok", async () => {
    const fetch = stubApi(generalOff())
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Genel sohbet kurumunda kapalı" })).toBeInTheDocument()
    expect(asksProjects(fetch)).toBe(false)
  })

  it.each(["/tenants/me", "/assistants", "/tenants/me/general-assistant"])(
    "%s yüklenmeden kapalı ekranı çizilmez: iskelet",
    async (path) => {
      stubApi(routes({ [path]: PENDING }))
      await renderRoute(PAGE, MEMBER)
      const page = await content()
      expect(await page.findByRole("status")).toHaveTextContent("Yükleniyor…")
      expect(page.queryByText(/kurumunda kapalı/)).toBeNull()
    }
  )

  it("kurum okunamazsa hata ve tekrar dene; kapalı ekranı değil", async () => {
    stubApi(routes({ "/tenants/me": apiError(500, "internal_error") }))
    await renderRoute(PAGE, MEMBER)
    const alert = await screen.findByRole("alert")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
    expect(screen.queryByText(/kurumunda kapalı/)).toBeNull()
  })
})
