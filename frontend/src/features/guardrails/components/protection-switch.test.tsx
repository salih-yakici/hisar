/** Kurum anahtarı "Korumayı tamamen kapat" ve uyarılar (KYR): izinli / izinsiz, onay diyaloğu, uyarı şeridi, Etkinlik
 * ve Dene notları. Gerçek rota ağacıyla (Koruma sayfası). */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute } from "@/test/app-router"
import { floor, profile, status } from "../test-fixtures"

const VIEW = "platform.guardrails.view"
const MANAGE = "platform.guardrails.manage"
const OWNER = me([VIEW, MANAGE, "platform.guardrails.floor"])
const ADMIN = me([VIEW, MANAGE])
const PAGE = "/guardrails"
const STRIP = "Koruma kurum genelinde kapalı. Hiçbir kural uygulanmıyor."

/** Sahte sunucu: PUT anahtarı yazar, durum ucu okur (tazeleme sonrası şerit); listelenmeyen uç hiç dönmez. */
function stubProtection(initial: boolean) {
  const state = { off: initial }
  const routes: Record<string, () => unknown> = {
    "/guardrails/profiles": () => [profile()],
    "/guardrails/floor": () => floor(),
    "/guardrails/status": () => ({ ...status(), protection_off: state.off }),
    "/guardrails/activity": () => ({ days: 7, rows: [] }),
    "/guardrails/protection": () => state,
  }
  const puts: { off: boolean }[] = []
  const fetch = vi.fn((input: string, init?: RequestInit) => {
    const path = new URL(input, "http://localhost").pathname.replace(/^\/api/, "")
    if (path === "/guardrails/protection" && init?.method === "PUT") {
      const body = JSON.parse(String(init.body)) as { off: boolean }
      puts.push(body)
      state.off = body.off
    }
    const route = routes[path]
    if (!route) return new Promise<Response>(() => {})
    return Promise.resolve(
      new Response(JSON.stringify(route()), { status: 200, headers: { "content-type": "application/json" } })
    )
  })
  vi.stubGlobal("fetch", fetch)
  return { puts: () => [...puts] }
}

afterEach(() => vi.unstubAllGlobals())

describe("Koruma › Korumayı tamamen kapat (KYR)", () => {
  it("kurum sahibi: anahtar tabanda; kapatmak onay ister, onayla PUT off: true, sonra şerit", async () => {
    const { puts } = stubProtection(false)
    await renderRoute(`${PAGE}?tab=floor`, OWNER)
    const user = userEvent.setup()
    const toggle = await screen.findByRole("switch", { name: /Korumayı tamamen kapat/ })
    expect(toggle).not.toBeChecked()
    expect(screen.queryByText(STRIP)).toBeNull()
    await user.click(toggle)
    const dialog = await screen.findByRole("alertdialog")
    expect(within(dialog).getByText("Koruma tamamen kapatılsın mı?")).toBeInTheDocument()
    expect(
      within(dialog).getByText(
        "Kurumundaki bütün model çağrıları korumasız geçer. Bunu yalnızca sorun giderme gibi geçici durumlarda yap."
      )
    ).toBeInTheDocument()
    expect(puts()).toEqual([])
    await user.click(within(dialog).getByRole("button", { name: "Korumayı kapat" }))
    await waitFor(() => expect(puts()).toEqual([{ off: true }]))
    expect(await screen.findByText(STRIP)).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole("switch", { name: /Korumayı tamamen kapat/ })).toBeChecked())
  })

  it("vazgeçince istek gitmez, anahtar açık kalır", async () => {
    const { puts } = stubProtection(false)
    await renderRoute(`${PAGE}?tab=floor`, OWNER)
    const user = userEvent.setup()
    await user.click(await screen.findByRole("switch", { name: /Korumayı tamamen kapat/ }))
    await user.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Vazgeç" }))
    expect(puts()).toEqual([])
    expect(screen.getByRole("switch", { name: /Korumayı tamamen kapat/ })).not.toBeChecked()
  })

  it("kapalıyken şerit herkese; kurum sahibi şeritten onaysız açar", async () => {
    const { puts } = stubProtection(true)
    await renderRoute(PAGE, OWNER)
    const user = userEvent.setup()
    expect(await screen.findByText(STRIP)).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Korumayı aç" }))
    await waitFor(() => expect(puts()).toEqual([{ off: false }]))
    await waitFor(() => expect(screen.queryByText(STRIP)).toBeNull())
  })

  it("izinsiz: anahtar ve Korumayı aç yok, şerit görünür", async () => {
    stubProtection(true)
    await renderRoute(`${PAGE}?tab=floor`, ADMIN)
    expect(await screen.findByText(STRIP)).toBeInTheDocument()
    expect(await screen.findByText("Tabanı kurum sahibi değiştirir; burada salt okunur.")).toBeInTheDocument()
    expect(screen.queryByRole("switch", { name: /Korumayı tamamen kapat/ })).toBeNull()
    expect(screen.queryByRole("button", { name: "Korumayı aç" })).toBeNull()
  })

  it("Etkinlik ve Dene kapalıyken notunu gösterir; açıkken göstermez", async () => {
    stubProtection(true)
    const view = await renderRoute(`${PAGE}?tab=activity`, OWNER)
    expect(await screen.findByText("Koruma kapalıyken sayım yapılmaz.")).toBeInTheDocument()
    view.unmount()
    vi.unstubAllGlobals()
    stubProtection(true)
    const tryView = await renderRoute(`${PAGE}?tab=try`, OWNER)
    expect(
      await screen.findByText(
        "Koruma kurum genelinde kapalı. Dene sonucu, koruma açılınca uygulanacak kuralları gösterir."
      )
    ).toBeInTheDocument()
    tryView.unmount()
    vi.unstubAllGlobals()
    stubProtection(false)
    await renderRoute(`${PAGE}?tab=try`, OWNER)
    await screen.findByRole("button", { name: "Denetle" })
    expect(screen.queryByText(/Koruma kurum genelinde kapalı/)).toBeNull()
  })
})
