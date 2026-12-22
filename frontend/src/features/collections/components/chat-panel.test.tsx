/** Koleksiyon sohbeti › uzun ileti (GSA Kabul 6): sınır kurumdan, aşımda Gönder kapalı; düzen aynı (Sohbet ekranının
 * ortada yazma alanı yok). */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { ChatRunProvider } from "@/components/shared/chat/use-chat-run"
import { tenantMeKeys } from "@/lib/tenant-limits/api"
import { stubApi } from "@/test/app-router"
import { ChatPanel } from "./chat-panel"

afterEach(() => vi.unstubAllGlobals())

describe("Koleksiyon sohbeti › ileti sınırı", () => {
  it("kurumun sınırı uygulanır", async () => {
    stubApi({ "/conversations": [] })
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    client.setQueryData(tenantMeKeys.me, { limits: { chat_message_max_chars: 1500 } })
    render(
      <QueryClientProvider client={client}>
        <ChatRunProvider>
          <ChatPanel collectionId="c1" readyCount={2} />
        </ChatRunProvider>
      </QueryClientProvider>
    )
    const box = await screen.findByRole("textbox")
    fireEvent.change(box, { target: { value: "a".repeat(1501) } })
    expect(await screen.findByText("1 karakter fazla")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Gönder" })).toBeDisabled()
    expect(screen.queryByRole("heading", { name: /Merhaba/ })).toBeNull()
  })
})
