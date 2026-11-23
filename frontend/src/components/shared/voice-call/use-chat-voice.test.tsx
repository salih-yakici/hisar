/** Sohbette sesli konuşma: `voice` yoksa düğme yok; basınca sesli görünüm açılır (mikrofon yoksa ne yapılacağını
 * söyler, bilet istenmez), "Yazılı sohbete dön" yazılı sohbete getirir. */
import { fireEvent, render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import type { ChatVoice } from "@/components/shared/chat/conversation-types"

import { useChatVoice } from "./use-chat-voice"

function Host({ voice }: { voice?: ChatVoice }) {
  const { stage, button } = useChatVoice(voice, false)
  return stage ?? <div>{button ?? <p>yazılı sohbet</p>}</div>
}

describe("sohbette sesli konuşma", () => {
  it("ses kanalı yoksa düğme yok", () => {
    render(<Host />)
    expect(screen.queryByRole("button", { name: "Sesli konuş" })).toBeNull()
  })

  it("düğme sesli görünümü açar; mikrofon yoksa bilet istenmez; dönüş yazılı sohbete", async () => {
    const start = vi.fn()
    render(<Host voice={{ start, note: "bilgi notu" }} />)
    fireEvent.click(screen.getByRole("button", { name: "Sesli konuş" }))
    expect(screen.getByRole("region", { name: "Sesli görüşme" })).toBeInTheDocument()
    expect(await screen.findByRole("alert")).toHaveTextContent("Mikrofon bulunamadı")
    expect(start).not.toHaveBeenCalled()
    expect(screen.getByText("bilgi notu")).toBeInTheDocument()
    fireEvent.click(screen.getByRole("button", { name: "Yazılı sohbete dön" }))
    expect(await screen.findByRole("button", { name: "Sesli konuş" })).toBeInTheDocument()
  })
})
