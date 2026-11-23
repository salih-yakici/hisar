import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { InternetMode, SandboxDomain } from "../api"
import { SandboxDomainsPanel } from "./sandbox-domains-panel"

const domain = (id: string, name: string, kind: SandboxDomain["kind"]) =>
  ({ id, domain: name, kind, note: null, created_by: null, created_at: null }) as unknown as SandboxDomain

function json(status: number, body: unknown) {
  return new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  })
}

function stubApi(mode: InternetMode, domains: SandboxDomain[]) {
  const writes: { method: string; url: string; body?: unknown }[] = []
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET"
      if (method !== "GET") {
        const body = init?.body ? JSON.parse(String(init.body)) : undefined
        writes.push({ method, url, body })
        if (method === "DELETE") return Promise.resolve(json(204, null))
        return Promise.resolve(json(201, { ...domain("d-new", "", "allow"), ...(body as object) }))
      }
      if (url.endsWith("/tenants/me/sandbox-internet")) return Promise.resolve(json(200, { mode }))
      if (url.endsWith("/tenants/me/sandbox-domains")) return Promise.resolve(json(200, domains))
      return Promise.resolve(json(404, {}))
    })
  )
  return writes
}

function renderPanel() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <SandboxDomainsPanel />
    </QueryClientProvider>
  )
}

afterEach(() => vi.unstubAllGlobals())

describe("SandboxDomainsPanel › alan listesi", () => {
  it("izin listesi kipinde yalnızca izinli alanlar listelenir; engel listesi saklandığı söylenir", async () => {
    stubApi("allowlist", [domain("d-1", "api.kurum.test", "allow"), domain("d-2", "kotu.test", "block")])
    renderPanel()
    const list = await screen.findByRole("list", { name: "İzinli alan adları" })
    expect(within(list).getByText("api.kurum.test")).toBeInTheDocument()
    expect(screen.queryByText("kotu.test")).not.toBeInTheDocument()
    expect(screen.getByText(/Engel listesinde 1 alan adı saklanıyor/)).toBeInTheDocument()
  })

  it("izin listesi boşsa ağın kapalı olduğu açıkça yazılır", async () => {
    stubApi("allowlist", [])
    renderPanel()
    expect(
      await screen.findByText("Liste boş: kod çalıştırma ve web tarayıcısı hiçbir yere bağlanamaz.")
    ).toBeInTheDocument()
  })

  it("bütün internet kipinde eklenen alan engel listesine gider", async () => {
    const writes = stubApi("open", [])
    renderPanel()
    expect(await screen.findByText(/Engel yok: kod çalıştırma ve web tarayıcısı her genel siteye/)).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText("Alan adı"), "  kumar.test ")
    await userEvent.click(screen.getByRole("button", { name: "Alan adı ekle" }))
    await vi.waitFor(() => expect(writes).toHaveLength(1))
    expect(writes[0]).toMatchObject({ method: "POST", body: { domain: "kumar.test", kind: "block" } })
  })

  it("alan adı onaysız kaldırılmaz; onayla silme ucu çağrılır", async () => {
    const writes = stubApi("allowlist", [domain("d-1", "api.kurum.test", "allow")])
    renderPanel()
    await userEvent.click(await screen.findByRole("button", { name: "api.kurum.test alan adını kaldır" }))
    expect(writes).toHaveLength(0)
    expect(screen.getByText("Kaldırılsın mı?")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Vazgeç" }))
    expect(screen.queryByText("Kaldırılsın mı?")).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "api.kurum.test alan adını kaldır" }))
    await userEvent.click(screen.getByRole("button", { name: "Kaldır" }))
    await vi.waitFor(() => expect(writes).toHaveLength(1))
    expect(writes[0]).toMatchObject({ method: "DELETE", url: expect.stringMatching(/sandbox-domains\/d-1$/) })
  })
})

describe("SandboxDomainsPanel › form doğrulaması", () => {
  it("alan adı boşken ya da sınırı aşınca eklenemez", async () => {
    const writes = stubApi("allowlist", [])
    renderPanel()
    const add = await screen.findByRole("button", { name: "Alan adı ekle" })
    expect(add).toBeDisabled()
    await userEvent.type(screen.getByLabelText("Alan adı"), "api.kurum.test")
    expect(add).toBeEnabled()
    fireEvent.change(screen.getByLabelText("Alan adı"), { target: { value: `${"a".repeat(258)}.tr` } })
    expect(add).toBeDisabled()
    expect(writes).toHaveLength(0)
  })

  it("listede olan alan adında sunucu hatası alan adı alanının altında", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init?: RequestInit) =>
        Promise.resolve(
          init?.method === "POST"
            ? json(409, { error: { code: "sandbox_domain_exists", message: "raw english", request_id: "r-1" } })
            : url.endsWith("/tenants/me/sandbox-internet")
              ? json(200, { mode: "allowlist" })
              : json(200, [])
        )
      )
    )
    renderPanel()
    await userEvent.type(await screen.findByLabelText("Alan adı"), "api.kurum.test")
    await userEvent.click(screen.getByRole("button", { name: "Alan adı ekle" }))
    expect(await screen.findByText("Bu alan adı listede zaten var.")).toBeInTheDocument()
    expect(screen.getByLabelText("Alan adı")).toHaveAttribute("aria-invalid", "true")
  })
})
