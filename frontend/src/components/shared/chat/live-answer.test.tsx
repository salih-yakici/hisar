import { render, screen } from "@testing-library/react"
import type { ComponentProps } from "react"
import { describe, expect, it } from "vitest"

import type { ChatStepRef } from "@/lib/chat/types"
import { LiveAnswer } from "./live-answer"

describe("canlı cevap", () => {
  it("kurumun kapısı doluyken sıradaki yeri söyler (ADR-087)", () => {
    render(
      <LiveAnswer
        live={{ text: "", steps: [], queued: { position: 2, code: false } }}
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

  const CODE_QUEUE = "Kod çalıştırma sırasındasın (3. sıra). Sıran gelince kendiliğinden başlar."
  const show = (live: ComponentProps<typeof LiveAnswer>["live"], stopped = false) => (
    <LiveAnswer live={live} stopped={stopped} showPlan={false} pendingLabel="Düşünüyor…" />
  )

  it.each(["", "Müşteri kaydını buldum."])("kod sırası metin %j iken görünür (CAK)", (text) => {
    render(show({ text, steps: [], statusLine: "Kod çalıştırıyor", queued: { position: 3, code: true } }))
    expect(screen.getByRole("status")).toHaveTextContent(CODE_QUEUE)
    expect(screen.queryByText(/Kod çalıştırıyor/)).toBeNull()
    if (text) expect(screen.getByText(text)).toBeInTheDocument()
  })

  it("metin varken çalışan araç aynı satırda; araç yoksa satır boş, durdurulunca yok (CAK)", () => {
    const step = { tool: "run_code", ok: true, arguments: {} } as ChatStepRef
    const live = { text: "Hesaplıyorum.", steps: [step] }
    const { rerender } = render(show({ ...live, statusLine: "Kod çalıştırıyor" }))
    const line = screen.getByRole("status")
    expect(line).toHaveTextContent("Kod çalıştırıyor…")
    rerender(show(live))
    expect(screen.getByRole("status")).toBe(line) // canlı bölge aynı öğe: sonraki satır da okunur
    expect(line).toBeEmptyDOMElement()
    rerender(show({ ...live, queued: { position: 3, code: true } }, true))
    expect(screen.queryByText(CODE_QUEUE)).toBeNull()
  })
})
