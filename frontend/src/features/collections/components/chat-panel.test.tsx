/** Koleksiyon sohbeti › uzun ileti (GSA Kabul 6): sınır kurumdan, aşımda Gönder kapalı; düzen aynı (Sohbet ekranının
 * ortada yazma alanı yok). */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { ChatRunProvider } from "@/components/shared/chat/use-chat-run"
import { tenantMeKeys } from "@/lib/tenant-limits/api"
import { stubApi } from "@/test/app-router"
import { ChatPanel } from "./chat-panel"

afterEach(() => vi.unstubAllGlobals())

const renderPanel = (notice?: string) => {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  client.setQueryData(tenantMeKeys.me, { limits: { chat_message_max_chars: 1500 } })
  render(
    <QueryClientProvider client={client}>
      <ChatRunProvider>
        <ChatPanel collectionId="c1" readyCount={2} notice={notice} />
      </ChatRunProvider>
    </QueryClientProvider>
  )
}

describe("Koleksiyon sohbeti › ileti sınırı", () => {
  it("kurumun sınırı uygulanır", async () => {
    stubApi({ "/conversations": [] })
    renderPanel()
    const box = await screen.findByRole("textbox")
    fireEvent.change(box, { target: { value: "a".repeat(1501) } })
    expect(await screen.findByText("1 karakter fazla")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Gönder" })).toBeDisabled()
    expect(screen.queryByRole("heading", { name: /Merhaba/ })).toBeNull()
  })
})

describe("Koleksiyon sohbeti › Yeni sohbet ve saklama notu (SBN)", () => {
  it('Yeni sohbet yalnız çubukta; not "Verilerin nasıl saklanır" penceresinde aynen', async () => {
    stubApi({ "/conversations": [] })
    renderPanel("Kurum notu.")
    await screen.findByRole("textbox")
    expect(screen.getAllByRole("button", { name: "Yeni sohbet" })).toHaveLength(1) // ConversationBar
    await userEvent.click(screen.getByRole("button", { name: "Verilerin nasıl saklanır" }))
    const dialog = await screen.findByRole("dialog", { name: "Verilerin nasıl saklanır" })
    expect(within(dialog).getByRole("listitem")).toHaveTextContent("Kurum notu.")
  })
})

describe("Koleksiyon sohbeti › geç gelen cevap (SSD)", () => {
  it("cevap sürerken Yeni sohbet: ekran boş kalır, sonraki ileti yeni konuşma açar; açık sohbette sonraki ileti sürer", async () => {
    const streams: { body: unknown; finish: (answer: string) => void }[] = []
    const read = stubApi({ "/conversations": [] }).getMockImplementation()
    vi.stubGlobal("fetch", (url: string, init?: RequestInit) => {
      if (init?.method !== "POST") return read?.(url)
      let stream: ReadableStreamDefaultController<Uint8Array> | undefined
      const body = new ReadableStream<Uint8Array>({ start: (c) => void (stream = c) })
      const done = { type: "done", duration_ms: 0, sources: [], steps: [], conversation_id: "k-1" }
      streams.push({
        body: JSON.parse(String(init.body)),
        finish: (answer) =>
          stream?.enqueue(new TextEncoder().encode(`data: ${JSON.stringify({ ...done, answer })}\n\n`)),
      })
      return Promise.resolve(new Response(body))
    })
    renderPanel()
    const ask = async (text: string) => userEvent.type(await screen.findByRole("textbox"), `${text}{Enter}`)
    await ask("Bir")
    streams[0].finish("Birinci cevap")
    expect(await screen.findByText("Birinci cevap")).toBeInTheDocument()
    await ask("İki")
    expect(streams[1].body).toEqual({ message: "İki", conversation_id: "k-1" })
    await userEvent.click(screen.getByRole("button", { name: "Yeni sohbet" }))
    streams[1].finish("Geç cevap")
    await new Promise((r) => setTimeout(r, 20))
    expect(screen.queryByRole("list", { name: "Sohbet" })).toBeNull()
    await ask("Üç")
    expect(streams[2].body).toEqual({ message: "Üç" })
  })
})
