import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { GeneralAssistantSettings } from "./general-assistant-settings"

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
}

afterEach(() => vi.unstubAllGlobals())

describe("Genel asistan ayarı", () => {
  it("kapatıp talimatla kaydeder", async () => {
    const saved = { enabled: true, instructions: "", changed_by: null, changed_at: null }
    const fetch = vi.fn((_url: string, init?: RequestInit) =>
      Promise.resolve(
        init?.method === "PUT"
          ? json(200, { ...JSON.parse(String(init.body)), changed_by: "a@b.test", changed_at: "2026-10-10T10:00:00Z" })
          : json(200, saved)
      )
    )
    vi.stubGlobal("fetch", fetch)
    const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <GeneralAssistantSettings />
      </QueryClientProvider>
    )
    await userEvent.type(await screen.findByLabelText("Genel asistana talimat (isteğe bağlı)"), "Resmi yaz.")
    await userEvent.click(screen.getByRole("switch", { name: "Genel asistan" }))
    expect(screen.getByLabelText("Genel asistana talimat (isteğe bağlı)")).toBeDisabled()
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    const put = fetch.mock.calls.find(([, init]) => init?.method === "PUT")!
    expect(put[0]).toContain("/tenants/me/general-assistant")
    expect(JSON.parse(String(put[1]!.body))).toEqual({ enabled: false, instructions: "Resmi yaz." })
    expect(await screen.findByText("Kapalı")).toBeInTheDocument()
  })
})
