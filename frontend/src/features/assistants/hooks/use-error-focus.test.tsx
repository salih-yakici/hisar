/** Hata odağı kayıt bitene kadar bekler: kapalı alan odak alamaz (TPD). */
import { fireEvent, render, screen } from "@testing-library/react"
import { useForm } from "react-hook-form"
import { expect, it, vi } from "vitest"

import { newAssistantValues } from "@/features/assistants/wizard-values"
import type { WizardValues } from "../schemas"
import { useErrorFocus } from "./use-error-focus"

function Probe({ pending }: { pending: boolean }) {
  const form = useForm<WizardValues>({ defaultValues: newAssistantValues() })
  const { fieldsRef, showErrors } = useErrorFocus({ form, step: 0, onStep: vi.fn(), pending })
  const fail = () => {
    form.setError("name", { message: "x" })
    showErrors()
  }
  return (
    <>
      <button onClick={fail}>Hata</button>
      <fieldset ref={fieldsRef} disabled={pending}>
        <input aria-label="Ad" aria-invalid={!!form.formState.errors.name} />
      </fieldset>
    </>
  )
}

it("alanlar kapalıyken istenen odak, açıldıkları çizimde verilir", () => {
  const view = render(<Probe pending />)
  fireEvent.click(screen.getByRole("button", { name: "Hata" }))
  const field = screen.getByRole("textbox", { name: "Ad" })
  expect(field).toHaveAttribute("aria-invalid", "true")
  expect(field).not.toHaveFocus()
  view.rerender(<Probe pending={false} />)
  expect(field).toHaveFocus()
})
