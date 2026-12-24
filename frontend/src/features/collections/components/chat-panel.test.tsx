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
