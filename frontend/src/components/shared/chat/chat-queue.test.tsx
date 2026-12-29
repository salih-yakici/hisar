/** Kod çalıştırma sırası uçtan uca (CAK): akış olayı → sohbet ekranı. Olay kuralı docs/planlar/CAK.md › Ekran ve olay. */
import { act, render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, expect, it, vi } from "vitest"

import { streamChat } from "@/lib/chat/api"
import { ChatConversation } from "./chat-conversation"

const CODE = /Kod çalıştırma sırasındasın/
const GENERAL = /çok kişi asistan kullanıyor; sıradasın/

/** Soru sorulmuş sohbet; dönen işlev akışa bir olay yazar. */
async function ask() {
  let stream: ReadableStreamDefaultController<Uint8Array> | undefined
  const body = new ReadableStream<Uint8Array>({ start: (c) => void (stream = c) })
  vi.stubGlobal("fetch", () => Promise.resolve(new Response(body)))
  render(
    <ChatConversation send={(_m, onProgress) => streamChat("/x/stream", {}, (p) => onProgress?.(p))} intro="giriş" />
  )
  await userEvent.type(screen.getByRole("textbox"), "Teklif hazırla{Enter}")
  return (event: object) =>
    act(async () => {
      stream?.enqueue(new TextEncoder().encode(`data: ${JSON.stringify(event)}\n\n`))
      await new Promise((r) => setTimeout(r))
    })
}

afterEach(() => {
  vi.unstubAllGlobals()
})

it("metinden sonra sıra, yer değişimi, sıra gelince çalışan araç, yeniden sıra; yeni metinle kalkar", async () => {
  const emit = await ask()
  await emit({ type: "delta", text: "Tutarı hesaplıyorum." })
  await emit({ type: "status", text: "Kod çalıştırıyor" })
  expect(screen.getByText("Kod çalıştırıyor…")).toBeInTheDocument()
  await emit({ type: "queued", position: 3, reason: "code" })
  expect(screen.getByText(CODE)).toHaveTextContent("(3. sıra)")
  await emit({ type: "queued", position: 1, reason: "code" })
  expect(screen.getByText(CODE)).toHaveTextContent("(1. sıra)")
  await emit({ type: "queued", position: 0, reason: "code" })
  expect(screen.queryByText(CODE)).toBeNull()
  expect(screen.getByText("Kod çalıştırıyor…")).toBeInTheDocument()
  await emit({ type: "queued", position: 2, reason: "code" })
  expect(screen.getByText(CODE)).toHaveTextContent("(2. sıra)")
  await emit({ type: "queued", position: 0, reason: "code" })
  await emit({ type: "delta", text: " Hazır." })
  expect(screen.queryByText("Kod çalıştırıyor…")).toBeNull()
  expect(screen.getByText("Tutarı hesaplıyorum. Hazır.")).toBeInTheDocument()
})

it("bekleme süresi dolunca sırayı başarısız adım kapatır", async () => {
  const emit = await ask()
  await emit({ type: "delta", text: "Tutarı hesaplıyorum." })
  await emit({ type: "queued", position: 1, reason: "code" })
  await emit({ type: "step", tool: "run_code", ok: false, arguments: {}, error: "failed" })
  expect(screen.queryByText(CODE)).toBeNull()
})

it("asistan sırası ve tanınmayan neden genel sıra yazısını gösterir", async () => {
  const emit = await ask()
  await emit({ type: "queued", position: 4 })
  expect(screen.getByText(GENERAL)).toHaveTextContent("(4. sıra)")
  await emit({ type: "queued", position: 2, reason: "yeni" })
  expect(screen.getByText(GENERAL)).toHaveTextContent("(2. sıra)")
  expect(screen.queryByText(CODE)).toBeNull()
})
