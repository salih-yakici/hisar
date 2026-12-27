/** Araçlar sayfası (ARC): eski `/mcp` adresi yönlenir, dört durum ve yetkisiz görünüm. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const ADMIN = me(["connections.view", "connections.manage", "tool_rules.manage"])
const VIEWER = me(["connections.view"])
const BUILDER = me(["connections.view", "connections.manage", "studio.assistants.view"])
const DETAIL = "/mcp/api/connections/c-2"
const NO_OPERATIONS = { auth: "none", operations: [], source: "manual" }
const LIST = "/mcp/connections"
const CATALOG = "/mcp/catalog"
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
  kind: "mcp",
  catalog_slug: null,
  hosting: "on-prem",
}
const STOCK = { ...ERP, id: "c-2", slug: "stok", name: "Depo stok", kind: "api", enabled_tools: [] }
const HR = {
  ...ERP,
  id: "c-3",
  slug: "ik",
  name: "İK",
  status: "pending",
  enabled_tools: [],
  created_at: "2026-12-20T09:00:00Z",
}
const JIRA = {
  slug: "jira",
  name: "Jira",
  vendor: "Atlassian",
  connectable: true,
  hosting: "cloud",
  description: "Kayıt arar",
}
const HELPDESK = { id: "a-1", name: "BT Yardım", access: "edit", definition: { mcp: ["erp"], tools: ["calculate"] } }
const ARCHIVED = { ...HELPDESK, id: "a-2", name: "Eski", archived_at: "2026-01-01T00:00:00Z" }
const SHOWCASE = { id: "a-3", name: "Vitrin", access: "use" }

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

  it("boş: bağlı araç yokken ne yapılacağını söyler; yerleşikler yine listede", async () => {
    stubApi({ [LIST]: [] })
    await renderRoute("/tools", ADMIN)
    expect(await screen.findByText(/Henüz bağladığın araç yok/)).toBeInTheDocument()
    expect(within(screen.getByRole("list", { name: "Yerleşik" })).getAllByRole("button")).toHaveLength(6)
    await userEvent.click(screen.getByRole("button", { name: "İlk aracını bağla" }))
    expect(screen.getByRole("dialog", { name: "Araç ekle" })).toBeInTheDocument()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ [LIST]: apiError(403, "forbidden") })
    await renderRoute("/tools", ADMIN)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("dolu: tür, durum ve kaç asistanın kullandığı; sekmede toplam sayı", async () => {
    stubApi({ [LIST]: [ERP, STOCK], "/assistants": [HELPDESK, ARCHIVED, SHOWCASE], [CATALOG]: [] })
    await renderRoute("/tools", BUILDER)
    const erp = await screen.findByRole("button", { name: /^ERP/ })
    expect(erp).toHaveTextContent("MCP sunucusu")
    expect(erp).toHaveTextContent("Onaylandı")
    await waitFor(() => expect(erp).toHaveTextContent("1 asistan"))
    expect(screen.getByRole("button", { name: /^Depo stok/ })).toHaveTextContent("Henüz araç açılmadı")
    expect(screen.getByRole("button", { name: /^Hesapla/ })).toHaveTextContent("1 asistan")
    expect(screen.getByRole("tab", { name: "Araçlar (8)" })).toHaveAttribute("aria-selected", "true")
  })

  it("yönetim izni yoksa liste yerine açıklama", async () => {
    stubApi({})
    await renderRoute("/tools", VIEWER)
    expect(await screen.findByText("Araçları kurum yöneticisi yönetir.")).toBeInTheDocument()
  })
})

describe("Araçlar listesi", () => {
  it("arama işlem adıyla bulur; eşleşme yoksa süzgeç temizlenir", async () => {
    stubApi({ [LIST]: [ERP, STOCK], [CATALOG]: [] })
    await renderRoute("/tools", ADMIN)
    await screen.findByRole("button", { name: /^ERP/ })
    const search = screen.getByRole("searchbox", { name: "Araç ara" })
    await userEvent.type(search, "siparis")
    expect(screen.getByRole("button", { name: /^ERP/ })).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: /^Depo stok/ })).not.toBeInTheDocument()
    expect(screen.queryByRole("list", { name: "Yerleşik" })).not.toBeInTheDocument()
    await userEvent.type(search, " yok")
    expect(screen.getByText("Bu aramayla eşleşen araç yok.")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Süzgeci temizle" }))
    expect(screen.getByRole("button", { name: /^Depo stok/ })).toBeInTheDocument()
  })

  it("tür süzgeci adreste; bilinmeyen değer hepsine düşer", async () => {
    stubApi({ [LIST]: [ERP, STOCK], [CATALOG]: [] })
    const { router } = await renderRoute("/tools?type=api", ADMIN)
    expect(await screen.findByRole("button", { name: /^Depo stok/ })).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: /^ERP/ })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole("radio", { name: "Yerleşik" }))
    await waitFor(() => expect(router.state.location.search).toEqual({ tab: "connections", type: "builtin" }))
    expect(screen.queryByRole("list", { name: "Bağladıkların" })).not.toBeInTheDocument()
  })

  it("bağlantı paneli: açık işlemler, kullanan asistanlar ve eylemler", async () => {
    stubApi({ [LIST]: [ERP], "/assistants": [HELPDESK], [CATALOG]: [] })
    await renderRoute("/tools", BUILDER)
    await userEvent.click(await screen.findByRole("button", { name: /^ERP/ }))
    const panel = within(await screen.findByRole("dialog", { name: "ERP" }))
    expect(panel.getByText("siparis_ara")).toBeInTheDocument()
    expect(await panel.findByRole("link", { name: "BT Yardım" })).toBeInTheDocument()
    for (const name of ["İşlemleri düzenle", "Kimlik bilgisi", "Kimler kullanabilir", "Sil"])
      expect(panel.getByRole("button", { name })).toBeInTheDocument()
    expect(panel.queryByRole("button", { name: "Dene" })).not.toBeInTheDocument()
    await userEvent.keyboard("{Escape}")
    await waitFor(() => expect(screen.getByRole("button", { name: /^ERP/ })).toHaveFocus())
  })

  it("onay bekleyen bağlantıda işlem düzenlenemez, ne zaman okunacağı yazar", async () => {
    stubApi({ [LIST]: [HR], [CATALOG]: [] })
    await renderRoute("/tools", ADMIN)
    await userEvent.click(await screen.findByRole("button", { name: /^İK/ }))
    const panel = within(await screen.findByRole("dialog", { name: "İK" }))
    expect(panel.getByText(/Operatör onaylayınca işlemler sunucudan okunur/)).toBeInTheDocument()
    expect(panel.queryByRole("button", { name: "İşlemleri düzenle" })).not.toBeInTheDocument()
  })

  it("REST panelinde uçlar yöntem ve yoluyla; kapalı olan işaretli", async () => {
    const op = {
      name: "stok",
      method: "get",
      path: "/stok/{kod}",
      description: "Stok miktarı",
      kind: "read",
      params: [],
    }
    stubApi({ [LIST]: [STOCK], [CATALOG]: [], "/mcp/api/connections/c-2": { operations: [op] } })
    await renderRoute("/tools", ADMIN)
    await userEvent.click(await screen.findByRole("button", { name: /^Depo stok/ }))
    const row = (await screen.findByText("Stok miktarı")).closest("li")
    expect(row).toHaveTextContent("GET /stok/{kod}")
    expect(row).toHaveTextContent("Kapalı")
    // Formdan dönünce klavye kullanıcısı aynı satırdan sürer
    await userEvent.click(screen.getByRole("button", { name: /GET \/stok/ }))
    await userEvent.click(screen.getByRole("button", { name: "Vazgeç" }))
    expect(screen.getByRole("button", { name: /GET \/stok/ })).toHaveFocus()
  })

  it("yerleşik araç: kurumda kapalı arama ile kurulumda kapalı tarayıcı ayrı; okunamayan ayar 'açık' görünmez", async () => {
    const user = { ...BUILDER, features: { ...BUILDER.features, web_search: true } }
    stubApi({ [LIST]: [], "/tenants/me/web-search": { allowed: false } })
    const view = await renderRoute("/tools", user)
    const search = await screen.findByRole("button", { name: /^İnternette ara/ })
    await waitFor(() => expect(search).toHaveTextContent("Kurumda kapalı"))
    expect(screen.getByRole("button", { name: /^Web tarayıcısı/ })).toHaveTextContent("Kurulumda kapalı")
    await userEvent.click(search)
    expect(within(await screen.findByRole("dialog", { name: "İnternette ara" })).getByRole("link")).toHaveAttribute(
      "href",
      "/guardrails"
    )
    view.unmount()
    stubApi({ [LIST]: [], "/tenants/me/web-search": apiError(500, "internal") })
    await renderRoute("/tools", user)
    const unknown = await screen.findByRole("button", { name: /^İnternette ara/ })
    expect(unknown).not.toHaveTextContent("Kullanıma açık")
  })
})

describe("sağlık", () => {
  const health = (status: string, reason: string | null = null) => ({
    status,
    reason,
    latency_ms: 240,
    checked_at: new Date().toISOString(),
    source: "check",
  })
  const DOWN = { ...ERP, health: health("unreachable", "timeout") }

  it("satırda durum, başlıkta özet; kişisel hesapta sağlık yerine kimin hesabıyla", async () => {
    const personal = { ...ERP, id: "c-4", name: "Posta", identity_mode: "user", health: health("ok") }
    const empty = { ...STOCK, operation_count: 0 }
    stubApi({ [LIST]: [DOWN, personal, empty], [CATALOG]: [] })
    await renderRoute("/tools", ADMIN)
    expect(await screen.findByRole("button", { name: /^ERP/ })).toHaveTextContent("Ulaşılamıyor")
    expect(screen.getByRole("button", { name: /^Posta/ })).toHaveTextContent("Kişisel hesapla çalışır")
    expect(screen.getByRole("button", { name: /^Depo stok/ })).toHaveTextContent("Uç yok")
    expect(screen.getByText("1 ulaşılamıyor")).toBeInTheDocument()
    expect(screen.queryByText("1 çalışıyor")).not.toBeInTheDocument()
  })

  it("panelde neden ve Şimdi denetle: denenmeyen uç ve hata görünür", async () => {
    const check = "/mcp/connections/c-1/check"
    stubApi({
      [LIST]: [DOWN],
      [CATALOG]: [],
      [check]: {
        connection: DOWN,
        measured: true,
        operations: [],
        skipped: [{ name: "stok_ara", reason: "example_missing" }],
        unfinished: 2,
      },
    })
    await renderRoute("/tools", ADMIN)
    await userEvent.click(await screen.findByRole("button", { name: /^ERP/ }))
    const panel = within(screen.getByRole("dialog"))
    expect(panel.getByText("Sistem zamanında yanıt vermedi.")).toBeInTheDocument()
    await userEvent.click(panel.getByRole("button", { name: "Şimdi denetle" }))
    expect(await panel.findByText(/2 uç süreye yetişmedi/)).toBeInTheDocument()
    expect(panel.getByText(/örnek değeri yok/)).toBeInTheDocument()
  })

  it("denetim sınırı: Türkçe hata, eski durum yerinde", async () => {
    stubApi({ [LIST]: [DOWN], [CATALOG]: [], "/mcp/connections/c-1/check": apiError(429, "rate_limited") })
    await renderRoute("/tools", ADMIN)
    await userEvent.click(await screen.findByRole("button", { name: /^ERP/ }))
    const panel = within(screen.getByRole("dialog"))
    await userEvent.click(panel.getByRole("button", { name: "Şimdi denetle" }))
    expect(await panel.findByRole("alert")).toHaveTextContent("Çok fazla deneme yaptın")
    expect(panel.getByText("Ulaşılamıyor")).toBeInTheDocument()
  })
})

describe("REST API uçları", () => {
  it("uçsuz API ne yapılacağını söyler; Uç ekle aynı panelde formu açar, Vazgeç geri döner", async () => {
    stubApi({
      [LIST]: [{ ...STOCK, operation_count: 0 }],
      [CATALOG]: [],
      "/mcp/api/connections/c-2": { auth: "none", operations: [], source: "manual" },
    })
    await renderRoute("/tools", ADMIN)
    await userEvent.click(await screen.findByRole("button", { name: /^Depo stok/ }))
    expect(await screen.findByText(/Henüz uç yok/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Uç ekle" }))
    expect(screen.getByRole("dialog", { name: "Uç ekle" })).toBeInTheDocument()
    expect(screen.getByLabelText("Yöntem ve yol")).toHaveFocus()
    await userEvent.click(screen.getByRole("button", { name: "Vazgeç" }))
    expect(screen.getByRole("dialog", { name: "Depo stok" })).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Uç ekle" })).toHaveFocus()
  })
})

describe("Araç ekle paneli", () => {
  it("hazır sistem: liste → form → geri; bağlı olan işaretli", async () => {
    stubApi({ [LIST]: [{ ...ERP, catalog_slug: "jira" }], [CATALOG]: [JIRA] })
    await renderRoute("/tools", ADMIN)
    await userEvent.click(await screen.findByRole("button", { name: "Araç ekle" }))
    await userEvent.click(screen.getByRole("button", { name: /^Hazır sistem/ }))
    const card = await within(screen.getByRole("dialog")).findByRole("button", { name: /Jira/ })
    expect(card).toHaveTextContent("Bağlı")
    await userEvent.click(card)
    expect(screen.getByRole("dialog", { name: "Jira bağla" })).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Hazır sistemler" }))
    expect(screen.getByRole("dialog", { name: "Hazır sistem seç" })).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Araç ekle" }))
    expect(screen.getByRole("dialog", { name: "Araç ekle" })).toBeInTheDocument()
  })

  it("MCP sunucusu ve REST API kendi formunu açar", async () => {
    stubApi({ [LIST]: [], [CATALOG]: [] })
    await renderRoute("/tools", ADMIN)
    await userEvent.click(await screen.findByRole("button", { name: "Araç ekle" }))
    await userEvent.click(screen.getByRole("button", { name: /^MCP sunucusu/ }))
    expect(screen.getByRole("dialog", { name: "Özel MCP sunucusu" })).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Araç ekle" }))
    await userEvent.click(screen.getByRole("button", { name: /^REST API/ }))
    expect(screen.getByRole("dialog", { name: "REST API bağla" })).toBeInTheDocument()
  })

  it("REST API kaydolunca ayrıntısı açılır; kapanınca odak Araç ekle'ye döner", async () => {
    stubApi({ [LIST]: [STOCK], [CATALOG]: [], [DETAIL]: NO_OPERATIONS, "/mcp/api/connections": STOCK })
    await renderRoute("/tools", ADMIN)
    const add = await screen.findByRole("button", { name: "Araç ekle" })
    await userEvent.click(add)
    await userEvent.click(screen.getByRole("button", { name: /^REST API/ }))
    await userEvent.type(screen.getByLabelText("Bağlantı adı"), "Depo stok")
    await userEvent.type(screen.getByLabelText("Temel adres"), "https://api.example.test")
    await userEvent.click(screen.getByRole("button", { name: "Bağla" }))
    expect(await screen.findByRole("dialog", { name: "Depo stok" })).toBeInTheDocument() // yazılı form sormadan kapandı
    await userEvent.keyboard("{Escape}")
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
    await waitFor(() => expect(add).toHaveFocus())
  })
})

describe("yarım form", () => {
  const ASK = { name: "Yazdıkların silinsin mi?" }
  const openEditor = async () => {
    stubApi({ [LIST]: [STOCK], [CATALOG]: [], [DETAIL]: NO_OPERATIONS })
    await renderRoute("/tools", ADMIN)
    await userEvent.click(await screen.findByRole("button", { name: /^Depo stok/ }))
    await userEvent.click(await screen.findByRole("button", { name: "Uç ekle" }))
  }

  it("uç formu: Esc, Uçlar ve Vazgeç sorar; kalınca yazılan yerinde, bırakınca kapanır", async () => {
    await openEditor()
    await userEvent.type(screen.getByLabelText("Yöntem ve yol"), "/stok")
    for (const leave of [
      () => userEvent.keyboard("{Escape}"),
      () => userEvent.click(screen.getByRole("button", { name: "Uçlar" })),
      () => userEvent.click(screen.getByRole("button", { name: "Kapat" })),
      () => userEvent.click(screen.getByRole("button", { name: "Vazgeç" })),
    ]) {
      await leave()
      await userEvent.click(within(await screen.findByRole("alertdialog", ASK)).getByRole("button", { name: "Kal" }))
      await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull())
      expect(screen.getByLabelText("Yöntem ve yol")).toHaveValue("/stok")
    }
    await userEvent.click(screen.getByRole("button", { name: "Vazgeç" }))
    await userEvent.click(await screen.findByRole("button", { name: "Sil ve çık" }))
    expect(await screen.findByRole("dialog", { name: "Depo stok" })).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole("button", { name: "Uç ekle" })).toHaveFocus())
  })

  it("temiz uç formu sormadan kapanır", async () => {
    await openEditor()
    await userEvent.keyboard("{Escape}")
    expect(screen.queryByRole("alertdialog")).toBeNull()
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
  })

  it("ekleme paneli: iki formda da geri ve Esc sorar, temizken sormaz", async () => {
    stubApi({ [LIST]: [], [CATALOG]: [] })
    await renderRoute("/tools", ADMIN)
    await userEvent.click(await screen.findByRole("button", { name: "Araç ekle" }))
    for (const [kind, field] of [
      [/^MCP sunucusu/, "Belirteç"],
      [/^REST API/, "Anahtar ya da belirteç"],
    ] as const) {
      await userEvent.click(screen.getByRole("button", { name: kind }))
      await userEvent.click(screen.getByRole("button", { name: "Araç ekle" })) // temiz: sormaz
      await userEvent.click(screen.getByRole("button", { name: kind }))
      await userEvent.type(screen.getByLabelText(field), "deneme")
      await userEvent.keyboard("{Escape}")
      await userEvent.click(within(await screen.findByRole("alertdialog", ASK)).getByRole("button", { name: "Kal" }))
      expect(screen.getByLabelText(field)).toHaveValue("deneme")
      await userEvent.click(screen.getByRole("button", { name: "Araç ekle" }))
      await userEvent.click(await screen.findByRole("button", { name: "Sil ve çık" }))
      expect(await screen.findByRole("dialog", { name: "Araç ekle" })).toBeInTheDocument()
    }
  })
})
