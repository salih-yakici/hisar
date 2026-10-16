import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { SemanticGuardNote } from "./semantic-guard-note"

describe("SemanticGuardNote (AK)", () => {
  it("platform korumasını ayar sunmadan anlatır", () => {
    render(<SemanticGuardNote />)
    expect(screen.getByRole("note", { name: "Anlamsal koruma: platform genelinde açık" })).toBeInTheDocument()
    expect(screen.getByText(/kapatılamaz/)).toBeInTheDocument()
    expect(screen.queryByRole("switch")).not.toBeInTheDocument()
  })
})
