import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { ChangeRequest } from "@/lib/change-request"
import { ApprovalsPanel } from "./approvals-panel"

const base = {
  kind: "assistant_publish",
  target: "a-1",
  summary: [{ field: "system_prompt", before: "Eski", after: "Yeni" }],
  note: null,
  requested_by: "u-2",
  requester_email: "ayse@kurum.test",
  status: "pending",
  decided_by: null,
  decision_note: null,
  created_at: "2026-11-20T10:00:00Z",
  decided_at: null,
  expires_at: "2026-11-27T10:00:00Z",
  action: null,
} as const
const OTHERS = { ...base, id: "cr-1", target_label: "İK asistanı", mine: false } as unknown as ChangeRequest
const MINE = {
  ...base,
  id: "cr-2",
  target_label: "Satış asistanı",
  mine: true,
  requester_email: "ben@kurum.test",
} as unknown as ChangeRequest

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
}

function stubApi(decide: (url: string, body: unknown) => Response = (url) => json(200, { ...OTHERS, url })) {
  const posts: { url: string; body: unknown }[] = []
  const fetch = vi.fn((url: string, init?: RequestInit) => {
    if (init?.method === "POST") {
      const body = init.body ? JSON.parse(String(init.body)) : undefined
      posts.push({ url, body })
      return Promise.resolve(decide(url, body))
    }
    if (url.includes("/change-requests?pending=true")) return Promise.resolve(json(200, [OTHERS, MINE]))
    if (url.includes("/change-requests?pending=false")) return Promise.resolve(json(200, []))
    return Promise.resolve(json(404, {}))
  })
  vi.stubGlobal("fetch", fetch)
  return posts
}

function renderPanel() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <ApprovalsPanel />
    </QueryClientProvider>
  )
}

const card = async (label: string) => (await screen.findByText(label)).closest("li") as HTMLElement

afterEach(() => vi.unstubAllGlobals())

describe("ApprovalsPanel › dört göz kararları", () => {
  it("başkasının isteği onaylanır: değişiklik tablosu görünür, onay ucu çağrılır", async () => {
    const posts = stubApi()
    renderPanel()
    const others = await card("İK asistanı")
    expect(within(others).getByRole("table", { name: "Değişiklikler" })).toHaveTextContent("system_prompt")
    await userEvent.click(within(others).getByRole("button", { name: "İK asistanı isteğini onayla" }))
    await vi.waitFor(() => expect(posts).toHaveLength(1))
    expect(posts[0].url).toMatch(/\/change-requests\/cr-1\/approve$/)
  })

  it("önceki denemesi cevapsız kalan işlem: bekleyen istekte uyarı var, Geçmiş'te yok (CY2)", async () => {
    const request = {
      ...OTHERS,
      kind: "agent_action",
      target_label: "Kayıt açma",
      expires_at: new Date(Date.now() + 3_600_000).toISOString(),
      action: {
        connection: "crm",
        connection_name: "CRM",
        tool: "crm_update",
        arguments: { ad: "Örnek" },
        outcome_unknown_before: true,
      },
    }
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) =>
        Promise.resolve(json(200, [url.includes("pending=true") ? request : { ...request, status: "approved" }]))
      )
    )
    renderPanel()
    const warning = "Bu işlem daha önce yapılmış olabilir."
    expect(within(await card("Kayıt açma")).getByText(warning)).toBeInTheDocument()
    await userEvent.click(screen.getByRole("tab", { name: "Geçmiş" }))
    expect(await screen.findByText("Onaylandı")).toBeInTheDocument()
    expect(screen.getByRole("group")).toHaveTextContent("CRM")
    expect(screen.queryByText(warning)).not.toBeInTheDocument()
  })

  it("kendi isteğini onaylayamaz, yalnızca geri çekebilir", async () => {
    const posts = stubApi()
    renderPanel()
    const mine = await card("Satış asistanı")
    expect(within(mine).getByText("Kendi isteğini onaylayamazsın; başka bir yönetici onaylamalı.")).toBeInTheDocument()
    expect(within(mine).queryByRole("button", { name: /onayla/i })).not.toBeInTheDocument()
    expect(within(mine).queryByRole("button", { name: "Reddet" })).not.toBeInTheDocument()
    await userEvent.click(within(mine).getByRole("button", { name: "Geri çek" }))
    await vi.waitFor(() => expect(posts).toHaveLength(1))
    expect(posts[0].url).toMatch(/\/change-requests\/cr-2\/withdraw$/)
  })

  it("ret gerekçe ister: gerekçe boşken reddedilemez, gerekçe gövdeyle gider", async () => {
    const posts = stubApi()
    renderPanel()
    const others = await card("İK asistanı")
    await userEvent.click(within(others).getByRole("button", { name: "Reddet" }))
    const confirm = within(others).getByRole("button", { name: "Reddet" })
    expect(confirm).toBeDisabled()
    await userEvent.type(within(others).getByLabelText("Ret gerekçesi"), "  Kaynak eksik  ")
    await userEvent.click(confirm)
    await vi.waitFor(() => expect(posts).toHaveLength(1))
    expect(posts[0]).toEqual({ url: expect.stringMatching(/\/cr-1\/reject$/), body: { note: "Kaynak eksik" } })
  })

  it("karar hatası kartta Türkçe gösterilir; ham ileti gösterilmez", async () => {
    stubApi(() => json(409, { error: { code: "change_request_stale", message: "target changed", request_id: "r-1" } }))
    renderPanel()
    const others = await card("İK asistanı")
    await userEvent.click(within(others).getByRole("button", { name: "İK asistanı isteğini onayla" }))
    expect(await within(others).findByRole("alert")).toHaveTextContent(
      "Hedef istekten sonra değişti; istek geçersiz oldu."
    )
    expect(screen.queryByText(/target changed/)).not.toBeInTheDocument()
  })

  it("liste yüklenemezse hata durumu ve tekrar dene", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.resolve(json(500, { error: { code: "internal_error", message: "x", request_id: "r" } })))
    )
    renderPanel()
    expect(await screen.findByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
    expect(screen.queryByText(/Bekleyen istek yok/)).not.toBeInTheDocument()
  })
})
