import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import type { EvalResult } from "../types"
import { RunResults } from "./run-results"

const row = (position: number, attempt: number, passed: boolean, problems: string[] = []) =>
  ({
    position,
    attempt,
    passed,
    problems,
    case_id: null,
    question: `Soru ${position + 1}`,
    expected: "",
    refuse: false,
    answer: "",
    verdict: passed ? "correct" : "incorrect",
    reason: "",
    must_include_ok: null,
    source_ok: null,
    refuse_ok: null,
    sources: [],
    duration_ms: null,
    steps: [],
    notes: [],
  }) as unknown as EvalResult

describe("RunResults (DG tekrar)", () => {
  it("soru başına oranı ve kararsızlığı gösterir, sorunları Türkçe yazar", () => {
    render(
      <RunResults
        results={[row(0, 0, true), row(0, 1, false, ["announced_action"]), row(1, 0, true), row(1, 1, true)]}
        changes={new Map()}
      />
    )
    expect(screen.getByText("kararsız 1/2")).toBeInTheDocument()
    expect(screen.getByText("2/2")).toBeInTheDocument()
    expect(screen.getAllByText(/deneme 2/)).toHaveLength(2)
    expect(screen.getByText(/yapacağını söyleyip yapmama/)).toBeInTheDocument()
  })
})

const step = (tool: string, steps: unknown[] = []) => ({ tool, ok: true, arguments: { query: "kur" }, steps })

describe("RunResults (WA web araması işareti)", () => {
  it("web araması kullanılan soruda rozet ve raporda değişebilir notu; soru sayısı tekrarları tekil sayar", () => {
    const web = { ...row(0, 0, true), steps: [step("web_search")] } as unknown as EvalResult
    const webAgain = { ...row(0, 1, true), steps: [step("web_search")] } as unknown as EvalResult
    const nested = { ...row(1, 0, false), steps: [step("assistant:arastirma", [step("web_search")])] }
    render(
      <RunResults results={[web, webAgain, nested as unknown as EvalResult, row(2, 0, true)]} changes={new Map()} />
    )
    expect(screen.getByText(/Web araması açık: 2 soruda cevap internet sonucuna dayanıyor/)).toBeInTheDocument()
    expect(screen.getAllByText("Web araması")).toHaveLength(3)
  })

  it("web araması yoksa işaret yok", () => {
    render(
      <RunResults
        results={[{ ...row(0, 0, true), steps: [step("search_documents")] } as unknown as EvalResult]}
        changes={new Map()}
      />
    )
    expect(screen.queryByText(/Web araması açık/)).toBeNull()
    expect(screen.queryByText("Web araması")).toBeNull()
  })
})
