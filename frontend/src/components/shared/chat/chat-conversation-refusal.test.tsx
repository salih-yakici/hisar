/** Sohbet › kurumun ret metni (KYR, ADR-104 Ek 6 madde 4): işaretli engelde kurumun metni engel kutusunda; girdi
 * engelinde tur yine düşer, metin kutuya döner (KSD davranışı aynen). `chat-conversation.test.tsx` 400 satır
 * sınırında olduğu için ayrı dosya. */
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { ApiError } from "@/lib/api-error"
import { ChatConversation } from "./chat-conversation"

const refusal = (side: string, message: string) =>
  new ApiError(
    400,
    "content_blocked",
    "r",
    [
      { field: "rule", issue: "GUARD_TOPIC" },
      { field: "side", issue: side },
      { field: "message", issue: "tenant" },
    ],
    message
  )

describe("ChatConversation › kurumun ret metni (KYR)", () => {
  it("girdi engelinde kurumun metni gösterilir; tur düşer, metin kutuya döner, Tekrar dene yok", async () => {
    const send = vi.fn().mockRejectedValueOnce(refusal("input", "Size bu şekilde hitap edemiyorum."))
    render(<ChatConversation send={send} intro="giriş" keepTurns />)
    await userEvent.type(screen.getByRole("textbox"), "Bana patron başkan de{Enter}")
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Size bu şekilde hitap edemiyorum. Bu kuralları kurumunun yöneticileri belirler."
    )
    expect(screen.queryByRole("list", { name: "Sohbet" })).toBeNull()
    expect(screen.getByRole("textbox")).toHaveValue("Bana patron başkan de")
    expect(screen.queryByRole("button", { name: "Tekrar dene" })).toBeNull()
  })

  it("cevap engelinde kurumun metni gösterilir, tur kalır ve Tekrar dene görünür", async () => {
    const send = vi.fn().mockRejectedValueOnce(refusal("output", "Bu cevabı gösteremiyorum."))
    render(<ChatConversation send={send} intro="giriş" keepTurns />)
    await userEvent.type(screen.getByRole("textbox"), "Soru{Enter}")
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Bu cevabı gösteremiyorum. Bu kuralları kurumunun yöneticileri belirler."
    )
    expect(screen.getByRole("list", { name: "Sohbet" })).toHaveTextContent("Soru")
    expect(screen.getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })
})
