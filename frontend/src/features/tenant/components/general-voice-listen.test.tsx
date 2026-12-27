/** Görüşme sesi seçicisinde "Dinle" (GSS Kabul 5): doğru uca gövdesiz POST ve Blob oynatılır; aynı anda tek ses;
 * ikinci basış durdurur; sökülünce nesne adresi bırakılır; 429'da saatlik dinleme sınırı; `voice.use` yoksa düğme yok;
 * örneksiz "default" için düğme yok. Gerçek rota ağacıyla (paylaşılan seçici ayrıca doğrudan). */
import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest"

import { VoicePicker } from "@/components/shared/voice-picker"
import { apiError, me, renderRoute, stubApi, type Routes } from "@/test/app-router"

const PAGE = "/settings?section=assistants"
const SETTINGS = "/tenants/me/general-assistant"
const MANAGER = me(["studio.assistants.manage", "voice.use"])
const NO_LISTEN = me(["studio.assistants.manage"])
const BASE = { enabled: true, instructions: "", changed_by: null, changed_at: null, documents: false, voice_call: true }
const voice = (id: string, name: string) => ({
  id,
  name,
  description: "",
  kind: "preset" as const,
  language: "tr",
  tags: [],
})
const LIST = [voice("default", "Varsayılan"), voice("duru", "Duru"), voice("ebru", "Ebru")]
const WAV = { status: 200, body: "RIFF" }

/** jsdom'da ses yok: oynatılan her ses kaydedilir. */
class FakeAudio {
  static all: FakeAudio[] = []
  onended: (() => void) | null = null
  paused = true
  src: string
  constructor(src: string) {
    this.src = src
    FakeAudio.all.push(this)
  }
  play() {
    this.paused = false
    return Promise.resolve()
  }
  pause() {
    this.paused = true
  }
}
let urls = 0
const revoke = vi.fn()
const original = { createObjectURL: URL.createObjectURL, revokeObjectURL: URL.revokeObjectURL }

// Ayarlar sayfasının parçası önceden yüklenir: soğuk dönüşüm ilk vakanın süresini yemesin (tam koşuda)
beforeAll(async () => {
  await import("@/routes/_app/-settings/settings-page")
})

beforeEach(() => {
  FakeAudio.all = []
  urls = 0
  revoke.mockClear()
  vi.stubGlobal("Audio", FakeAudio)
  Object.assign(URL, { createObjectURL: () => `blob:ses-${++urls}`, revokeObjectURL: revoke })
})
afterEach(() => {
  vi.unstubAllGlobals()
  Object.assign(URL, original)
})

const full = (over: Routes = {}): Routes => ({
  [SETTINGS]: BASE,
  "/tenants/me/general-assistant/collections": { collection_ids: [] },
  "/collections": [],
  "/voice/voices": LIST,
  "/voice/library": [],
  "/voice/voices/duru/preview": WAV,
  "/voice/voices/ebru/preview": WAV,
  ...over,
})
const picker = async () => within(await screen.findByRole("radiogroup", { name: "Görüşme sesi" }))
const posts = (fetch: ReturnType<typeof stubApi>) =>
  fetch.mock.calls
    .filter(([, init]: unknown[]) => (init as RequestInit | undefined)?.method === "POST")
    .map(([url]: unknown[]) => String(url))

describe("Görüşme sesi › Dinle", () => {
  it("doğru uca gider ve oynar; ikinci basış durdurur ve adresi bırakır; seçim değişmez", async () => {
    const fetch = stubApi(full())
    await renderRoute(PAGE, MANAGER)
    const group = await picker()
    await userEvent.click(group.getByRole("button", { name: "Ebru sesini dinle" }))
    await waitFor(() => expect(FakeAudio.all).toHaveLength(1))
    expect(posts(fetch)).toEqual(["/api/voice/voices/ebru/preview"])
    expect(FakeAudio.all[0].src).toBe("blob:ses-1")
    expect(FakeAudio.all[0].paused).toBe(false)
    expect(group.getByRole("radio", { name: /Duru/ })).toBeChecked()

    await userEvent.click(await group.findByRole("button", { name: "Ebru sesini durdur" }))
    expect(FakeAudio.all[0].paused).toBe(true)
    expect(revoke).toHaveBeenCalledWith("blob:ses-1")
    expect(group.getByRole("button", { name: "Ebru sesini dinle" })).toBeInTheDocument()
  })

  it("aynı anda tek ses: yeni dinleme öncekini durdurur; bitince düğme geri döner", async () => {
    stubApi(full())
    await renderRoute(PAGE, MANAGER)
    const group = await picker()
    await userEvent.click(group.getByRole("button", { name: "Duru sesini dinle" }))
    await waitFor(() => expect(FakeAudio.all).toHaveLength(1))
    await userEvent.click(group.getByRole("button", { name: "Ebru sesini dinle" }))
    await waitFor(() => expect(FakeAudio.all).toHaveLength(2))
    expect(FakeAudio.all[0].paused).toBe(true)
    expect(revoke).toHaveBeenCalledWith("blob:ses-1")
    expect(await group.findByRole("button", { name: "Ebru sesini durdur" })).toBeInTheDocument()
    expect(group.getByRole("button", { name: "Duru sesini dinle" })).toBeInTheDocument()

    FakeAudio.all[1].onended?.()
    expect(await group.findByRole("button", { name: "Ebru sesini dinle" })).toBeInTheDocument()
    expect(revoke).toHaveBeenCalledWith("blob:ses-2")
  })

  it("sökülünce çalan ses durur ve adres bırakılır", async () => {
    stubApi(full())
    const view = await renderRoute(PAGE, MANAGER)
    await userEvent.click((await picker()).getByRole("button", { name: "Duru sesini dinle" }))
    await waitFor(() => expect(FakeAudio.all).toHaveLength(1))
    view.unmount()
    expect(FakeAudio.all[0].paused).toBe(true)
    expect(revoke).toHaveBeenCalledWith("blob:ses-1")
  })

  it("saatlik sınır (429): Türkçe mesaj, ses çalmaz", async () => {
    stubApi(full({ "/voice/voices/ebru/preview": apiError(429, "rate_limited") }))
    await renderRoute(PAGE, MANAGER)
    await userEvent.click((await picker()).getByRole("button", { name: "Ebru sesini dinle" }))
    expect(await screen.findByText("Saatlik dinleme sınırına ulaştın; biraz sonra yeniden dene.")).toBeInTheDocument()
    expect(FakeAudio.all).toHaveLength(0)
  })

  it("voice.use izni yoksa düğme yok", async () => {
    stubApi(full())
    await renderRoute(PAGE, NO_LISTEN)
    const group = await picker()
    expect(group.queryByRole("button", { name: /sesini dinle/ })).toBeNull()
  })

  it('örneksiz "default" için düğme yok (paylaşılan seçici)', () => {
    const listen = { state: null, toggle: vi.fn(() => Promise.resolve()) }
    render(
      <>
        <span id="l">Ses</span>
        <VoicePicker voices={LIST} value="duru" onValueChange={() => {}} labelledBy="l" listen={listen} />
      </>
    )
    expect(screen.getByRole("radio", { name: /Varsayılan/ })).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Varsayılan sesini dinle" })).toBeNull()
    expect(screen.getAllByRole("button", { name: /sesini dinle/ })).toHaveLength(2)
  })
})
