/** Proje sohbeti (KPA, PJY): gönderim, konum, aynı projede yeni sohbet, genel sohbetle aynı saklama notları. */
import { cleanup, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute, stubApi } from "@/test/app-router"
import { CID, GENERAL, limits, MEMBER, PID, routes, TENANT } from "./projects.fixture"

const PAGE = `/projects/${PID}`
const CHAT = `${PAGE}?conversation=${CID}`
const ANSWER = "İki bölgede satış geriledi."
const composer = () => screen.getByRole("textbox", { name: "Mesajın" })
/** Sahte fetch çağrısının ikinci argümanı (istek ayarı); `stubApi` tipi yalnızca adresi bildirir. */
const initOf = (call: unknown[]): unknown => call[1]
const bodyOf = (fetch: ReturnType<typeof stubApi>, path: string): unknown => {
  const call: unknown[] | undefined = fetch.mock.calls.find(([url]) => String(url).includes(path))
  const init = call && initOf(call)
  return init && typeof init === "object" && "body" in init ? JSON.parse(String(init.body)) : undefined
}
/** Başlıktaki metinli "Yeni sohbet"; dar ekrandaki "+" de aynı adlı ve jsdom CSS uygulamaz */
const headerNew = () =>
  screen.getAllByRole("button", { name: "Yeni sohbet" }).filter((b) => b.textContent?.trim() === "Yeni sohbet")
/** Dar ekrandaki "+": metni yok, adı `aria-label` */
const narrowNew = () => screen.getAllByRole("button", { name: "Yeni sohbet" }).filter((b) => !b.textContent?.trim())

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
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
    await renderRoute(`${PAGE}?conversation=${CID}`, MEMBER)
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

describe("Proje › gezinme", () => {
  it("açık sohbette Yeni sohbet aynı projede; boş proje sayfasında pasif; Geçmiş yok", async () => {
    stubApi(routes())
    const { router } = await renderRoute(CHAT, MEMBER)
    await screen.findByText(ANSWER)
    expect(headerNew()).toHaveLength(1)
    expect(narrowNew()).toHaveLength(1)
    expect(narrowNew()[0]).toBeEnabled()
    expect(screen.queryByRole("button", { name: "Geçmiş" })).toBeNull()
    expect(screen.queryByRole("button", { name: "Geçmişi aç" })).toBeNull()
    await userEvent.click(headerNew()[0])
    await waitFor(() => expect(router.state.location.search).toEqual({}))
    expect(router.state.location.pathname).toBe(PAGE)
    expect(await screen.findByRole("heading", { name: "Çeyrek satış raporu" })).toBeInTheDocument()
    expect(headerNew()[0]).toBeDisabled()
    expect(narrowNew()[0]).toBeDisabled()
  })

  it("konum: sohbetten projeye, projeden Projeler'e; geri tuşu projeye ve sohbete döner", async () => {
    stubApi(routes())
    const { router } = await renderRoute(PAGE, MEMBER)
    await userEvent.click(await screen.findByRole("button", { name: /Bölge bazında düşüşün nedenleri/ }))
    expect(await screen.findByText(ANSWER)).toBeInTheDocument()
    expect(router.state.location.search).toEqual({ conversation: CID })

    const crumb = async (name: string) =>
      userEvent.click(
        await within(await screen.findByRole("navigation", { name: "Konum" })).findByRole("button", { name })
      )
    await crumb("Çeyrek satış raporu")
    await waitFor(() => expect(router.state.location.search).toEqual({}))
    await crumb("Projeler")
    await waitFor(() => expect(router.state.location.pathname).toBe("/projects"))

    router.history.back()
    await waitFor(() => expect(router.state.location.pathname).toBe(PAGE))
    router.history.back()
    expect(await screen.findByText(ANSWER)).toBeInTheDocument()
  })

  it("ilk cevap akarken ve konuşma adrese yazılınca sohbet yeniden kurulmaz", async () => {
    const fetch = stubApi(routes())
    const plain = fetch.getMockImplementation()
    let sse: ReadableStreamDefaultController<Uint8Array> | undefined
    const emit = (event: object) => sse?.enqueue(new TextEncoder().encode(`data: ${JSON.stringify(event)}\n\n`))
    fetch.mockImplementation((url) =>
      url.includes("/chat/stream") || !plain
        ? Promise.resolve(new Response(new ReadableStream<Uint8Array>({ start: (c) => void (sse = c) })))
        : plain(url)
    )
    const { router } = await renderRoute(PAGE, MEMBER)
    await screen.findByRole("heading", { name: "Çeyrek satış raporu" })
    await userEvent.type(composer(), "Kısa özet")
    await userEvent.click(screen.getByRole("button", { name: "Gönder" }))
    await waitFor(() => expect(sse).toBeDefined())
    emit({ type: "delta", text: "Satışlar " })
    expect(await screen.findByText(/Satışlar/)).toBeInTheDocument()
    const box = composer()

    emit({ type: "done", answer: "Satışlar geriledi.", sources: [], steps: [], conversation_id: CID })
    await waitFor(() => expect(router.state.location.search).toEqual({ conversation: CID }))
    expect(await screen.findByText("Satışlar geriledi.")).toBeInTheDocument()
    expect(composer()).toBe(box)
    // Yeniden kurulsaydı konuşma sunucudan okunurdu
    expect(fetch.mock.calls.some(([url]) => url.endsWith(`/conversations/${CID}`))).toBe(false)
  })
})

describe("Proje › Verilerin nasıl saklanır", () => {
  const NOTES = "Verilerin nasıl saklanır"
  const notesAt = async (url: string) => {
    await renderRoute(url, me(["conversations.chat.use", "voice.use"]))
    await userEvent.click(await screen.findByRole("button", { name: NOTES }))
    const notes = within(await screen.findByRole("dialog", { name: NOTES })).getAllByRole("listitem")
    return notes.map((li) => li.textContent)
  }

  it("genel sohbetle aynı notlar, tam metin: görüşme, dosya ve resim (SBN şart 6)", async () => {
    stubApi(
      routes({
        "/tenants/me": { ...TENANT, limits: limits({ image_input_allowed: 1 }) },
        "/tenants/me/general-assistant": {
          ...GENERAL,
          file_upload: true,
          code_exec: true,
          image_input: true,
          voice_call: true,
        },
        "/voice/availability": { stt: true, tts: true },
      })
    )
    const general = await notesAt("/chat?assistant=general")
    cleanup()
    expect(await notesAt(CHAT)).toEqual(general)
    expect(general).toEqual([
      "Sesli görüşmenin yazısı denetim için 30 gün saklanır; kurumunda görüşme kayıtlarını görme yetkisi olanlar okuyabilir.",
      "Eklediğin dosyanın metni bu sohbetle saklanır; dosyanın kendisi bu asistanın kod çalıştırması için 24 saat saklanır, sonra silinir.",
      "Eklediğin resim bu sohbetle saklanır, sohbet silinince silinir.",
    ])
  })
})
