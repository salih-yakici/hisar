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
