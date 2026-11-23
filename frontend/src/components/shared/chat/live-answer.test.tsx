import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { LiveAnswer } from "./live-answer"

describe("canlı cevap", () => {
  it("kurumun kapısı doluyken sıradaki yeri söyler (ADR-087)", () => {
    render(
      <LiveAnswer
        live={{ text: "", steps: [], queued: 2 }}
        stopped={false}
        showPlan={false}
        pendingLabel="Düşünüyor…"
      />
    )
    expect(screen.getByRole("status").textContent).toMatch(/sıradasın \(2\. sıra\)/)
  })

  it("sıra yoksa bekleme etiketi", () => {
    render(<LiveAnswer live={{ text: "", steps: [] }} stopped={false} showPlan={false} pendingLabel="Düşünüyor…" />)
    expect(screen.getByRole("status").textContent).toMatch(/Düşünüyor…/)
  })

  it("araç çalışırken kurumun bekleme ifadesinden durum satırı (göç 0096)", () => {
    render(
      <LiveAnswer
        live={{ text: "", steps: [], statusLine: "Belgelerde arıyor" }}
        stopped={false}
        showPlan={false}
        pendingLabel="Düşünüyor…"
      />
    )
    expect(screen.getByRole("status").textContent).toMatch(/Belgelerde arıyor…/)
  })
})
