import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { ApiKeysPanel } from "./api-keys-panel"

const CREATED = {
  id: "h1",
  name: "crm",
  masked: "sk-...abcd",
  max_budget: null,
  rpm_limit: null,
  spend: 0,
  status: "active",
  created_at: "2026-10-02T10:00:00Z",
}

function renderDialog() {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false }, queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <ApiKeysPanel canManage />
    </QueryClientProvider>
  )
}

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
}

function postCalls(fetch: ReturnType<typeof vi.fn>) {
  return fetch.mock.calls.filter(([, init]) => init?.method === "POST")
}

/** GET /api-keys: önce boş, oluşturmadan sonra dolu (boş durum → tablo geçişi). */
function withList(post: (init: RequestInit) => Promise<Response>) {
  let created = false
  const fetch = vi.fn((_url: string, init?: RequestInit) => {
    if (init?.method === "POST")
      return post(init).then((r) => {
        if (r.status === 201) created = true
        return r
      })
    return Promise.resolve(json(200, created ? [CREATED] : []))
  })
  vi.stubGlobal("fetch", fetch)
  return fetch
}

async function openAndFill(name = "crm") {
  const user = userEvent.setup()
  renderDialog()
  await user.click(await screen.findByRole("button", { name: "İlk anahtarını oluştur" }))
  await user.type(screen.getByLabelText("Ad"), name)
  return user
}

afterEach(() => vi.unstubAllGlobals())

describe("Anahtar oluşturma", () => {
  it("çift tıklama tek istek atar; anahtar bir kez gösterilir, Esc ile kapanmaz", async () => {
    let resolve!: (r: Response) => void
    const fetch = withList(() => new Promise<Response>((r) => (resolve = r)))
    const user = await openAndFill()

    const submit = screen.getByRole("button", { name: "Anahtar oluştur" })
    await user.dblClick(submit)
    expect(postCalls(fetch)).toHaveLength(1)
    const headers = postCalls(fetch)[0][1]!.headers as Record<string, string>
    expect(headers["Idempotency-Key"]).toMatch(/^[0-9a-f-]{36}$/)
    expect(JSON.parse(postCalls(fetch)[0][1]!.body as string)).toEqual({
      name: "crm",
      max_budget: null,
      rpm_limit: null,
    })

    resolve(json(201, { ...CREATED, key: "sk-gizli-123", replayed: false }))
    expect(await screen.findByText("sk-gizli-123")).toBeInTheDocument()
    expect(screen.getByText(/bir daha gösterilmez/)).toBeInTheDocument()
    // Liste yenilenip tabloya geçince de anahtar ekranda kalır (gerçek tarayıcıda yakalanan hata)
    expect(await screen.findByRole("table", { hidden: true })).toBeInTheDocument()
    expect(screen.getByText("sk-gizli-123")).toBeInTheDocument()

    await user.keyboard("{Escape}")
    expect(screen.getByText("sk-gizli-123")).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Kopyaladım, kapat" }))
    await waitFor(() => expect(screen.queryByText("sk-gizli-123")).not.toBeInTheDocument())
  })

  it("key_name_taken ad alanına düşer; düzeltilen istek YENİ idempotency anahtarıyla gider", async () => {
    const posts = [
      json(409, { error: { code: "key_name_taken", message: "x", request_id: "r" } }),
      json(201, { ...CREATED, name: "crm2", key: "sk-2", replayed: false }),
    ]
    const fetch = withList(() => Promise.resolve(posts.shift()!))
    const user = await openAndFill()
    await user.click(screen.getByRole("button", { name: "Anahtar oluştur" }))

    expect(await screen.findByLabelText("Ad")).toHaveAttribute("aria-invalid", "true")
    expect(screen.getByLabelText("Ad")).toHaveFocus()

    await user.type(screen.getByLabelText("Ad"), "2")
    await user.click(screen.getByRole("button", { name: "Anahtar oluştur" }))
    expect(await screen.findByText("sk-2")).toBeInTheDocument()
    const [first, second] = postCalls(fetch).map(
      ([, init]) => (init!.headers as Record<string, string>)["Idempotency-Key"]
    )
    expect(first).not.toBe(second)
  })

  it("cevap gelmezse ve ilk istek sürüyorsa aynı idempotency anahtarıyla yeniden dener", async () => {
    const replies = [
      () => Promise.reject(new TypeError("Failed to fetch")),
      () => Promise.resolve(json(409, { error: { code: "idempotency_in_progress", message: "x", request_id: "r" } })),
      () => Promise.resolve(json(201, { ...CREATED, key: null, replayed: true })),
    ]
    const fetch = withList(() => replies.shift()!())
    const user = await openAndFill()
    for (const sent of [1, 2, 3]) {
      await user.click(await screen.findByRole("button", { name: "Anahtar oluştur" }))
      await waitFor(() => expect(postCalls(fetch)).toHaveLength(sent))
    }
    expect(await screen.findByText(/bir daha gösterilemez/)).toBeInTheDocument()
    const keys = postCalls(fetch).map(([, init]) => new Headers(init?.headers).get("Idempotency-Key"))
    expect(new Set(keys).size).toBe(1)
  })

  it("tekrar edilen istek (replayed) anahtarı gösteremeyeceğini söyler", async () => {
    withList(() => Promise.resolve(json(201, { ...CREATED, key: null, replayed: true })))
    const user = await openAndFill()
    await user.click(screen.getByRole("button", { name: "Anahtar oluştur" }))
    expect(await screen.findByText(/bir daha gösterilemez/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Tamam" })).toBeInTheDocument()
  })

  it("sınır dolu: genel hata Türkçe ve form açık kalır", async () => {
    withList(() => Promise.resolve(json(409, { error: { code: "key_limit_reached", message: "x", request_id: "r" } })))
    const user = await openAndFill()
    await user.click(screen.getByRole("button", { name: "Anahtar oluştur" }))
    expect(await screen.findByRole("alert")).toBeInTheDocument()
    expect(screen.getByLabelText("Ad")).toHaveValue("crm")
  })
})
