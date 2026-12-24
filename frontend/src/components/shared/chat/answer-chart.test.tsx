import { readFileSync } from "node:fs"
import { join } from "node:path"
import { render, screen, within } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { AnswerChart } from "@/components/shared/chat/answer-chart"
import { AssistantAnswer } from "@/components/shared/chat/answer-parts"
import { parseChartSpec } from "@/lib/charts/chart-spec"
import { setLanguage } from "@/lib/i18n"

interface Sample {
  name: string
  spec: unknown
}
const SAMPLES: { valid: Sample[]; invalid: Sample[] } = JSON.parse(
  readFileSync(join(import.meta.dirname, "../../../../../backend/tests/modules/docgen/chart_samples.json"), "utf8")
)
const fence = (spec: unknown) => `Sonuç.\n\n\`\`\`hisar-chart\n${JSON.stringify(spec)}\n\`\`\``
const reply = (answer: string) => ({ answer, sources: [], steps: [] }) as never

beforeEach(() => {
  setLanguage("tr")
  // Recharts kapsayıcısı boyutu ResizeObserver ile okur (jsdom'da yok)
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
})

describe("sohbet grafik bloğu", () => {
  it.each(SAMPLES.valid.map((s) => [s.name, s.spec]))("geçerli örnek çizilir: %s", (_, spec) => {
    render(<AssistantAnswer result={reply(fence(spec))} showMeta={false} />)
    expect(screen.getByRole("figure")).toBeInTheDocument()
    expect(screen.queryByText(/hisar-chart/)).toBeNull()
  })

  it.each(SAMPLES.invalid.map((s) => [s.name, s.spec]))("geçersiz örnek kartsız düşer: %s", (_, spec) => {
    render(<AssistantAnswer result={reply(fence(spec))} showMeta={false} />)
    expect(screen.queryByRole("figure")).toBeNull()
    expect(screen.queryByText(/hisar-chart|schema_version/)).toBeNull()
    expect(screen.getByText("Sonuç.")).toBeInTheDocument()
  })

  it("başlık, birim, iki serilik lejant ve biçimli veri tablosu", () => {
    const spec = parseChartSpec(JSON.stringify(SAMPLES.valid[0].spec))
    if (!spec) throw new Error("örnek geçersiz")
    render(<AnswerChart spec={spec} />)
    const figure = screen.getByRole("figure", { name: "Çeyreklik gelir (mn TL)" })
    expect(within(figure).getAllByText("2025").length).toBeGreaterThan(0)
    const table = within(figure).getByRole("table", { name: "Grafiğin verileri" })
    expect(within(table).getByRole("rowheader", { name: "Ç1" })).toBeInTheDocument()
    expect(within(table).getByText("12,50")).toBeInTheDocument()
  })

  it("tek seride lejant yok; başlıksız grafik adlandırılır", () => {
    const spec = parseChartSpec(JSON.stringify(SAMPLES.valid[2].spec))
    if (!spec) throw new Error("örnek geçersiz")
    const { container } = render(<AnswerChart spec={spec} />)
    expect(screen.getByRole("figure", { name: "Grafik" })).toBeInTheDocument()
    expect(container.querySelector("ul")).toBeNull()
  })

  it("etiketteki HTML metin olarak kalır", () => {
    const spec = parseChartSpec(
      JSON.stringify({
        schema_version: 1,
        type: "bar",
        title: "<img src=x onerror=alert(1)>",
        categories: ["<b>A</b>"],
        series: [{ name: "X", values: [1] }],
      })
    )
    if (!spec) throw new Error("örnek geçersiz")
    const { container } = render(<AnswerChart spec={spec} />)
    expect(container.querySelector("img, b")).toBeNull()
    expect(screen.getByRole("rowheader", { name: "<b>A</b>" })).toBeInTheDocument()
  })
})
