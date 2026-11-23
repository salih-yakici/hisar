import { useState } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { GuardrailSummary } from "./guardrail-summary"

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
}

const GUARD = {
  enabled: false,
  scan_output: false,
  scan_documents: true,
  entities: [],
  custom: [],
  pack: { slug: "kvkk", name: "KVKK paketi", description: "Kişisel veriler" },
  applied_at: null,
  max_rules: 20,
}

/** Sihirbazın yerine: dışarıda yazılmış bir alan + Koruma adımının özeti. */
function Wizard() {
  const [name, setName] = useState("")
  return (
    <>
      <label>
        Asistan adı
        <input value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <GuardrailSummary canManage />
    </>
  )
}

afterEach(() => vi.unstubAllGlobals())

describe("Sihirbazda koruma kuralları", () => {
  it("yan panelde düzenlenir; sayfadan çıkılmaz, yazılanlar kalır", async () => {
    // Önizleme isteği kendi biçimiyle döner; yoksa panel önizlemesi tanımsız alana düşer.
    const fetch = vi.fn((url: string, init?: RequestInit) =>
      Promise.resolve(
        url.endsWith("/guardrails/preview")
          ? json(200, { text: "", blocked_by: null, findings: [] })
          : init?.method === "PUT"
            ? json(200, {
                ...GUARD,
                enabled: JSON.parse(String(init.body)).enabled,
                applied_at: "2026-10-20T10:00:00Z",
              })
            : json(200, GUARD)
      )
    )
    vi.stubGlobal("fetch", fetch)
    const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <Wizard />
      </QueryClientProvider>
    )
    await userEvent.type(screen.getByLabelText("Asistan adı"), "İK asistanı")
    await userEvent.click(await screen.findByRole("button", { name: "Koruma kurallarını yönet" }))
    const panel = await screen.findByRole("dialog", { name: "Koruma kuralları" })
    await userEvent.click(await screen.findByRole("switch", { name: "Koruma kuralları" }))
    await userEvent.click(await screen.findByRole("button", { name: "Kaydet ve uygula" }))
    await waitFor(() => expect(panel).not.toBeInTheDocument())
    expect(fetch.mock.calls.some(([, init]) => init?.method === "PUT")).toBe(true)
    expect(screen.getByLabelText("Asistan adı")).toHaveValue("İK asistanı")
    expect(await screen.findByText("Kurumunun koruma kuralları bu asistanda da geçerli.")).toBeInTheDocument()
  })
})
