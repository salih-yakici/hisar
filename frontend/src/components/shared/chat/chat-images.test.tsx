/** Sohbette resim eki (GR adım 13): seçicideki türler, `data:` önizleme ve not, resim almayan hedefte yüklemeden uyarı,
 * geçmişte simgeli ad çipi. */
import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import type { ChatTurn } from "@/lib/chat/api"
import { chatReply } from "@/test/fixtures/chat"
import { ChatConversation } from "./chat-conversation"
import type { ChatAttachments } from "./conversation-types"

const IMAGE = { id: "i1", filename: "fatura.png", chars: 0, truncated: false, image: true }
const png = () => new File([new Uint8Array([137, 80, 78, 71])], "fatura.png", { type: "image/png" })

function setup(images: ChatAttachments["images"]) {
  const upload = vi.fn(() => Promise.resolve(IMAGE))
  const send = vi.fn(() => Promise.resolve(chatReply({ answer: "Toplam 48.250 TL." })))
  const { container } = render(
    <ChatConversation
      send={send}
      intro="giriş"
      attachments={{ upload, remove: vi.fn(() => Promise.resolve()), max: 3, images }}
    />
  )
  const input = container.querySelector<HTMLInputElement>("input[type=file]")
  if (!input) throw new Error("dosya seçici yok")
  // Kullanıcı "Bütün dosyalar"dan seçebilir: kabul listesi tarayıcı süzgecidir, karar burada sınanır
  const pick = (file: File) => userEvent.setup({ applyAccept: false }).upload(input, file)
  return { upload, send, input, pick }
}

describe("ChatConversation › resim eki (GR)", () => {
  it("resim alan hedefte seçici resim türlerini kabul eder; önizleme, boyut ve not görünür, gönderimde kimlik gider", async () => {
    const { upload, send, input, pick } = setup("allowed")
    expect(input.accept).toContain(".png")
    expect(input.accept).toContain(".webp")
    expect(screen.getByRole("button", { name: "Dosya veya resim ekle" })).toBeInTheDocument()

    await pick(png())
    expect(upload).toHaveBeenCalledTimes(1)
    const chips = screen.getByRole("list", { name: "Eklenen dosyalar" })
    expect(await within(chips).findByText(/gönderirken küçültülür, konum ve EXIF bilgisi silinir/)).toHaveTextContent(
      /^4\sbayt · /
    )
    await waitFor(() => expect(chips.querySelector("img")?.getAttribute("src")).toMatch(/^data:image\/png;base64,/))
    expect(within(chips).getByRole("button", { name: "fatura.png dosyasını kaldır" })).toBeInTheDocument()

    await userEvent.type(screen.getByRole("textbox"), "Toplam ne?{Enter}")
    expect(send).toHaveBeenCalledWith(
      [{ role: "user", content: "Toplam ne?" }],
      expect.any(Function),
      ["i1"],
      undefined,
      expect.any(AbortSignal)
    )
    // Geçmişte resmin kendisi değil, simgeli adı
    const sent = await screen.findByRole("list", { name: "Ekli dosyalar" })
    expect(sent).toHaveTextContent("Resim:fatura.png")
    expect(sent.querySelector("img")).toBeNull()
  })

  it("görmesiz hedef: seçici yalnız dosya; resim yüklenmez, çipte ne yapılacağı yazar", async () => {
    const { upload, input, pick } = setup("image_input_unsupported")
    expect(input.accept).not.toContain(".png")
    expect(screen.getByRole("button", { name: "Dosya ekle" })).toBeInTheDocument()

    await pick(png())
    expect(upload).not.toHaveBeenCalled()
    const chip = screen.getByRole("list", { name: "Eklenen dosyalar" })
    expect(chip).toHaveTextContent("Bu asistan resim okuyamıyor. Resmi kaldır ya da resim okuyabilen bir asistan seç.")
    expect(chip.querySelector("img")).toBeNull()
    await userEvent.click(within(chip).getByRole("button", { name: "fatura.png dosyasını kaldır" }))
    expect(screen.queryByRole("list", { name: "Eklenen dosyalar" })).toBeNull()
  })

  it("kurumda kapalı: resim yüklenmez, kurum yöneticisine yönlendirir; dosya yine yüklenir", async () => {
    const { upload, pick } = setup("image_input_not_allowed")
    await pick(png())
    expect(upload).not.toHaveBeenCalled()
    expect(screen.getByRole("list", { name: "Eklenen dosyalar" })).toHaveTextContent(
      "Kurumunuzda sohbette resim kapalı. Kurum yöneticisi Ayarlar › Kurum bölümünden açabilir."
    )
    await pick(new File(["# not"], "notlar.md"))
    expect(upload).toHaveBeenCalledTimes(1)
  })

  it("karar verilmemiş sohbette (images yok) seçici yalnız dosya, karar sunucuda", () => {
    const { input } = setup(undefined)
    expect(input.accept).not.toContain(".png")
    expect(screen.getByRole("button", { name: "Dosya ekle" })).toBeInTheDocument()
  })

  it("kayıtlı konuşmada resim eki simgeli adıyla, dosya eki olduğu gibi", () => {
    const turns: ChatTurn[] = [
      {
        role: "user",
        content: "Bu ne?",
        attachments: [IMAGE, { id: "d1", filename: "rapor.pdf", chars: 10, truncated: false }],
      },
      { role: "assistant", content: "Fatura.", result: chatReply({ answer: "Fatura." }) },
    ]
    render(<ChatConversation send={vi.fn()} intro="giriş" initialTurns={turns} />)
    const items = within(screen.getByRole("list", { name: "Ekli dosyalar" })).getAllByRole("listitem")
    expect(items.map((li) => li.textContent)).toEqual(["Resim:fatura.png", "rapor.pdf"])
  })
})
