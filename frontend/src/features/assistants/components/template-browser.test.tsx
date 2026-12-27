import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { McpCard } from "@/lib/mcp-connections/types"
import type { Template } from "@/features/assistants/types"
import { PENDING, apiError, content, me, renderRoute, stubApi } from "@/test/app-router"

const CATALOG = "/assistants/catalog"
const ADMIN = me(["studio.assistants.manage"])
const MEMBER = me([], { role: "member" })

const DEFINITION: Template["definition"] = {
  api_write: "off",
  assistant_memory: false,
  browser: true,
  browser_read_only: true,
  code_exec: true,
  code_network: false,
  max_tool_calls: 30,
  mcp_write: false,
  model: "strong",
  output_format: "markdown",
  plan_approval: false,
  retrieval_mode: "auto",
  stream: true,
  subtasks: true,
  system_prompt: "Zafiyet analistisin.",
  task_memory: true,
  temperature: 0.1,
  tools: ["search_documents"],
  user_memory: false,
  skills: [
    "bulletin-reading",
    "vulnerability-impact-analysis",
    "change-request",
    "pdf-report",
    "jira-issue-management",
  ],
}

const tpl = (over: Partial<Template>): Template => ({
  category: "Güvenlik",
  definition: DEFINITION,
  description: "Yeni bir güvenlik bülteninin sizi gerçekten etkileyip etkilemediğini bulur.",
  document_types: ["Varlık envanteri", "Yama politikası"],
  evaluation: null,
  example_questions: [],
  name: "Zafiyet etki analizi",
  slug: "vulnerability-impact-analysis",
  task_prompt: "",
  verified: false,
  version: 3,
  ...over,
})

const QUESTIONS = ["Bülten bizi etkiliyor mu?", "Kritik bülten var mı?", "Talep hazırla.", "Rapor yaz.", "Jira'ya aç."]
const VULN = tpl({
  listed: true,
  example_questions: QUESTIONS,
  data_note: "Yedekleri sohbete ekleyebilirsin.",
  how_it_works: [
    { text: "Bülteni okur", note: "", optional: false },
    { text: "İstersen Jira'da kayıt açar", note: "Onayınla", optional: true },
  ],
})
const HIDDEN = tpl({
  listed: false,
  slug: "hr-policy",
  name: "İK politika asistanı",
  category: "İnsan kaynakları",
  definition: { ...DEFINITION, skills: [], browser: false, code_exec: false },
})
// Operatörün yayımladığı şablon (SK): `listed` taşımaz, vitrinde görünür ve "Yeni" rozetini alır
const OPERATOR = tpl({
  slug: "ops-legal",
  name: "Sözleşme inceleme",
  category: "Hukuk",
  published_at: new Date().toISOString(),
  definition: { ...DEFINITION, skills: [] },
})
const JIRA = { name: "Jira", vendor: "Atlassian", skills: ["jira-issue-management"] } as Partial<McpCard>
const SKILLS = [{ slug: "bulletin-reading", name: "Bülten okuma" }]

const ok = (templates: Template[]) => ({
  "/catalog/assistants": templates,
  "/mcp/catalog": [JIRA],
  "/catalog/skills": SKILLS,
  "/mcp/connections": [],
})

afterEach(() => {
  vi.unstubAllGlobals()
  sessionStorage.clear()
})

describe("Katalog › dört durum", () => {
  it("yükleniyor: iskelet", async () => {
    stubApi({ "/catalog/assistants": PENDING })
    await renderRoute(CATALOG, ADMIN)
    expect((await content()).getByRole("status")).toHaveTextContent("Yükleniyor…")
  })

  it("boş: vitrinde şablon yoksa yönlendiren boş durum", async () => {
    stubApi(ok([HIDDEN]))
    await renderRoute(CATALOG, ADMIN)
    expect(await screen.findByText("Katalogda henüz hazır asistan yok.")).toBeInTheDocument()
    expect(screen.getByRole("link", { name: /Sıfırdan asistan oluştur/ })).toBeInTheDocument()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ "/catalog/assistants": apiError(403, "forbidden") })
    await renderRoute(CATALOG, ADMIN)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("dolu: yalnızca vitrindeki şablon ve Yakında kartı; araç çubuğu yok", async () => {
    stubApi(ok([VULN, HIDDEN]))
    await renderRoute(CATALOG, ADMIN)
    const list = await screen.findByRole("list", { name: "Hazır asistanlar" })
    const cells = within(list).getAllByRole("listitem")
    expect(cells).toHaveLength(2)
    expect(cells[0]).toHaveTextContent("Zafiyet etki analizi")
    expect(cells[1]).toHaveTextContent("Yakında")
    expect(within(list).queryByText("İK politika asistanı")).toBeNull()
    expect(screen.queryByRole("searchbox")).toBeNull()
  })
})

describe("Katalog › kart", () => {
  it("rozet, en çok 4 yetenek çipi ve +N, hazırlık ipucu; resim yok", async () => {
    stubApi(ok([VULN, OPERATOR]))
    await renderRoute(CATALOG, ADMIN)
    const card = await screen.findByRole("button", { name: /Zafiyet etki analizi/ })
    expect(card).toHaveTextContent("Önizleme")
    await waitFor(() => expect(card).toHaveTextContent("Bülten okuma")) // skill adı /catalog/skills'ten
    expect(card).toHaveTextContent("+1")
    expect(card).not.toHaveTextContent("jira-issue-management")
    await waitFor(() => expect(card).toHaveTextContent("Önerilen bağlantı: Jira"))
    expect(card.querySelector("svg[viewBox='0 0 100 100'], img")).toBeNull()
    const operator = screen.getByRole("button", { name: /Sözleşme inceleme/ })
    expect(operator).toHaveTextContent("Yeni")
    expect(operator).toHaveTextContent("Bağlantı gerekmez")
  })

  it("6'dan çok şablonda arama ve kategori çipleri; kategori süzer", async () => {
    const many = Array.from({ length: 6 }, (_, i) =>
      tpl({ slug: `t${i}`, name: `Şablon ${i}`, category: i < 3 ? "Hukuk" : "Finans" })
    )
    stubApi(ok([VULN, ...many]))
    await renderRoute(CATALOG, ADMIN)
    const user = userEvent.setup()
    expect(await screen.findByRole("searchbox", { name: "Şablonlarda ara" })).toBeInTheDocument()
    await user.click(screen.getByRole("radio", { name: /Hukuk/ }))
    const list = screen.getByRole("list", { name: "Hazır asistanlar" })
    expect(within(list).getAllByRole("button")).toHaveLength(3)
    expect(within(list).queryByText("Zafiyet etki analizi")).toBeNull()
  })

  it("6 şablonda araç çubuğu yok", async () => {
    const six = Array.from({ length: 6 }, (_, i) => tpl({ slug: `t${i}`, name: `Şablon ${i}` }))
    stubApi(ok(six))
    await renderRoute(CATALOG, ADMIN)
    expect(await screen.findByRole("button", { name: /Şablon 5/ })).toBeInTheDocument()
    expect(screen.queryByRole("searchbox")).toBeNull()
  })
})

describe("Katalog › ayrıntı paneli", () => {
  it("bütün içerik, yöneticide iki eylem; Esc kapatır ve odak karta döner", async () => {
    stubApi(ok([VULN]))
    await renderRoute(CATALOG, ADMIN)
    const user = userEvent.setup()
    const card = await screen.findByRole("button", { name: /Zafiyet etki analizi/ })
    await user.click(card)
    const panel = await screen.findByRole("dialog", { name: "Zafiyet etki analizi" })
    expect(within(panel).getByRole("heading", { name: "Nasıl çalışır" })).toBeInTheDocument()
    expect(within(panel).getByText("(isteğe bağlı)")).toBeInTheDocument()
    expect(within(panel).getByText("Yedekleri sohbete ekleyebilirsin.")).toBeInTheDocument()
    for (const q of QUESTIONS) expect(within(panel).getByText(`“${q}”`)).toBeInTheDocument()
    expect(within(panel).getByRole("region", { name: "Hazırlık" })).toHaveTextContent("Kurumunda hazırlık")
    expect(within(panel).getByRole("button", { name: /şablonuyla başla/ })).toBeInTheDocument()
    expect(within(panel).getByRole("link", { name: /adım adım özelleştir/ })).toHaveAttribute(
      "href",
      "/assistants/new?template=vulnerability-impact-analysis"
    )
    await user.keyboard("{Escape}")
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
    await waitFor(() => expect(card).toHaveFocus())
  })

  it("Bu şablonla başla: pencerede ad ver, oluştur → şablondan POST /assistants ve asistan sayfasına geçiş", async () => {
    const fetch = stubApi({
      ...ok([VULN]),
      "/collections": [],
      "/assistants": { id: "a1", name: "Zafiyet ekibi" },
      "/assistants/a1": PENDING,
    })
    const { router } = await renderRoute(CATALOG, ADMIN)
    const user = userEvent.setup()
    await user.click(await screen.findByRole("button", { name: /Zafiyet etki analizi/ }))
    const panel = await screen.findByRole("dialog", { name: "Zafiyet etki analizi" })
    await user.click(within(panel).getByRole("button", { name: /şablonuyla başla/ }))
    const name = await screen.findByLabelText("Asistanın adı")
    await user.clear(name)
    await user.type(name, "Zafiyet ekibi")
    await user.click(screen.getByRole("button", { name: "Asistanı oluştur" }))
    await waitFor(() => expect(router.state.location.pathname).toBe("/assistants/a1"))
    // Sahte fetch yalnızca adresi tipler; ikinci argüman api-client'ın RequestInit'i
    const calls: unknown[][] = fetch.mock.calls
    const init = (c: unknown[]): RequestInit => (typeof c[1] === "object" && c[1] !== null ? c[1] : {})
    const post = calls.find((c) => init(c).method === "POST")
    expect(post && String(post[0])).toMatch(/\/assistants$/)
    expect(JSON.parse(String(post && init(post).body))).toMatchObject({
      template_slug: "vulnerability-impact-analysis",
      name: "Zafiyet ekibi",
      collection_ids: [],
    })
  })

  it("üye eylem görmez: yönetici oluşturur metni", async () => {
    stubApi(ok([VULN]))
    await renderRoute(CATALOG, MEMBER)
    const user = userEvent.setup()
    await user.click(await screen.findByRole("button", { name: /Zafiyet etki analizi/ }))
    const panel = await screen.findByRole("dialog")
    expect(within(panel).getByText("Asistanı kurum yöneticisi oluşturur.")).toBeInTheDocument()
    expect(within(panel).queryByRole("button", { name: /başla/ })).toBeNull()
    expect(within(panel).queryByRole("region", { name: "Hazırlık" })).toBeNull()
  })
})

describe("Yeni asistan › tek başlangıç ekranı", () => {
  it("Sıfırdan başla ve hazır asistanlar aynı ekranda; panelde tek eylem şablonla sihirbazı açar", async () => {
    stubApi(ok([VULN, HIDDEN]))
    const { router } = await renderRoute("/assistants/new", ADMIN)
    const user = userEvent.setup()
    expect(await screen.findByRole("button", { name: /Sıfırdan başla/ })).toBeInTheDocument()
    expect(screen.getByRole("heading", { name: "Hazır asistanla başla" })).toBeInTheDocument()
    const list = await screen.findByRole("list", { name: "Hazır asistanlar" })
    expect(within(list).queryByText("İK politika asistanı")).toBeNull()
    await user.click(within(list).getByRole("button", { name: /Zafiyet etki analizi/ }))
    const panel = await screen.findByRole("dialog", { name: "Zafiyet etki analizi" })
    const actions = within(panel)
      .getAllByRole("button")
      .filter((b) => b.textContent !== "Kapat")
    expect(actions.map((b) => b.textContent?.trim())).toEqual(["Bu şablonla devam et"])
    await user.click(actions[0])
    await waitFor(() => expect(router.state.location.search).toEqual({ template: "vulnerability-impact-analysis" }))
  })

  it("Sıfırdan başla boş sihirbazı açar", async () => {
    stubApi(ok([VULN]))
    const { router } = await renderRoute("/assistants/new", ADMIN)
    await userEvent.setup().click(await screen.findByRole("button", { name: /Sıfırdan başla/ }))
    await waitFor(() => expect(router.state.location.search).toEqual({ from: "blank" }))
  })

  it("eski ?from=template bağlantısı aynı tek ekrana düşer", async () => {
    stubApi(ok([VULN]))
    await renderRoute("/assistants/new?from=template", ADMIN)
    expect(await screen.findByRole("heading", { name: "Hazır asistanla başla" })).toBeInTheDocument()
    expect(screen.getByRole("button", { name: /Sıfırdan başla/ })).toBeInTheDocument()
  })

  it("gizli şablonun derin bağlantısı (?template=) sihirbazı açar", async () => {
    stubApi(ok([VULN, HIDDEN]))
    await renderRoute("/assistants/new?template=hr-policy", ADMIN)
    expect(await screen.findByRole("heading", { name: "Temel bilgiler" })).toBeInTheDocument()
    expect(screen.queryByRole("heading", { name: "Hazır asistanla başla" })).toBeNull()
  })
})
