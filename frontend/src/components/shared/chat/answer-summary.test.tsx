import { fireEvent, render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"
import { AssistantAnswer } from "@/components/shared/chat/answer-parts"
import { NextSteps } from "@/components/shared/chat/answer-summary-parts"

const block = '```hisar-summary\n{"cards":[{"label":"AÇIK RİSK","value":3,"tone":"danger"}]}\n```'
const reply = (answer: string, steps: unknown[] = []) => ({ answer, sources: [], steps }) as never

describe("özet kartları", () => {
  it("tablo hücrelerini korur, kart adıyla aynı hücre rozet olur, blok görünmez", () => {
    const table = "| Cihaz | Sınıf |\n|---|---|\n| ANK-FW01 | Açık risk |"
    render(<AssistantAnswer result={reply(`${table}\n\n${block}`)} showMeta={false} />)
    expect(screen.getByText("ANK-FW01")).toBeTruthy()
    expect(screen.getByText("Açık risk").className).toContain("rounded-full")
    expect(screen.getByText("3")).toBeTruthy()
    expect(screen.queryByText(/hisar-summary/)).toBeNull()
    expect(screen.queryByText(/betik saydı/)).toBeNull()
  })

  it("betik çıktısındaki blok önce gelir ve betikle sayıldığı yazılır", () => {
    const step = { tool: "run_code", ok: true, arguments: {}, output: block }
    render(<AssistantAnswer result={reply("Sonuç.", [step])} showMeta={false} />)
    expect(screen.getByText(/betik saydı/)).toBeTruthy()
  })
})

describe("sonraki adım düğmeleri", () => {
  const next = '```hisar-next\n{"next":["PDF üret"]}\n```'

  it("tıklanınca metni gönderir", () => {
    const onPick = vi.fn()
    render(<NextSteps reply={reply(next)} disabled={false} onPick={onPick} />)
    fireEvent.click(screen.getByRole("button", { name: "PDF üret" }))
    expect(onPick).toHaveBeenCalledWith("PDF üret")
  })

  it("onay beklerken ya da koşu sürerken çıkmaz", () => {
    const waiting = { ...(reply(next) as object), pending_action: { id: "1" } } as never
    const { container, rerender } = render(<NextSteps reply={waiting} disabled={false} onPick={() => undefined} />)
    expect(container.textContent).toBe("")
    rerender(<NextSteps reply={null} disabled={false} onPick={() => undefined} />)
    expect(container.textContent).toBe("")
  })
})
