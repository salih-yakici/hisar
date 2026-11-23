import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { OpsLimit } from "../types"
import { LimitDialog } from "./limit-dialog"

const ROW = { key: "deneme_sayisi", effective: 10, default: 5, max_allowed: 20 } as unknown as OpsLimit

function json(status: number, body: unknown) {
  return new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  })
}

function stubApi(write: () => Response) {
  const bodies: unknown[] = []
  vi.stubGlobal(
    "fetch",
    vi.fn((_url: string, init?: RequestInit) => {
      if (init?.method && init.method !== "GET") bodies.push(JSON.parse(String(init.body)))
      return Promise.resolve(init?.method && init.method !== "GET" ? write() : json(200, []))
    })
  )
  return bodies
}

function renderDialog(onClose = vi.fn()) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <LimitDialog slug="kurum" row={ROW} onClose={onClose} />
    </QueryClientProvider>
  )
  return onClose
}

afterEach(() => vi.unstubAllGlobals())

describe("LimitDialog › form doğrulaması", () => {
  it("üst sınırı aşan değer yazarken uyarılır; gerekçe en az üç karakter", async () => {
    const bodies = stubApi(() => json(204, null))
    renderDialog()
    const value = screen.getByLabelText("Yeni değer")
    const save = screen.getByRole("button", { name: "Kaydet" })
    await userEvent.type(screen.getByLabelText("Gerekçe"), "ab")
    expect(save).toBeDisabled()
    await userEvent.type(screen.getByLabelText("Gerekçe"), "c")
    expect(save).toBeEnabled()
    await userEvent.clear(value)
    await userEvent.type(value, "2a5")
    expect(value).toHaveValue("25")
    expect(screen.getByText("0 ile 20 arasında tam sayı gir.")).toBeInTheDocument()
    expect(value).toHaveAttribute("aria-invalid", "true")
    expect(save).toBeDisabled()
    expect(bodies).toHaveLength(0)
  })

  it("sunucunun değer hatası değer alanının altında; gövde formdan", async () => {
    const bodies = stubApi(() =>
      json(422, { error: { code: "limit_above_model_context", message: "raw english", request_id: "r-1" } })
    )
    const onClose = renderDialog()
    await userEvent.clear(screen.getByLabelText("Yeni değer"))
    await userEvent.type(screen.getByLabelText("Yeni değer"), "15")
    await userEvent.type(screen.getByLabelText("Gerekçe"), "uzun sözleşmeler")
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByText(/Değer modelin bağlam sınırından büyük olamaz/)).toBeInTheDocument()
    expect(screen.getByLabelText("Yeni değer")).toHaveAttribute("aria-invalid", "true")
    expect(bodies[0]).toEqual({ value: 15, reason: "uzun sözleşmeler" })
    expect(onClose).not.toHaveBeenCalled()
  })
})
