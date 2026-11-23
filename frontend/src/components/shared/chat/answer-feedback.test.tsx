import { fireEvent, render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { ApiError } from "@/lib/api-error"
import type { FeedbackInput, MessageFeedback } from "@/lib/chat/api"
import { AnswerFeedback } from "./answer-feedback"

const given = (rating: number, shared = false) => ({ rating, shared }) as unknown as MessageFeedback

function renderFeedback(onGive: (input: FeedbackInput) => Promise<MessageFeedback>) {
  render(<AnswerFeedback initial={null} canShare onGive={onGive} onWithdraw={vi.fn(() => Promise.resolve())} />)
}

describe("AnswerFeedback › beğenmedim formu", () => {
  it("not sınırı aşılınca alanın altında ileti; gönderilmez", async () => {
    const onGive = vi.fn((input: FeedbackInput) => Promise.resolve(given(input.rating)))
    renderFeedback(onGive)
    await userEvent.click(screen.getByRole("button", { name: "Beğenmedim" }))
    fireEvent.change(screen.getByLabelText("Not (isteğe bağlı)"), { target: { value: "x".repeat(501) } })
    await userEvent.click(screen.getByRole("button", { name: "Gönder" }))
    expect(await screen.findByText("En fazla 500 karakter.")).toBeInTheDocument()
    expect(screen.getByLabelText("Not (isteğe bağlı)")).toHaveAttribute("aria-invalid", "true")
    expect(onGive).not.toHaveBeenCalled()
  })

  it("seçilen neden, not ve paylaşım gider; sunucunun alan hatası notun altında", async () => {
    const onGive = vi
      .fn<(input: FeedbackInput) => Promise<MessageFeedback>>()
      .mockRejectedValueOnce(new ApiError(422, "validation_error", null, [{ field: "note", issue: "x" }]))
      .mockResolvedValueOnce(given(-1, true))
    renderFeedback(onGive)
    await userEvent.click(screen.getByRole("button", { name: "Beğenmedim" }))
    await userEvent.click(screen.getByRole("radio", { name: "Eksik; dokümanlarda olmalıydı" }))
    await userEvent.type(screen.getByLabelText("Not (isteğe bağlı)"), " 20 gün olmalıydı ")
    await userEvent.click(screen.getByRole("checkbox", { name: /kurum yöneticisiyle paylaş/ }))
    await userEvent.click(screen.getByRole("button", { name: "Gönder" }))
    expect(await screen.findByText("Geçersiz değer.")).toBeInTheDocument()
    expect(onGive).toHaveBeenLastCalledWith({ rating: -1, reason: "incomplete", note: "20 gün olmalıydı", share: true })
    await userEvent.click(screen.getByRole("button", { name: "Gönder" }))
    expect(await screen.findByText("Teşekkürler; yöneticiyle paylaşıldı.")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Gönder" })).not.toBeInTheDocument()
  })

  it("beğeni kaydedilemezse hata kodun Türkçesiyle görünür", async () => {
    renderFeedback(() => Promise.reject(new ApiError(503, "service_unavailable", null)))
    await userEvent.click(screen.getByRole("button", { name: "Beğendim" }))
    expect(await screen.findByRole("alert")).toHaveTextContent("Portal servisine şu an ulaşılamıyor.")
    expect(screen.getByRole("button", { name: "Beğendim" })).toBeEnabled()
  })
})
