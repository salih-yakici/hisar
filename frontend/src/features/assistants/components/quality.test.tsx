import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { QualityRing } from "./quality-ring"
import { weeklyQuality } from "./quality-vs-feedback-chart"

const run = (id: string, day: string, passed: number) => ({
  run_id: id,
  finished_at: `${day}T10:00:00Z`,
  total: 10,
  passed,
  partial: 0,
  failed: 10 - passed,
  score: passed / 10,
})

describe("kalite", () => {
  it("halka son skoru ve önceki 3 ölçümü gösterir; ölçüm yoksa boş durum", () => {
    const evals = [
      run("4", "2026-10-09", 9),
      run("3", "2026-10-02", 8),
      run("2", "2026-09-25", 8),
      run("1", "2026-09-18", 6),
      run("0", "2026-09-11", 5),
    ]
    const { rerender } = render(<QualityRing evals={evals} empty="yok" />)
    expect(screen.getByRole("img", { name: "Kalite skoru %90" })).toBeInTheDocument()
    expect(screen.getByRole("list", { name: "Önceki ölçümler" }).children).toHaveLength(3)
    rerender(<QualityRing evals={[]} empty="Değerlendirme çalıştır" />)
    expect(screen.getByText("Değerlendirme çalıştır")).toBeInTheDocument()
  })

  it("haftalık birleştirme: geri bildirim oranı ve haftanın ölçümü", () => {
    const weeks = weeklyQuality(
      "2026-10-05",
      "2026-10-18",
      [
        { day: "2026-10-06", up: 3, down: 1 },
        { day: "2026-10-13", up: 0, down: 2 },
      ],
      [run("1", "2026-10-08", 9)]
    )
    expect(weeks).toEqual([
      { day: "2026-10-05", up: 3, down: 1, rate: 75, quality: 90 },
      { day: "2026-10-12", up: 0, down: 2, rate: 0, quality: null },
    ])
  })
})
