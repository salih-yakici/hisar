/** Sohbet › yazmadan sonra gelen hata (CY2 Y8): hata iletisinin altında ne olduğu, yeniden deneme yönlendirmesi yok.
 * Hata iki yoldan gelir: akış başlamadan dönen yanıt ve akış ortasındaki `error` olayı. */
import { cleanup, render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { sendConversationMessage } from "@/lib/chat/api"
import { setLanguage } from "@/lib/i18n"
import { ChatConversation } from "./chat-conversation"

const DONE = "İşlem yapıldı, sonrasında bir sorun oluştu. Aynı işlemi yeniden isteme."
const NO_REPLY =
  "Zaman aşımı: sistemden cevap gelmedi, işlem yapılmış olabilir. Yeniden istemeden önce sistemde kontrol et."
type Details = { field: string; issue: string }[]
const write = (issue: string): Details => [{ field: "write", issue }]

const beforeStream = (code: string, details?: Details, message = "ham") =>
  new Response(JSON.stringify({ error: { code, message, request_id: "r-1", details } }), {
    status: 502,
    headers: { "content-type": "application/json" },
  })
const inStream = (code: string, details?: Details, message = "ham") =>
  new Response(
    [
      { type: "delta", text: "Kaydı" },
      { type: "error", code, message, details },
    ]
      .map((e) => `data: ${JSON.stringify(e)}\n\n`)
      .join(""),
    { status: 200, headers: { "content-type": "text/event-stream", "x-request-id": "r-1" } }
  )

/** Soru sorar, sunucu `response` ile yanıtlar; hata kutusu döner. */
async function failWith(response: Response) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => Promise.resolve(response))
  )
  render(
    <ChatConversation
      send={(messages, onProgress) =>
        sendConversationMessage({
          target: { kind: "general" },
          message: messages[messages.length - 1]?.content ?? "",
          conversationId: null,
          onProgress,
        })
      }
      intro="giriş"
    />
  )
  await userEvent.type(screen.getByRole("textbox"), "Kayıt aç{Enter}")
  return screen.findByRole("alert")
}
const retry = () => screen.queryByRole("button", { name: "Tekrar dene" })

afterEach(() => vi.unstubAllGlobals())

describe.each([
  ["akış başlamadan dönen hata", beforeStream],
  ["akış ortasındaki hata", inStream],
])("ChatConversation › yazmadan sonra %s", (_, reply) => {
  it.each([
    ["done", DONE],
    ["no_reply", NO_REPLY],
  ])("%s: satır iletinin altında, yeniden deneme yönlendirmesi yok", async (issue, note) => {
    const alert = await failWith(reply("assistant_unavailable", write(issue)))
    expect(alert).toHaveTextContent(`Asistan şu an yanıt vermiyor.${note}`)
    expect(alert).not.toHaveTextContent(/tekrar dene/i)
    expect(retry()).toBeNull()
  })

  it("satır yoksa ve değer tanınmıyorsa bugünkü gibi; değer ekrana basılmaz", async () => {
    for (const details of [undefined, write("constructor"), write("bilinmeyen_deger")]) {
      const alert = await failWith(reply("assistant_unavailable", details))
      expect(alert).toHaveTextContent(
        /^Asistan şu an yanıt vermiyor. Birkaç dakika sonra tekrar dene.Tekrar deneİstek kimliği: r-1$/
      )
      expect(retry()).toBeInTheDocument()
      cleanup()
    }
  })

  it("kurumun ret metni aynen kalır, satır onun altında", async () => {
    const details = [
      { field: "rule", issue: "GUARD_TOPIC" },
      { field: "side", issue: "output" },
      { field: "message", issue: "tenant" },
      ...write("done"),
    ]
    const alert = await failWith(reply("content_blocked", details, "Bu cevabı gösteremiyorum."))
    expect(alert).toHaveTextContent(`Bu cevabı gösteremiyorum. Bu kuralları kurumunun yöneticileri belirler.${DONE}`)
    expect(retry()).toBeNull()
  })
})

describe("ChatConversation › yazmadan sonraki hatanın iletisi", () => {
  it.each([
    ["rate_limited", [], "Çok fazla deneme yaptın."],
    ["model_timeout", [], "Model zamanında yanıt vermedi."],
    ["context_too_long", [], "Konuşma ya da okunan dokümanlar modelin sınırını aşıyor."],
    ["content_blocked", [], "İleti güvenlik kurallarına takıldı."],
    [
      "content_blocked",
      [
        { field: "rule", issue: "GUARD_PROMPT_ATTACK" },
        { field: "side", issue: "output" },
      ],
      "Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. Neden: Talimat saldırısı. Bu kuralları kurumunun yöneticileri belirler.",
    ],
    [
      "content_blocked",
      [{ field: "side", issue: "output" }],
      "Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. Bu kuralları kurumunun yöneticileri belirler.",
    ],
    // Girdi ve tarafsız engel: bugünkü ileti
    ["content_blocked", [{ field: "side", issue: "input" }], "İleti güvenlik kurallarına takıldı."],
    [
      "content_blocked",
      [{ field: "rule", issue: "GUARD_PROMPT_ATTACK" }],
      "İleti güvenlik kurallarına takıldı. Neden: Talimat saldırısı. Bu kuralları kurumunun yöneticileri belirler.",
    ],
  ])("%s: hata aynen, yeniden isteme önerisi yok", async (code, details, text) => {
    const alert = await failWith(inStream(code, [...details, ...write("done")]))
    expect(alert.textContent?.startsWith(`${text}${DONE}`)).toBe(true)
  })

  it("İngilizcede çevrilir", async () => {
    await setLanguage("en")
    try {
      const alert = await failWith(inStream("assistant_unavailable", write("no_reply")))
      expect(alert).toHaveTextContent("The agent isn't responding right now.Timed out:")
      expect(alert).not.toHaveTextContent(/try again/i)
      cleanup()
      const blocked = [
        { field: "rule", issue: "GUARD_PROMPT_ATTACK" },
        { field: "side", issue: "output" },
      ]
      expect(await failWith(inStream("content_blocked", [...blocked, ...write("done")]))).toHaveTextContent(
        /^The assistant's answer was blocked by security rules and wasn't shown\. Reason: [^.]+\. Your organization's administrators set these rules\./
      )
    } finally {
      await setLanguage("tr")
    }
  })
})
