/** Kişisel projeler (KPA adım 5b): Tüm projeler ve proje sayfası dört durum, 404 / 403, kısıt 0, sınır dolu, form
 * doğrulaması kurumun sınırından, projede gönderim `project_id` ile, devamda yalnızca `conversation_id`. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { apiError, content, me, PENDING, renderRoute, stubApi, type Routes } from "@/test/app-router"

const MEMBER = me(["conversations.chat.use"])
const PID = "3f1c2b4a-5d6e-4f70-8a91-b2c3d4e5f601"
const PID2 = "3f1c2b4a-5d6e-4f70-8a91-b2c3d4e5f602"
const CID = "7b0e6c1a-2f4d-4a8e-9c3b-5d6e7f809a1b"
const limits = (over: Record<string, number> = {}) => ({
  chat_attachments_per_message: 3,
  voice_call_retention_days: 30,
  projects_per_user: 20,
  project_instructions_chars: 4000,
  ...over,
})
const TENANT = {
  id: "t1",
  name: "Örnek A.Ş.",
  slug: "ornek",
  general_assistant: true,
  question_insights: false,
  limits: limits(),
  timezone: "UTC",
}
const GENERAL = { enabled: true, instructions: "", code_exec: false, file_upload: false, documents: false }
const project = (over: Record<string, unknown> = {}) => ({
  id: PID,
  name: "Çeyrek satış raporu",
  instructions: "Cevaplarını yönetim kurulu diliyle yaz.\nTabloları bölge sırasıyla ver.",
  conversation_count: 1,
  created_at: "2026-12-18T09:00:00Z",
  updated_at: "2026-12-20T09:00:00Z",
  ...over,
})
const SECOND = project({ id: PID2, name: "Tedarikçi sözleşmeleri", instructions: "", conversation_count: 0 })
const CONVERSATION = {
  id: CID,
  title: "Bölge bazında düşüşün nedenleri",
  target_kind: "general",
  target_id: null,
  target_name: "Genel asistan",
  message_count: 2,
  created_at: "2026-12-20T09:00:00Z",
  updated_at: "2026-12-20T09:00:00Z",
  project_id: PID,
}
const DETAIL = {
  conversation: CONVERSATION,
  messages: [
    { role: "user", content: "Düşüş neden?", seq: 1, sources: [], created_at: null },
    { role: "assistant", content: "İki bölgede satış geriledi.", seq: 2, sources: [], created_at: null },
  ],
}

const routes = (over: Routes = {}): Routes => ({
  "/tenants/me": TENANT,
  "/assistants": [],
  "/conversations": [CONVERSATION],
  "/tenants/me/general-assistant": GENERAL,
  "/projects": [project(), SECOND],
  [`/projects/${PID}`]: project(),
  [`/conversations/${CID}`]: DETAIL,
  ...over,
})
const ALL = "/chat?assistant=general&view=projects"
const PAGE = `/chat?assistant=general&project=${PID}`
const composer = () => screen.getByRole("textbox", { name: "Mesajın" })
/** Sahte fetch çağrısının ikinci argümanı (istek ayarı); `stubApi` tipi yalnızca adresi bildirir. */
const initOf = (call: unknown[]): unknown => call[1]
const bodyOf = (fetch: ReturnType<typeof stubApi>, path: string): unknown => {
  const call: unknown[] | undefined = fetch.mock.calls.find(([url]) => String(url).includes(path))
  const init = call && initOf(call)
  return init && typeof init === "object" && "body" in init ? JSON.parse(String(init.body)) : undefined
}
const methods = (fetch: ReturnType<typeof stubApi>) =>
  fetch.mock.calls.map((call: unknown[]) => {
    const init = initOf(call)
    return init && typeof init === "object" && "method" in init ? init.method : "GET"
  })

beforeEach(() => sessionStorage.clear())
afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Tüm projeler › dört durum", () => {
  it("yükleniyor: iskelet", async () => {
    stubApi(routes({ "/projects": PENDING }))
    await renderRoute(ALL, MEMBER)
    const page = await content()
    expect(await page.findByRole("heading", { name: "Projeler" })).toBeInTheDocument()
    expect(page.getByRole("status")).toHaveTextContent("Yükleniyor…")
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi(routes({ "/projects": apiError(500, "internal_error") }))
    await renderRoute(ALL, MEMBER)
    const alert = await screen.findByRole("alert")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("boş: yönlendiren cümle ve ilk proje düğmesi", async () => {
    stubApi(routes({ "/projects": [] }))
    await renderRoute(ALL, MEMBER)
    expect(await screen.findByText(/Henüz projen yok/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "İlk projeni aç" })).toBeEnabled()
  })

  it("dolu: kartlar talimatın ilk satırı ve sohbet sayısıyla; karta basınca proje sayfası", async () => {
    stubApi(routes())
    const { router } = await renderRoute(ALL, MEMBER)
    const card = await screen.findByRole("button", { name: /Çeyrek satış raporu/ })
    expect(card).toHaveTextContent("Cevaplarını yönetim kurulu diliyle yaz.")
    expect(card).toHaveTextContent("1 sohbet")
    expect(screen.getByRole("button", { name: /Tedarikçi sözleşmeleri/ })).toHaveTextContent("Talimat yok")
    expect(screen.getByText("2 / 20 proje")).toBeInTheDocument()
    await userEvent.click(card)
    await waitFor(() => expect(router.state.location.search).toMatchObject({ project: PID }))
  })

  it("sınır dolu: Yeni proje pasif, nedeni yazılı", async () => {
    stubApi(routes({ "/tenants/me": { ...TENANT, limits: limits({ projects_per_user: 2 }) } }))
    await renderRoute(ALL, MEMBER)
    expect(await screen.findByText(/Proje sınırın doldu \(2 \/ 2\)/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Yeni proje" })).toBeDisabled()
  })
})

describe("Proje sayfası › dört durum", () => {
  it("yükleniyor: iskelet, yazma alanı yok", async () => {
    stubApi(routes({ [`/projects/${PID}`]: PENDING }))
    await renderRoute(PAGE, MEMBER)
    const page = await content()
    expect(await page.findByRole("status")).toHaveTextContent("Yükleniyor…")
    expect(screen.queryByRole("textbox", { name: "Mesajın" })).toBeNull()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi(routes({ [`/projects/${PID}`]: apiError(500, "internal_error") }))
    await renderRoute(PAGE, MEMBER)
    const alert = await screen.findByRole("alert")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("boş: talimatsız ve sohbetsiz proje ne yapılacağını söyler", async () => {
    stubApi(
      routes({
        [`/projects/${PID}`]: project({ instructions: "", conversation_count: 0 }),
        "/conversations": [],
      })
    )
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByText(/Bu projede henüz sohbet yok/)).toBeInTheDocument()
    expect(screen.getByText(/Talimat yok\. Bu projedeki her sohbette/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Talimat ekle" })).toBeInTheDocument()
  })

  it("dolu: ad, gizlilik, talimat ve sayaç kurumdan, sohbetler, yazma alanında proje çipi", async () => {
    stubApi(routes({ "/tenants/me": { ...TENANT, limits: limits({ project_instructions_chars: 1500 }) } }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Çeyrek satış raporu" })).toBeInTheDocument()
    expect(screen.getByText("Yalnızca sen görürsün · 1 sohbet")).toBeInTheDocument()
    expect(screen.getByText(/Tabloları bölge sırasıyla ver/)).toBeInTheDocument()
    expect(screen.getByText(/\/ 1\.500 karakter/)).toBeInTheDocument()
    expect(await screen.findByRole("button", { name: /Bölge bazında düşüşün nedenleri/ })).toBeInTheDocument()
    const form = composer().closest("form") ?? document.body
    expect(within(form).getByText("Proje: Çeyrek satış raporu")).toBeInTheDocument()
    expect(within(form).queryByRole("button", { name: "Kiminle konuşacağını seç" })).toBeNull()
  })
})

describe("Proje › 404, 403 ve kısıt 0", () => {
  it("404: varlığı ele vermeyen metin, kurum yöneticisini anar", async () => {
    stubApi(routes({ [`/projects/${PID}`]: apiError(404, "project_not_found") }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Proje bulunamadı" })).toBeInTheDocument()
    expect(screen.getByText(/silinmiş ya da sana ait değil.*kurum yöneticileri de açamaz/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Projelerime dön" })).toBeInTheDocument()
  })

  it("403 projects_disabled: projelerin silinmediğini söyler", async () => {
    stubApi(routes({ [`/projects/${PID}`]: apiError(403, "projects_disabled") }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Projeler kurumunda kapalı" })).toBeInTheDocument()
    expect(screen.getByText(/Projelerin silinmedi/)).toBeInTheDocument()
  })

  it("kısıt 0: panelde Projeler yok, adres 403 ekranı, proje isteği atılmaz", async () => {
    const fetch = stubApi(routes({ "/tenants/me": { ...TENANT, limits: limits({ projects_per_user: 0 }) } }))
    await renderRoute(ALL, MEMBER)
    expect(await screen.findByRole("heading", { name: "Projeler kurumunda kapalı" })).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Geçmiş" }))
    const panel = screen.getByRole("complementary", { name: "Sohbet geçmişi" })
    expect(within(panel).queryByRole("heading", { name: "Projeler" })).toBeNull()
    expect(fetch.mock.calls.some(([url]) => /\/projects(\/|$|\?)/.test(String(url)))).toBe(false)
  })

  it("kısıt 0: eski proje sohbeti talimatsız sürer, şerit söyler, geçmişte proje adı yok", async () => {
    stubApi(routes({ "/tenants/me": { ...TENANT, limits: limits({ projects_per_user: 0 }) } }))
    await renderRoute(`/chat?assistant=general&conversation=${CID}`, MEMBER)
    expect(await screen.findByText(/kurumun projeleri kapattığı için proje talimatı/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Geçmiş" }))
    const panel = screen.getByRole("complementary", { name: "Sohbet geçmişi" })
    expect(
      await within(panel).findByRole("button", { name: "Bölge bazında düşüşün nedenleri,Genel asistan" })
    ).toBeInTheDocument()
  })
})

describe("Proje › kurumda genel sohbet kapalı", () => {
  const ASSISTANT = {
    id: "a1",
    slug: "hukuk",
    name: "Hukuk asistanı",
    description: null,
    avatar: null,
    published_version: 1,
    code_exec: false,
    voice: false,
    example_questions: [],
  }
  const generalOff = (over: Routes = {}) =>
    routes({ "/tenants/me": { ...TENANT, general_assistant: false }, "/assistants": [ASSISTANT], ...over })

  it("proje adresi nedeni genel sohbet olan ekranı gösterir; düğme kurumun asistanına, proje isteği yok", async () => {
    const fetch = stubApi(generalOff())
    const { router } = await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Genel sohbet kurumunda kapalı" })).toBeInTheDocument()
    expect(screen.queryByText("Projeler kurumunda kapalı")).toBeNull()
    expect(fetch.mock.calls.some(([url]) => /\/projects(\/|$|\?)/.test(String(url)))).toBe(false)
    await userEvent.click(screen.getByRole("button", { name: "Sohbete dön" }))
    await waitFor(() => expect(router.state.location.search).toMatchObject({ assistant: "a1" }))
  })

  it("kurumda asistan da yoksa dönüş düğmesi yok (kapalı genel sohbete gönderilmez)", async () => {
    stubApi(generalOff({ "/assistants": [] }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Genel sohbet kurumunda kapalı" })).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Sohbete dön" })).toBeNull()
  })

  it("eski proje sohbetinde 'kurum projeleri kapattı' şeridi yok", async () => {
    stubApi(generalOff())
    await renderRoute(`/chat?assistant=general&conversation=${CID}`, MEMBER)
    await screen.findByRole("textbox", { name: "Mesajın" })
    expect(screen.queryByText(/kurumun projeleri kapattığı için/)).toBeNull()
  })
})

describe("Proje › panel", () => {
  it("geçmiş panelinde Projeler Sohbetler'in üstünde; proje sohbeti proje adıyla", async () => {
    stubApi(routes())
    await renderRoute("/chat?assistant=general", MEMBER)
    await userEvent.click(await screen.findByRole("button", { name: "Geçmiş" }))
    const panel = screen.getByRole("complementary", { name: "Sohbet geçmişi" })
    const projects = await within(panel).findByRole("button", { name: "Tedarikçi sözleşmeleri" })
    expect(within(panel).getByRole("button", { name: "Tüm projeler (2)" })).toBeInTheDocument()
    const chat = await within(panel).findByRole("button", {
      name: "Bölge bazında düşüşün nedenleri,Çeyrek satış raporu",
    })
    expect(projects.compareDocumentPosition(chat) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })
})

describe("Proje › gönderim", () => {
  it("projede yeni sohbet project_id ile gider, conversation_id yok", async () => {
    const fetch = stubApi(routes())
    await renderRoute(PAGE, MEMBER)
    await screen.findByRole("heading", { name: "Çeyrek satış raporu" })
    await userEvent.type(composer(), "Kısa bir durum özeti çıkar")
    await userEvent.click(screen.getByRole("button", { name: "Gönder" }))
    await waitFor(() =>
      expect(bodyOf(fetch, "/chat/stream")).toEqual({ message: "Kısa bir durum özeti çıkar", project_id: PID })
    )
    // İlk iletiyle proje başlığı ve talimat kartı kalkar, yazışma düzenine geçilir
    expect(screen.queryByRole("heading", { name: "Proje talimatı" })).toBeNull()
    expect(screen.getByText("Çeyrek satış raporu projesinde · proje talimatıyla")).toBeInTheDocument()
  })

  it("devamda yalnızca conversation_id gider; konumda proje › sohbet", async () => {
    const fetch = stubApi(routes())
    await renderRoute(`${PAGE}&conversation=${CID}`, MEMBER)
    expect(await screen.findByText("İki bölgede satış geriledi.")).toBeInTheDocument()
    const nav = await screen.findByRole("navigation", { name: "Konum" })
    expect(await within(nav).findByRole("button", { name: "Çeyrek satış raporu" })).toBeInTheDocument()
    await userEvent.type(composer(), "Peki ya üçüncü bölge?")
    await userEvent.click(screen.getByRole("button", { name: "Gönder" }))
    await waitFor(() =>
      expect(bodyOf(fetch, "/chat/stream")).toEqual({ message: "Peki ya üçüncü bölge?", conversation_id: CID })
    )
  })
})

describe("Proje › silme onayı", () => {
  it("sohbet sayısıyla uyarır; vazgeçince bir şey silinmez", async () => {
    const fetch = stubApi(routes({ [`/projects/${PID}`]: project({ conversation_count: 3 }) }))
    await renderRoute(PAGE, MEMBER)
    await userEvent.click(await screen.findByRole("button", { name: "Sil" }))
    const dialog = await screen.findByRole("alertdialog")
    expect(within(dialog).getByText("“Çeyrek satış raporu” silinsin mi?")).toBeInTheDocument()
    expect(within(dialog).getByText(/içindeki 3 sohbet kalıcı olarak silinir/)).toBeInTheDocument()
    expect(within(dialog).getByRole("button", { name: "Projeyi ve 3 sohbeti sil" })).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole("button", { name: "Vazgeç" }))
    expect(methods(fetch)).not.toContain("DELETE")
  })
})
