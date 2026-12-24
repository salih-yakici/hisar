/** "Verilerin nasıl saklanır" (SBN Kabul 1–2): notlar tıklamayla açılan pencerede madde madde; Esc pencereyi kapatır,
 * odak düğmeye döner; pencere açıkken Esc süren cevabı durdurmaz, kapalıyken durdurur. */
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { ChatConversation } from "./chat-conversation"
import { StorageNotice } from "./storage-notice"

const NOTES = "Verilerin nasıl saklanır"

describe("StorageNotice", () => {
  it("not yoksa düğme yok", () => {
    render(<StorageNotice notes={[]} />)
    expect(screen.queryByRole("button", { name: NOTES })).toBeNull()
  })

  it("klavyeyle açılır, notlar ayrı maddeler; Esc kapatır ve odak düğmeye döner", async () => {
    render(<StorageNotice notes={["Birinci not.", "İkinci not."]} />)
    const button = screen.getByRole("button", { name: NOTES })
    expect(screen.queryByRole("dialog")).toBeNull() // tıklamadan önce kapalı
    await userEvent.tab()
    expect(button).toHaveFocus()
    await userEvent.keyboard("{Enter}")
    const dialog = await screen.findByRole("dialog", { name: NOTES })
    expect(
      within(dialog)
        .getAllByRole("listitem")
        .map((li) => li.textContent)
    ).toEqual(["Birinci not.", "İkinci not."])
    await userEvent.keyboard("{Escape}")
    expect(screen.queryByRole("dialog")).toBeNull()
    expect(button).toHaveFocus()
  })
})

describe("Sohbet ekranında yalnız simge (GDS Kabul 1)", () => {
  const chat = (welcome?: string) =>
    render(<ChatConversation send={vi.fn()} intro="giriş" welcome={welcome} notice={["Not."]} />)

  it("çerçeveli düzende yazı görünmez, ad ve ipucu tam; pencere başlığı görünür, Esc odağı geri verir", async () => {
    chat("Merhaba")
    const button = screen.getByRole("button", { name: NOTES })
    expect(button).toHaveTextContent("")
    expect(button).toHaveAttribute("title", NOTES)
    await userEvent.click(button)
    const dialog = await screen.findByRole("dialog", { name: NOTES })
    expect(within(dialog).getByText(NOTES)).toBeInTheDocument()
    expect(within(dialog).getByRole("listitem")).toHaveTextContent("Not.")
    await userEvent.keyboard("{Escape}")
    expect(button).toHaveFocus()
  })

  it("Dene ve koleksiyon düzeninde yazı görünür", () => {
    chat()
    expect(screen.getByRole("button", { name: NOTES })).toHaveTextContent(NOTES)
  })
})

describe("ChatConversation › Esc ve saklama penceresi", () => {
  /** Kesilene kadar süren akış */
  const hanging = vi.fn(
    (_m: unknown, _p?: unknown, _ids?: unknown, _a?: unknown, signal?: AbortSignal) =>
      new Promise<never>((_resolve, reject) => {
        signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")))
      })
  )

  it("koşu sürerken pencere açılır; açıkken Esc yalnız pencereyi kapatır, kapalıyken koşuyu durdurur", async () => {
    render(<ChatConversation send={hanging} intro="giriş" notice={["Not."]} />)
    await userEvent.type(screen.getByRole("textbox"), "Uzun iş{Enter}")
    expect(screen.getByRole("button", { name: "Durdur" })).toBeInTheDocument()

    await userEvent.click(screen.getByRole("button", { name: NOTES }))
    expect(await screen.findByRole("dialog", { name: NOTES })).toBeInTheDocument()
    await userEvent.keyboard("{Escape}")
    expect(screen.queryByRole("dialog")).toBeNull()
    expect(screen.getByRole("button", { name: "Durdur" })).toBeInTheDocument() // cevap sürüyor
    expect(screen.queryByText(/Durdurdun/)).toBeNull()

    await userEvent.keyboard("{Escape}")
    expect(await screen.findByText(/Durdurdun/)).toBeInTheDocument()
  })
})
