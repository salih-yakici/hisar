/** Sohbette sesli konuşma: `voice` yoksa düğme yok; basınca sesli görünüm açılır (mikrofon yoksa ne yapılacağını
 * söyler, bilet istenmez), "Yazılı sohbete dön" yazılı sohbete getirir. Sohbet ekranında (`call`) iki adım (GDS). */
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { PipecatClient } from "@pipecat-ai/client-js"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { ChatVoice } from "@/components/shared/chat/conversation-types"
import { HisarVoiceTransport } from "@/lib/voice-call/transport"

import { useChatVoice } from "./use-chat-voice"

function Host({ voice }: { voice?: ChatVoice }) {
  const { stage, button } = useChatVoice(voice, false)
  return stage ?? <div>{button ?? <p>yazılı sohbet</p>}</div>
}

describe("sohbette sesli konuşma", () => {
  it("ses kanalı yoksa düğme yok", () => {
    render(<Host />)
    expect(screen.queryByRole("button", { name: "Sesli konuş" })).toBeNull()
  })

  it("düğme sesli görünümü açar; mikrofon yoksa bilet istenmez; dönüş yazılı sohbete", async () => {
    const start = vi.fn()
    render(<Host voice={{ start, note: "bilgi notu" }} />)
    fireEvent.click(screen.getByRole("button", { name: "Sesli konuş" }))
    expect(screen.getByRole("region", { name: "Sesli görüşme" })).toBeInTheDocument()
    expect(await screen.findByRole("alert")).toHaveTextContent("Mikrofon bulunamadı")
    expect(start).not.toHaveBeenCalled()
    expect(screen.getByText("bilgi notu")).toBeInTheDocument()
    // Dene'nin başlangıç ekranı ortalanmaz: başlık yok, düğmeler altta (GDS not 17)
    expect(screen.queryByRole("heading")).toBeNull()
    expect(screen.getByRole("region", { name: "Sesli görüşme" })).not.toHaveClass("justify-center")
    fireEvent.click(screen.getByRole("button", { name: "Yazılı sohbete dön" }))
    expect(await screen.findByRole("button", { name: "Sesli konuş" })).toBeInTheDocument()
  })
})

describe("Sohbet ekranında iki adım (GDS Kabul 1b)", () => {
  afterEach(() => vi.restoreAllMocks())
  const NOTE = "yazısı 30 gün saklanır"
  const TICKET = { token: "x", path: "/voice-agent/ws" }
  const open = () => fireEvent.click(screen.getByRole("button", { name: "Sesli görüşme başlat" }))
  const click = (name: string) => fireEvent.click(screen.getByRole("button", { name }))
  const back = async () => {
    click("Yazılı sohbete dön")
    await screen.findByRole("button", { name: "Sesli görüşme başlat" })
  }
  /** Temiz boşta ekranı: not ve başlat düğmesi; eski yazı, durum ve hata yok */
  const expectClean = () => {
    expect(screen.getByRole("button", { name: "Görüşmeyi başlat" })).toHaveAccessibleDescription(NOTE)
    expect(screen.queryByRole("alert")).toBeNull()
    expect(screen.queryByText("Görüşme bitti")).toBeNull()
    expect(screen.queryByRole("list", { name: "Görüşmenin yazısı" })).toBeNull()
  }

  it("düğme yalnız görünümü açar: odak görünümde, not görünür; mikrofon Görüşmeyi başlat'ta", async () => {
    const devices = vi.spyOn(PipecatClient.prototype, "initDevices").mockResolvedValue(undefined)
    vi.spyOn(PipecatClient.prototype, "connect").mockReturnValue(new Promise(() => {}))
    const start = vi.fn(() => Promise.resolve(TICKET))
    render(<Host voice={{ start, note: NOTE, call: true }} />)
    open()
    expect(screen.getByRole("region", { name: "Sesli görüşme" })).toHaveFocus()
    expectClean()
    await act(async () => {})
    expect(devices).not.toHaveBeenCalled()
    expect(start).not.toHaveBeenCalled()
    click("Görüşmeyi başlat")
    await waitFor(() => expect(start).toHaveBeenCalledTimes(1))
    expect(devices).toHaveBeenCalledTimes(1)
    expect(screen.getByText(NOTE)).toBeInTheDocument()
  })

  it("başlangıç ekranı ortalı: başlık, düğmeler, not alt alta; bağlanınca bugünkü düzen (sürüm 4)", async () => {
    vi.spyOn(PipecatClient.prototype, "initDevices").mockReturnValue(new Promise(() => {}))
    render(<Host voice={{ start: vi.fn(), note: NOTE, title: "Genel asistanla sesli görüşme", call: true }} />)
    open()
    const stage = screen.getByRole("region", { name: "Sesli görüşme" })
    const order = [
      screen.getByRole("heading", { name: "Genel asistanla sesli görüşme" }),
      screen.getByRole("button", { name: "Görüşmeyi başlat" }),
      screen.getByRole("button", { name: "Yazılı sohbete dön" }),
      screen.getByText(NOTE),
    ]
    order.reduce((a, b) => {
      expect(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
      return b
    })
    expect(stage).toHaveClass("justify-center")
    // Görüşme sürüyormuş gibi görünmez: küre ve durum yazısı yok
    expect(stage.querySelector(".voice-orb")).toBeNull()
    expect(stage).not.toHaveTextContent(/Konuşabilirsin|Bağlanıyor/)
    click("Görüşmeyi başlat")
    expect(await screen.findByText("Bağlanıyor…")).toBeInTheDocument()
    expect(screen.queryByRole("heading")).toBeNull()
    expect(stage).not.toHaveClass("justify-center")
    expect(screen.getByText(NOTE)).toBeInTheDocument()
  })

  it("mikrofon hatası ortalanmış ekranda, not durur; yeniden açılınca silinir (sürüm 4)", async () => {
    render(<Host voice={{ start: vi.fn(), note: NOTE, title: "Genel asistanla sesli görüşme", call: true }} />)
    open()
    const icon = () => screen.getByRole("heading").previousElementSibling
    expect(icon()).not.toHaveClass("max-sm:hidden")
    click("Görüşmeyi başlat")
    expect(await screen.findByRole("alert")).toHaveTextContent("Mikrofon bulunamadı")
    expect(screen.getByRole("heading", { name: "Genel asistanla sesli görüşme" })).toBeInTheDocument()
    expect(screen.getByText(NOTE)).toBeInTheDocument()
    // Dar ekranda simge notun yerini almaz
    expect(icon()).toHaveClass("max-sm:hidden")
    await back()
    open()
    expectClean()
  })

  it("mikrofon hatasından sonra yeniden açılınca eski hata yok (not 12)", async () => {
    render(<Host voice={{ start: vi.fn(), note: NOTE, call: true }} />)
    open()
    click("Görüşmeyi başlat")
    expect(await screen.findByRole("alert")).toHaveTextContent("Mikrofon bulunamadı")
    expect(screen.getByText(NOTE)).toBeInTheDocument()
    await back()
    open()
    expectClean()
  })

  it("görüşme bittikten sonra yeniden açılınca eski yazı ve durum yok (not 12)", async () => {
    vi.spyOn(PipecatClient.prototype, "initDevices").mockResolvedValue(undefined)
    vi.spyOn(PipecatClient.prototype, "connect").mockResolvedValue({ version: "1" })
    // Sunucu olayları: istemcinin taşıyıcıya verdiği geri çağrılar
    const initialize = vi.spyOn(HisarVoiceTransport.prototype, "initialize")
    const callbacks = () => initialize.mock.calls[0]?.[0].callbacks
    render(<Host voice={{ start: () => Promise.resolve(TICKET), note: NOTE, call: true }} />)
    open()
    click("Görüşmeyi başlat")
    expect(await screen.findByText("Konuşabilirsin")).toBeInTheDocument()
    act(() => callbacks()?.onUserTranscript?.({ text: "Merhaba", final: true, timestamp: "", user_id: "u" }))
    expect(screen.getByText("Merhaba")).toBeInTheDocument()
    act(() => callbacks()?.onDisconnected?.())
    expect(screen.getByText("Görüşme bitti")).toBeInTheDocument()
    expect(screen.getByText(NOTE)).toBeInTheDocument()
    await back()
    open()
    expectClean()
  })

  it("izin beklerken bitirilen görüşme, izin sonradan verilse de başlamaz", async () => {
    let allow = () => {}
    vi.spyOn(PipecatClient.prototype, "initDevices").mockReturnValue(new Promise((resolve) => (allow = resolve)))
    const disconnect = vi.spyOn(PipecatClient.prototype, "disconnect").mockResolvedValue(undefined)
    const start = vi.fn(() => Promise.resolve(TICKET))
    render(<Host voice={{ start, note: NOTE, call: true }} />)
    open()
    click("Görüşmeyi başlat")
    click("Görüşmeyi bitir")
    await screen.findByRole("button", { name: "Sesli görüşme başlat" })
    open()
    await act(async () => allow())
    expect(start).not.toHaveBeenCalled()
    expect(disconnect).toHaveBeenCalledTimes(2) // bitirme ve sonradan açılan mikrofonun bırakılması
    expectClean()
  })

  it("geç gelen izin: gerçek istemciyle mikrofon izi bir kez durdurulur, bilet istenmez", async () => {
    const stop = vi.fn()
    const track = { stop, label: "", getSettings: () => ({}) }
    let grant: (stream: unknown) => void = () => {}
    const getUserMedia = vi.fn(() => new Promise((resolve) => (grant = resolve)))
    Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: { getUserMedia } })
    try {
      const start = vi.fn(() => Promise.resolve(TICKET))
      render(<Host voice={{ start, note: NOTE, call: true }} />)
      open()
      click("Görüşmeyi başlat")
      await waitFor(() => expect(getUserMedia).toHaveBeenCalledTimes(1))
      click("Görüşmeyi bitir")
      await screen.findByRole("button", { name: "Sesli görüşme başlat" })
      expect(stop).not.toHaveBeenCalled()
      await act(async () => grant({ getAudioTracks: () => [track], getTracks: () => [track] }))
      await waitFor(() => expect(stop).toHaveBeenCalledTimes(1))
      expect(start).not.toHaveBeenCalled()
    } finally {
      Reflect.deleteProperty(navigator, "mediaDevices")
    }
  })

  it("izin görüşme kapanırken verilirse de bilet istenmez", async () => {
    let allow = () => {}
    let closed = () => {}
    vi.spyOn(PipecatClient.prototype, "initDevices").mockReturnValue(new Promise((resolve) => (allow = resolve)))
    vi.spyOn(PipecatClient.prototype, "disconnect").mockReturnValue(new Promise((resolve) => (closed = resolve)))
    const start = vi.fn(() => Promise.resolve(TICKET))
    render(<Host voice={{ start, note: NOTE, call: true }} />)
    open()
    click("Görüşmeyi başlat")
    click("Görüşmeyi bitir")
    await act(async () => allow())
    expect(start).not.toHaveBeenCalled()
    await act(async () => closed())
  })
})
