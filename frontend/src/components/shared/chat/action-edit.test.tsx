import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { ActionEdit } from "./action-edit"

const ARGS = { summary: "Hisar deneme", gun: 3, acil: false, etiketler: ["a"] }

describe("ActionEdit › argüman formu (OT O4)", () => {
  it("sayı ve evet-hayır alanı türüne uymazsa alanın altında ileti; gönderilmez", async () => {
    const onSubmit = vi.fn()
    render(<ActionEdit args={ARGS} onSubmit={onSubmit} onCancel={vi.fn()} />)
    await userEvent.clear(screen.getByLabelText("gun"))
    await userEvent.type(screen.getByLabelText("gun"), "beş")
    await userEvent.clear(screen.getByLabelText("acil"))
    await userEvent.type(screen.getByLabelText("acil"), "1")
    await userEvent.click(screen.getByRole("button", { name: "Düzenleyip onayla" }))
    expect(
      await screen.findByText("“gun” geçerli bir değer değil (sayı, true / false ya da JSON).")
    ).toBeInTheDocument()
    expect(screen.getByText("“acil” geçerli bir değer değil (sayı, true / false ya da JSON).")).toBeInTheDocument()
    expect(screen.getByLabelText("gun")).toHaveAttribute("aria-invalid", "true")
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it("düzenlenen değerler türüne çevrilip gider; metin olduğu gibi", async () => {
    const onSubmit = vi.fn()
    render(<ActionEdit args={ARGS} onSubmit={onSubmit} onCancel={vi.fn()} />)
    await userEvent.clear(screen.getByLabelText("summary"))
    await userEvent.type(screen.getByLabelText("summary"), " 42 ")
    await userEvent.clear(screen.getByLabelText("acil"))
    await userEvent.type(screen.getByLabelText("acil"), "true")
    await userEvent.click(screen.getByRole("button", { name: "Düzenleyip onayla" }))
    await vi.waitFor(() =>
      expect(onSubmit).toHaveBeenCalledWith({ summary: " 42 ", gun: 3, acil: true, etiketler: ["a"] })
    )
  })
})
