/** Skill'ler sayfası (SKL): iki bölüm, süzgeç ve adres, kart, önizleme, boş durumlar. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { PlatformSkill, TenantSkill } from "@/features/skills/api"
import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const PAGE = "/skills"
const PLATFORM = "/catalog/skills/platform"
const OWN = "/skills"
const ADMIN = me(["studio.skills.manage"])
const OWN_TITLE = "Kurumunun skill'leri"
const READY_TITLE = "Hazır skill'ler"
/** Izgaranın ilk sayfası (`Browse`). */
const GRID_PAGE = 24

const ready = (name: string, over: Partial<PlatformSkill> = {}): PlatformSkill => ({
  allowed_tools: [],
  body: "Önce statusCategory.",
  category: "Jira",
  description: "Kayıt arar.",
  files: [],
  kind: "task",
  name,
  scripts: [],
  slug: name,
  source: "platform",
  suggested_for: [],
  tool_scope: [],
  version: 1,
  ...over,
})
const own = (title: string, over: Partial<TenantSkill> = {}): TenantSkill => ({
  body: "Fiyatı betikle bul.",
  category: "Satış",
  changed_at: "2026-12-29T08:20:00Z",
  changed_by: null,
  created_at: "2026-12-29T08:20:00Z",
  created_by: null,
  description: "Kurumun kuralı.",
  files: {},
  has_unpublished_changes: false,
  kind: "task",
  published_version: 1,
  slug: title,
  title,
  tool_scope: [],
  ...over,
})

const READY = [
  ready("JQL yazımı", { files: ["ornek.md"] }),
  ready("Adım adım süreç", { category: "Biçim", kind: "format" }),
]
const MINE = [own("Teklif hazırlama", { slug: "teklif" }), own("Kurumsal yazı dili", { category: "", kind: "format" })]

async function open(url = PAGE, platform = READY, tenant = MINE) {
  stubApi({ [PLATFORM]: platform, [OWN]: tenant })
  const view = await renderRoute(url, ADMIN)
  const page = await content()
  await page.findByRole("searchbox")
  return { ...view, page, search: () => view.router.state.location.search }
}
const section = (name: string) => within(screen.getByRole("region", { name }))
const names = (region: string) =>
  section(region)
    .getAllByRole("heading", { level: 3 })
    .map((h) => within(h).getByRole("button").textContent)
const count = (region: string) => section(region).getAllByRole("listitem").length

afterEach(() => {
  vi.unstubAllGlobals()
})

describe("Skill'ler sayfası", () => {
  it("yükleniyor: iskelet", async () => {
    stubApi({ [PLATFORM]: PENDING, [OWN]: PENDING })
    await renderRoute(PAGE, ADMIN)
    expect(await (await content()).findByRole("status")).toBeInTheDocument()
    expect(screen.queryByRole("searchbox")).toBeNull()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ [PLATFORM]: READY, [OWN]: apiError(403, "forbidden") })
    await renderRoute(PAGE, ADMIN)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("izinsiz kullanıcı: kurum yöneticisi yönetir", async () => {
    stubApi({})
    await renderRoute(PAGE, me([]))
    expect(await screen.findByText("Skill'leri kurum yöneticisi yönetir.")).toBeInTheDocument()
    expect(screen.queryByRole("link", { name: "Kendi skill'ini yaz" })).toBeNull()
  })

  it("dolu: parametresiz açılışta önce kurumun, sonra hazır skill'ler; ikisi de ada göre", async () => {
    const { page } = await open()
    expect(page.getAllByRole("heading", { level: 2 }).map((h) => h.textContent)).toEqual([OWN_TITLE, READY_TITLE])
    expect(names(OWN_TITLE)).toEqual(["Kurumsal yazı dili", "Teklif hazırlama"])
    expect(names(READY_TITLE)).toEqual(["Adım adım süreç", "JQL yazımı"])
    expect(page.getAllByRole("tab").map((x) => x.textContent)).toEqual(["Hepsi 4", "Kurumun 2", "Platform 2"])
    expect(page.getByRole("tab", { name: "Hepsi 4" })).toHaveAttribute("aria-selected", "true")
    // Kategori boşsa ya da türle aynıysa yalnız tür
    expect(section(READY_TITLE).getByText("Biçim")).toBeInTheDocument()
    expect(section(READY_TITLE).getByText("Jira · Görev")).toBeInTheDocument()
    expect(section(OWN_TITLE).getByText("Biçim")).toBeInTheDocument()
  })

  it("arama iki bölümde birden bulur, odak kutuda kalır; sonucu olmayan bölüm gizlenir", async () => {
    const { page, search } = await open(PAGE, READY, [...MINE, own("Kayıt kuralı", { description: "JQL örneği." })])
    const box = page.getByRole("searchbox", { name: "Skill'lerde ara" })
    await userEvent.type(box, "jql")
    await waitFor(() => expect(names(OWN_TITLE)).toEqual(["Kayıt kuralı"]))
    expect(names(READY_TITLE)).toEqual(["JQL yazımı"])
    expect(page.getByText("2 sonuç")).toBeInTheDocument()
    expect(box).toHaveFocus()
    await userEvent.type(box, " yazımı")
    await waitFor(() => expect(screen.queryByRole("region", { name: OWN_TITLE })).toBeNull())
    expect(names(READY_TITLE)).toEqual(["JQL yazımı"])
    expect(search()).toEqual({ q: "jql yazımı" })
  })

  it("kategori ve tür birlikte süzer, sayılar seçili kaynağa göre", async () => {
    const { page, search } = await open()
    const category = page.getByRole("combobox", { name: "Kategori" })
    const options = () => within(category).getAllByRole("option")
    expect(options().map((o) => o.textContent)).toEqual(["Bütün kategoriler", "Biçim (1)", "Jira (1)", "Satış (1)"])
    await userEvent.selectOptions(page.getByRole("combobox", { name: "Tür" }), "Biçim")
    await waitFor(() => expect(names(OWN_TITLE)).toEqual(["Kurumsal yazı dili"]))
    await userEvent.selectOptions(category, "Biçim")
    await waitFor(() => expect(screen.queryByRole("region", { name: OWN_TITLE })).toBeNull())
    expect(names(READY_TITLE)).toEqual(["Adım adım süreç"])
    expect(search()).toEqual({ kind: "format", category: "Biçim" })
  })

  it("kaynak adreste: platform ve org yazılır, all yazılmaz; değişince kategori sıfırlanır", async () => {
    const { page, search } = await open(`${PAGE}?category=Jira`)
    await userEvent.click(page.getByRole("tab", { name: "Platform 2" }))
    await waitFor(() => expect(search()).toEqual({ source: "platform" }))
    expect(screen.queryByRole("region", { name: OWN_TITLE })).toBeNull()
    expect(count(READY_TITLE)).toBe(2)
    await userEvent.click(page.getByRole("tab", { name: "Kurumun 2" }))
    await waitFor(() => expect(search()).toEqual({ source: "org" }))
    expect(screen.queryByRole("region", { name: READY_TITLE })).toBeNull()
    await userEvent.click(page.getByRole("tab", { name: "Hepsi 4" }))
    await waitFor(() => expect(search()).toEqual({}))
  })

  it.each([
    ["?tab=org", "Kurumun 2"],
    ["?tab=platform", "Platform 2"],
    ["?source=org", "Kurumun 2"],
    ["?source=all", "Hepsi 4"],
  ])("eski ve yeni bağlantı %s → %s", async (query, tab) => {
    const { page } = await open(PAGE + query)
    expect(page.getByRole("tab", { name: tab })).toHaveAttribute("aria-selected", "true")
  })

  it("adresteki kategori listede yoksa da seçenek olarak görünür", async () => {
    const { page } = await open(`${PAGE}?source=org&category=Jira`)
    const category = page.getByRole("combobox", { name: "Kategori" })
    expect(category).toHaveDisplayValue("Jira (0)")
    expect(page.getByText("Bu aramayla eşleşen skill yok")).toBeInTheDocument()
  })

  it("Düzenle bağlantısı önizleme açmaz, başlık açar; hazır kartta Düzenle yok", async () => {
    const { router } = await open()
    const edit = section(OWN_TITLE).getByRole("link", { name: "Teklif hazırlama: düzenle" })
    expect(edit).toHaveAttribute("href", "/skills/teklif")
    expect(section(READY_TITLE).queryByRole("link")).toBeNull()

    const title = section(OWN_TITLE).getByRole("button", { name: "Teklif hazırlama" })
    expect(title).toHaveAttribute("aria-haspopup", "dialog")
    await userEvent.click(title)
    const dialog = await screen.findByRole("dialog", { name: "Teklif hazırlama" })
    expect(within(dialog).getByRole("link", { name: "Düzenle" })).toHaveAttribute("href", "/skills/teklif")
    expect(within(dialog).getByText("teklif")).toBeInTheDocument() // kısa ad
    await userEvent.keyboard("{Escape}")
    await waitFor(() => expect(title).toHaveFocus())

    await userEvent.click(section(OWN_TITLE).getByRole("link", { name: "Teklif hazırlama: düzenle" }))
    await waitFor(() => expect(router.state.location.pathname).toBe("/skills/teklif"))
    expect(screen.queryByRole("dialog")).toBeNull()
  })

  it("hazır skill önizlemesi: dosyalar ve önerilen bağlantılar kalır, Düzenle yok", async () => {
    await open(PAGE, [ready("JQL yazımı", { files: ["ornek.md"], suggested_for: ["Atlassian Cloud"], version: 4 })])
    expect(section(READY_TITLE).getByText("1 dosya")).toBeInTheDocument()
    await userEvent.click(section(READY_TITLE).getByRole("button", { name: "JQL yazımı" }))
    const dialog = within(await screen.findByRole("dialog", { name: "JQL yazımı" }))
    expect(dialog.getByText("ornek.md")).toBeInTheDocument()
    expect(dialog.getByText("Atlassian Cloud")).toBeInTheDocument()
    expect(dialog.getByText("v4")).toBeInTheDocument()
    expect(dialog.queryByRole("link", { name: "Düzenle" })).toBeNull()
  })

  it.each([
    ["Yayınlanmadı", { published_version: null, has_unpublished_changes: true }],
    ["v2 · değişiklik var", { published_version: 2, has_unpublished_changes: true }],
    ["Yayında: v3", { published_version: 3 }],
  ])("yayın durumu: %s", async (label, over) => {
    await open(PAGE, READY, [own("Teklif", over)])
    expect(section(OWN_TITLE).getByText(label)).toBeInTheDocument()
  })

  it("boş: kurumun skill'i yokken açıklama ve düğme, altında hazır skill'ler; Platform'da kutu yok", async () => {
    const { page } = await open(PAGE, READY, [])
    expect(page.getByText("Kurumunun henüz skill'i yok")).toBeInTheDocument()
    expect(page.getAllByRole("link", { name: "Kendi skill'ini yaz" })).toHaveLength(2)
    expect(count(READY_TITLE)).toBe(2)
    await userEvent.click(page.getByRole("tab", { name: "Platform 2" }))
    await waitFor(() => expect(page.queryByText("Kurumunun henüz skill'i yok")).toBeNull())
  })

  it("eşleşme yok: Süzgeci temizle arama, tür ve kategoriyi siler, kaynağa dokunmaz; odak aramaya döner", async () => {
    const { page, search } = await open(`${PAGE}?source=org&q=yok&kind=task&category=Jira`, READY, [])
    expect(page.queryByText("Kurumunun henüz skill'i yok")).toBeNull()
    await userEvent.click(page.getByRole("button", { name: "Süzgeci temizle" }))
    await waitFor(() => expect(search()).toEqual({ source: "org" }))
    expect(page.getByRole("searchbox")).toHaveFocus()
    expect(page.getByText("Kurumunun henüz skill'i yok")).toBeInTheDocument()
  })

  it("daha fazla göster: öteki bölümü büyütmez, arama değişince başa döner", async () => {
    const many = Array.from({ length: GRID_PAGE + 2 }, (_, i) => i)
    const { page } = await open(
      PAGE,
      many.map((i) => ready(`Hazır ${i}`)),
      many.map((i) => own(`Bizim ${i}`))
    )
    await userEvent.click(section(OWN_TITLE).getByRole("button", { name: "Daha fazla göster (2)" }))
    expect(count(OWN_TITLE)).toBe(GRID_PAGE + 2)
    expect(count(READY_TITLE)).toBe(GRID_PAGE)
    await userEvent.type(page.getByRole("searchbox"), "i")
    await waitFor(() => expect(count(OWN_TITLE)).toBe(GRID_PAGE))
    expect(page.getByRole("searchbox")).toHaveFocus()
  })
})
