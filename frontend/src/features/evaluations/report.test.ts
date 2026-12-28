import { describe, expect, it } from "vitest"

import { comparedRuns, newestFirst, previousDone, rowProblems, score, usedWebSearch } from "./report"
import type { EvalResult, EvalRun } from "./types"

const run = (id: string, created_at: string, status = "done", passed = 1, total = 2) =>
  ({ id, created_at, status, passed, total }) as EvalRun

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

  it("karşılaştırılan koşular: varsayılan son iki; seçim biten koşuysa o", () => {
    const runs = [
      run("d", "2026-10-05T13:00:00Z", "running"),
      run("c", "2026-10-05T12:00:00Z"),
      run("b", "2026-10-05T11:00:00Z"),
      run("a", "2026-10-05T10:00:00Z"),
    ]
    const ids = (selected: { base?: string; other?: string }) => {
      const found = comparedRuns(runs, selected)
      return found && [found.base.id, found.other.id]
    }
    expect(ids({})).toEqual(["b", "c"])
    expect(ids({ base: "a" })).toEqual(["a", "c"])
    expect(ids({ other: "b" })).toEqual(["a", "b"])
    expect(ids({ base: "yok", other: "d" })).toEqual(["b", "c"]) // bilinmeyen ve sürmekte olan seçim düşer
    expect(comparedRuns(runs.slice(0, 2), {})).toBeUndefined()
  })

  it("yan yana çift: sunucunun sırası ne olursa olsun form kolu önce, tabanı kendi kolu (IAK)", () => {
    const at = "2026-12-28T10:20:00Z"
    const form = run("form", at)
    const arm = { ...run("taban", at), base_for_run_id: "form" }
    const old = run("eski", "2026-12-27T10:00:00Z")
    for (const runs of [
      [form, arm, old],
      [arm, form, old],
    ]) {
      expect(newestFirst(runs).map((r) => r.id)).toEqual(["form", "taban", "eski"])
      expect(previousDone(runs, form)?.id).toBe("taban")
      expect(previousDone(runs, arm)?.id).toBe("eski")
      const pair = comparedRuns(runs, {})
      expect([pair?.base.id, pair?.other.id]).toEqual(["taban", "form"])
    }
    // Sonraki koşunun öncekisi çiftin form koludur
    expect(previousDone([arm, form], run("yeni", "2026-12-29T10:00:00Z"))?.id).toBe("form")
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
