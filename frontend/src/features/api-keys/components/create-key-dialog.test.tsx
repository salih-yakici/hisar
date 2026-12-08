import { screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute } from "@/test/app-router"

/** Anahtar oluşturuldu penceresi (AKB adım 1): gerçek rota ağacıyla, yöntem ve yola göre sahte yanıt. */
const KEY_ADMIN = ["platform.api_keys.view", "platform.api_keys.manage"]
const LINE = "Bu anahtar tüm hizmetlerde çalışır. Nereden başlayacağın bu sayfadaki Başlangıç kılavuzunda."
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

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })

function stub(created: unknown) {
  const routes: Record<string, unknown> = { "/api-keys": [], "/webhooks": [] }
  vi.stubGlobal(
    "fetch",
    vi.fn((input: string, init?: RequestInit) => {
      const path = new URL(input, "http://localhost").pathname.replace(/^\/api/, "")
      if (path === "/api-keys" && init?.method === "POST") return Promise.resolve(json(201, created))
      return path in routes ? Promise.resolve(json(200, routes[path])) : new Promise<Response>(() => {})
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

afterEach(() => vi.unstubAllGlobals())

describe("Anahtar penceresi (AKB, sade)", () => {
  it("anahtar kendi kod bloğunda, altında tek satır; bağlantı, seçim ve örnek yok", async () => {
    stub({ ...CREATED, key: "sk-gizli-123", replayed: false })
    // Modelleri görme izni olsa da pencerede izne bağlı içerik yok (K2)
    await createKey([...KEY_ADMIN, "platform.catalog.view"])
    const dialog = await screen.findByRole("dialog")
    expect(await within(dialog).findByText(LINE)).toBeInTheDocument()
    // e2e seçicisi (api-keys.spec.ts)
    expect(dialog.querySelector('pre[aria-label="API anahtarı"] code')).toHaveTextContent("sk-gizli-123")
    expect(within(dialog).queryByRole("link")).toBeNull()
    expect(within(dialog).queryByRole("radiogroup")).toBeNull()
    expect(dialog.querySelector('pre[aria-label="Terminal"]')).toBeNull()
    expect(within(dialog).getByRole("button", { name: "Kopyaladım, kapat" })).toBeInTheDocument()
  })

  it("anahtar gösterilirken Esc pencereyi kapatmaz", async () => {
    stub({ ...CREATED, key: "sk-gizli-123", replayed: false })
    const user = await createKey(KEY_ADMIN)
    const dialog = await screen.findByRole("dialog")
    expect(await within(dialog).findByText(LINE)).toBeInTheDocument()
    await user.keyboard("{Escape}")
    expect(screen.getByRole("dialog")).toBeInTheDocument()
    expect(screen.getByText("sk-gizli-123")).toBeInTheDocument()
  })

  it("tekrar edilen istekte (anahtar gösterilemez) satır ve Tamam düğmesi var", async () => {
    stub({ ...CREATED, key: null, replayed: true })
    await createKey(KEY_ADMIN)
    const dialog = await screen.findByRole("dialog")
    expect(await within(dialog).findByText(/bir daha gösterilemez/)).toBeInTheDocument()
    expect(within(dialog).getByText(LINE)).toBeInTheDocument()
    expect(within(dialog).getByRole("button", { name: "Tamam" })).toBeInTheDocument()
    expect(dialog.querySelector('pre[aria-label="API anahtarı"]')).toBeNull()
  })
})
