/** Sohbet › süren cevap, ekran gidip gelince (SSD Kabul 3, 4): soru, metin ve hata korunur; geç gelen cevap başka
 * sohbete geçmiş ekranı ele geçirmez; sonraki ileti doğru konuşmaya gider. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { PENDING, renderRoute } from "@/test/app-router"
import {
  ask,
  composer,
  detail,
  expectBlank,
  leave,
  MEMBER,
  N,
  newChat,
  routes,
  settle,
  stubChat,
  X,
  Y,
} from "./chat-resume.fixture"

const NEW = { assistant: "general" }
const at = (conversation: string) => ({ ...NEW, conversation })

beforeEach(() => sessionStorage.clear())
afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Sohbet › cevap sürerken ayrılıp dönme", () => {
  it("ilk ileti: soru ve yazılan metin durur, bitince sonraki ileti aynı konuşmaya gider", async () => {
    const runs = stubChat(routes())
    const { router } = await renderRoute("/chat?assistant=general", MEMBER)
    await ask("İlk soru")
    runs[0].write("Yazıyor")
    expect(await screen.findByText("Yazıyor")).toBeInTheDocument()
    await leave(router)
    await router.navigate({ to: "/chat", search: NEW })
    expect(await screen.findByText("İlk soru")).toBeInTheDocument()
    expect(screen.getByText("Yazıyor")).toBeInTheDocument()
    runs[0].finish("İlk cevap", N)
    expect(await screen.findByText("İlk cevap")).toBeInTheDocument()
    await waitFor(() => expect(router.state.location.search).toEqual(at(N)))
    await ask("İkinci soru")
    expect(runs[1].body).toEqual({ message: "İkinci soru", conversation_id: N })
  })

  it("ilk ileti kimse bakmazken biterse dönünce o konuşma açılır", async () => {
    const runs = stubChat(routes())
    const { router } = await renderRoute("/chat?assistant=general", MEMBER)
    await ask("İlk soru")
    await leave(router)
    runs[0].finish("İlk cevap", N)
    await settle()
    await router.navigate({ to: "/chat", search: NEW })
    expect(await screen.findByText("İlk cevap")).toBeInTheDocument()
    await waitFor(() => expect(router.state.location.search).toEqual(at(N)))
  })

  it("ikinci ileti: konuşmanın adresine dönünce sürer, biter; sonra Yeni sohbet boş açılır", async () => {
    const runs = stubChat(routes({ [`/conversations/${N}`]: detail(N, "Yeni") }))
    const { router } = await renderRoute("/chat?assistant=general", MEMBER)
    await ask("İlk soru")
    runs[0].finish("İlk cevap", N)
    await waitFor(() => expect(router.state.location.search).toEqual(at(N)))
    await ask("İkinci soru")
    runs[1].write("Sürüyor")
    await leave(router)
    await router.navigate({ to: "/chat", search: at(N) })
    expect(await screen.findByText("İkinci soru")).toBeInTheDocument()
    expect(await screen.findByText("Sürüyor")).toBeInTheDocument()
    runs[1].finish("İkinci cevap", N)
    expect(await screen.findByText("İkinci cevap")).toBeInTheDocument()
    await newChat()
    await expectBlank()
    await settle()
    expect(router.state.location.search).toEqual(NEW)
  })

  it("biten cevaptan sonra çıkıp dönünce son soru ve cevap da görünür (kayıt yeniden okunur)", async () => {
    let read = 0
    const second = { role: "assistant", content: "İkinci cevap", seq: 4, sources: [], created_at: null }
    const before = detail(X, "İzin")
    const runs = stubChat(
      routes({
        [`/conversations/${X}`]: () =>
          read++ === 0 ? before : { ...before, messages: [...before.messages, { ...second, role: "user" }, second] },
      })
    )
    const { router } = await renderRoute(`/chat?assistant=general&conversation=${X}`, MEMBER)
    await screen.findByText("İzin cevabı")
    await ask("İkinci soru")
    runs[0].finish("İkinci cevap", X)
    await screen.findByText("İkinci cevap")
    await waitFor(() => expect(read).toBe(2))
    await leave(router)
    await router.navigate({ to: "/chat", search: at(X) })
    expect((await screen.findAllByText("İkinci cevap")).length).toBeGreaterThan(0)
  })
})

describe("Sohbet › konuşması belli olan koşu", () => {
  it("ikinci ileti sürerken ayrılıp boş sohbete giden süren soruyu görmez (yeni sohbetin yeri boşalır)", async () => {
    const runs = stubChat(routes())
    const { router } = await renderRoute("/chat?assistant=general", MEMBER)
    await ask("İlk soru")
    runs[0].finish("İlk cevap", N)
    await waitFor(() => expect(router.state.location.search).toEqual(at(N)))
    await ask("İkinci soru")
    await leave(router)
    await router.navigate({ to: "/chat", search: NEW })
    await expectBlank()
    expect(screen.queryByText("İkinci soru")).toBeNull()
  })

  it("açık sohbet, cevaptan sonra kayıt arka planda okunurken sökülmez", async () => {
    let read = 0
    const runs = stubChat(routes({ [`/conversations/${X}`]: () => (read++ === 0 ? detail(X, "İzin") : PENDING) }))
    await renderRoute(`/chat?assistant=general&conversation=${X}`, MEMBER)
    const box = await composer()
    await screen.findByText("İzin cevabı")
    await ask("İkinci soru")
    runs[0].finish("İkinci cevap", X)
    await screen.findByText("İkinci cevap")
    await waitFor(() => expect(read).toBe(2))
    await settle()
    expect(screen.getByText("İkinci cevap")).toBeInTheDocument()
    expect(await composer()).toBe(box)
  })

  it("ilk cevap sürerken Yeni sohbet geçmiş panelinde ve çekmecede de pasif; konuşma açılınca etkin", async () => {
    const runs = stubChat(routes())
    await renderRoute("/chat?assistant=general", MEMBER)
    await ask("İlk soru")
    await userEvent.click(screen.getByRole("button", { name: "Geçmiş" }))
    const newIn = (el: HTMLElement) => within(el).getByRole("button", { name: "Yeni sohbet" })
    const buttons = [newIn(screen.getByRole("complementary", { name: "Sohbet geçmişi" }))]
    await userEvent.click(screen.getByRole("button", { name: "Geçmişi aç" }))
    buttons.push(newIn(await screen.findByRole("dialog", { name: "Sohbetler" })))
    buttons.forEach((b) => expect(b).toBeDisabled())
    runs[0].finish("İlk cevap", N)
    await waitFor(() => buttons.forEach((b) => expect(b).toBeEnabled()))
  })
})

describe("Sohbet › cevap biter bitmez ayrılıp dönme", () => {
  it("konuşmanın kaydı yeniden okunamadan çıkıldıysa dönünce taze kayıt beklenir, son tur görünür", async () => {
    let read = 0
    const before = detail(X, "İzin")
    const second = { role: "assistant", content: "İkinci cevap", seq: 4, sources: [], created_at: null }
    const after = {
      ...before,
      messages: [...before.messages, { ...second, content: "İkinci soru", role: "user" }, second],
    }
    // İkinci okuma (cevaptan sonraki) hiç dönmez: ekran o sürerken bırakılır
    const reads = [before, PENDING, after]
    const runs = stubChat(routes({ [`/conversations/${X}`]: () => reads[Math.min(read++, 2)] }))
    const { router } = await renderRoute(`/chat?assistant=general&conversation=${X}`, MEMBER)
    await screen.findByText("İzin cevabı")
    await ask("İkinci soru")
    runs[0].finish("İkinci cevap", X)
    await screen.findByText("İkinci cevap")
    await leave(router)
    await router.navigate({ to: "/chat", search: at(X) })
    expect(await screen.findByText("İzin cevabı")).toBeInTheDocument()
    expect(await screen.findByText("İkinci soru")).toBeInTheDocument()
    expect(screen.getByText("İkinci cevap")).toBeInTheDocument()
  })
})

describe("Sohbet › kimse bakmazken hata", () => {
  it.each([
    ["ilk ileti", "/chat?assistant=general", NEW],
    ["sonraki ileti", `/chat?assistant=general&conversation=${X}`, at(X)],
  ])("%s: dönünce soru, hata ve Tekrar dene; ikinci dönüşte yinelenmez", async (_, url, search) => {
    const runs = stubChat(routes())
    const { router } = await renderRoute(url, MEMBER)
    await ask("Cevapsız soru")
    await leave(router)
    runs[0].fail()
    await settle()
    await router.navigate({ to: "/chat", search })
    expect(await screen.findByText("Cevapsız soru")).toBeInTheDocument()
    expect(screen.getByRole("alert")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
    await leave(router)
    await router.navigate({ to: "/chat", search })
    await composer()
    expect(screen.queryByText("Cevapsız soru")).toBeNull()
    expect(screen.queryByRole("alert")).toBeNull()
  })
})

describe("Sohbet › geç gelen cevap ekranı ele geçirmez", () => {
  it("cevap sürerken Yeni sohbet: adres ve ekran boş kalır, sonraki ileti yeni konuşma açar", async () => {
    const runs = stubChat(routes())
    const { router } = await renderRoute(`/chat?assistant=general&conversation=${X}`, MEMBER)
    await screen.findByText("İzin cevabı")
    await ask("Süren soru")
    await newChat()
    await expectBlank()
    runs[0].finish("Geç cevap", X)
    await settle()
    expect(router.state.location.search).toEqual(NEW)
    await expectBlank()
    await ask("Yeni konu")
    expect(runs[1].body).toEqual({ message: "Yeni konu" })
  })

  it("cevap sürerken başka konuşma: adres orada kalır, sonraki ileti oraya gider", async () => {
    const runs = stubChat(routes())
    const { router } = await renderRoute(`/chat?assistant=general&conversation=${X}`, MEMBER)
    await screen.findByText("İzin cevabı")
    await ask("Süren soru")
    await router.navigate({ to: "/chat", search: at(Y) })
    await screen.findByText("Bütçe cevabı")
    runs[0].finish("Geç cevap", X)
    await settle()
    expect(router.state.location.search).toEqual(at(Y))
    await ask("Bütçe devam")
    expect(runs[1].body).toEqual({ message: "Bütçe devam", conversation_id: Y })
  })

  it("yeni sohbetin ilk cevabı sürerken başka konuşma: sonra Yeni sohbet boş açılır", async () => {
    const runs = stubChat(routes())
    const { router } = await renderRoute("/chat?assistant=general", MEMBER)
    await ask("İlk soru")
    await router.navigate({ to: "/chat", search: at(Y) })
    await screen.findByText("Bütçe cevabı")
    runs[0].finish("Geç cevap", N)
    await settle()
    expect(router.state.location.search).toEqual(at(Y))
    await newChat()
    await expectBlank()
    await settle()
    expect(router.state.location.search).toEqual(NEW)
    await userEvent.type(await composer(), "Yeni konu{Enter}")
    expect(runs[1].body).toEqual({ message: "Yeni konu" })
  })

  it("yeni sohbetin ilk cevabı sürerken başka konuşma, sonra Yeni sohbet: süren soru değil boş sohbet", async () => {
    const saved: unknown[] = []
    const runs = stubChat(routes({ "/conversations": () => saved }))
    const { router } = await renderRoute("/chat?assistant=general", MEMBER)
    await ask("İlk soru")
    await router.navigate({ to: "/chat", search: at(Y) })
    await screen.findByText("Bütçe cevabı")
    await newChat()
    await expectBlank()
    expect(screen.queryByText("İlk soru")).toBeNull()
    saved.push(detail(N, "Biten iş").conversation)
    runs[0].finish("Geç cevap", N)
    await settle()
    await expectBlank()
    expect(router.state.location.search).toEqual(NEW)
    await userEvent.click(screen.getByRole("button", { name: "Geçmiş" }))
    expect(await screen.findByRole("button", { name: "Biten iş,Genel asistan" })).toBeInTheDocument()
    await ask("Yeni konu")
    expect(runs[1].body).toEqual({ message: "Yeni konu" })
  })

  it("ilk cevap sürerken başka asistan seçip geri seçince de boş sohbet", async () => {
    const runs = stubChat(routes())
    const { router } = await renderRoute("/chat?assistant=general", MEMBER)
    await ask("İlk soru")
    const pick = async (name: RegExp) => {
      await userEvent.click(screen.getByRole("button", { name: "Kiminle konuşacağını seç" }))
      await userEvent.click(await screen.findByRole("option", { name }))
    }
    await pick(/İK asistanı/)
    await expectBlank()
    await pick(/Genel asistan/)
    await expectBlank()
    runs[0].finish("Geç cevap", N)
    await settle()
    await expectBlank()
    expect(router.state.location.search).toEqual(NEW)
  })
})
