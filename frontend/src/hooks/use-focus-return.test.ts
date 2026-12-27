import { renderHook } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { useFocusReturn } from "./use-focus-return"

const closed = (hook: ReturnType<typeof useFocusReturn>) => {
  const event = new Event("close", { cancelable: true })
  hook.onCloseAutoFocus(event)
  return event
}

describe("useFocusReturn", () => {
  it("odak açan düğmeye döner", () => {
    const button = document.body.appendChild(document.createElement("button"))
    const { result } = renderHook(() => useFocusReturn())
    button.focus()
    result.current.onOpenAutoFocus()
    button.blur()
    expect(closed(result.current).defaultPrevented).toBe(true)
    expect(button).toHaveFocus()
    button.remove()
  })

  it("açan öğe body ise (Safari) karışmaz: Radix'in varsayılanı işler", () => {
    const { result } = renderHook(() => useFocusReturn())
    expect(document.body).toHaveFocus()
    result.current.onOpenAutoFocus()
    expect(closed(result.current).defaultPrevented).toBe(false)
  })
})
