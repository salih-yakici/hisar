/** Sohbet ekranında proje sohbetleri (KPA, PJY): geçmişte yalnız sohbetler, proje sohbeti projesinde açılır, kapalı
 * kurumda eski proje sohbeti ve projelerin eski adresleri. Proje sayfaları: `routes/_app/-projects/`. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { renderRoute, stubApi } from "@/test/app-router"
import { asksProjects, CID, generalOff, limits, MEMBER, PID, routes, TENANT } from "../-projects/projects.fixture"

const PAGE = "/chat?assistant=general"
const PROJECT_CHAT = "Bölge bazında düşüşün nedenleri,Çeyrek satış raporu"

beforeEach(() => sessionStorage.clear())
afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Sohbet › kısıt 0", () => {
  it("kısıt 0: panelde Projeler yok, proje isteği atılmaz; proje sohbeti Sohbet ekranında açılır", async () => {
    const fetch = stubApi(routes({ "/tenants/me": { ...TENANT, limits: limits({ projects_per_user: 0 }) } }))
    const { router } = await renderRoute(PAGE, MEMBER)
    await userEvent.click(await screen.findByRole("button", { name: "Geçmiş" }))
    const panel = screen.getByRole("complementary", { name: "Sohbet geçmişi" })
    expect(within(panel).queryByRole("heading", { name: "Projeler" })).toBeNull()
    await userEvent.click(
      await within(panel).findByRole("button", { name: "Bölge bazında düşüşün nedenleri,Genel asistan" })
    )
    expect(await screen.findByText("İki bölgede satış geriledi.")).toBeInTheDocument()
    expect(router.state.location.pathname).toBe("/chat")
    expect(router.state.location.search).toEqual({ assistant: "general", conversation: CID })
    expect(asksProjects(fetch)).toBe(false)
  })

  it("kısıt 0: eski proje sohbeti talimatsız sürer, şerit söyler, geçmişte proje adı yok", async () => {
    stubApi(routes({ "/tenants/me": { ...TENANT, limits: limits({ projects_per_user: 0 }) } }))
    await renderRoute(`${PAGE}&conversation=${CID}`, MEMBER)
    expect(await screen.findByText(/kurumun projeleri kapattığı için proje talimatı/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Geçmiş" }))
    const panel = screen.getByRole("complementary", { name: "Sohbet geçmişi" })
    expect(
      await within(panel).findByRole("button", { name: "Bölge bazında düşüşün nedenleri,Genel asistan" })
    ).toBeInTheDocument()
  })
})

describe("Sohbet › kurumda genel sohbet kapalı", () => {
  it("eski proje sohbetinde 'kurum projeleri kapattı' şeridi yok", async () => {
    stubApi(generalOff())
    await renderRoute(`${PAGE}&conversation=${CID}`, MEMBER)
    await screen.findByRole("textbox", { name: "Mesajın" })
    expect(screen.queryByText(/kurumun projeleri kapattığı için/)).toBeNull()
  })
})

describe("Sohbet › geçmişte proje sohbeti", () => {
  /** Projeler bölümünün hiçbir öğesi yok: başlık, proje, "Tüm projeler", yeni proje */
  const expectNoProjects = (el: HTMLElement) => {
    expect(within(el).queryByRole("heading", { name: "Projeler" })).toBeNull()
    expect(within(el).queryByRole("button", { name: "Tedarikçi sözleşmeleri" })).toBeNull()
    expect(within(el).queryByRole("button", { name: /Tüm projeler|Yeni proje/ })).toBeNull()
  }

  it("panelde Projeler yok; proje sohbeti proje adıyla, basınca proje sayfasında açılır", async () => {
    stubApi(routes())
    const { router } = await renderRoute(PAGE, MEMBER)
    await userEvent.click(await screen.findByRole("button", { name: "Geçmiş" }))
    const panel = screen.getByRole("complementary", { name: "Sohbet geçmişi" })
    const chat = await within(panel).findByRole("button", { name: PROJECT_CHAT })
    expectNoProjects(panel)
    expect(within(panel).getByRole("button", { name: "Yeni sohbet" })).toBeInTheDocument()
    expect(within(panel).getByRole("searchbox", { name: "Sohbet geçmişinde ara" })).toBeInTheDocument()

    await userEvent.click(chat)
    expect(await screen.findByText("Çeyrek satış raporu projesinde · proje talimatıyla")).toBeInTheDocument()
    expect(router.state.location.pathname).toBe(`/projects/${PID}`)
    expect(router.state.location.search).toEqual({ conversation: CID })
    router.history.back()
    await waitFor(() => expect(router.state.location.pathname).toBe("/chat"))
  })

  it("dar ekran çekmecesinde de Projeler yok; proje sohbeti proje adıyla", async () => {
    stubApi(routes())
    await renderRoute(PAGE, MEMBER)
    await userEvent.click(await screen.findByRole("button", { name: "Geçmişi aç" }))
    const drawer = await screen.findByRole("dialog", { name: "Sohbetler" })
    expect(await within(drawer).findByRole("button", { name: PROJECT_CHAT })).toBeInTheDocument()
    expectNoProjects(drawer)
  })
})

describe("Sohbet › projelerin eski adresleri", () => {
  it.each([
    ["Tüm projeler", "view=projects", "/projects", {}],
    ["proje sayfası", `project=${PID}`, `/projects/${PID}`, {}],
    ["proje sohbeti", `project=${PID}&conversation=${CID}`, `/projects/${PID}`, { conversation: CID }],
  ])("%s yeni adresine yönlenir; geri tuşu eski adrese dönmez", async (_, search, pathname, expected) => {
    stubApi(routes())
    const { router } = await renderRoute("/settings", MEMBER)
    const entries = router.history.length
    router.history.push(`/chat?assistant=general&${search}`)
    await waitFor(() => expect(router.state.location.pathname).toBe(pathname))
    expect(router.state.location.search).toEqual(expected)
    expect(router.history.length).toBe(entries + 1)
    router.history.back()
    await waitFor(() => expect(router.state.location.pathname).toBe("/settings"))
  })

  it("asistansız eski adres (/chat?view=projects) doğrudan açılınca da yönlenir", async () => {
    stubApi(routes())
    const { router } = await renderRoute("/chat?view=projects", MEMBER)
    expect(await screen.findByRole("heading", { level: 1, name: "Projeler" })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe("/projects")
    expect(router.history.length).toBe(1)
  })

  it.each([
    ["/chat?assistant=general", { assistant: "general" }],
    [`/chat?assistant=general&conversation=${CID}`, { assistant: "general", conversation: CID }],
    ["/chat", {}],
  ])("%s yönlenmez", async (url, expected) => {
    stubApi(routes())
    const { router } = await renderRoute(url, MEMBER)
    await screen.findByRole("textbox", { name: "Mesajın" })
    expect(router.state.location.pathname).toBe("/chat")
    expect(router.state.location.search).toEqual(expected)
  })
})
