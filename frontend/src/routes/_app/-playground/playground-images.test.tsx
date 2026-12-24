/** Playground › Dene › resim eki (GR): ek düğmesi resmi yalnızca denenen model görüyorsa (`GET /models` `vision`) ve
 * kurum anahtarı açıksa kabul eder; değilse resim yüklenmez, çipte ne yapılacağı yazar (kural sohbetle aynı). */
import { fireEvent, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { availableModelsQueryOptions } from "@/lib/models/api"
import { tenantMeKeys } from "@/lib/tenant-limits/api"
import { me, renderRoute, stubApi, type Routes } from "@/test/app-router"

const ADMIN = me(["studio.assistants.manage", "conversations.chat.use"])
const PAGE = "/playground?assistant=00000000-0000-4000-8000-000000000001"
const tenant = (imageInput: number) => ({
  id: "t1",
  name: "Örnek A.Ş.",
  slug: "ornek",
  general_assistant: true,
  question_insights: false,
  limits: { chat_attachments_per_message: 3, voice_call_retention_days: 30, image_input_allowed: imageInput },
  timezone: "UTC",
})
const STRONG = { role: "strong", name: "Qwen 4", context: 65536, vision: { max_images: 4 } }
const MEDIUM = { role: "medium", name: "Qwen 3", context: 32768, vision: null }
const assistant = (model: string) => ({
  id: "00000000-0000-4000-8000-000000000001",
  slug: "satis",
  name: "Satış raporu asistanı",
  description: "Satış raporlarını okur.",
  template_name: null,
  template_slug: null,
  verified: false,
  access: "edit",
  avatar: null,
  archived_at: null,
  published_version: 1,
  has_unpublished_changes: false,
  template_update: null,
  allowed_groups: [],
  collection_ids: [],
  updated_at: "2026-12-19T10:00:00Z",
  definition: { model, temperature: 0.2, system_prompt: "x", tools: [], voice: null, code_exec: false },
})
const routes = ({ imageInput = 1, model = "strong" } = {}): Routes => ({
  "/tenants/me": tenant(imageInput),
  "/assistants": [assistant(model)],
  "/models": [STRONG, MEDIUM],
  "/conversations": [],
  "/collections": [],
  "/catalog/assistants": [],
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
  sessionStorage.clear() // deneme ayarları sekmede kalır (useSessionState): testler birbirinin modelini okumasın
})

describe("Playground › Dene › resim eki", () => {
  it("görmesiz model: kurum açık olsa da resim yüklenmez, çipte ne yapılacağı yazar", async () => {
    stubApi(routes({ model: "medium" }))
    const opened = spyUploads()
    await renderRoute(PAGE, ADMIN)
    await screen.findByRole("button", { name: "Dosya ekle" })
    const input = await pickImage()
    expect(input.accept).not.toContain(".png")
    expect(opened).toEqual([])
    expect(screen.getByRole("list", { name: "Eklenen dosyalar" })).toHaveTextContent("Bu asistan resim okuyamıyor.")
  })

  it("kurumda kapalı: model görse de resim yüklenmez ve kurum yöneticisine yönlendirir", async () => {
    stubApi(routes({ imageInput: 0 }))
    const opened = spyUploads()
    await renderRoute(PAGE, ADMIN)
    await screen.findByRole("button", { name: "Dosya ekle" })
    await pickImage()
    expect(opened).toEqual([])
    expect(screen.getByRole("list", { name: "Eklenen dosyalar" })).toHaveTextContent(
      "Kurumunuzda sohbette resim kapalı."
    )
  })

  it("kurum yanıtında kısıt yoksa kapalı sayılır (önerilen varsayılana düşmez)", async () => {
    const limits = { chat_attachments_per_message: 3, voice_call_retention_days: 30 }
    stubApi({ ...routes(), "/tenants/me": { ...tenant(1), limits } })
    const opened = spyUploads()
    const { queryClient } = await renderRoute(PAGE, ADMIN)
    // Kurum ve model yanıtları gelmeden de "Dosya ekle" görünür: önce ikisi yüklenmiş olmalı
    await waitFor(() => {
      expect(queryClient.getQueryData(tenantMeKeys.me)).toBeDefined()
      expect(queryClient.getQueryData(availableModelsQueryOptions.queryKey)).toBeDefined()
    })
    await screen.findByRole("button", { name: "Dosya ekle" })
    await pickImage()
    expect(opened).toEqual([])
    expect(screen.getByRole("list", { name: "Eklenen dosyalar" })).toHaveTextContent(
      "Kurumunuzda sohbette resim kapalı."
    )
  })

  it("görme modeli ve kurum açık: seçicide resim, resim yüklenir", async () => {
    stubApi(routes())
    const opened = spyUploads()
    await renderRoute(PAGE, ADMIN)
    await screen.findByRole("button", { name: "Dosya veya resim ekle" })
    const input = await pickImage()
    expect(input.accept).toContain(".png")
    expect(opened).toEqual([expect.stringMatching(/\/chat\/attachments$/)])
  })

  it("karar denenen modelden: kayıtlı görmesiz modelden görme modeline geçince resim açılır", async () => {
    stubApi(routes({ model: "medium" }))
    await renderRoute(PAGE, ADMIN)
    await screen.findByRole("button", { name: "Dosya ekle" })
    const user = userEvent.setup()
    await user.click(screen.getByRole("button", { name: "Ayarlar" }))
    await user.selectOptions(await screen.findByRole("combobox", { name: "Model" }), "strong")
    await user.keyboard("{Escape}")
    expect(await screen.findByRole("button", { name: "Dosya veya resim ekle" })).toBeInTheDocument()
  })
})

/** Uzun ileti (GSA Kabul 6): Dene'de de sınır kurumdan, aşımda Gönder kapalı; düzen aynı (ataç düğmesi). */
describe("Playground › Dene › ileti sınırı", () => {
  it("kurumun sınırı uygulanır", async () => {
    const limits = { ...tenant(1).limits, chat_message_max_chars: 2000 }
    stubApi({ ...routes(), "/tenants/me": { ...tenant(1), limits } })
    const { queryClient } = await renderRoute(PAGE, ADMIN)
    await waitFor(() => expect(queryClient.getQueryData(tenantMeKeys.me)).toBeDefined())
    const box = await screen.findByRole("textbox", { name: "Asistanı dene" })
    fireEvent.change(box, { target: { value: "a".repeat(2001) } })
    expect(await screen.findByText("1 karakter fazla")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Gönder" })).toBeDisabled()
    expect(screen.getByRole("button", { name: /^Dosya/ })).toBeInTheDocument() // ataç aynen, "+" yok
    expect(screen.queryByRole("button", { name: "Ekle" })).toBeNull()
  })
})
