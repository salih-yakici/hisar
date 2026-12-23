/** Sohbet ekranı düzeni (GSA Kabul 1–2, K1): dört durum, ortada yazma alanı → altta, katlanır geçmiş paneli. */
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { apiError, content, me, PENDING, renderRoute, stubApi, type Routes } from "@/test/app-router"

const PAGE = "/chat?assistant=general"
const MEMBER = me(["conversations.chat.use"])
const TENANT = {
  id: "t1",
  name: "Örnek A.Ş.",
  slug: "ornek",
  general_assistant: true,
  question_insights: false,
  limits: { chat_attachments_per_message: 3, voice_call_retention_days: 30 },
  timezone: "UTC",
}
const GENERAL = {
  enabled: true,
  instructions: "",
  changed_by: null,
  changed_at: null,
  code_exec: false,
  file_upload: false,
  documents: false,
  user_memory: true,
  web_search: false,
}
const CONV_ID = "7b0e6c1a-2f4d-4a8e-9c3b-5d6e7f809a1b"
const CONVERSATION = {
  id: CONV_ID,
  title: "Yıllık izin ve devir",
  target_kind: "general",
  target_id: null,
  target_name: "Genel asistan",
  message_count: 2,
  created_at: "2026-12-20T09:00:00Z",
  updated_at: "2026-12-20T09:00:00Z",
}
const DETAIL = {
  conversation: CONVERSATION,
  messages: [
    { role: "user", content: "Yıllık izin kaç gün?", seq: 1, sources: [], created_at: null },
    { role: "assistant", content: "Kıdeme göre 14 ile 26 gün.", seq: 2, sources: [], created_at: null },
  ],
}

const routes = (over: Routes = {}): Routes => ({
  "/tenants/me": TENANT,
  "/assistants": [],
  "/conversations": [],
  "/tenants/me/general-assistant": GENERAL,
  ...over,
})
const WELCOME = "Merhaba, bugün ne yapalım?"
const OPEN_CONV = "Yıllık izin ve devir,Genel asistan"
const composer = () => screen.getByRole("textbox", { name: "Mesajın" })
const formOf = (el: HTMLElement) => el.closest("form")
const before = (a: Node, b: Node) => (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0

beforeEach(() => sessionStorage.clear())
afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Sohbet › dört durum", () => {
  it("yükleniyor: iskelet, yazma alanı yok", async () => {
    stubApi(routes({ "/tenants/me": PENDING }))
    await renderRoute(PAGE, MEMBER)
    const page = await content()
    expect(await page.findByRole("status")).toHaveTextContent("Yükleniyor…")
    expect(screen.queryByRole("textbox", { name: "Mesajın" })).toBeNull()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi(routes({ "/tenants/me": apiError(403, "forbidden") }))
    await renderRoute(PAGE, MEMBER)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("boş: kullanılabilir asistan yoksa yönlendiren cümle", async () => {
    stubApi(routes({ "/tenants/me": { ...TENANT, general_assistant: false } }))
    await renderRoute("/chat", MEMBER)
    expect(await screen.findByText(/Kurumunda şu an kullanılabilir bir asistan yok/)).toBeInTheDocument()
  })

  it("dolu: geçmişten açılan konuşma yazışmayla ve başlığıyla", async () => {
    stubApi(routes({ "/conversations": [CONVERSATION], [`/conversations/${CONV_ID}`]: DETAIL }))
    await renderRoute(`${PAGE}&conversation=${CONV_ID}`, MEMBER)
    expect(await screen.findByText("Kıdeme göre 14 ile 26 gün.")).toBeInTheDocument()
    expect(await screen.findByText("Yıllık izin ve devir")).toBeInTheDocument()
  })
})

describe("Sohbet › yazma alanının yeri", () => {
  it("boşta karşılama, yazma alanı ve örnekler ortada; ilk iletiden sonra yazma alanı altta", async () => {
    stubApi(routes())
    await renderRoute(PAGE, MEMBER)
    const welcome = await screen.findByRole("heading", { name: WELCOME })
    const form = formOf(composer())
    expect(form).toHaveAttribute("data-position", "center")
    const example = screen.getByRole("button", { name: "Toplantı notlarımı maddeler hâlinde özetle" })
    expect(before(welcome, composer())).toBe(true)
    expect(before(composer(), example)).toBe(true)
    // "Kiminle" seçimi yazma alanının alt çubuğunda
    expect(within(form ?? document.body).getByRole("button", { name: "Kiminle konuşacağını seç" })).toHaveTextContent(
      "Genel asistan"
    )

    await userEvent.click(example)
    const list = await screen.findByRole("list", { name: "Sohbet" })
    expect(screen.queryByRole("heading", { name: WELCOME })).toBeNull()
    expect(formOf(composer())).toHaveAttribute("data-position", "bottom")
    expect(before(list, composer())).toBe(true)
  })

  it("kayıtlı konuşma açılınca yazma alanı altta", async () => {
    stubApi(routes({ "/conversations": [CONVERSATION], [`/conversations/${CONV_ID}`]: DETAIL }))
    await renderRoute(`${PAGE}&conversation=${CONV_ID}`, MEMBER)
    await screen.findByText("Kıdeme göre 14 ile 26 gün.")
    expect(formOf(composer())).toHaveAttribute("data-position", "bottom")
    expect(screen.queryByRole("heading", { name: WELCOME })).toBeNull()
  })
})

describe("Sohbet › geçmiş paneli", () => {
  it("kapalı başlar; düğmeyle açılır ve kapanır, odak açma düğmesine döner", async () => {
    stubApi(routes({ "/conversations": [CONVERSATION] }))
    await renderRoute(PAGE, MEMBER)
    const open = await screen.findByRole("button", { name: "Geçmiş" })
    expect(open).toHaveAttribute("aria-expanded", "false")
    expect(open).not.toHaveAttribute("aria-controls") // panel kapalıyken sayfada yok
    expect(screen.queryByRole("complementary", { name: "Sohbet geçmişi" })).toBeNull()

    await userEvent.click(open)
    const panel = screen.getByRole("complementary", { name: "Sohbet geçmişi" })
    expect(within(panel).getByRole("button", { name: OPEN_CONV })).toBeInTheDocument()
    const close = within(panel).getByRole("button", { name: "Geçmişi kapat" })
    expect(close).toHaveAttribute("aria-expanded", "true")
    expect(close).toHaveAttribute("aria-controls", panel.id)

    await userEvent.click(close)
    expect(screen.queryByRole("complementary", { name: "Sohbet geçmişi" })).toBeNull()
    await waitFor(() => expect(screen.getByRole("button", { name: "Geçmiş" })).toHaveFocus())
  })

  it("açık / kapalı durumu sekmede hatırlanır (K1)", async () => {
    stubApi(routes())
    await renderRoute(PAGE, MEMBER)
    await userEvent.click(await screen.findByRole("button", { name: "Geçmiş" }))
    expect(screen.getByRole("complementary", { name: "Sohbet geçmişi" })).toBeInTheDocument()
    cleanup()

    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("complementary", { name: "Sohbet geçmişi" })).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Geçmiş" })).toBeNull()
  })

  it("panelde geçmişin boş durumu ve hatası", async () => {
    stubApi(routes({ "/conversations": apiError(500, "internal") }))
    await renderRoute(PAGE, MEMBER)
    await userEvent.click(await screen.findByRole("button", { name: "Geçmiş" }))
    const panel = screen.getByRole("complementary", { name: "Sohbet geçmişi" })
    expect(await within(panel).findByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
    cleanup()

    stubApi(routes())
    await renderRoute(PAGE, MEMBER)
    const again = await screen.findByRole("complementary", { name: "Sohbet geçmişi" })
    expect(await within(again).findByText(/Henüz sohbetin yok/)).toBeInTheDocument()
  })

  it("mobil çekmece: düğme adlı, açılınca yeni sohbet ve geçmiş", async () => {
    stubApi(routes({ "/conversations": [CONVERSATION] }))
    await renderRoute(PAGE, MEMBER)
    const trigger = await screen.findByRole("button", { name: "Geçmişi aç" })
    expect(trigger).toHaveAttribute("aria-expanded", "false")
    await userEvent.click(trigger)
    const drawer = await screen.findByRole("dialog", { name: "Sohbetler" })
    expect(within(drawer).getByRole("button", { name: "Yeni sohbet" })).toBeInTheDocument()
    expect(within(drawer).getByRole("button", { name: OPEN_CONV })).toBeInTheDocument()
  })
})

/** Başlıktaki "Yeni sohbet" (SBN Kabul 3). Dar ekrandaki "+" de aynı adlı ve jsdom CSS uygulamaz: metinli düğme, panel
 * dışında. */
const headerNew = () =>
  screen
    .getAllByRole("button", { name: "Yeni sohbet" })
    .filter((b) => b.textContent?.trim() === "Yeni sohbet" && !b.closest("aside"))

describe("Sohbet › başlıkta Yeni sohbet", () => {
  it("panel kapalıyken Geçmiş'in yanında, boş sohbette pasif; panel açıkken başlıkta yok, panelde var", async () => {
    stubApi(routes())
    await renderRoute(PAGE, MEMBER)
    const history = await screen.findByRole("button", { name: "Geçmiş" })
    expect(headerNew()).toHaveLength(1)
    expect(headerNew()[0]).toBeDisabled()
    expect(history.nextElementSibling).toBe(headerNew()[0])

    await userEvent.click(history)
    const panel = screen.getByRole("complementary", { name: "Sohbet geçmişi" })
    expect(within(panel).getByRole("button", { name: "Yeni sohbet" })).toBeEnabled()
    expect(headerNew()).toHaveLength(0)
  })

  it("açık sohbetten boş sohbete götürür; yazma kutusunda Yeni sohbet yok", async () => {
    stubApi(routes({ "/conversations": [CONVERSATION], [`/conversations/${CONV_ID}`]: DETAIL }))
    const { router } = await renderRoute(`${PAGE}&conversation=${CONV_ID}`, MEMBER)
    await screen.findByText("Kıdeme göre 14 ile 26 gün.")
    const form = formOf(composer())
    expect(form).not.toBeNull()
    if (form) expect(within(form).queryByRole("button", { name: "Yeni sohbet" })).toBeNull()

    await userEvent.click(headerNew()[0])
    await waitFor(() => expect(router.state.location.search).toEqual({ assistant: "general" }))
    expect(await screen.findByRole("heading", { name: WELCOME })).toBeInTheDocument()
  })

  it("projedeki sohbette aynı projede yeni sohbet açar", async () => {
    const PID = "3f1c2b4a-5d6e-4f70-8a91-b2c3d4e5f601"
    const PROJECT = {
      id: PID,
      name: "Çeyrek satış raporu",
      instructions: "",
      conversation_count: 1,
      created_at: "2026-12-18T09:00:00Z",
      updated_at: "2026-12-20T09:00:00Z",
    }
    const inProject = { ...CONVERSATION, project_id: PID }
    stubApi(
      routes({
        "/tenants/me": { ...TENANT, limits: { ...TENANT.limits, projects_per_user: 20 } },
        "/conversations": [inProject],
        [`/conversations/${CONV_ID}`]: { ...DETAIL, conversation: inProject },
        "/projects": [PROJECT],
        [`/projects/${PID}`]: PROJECT,
      })
    )
    const { router } = await renderRoute(`${PAGE}&project=${PID}&conversation=${CONV_ID}`, MEMBER)
    await screen.findByText("Kıdeme göre 14 ile 26 gün.")
    await userEvent.click(headerNew()[0])
    await waitFor(() => expect(router.state.location.search).toEqual({ assistant: "general", project: PID }))
  })
})

describe("Sohbet › uzun ileti sınırı kurumdan (GSA Kabul 6)", () => {
  it("kurumun sınırı (10.000) uygulanır: aşınca uyarı ve Gönder kapalı", async () => {
    stubApi(routes({ "/tenants/me": { ...TENANT, limits: { ...TENANT.limits, chat_message_max_chars: 10000 } } }))
    await renderRoute(PAGE, MEMBER)
    await screen.findByRole("heading", { name: WELCOME })
    fireEvent.change(composer(), { target: { value: "a".repeat(10001) } })
    expect(await screen.findByText("1 karakter fazla")).toBeInTheDocument()
    expect(screen.getByRole("alert")).toHaveTextContent("İleti en çok 10.000 karakter olabilir.")
    expect(screen.getByRole("button", { name: "Gönder" })).toBeDisabled()
  })
})
