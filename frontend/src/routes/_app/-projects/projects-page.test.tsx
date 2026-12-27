/** Tüm projeler (KPA, PJY): kendi adresinde dört durum, sınır dolu, kapalı kurum ekranları. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { apiError, content, PENDING, renderRoute, stubApi } from "@/test/app-router"
import {
  asksProjects,
  card,
  generalOff,
  limits,
  MEMBER,
  ORG_CARD,
  page as list,
  PID,
  project,
  routes,
  sharedLists,
  TENANT,
} from "./projects.fixture"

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
    expect(card).toHaveTextContent("1 sohbetin")
    expect(card).toHaveTextContent("Yalnızca sen")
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

const SHARED = "/projects/shared"
const tab = (name: RegExp) => screen.findByRole("tab", { name })

describe.each([
  { search: "shared", empty: /Seninle paylaşılan proje yok/, go: "Kuruma açık projelere bak", to: { tab: "org" } },
  { search: "org", empty: /Kuruma açık proje yok/, go: "Projelerime dön", to: {} },
])("Tüm projeler › $search sekmesi, dört durum", ({ search, empty, go, to }) => {
  const url = `${PAGE}?tab=${search}`
  const only = (reply: unknown) =>
    search === "org" ? sharedLists(list(card()), reply) : sharedLists(reply, list(ORG_CARD))

  it("yükleniyor: iskelet", async () => {
    stubApi(routes({ [SHARED]: PENDING }))
    await renderRoute(url, MEMBER)
    expect(within(await screen.findByRole("tabpanel")).getByRole("status")).toHaveTextContent("Yükleniyor…")
  })

  it("hata: Türkçe mesaj, tekrar deneyince liste", async () => {
    let failed = false
    const reply = (u: URL) => {
      if (failed || u.searchParams.get("scope") !== search) return list(card())
      failed = true
      return apiError(500, "internal_error")
    }
    stubApi(routes({ [SHARED]: reply }))
    await renderRoute(url, MEMBER)
    await userEvent.click(within(await screen.findByRole("alert")).getByRole("button", { name: "Tekrar dene" }))
    expect(await screen.findByRole("button", { name: /Bayi görüşmeleri/ })).toBeInTheDocument()
  })

  it("boş: ne zaman dolacağını söyler, düğme öteki sekmeye", async () => {
    stubApi(routes({ [SHARED]: only(list()) }))
    const { router } = await renderRoute(url, MEMBER)
    expect(await screen.findByText(empty)).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: go }))
    await waitFor(() => expect(router.state.location.search).toEqual(to))
  })

  it("dolu: yetki rozeti ve sahibin adı; sohbet sayısı yok; karta basınca proje", async () => {
    stubApi(routes({ [SHARED]: only(list(card({ id: PID }))) }))
    const { router } = await renderRoute(url, MEMBER)
    const item = await screen.findByRole("button", { name: /Bayi görüşmeleri/ })
    expect(item).toHaveTextContent("Düzenleyebilir")
    expect(item).toHaveTextContent("Sahibi: can.yildiz")
    expect(item).not.toHaveTextContent(/sohbet/)
    await userEvent.click(item)
    await waitFor(() => expect(router.state.location.pathname).toBe(`/projects/${PID}`))
  })
})

describe("Tüm projeler › sekmeler", () => {
  it("sayılar sekmede; seçim adrese yazılır, ok tuşuyla da geçilir", async () => {
    stubApi(routes())
    const { router } = await renderRoute(PAGE, MEMBER)
    expect(await tab(/^Projelerim\s*2$/)).toHaveAttribute("aria-selected", "true")
    await userEvent.click(await tab(/^Benimle paylaşılanlar\s*1$/))
    await waitFor(() => expect(router.state.location.search).toEqual({ tab: "shared" }))
    expect(screen.queryByText("2 / 20 proje")).toBeNull()
    await userEvent.keyboard("{ArrowRight}")
    await waitFor(() => expect(router.state.location.search).toEqual({ tab: "org" }))
    expect(await tab(/^Kuruma açık/)).toHaveFocus()
  })

  it("bilinmeyen sekme adresi Projelerim'e düşer", async () => {
    stubApi(routes())
    await renderRoute(`${PAGE}?tab=yok`, MEMBER)
    expect(await tab(/^Projelerim/)).toHaveAttribute("aria-selected", "true")
  })

  it("kuruma açtığın proje iki yerde: kartında Kuruma açık, org sekmesinde Senin projen", async () => {
    const mine = project({ sharing: { users: 2, groups: 1, everyone: true } })
    stubApi(routes({ "/projects": [mine] }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("button", { name: /Çeyrek satış raporu/ })).toHaveTextContent("Kuruma açık")
    await userEvent.click(await tab(/^Kuruma açık\s*2$/))
    expect(await screen.findByRole("button", { name: /Çeyrek satış raporu/ })).toHaveTextContent("Senin projen")
  })

  it("kişi ve departmanla paylaşılan kartta sayılar", async () => {
    stubApi(routes({ "/projects": [project({ sharing: { users: 2, groups: 1, everyone: false } })] }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("button", { name: /Çeyrek satış raporu/ })).toHaveTextContent("2 kişi, 1 departman")
  })

  it("kesilen liste kaçının göründüğünü söyler", async () => {
    stubApi(routes({ [SHARED]: sharedLists({ items: [card()], truncated: true }, list()) }))
    await renderRoute(`${PAGE}?tab=shared`, MEMBER)
    expect(await screen.findByText(/En son güncellenen 1 proje görünüyor/)).toBeInTheDocument()
    expect(await tab(/1\+$/)).toBeInTheDocument()
  })

  it("kısıt 0: sekme yok, paylaşım listeleri istenmez; sekme adresinde nedeni", async () => {
    const fetch = stubApi(routes({ "/tenants/me": { ...TENANT, limits: limits({ project_shares_max: 0 }) } }))
    await renderRoute(`${PAGE}?tab=org`, MEMBER)
    expect(await screen.findByText(/Kurumunda proje paylaşımı kapalı/)).toBeInTheDocument()
    expect(await screen.findByRole("button", { name: /Çeyrek satış raporu/ })).toBeInTheDocument()
    expect(screen.queryByRole("tab")).toBeNull()
    expect(fetch.mock.calls.some(([url]) => url.includes("/projects/shared"))).toBe(false)
  })

  it("paylaşım kurumda kapalı (403): sekme yok, kendi projelerin durur; sekme adresinde nedeni", async () => {
    stubApi(routes({ [SHARED]: apiError(403, "project_sharing_disabled") }))
    await renderRoute(`${PAGE}?tab=shared`, MEMBER)
    expect(await screen.findByText(/Kurumunda proje paylaşımı kapalı/)).toBeInTheDocument()
    expect(screen.queryByRole("tab")).toBeNull()
    expect(screen.getByRole("button", { name: /Çeyrek satış raporu/ })).toBeInTheDocument()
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
