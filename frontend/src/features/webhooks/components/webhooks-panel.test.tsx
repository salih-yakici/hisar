import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { webhookInEventsValues } from "@/lib/api-types.gen"
import type { Webhook } from "../api"
import { WebhooksPanel } from "./webhooks-panel"

const HOOK = {
  id: "w-1",
  url: "https://app.kurum.test/hook",
  events: ["run.completed"],
  status: "active",
  failures: 0,
  last_status: null,
  last_error: null,
  last_at: null,
  created_at: "2026-11-20T10:00:00Z",
} as unknown as Webhook

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
}

function stubApi(list: Webhook[] = []) {
  const created: { url: string; events: string[] }[] = []
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      if (init?.method === "POST" && url.endsWith("/tenants/me/webhooks")) {
        const body = JSON.parse(String(init.body)) as { url: string; events: string[] }
        created.push(body)
        return Promise.resolve(json(201, { ...HOOK, ...body, id: "w-2", secret: "whsec_tek_sefer" }))
      }
      if (url.endsWith("/tenants/me/webhooks")) return Promise.resolve(json(200, list))
      return Promise.resolve(json(404, {}))
    })
  )
  return created
}

function renderPanel() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <WebhooksPanel />
    </QueryClientProvider>
  )
}

afterEach(() => vi.unstubAllGlobals())

describe("WebhooksPanel › olay seçimi", () => {
  it("bütün olaylar varsayılan seçili; seçimden çıkarılan olay gövdeye girmez; imza sırrı bir kez görünür", async () => {
    const created = stubApi()
    renderPanel()
    const events = await screen.findByRole("group", { name: "Olaylar" })
    const boxes = within(events).getAllByRole<HTMLInputElement>("checkbox")
    expect(new Set(boxes.map((b) => b.value))).toEqual(new Set(webhookInEventsValues))
    for (const box of boxes) expect(box).toBeChecked()
    await userEvent.type(screen.getByLabelText("Adres"), "https://app.kurum.test/yeni")
    await userEvent.click(screen.getByRole("checkbox", { name: "Tamamlandı" }))
    await userEvent.click(screen.getByRole("button", { name: "Webhook ekle" }))
    await vi.waitFor(() => expect(created).toHaveLength(1))
    expect(created[0]).toEqual({
      url: "https://app.kurum.test/yeni",
      events: webhookInEventsValues.filter((e) => e !== "run.completed"),
    })
    expect(await screen.findByText("whsec_tek_sefer")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Kaydettim" }))
    expect(screen.queryByText("whsec_tek_sefer")).not.toBeInTheDocument()
  })

  it("hiç olay seçili değilken ya da adres boşken eklenemez", async () => {
    const created = stubApi()
    renderPanel()
    const add = await screen.findByRole("button", { name: "Webhook ekle" })
    expect(add).toBeDisabled()
    await userEvent.type(screen.getByLabelText("Adres"), "https://app.kurum.test/yeni")
    expect(add).toBeEnabled()
    for (const box of within(screen.getByRole("group", { name: "Olaylar" })).getAllByRole("checkbox"))
      await userEvent.click(box)
    expect(add).toBeDisabled()
    expect(created).toHaveLength(0)
  })

  it("kayıtlı adresin olayları okunur adla listelenir", async () => {
    stubApi([HOOK])
    renderPanel()
    const list = await screen.findByRole("list", { name: "Webhook adresleri" })
    expect(list).toHaveTextContent("https://app.kurum.test/hook")
    expect(list).toHaveTextContent("Tamamlandı")
    expect(list).not.toHaveTextContent("run.completed")
  })
})

describe("WebhooksPanel › form doğrulaması", () => {
  it("adres sınırı aşılınca eklenemez", async () => {
    const created = stubApi()
    renderPanel()
    const add = await screen.findByRole("button", { name: "Webhook ekle" })
    fireEvent.change(screen.getByLabelText("Adres"), { target: { value: `https://a.test/${"x".repeat(500)}` } })
    expect(add).toBeDisabled()
    expect(created).toHaveLength(0)
  })

  it("adres genel değilse sunucu hatası adres alanının altında", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init?: RequestInit) =>
        Promise.resolve(
          init?.method === "POST"
            ? json(422, { error: { code: "url_not_public", message: "raw english", request_id: "r-1" } })
            : url.endsWith("/tenants/me/webhooks")
              ? json(200, [])
              : json(404, {})
        )
      )
    )
    renderPanel()
    await userEvent.type(await screen.findByLabelText("Adres"), "https://10.0.0.1/hook")
    await userEvent.click(screen.getByRole("button", { name: "Webhook ekle" }))
    expect(await screen.findByText(/Adres genel internetten erişilebilir bir https adresi olmalı/)).toBeInTheDocument()
    expect(screen.getByLabelText("Adres")).toHaveAttribute("aria-invalid", "true")
  })
})
