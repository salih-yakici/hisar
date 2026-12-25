/** Araçlar sayfası (ARC): eski `/mcp` adresi yönlenir, dört durum ve yetkisiz görünüm. */
import { screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const ADMIN = me(["connections.view", "connections.manage", "tool_rules.manage"])
const VIEWER = me(["connections.view"])
const LIST = "/mcp/connections"
const ERP = {
  id: "c-1",
  slug: "erp",
  name: "ERP",
  status: "approved",
  provision_status: "ready",
  identity_mode: "tenant",
  enabled_tools: ["siparis_ara"],
  write_tools: [],
  allowed_groups: null,
  url: "https://mcp.example.test/erp",
}

afterEach(() => vi.unstubAllGlobals())

describe("eski /mcp adresi", () => {
  it("sekmeyi ve hesap bağlama dönüşünü koruyarak Araçlar'a yönlenir", async () => {
    stubApi({ [LIST]: PENDING })
    const { router } = await renderRoute("/mcp?tab=rules&account=error&code=mcp_oauth_denied", ADMIN)
    expect(router.state.location.pathname).toBe("/tools")
    expect(router.state.location.search).toEqual({ tab: "rules", account: "error", code: "mcp_oauth_denied" })
  })

  it("parametresiz ve bilinmeyen sekmeyle de açılır", async () => {
    stubApi({ [LIST]: PENDING })
    const { router } = await renderRoute("/mcp?tab=marketplace", ADMIN)
    expect(router.state.location.href).toBe("/tools")
    expect(await screen.findByRole("heading", { level: 1, name: "Araçlar" })).toBeInTheDocument()
  })
})

describe("Araçlar sayfası", () => {
  it("menüde Araçlar etkin; MCP adı yok", async () => {
    stubApi({ [LIST]: PENDING })
    await renderRoute("/tools", ADMIN)
    expect(await screen.findByRole("link", { name: "Araçlar" })).toHaveAttribute("href", "/tools")
    expect(screen.queryByRole("link", { name: "MCP" })).not.toBeInTheDocument()
  })

  it("yükleniyor: iskelet", async () => {
    stubApi({ [LIST]: PENDING })
    await renderRoute("/tools", ADMIN)
    expect((await content()).getAllByRole("status").length).toBeGreaterThan(0)
  })

  it("boş: ne yapılacağını söyler ve ekleme düğmesi verir", async () => {
    stubApi({ [LIST]: [] })
    await renderRoute("/tools", ADMIN)
    expect(await screen.findByText(/Henüz bağlantın yok/)).toBeInTheDocument()
    expect((await content()).getAllByRole("button", { name: "Bağlantı ekle" }).length).toBeGreaterThan(0)
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ [LIST]: apiError(403, "forbidden") })
    await renderRoute("/tools", ADMIN)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("dolu: bağlantı listede", async () => {
    stubApi({ [LIST]: [ERP] })
    await renderRoute("/tools", ADMIN)
    expect(within(await screen.findByRole("list", { name: "Bağlantılar" })).getByText("ERP")).toBeInTheDocument()
  })

  it("yönetim izni yoksa liste yerine açıklama", async () => {
    stubApi({})
    await renderRoute("/tools", VIEWER)
    expect(await screen.findByText("Araçları kurum yöneticisi yönetir.")).toBeInTheDocument()
  })
})
