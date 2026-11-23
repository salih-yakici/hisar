import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { ApiError } from "@/lib/api-error"

import { InlineError } from "./inline-error"

describe("InlineError", () => {
  it("hata yokken hiçbir şey çizmez", () => {
    const { container } = render(<InlineError error={null} />)
    expect(container).toBeEmptyDOMElement()
  })

  it("ApiError kodunu çeviriyle gösterir", () => {
    render(<InlineError error={new ApiError(403, "forbidden", null)} />)
    expect(screen.getByRole("alert")).toHaveTextContent("Bu işlem için yetkin yok. Kurum yöneticinden yetki iste.")
  })

  it("metin verilirse onu gösterir", () => {
    render(<InlineError as="span">Eşik 0–100 arası.</InlineError>)
    expect(screen.getByRole("alert").tagName).toBe("SPAN")
  })
})
