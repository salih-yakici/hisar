/** REST ucunun formu (ARC, Kabul 3): ekleme, cURL, gövde, anlam değişimi, sonuç ve hata. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { SidePanel } from "@/components/shared/side-panel"
import type { ApiOperation, McpConnection } from "@/features/mcp/types"
import { OperationEditor } from "./operation-editor"

const CONNECTION: McpConnection = {
  id: "c-1",
  slug: "stok",
  name: "Depo stok",
  url: "https://api.example.test/v1",
  kind: "api",
  catalog_slug: null,
  hosting: "on-prem",
  identity_mode: "tenant",
  status: "approved",
  provision_status: "ready",
  enabled_tools: ["urun_stogu"],
  write_tools: ["talep_ac"],
  created_at: "2026-12-20T09:00:00Z",
  review_note: null,
  reviewed_at: null,
}
const DESCRIPTION = "Verilen ürün kodunun depolardaki güncel stok miktarını döner."
const WRITE: ApiOperation = {
  name: "talep_ac",
  method: "post",
  path: "/talepler",
  description: "Yardım masasında verilen konu ile yeni bir talep açar.",
  kind: "write",
  params: [],
  has_body: true,
  parameters: [],
  body_schema: { type: "object", properties: { konu: { type: "string" } }, required: ["konu"] },
  body_required: true,
}

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
}
type Call = { method: string; path: string; body: unknown; key: string | null }
/** Yazma isteklerini kaydeder; `reply` yöntem ve yola göre yanıt. `now`: bağlantının sunucudaki güncel hâli. */
function stubApi(reply: (call: Call) => Response, now: McpConnection = CONNECTION) {
  const calls: Call[] = []
  // Switch boyutu ResizeObserver ile izler; jsdom'da yok
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET"
      if (method === "GET") return Promise.resolve(json(200, url.endsWith("/mcp/connections") ? [now] : []))
      const key = new Headers(init?.headers).get("Idempotency-Key")
      const text = typeof init?.body === "string" ? init.body : "null"
      const call = { method, path: url.replace(/^.*\/mcp/, "/mcp"), body: JSON.parse(text) as unknown, key }
      calls.push(call)
      return Promise.resolve(reply(call))
    })
  )
  return calls
}
const saved = (operation: Partial<ApiOperation>, more = {}) =>
  json(200, { operation: { ...WRITE, ...operation }, renamed_from: null, rules: [], warnings: [], ...more })

function open(operation: ApiOperation | null, connection = CONNECTION) {
  const onDone = vi.fn()
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <SidePanel plain open onOpenChange={vi.fn()}>
        <OperationEditor connection={connection} operation={operation} onDone={onDone} />
      </SidePanel>
    </QueryClientProvider>
  )
  return onDone
}
const OPERATIONS = "/mcp/api/connections/c-1/operations"

afterEach(() => vi.unstubAllGlobals())

describe("uç ekle", () => {
  it("boş gönderim: hatalar alanın altında, istek yok", async () => {
    const calls = stubApi(() => json(500, {}))
    open(null)
    await userEvent.click(screen.getByRole("button", { name: "Ucu ekle" }))
    expect(await screen.findByText("Yol / ile başlamalı; boşluk ve sorgu (?) içermemeli.")).toBeInTheDocument()
    expect(screen.getByText("En az 40 karakter yaz.")).toBeInTheDocument()
    expect(calls).toHaveLength(0)
  })

  it("yoldaki ad parametre olur; okuma ucu eklenince asistanlara açılır", async () => {
    const calls = stubApi(({ path }) => (path === OPERATIONS ? saved({ name: "stok", kind: "read" }) : json(200, {})))
    const onDone = open(null)
    fireEvent.change(screen.getByLabelText("Yöntem ve yol"), { target: { value: "/stok/{kod}" } })
    fireEvent.change(screen.getByLabelText("Ne yapar?"), { target: { value: DESCRIPTION } })
    const row = within(screen.getByRole("listitem", { name: "1. parametre" }))
    expect(row.getByLabelText("Ad")).toHaveValue("kod")
    await userEvent.type(row.getByLabelText("Örnek değer"), "TR-1")
    expect(within(screen.getByRole("complementary")).getByText("get_stok_kod")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Ucu ekle" }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(calls[0]).toMatchObject({
      method: "POST",
      path: OPERATIONS,
      body: { method: "get", path: "/stok/{kod}", kind: "read", body: null },
    })
    expect(calls[0].body).toHaveProperty("params", [
      expect.objectContaining({ name: "kod", in: "path", example: "TR-1" }),
    ])
    expect(calls[1]).toMatchObject({
      method: "PUT",
      path: "/mcp/connections/c-1/tools",
      body: { tools: ["urun_stogu", "stok"], write_tools: ["talep_ac"] },
    })
  })

  it("form açıkken başkasının kapattığı araç kapalı kalır, açtığı açık kalır (security C1)", async () => {
    const now = { ...CONNECTION, enabled_tools: ["urun_stogu", "depolar"], write_tools: [] }
    const calls = stubApi(
      ({ path }) => (path === OPERATIONS ? saved({ name: "stok", kind: "read" }) : json(200, {})),
      now
    )
    const onDone = open(null) // form eski kopyayla açık: talep_ac yazma açık görünüyor
    fireEvent.change(screen.getByLabelText("Yöntem ve yol"), { target: { value: "/stok" } })
    fireEvent.change(screen.getByLabelText("Ne yapar?"), { target: { value: DESCRIPTION } })
    await userEvent.click(screen.getByRole("button", { name: "Ucu ekle" }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(calls[1].body).toEqual({ tools: ["urun_stogu", "depolar", "stok"], write_tools: [] })
  })

  it("cURL formu doldurur ve metin silinir; yazma ucu kapalı başlar (G-K11)", async () => {
    const calls = stubApi(() => saved({ name: "post_talepler" }))
    const onDone = open(null)
    fireEvent.change(screen.getByLabelText("Ne yapar?"), { target: { value: WRITE.description } })
    await userEvent.click(screen.getByRole("button", { name: "cURL'den doldur" }))
    fireEvent.change(screen.getByLabelText("Çalışan bir cURL örneği yapıştır"), {
      target: {
        value: `curl 'https://api.example.test/v1/talepler?acil=true' -H 'X-API-Key: GIZLI' -d '{"konu":"GIZLI","ek":null}'`,
      },
    })
    await userEvent.click(screen.getByRole("button", { name: "Formu doldur" }))
    expect(screen.getByLabelText("Yöntem ve yol")).toHaveValue("/talepler")
    expect(document.body.innerHTML).not.toContain("GIZLI")
    expect(screen.getByRole("checkbox", { name: "konu zorunlu" })).toBeChecked()
    expect(screen.getByRole("checkbox", { name: "ek zorunlu" })).not.toBeChecked()
    expect(screen.getByRole("switch", { name: "Asistanlara aç" })).not.toBeChecked()
    await userEvent.type(screen.getByLabelText("konu açıklaması"), "Talebin konusu")
    await userEvent.click(screen.getByRole("button", { name: "Ucu ekle" }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(calls).toHaveLength(1)
    expect(calls[0].body).toMatchObject({
      method: "post",
      params: [{ name: "acil", in: "query", type: "boolean" }],
      body: { properties: { konu: { type: "string", description: "Talebin konusu" }, ek: {} }, required: ["konu"] },
    })
  })

  it("bozuk JSON gövde ne yapılacağını söyler; kayıt gitmez", async () => {
    const calls = stubApi(() => json(500, {}))
    open(null)
    fireEvent.change(screen.getByLabelText("Yöntem ve yol"), { target: { value: "/talepler" } })
    fireEvent.change(screen.getByLabelText("Ne yapar?"), { target: { value: DESCRIPTION } })
    await userEvent.selectOptions(screen.getByLabelText("Yöntem"), "post")
    fireEvent.change(screen.getByLabelText("Örnek gövde ya da JSON Şeması"), { target: { value: "{" } })
    expect(screen.getByText("JSON okunamadı. Virgül, tırnak ve parantezleri kontrol et.")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Ucu ekle" }))
    expect(calls).toHaveLength(0)
  })

  it("düz gövde alan alan da yazılır", async () => {
    const calls = stubApi(() => saved({}))
    open(null)
    fireEvent.change(screen.getByLabelText("Yöntem ve yol"), { target: { value: "/talepler" } })
    fireEvent.change(screen.getByLabelText("Ne yapar?"), { target: { value: DESCRIPTION } })
    await userEvent.selectOptions(screen.getByLabelText("Yöntem"), "post")
    await userEvent.click(screen.getByRole("radio", { name: "Alan alan" }))
    await userEvent.click(screen.getByRole("button", { name: "Gövde alanı ekle" }))
    await userEvent.type(within(screen.getByRole("listitem", { name: "1. alan" })).getByLabelText("Ad"), "konu")
    await userEvent.click(screen.getByRole("button", { name: "Ucu ekle" }))
    await waitFor(() => expect(calls).toHaveLength(1))
    expect(calls[0].body).toMatchObject({
      body: { type: "object", properties: { konu: { type: "string" } }, required: ["konu"] },
      body_required: true,
    })
  })

  it("ilk istek sürüyorsa aynı Idempotency-Key, kesin redde yeni anahtar", async () => {
    const replies = [
      [409, "idempotency_in_progress"],
      [422, "api_spec_invalid"],
      [503, "service_unavailable"],
    ] as const
    let sent = 0
    const calls = stubApi(() => {
      const [status, code] = replies[sent++]
      return json(status, { error: { code, message: "x", request_id: "r" } })
    })
    open(null, { ...CONNECTION, status: "pending" })
    fireEvent.change(screen.getByLabelText("Yöntem ve yol"), { target: { value: "/stok" } })
    fireEvent.change(screen.getByLabelText("Ne yapar?"), { target: { value: DESCRIPTION } })
    for (const n of [1, 2, 3]) {
      await userEvent.click(await screen.findByRole("button", { name: "Ucu ekle" }))
      await waitFor(() => expect(calls).toHaveLength(n))
    }
    expect(calls[1].key).toBe(calls[0].key)
    expect(calls[2].key).not.toBe(calls[0].key)
  })

  it("tekrarlanan gönderimde Idempotency-Key aynı, yeni açılan formda başka", async () => {
    let fail = true
    const calls = stubApi(() =>
      fail
        ? json(500, { error: { code: "internal_error", message: "x", request_id: "r" } })
        : saved({ name: "stok", kind: "read" })
    )
    const pending = { ...CONNECTION, status: "pending" as const }
    const fill = () => {
      fireEvent.change(screen.getByLabelText("Yöntem ve yol"), { target: { value: "/stok" } })
      fireEvent.change(screen.getByLabelText("Ne yapar?"), { target: { value: DESCRIPTION } })
    }
    const onDone = open(null, pending)
    fill()
    await userEvent.dblClick(screen.getByRole("button", { name: "Ucu ekle" }))
    expect(await screen.findByRole("alert")).toBeInTheDocument()
    fail = false
    await userEvent.click(screen.getByRole("button", { name: "Ucu ekle" }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(calls.length).toBeGreaterThan(1)
    expect(calls[0].key).toMatch(/^[\w-]{8,200}$/)
    expect(new Set(calls.map((c) => c.key)).size).toBe(1)
    cleanup()
    open(null, pending)
    fill()
    const sent = calls.length
    await userEvent.click(screen.getByRole("button", { name: "Ucu ekle" }))
    await waitFor(() => expect(calls).toHaveLength(sent + 1))
    expect(calls[sent].key).not.toBe(calls[0].key)
  })

  it("onaysız bağlantıda açma anahtarı yok, araç isteği gitmez", async () => {
    const calls = stubApi(() => saved({ name: "stok", kind: "read" }))
    const onDone = open(null, { ...CONNECTION, status: "pending" })
    expect(screen.queryByRole("switch")).not.toBeInTheDocument()
    fireEvent.change(screen.getByLabelText("Yöntem ve yol"), { target: { value: "/stok" } })
    fireEvent.change(screen.getByLabelText("Ne yapar?"), { target: { value: DESCRIPTION } })
    await userEvent.click(screen.getByRole("button", { name: "Ucu ekle" }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(calls).toHaveLength(1)
  })
})

describe("ucu düzenle", () => {
  it("yalnız açıklama değişirse uyarı yok, açıklık değişmez", async () => {
    const calls = stubApi(() => saved({}))
    const onDone = open(WRITE)
    fireEvent.change(screen.getByLabelText("Ne yapar?"), { target: { value: `${WRITE.description} Acil değil.` } })
    expect(screen.queryByText("Kaydedince uç yeni ad alır ve kapanır.")).not.toBeInTheDocument()
    expect(screen.getByRole("switch", { name: "Asistanlara aç" })).toBeChecked()
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(calls).toHaveLength(1)
    expect(calls[0]).toMatchObject({ method: "PUT", path: `${OPERATIONS}/talep_ac`, body: { body: WRITE.body_schema } })
  })

  it("belgeden gelen kısa açıklama dokunulmadıkça geçerli; değişirse 40 karakter istenir", async () => {
    const calls = stubApi(() => saved({}))
    const onDone = open({ ...WRITE, description: "Talep  açar" })
    expect(screen.queryByText(/karakter kaldı/)).toBeNull()
    fireEvent.change(screen.getByLabelText("Ne yapar?"), { target: { value: "Talep yazar" } })
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByText("En az 40 karakter yaz.")).toBeInTheDocument()
    expect(calls).toHaveLength(0)
    fireEvent.change(screen.getByLabelText("Ne yapar?"), { target: { value: " Talep açar " } })
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
  })

  it("anlam değişince önceden söyler; sonuçta yeni ad, kurallar ve uyarılar (A-Y2, G-K10)", async () => {
    const calls = stubApi(() =>
      saved(
        { name: "talep_ac_2" },
        {
          renamed_from: "talep_ac",
          rules: [{ id: "r-1", name: "Gece yasak", effect: "deny", outcome: "moved" }],
          warnings: ["Gece yasak: tutar alanı girdide yok"],
        }
      )
    )
    const onDone = open(WRITE)
    fireEvent.change(screen.getByLabelText("Yöntem ve yol"), { target: { value: "/kayitlar" } })
    expect(screen.getByText("Kaydedince uç yeni ad alır ve kapanır.")).toBeInTheDocument()
    expect(screen.getByText(/Talimatında ya da skill metninde talep_ac geçen/)).toBeInTheDocument()
    expect(screen.getByRole("switch", { name: "Asistanlara aç" })).not.toBeChecked()
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByText(/talep_ac yerine talep_ac_2/)).toBeInTheDocument()
    expect(screen.getByText(/yeni ada taşındı/)).toBeInTheDocument()
    expect(screen.getByText("Gece yasak: tutar alanı girdide yok")).toBeInTheDocument()
    expect(calls).toHaveLength(1) // kapanan uç kendiliğinden yeniden açılmaz
    await userEvent.click(screen.getByRole("button", { name: "Tamam" }))
    expect(onDone).toHaveBeenCalled()
  })

  it("uç kaydolur ama açılamazsa ikisi de söylenir; uç yeniden gönderilmez", async () => {
    const calls = stubApi(({ path }) =>
      path.endsWith("/tools")
        ? json(409, { error: { code: "change_request_stale", message: "x", request_id: "r" } })
        : saved({ name: "talep_ac" })
    )
    open(WRITE)
    await userEvent.click(screen.getByRole("switch", { name: "Asistanlara aç" }))
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByText(/Uç kaydedildi ama asistanlara açılamadı/)).toBeInTheDocument()
    expect(screen.getByRole("alert")).toBeInTheDocument()
    expect(calls.map((c) => c.method)).toEqual(["PUT", "PUT"])
  })

  it("sunucu ucu reddederse ham ileti yerine ne yapılacağı; form yerinde", async () => {
    stubApi(() => json(422, { error: { code: "api_spec_invalid", message: "raw", request_id: "r" } }))
    const onDone = open(WRITE)
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByRole("alert")).toHaveTextContent("Uç kabul edilmedi")
    expect(onDone).not.toHaveBeenCalled()
  })

  it("silme onay ister", async () => {
    const calls = stubApi(() => json(200, { name: "talep_ac", rules: [] }))
    const onDone = open(WRITE)
    await userEvent.click(screen.getByRole("button", { name: "Ucu sil" }))
    expect(calls).toHaveLength(0)
    const dialog = within(await screen.findByRole("alertdialog", { name: "Bu uç silinsin mi?" }))
    await userEvent.click(dialog.getByRole("button", { name: "Ucu sil" }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(calls[0]).toMatchObject({ method: "DELETE", path: `${OPERATIONS}/talep_ac` })
  })
})
