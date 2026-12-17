import { describe, expect, it } from "vitest"

import { changes, previousDone, rowProblems, score, usedWebSearch } from "./report"
import type { EvalResult, EvalRun } from "./types"

const run = (id: string, created_at: string, status = "done", passed = 1, total = 2) =>
  ({ id, created_at, status, passed, total }) as EvalRun
const result = (position: number, question: string, passed: boolean) => ({ position, question, passed }) as EvalResult

describe("değerlendirme raporu", () => {
  it("puan ve önceki biten koşu", () => {
    expect(score(run("a", "2026-10-05T10:00:00Z", "done", 3, 4))).toBe(0.75)
    expect(score(run("a", "x", "done", 0, 0))).toBe(0)
    const runs = [
      run("c", "2026-10-05T12:00:00Z"),
      run("b", "2026-10-05T11:00:00Z", "failed"),
      run("a", "2026-10-05T10:00:00Z"),
    ]
    expect(previousDone(runs, runs[0])?.id).toBe("a") // hatalı koşu atlanır
    expect(previousDone(runs, runs[2])).toBeUndefined()
  })

  it("soru metnine göre değişim", () => {
    const before = [result(0, "Yıllık izin?", false), result(1, "Mesai?", true)]
    const now = [result(0, "  yıllık   İZİN? ", true), result(1, "Mesai?", false), result(2, "Yeni?", true)]
    expect([...changes(now, before)]).toEqual([
      [0, "improved"],
      [1, "regressed"],
      [2, "new"],
    ])
    expect(changes(now, undefined).get(0)).toBe("new")
  })

  it("satır sorunları sunucu kuralıyla aynı", () => {
    const problems = rowProblems([
      { question: "A?", expected: "x", must_include: [], refuse: false },
      { question: "", expected: "x", must_include: [], refuse: false },
      { question: "a? ", expected: "y", must_include: [], refuse: false },
      { question: "B?", expected: "", must_include: [], refuse: false },
      { question: "C?", expected: "", must_include: ["14"], refuse: false },
      { question: "D?", expected: "", must_include: [], refuse: true },
    ])
    expect([...problems.keys()]).toEqual([1, 2, 3])
  })
})

describe("usedWebSearch (WA)", () => {
  const step = (tool: string, steps?: unknown[]) => ({ tool, ok: true, arguments: {}, steps })
  it("doğrudan ya da alt adımda web_search varsa true; yoksa ve adım yoksa false", () => {
    expect(usedWebSearch({ steps: [step("web_search")] } as EvalResult)).toBe(true)
    expect(
      usedWebSearch({ steps: [step("sub_task:x", [step("calculate", [step("web_search")])])] } as EvalResult)
    ).toBe(true)
    expect(usedWebSearch({ steps: [step("search_documents")] } as EvalResult)).toBe(false)
    expect(usedWebSearch({} as EvalResult)).toBe(false)
  })
})
