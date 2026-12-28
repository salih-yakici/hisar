/** Sohbetten çıkıp dönme testlerinin ortak verisi: iki kayıtlı konuşma ve elle ilerletilen akış yanıtı (SSE). */
import { act, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, vi } from "vitest"

import { me, type renderRoute, stubApi, type Routes } from "@/test/app-router"

export const MEMBER = me(["conversations.chat.use"])
export const X = "7b0e6c1a-2f4d-4a8e-9c3b-5d6e7f809a1b"
export const Y = "7b0e6c1a-2f4d-4a8e-9c3b-5d6e7f809a1c"
export const N = "7b0e6c1a-2f4d-4a8e-9c3b-5d6e7f809a1d"
export const TENANT = {
  id: "t1",
  name: "Örnek A.Ş.",
  slug: "ornek",
  general_assistant: true,
  question_insights: false,
  limits: { chat_attachments_per_message: 3, voice_call_retention_days: 30 },
  timezone: "UTC",
}
export const ASSISTANT = { id: "a-1", slug: "ik", name: "İK asistanı", published_version: 1, example_questions: [] }
const GENERAL = { enabled: true, instructions: "", code_exec: false, file_upload: false, documents: false }

const conversation = (id: string, title: string, over: object = {}) => ({
  id,
  title,
  target_kind: "general",
  target_id: null,
  target_name: "Genel asistan",
  message_count: 2,
  created_at: "2026-12-20T09:00:00Z",
  updated_at: "2026-12-20T09:00:00Z",
  ...over,
})
export const detail = (id: string, title: string, over: object = {}) => ({
  conversation: conversation(id, title, over),
  messages: [
    { role: "user", content: `${title} sorusu`, seq: 1, sources: [], created_at: null },
    { role: "assistant", content: `${title} cevabı`, seq: 2, sources: [], created_at: null },
  ],
})
export const routes = (over: Routes = {}): Routes => ({
  "/tenants/me": TENANT,
  "/assistants": [ASSISTANT],
  "/conversations": [conversation(X, "İzin"), conversation(Y, "Bütçe")],
  "/tenants/me/general-assistant": GENERAL,
  [`/conversations/${X}`]: detail(X, "İzin"),
  [`/conversations/${Y}`]: detail(Y, "Bütçe"),
  ...over,
})

interface Run {
  path: string
  body: unknown
  write: (text: string) => void
  finish: (answer: string, conversationId: string) => void
  fail: () => void
}
/** Okumalar `stubApi`'den; her sohbet gönderimi `runs`'a düşer, test akışı kendisi ilerletir. */
export function stubChat(reads: Routes) {
  const runs: Run[] = []
  const read = stubApi(reads).getMockImplementation()
  vi.stubGlobal("fetch", (url: string, init?: RequestInit) => {
    if (init?.method !== "POST") return read?.(url)
    let stream: ReadableStreamDefaultController<Uint8Array> | undefined
    const body = new ReadableStream<Uint8Array>({ start: (c) => void (stream = c) })
    const event = (data: object) => stream?.enqueue(new TextEncoder().encode(`data: ${JSON.stringify(data)}\n\n`))
    runs.push({
      path: url.replace(/^.*\/api/, ""),
      body: JSON.parse(String(init.body)),
      write: (text) => event({ type: "delta", text }),
      finish: (answer, conversation_id) =>
        event({ type: "done", answer, duration_ms: 0, sources: [], steps: [], conversation_id }),
      fail: () => event({ type: "error", code: "assistant_unavailable", message: "x" }),
    })
    return Promise.resolve(new Response(body, { headers: { "content-type": "text/event-stream" } }))
  })
  return runs
}

type Router = Awaited<ReturnType<typeof renderRoute>>["router"]
export const composer = () => screen.findByRole("textbox", { name: "Mesajın" })
export const ask = async (text: string) => userEvent.type(await composer(), `${text}{Enter}`)
/** Kenar çubuğundan sayfa (kullanıcının yaptığı gibi) */
export const menu = (name: string) => userEvent.click(screen.getByRole("link", { name }))
export async function leave(router: Router) {
  await router.navigate({ to: "/projects" })
  await waitFor(() => expect(screen.queryByRole("textbox", { name: "Mesajın" })).toBeNull())
}
/** Bekleyen akış okumaları ve durum yazımları bitsin (ekranda beklenecek bir şey yokken) */
export async function settle() {
  for (let i = 0; i < 10; i++) await act(() => new Promise((r) => setTimeout(r, 0)))
}
export const newChat = async () => userEvent.click((await screen.findAllByRole("button", { name: "Yeni sohbet" }))[0])
export const expectBlank = () => screen.findByRole("heading", { name: "Merhaba, bugün ne yapalım?" })
