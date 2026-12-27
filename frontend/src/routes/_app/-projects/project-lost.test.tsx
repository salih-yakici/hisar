/** Paylaşılan projede sohbet ve erişimin kalkması (PPY Kabul 5): görüntüleyenin sohbeti, sohbetin notu, cevap sürerken
 * kalkan erişim ve silinen proje. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { apiError, renderRoute, stubApi, type Routes } from "@/test/app-router"
import { CID, CONVERSATION, DETAIL, limits, LOST, MEMBER, PID, project, routes, TENANT } from "./projects.fixture"

const PAGE = `/projects/${PID}`
const GENERAL_CHAT = "/chat?assistant=general"
const NAME = "Çeyrek satış raporu"
const NOTE = /projeye artık erişimin yok/
const VIEWED = project({ access: "view", owner_email: "can.yildiz@ornek.com", can_leave: true, conversation_count: 0 })
const composer = () => screen.getByRole("textbox", { name: "Mesajın" })
const ask = async (text: string) => {
  await userEvent.type(composer(), text)
  await userEvent.click(screen.getByRole("button", { name: "Gönder" }))
}

/** Okumalar `reads`'ten; sohbet akışı testin elinde: `emit` olay gönderir, `sent` gövdeyi verir. */
function stubStream(reads: Routes) {
  const fetch = stubApi(reads)
  const read = fetch.getMockImplementation()
  let sse: ReadableStreamDefaultController<Uint8Array> | undefined
  const bodies: unknown[] = []
  vi.stubGlobal("fetch", (url: string, init?: RequestInit) => {
    if (!url.includes("/chat/stream")) return read?.(url)
    bodies.push(JSON.parse(String(init?.body)))
    return Promise.resolve(new Response(new ReadableStream<Uint8Array>({ start: (c) => void (sse = c) })))
  })
  return {
    sent: async () => (await waitFor(() => expect(sse).toBeDefined()), bodies[0]),
    emit: (event: object) => sse?.enqueue(new TextEncoder().encode(`data: ${JSON.stringify(event)}\n\n`)),
  }
}

beforeEach(() => sessionStorage.clear())
afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Paylaşılan proje › sohbet", () => {
  it("görüntüleyen projede sohbet açar: project_id gider, cevap projede kalır, not yok", async () => {
    let saved = false
    const chat = stubStream(routes({ [PAGE]: VIEWED, "/conversations": () => (saved ? [CONVERSATION] : []) }))
    const { router } = await renderRoute(PAGE, MEMBER)
    await screen.findByRole("heading", { name: NAME })
    await ask("Kısa özet")
    expect(await chat.sent()).toEqual({ message: "Kısa özet", project_id: PID })
    saved = true
    chat.emit({ type: "done", answer: "Satışlar geriledi.", sources: [], steps: [], conversation_id: CID })
    expect(await screen.findByText("Satışlar geriledi.")).toBeInTheDocument()
    await waitFor(() => expect(router.state.location.search).toEqual({ conversation: CID }))
    expect(await screen.findByRole("button", { name: NAME })).toBeInTheDocument()
    expect(screen.getByText(`${NAME} projesinde · proje talimatıyla`)).toBeInTheDocument()
    expect(screen.queryByText(NOTE)).toBeNull()
  })

  it("geçmişte paylaşılan projenin adı görünür (kendi projelerin listesinde olmasa da)", async () => {
    stubApi(routes({ "/projects": [] }))
    await renderRoute(GENERAL_CHAT, MEMBER)
    await userEvent.click(await screen.findByRole("button", { name: "Geçmiş" }))
    expect(await screen.findByRole("button", { name: `${CONVERSATION.title},${NAME}` })).toBeInTheDocument()
  })
})

describe("Erişimi kalkan projenin sohbeti", () => {
  it("Sohbet ekranında açılır: not proje adını yazmaz, yazmak serbest", async () => {
    const chat = stubStream(routes({ "/conversations": [LOST] }))
    const { router } = await renderRoute(GENERAL_CHAT, MEMBER)
    await userEvent.click(await screen.findByRole("button", { name: "Geçmiş" }))
    await userEvent.click(await screen.findByRole("button", { name: `${LOST.title},Genel asistan` }))
    expect(await screen.findByText(NOTE)).toHaveAttribute("role", "status")
    expect(router.state.location.search).toEqual({ assistant: "general", conversation: CID })
    expect(document.body).not.toHaveTextContent(NAME)
    await ask("Devam et")
    expect(await chat.sent()).toEqual({ message: "Devam et", conversation_id: CID })
  })

  it.each([
    ["erişim sürüyor", { "/conversations": [CONVERSATION] }],
    ["proje silindi", { "/conversations": [{ ...LOST, project_lost: false }] }],
    [
      "kurumda projeler kapalı",
      {
        "/conversations": [CONVERSATION],
        "/tenants/me": { ...TENANT, limits: limits({ projects_per_user: 0 }) },
      },
    ],
  ])("not yok: %s", async (_, over) => {
    stubApi(routes(over))
    await renderRoute(`${GENERAL_CHAT}&conversation=${CID}`, MEMBER)
    expect(await screen.findByText("İki bölgede satış geriledi.")).toBeInTheDocument()
    expect(screen.queryByText(NOTE)).toBeNull()
  })
})

describe("Geçmiş listesinin dışında kalan eski sohbet", () => {
  const DETAIL_PATH = `/conversations/${CID}`
  const detail = (conversation: unknown) => ({ "/conversations": [], [DETAIL_PATH]: { ...DETAIL, conversation } })

  it("not, sohbetin kendi kaydından; ayrıntı bir kez okunur", async () => {
    const fetch = stubApi(routes(detail(LOST)))
    await renderRoute(`${GENERAL_CHAT}&conversation=${CID}`, MEMBER)
    expect(await screen.findByText(NOTE)).toBeInTheDocument()
    expect(fetch.mock.calls.filter(([url]) => url.endsWith(DETAIL_PATH))).toHaveLength(1)
  })

  it("proje sayfasında başlık ve erişim de oradan", async () => {
    stubApi(routes(detail(CONVERSATION)))
    await renderRoute(`${PAGE}?conversation=${CID}`, MEMBER)
    const nav = await screen.findByRole("navigation", { name: "Konum" })
    expect(await within(nav).findByText(CONVERSATION.title)).toBeInTheDocument()
    expect(screen.getByText(`${NAME} projesinde · proje talimatıyla`)).toBeInTheDocument()
    expect(screen.queryByText(NOTE)).toBeNull()
  })
})

describe("Erişim cevap sürerken kalkar", () => {
  it.each([
    ["var olan sohbet", `${PAGE}?conversation=${CID}`, [CONVERSATION], LOST],
    ["ilk ileti: sohbet projesiz kaydedilir", PAGE, [], { ...LOST, project_lost: false }],
  ])("%s: cevap kalır, geçmiş tazelenince not çıkar", async (_, url, before, after) => {
    let lost = false
    const chat = stubStream(routes({ [PAGE]: VIEWED, "/conversations": () => (lost ? [after] : before) }))
    const { router } = await renderRoute(url, MEMBER)
    expect((await screen.findAllByText(NAME)).length).toBeGreaterThan(0)
    await ask("Peki ya sonra?")
    await chat.sent()
    expect(screen.queryByText(NOTE)).toBeNull()
    lost = true
    chat.emit({ type: "done", answer: "Üçüncü bölge arttı.", sources: [], steps: [], conversation_id: CID })
    expect(await screen.findByText("Üçüncü bölge arttı.")).toBeInTheDocument()
    expect(await screen.findByText(NOTE)).toBeInTheDocument()
    expect(screen.queryByText(/proje talimatıyla/)).toBeNull()
    expect(screen.getByText("Projesiz sohbet")).toBeInTheDocument()
    const nav = screen.getByRole("navigation", { name: "Konum" })
    expect(within(nav).queryByRole("button", { name: NAME })).toBeNull()
    // Projede artık sohbet açılamaz: yeni sohbet genel sohbette
    await userEvent.click(screen.getAllByRole("button", { name: "Yeni sohbet" })[0])
    await waitFor(() => expect(router.state.location.pathname).toBe("/chat"))
  })

  it("projenin sayfası açıkken erişim kalkar: yenilenince 'Proje bulunamadı'", async () => {
    let gone = false
    stubApi(routes({ [PAGE]: () => (gone ? apiError(404, "project_not_found") : VIEWED) }))
    await renderRoute(PAGE, MEMBER)
    await screen.findByRole("heading", { name: NAME })
    gone = true
    window.dispatchEvent(new Event("visibilitychange"))
    expect(await screen.findByRole("heading", { name: "Proje bulunamadı" })).toBeInTheDocument()
  })

  it("kendi projeni silersen akış hatayla biter: neden yazar, soru durur, beklemez", async () => {
    const chat = stubStream(routes({ "/conversations": [] }))
    await renderRoute(PAGE, MEMBER)
    await screen.findByRole("heading", { name: NAME })
    await ask("Kısa özet")
    await chat.sent()
    chat.emit({ type: "delta", text: "Satışlar " })
    expect(await screen.findByRole("button", { name: "Durdur" })).toBeInTheDocument()
    chat.emit({ type: "error", code: "project_not_found", message: "Proje bulunamadı" })
    expect(await screen.findByRole("alert")).toHaveTextContent("Bu proje silinmiş olabilir")
    expect(screen.queryByRole("button", { name: "Durdur" })).toBeNull()
    expect(screen.getByText("Kısa özet")).toBeInTheDocument()
    expect(composer()).toBeEnabled()
  })
})
