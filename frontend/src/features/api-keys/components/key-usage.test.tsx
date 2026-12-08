import { screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute } from "@/test/app-router"

/** Anahtar oluşturuldu penceresi (MH adım 6): gerçek rota ağacıyla, yöntem ve yola göre sahte yanıt. */
const KEY_ADMIN = ["platform.api_keys.view", "platform.api_keys.manage"]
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
const PLAYGROUND = [
  { role: "strong", name: "hisar-qwen4", kind: "chat", context: 65536 },
  { role: "embedding", name: "hisar-bge-m3", kind: "embedding", context: 8192, dimensions: 1024 },
  { role: "tts", name: "hisar-voxcpm2", kind: "speech" },
]
const AVAILABLE = [{ role: "strong", name: "hisar-qwen4", context: 65536, sampling: [] }]
const TENANT = { id: "t1", name: "Örnek A.Ş.", slug: "ornek", limits: { team_rpm: 600 } }

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })

type Reply = { status: number; body: unknown } | "pending"

function stub(created: unknown, over: Record<string, Reply> = {}) {
  const routes: Record<string, Reply> = {
    "/api-keys": { status: 200, body: [] },
    "/playground/models": { status: 200, body: PLAYGROUND },
    "/models": { status: 200, body: AVAILABLE },
    "/tenants/me": { status: 200, body: TENANT },
    "/webhooks": { status: 200, body: [] },
    ...over,
  }
  vi.stubGlobal(
    "fetch",
    vi.fn((input: string, init?: RequestInit) => {
      const path = new URL(input, "http://localhost").pathname.replace(/^\/api/, "")
      if (path === "/api-keys" && init?.method === "POST") return Promise.resolve(json(201, created))
      const r = routes[path] ?? "pending"
      return r === "pending" ? new Promise<Response>(() => {}) : Promise.resolve(json(r.status, r.body))
    })
  )
}

async function createKey(perms: string[]) {
  const user = userEvent.setup()
  await renderRoute("/api-keys", me(perms))
  await user.click(await screen.findByRole("button", { name: "İlk anahtarını oluştur" }))
  await user.type(screen.getByLabelText("Ad"), "crm")
  await user.click(screen.getByRole("button", { name: "Anahtar oluştur" }))
  return user
}

const terminal = (dialog: HTMLElement) => dialog.querySelector('pre[aria-label="Terminal"]')?.textContent ?? ""

afterEach(() => vi.unstubAllGlobals())

describe("Anahtar penceresi › Ne için kullanacaksın? (MH)", () => {
  it("oluşturulunca seçim görünür, Sohbet seçili; örnekte sunucu adı ve ortam değişkeni, anahtar yok", async () => {
    stub({ ...CREATED, key: "sk-gizli-123", replayed: false })
    await createKey([...KEY_ADMIN, "platform.catalog.view"])
    const dialog = await screen.findByRole("dialog")
    const group = await within(dialog).findByRole("radiogroup", { name: "Ne için kullanacaksın?" })
    expect(within(group).getByRole("radio", { name: "Sohbet" })).toBeChecked()
    expect(within(group).getByRole("radio", { name: "Doküman arama" })).toBeInTheDocument()
    expect(terminal(dialog)).toContain('"model": "hisar-qwen4"')
    expect(terminal(dialog)).toContain("$FABREON_API_KEY")
    expect(terminal(dialog)).not.toContain("sk-gizli-123")
    // anahtar kendi kod bloğunda aynen (e2e seçicisi)
    expect(dialog.querySelector('pre[aria-label="API anahtarı"] code')).toHaveTextContent("sk-gizli-123")
    expect(within(dialog).getByRole("button", { name: "Kopyaladım, kapat" })).toBeInTheDocument()
  })

  it("seçim değişince örnek değişir; Tüm modeller o kartı yeni sekmede açar", async () => {
    stub({ ...CREATED, key: "sk-gizli-123", replayed: false })
    const user = await createKey([...KEY_ADMIN, "platform.catalog.view"])
    const dialog = await screen.findByRole("dialog")
    await user.click(await within(dialog).findByRole("radio", { name: "Seslendirme" }))
    expect(terminal(dialog)).toContain("/audio/speech")
    const link = within(dialog).getByRole("link", { name: /Tüm modeller/ })
    expect(link).toHaveAttribute("href", "/models?model=speech")
    expect(link).toHaveAttribute("target", "_blank")
    await user.click(within(dialog).getByRole("radio", { name: "Vektör gömme" }))
    expect(terminal(dialog)).toContain("/embeddings")
  })

  it("modelleri görme izni yoksa seçim yok, pencere bugünkü gibi", async () => {
    stub({ ...CREATED, key: "sk-gizli-123", replayed: false })
    await createKey(KEY_ADMIN)
    const dialog = await screen.findByRole("dialog")
    expect(await within(dialog).findByText("sk-gizli-123")).toBeInTheDocument()
    expect(within(dialog).queryByRole("radiogroup")).toBeNull()
  })

  it("tekrar edilen istekte (anahtar gösterilemez) seçim yine var", async () => {
    stub({ ...CREATED, key: null, replayed: true })
    await createKey([...KEY_ADMIN, "platform.catalog.view"])
    const dialog = await screen.findByRole("dialog")
    expect(await within(dialog).findByText(/bir daha gösterilemez/)).toBeInTheDocument()
    expect(await within(dialog).findByRole("radiogroup", { name: "Ne için kullanacaksın?" })).toBeInTheDocument()
  })

  it("örnekler yüklenirken iskelet; anahtar etkilenmez", async () => {
    stub({ ...CREATED, key: "sk-gizli-123", replayed: false }, { "/models": "pending" })
    await createKey([...KEY_ADMIN, "platform.catalog.view"])
    const dialog = await screen.findByRole("dialog")
    expect(await within(dialog).findByText("sk-gizli-123")).toBeInTheDocument()
    expect(within(dialog).getByRole("status")).toBeInTheDocument()
  })

  it("örnekler yüklenemezse seçim yerine tek satır; anahtar etkilenmez", async () => {
    stub(
      { ...CREATED, key: "sk-gizli-123", replayed: false },
      { "/tenants/me": { status: 500, body: { error: { code: "internal", message: "x", request_id: "r" } } } }
    )
    await createKey([...KEY_ADMIN, "platform.catalog.view"])
    const dialog = await screen.findByRole("dialog")
    expect(await within(dialog).findByText("Örnekler şu an yüklenemedi; Modeller sayfasına bak.")).toBeInTheDocument()
    expect(within(dialog).getByText("sk-gizli-123")).toBeInTheDocument()
    expect(within(dialog).queryByRole("radiogroup")).toBeNull()
  })
})
