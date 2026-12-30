/** Sohbet ekranı › genel asistan (GY kabul 1–3): ek düğmesi, ham dosya ve belge metni genel sohbet anahtarlarından. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { PipecatClient } from "@pipecat-ai/client-js"
import { afterEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute, stubApi, type Routes } from "@/test/app-router"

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
  code_exec: true,
  file_upload: true,
  documents: false,
  user_memory: true,
  web_search: false,
}
const ATTACHMENT = { id: "a1", name: "satis.xlsx", chars: 120, truncated: false }

const routes = (general: object): Routes => ({
  "/tenants/me": TENANT,
  "/assistants": [],
  "/conversations": [],
  "/tenants/me/general-assistant": general,
  "/chat/attachments": ATTACHMENT,
})
/** Yayımlı asistan; tanıtımı `description` */
const ASSISTANT = {
  id: "a-1",
  slug: "satis",
  name: "Satış raporu asistanı",
  description: "Satış raporlarını okur.",
  published_version: 1,
  code_exec: false,
  voice: false,
  example_questions: [],
  image_input: false,
}
/** "+" menüsü (GSA Kabul 3): ek satırı menüde */
const PLUS = "Ekle"
/** Saklama notlarının penceresi (SBN): düğme açar, pencere aynı adla bulunur */
const NOTES = "Verilerin nasıl saklanır"
const openNotes = async () => {
  await userEvent.click(await screen.findByRole("button", { name: NOTES }))
  return screen.findByRole("dialog", { name: NOTES })
}

/** Yükleme XHR ile (`apiUpload`): açılan adresler kaydedilir, istek gönderilmez. */
function spyUploads() {
  const opened: string[] = []
  vi.spyOn(XMLHttpRequest.prototype, "open").mockImplementation((_method: string, url: string | URL) => {
    opened.push(String(url))
  })
  vi.spyOn(XMLHttpRequest.prototype, "setRequestHeader").mockImplementation(() => {})
  vi.spyOn(XMLHttpRequest.prototype, "send").mockImplementation(() => {})
  return opened
}
const upload = async () => {
  const input = document.querySelector<HTMLInputElement>('input[type="file"]')
  expect(input).not.toBeNull()
  if (input) await userEvent.upload(input, new File(["a;b"], "satis.xlsx"))
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Sohbet › genel asistan yetenekleri", () => {
  it("kod ve dosya açıkken ek ham olarak yüklenir (raw=true)", async () => {
    stubApi(routes(GENERAL))
    const opened = spyUploads()
    await renderRoute(PAGE, MEMBER)
    await screen.findByRole("button", { name: PLUS })
    await upload()
    await waitFor(() => expect(opened).toEqual([expect.stringMatching(/\/chat\/attachments\?raw=true$/)]))
  })

  it("kod kapalıysa ek yalnızca metin olarak (raw yok)", async () => {
    stubApi(routes({ ...GENERAL, code_exec: false }))
    const opened = spyUploads()
    await renderRoute(PAGE, MEMBER)
    await screen.findByRole("button", { name: PLUS })
    await upload()
    await waitFor(() => expect(opened).toEqual([expect.stringMatching(/\/chat\/attachments$/)]))
  })

  it("dosya ekleme kapalıysa ek düğmesi yok", async () => {
    stubApi(routes({ ...GENERAL, file_upload: false }))
    await renderRoute(PAGE, MEMBER)
    await screen.findByRole("textbox", { name: "Mesajın" })
    expect(screen.queryByRole("button", { name: PLUS })).toBeNull()
    expect(document.querySelector('input[type="file"]')).toBeNull()
  })
})

/** Genel asistanın boş sohbetinde tanıtım cümlesi yok (SBN Kabul 4); seçicideki belge ipucu kalır. Göçte `documents`
 * açık başlar ama bağ boştur; ipucu, bağ yokken ve kişi bağlı koleksiyonu göremezken de doğru olmalı. */
describe("Sohbet › genel asistan tanıtımı ve seçici ipucu", () => {
  const INTRO_DOCS =
    "Genel asistan yazma, özetleme, çeviri ve genel sorularda yardım eder; kurum genel sohbete belge bağladıysa erişebildiklerinde de arar. Bir konuya özel sorular için ilgili asistanı seç."
  const INTRO_NO_DOCS =
    "Genel asistan yazma, özetleme, çeviri ve genel sorularda yardım eder. Kurumunun dokümanlarına erişmez; kuruma özgü sorular için bir asistan seç."
  const noIntro = async () => {
    await screen.findByRole("heading", { name: "Merhaba, bugün ne yapalım?" })
    expect(screen.queryByText(INTRO_DOCS)).toBeNull()
    expect(screen.queryByText(INTRO_NO_DOCS)).toBeNull()
  }

  it("belge araması açıkken tanıtım yok; seçici ipucu belgeli", async () => {
    stubApi(routes({ ...GENERAL, documents: true }))
    await renderRoute(PAGE, MEMBER)
    await noIntro()
    await userEvent.click(screen.getByRole("button", { name: "Kiminle konuşacağını seç" }))
    expect(
      screen.getByRole("option", { name: /Yazı, özet, çeviri; kurum belge bağladıysa erişebildiklerinde de arar/ })
    ).toBeInTheDocument()
    expect(screen.queryByText(/kurumunun genel sohbete bağladığı belgelerde de arar/)).toBeNull()
  })

  it("belge araması kapalıyken tanıtım yok; seçici ipucu belgesiz", async () => {
    stubApi(routes(GENERAL))
    await renderRoute(PAGE, MEMBER)
    await noIntro()
    await userEvent.click(screen.getByRole("button", { name: "Kiminle konuşacağını seç" }))
    expect(
      screen.getByRole("option", { name: /Yazı, özet, çeviri; kurum belgelerine bağlı değil/ })
    ).toBeInTheDocument()
    expect(screen.queryByText(/erişebildiklerinde de arar/)).toBeNull()
  })

  it("asistan hedefinde tanıtım asistanın açıklaması", async () => {
    stubApi({ ...routes(GENERAL), "/assistants": [ASSISTANT] })
    await renderRoute("/chat?assistant=a-1", MEMBER)
    await screen.findByRole("heading", { name: "Merhaba, bugün ne yapalım?" })
    expect(screen.getByText("Satış raporlarını okur.")).toBeInTheDocument()
  })
})

/** Yazdırma ve sesli görüşme (GSA Kabul 4–5): ses izni, kurulum ve kurum anahtarıyla görünür. */
describe("Sohbet › ses düğmeleri", () => {
  const VOICE = me(["conversations.chat.use", "voice.use"])
  const speech = (general: object, stt = true): Routes => ({
    ...routes(general),
    "/voice/availability": { stt, tts: true },
    "/voice/agent/sessions": { path: "/voice-agent/ws", token: "x", sample_rate_in: 16000, sample_rate_out: 24000 },
  })
  const browserCanRecord = () => {
    vi.stubGlobal("MediaRecorder", class {})
    Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: { getUserMedia: vi.fn() } })
  }
  const stubCall = () => ({
    devices: vi.spyOn(PipecatClient.prototype, "initDevices").mockResolvedValue(undefined),
    connect: vi.spyOn(PipecatClient.prototype, "connect").mockReturnValue(new Promise(() => {})),
  })
  /** Bilet isteklerinin ayarı; sahte fetch'in tipi tek parametreli, gövde ikinci argümanda */
  const ticketsOf = (fetch: ReturnType<typeof stubApi>) => () =>
    fetch.mock.calls.filter(([url]) => url.includes("/voice/agent/sessions")).map((call: unknown[]) => call[1])
  afterEach(() => Reflect.deleteProperty(navigator, "mediaDevices"))

  it("ses izni, konuşma tanıma ve genel sesli görüşme açıkken iki düğme", async () => {
    browserCanRecord()
    stubApi(speech({ ...GENERAL, voice_call: true }))
    await renderRoute(PAGE, VOICE)
    expect(await screen.findByRole("button", { name: "Konuşarak yaz" })).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Sesli görüşme başlat" })).toBeInTheDocument()
  })

  it('görüşme notu görüşmeden önce "Verilerin nasıl saklanır" penceresinde; düğme yalnız notu açar, "Görüşmeyi başlat" genel hedefle bilet ister (security şart 10, SBN şart 6, GDS şart 1)', async () => {
    browserCanRecord()
    // jsdom'da ses aygıtı ve WebSocket yok: aygıt açılışı geçer, bağlantı kurulmaz (bilet isteği ölçülür)
    const { devices, connect } = stubCall()
    const fetch = stubApi(speech({ ...GENERAL, voice_call: true }))
    const tickets = ticketsOf(fetch)
    await renderRoute(PAGE, VOICE)
    const call = await screen.findByRole("button", { name: "Sesli görüşme başlat" })
    // (a) görüşme düğmesine basmadan önce düğme görünür; (b) pencerede not tam metin
    const notes = await openNotes()
    expect(
      within(notes).getByText(
        "Sesli görüşmenin yazısı denetim için 30 gün saklanır; kurumunda görüşme kayıtlarını görme yetkisi olanlar okuyabilir."
      )
    ).toBeInTheDocument()

    // (c) pencere kapanır; düğmeye basınca not görünür, mikrofon ve bilet henüz istenmedi
    await userEvent.keyboard("{Escape}")
    expect(screen.queryByRole("dialog", { name: NOTES })).toBeNull()
    await userEvent.click(call)
    expect(
      await screen.findByText(/kurumunda görüşme kayıtlarını görme yetkisi olanlar okuyabilir, ses saklanmaz/)
    ).toBeInTheDocument()
    expect(screen.getByText(/belge araması ve öteki yetenekler olmadan çalışır/)).toBeInTheDocument()
    expect(screen.getByRole("heading", { name: "Genel asistanla sesli görüşme" })).toBeInTheDocument()
    const begin = screen.getByRole("button", { name: "Görüşmeyi başlat" })
    expect(begin).toHaveAccessibleDescription(
      "Genel sohbetin sesli görüşmesi belge araması ve öteki yetenekler olmadan çalışır ve bu sohbete yazılmaz; yazısı denetim için 30 gün saklanır ve kurumunda görüşme kayıtlarını görme yetkisi olanlar okuyabilir, ses saklanmaz."
    )
    await new Promise((resolve) => setTimeout(resolve))
    expect(devices).not.toHaveBeenCalled()
    expect(navigator.mediaDevices.getUserMedia).not.toHaveBeenCalled()
    expect(tickets()).toHaveLength(0)

    // (d) Görüşmeyi başlat: mikrofon ve bilet birer kez, genel hedefle; not durur
    await userEvent.click(begin)
    await waitFor(() => expect(connect).toHaveBeenCalledTimes(1))
    expect(devices).toHaveBeenCalledTimes(1)
    expect(tickets()).toEqual([expect.objectContaining({ method: "POST", body: JSON.stringify({ general: true }) })])
    expect(screen.getByText(/okuyabilir, ses saklanmaz/)).toBeInTheDocument()
  })

  it("asistan hedefinde de iki adım: not önce, mikrofon ve bilet Görüşmeyi başlat'ta (GDS şart 1)", async () => {
    browserCanRecord()
    const { devices, connect } = stubCall()
    const fetch = stubApi({ ...speech(GENERAL), "/assistants": [{ ...ASSISTANT, voice: true }] })
    const tickets = ticketsOf(fetch)
    await renderRoute("/chat?assistant=a-1", VOICE)
    await userEvent.click(await screen.findByRole("button", { name: "Sesli görüşme başlat" }))
    expect(screen.getByRole("heading", { name: `${ASSISTANT.name} ile sesli görüşme` })).toBeInTheDocument()
    expect(
      screen.getByText(
        "Sesli görüşme yayındaki sürümle yapılır ve bu sohbete yazılmaz; yazısı denetim için 30 gün saklanır, ses saklanmaz."
      )
    ).toBeInTheDocument()
    await new Promise((resolve) => setTimeout(resolve))
    expect(devices).not.toHaveBeenCalled()
    expect(tickets()).toHaveLength(0)
    await userEvent.click(screen.getByRole("button", { name: "Görüşmeyi başlat" }))
    await waitFor(() => expect(connect).toHaveBeenCalledTimes(1))
    expect(devices).toHaveBeenCalledTimes(1)
    expect(tickets()).toHaveLength(1)
  })

  it("genel sohbette görüşme kapalıysa saklama notu da yok; başka not da yoksa düğme yok", async () => {
    browserCanRecord()
    stubApi(speech(GENERAL))
    await renderRoute(PAGE, VOICE)
    await screen.findByRole("button", { name: "Konuşarak yaz" })
    // Dosya notu var: pencere açılır, görüşme notu içinde yok
    const notes = await openNotes()
    expect(notes).toHaveTextContent(/Eklediğin dosyanın metni/)
    expect(screen.queryByText(/Sesli görüşmenin yazısı/)).toBeNull()
  })

  it('görüşme ve dosya ekleme kapalıysa "Verilerin nasıl saklanır" düğmesi yok', async () => {
    browserCanRecord()
    stubApi(speech({ ...GENERAL, file_upload: false }))
    await renderRoute(PAGE, VOICE)
    await screen.findByRole("button", { name: "Konuşarak yaz" })
    expect(screen.queryByRole("button", { name: NOTES })).toBeNull()
  })

  it("genel asistanda sesli görüşme kapalıysa yalnız yazdırma", async () => {
    browserCanRecord()
    stubApi(speech(GENERAL))
    await renderRoute(PAGE, VOICE)
    expect(await screen.findByRole("button", { name: "Konuşarak yaz" })).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Sesli görüşme başlat" })).toBeNull()
  })

  it("konuşma tanıma kurulumda kapalıysa yazdırma yok", async () => {
    browserCanRecord()
    stubApi(speech({ ...GENERAL, voice_call: true }, false))
    await renderRoute(PAGE, VOICE)
    expect(await screen.findByRole("button", { name: "Sesli görüşme başlat" })).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Konuşarak yaz" })).toBeNull()
  })

  it("ses izni yoksa ikisi de yok; kurulum durumu sorulmaz", async () => {
    browserCanRecord()
    const fetch = stubApi(speech({ ...GENERAL, voice_call: true }))
    await renderRoute(PAGE, MEMBER)
    await screen.findByRole("textbox", { name: "Mesajın" })
    expect(screen.queryByRole("button", { name: "Konuşarak yaz" })).toBeNull()
    expect(screen.queryByRole("button", { name: "Sesli görüşme başlat" })).toBeNull()
    expect(fetch.mock.calls.some(([url]) => String(url).includes("/voice/availability"))).toBe(false)
  })
})

/** Saklama notları (SBN, security şart 3 ve 6): asistan hedefinde soru konuları notu (ADR-033) pencerede tam metin. */
describe("Sohbet › Verilerin nasıl saklanır", () => {
  it("asistan hedefinde soru konuları notu ve dosya notu ayrı maddeler, metinler aynen", async () => {
    stubApi({ ...routes(GENERAL), "/tenants/me": { ...TENANT, question_insights: true }, "/assistants": [ASSISTANT] })
    await renderRoute("/chat?assistant=a-1", MEMBER)
    const notes = await openNotes()
    expect(
      within(notes)
        .getAllByRole("listitem")
        .map((li) => li.textContent)
    ).toEqual([
      "Kurumun, sorularını kişisel veriler maskelenerek konu istatistiği için kısa süre saklıyor; kimin sorduğu gösterilmez.",
      "Eklediğin dosyanın metni bu sohbetle saklanır; dosyanın kendisi saklanmaz.",
    ])
  })

  it("koşu ayrıntısı kaydediliyorsa genel hedefte de not ve geçmiş çekmecesinde aynı cümle (KAY)", async () => {
    stubApi({ ...routes(GENERAL), "/tenants/me": { ...TENANT, run_detail: true } })
    await renderRoute("/chat?assistant=general", MEMBER)
    const text =
      /^Kurumun, asistanların çalıştırdığı komutları, aramaları ve sonuçlarını .* Sohbetini silsen de bu kayıt süresi dolana kadar kalır\.$/
    expect(within(await openNotes()).getAllByRole("listitem")[0]).toHaveTextContent(text)
    await userEvent.keyboard("{Escape}")
    await userEvent.click(screen.getByRole("button", { name: "Geçmişi aç" }))
    expect(await screen.findByRole("dialog", { name: "Sohbetler" })).toHaveAccessibleDescription(
      /^Sohbetlerini yalnızca sen görürsün\. Kurumun, asistanların .* bu kayıt süresi dolana kadar kalır\./
    )
  })
})
