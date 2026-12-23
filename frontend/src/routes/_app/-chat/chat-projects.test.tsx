/** Sohbet ekranında kişisel projeler (KPA): geçmişte proje sohbeti, kapalı kurumda eski proje sohbeti. Proje sayfalarının
 * testleri `routes/_app/-projects/`'te. */
import { screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { renderRoute, stubApi } from "@/test/app-router"
import { CID, generalOff, limits, MEMBER, routes, TENANT } from "../-projects/projects.fixture"

const ALL = "/chat?assistant=general&view=projects"

beforeEach(() => sessionStorage.clear())
afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Sohbet › kısıt 0", () => {
  it("kısıt 0: panelde Projeler yok, adres 403 ekranı, proje isteği atılmaz", async () => {
    const fetch = stubApi(routes({ "/tenants/me": { ...TENANT, limits: limits({ projects_per_user: 0 }) } }))
    await renderRoute(ALL, MEMBER)
    expect(await screen.findByRole("heading", { name: "Projeler kurumunda kapalı" })).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Geçmiş" }))
    const panel = screen.getByRole("complementary", { name: "Sohbet geçmişi" })
    expect(within(panel).queryByRole("heading", { name: "Projeler" })).toBeNull()
    expect(fetch.mock.calls.some(([url]) => /\/projects(\/|$|\?)/.test(String(url)))).toBe(false)
  })

  it("kısıt 0: eski proje sohbeti talimatsız sürer, şerit söyler, geçmişte proje adı yok", async () => {
    stubApi(routes({ "/tenants/me": { ...TENANT, limits: limits({ projects_per_user: 0 }) } }))
    await renderRoute(`/chat?assistant=general&conversation=${CID}`, MEMBER)
    expect(await screen.findByText(/kurumun projeleri kapattığı için proje talimatı/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Geçmiş" }))
    const panel = screen.getByRole("complementary", { name: "Sohbet geçmişi" })
    expect(
      await within(panel).findByRole("button", { name: "Bölge bazında düşüşün nedenleri,Genel asistan" })
    ).toBeInTheDocument()
  })
})

describe("Proje › kurumda genel sohbet kapalı", () => {
  it("eski proje sohbetinde 'kurum projeleri kapattı' şeridi yok", async () => {
    stubApi(generalOff())
    await renderRoute(`/chat?assistant=general&conversation=${CID}`, MEMBER)
    await screen.findByRole("textbox", { name: "Mesajın" })
    expect(screen.queryByText(/kurumun projeleri kapattığı için/)).toBeNull()
  })
})

describe("Proje › panel", () => {
  it("geçmiş panelinde Projeler Sohbetler'in üstünde; proje sohbeti proje adıyla", async () => {
    stubApi(routes())
    await renderRoute("/chat?assistant=general", MEMBER)
    await userEvent.click(await screen.findByRole("button", { name: "Geçmiş" }))
    const panel = screen.getByRole("complementary", { name: "Sohbet geçmişi" })
    const projects = await within(panel).findByRole("button", { name: "Tedarikçi sözleşmeleri" })
    expect(within(panel).getByRole("button", { name: "Tüm projeler (2)" })).toBeInTheDocument()
    const chat = await within(panel).findByRole("button", {
      name: "Bölge bazında düşüşün nedenleri,Çeyrek satış raporu",
    })
    expect(projects.compareDocumentPosition(chat) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })
})
