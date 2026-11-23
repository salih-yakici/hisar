import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import type { AssistantInsights } from "../api"
import { Satisfaction } from "./satisfaction"

describe("memnuniyet kartının boş durumu", () => {
  it("emoji yerine erişilebilir adlı beğeni simgeleri", () => {
    const insights = { satisfaction: { up: 0, down: 0, reasons: {} } } as unknown as AssistantInsights
    render(<Satisfaction insights={insights} />)
    expect(screen.getByLabelText("Beğendim")).toBeInTheDocument()
    expect(screen.getByLabelText("Beğenmedim")).toBeInTheDocument()
    expect(screen.getByText(/geri bildirim yok/).textContent).not.toMatch(/👍|👎/)
  })
})
