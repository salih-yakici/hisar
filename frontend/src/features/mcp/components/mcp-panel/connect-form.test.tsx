import type { ReactNode } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { Dialog, DialogContent } from "@/components/ui/dialog"
import type { McpConnection } from "../../types"
import { ConnectForm } from "./connect-form"
import { CredentialsForm } from "./credentials-form"

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
}
const fail = (status: number, code: string, details: { field: string; issue: string }[] = []) =>
  json(status, { error: { code, message: "raw english", request_id: "r-1", details } })

/** GET'ler boş liste; yazma isteği verilen yanıtla döner (gövde ve Idempotency-Key kaydedilir). */
function stubApi(write: () => Response, keys: (string | null)[] = []) {
  const bodies: unknown[] = []
  vi.stubGlobal(
    "fetch",
    vi.fn((_url: string, init?: RequestInit) => {
      if (init?.method && init.method !== "GET") {
        bodies.push(JSON.parse(String(init.body)))
        keys.push(new Headers(init.headers).get("Idempotency-Key"))
        return Promise.resolve(write())
      }
      return Promise.resolve(json(200, []))
    })
  )
  return bodies
}

function renderIn(node: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <Dialog open>
        <DialogContent>{node}</DialogContent>
      </Dialog>
    </QueryClientProvider>
  )
}

afterEach(() => vi.unstubAllGlobals())

describe("ConnectForm › form doğrulaması", () => {
  it("ad en az üç karakter, adres ve belirteç dolu olmadan başvuru yapılamaz", async () => {
    const bodies = stubApi(() => json(201, {}))
    renderIn(<ConnectForm target="ozel" onDone={vi.fn()} />)
    const submit = screen.getByRole("button", { name: "Bağlantı başvurusu yap" })
    expect(submit).toBeDisabled()
    await userEvent.type(screen.getByLabelText("Bağlantı adı"), "ab")
    await userEvent.type(screen.getByLabelText("MCP adresi"), "https://mcp.kurum.test/mcp")
    await userEvent.type(screen.getByLabelText("Belirteç"), "gizli")
    expect(submit).toBeDisabled()
    await userEvent.type(screen.getByLabelText("Bağlantı adı"), "c")
    expect(submit).toBeEnabled()
    fireEvent.change(screen.getByLabelText("Bağlantı adı"), { target: { value: "x".repeat(61) } })
    expect(submit).toBeDisabled()
    expect(bodies).toHaveLength(0)
  })

  it("aynı adlı bağlantı varsa sunucu hatası ad alanının altında görünür", async () => {
    const bodies = stubApi(() => fail(409, "mcp_connection_exists"))
    const onDone = vi.fn()
    renderIn(<ConnectForm target="ozel" onDone={onDone} />)
    await userEvent.type(screen.getByLabelText("Bağlantı adı"), "Jira")
    await userEvent.type(screen.getByLabelText("MCP adresi"), "https://mcp.kurum.test/mcp")
    await userEvent.type(screen.getByLabelText("Belirteç"), " gizli ")
    await userEvent.click(screen.getByRole("button", { name: "Bağlantı başvurusu yap" }))
    expect(await screen.findByText("Bu adla bir bağlantı zaten var. Başka bir ad seç.")).toBeInTheDocument()
    expect(screen.getByLabelText("Bağlantı adı")).toHaveAttribute("aria-invalid", "true")
    expect(bodies[0]).toMatchObject({
      name: "Jira",
      url: "https://mcp.kurum.test/mcp",
      auth: "bearer",
      secret: "gizli",
    })
    expect(onDone).not.toHaveBeenCalled()
  })

  it("sunucu cevap veremediyse aynı Idempotency-Key, kesin redde yeni anahtar", async () => {
    const replies = [
      fail(503, "service_unavailable"),
      fail(409, "idempotency_in_progress"),
      fail(409, "mcp_connection_exists"),
      fail(503, "service_unavailable"),
    ]
    const keys: (string | null)[] = []
    stubApi(() => replies.shift() ?? json(500, {}), keys)
    renderIn(<ConnectForm target="ozel" onDone={vi.fn()} />)
    await userEvent.type(screen.getByLabelText("Bağlantı adı"), "Jira")
    await userEvent.type(screen.getByLabelText("MCP adresi"), "https://mcp.kurum.test/mcp")
    await userEvent.type(screen.getByLabelText("Belirteç"), "gizli")
    for (const sent of [1, 2, 3, 4]) {
      await userEvent.click(await screen.findByRole("button", { name: "Bağlantı başvurusu yap" }))
      await vi.waitFor(() => expect(keys).toHaveLength(sent))
    }
    expect(keys[0]).toMatch(/^[\w-]{8,200}$/)
    expect(keys.slice(1, 3)).toEqual([keys[0], keys[0]])
    expect(keys[3]).not.toBe(keys[0])
  })

  it("adres iç ağdaysa hata adres alanının altında", async () => {
    stubApi(() => fail(422, "mcp_url_not_public"))
    renderIn(<ConnectForm target="ozel" onDone={vi.fn()} />)
    await userEvent.type(screen.getByLabelText("Bağlantı adı"), "Jira")
    await userEvent.type(screen.getByLabelText("MCP adresi"), "https://10.0.0.1/mcp")
    await userEvent.type(screen.getByLabelText("Belirteç"), "gizli")
    await userEvent.click(screen.getByRole("button", { name: "Bağlantı başvurusu yap" }))
    await vi.waitFor(() => expect(screen.getByLabelText("MCP adresi")).toHaveAttribute("aria-invalid", "true"))
  })
})

const CONNECTION = { id: "c-1", name: "CRM", catalog_slug: null } as unknown as McpConnection

describe("CredentialsForm › form doğrulaması", () => {
  it("belirteç boşken kaydedilmez; kimlik yoksa belirteç istenmez", async () => {
    const bodies = stubApi(() => json(200, {}))
    renderIn(<CredentialsForm connection={CONNECTION} onDone={vi.fn()} />)
    const submit = screen.getByRole("button", { name: "Kimlik bilgisini kaydet" })
    expect(submit).toBeDisabled()
    await userEvent.selectOptions(screen.getByLabelText("Kimlik doğrulama"), "none")
    expect(submit).toBeEnabled()
    expect(bodies).toHaveLength(0)
  })

  it("sunucunun alan hatası belirteç alanının altında", async () => {
    const bodies = stubApi(() => fail(422, "validation_error", [{ field: "secret", issue: "too_long" }]))
    renderIn(<CredentialsForm connection={CONNECTION} onDone={vi.fn()} />)
    await userEvent.type(screen.getByLabelText("Belirteç"), "yeni")
    await userEvent.click(screen.getByRole("button", { name: "Kimlik bilgisini kaydet" }))
    expect(await screen.findByText("Geçersiz değer.")).toBeInTheDocument()
    expect(screen.getByLabelText("Belirteç")).toHaveAttribute("aria-invalid", "true")
    expect(bodies[0]).toEqual({ auth: "bearer", secret: "yeni" })
  })
})
