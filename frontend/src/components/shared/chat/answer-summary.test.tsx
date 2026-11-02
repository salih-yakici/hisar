import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"
import { AssistantAnswer } from "./answer"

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
