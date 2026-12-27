/** Sohbet ekranı › resim eki (GR adım 13): ek düğmesi resmi yalnızca hedef görüyorsa, kurum anahtarı açıksa ve genel
 * sohbette dosya ekleme açıksa kabul eder; değilse resim yüklenmez, çipte ne yapılacağı yazar. */
import { screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute, stubApi, type Routes } from "@/test/app-router"

const MEMBER = me(["conversations.chat.use"])
/** "+" menüsünün ek satırı (GSA Kabul 3): menü açılır, satır adıyla bulunur. */
async function menuRow(name: string) {
  await userEvent.click(await screen.findByRole("button", { name: "Ekle" }))
  return screen.findByRole("menuitem", { name: new RegExp(`^${name}`) })
}
const tenant = (imageInput: number) => ({
  id: "t1",
  name: "Örnek A.Ş.",
  slug: "ornek",
  general_assistant: true,
  question_insights: false,
  limits: { chat_attachments_per_message: 3, voice_call_retention_days: 30, image_input_allowed: imageInput },
  timezone: "UTC",
})
const GENERAL = {
  enabled: true,
  instructions: "",
  changed_by: null,
  changed_at: null,
  code_exec: false,
  file_upload: true,
  documents: false,
  user_memory: true,
  web_search: false,
  image_input: true,
}
const assistant = (imageInput: boolean) => ({
  id: "a-1",
  slug: "satis",
  name: "Satış raporu asistanı",
  description: "Satış raporlarını okur.",
  published_version: 1,
  code_exec: false,
  voice: false,
  example_questions: [],
  image_input: imageInput,
})
const routes = ({ imageInput = 1, general = GENERAL, sees = true } = {}): Routes => ({
  "/tenants/me": tenant(imageInput),
  "/assistants": [assistant(sees)],
  "/conversations": [],
  "/tenants/me/general-assistant": general,
})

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
async function pickImage() {
  const input = document.querySelector<HTMLInputElement>('input[type="file"]')
  if (!input) throw new Error("dosya seçici yok")
  await userEvent
    .setup({ applyAccept: false })
    .upload(input, new File([new Uint8Array([137, 80])], "ekran.png", { type: "image/png" }))
  return input
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Sohbet › resim eki", () => {
  it("genel sohbet görüyor ve kurumda açık: seçicide resim, not resmin saklanmasını söyler, resim yüklenir", async () => {
    stubApi(routes())
    const opened = spyUploads()
    await renderRoute("/chat?assistant=general", MEMBER)
    await menuRow("Dosya veya resim ekle")
    await userEvent.keyboard("{Escape}")
    await userEvent.click(screen.getByRole("button", { name: "Verilerin nasıl saklanır" }))
    expect(
      within(await screen.findByRole("dialog", { name: "Verilerin nasıl saklanır" })).getByText(
        "Eklediğin resim bu sohbetle saklanır, sohbet silinince silinir."
      )
    ).toBeInTheDocument()
    await userEvent.keyboard("{Escape}")
    const input = await pickImage()
    expect(input.accept).toContain(".png")
    expect(opened).toEqual([expect.stringMatching(/\/chat\/attachments$/)])
  })

  it("kurumda kapalı: seçici yalnız dosya, resim yüklenmez ve kurum yöneticisine yönlendirir", async () => {
    stubApi(routes({ imageInput: 0 }))
    const opened = spyUploads()
    await renderRoute("/chat?assistant=general", MEMBER)
    await menuRow("Dosya ekle")
    await userEvent.keyboard("{Escape}")
    // Dosya notu var, resim notu yok: pencere açılır, içinde resim maddesi yok
    await userEvent.click(screen.getByRole("button", { name: "Verilerin nasıl saklanır" }))
    expect(await screen.findByRole("dialog", { name: "Verilerin nasıl saklanır" })).toHaveTextContent(
      /Eklediğin dosyanın metni/
    )
    expect(screen.queryByText(/Eklediğin resim/)).toBeNull()
    await userEvent.keyboard("{Escape}")
    const input = await pickImage()
    expect(input.accept).not.toContain(".png")
    expect(opened).toEqual([])
    expect(screen.getByRole("list", { name: "Eklenen dosyalar" })).toHaveTextContent(
      "Kurumunuzda sohbette resim kapalı. Kurum yöneticisi Ayarlar › Kurum bölümünden açabilir."
    )
  })

  it("görmesiz asistan: kurum açık olsa da resim yüklenmez, başka asistan seçmeyi söyler", async () => {
    stubApi(routes({ sees: false }))
    const opened = spyUploads()
    await renderRoute("/chat?assistant=a-1", MEMBER)
    await menuRow("Dosya ekle")
    await userEvent.keyboard("{Escape}")
    await pickImage()
    expect(opened).toEqual([])
    expect(screen.getByRole("list", { name: "Eklenen dosyalar" })).toHaveTextContent(
      "Bu asistan resim okuyamıyor. Resmi kaldır ya da resim okuyabilen bir asistan seç."
    )
  })

  it("resim okuyan asistan ve kurum açık: seçicide resim", async () => {
    stubApi(routes())
    await renderRoute("/chat?assistant=a-1", MEMBER)
    expect(await menuRow("Dosya veya resim ekle")).toBeInTheDocument()
  })

  it("genel sohbette dosya ekleme kapalıysa resim de eklenmez (ek düğmesi yok)", async () => {
    stubApi(routes({ general: { ...GENERAL, file_upload: false } }))
    await renderRoute("/chat?assistant=general", MEMBER)
    await screen.findByRole("textbox", { name: "Mesajın" })
    expect(screen.queryByRole("button", { name: "Ekle" })).toBeNull()
    expect(document.querySelector('input[type="file"]')).toBeNull()
  })
})
