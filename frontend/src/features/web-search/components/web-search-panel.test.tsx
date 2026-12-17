/** Koruma › İnternette arama (WA): dört durum; düzenleyebilen onayla açar, onaysız kapatır; düzenleyemeyen salt okunur;
 * yurt dışı aktarım notu ve aylık sınır her zaman görünür. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { WebSearchSettings } from "@/lib/web-search/api"
import { WebSearchPanel } from "./web-search-panel"

const SETTINGS: WebSearchSettings = { allowed: false, editable: true, set_by: null, monthly_limit: 300 }
const SWITCH = { name: "Asistanlar internette arayabilir" }
const TRANSFER = /yurt dışındaki arama hizmetine \(Brave Search, ABD\)/

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })

/** `reply`: GET yanıtı (`null` = hiç dönmez); PUT gövdeyi yazar ve aynı ayarı yeni değerle döner. */
function stub(reply: { status: number; body: unknown } | null) {
  const writes: unknown[] = []
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      if (!url.endsWith("/tenants/me/web-search")) return new Promise<Response>(() => {})
      if (init?.method === "PUT") {
        const body = JSON.parse(String(init.body)) as { allowed: boolean }
        writes.push(body)
        return Promise.resolve(json(200, { ...SETTINGS, allowed: body.allowed, set_by: "tenant" }))
      }
      return reply ? Promise.resolve(json(reply.status, reply.body)) : new Promise<Response>(() => {})
    })
  )
  return writes
}

function renderPanel({ canEdit = true, installed = true } = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <WebSearchPanel canEdit={canEdit} installed={installed} />
    </QueryClientProvider>
  )
  return userEvent.setup()
}

afterEach(() => vi.unstubAllGlobals())

describe("WebSearchPanel (WA)", () => {
  it("yükleniyor: başlık ve iskelet", () => {
    stub(null)
    renderPanel()
    expect(screen.getByRole("heading", { name: "İnternette arama" })).toBeInTheDocument()
    expect(screen.getAllByRole("status").length).toBeGreaterThan(0)
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stub({ status: 403, body: { error: { code: "forbidden", message: "x", request_id: "r" } } })
    renderPanel()
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("kapalı (varsayılan): ne yapacağını söyler; aktarım notu ve aylık sınır görünür", async () => {
    stub({ status: 200, body: SETTINGS })
    renderPanel()
    const toggle = await screen.findByRole("switch", SWITCH)
    expect(toggle).not.toBeChecked()
    expect(toggle).toHaveAccessibleDescription("Kapalı. Açmadıkça hiçbir asistan internette aramaz.")
    expect(screen.getByText(TRANSFER)).toBeInTheDocument()
    expect(screen.getByText("300")).toBeInTheDocument()
  })

  it("açmak onay ister; onayla PUT allowed=true, sonra açık görünür", async () => {
    const writes = stub({ status: 200, body: SETTINGS })
    const user = renderPanel()
    await user.click(await screen.findByRole("switch", SWITCH))
    const dialog = await screen.findByRole("alertdialog")
    expect(within(dialog).getByText(TRANSFER)).toBeInTheDocument()
    expect(writes).toEqual([])
    await user.click(within(dialog).getByRole("button", { name: "İnternette aramayı aç" }))
    expect(await screen.findByRole("switch", { ...SWITCH, checked: true })).toBeInTheDocument()
    expect(writes).toEqual([{ allowed: true }])
  })

  it("kapatmak onaysız: PUT allowed=false", async () => {
    const writes = stub({ status: 200, body: { ...SETTINGS, allowed: true, set_by: "tenant" } })
    const user = renderPanel()
    await user.click(await screen.findByRole("switch", { ...SWITCH, checked: true }))
    expect(await screen.findByRole("switch", { ...SWITCH, checked: false })).toBeInTheDocument()
    expect(screen.queryByRole("alertdialog")).toBeNull()
    expect(writes).toEqual([{ allowed: false }])
  })

  it("salt okunur: sunucu editable=false ya da izin yoksa anahtar kapalı ve kimin değiştirdiği yazılır", async () => {
    stub({ status: 200, body: { ...SETTINGS, editable: false } })
    renderPanel()
    expect(await screen.findByRole("switch", SWITCH)).toBeDisabled()
    expect(screen.getByText(/kurum sahibi ya da görev ayarlarını değiştirme izni/)).toBeInTheDocument()
  })

  it("izin yoksa (sunucu editable dese de) anahtar kapalı; aylık sınır 0 sınırsız", async () => {
    stub({ status: 200, body: { ...SETTINGS, monthly_limit: 0 } })
    renderPanel({ canEdit: false })
    expect(await screen.findByRole("switch", SWITCH)).toBeDisabled()
    expect(screen.getByText("sınırsız")).toBeInTheDocument()
  })

  it("kurulumda kapalı: ayarın saklandığı söylenir", async () => {
    stub({ status: 200, body: SETTINGS })
    renderPanel({ installed: false })
    expect(await screen.findByText(/İnternette arama bu kurulumda henüz kapalı/)).toBeInTheDocument()
  })
})
