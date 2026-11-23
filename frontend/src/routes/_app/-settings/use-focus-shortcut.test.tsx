import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useRef } from "react"
import { describe, expect, it } from "vitest"

import { useFocusShortcut } from "./use-focus-shortcut"

function Host() {
  const ref = useRef<HTMLInputElement>(null)
  useFocusShortcut(ref)
  return (
    <>
      <input aria-label="Ara" ref={ref} />
      <textarea aria-label="Not" />
    </>
  )
}

describe("ayar araması kısayolu", () => {
  it("Ctrl+K ve Meta+K odaklar, / odaklamaz, yazarken tetiklenmez", async () => {
    const user = userEvent.setup()
    render(<Host />)
    const search = screen.getByLabelText("Ara")
    await user.keyboard("/")
    expect(search).not.toHaveFocus()
    await user.keyboard("{Control>}k{/Control}")
    expect(search).toHaveFocus()
    search.blur()
    await user.keyboard("{Meta>}k{/Meta}")
    expect(search).toHaveFocus()
    await user.click(screen.getByLabelText("Not"))
    await user.keyboard("{Control>}k{/Control}")
    expect(screen.getByLabelText("Not")).toHaveFocus()
  })
})
