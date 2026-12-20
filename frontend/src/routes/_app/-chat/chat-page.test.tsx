/** Sohbet ekranı › genel asistan (GY kabul 1–3): ek düğmesi, ham dosya ve belge metni genel sohbet anahtarlarından. */
import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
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
const ATTACH = /Dosya ekle/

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
    await screen.findByRole("button", { name: ATTACH })
    await upload()
    await waitFor(() => expect(opened).toEqual([expect.stringMatching(/\/chat\/attachments\?raw=true$/)]))
  })

  it("kod kapalıysa ek yalnızca metin olarak (raw yok)", async () => {
    stubApi(routes({ ...GENERAL, code_exec: false }))
    const opened = spyUploads()
    await renderRoute(PAGE, MEMBER)
    await screen.findByRole("button", { name: ATTACH })
    await upload()
    await waitFor(() => expect(opened).toEqual([expect.stringMatching(/\/chat\/attachments$/)]))
  })

  it("dosya ekleme kapalıysa ek düğmesi yok", async () => {
    stubApi(routes({ ...GENERAL, file_upload: false }))
    await renderRoute(PAGE, MEMBER)
    await screen.findByRole("textbox", { name: "Mesajın" })
    expect(screen.queryByRole("button", { name: ATTACH })).toBeNull()
    expect(document.querySelector('input[type="file"]')).toBeNull()
  })
})

/** Göçte `documents` açık başlar ama bağ boştur; metin, bağ yokken ve kişi bağlı koleksiyonu göremezken de doğru
 * olmalı (araç yalnızca bağlı ve görünür koleksiyonda verilir). */
describe("Sohbet › genel asistan belge metni", () => {
  it("belge araması açıksa koşullu metin: giriş ve seçici ipucu", async () => {
    stubApi(routes({ ...GENERAL, documents: true }))
    await renderRoute(PAGE, MEMBER)
    expect(
      await screen.findByText(
        "Genel asistan yazma, özetleme, çeviri ve genel sorularda yardım eder; kurum genel sohbete belge bağladıysa erişebildiklerinde de arar. Bir konuya özel sorular için ilgili asistanı seç."
      )
    ).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Kiminle konuşacağını seç" }))
    expect(
      screen.getByRole("option", { name: /Yazı, özet, çeviri; kurum belge bağladıysa erişebildiklerinde de arar/ })
    ).toBeInTheDocument()
    expect(screen.queryByText(/kurumunun genel sohbete bağladığı belgelerde de arar/)).toBeNull()
  })

  it("belge araması kapalıysa dokümansız metin", async () => {
    stubApi(routes(GENERAL))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByText(/Kurumunun dokümanlarına erişmez/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Kiminle konuşacağını seç" }))
    expect(
      screen.getByRole("option", { name: /Yazı, özet, çeviri; kurum belgelerine bağlı değil/ })
    ).toBeInTheDocument()
    expect(screen.queryByText(/erişebildiklerinde de arar/)).toBeNull()
  })
})
