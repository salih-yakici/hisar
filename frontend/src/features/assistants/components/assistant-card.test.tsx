/** Sade asistan kartı (SAS): en çok iki rozet (kalite + tek durum), görünür metinli kalite rozeti, bilgi satırı,
 * yalnızca gerekirse uyarı satırı. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { formatDate } from "@/lib/format"
import type { Assistant } from "../types"
import { AssistantCard, assistantStatus } from "./assistant-card"

vi.mock("@tanstack/react-router", () => ({
  Link: ({ children, className }: { children: React.ReactNode; className?: string }) => (
    <a href="/" className={className}>
      {children}
    </a>
  ),
}))

const asst = (over: Partial<Assistant> = {}) =>
  ({
    id: "a1",
    slug: "dokuman",
    name: "Doküman asistanı",
    description: "Politikalardaki soruları kaynak göstererek cevaplar.",
    template_name: "İK politikaları",
    verified: true,
    access: "edit",
    avatar: null,
    archived_at: null,
    published_version: 3,
    has_unpublished_changes: false,
    template_update: null,
    allowed_groups: [],
    updated_at: "2026-12-05T10:00:00Z",
    definition: { model: "strong", system_prompt: "x", tools: [], voice: null },
    ...over,
  }) as unknown as Assistant

function renderCard(a: Assistant, opts: { warnings?: number; canManage?: boolean } = {}) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => new Promise(() => {}))
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <AssistantCard
        assistant={a}
        collectionCount={2}
        warnings={opts.warnings ?? 0}
        canManage={opts.canManage ?? true}
      />
    </QueryClientProvider>
  )
  const card = screen.getByRole("article")
  const badges = within(card).getByText(a.verified ? "Doğrulanmış şablon" : "Özel asistan").parentElement
  return { card, badges }
}

afterEach(() => vi.unstubAllGlobals())

describe("asistan kartı › durum önceliği (SAS)", () => {
  it("arşivde → yayınlanmadı → değişiklik var → sürüm", () => {
    const base = { archived_at: null, published_version: 3, has_unpublished_changes: false }
    expect(assistantStatus({ ...base, archived_at: "2026-11-01T00:00:00Z", published_version: null }).label).toBe(
      "Arşivde"
    )
    expect(assistantStatus({ ...base, published_version: null, has_unpublished_changes: true }).label).toBe(
      "Yayınlanmadı"
    )
    expect(assistantStatus({ ...base, has_unpublished_changes: true })).toMatchObject({ tone: "warning", version: 3 })
    expect(assistantStatus(base)).toMatchObject({ label: "v{{version}}", tone: "neutral", version: 3 })
  })

  it.each([
    [{ archived_at: "2026-11-01T00:00:00Z" }, "Arşivde"],
    [{ published_version: null }, "Yayınlanmadı"],
    [{ has_unpublished_changes: true }, "v3 · değişiklik var"],
    [{}, "v3"],
  ])("tek durum rozeti, kalite rozetiyle en çok iki rozet (%o)", (over, label) => {
    const { badges } = renderCard(asst(over as Partial<Assistant>))
    expect(badges?.children).toHaveLength(2)
    expect(badges).toHaveTextContent(label)
  })
})

describe("asistan kartı › içerik (SAS)", () => {
  it("kalite rozeti görünür metinle: doğrulanmış şablon / özel asistan", () => {
    renderCard(asst({ verified: true }))
    expect(screen.getByText("Doğrulanmış şablon")).toBeVisible()
    vi.unstubAllGlobals()
    document.body.innerHTML = ""
    renderCard(asst({ verified: false }))
    expect(screen.getByText("Özel asistan")).toBeVisible()
  })

  it("bağlantı adı asistanın adı; bilgi satırında şablon, koleksiyon sayısı ve grup kısıtı", () => {
    const { card } = renderCard(asst({ allowed_groups: ["finans"] }))
    expect(within(card).getByRole("link", { name: "Doküman asistanı" })).toBeInTheDocument()
    expect(within(card).getByRole("heading", { name: "Doküman asistanı" })).toBeInTheDocument()
    expect(card).toHaveTextContent("İK politikaları")
    expect(card).toHaveTextContent("2 koleksiyon")
    expect(card).toHaveTextContent("finans grubuna açık")
  })

  it("uyarı satırı yalnızca uyarı ya da şablon güncellemesi varsa", () => {
    const { card } = renderCard(asst())
    expect(card).not.toHaveTextContent(/uyarı|Şablonda v/)
    vi.unstubAllGlobals()
    document.body.innerHTML = ""
    const second = renderCard(asst({ template_update: 4 }), { warnings: 2 })
    expect(second.card).toHaveTextContent("2 uyarı")
    expect(second.card).toHaveTextContent("Şablonda v4 var")
  })

  it("yönetici İstatistik görür; üye tarih ve kademe görür, şablon güncellemesini görmez", () => {
    const { card } = renderCard(asst(), { canManage: true })
    expect(within(card).getByRole("link", { name: /İstatistik/ })).toBeInTheDocument()
    vi.unstubAllGlobals()
    document.body.innerHTML = ""
    const member = renderCard(asst({ template_update: 4, access: "view" }), { canManage: false })
    expect(within(member.card).queryByRole("link", { name: /İstatistik/ })).toBeNull()
    expect(member.card).toHaveTextContent(formatDate("2026-12-05T10:00:00Z"))
    expect(member.card).toHaveTextContent("Görür")
    expect(member.card).not.toHaveTextContent("Şablonda v4 var")
  })

  it("sesli asistanda “Sesli” (ekran okuyucu metni)", () => {
    const { card } = renderCard(asst({ definition: { voice: { voice: "ebru" } } } as unknown as Partial<Assistant>))
    expect(within(card).getByText("Sesli")).toHaveClass("sr-only")
  })
})

describe("AssistantCard › Koruma kapalı rozeti (KYR)", () => {
  it("guard_enabled: false ise rozet görünür; açık ya da yazılmamışsa görünmez", () => {
    const off = asst({ definition: { guard_enabled: false } } as unknown as Partial<Assistant>)
    const { badges } = renderCard(off)
    expect(within(badges as HTMLElement).getByText("Koruma kapalı")).toBeInTheDocument()
  })

  it("koruma açıkken rozet yok", () => {
    renderCard(asst({ definition: { guard_enabled: true } } as unknown as Partial<Assistant>))
    expect(screen.queryByText("Koruma kapalı")).toBeNull()
  })
})
