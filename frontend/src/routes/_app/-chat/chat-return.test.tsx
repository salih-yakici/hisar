/** Sohbet › menüden dönünce kaldığı yer (SSD Kabul 1, 2, 5, 6): ne hatırlanır, ne zaman bırakılır, geri tuşu. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { STORAGE_KEYS } from "@/lib/storage"
import { rememberSelection, restoreSelection } from "@/lib/chat/last-selection"
import { apiError, me, PENDING, renderRoute, stubApi } from "@/test/app-router"
import {
  ask,
  ASSISTANT,
  composer,
  detail,
  expectBlank,
  leave,
  MEMBER,
  menu,
  N,
  newChat,
  routes,
  settle,
  stubChat,
  TENANT,
  X,
  Y,
} from "./chat-resume.fixture"

const OWNER = "t1/ayse@ornek.com"
const NEW = { assistant: "general" }
const at = (conversation: string) => ({ ...NEW, conversation })
const remember = (assistant: string, conversation?: string, owner = OWNER) =>
  rememberSelection(STORAGE_KEYS.chatLast, { assistant, conversation }, owner)
const remembered = () => restoreSelection(STORAGE_KEYS.chatLast, {}, OWNER)
type Router = Awaited<ReturnType<typeof renderRoute>>["router"]
const expectSearch = (router: Router, search: object) =>
  waitFor(() => expect(router.state.location.search).toEqual(search))
const openX = async () => {
  const app = await renderRoute(`/chat?assistant=general&conversation=${X}`, MEMBER)
  await screen.findByText("İzin cevabı")
  return app
}

beforeEach(() => sessionStorage.clear())
afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Sohbet › menüden dönünce aynı sohbet", () => {
  it("genel asistan: konuşma açılır, geçmişte tek kayıt; geri tuşu önceki sayfaya", async () => {
    stubApi(routes())
    const { router } = await openX()
    await leave(router)
    const entries = router.history.length
    await menu("Sohbet")
    expect(await screen.findByText("İzin cevabı")).toBeInTheDocument()
    expect(router.state.location.search).toEqual(at(X))
    expect(router.history.length).toBe(entries + 1)
    router.history.back()
    await waitFor(() => expect(router.state.location.pathname).toBe("/projects"))
  })

  it("asistan: aynı asistanla konuşma açılır", async () => {
    const over = { target_kind: "assistant", target_id: "a-1", target_name: "İK asistanı" }
    stubApi(routes({ [`/conversations/${N}`]: detail(N, "Mesai", over) }))
    const { router } = await renderRoute(`/chat?assistant=a-1&conversation=${N}`, MEMBER)
    await screen.findByText("Mesai cevabı")
    await leave(router)
    await menu("Sohbet")
    expect(await screen.findByText("Mesai cevabı")).toBeInTheDocument()
    expect(router.state.location.search).toEqual({ assistant: "a-1", conversation: N })
  })

  it("parametresiz adreste açılan ilk konuşma: adres yerine yazılır, dönünce o konuşma", async () => {
    const runs = stubChat(routes({ [`/conversations/${N}`]: detail(N, "Yeni") }))
    const { router } = await renderRoute("/chat", MEMBER)
    await ask("İlk soru")
    runs[0].finish("İlk cevap", N)
    await expectSearch(router, at(N))
    expect(router.history.length).toBe(1)
    await leave(router)
    await menu("Sohbet")
    expect(await screen.findByText("Yeni cevabı")).toBeInTheDocument()
  })

  it("sohbet açıkken menüde yeniden Sohbet: açık olanda kalır, geçmişe kayıt eklenmez", async () => {
    stubApi(routes())
    const { router } = await openX()
    const entries = router.history.length
    await menu("Sohbet")
    await settle()
    expect(router.state.location.search).toEqual(at(X))
    expect(screen.getByText("İzin cevabı")).toBeInTheDocument()
    expect(router.history.length).toBe(entries)
  })

  it("menüye fareyle gelmek (ön yükleme) hatırlananı değiştirmez", async () => {
    stubApi(routes())
    const { router } = await openX()
    await leave(router)
    await router.preloadRoute({ to: "/chat" })
    expect(remembered()).toEqual({ assistant: "general", conversation: X })
    expect(router.state.location.pathname).toBe("/projects")
  })
})

describe("Sohbet › boş sohbet de hatırlanır", () => {
  it("Yeni sohbet: dönünce boş", async () => {
    stubApi(routes())
    const { router } = await openX()
    await newChat()
    await expectBlank()
    await leave(router)
    await menu("Sohbet")
    await expectBlank()
    expect(router.state.location.search).toEqual(NEW)
  })

  it("başka asistan: dönünce o asistanın boş sohbeti", async () => {
    stubApi(routes())
    const { router } = await openX()
    await userEvent.click(screen.getByRole("button", { name: "Kiminle konuşacağını seç" }))
    await userEvent.click(await screen.findByRole("option", { name: /İK asistanı/ }))
    await expectSearch(router, { assistant: "a-1" })
    await leave(router)
    await menu("Sohbet")
    await expectBlank()
    expect(router.state.location.search).toEqual({ assistant: "a-1" })
  })

  it.each([
    ["açık sohbet silinince", "İzin sohbetini sil", null],
    ["hepsi silinince", "Tüm sohbet geçmişimi sil", "Hepsini sil"],
  ])("%s dönünce boş", async (_, open, confirm) => {
    const fetch = stubApi(routes()).getMockImplementation()
    vi.stubGlobal("fetch", (url: string, init?: RequestInit) =>
      init?.method === "DELETE" ? Promise.resolve(new Response('{"deleted":2}')) : fetch?.(url)
    )
    const { router } = await openX()
    await userEvent.click(screen.getByRole("button", { name: "Geçmiş" }))
    await userEvent.click(await screen.findByRole("button", { name: open }))
    if (confirm)
      await userEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: confirm }))
    await expectSearch(router, NEW)
    await leave(router)
    await menu("Sohbet")
    await expectBlank()
  })
})

describe("Sohbet › açık koleksiyon sohbetindeyken menüden Sohbet", () => {
  const PAGE = "/chat?assistant=collection:c-1"
  /** Koleksiyon listesi `answer` çağrılana kadar gelmez */
  function slowList() {
    const base = globalThis.fetch
    let answer: (list: object[]) => void = () => undefined
    const list = new Promise<Response>((r) => (answer = (l) => r(new Response(JSON.stringify(l)))))
    vi.stubGlobal("fetch", (url: string, init?: RequestInit) => (url.endsWith("/collections") ? list : base(url, init)))
    return (l: object[]) => answer(l)
  }

  it("liste beklenirken süren soru ve cevap ekranda kalır, yazma kutusu yeniden kurulmaz", async () => {
    const runs = stubChat(routes())
    const answer = slowList()
    const { router } = await renderRoute(PAGE, MEMBER)
    const box = await composer()
    await ask("İlk soru")
    runs[0].write("Yazıyor")
    await screen.findByText("Yazıyor")
    await menu("Sohbet")
    await waitFor(() => expect(router.state.location.state.restoredChat).toBe(true))
    await settle()
    expect(screen.getByText("İlk soru")).toBeInTheDocument()
    expect(screen.getByText("Yazıyor")).toBeInTheDocument()
    expect(await composer()).toBe(box)
    answer([{ id: "c-1", name: "İK belgeleri" }])
    await settle()
    expect(screen.getByText("Yazıyor")).toBeInTheDocument()
    expect(await composer()).toBe(box)
  })

  it("boş sohbette yazılmış taslak korunur; liste gelince koleksiyon silinmişse varsayılan asistan", async () => {
    stubApi(routes())
    const answer = slowList()
    const { router } = await renderRoute(PAGE, MEMBER)
    const box = await composer()
    await userEvent.type(box, "Yarım kalan")
    await menu("Sohbet")
    await waitFor(() => expect(router.state.location.state.restoredChat).toBe(true))
    await settle()
    expect(await composer()).toBe(box)
    expect(box).toHaveValue("Yarım kalan")
    answer([])
    await expectSearch(router, NEW)
    expect(remembered()).toEqual({ assistant: "general", conversation: undefined })
  })
})

describe("Sohbet › hatırlanan artık açılamıyor", () => {
  const GONE = { [`/conversations/${X}`]: apiError(404, "not_found") }

  it("silinmiş konuşma hatırlamayla açılınca boş sohbet; hatırlanan güncellenir", async () => {
    stubApi(routes(GONE))
    remember("general", X)
    const { router } = await renderRoute("/chat", MEMBER)
    await expectBlank()
    expect(screen.queryByRole("alert")).toBeNull()
    expect(router.state.location.search).toEqual(NEW)
    expect(router.history.length).toBe(1)
    expect(remembered()).toEqual({ assistant: "general", conversation: undefined })
  })

  it("aynı konuşmaya doğrudan bağlantı bugünkü hatayı gösterir", async () => {
    stubApi(routes(GONE))
    const { router } = await renderRoute(`/chat?assistant=general&conversation=${X}`, MEMBER)
    expect(await screen.findByRole("alert")).toBeInTheDocument()
    expect(router.state.location.search).toEqual(at(X))
  })

  it("sunucu hatasında (500) hata ve Tekrar dene; hatırlanan silinmez", async () => {
    stubApi(routes({ [`/conversations/${X}`]: apiError(500, "internal") }))
    remember("general", X)
    const { router } = await renderRoute("/chat", MEMBER)
    expect(within(await screen.findByRole("alert")).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
    expect(router.state.location.search).toEqual(at(X))
    expect(remembered()).toEqual({ assistant: "general", conversation: X })
  })

  it("silinmiş asistan: konuşması okunmaz, adres ve hatırlanan varsayılan asistanın boş sohbeti olur", async () => {
    const read = vi.fn(() => detail(X, "İzin"))
    const runs = stubChat(routes({ [`/conversations/${X}`]: read }))
    remember("a-9", X)
    const { router } = await renderRoute("/chat", MEMBER)
    await expectBlank()
    await expectSearch(router, NEW)
    expect(router.history.length).toBe(1)
    expect(read).not.toHaveBeenCalled()
    expect(remembered()).toEqual({ assistant: "general", conversation: undefined })
    await ask("Yeni konu")
    expect(runs[0]).toMatchObject({ path: "/chat/stream", body: { message: "Yeni konu" } })
  })

  it("tanınmayan asistana bağlantı bugünkü gibi varsayılana düşer; belleğe yazılmaz", async () => {
    stubApi(routes())
    remember("a-1")
    await renderRoute(`/chat?assistant=a-9&conversation=${X}`, MEMBER)
    expect(await screen.findByText("İzin cevabı")).toBeInTheDocument()
    expect(remembered()).toBeNull()
  })

  describe("koleksiyon hedefi", () => {
    const COLLECTION = "collection:c-1"
    const LISTED = [{ id: "c-1", name: "İK belgeleri" }]
    it.each([
      ["konuşmasıyla silinmiş koleksiyon: varsayılan asistan", X, [], "general"],
      ["boş sohbeti hatırlanan silinmiş koleksiyon: varsayılan asistan", undefined, [], "general"],
      ["yalnız konuşma silinmiş: koleksiyon kalır", X, LISTED, COLLECTION],
      ["koleksiyon listesi okunamadı: koleksiyon kalır", X, apiError(500, "internal"), COLLECTION],
    ])("%s", async (_, conversation, collections, expected) => {
      stubApi(routes({ ...GONE, "/collections": collections }))
      remember(COLLECTION, conversation)
      const { router } = await renderRoute("/chat", MEMBER)
      await expectBlank()
      await settle()
      expect(router.state.location.search).toEqual({ assistant: expected })
      expect(router.history.length).toBe(1)
      expect(remembered()).toEqual({ assistant: expected, conversation: undefined })
    })

    it("konuşması duran ama erişimi kalkan koleksiyon: konuşma okunur", async () => {
      const over = { target_kind: "collection", target_id: "c-1", target_name: "İK belgeleri" }
      stubApi(routes({ [`/conversations/${X}`]: detail(X, "İzin", over), "/collections": [] }))
      remember(COLLECTION, X)
      const { router } = await renderRoute("/chat", MEMBER)
      expect(await screen.findByText("İzin cevabı")).toBeInTheDocument()
      expect(router.state.location.search).toEqual({ assistant: COLLECTION, conversation: X })
    })
  })

  it.each([
    ["yüklenirken", PENDING],
    ["hata alınca", apiError(500, "internal")],
  ])("asistan listesi %s hatırlanan silinmez", async (_, assistants) => {
    stubApi(routes({ "/assistants": assistants }))
    remember("a-1", X)
    await renderRoute("/chat", MEMBER)
    await settle()
    expect(remembered()).toEqual({ assistant: "a-1", conversation: X })
  })
})

describe("Sohbet › adres ve sahip önceliklidir", () => {
  it.each([
    ["asistan", "?assistant=a-1", "/chat", { assistant: "a-1" }],
    ["konuşma", `?conversation=${Y}`, "/chat", { conversation: Y }],
    ["eski proje adresi", "?view=projects", "/projects", {}],
  ])("%s verilmişse hatırlanan kullanılmaz", async (_, search, pathname, expected) => {
    stubApi(routes())
    remember("general", X)
    const { router } = await renderRoute(`/chat${search}`, MEMBER)
    await settle()
    expect(router.state.location.pathname).toBe(pathname)
    expect(router.state.location.search).toEqual(expected)
  })

  it("aynı sekmede başka kullanıcı öncekinin sohbetini görmez", async () => {
    stubApi(routes())
    remember("general", X)
    const { router } = await renderRoute("/chat", me(["conversations.chat.use"], { email: "can@ornek.com" }))
    await expectBlank()
    expect(router.state.location.search).toEqual({})
  })

  it("genel asistan kapatıldıysa kurumun ilk asistanı boş açılır", async () => {
    stubApi(routes({ "/tenants/me": { ...TENANT, general_assistant: false } }))
    remember("general", X)
    await renderRoute("/chat", MEMBER)
    await composer()
    expect(screen.getByRole("button", { name: "Kiminle konuşacağını seç" })).toHaveTextContent(ASSISTANT.name)
    expect(screen.queryByText("İzin cevabı")).toBeNull()
  })
})
