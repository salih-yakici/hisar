/** Koleksiyon sohbeti › uzun ileti (GSA Kabul 6): sınır kurumdan, aşımda Gönder kapalı; düzen aynı (Sohbet ekranının
 * ortada yazma alanı yok). */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { ChatRunProvider } from "@/components/shared/chat/use-chat-run"
import { conversationKeys } from "@/lib/chat/api"
import { SessionOwnerProvider } from "@/lib/session-state"
import { tenantMeKeys } from "@/lib/tenant-limits/api"
import { stubApi } from "@/test/app-router"
import { ChatPanel } from "./chat-panel"

afterEach(() => {
  vi.unstubAllGlobals()
  sessionStorage.clear()
})

const newClient = () => {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  client.setQueryData(tenantMeKeys.me, { limits: { chat_message_max_chars: 1500 } })
  return client
}
const renderPanel = (notice?: string, client = newClient()) => {
  render(
    <QueryClientProvider client={client}>
      <ChatRunProvider>
        <SessionOwnerProvider owner="t1/a">
          <ChatPanel collectionId="c1" readyCount={2} notice={notice} />
        </SessionOwnerProvider>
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

describe("Koleksiyon sohbeti › koşu ayrıntısı kaydı açıkken (KAY)", () => {
  const RECORDED =
    "Kurumun, asistanların çalıştırdığı komutları, aramaları ve sonuçlarını maskeleyerek denetim için saklıyor; sorun ve cevabın gösterilmez. Sohbetini silsen de bu kayıt süresi dolana kadar kalır."
  const PRIVATE =
    "Sohbetlerini yalnızca sen görürsün; kurum yöneticisi sorularını ve cevaplarını göremez. Sohbetlerin bir süre sonra otomatik silinir."
  const open = async (run_detail: boolean) => {
    stubApi({ "/conversations": [] })
    const client = newClient()
    client.setQueryData(tenantMeKeys.me, { limits: {}, run_detail })
    renderPanel(undefined, client)
    await screen.findByRole("textbox")
  }

  it("saklama notunda ve geçmiş panelinde yazar", async () => {
    await open(true)
    await userEvent.click(screen.getByRole("button", { name: "Verilerin nasıl saklanır" }))
    expect(within(await screen.findByRole("dialog")).getByRole("listitem")).toHaveTextContent(RECORDED)
    await userEvent.keyboard("{Escape}")
    await userEvent.click(screen.getByRole("button", { name: "Geçmiş" }))
    expect(await screen.findByRole("dialog", { name: "Sohbet geçmişi" })).toHaveAccessibleDescription(
      `Sohbetlerini yalnızca sen görürsün. ${RECORDED} Sohbetlerin bir süre sonra otomatik silinir.`
    )
  })

  it("kapalıyken not yok, geçmiş paneli yöneticinin soru ve cevabı göremediğini yazar", async () => {
    await open(false)
    expect(screen.queryByRole("button", { name: "Verilerin nasıl saklanır" })).toBeNull()
    await userEvent.click(screen.getByRole("button", { name: "Geçmiş" }))
    expect(await screen.findByRole("dialog", { name: "Sohbet geçmişi" })).toHaveAccessibleDescription(PRIVATE)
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

describe("Koleksiyon sohbeti › geçersiz önbellek (SSD)", () => {
  it("taze kayıt aynı veriyle gelse de sohbet açılır, iskelette kalmaz", async () => {
    const id = "7b0e6c1a-2f4d-4a8e-9c3b-5d6e7f809a1b"
    const saved = {
      conversation: { id, title: "İzin", target_kind: "collection", target_id: "c1", message_count: 2 },
      messages: [{ role: "user", content: "Kaç gün?", seq: 1, sources: [], created_at: null }],
    }
    const read = stubApi({ "/conversations": [] }).getMockImplementation()
    let answer: () => void = () => undefined
    vi.stubGlobal("fetch", (url: string) =>
      url.endsWith(id) ? new Promise((r) => (answer = () => r(new Response(JSON.stringify(saved))))) : read?.(url)
    )
    sessionStorage.setItem("hisar.t1%2Fa/hisar.collection.conversation.c1", JSON.stringify(id))
    const client = newClient()
    client.setQueryData(conversationKeys.detail(id), structuredClone(saved))
    await client.invalidateQueries({ queryKey: conversationKeys.detail(id) })
    renderPanel(undefined, client)
    expect(await screen.findByText("Yükleniyor…")).toBeInTheDocument()
    await new Promise((r) => setTimeout(r, 20)) // öteki istekler bitsin: ekranı onların çizimi değil kayıt açsın
    answer()
    expect(await screen.findByText("Kaç gün?")).toBeInTheDocument()
  })
})
