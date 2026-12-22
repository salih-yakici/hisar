/** Mikrofonla yazdırma ve "+" menüsü (GSA Kabul 3–4): Sohbet ekranının yazma alanı (`welcome` düzeni). */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { ApiError } from "@/lib/api-error"
import { transcribe } from "@/lib/speech/api"
import { ChatConversation } from "./chat-conversation"
import type { ChatAttachments } from "./conversation-types"

vi.mock("@/lib/speech/api", async (original) => ({
  ...(await original<typeof import("@/lib/speech/api")>()),
  transcribe: vi.fn(),
}))
const transcribeMock = vi.mocked(transcribe)

/** Tarayıcı kaydedicisi: `stop` kaydı bitirir, `onstop` çağrılır. */
class FakeRecorder {
  static last: FakeRecorder | null = null
  mimeType = "audio/webm"
  ondataavailable: ((e: { data: Blob }) => void) | null = null
  onstop: (() => void) | null = null
  stream: { getTracks: () => { stop: () => void }[] }
  constructor(stream: FakeRecorder["stream"]) {
    this.stream = stream
    FakeRecorder.last = this
  }
  start() {}
  stop() {
    this.ondataavailable?.({ data: new Blob(["ses"], { type: this.mimeType }) })
    this.onstop?.()
  }
}
const trackStop = vi.fn()
const STREAM = { getTracks: () => [{ stop: trackStop }] }

function stubMicrophone(allow = true) {
  vi.stubGlobal("MediaRecorder", FakeRecorder)
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: { getUserMedia: allow ? vi.fn(async () => STREAM) : vi.fn(async () => Promise.reject(new Error("no"))) },
  })
}

function renderChat(over: { attachments?: ChatAttachments; dictation?: boolean } = {}) {
  const send = vi.fn()
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <ChatConversation
        send={send}
        intro="giriş"
        label="Mesajın"
        welcome={<h2>Merhaba</h2>}
        dictation={over.dictation ?? true}
        attachments={over.attachments}
      />
    </QueryClientProvider>
  )
  return { send, unmount: view.unmount, box: () => screen.getByRole("textbox", { name: "Mesajın" }) }
}

const dictate = () => screen.getByRole("button", { name: "Konuşarak yaz" })

beforeEach(() => {
  transcribeMock.mockReset()
  trackStop.mockClear()
  FakeRecorder.last = null
  sessionStorage.clear()
  localStorage.clear()
})
afterEach(() => {
  vi.unstubAllGlobals()
  Reflect.deleteProperty(navigator, "mediaDevices")
})

describe("Yazdırma (GSA Kabul 4)", () => {
  it("tarayıcı kaydı desteklemiyorsa düğme yok", () => {
    vi.stubGlobal("MediaRecorder", undefined)
    Reflect.deleteProperty(window, "MediaRecorder")
    renderChat()
    expect(screen.queryByRole("button", { name: "Konuşarak yaz" })).toBeNull()
  })

  it("yazdırma kapalı sohbette düğme yok", () => {
    stubMicrophone()
    renderChat({ dictation: false })
    expect(screen.queryByRole("button", { name: "Konuşarak yaz" })).toBeNull()
  })

  it("kayıt: süre ve canlı duyuru; Bitir'de döküm yazma alanına eklenir, gönderilmez", async () => {
    stubMicrophone()
    transcribeMock.mockResolvedValue({ text: " yıllık izin kaç gün " })
    const { send, box } = renderChat()
    await userEvent.type(box(), "Soru:")
    await userEvent.click(dictate())
    expect(await screen.findByRole("status")).toHaveTextContent("Dinliyorum…")
    expect(dictate()).toHaveAttribute("aria-pressed", "true")
    expect(screen.getByText("0:00")).toBeInTheDocument()

    await userEvent.click(screen.getByRole("button", { name: "Bitir" }))
    await waitFor(() => expect(box()).toHaveValue("Soru: yıllık izin kaç gün"))
    expect(transcribeMock).toHaveBeenCalledOnce()
    expect(transcribeMock.mock.calls[0][0].file).toBeInstanceOf(File)
    expect(send).not.toHaveBeenCalled()
    // Mikrofon bırakılır; ses ve döküm tarayıcı deposuna yazılmaz
    expect(trackStop).toHaveBeenCalled()
    expect(sessionStorage.length).toBe(0)
    expect(localStorage.length).toBe(0)
  })

  it("kayıt sürerken ekran kapanırsa mikrofon bırakılır, ses yazıya dökülmeye gitmez", async () => {
    stubMicrophone()
    const { unmount } = renderChat()
    await userEvent.click(dictate())
    await screen.findByRole("status")
    const recorder = FakeRecorder.last
    unmount()
    expect(trackStop).toHaveBeenCalled()
    // Tarayıcı izler durunca kaydedicinin bitiş olayını yine verir
    await act(async () => recorder?.stop())
    expect(transcribeMock).not.toHaveBeenCalled()
  })

  it("İptal: kayıt atılır, yazıya dökülmez", async () => {
    stubMicrophone()
    renderChat()
    await userEvent.click(dictate())
    await userEvent.click(await screen.findByRole("button", { name: "İptal" }))
    expect(screen.queryByRole("status")).toBeNull()
    expect(transcribeMock).not.toHaveBeenCalled()
    expect(trackStop).toHaveBeenCalled()
  })

  it("mikrofon izni reddedilirse ne yapılacağını söyler", async () => {
    stubMicrophone(false)
    renderChat()
    await userEvent.click(dictate())
    expect(await screen.findByRole("alert")).toHaveTextContent(/Mikrofon izni verilmedi/)
  })

  it.each([
    [503, "speech_disabled", /Ses hizmeti bu kurulumda kapalı/],
    [413, "audio_too_large", /Ses dosyası çok büyük/],
  ])("%i %s: Türkçe hata, yazma alanı değişmez", async (status, code, message) => {
    stubMicrophone()
    transcribeMock.mockRejectedValue(new ApiError(status, code, "r"))
    const { box } = renderChat()
    await userEvent.click(dictate())
    await act(async () => FakeRecorder.last?.stop())
    expect(await screen.findByRole("alert")).toHaveTextContent(message)
    expect(box()).toHaveValue("")
  })
})

describe('"+" menüsü (GSA Kabul 3)', () => {
  const attachments = (images?: ChatAttachments["images"]): ChatAttachments => ({
    upload: vi.fn(),
    remove: vi.fn(),
    max: 3,
    images,
  })

  it("klavyeyle açılır; satır dosya seçiciyi açar", async () => {
    const click = vi.spyOn(HTMLInputElement.prototype, "click").mockImplementation(() => {})
    renderChat({ attachments: attachments("allowed"), dictation: false })
    const plus = screen.getByRole("button", { name: "Ekle" })
    expect(screen.queryByRole("button", { name: /Dosya/ })).toBeNull() // ataç yerine "+"
    plus.focus()
    await userEvent.keyboard("{Enter}")
    const row = await screen.findByRole("menuitem", { name: /^Dosya veya resim ekle/ })
    expect(row).toHaveTextContent("PNG, JPEG, WebP")
    expect(screen.getByText("Dosyayı sohbete sürükleyip bırakabilirsin de.")).toBeInTheDocument()
    await userEvent.keyboard("{Enter}")
    expect(click).toHaveBeenCalledOnce()
    click.mockRestore()
  })

  it("resim kapalıysa satır yalnız dosya", async () => {
    renderChat({ attachments: attachments(), dictation: false })
    await userEvent.click(screen.getByRole("button", { name: "Ekle" }))
    expect(await screen.findByRole("menuitem", { name: /^Dosya ekle/ })).not.toHaveTextContent("PNG")
  })

  it("dosya ekleme kapalıysa menü yok", () => {
    renderChat({ dictation: false })
    expect(screen.queryByRole("button", { name: "Ekle" })).toBeNull()
  })

  it("Sohbet ekranı dışında (Dene, koleksiyon) ataç düğmesi aynen", () => {
    render(<ChatConversation send={vi.fn()} intro="giriş" attachments={attachments()} />)
    expect(screen.getByRole("button", { name: "Dosya ekle" })).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Ekle" })).toBeNull()
  })
})
