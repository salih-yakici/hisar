import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import type { ReactNode } from "react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { Dialog, DialogContent } from "@/components/ui/dialog"
import type { McpConnection } from "../types"
import { ApiConnectForm } from "@/features/mcp/components/api-connect-form"
import { ApiCredentialsForm, ApiTryForm } from "@/features/mcp/components/api-connection/credentials-parts"

const OPERATION = {
  name: "list_people",
  method: "get",
  path: "/people",
  kind: "read",
  description: "Kişileri listeler",
  has_body: false,
  params: ["q"],
}
const PREVIEW = {
  operations: [OPERATION],
  servers: ["https://api.kurum.test/v1"],
  title: null,
  version: null,
  warnings: [],
}
const DETAIL = { auth: "bearer", auth_name: null, operations: [OPERATION], source: "openapi" }

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
}
const fail = (status: number, code: string, details: { field: string; issue: string }[] = []) =>
  json(status, { error: { code, message: "raw english", request_id: "r-1", details } })

/** Önizleme ve ayrıntı sabit; öteki yazma isteği verilen yanıtla döner (gövde ve Idempotency-Key kaydedilir). */
function stubApi(write: () => Response, keys: (string | null)[] = []) {
  const bodies: unknown[] = []
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith("/mcp/api/preview")) return Promise.resolve(json(200, PREVIEW))
      if (init?.method && init.method !== "GET") {
        bodies.push(JSON.parse(String(init.body)))
        keys.push(new Headers(init.headers).get("Idempotency-Key"))
        return Promise.resolve(write())
      }
      if (url.endsWith("/mcp/api/connections/c-1")) return Promise.resolve(json(200, DETAIL))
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

async function previewed() {
  renderIn(<ApiConnectForm onDone={vi.fn()} />)
  await userEvent.click(screen.getByRole("radio", { name: /OpenAPI belgem var/ }))
  await userEvent.type(screen.getByRole("textbox", { name: "OpenAPI adresi" }), "https://api.kurum.test/openapi.json")
  await userEvent.click(screen.getByRole("button", { name: "İşlemleri göster" }))
  await screen.findByRole("checkbox", { name: "list_people işlemini al" })
}

describe("ApiConnectForm › form doğrulaması", () => {
  it("önizlemeden sonra ad ve en az bir işlem olmadan bağlanmaz; ad sınırı aşılınca da", async () => {
    const bodies = stubApi(() => json(201, {}))
    await previewed()
    expect(screen.getByLabelText("Temel adres")).toHaveValue("https://api.kurum.test/v1")
    const submit = screen.getByRole("button", { name: "Bağla" })
    await userEvent.click(submit)
    expect(await screen.findByText("Bağlantıya bir ad ver.")).toBeInTheDocument()
    expect(screen.getByLabelText("Bağlantı adı")).toHaveFocus()
    await userEvent.type(screen.getByLabelText("Bağlantı adı"), "İK")
    await userEvent.click(screen.getByRole("checkbox", { name: "list_people işlemini al" }))
    await userEvent.click(submit)
    expect(await screen.findByText("En az bir işlem seç.")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("checkbox", { name: "list_people işlemini al" }))
    fireEvent.change(screen.getByLabelText("Bağlantı adı"), { target: { value: "x".repeat(61) } })
    await userEvent.click(submit)
    await vi.waitFor(() => expect(screen.getByLabelText("Bağlantı adı")).toHaveAttribute("aria-invalid", "true"))
    expect(bodies).toHaveLength(0)
  })

  it("aynı adlı bağlantı varsa hata ad alanının altında; gövde seçimi taşır", async () => {
    const bodies = stubApi(() => fail(409, "mcp_connection_exists"))
    await previewed()
    await userEvent.type(screen.getByLabelText("Bağlantı adı"), "İK")
    await userEvent.click(screen.getByRole("button", { name: "Bağla" }))
    expect(await screen.findByText("Bu adla bir bağlantı zaten var. Başka bir ad seç.")).toBeInTheDocument()
    expect(screen.getByLabelText("Bağlantı adı")).toHaveAttribute("aria-invalid", "true")
    expect(bodies[0]).toMatchObject({
      name: "İK",
      base_url: "https://api.kurum.test/v1",
      selected: ["list_people"],
      source: { kind: "openapi", spec_url: "https://api.kurum.test/openapi.json" },
    })
  })
})

describe("ApiConnectForm › uçsuz kayıt", () => {
  it("uçlar sonra eklenecekse ad ve adres yeter; oluşan bağlantı ayrıntısı açılsın diye döner", async () => {
    const created = { id: "c-9", provision_status: "ready" }
    const bodies = stubApi(() => json(201, created))
    const onDone = vi.fn()
    renderIn(<ApiConnectForm onDone={onDone} />)
    const submit = screen.getByRole("button", { name: "Bağla" })
    await userEvent.click(submit)
    expect(await screen.findByText("Temel adresi gir.")).toBeInTheDocument()
    expect(bodies).toHaveLength(0)
    await userEvent.type(screen.getByLabelText("Bağlantı adı"), "Depo")
    await userEvent.type(screen.getByLabelText("Temel adres"), "https://api.kurum.test/v1")
    await userEvent.click(submit)
    await vi.waitFor(() => expect(onDone).toHaveBeenCalledWith(created))
    expect(bodies[0]).toMatchObject({ source: { kind: "manual", operations: [] }, selected: null, kinds: {} })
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
    renderIn(<ApiConnectForm onDone={vi.fn()} />)
    await userEvent.type(screen.getByLabelText("Bağlantı adı"), "Depo")
    await userEvent.type(screen.getByLabelText("Temel adres"), "https://api.kurum.test/v1")
    for (const sent of [1, 2, 3, 4]) {
      await userEvent.click(await screen.findByRole("button", { name: "Bağla" }))
      await vi.waitFor(() => expect(keys).toHaveLength(sent))
    }
    expect(keys[0]).toMatch(/^[\w-]{8,200}$/)
    expect(keys.slice(1, 3)).toEqual([keys[0], keys[0]])
    expect(keys[3]).not.toBe(keys[0])
  })
})

const CONNECTION = { id: "c-1", name: "İK API" } as unknown as McpConnection

describe("ApiCredentialsForm › form doğrulaması", () => {
  it("kayıtlı kimlik türü gelir; anahtar sınırı aşılınca alanın altında ileti", async () => {
    const bodies = stubApi(() => json(200, {}))
    renderIn(<ApiCredentialsForm connection={CONNECTION} onDone={vi.fn()} />)
    await vi.waitFor(() => expect(screen.getByLabelText("Kimlik doğrulama")).toHaveValue("bearer"))
    fireEvent.change(screen.getByLabelText("Anahtar ya da belirteç"), { target: { value: "x".repeat(4001) } })
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByText("En fazla 4.000 karakter.")).toBeInTheDocument()
    expect(bodies).toHaveLength(0)
  })

  it("sunucunun alan hatası anahtar alanının altında", async () => {
    const bodies = stubApi(() => fail(422, "validation_error", [{ field: "secret", issue: "x" }]))
    renderIn(<ApiCredentialsForm connection={CONNECTION} onDone={vi.fn()} />)
    await vi.waitFor(() => expect(screen.getByLabelText("Kimlik doğrulama")).toHaveValue("bearer"))
    await userEvent.type(screen.getByLabelText("Anahtar ya da belirteç"), "yeni")
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByText("Geçersiz değer.")).toBeInTheDocument()
    expect(screen.getByLabelText("Anahtar ya da belirteç")).toHaveAttribute("aria-invalid", "true")
    expect(bodies[0]).toEqual({ auth: "bearer", auth_name: null, secret: "yeni" })
  })
})

describe("ApiTryForm › form doğrulaması", () => {
  it("girdi JSON nesnesi değilse ileti görünür ve çalıştırılmaz", async () => {
    const bodies = stubApi(() => json(200, { text: "ok", is_error: false }))
    renderIn(<ApiTryForm connection={CONNECTION} />)
    const args = await screen.findByLabelText("Girdi (JSON)")
    fireEvent.change(args, { target: { value: "[1]" } })
    expect(await screen.findByText("Geçerli bir JSON nesnesi yaz.")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Çalıştır" })).toBeDisabled()
    expect(bodies).toHaveLength(0)
  })

  it("girdi şemaya uymazsa sunucu hatası girdi alanının altında", async () => {
    const bodies = stubApi(() => fail(422, "api_call_invalid"))
    renderIn(<ApiTryForm connection={CONNECTION} />)
    const args = await screen.findByLabelText("Girdi (JSON)")
    fireEvent.change(args, { target: { value: '{"q": 1}' } })
    await userEvent.click(screen.getByRole("button", { name: "Çalıştır" }))
    expect(await screen.findByText(/Bu işlem burada denenemez/)).toBeInTheDocument()
    expect(args).toHaveAttribute("aria-invalid", "true")
    expect(bodies[0]).toEqual({ name: "list_people", arguments: { q: 1 } })
  })
})
