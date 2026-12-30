/** Ortak kısıt satırı: kutu sunucudan gelen değeri izler (DYS). */
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, it, vi } from "vitest"

import { LimitRow } from "./limit-row"

const ROW = { key: "x", value: 8, default: 8, min: 1, max: 64, editable: true, set_by: null }

it("sunucudan yeni değer gelince kutu yenilenir; değer aynıysa yazılan kalır", async () => {
  const mutation = { isPending: false, mutateAsync: vi.fn() }
  const ui = (value: number) => (
    <ul>
      <LimitRow row={{ ...ROW, value }} label="Sınır" save={mutation} reset={mutation} inputClassName="w-24" />
    </ul>
  )
  const { rerender } = render(ui(8))
  const box = screen.getByRole("spinbutton", { name: "Sınır" })
  await userEvent.clear(box)
  await userEvent.type(box, "12")
  rerender(ui(8))
  expect(box).toHaveValue(12)
  rerender(ui(20))
  expect(screen.getByRole("spinbutton", { name: "Sınır" })).toBe(box) // aynı kutu: odak kaybolmaz
  expect(box).toHaveValue(20)
})
