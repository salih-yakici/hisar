import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it } from "vitest"

import { type AssistantHealthReport, AssistantHealthPanel } from "@/components/shared/assistant-health-panel"

const row = (slug: string, name: string, runs: number) => ({
  slug,
  name,
  runs,
  answered: runs,
  not_found: 0,
  errors: 0,
  avg_ms: 1000,
  p95_ms: 2000,
  avg_context_tokens: 100,
  windowed: 0,
  errors_by_category: {},
  liked: 0,
  disliked: 0,
})

const report = {
  start: "2026-11-01",
  end: "2026-11-23",
  retention_days: 90,
  assistants: [row("c", "Çağrı", 5), row("i", "İzin", 9), row("a", "Ajanda", 1)],
  guard_blocks: [],
  connections: [],
  recent_errors: [],
} as unknown as AssistantHealthReport

const names = (table: HTMLElement) =>
  within(table)
    .getAllByRole("row")
    .slice(1)
    .map((r) => within(r).getAllByRole("cell")[0].textContent)

describe("asistan karşılaştırma tablosu (TanStack Table)", () => {
  it("başlığa tıklayınca sıralama yönü değişir; metin sütunu Türkçe harf sırasıyla", async () => {
    render(<AssistantHealthPanel report={report} />)
    const table = screen.getByRole("table")
    const runs = within(table).getByRole("columnheader", { name: /Çağrı/ })
    expect(runs).toHaveAttribute("aria-sort", "descending")
    expect(names(table)).toEqual(["İzin", "Çağrı", "Ajanda"])
    await userEvent.click(within(runs).getByRole("button"))
    expect(runs).toHaveAttribute("aria-sort", "ascending")
    const name = within(table).getByRole("columnheader", { name: /Asistan/ })
    await userEvent.click(within(name).getByRole("button"))
    expect(name).toHaveAttribute("aria-sort", "ascending")
    expect(names(table)).toEqual(["Ajanda", "Çağrı", "İzin"])
  })
})
