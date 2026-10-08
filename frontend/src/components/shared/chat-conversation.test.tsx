import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import type { ChatTurn } from "@/lib/conversations"
import { ChatConversation } from "./chat-conversation"

const SAVED: ChatTurn[] = [
  { role: "user", content: "Yıllık izin kaç gün?" },
  {
    role: "assistant",
    content: "On dört gün [1].",
    result: {
      answer: "On dört gün [1].",
      sources: [{ n: 1, document_id: "d", filename: "izin.md", heading_path: ["Madde 2"], page_from: 3 }],
      steps: [],
    },
  },
]

describe("ChatConversation (ADR-032 konuşma geçmişi)", () => {
  it("kayıtlı turlarla açılır, kaynak atıfı bağlanır; yeni sohbet çağırana devredilir", async () => {
    const onNewChat = vi.fn()
    const send = vi.fn()
    render(<ChatConversation send={send} intro="giriş" initialTurns={SAVED} onNewChat={onNewChat} />)
    expect(screen.getByText("Yıllık izin kaç gün?")).toBeInTheDocument()
    expect(screen.getByText(/izin\.md/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Yeni sohbet" }))
    expect(onNewChat).toHaveBeenCalledOnce()
    expect(screen.getByText("Yıllık izin kaç gün?")).toBeInTheDocument() // ekranı çağıran yeniden kurar
    expect(send).not.toHaveBeenCalled()
  })

  it("geçmiş yoksa yeni sohbet yalnızca ekranı temizler", async () => {
    render(<ChatConversation send={vi.fn()} intro="Bir soru sor" initialTurns={SAVED} />)
    await userEvent.click(screen.getByRole("button", { name: "Yeni sohbet" }))
    expect(screen.queryByText("Yıllık izin kaç gün?")).not.toBeInTheDocument()
    expect(screen.getByText("Bir soru sor")).toBeInTheDocument()
  })
})
