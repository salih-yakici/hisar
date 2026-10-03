import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { SignupForm } from "./signup-form"

function renderForm() {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <SignupForm />
    </QueryClientProvider>
  )
}

function respond(status: number, body: unknown) {
  const fn = vi
    .fn()
    .mockResolvedValue(new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } }))
  vi.stubGlobal("fetch", fn)
  return fn
}

afterEach(() => vi.unstubAllGlobals())

describe("SignupForm", () => {
  it("kısa adı kurum adından önerir; elle değiştirilince öneri durur", async () => {
    const user = userEvent.setup()
    renderForm()
    await user.type(screen.getByLabelText("Kurum adı"), "Ünlü Ödeme")
    expect(screen.getByLabelText("Kısa ad")).toHaveValue("unlu-odeme")
    await user.clear(screen.getByLabelText("Kısa ad"))
    await user.type(screen.getByLabelText("Kısa ad"), "benim-adim")
    await user.type(screen.getByLabelText("Kurum adı"), " Hizmetleri")
    expect(screen.getByLabelText("Kısa ad")).toHaveValue("benim-adim")
  })

  it("boş gönderimde Türkçe hatalar, alanlar aria-invalid, istek gitmez", async () => {
    const fetch = respond(201, {})
    const user = userEvent.setup()
    renderForm()
    await user.click(screen.getByRole("button", { name: "Başvuruyu gönder" }))
    expect(await screen.findByText("En az 2 karakter.")).toBeInTheDocument()
    expect(screen.getByLabelText("Kurum adı")).toHaveAttribute("aria-invalid", "true")
    expect(screen.getByLabelText("Kurum adı")).toHaveFocus()
    expect(fetch).not.toHaveBeenCalled()
  })

  it("slug_taken kısa ad alanının altına düşer ve alana odaklanır", async () => {
    respond(409, { error: { code: "slug_taken", message: "x", request_id: "r" } })
    const user = userEvent.setup()
    renderForm()
    await user.type(screen.getByLabelText("Kurum adı"), "Admin Kurumu")
    await user.clear(screen.getByLabelText("Kısa ad"))
    await user.type(screen.getByLabelText("Kısa ad"), "admin")
    await user.click(screen.getByRole("button", { name: "Başvuruyu gönder" }))
    expect(await screen.findByText("Bu kısa ad kullanılamıyor. Başka bir kısa ad dene.")).toBeInTheDocument()
    expect(screen.getByLabelText("Kısa ad")).toHaveFocus()
  })

  it("başka hatalar formun altında, ham kod gösterilmez; CSRF başlığı gider", async () => {
    const fetch = respond(429, { error: { code: "rate_limited", message: "raw english", request_id: "r" } })
    const user = userEvent.setup()
    renderForm()
    await user.type(screen.getByLabelText("Kurum adı"), "Acme Kurum")
    await user.click(screen.getByRole("button", { name: "Başvuruyu gönder" }))
    expect(await screen.findByRole("alert")).toHaveTextContent("Çok fazla deneme yaptın.")
    expect(screen.queryByText(/rate_limited|raw english/)).not.toBeInTheDocument()
    expect(fetch.mock.calls[0][1].headers["X-Hisar-CSRF"]).toBe("1")
  })
})
