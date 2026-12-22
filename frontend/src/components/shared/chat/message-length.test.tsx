/** Uzun ileti (GSA Kabul 6): sınır çağırandan (kurum), sayaç yalnız sınıra yakınken, aşımda Gönder ve Enter kapalı,
 * yapıştırılan metin kesilmez. Sohbet ekranı (`welcome`) ile Dene / koleksiyon düzeni aynı davranışı alır. */
import { fireEvent, render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { ChatConversation } from "./chat-conversation"

const text = (n: number) => "a".repeat(n)

function renderChat(maxChars: number | undefined, framed: boolean) {
  const send = vi.fn(() => new Promise<never>(() => {}))
  render(
    <ChatConversation
      send={send}
      intro="giriş"
      label="Mesajın"
      maxChars={maxChars}
      welcome={framed ? <h2>Merhaba</h2> : undefined}
    />
  )
  const box = screen.getByRole("textbox", { name: "Mesajın" })
  const write = (value: string) => fireEvent.change(box, { target: { value } })
  return { send, box, write, sendButton: () => screen.getByRole("button", { name: "Gönder" }) }
}

describe.each([
  ["Sohbet ekranı", true],
  ["Dene ve koleksiyon düzeni", false],
])("Uzun ileti › %s", (_name, framed) => {
  it("sınır altında sayaç yok; eşikte kalan, aşımda fazla, uyarı, Gönder kapalı, Enter göndermez", async () => {
    const { send, box, write, sendButton } = renderChat(10000, framed)
    write(text(8999))
    expect(screen.queryByText(/karakter$/)).toBeNull()
    expect(box).not.toHaveAttribute("maxlength")

    write(text(9500))
    expect(screen.getByText("Kalan 500 karakter")).toBeInTheDocument()
    expect(sendButton()).toBeEnabled()

    write(text(10250))
    expect(screen.getByText("250 karakter fazla")).toBeInTheDocument()
    const alert = screen.getByRole("alert")
    expect(alert).toHaveTextContent("İleti en çok 10.000 karakter olabilir.")
    expect(box).toHaveAttribute("aria-invalid", "true")
    expect(box).toHaveAccessibleDescription(/en çok 10\.000 karakter/)
    expect(sendButton()).toBeDisabled()
    box.focus()
    await userEvent.keyboard("{Enter}")
    expect(send).not.toHaveBeenCalled()
  })

  it("sınır kurum değerinden: 60.000'de 59.000 sayaçsız ve gönderilir", async () => {
    const { send, box, write } = renderChat(60000, framed)
    write(text(59000))
    expect(screen.getByText("Kalan 1.000 karakter")).toBeInTheDocument()
    write(text(50000))
    expect(screen.queryByText(/Kalan/)).toBeNull()
    box.focus()
    await userEvent.keyboard("{Enter}")
    expect(send).toHaveBeenCalledOnce()
  })

  it("yapıştırılan uzun metin kesilmez", async () => {
    const { box } = renderChat(1000, framed)
    box.focus()
    await userEvent.paste(text(1500))
    expect(box).toHaveValue(text(1500))
    expect(screen.getByText("500 karakter fazla")).toBeInTheDocument()
  })
})

describe("Uzun ileti › sayım", () => {
  it("sunucu gibi kod noktası sayar: emoji tek karakter", () => {
    const { write, sendButton } = renderChat(10, true)
    write("😀".repeat(10))
    expect(screen.queryByText(/fazla/)).toBeNull()
    expect(sendButton()).toBeEnabled()
    write("😀".repeat(11))
    expect(screen.getByText("1 karakter fazla")).toBeInTheDocument()
    expect(sendButton()).toBeDisabled()
  })
})

describe("Uzun ileti › varsayılan", () => {
  it("sınır verilmezse önerilen varsayılan (60.000)", () => {
    const { write } = renderChat(undefined, true)
    write(text(60001))
    expect(within(screen.getByRole("alert")).getByText(/en çok 60\.000 karakter/)).toBeInTheDocument()
  })
})
