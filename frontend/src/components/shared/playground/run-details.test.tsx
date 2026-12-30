import { fireEvent, render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"
import type { ChatStepRef } from "@/lib/chat/types"
import { RunDetails } from "./run-details"
import { argumentsText, durationText, filterSteps, runSummary, stepKind, stepOutcome } from "./run-details-model"
import { chatStep } from "@/test/fixtures/chat"

const step = (tool: string, extra: Partial<ChatStepRef> = {}): ChatStepRef => chatStep({ tool, ...extra })
const plan = step("write_todos", { arguments: { todos: [] } })
const kev = step("mcp:Web tarayıcısı/browser_navigate", { arguments: { url: "https://kev" }, duration_ms: 2400 })
const jira = step("mcp:Atlassian Cloud/createJiraIssue", { pending: true })
const failed = step("mcp:Atlassian Cloud/searchJiraIssuesUsingJql", { ok: false, error: "timeout", duration_ms: 30000 })
const sub = step("sub_task:vulnerability-impact-analysis", {
  arguments: { task: "yedek" },
  steps: [step("run_code", { arguments: { code: "print(1)", language: "python" }, output: "1", duration_ms: 900 })],
})

describe("koşu ayrıntısı modeli", () => {
  it("adım türünü ve sonucunu ayırır", () => {
    expect([plan, kev, jira, failed, sub].map(stepKind)).toEqual(["plan", "browser", "write", "system", "agent"])
    expect(stepKind(step("mcp:Envanter/browser_versions"))).toBe("system") // kurumun kendi aracı, tarayıcı değil
    expect(
      [kev, jira, failed, step("x", { ok: false, error: "rejected" }), step("x", { empty: true })].map(stepOutcome)
    ).toEqual(["ok", "pending", "failed", "rejected", "empty"])
  })

  it("özeti alt adımlarla, planı saymadan çıkarır", () => {
    const reply = {
      answer: "",
      sources: [],
      steps: [],
      duration_ms: 41000,
      usage: { prompt_tokens: 9, completion_tokens: 2 },
    }
    expect(runSummary([plan, kev, failed, sub], reply as never)).toEqual({
      steps: 4,
      failed: 1,
      slowest: 30000,
      durationMs: 41000,
      promptTokens: 9,
      completionTokens: 2,
    })
  })

  it("süzgeç planı gizler, hatalı alt adımı olan üst adımı tutar", () => {
    const parent = step("sub_task:x", { steps: [failed] })
    expect(filterSteps([plan, kev, parent], { failedOnly: false, showPlan: false })).toEqual([kev, parent])
    expect(filterSteps([plan, kev, parent], { failedOnly: true, showPlan: true })).toEqual([parent])
  })

  it("süreyi ve girdileri okunur yazar; kodu girdiden ayırır", () => {
    expect(durationText(850, (n) => `${n} sn`)).toBe("850 ms")
    expect(durationText(12400, (n) => `${n} sn`)).toBe("12.4 sn")
    expect(argumentsText(sub.steps![0])).toBe('{\n  "language": "python"\n}')
    expect(argumentsText(jira)).toBeNull()
  })
})

describe("RunDetails", () => {
  const activity = { pending: false, failed: false, steps: [plan, kev, failed, sub], reply: null }

  it("çekmecede özet, adımlar ve açılınca girdi ile sonuç", () => {
    render(<RunDetails activity={activity} elapsed={0} documents={new Map()} />)
    fireEvent.click(screen.getByRole("button", { name: /Ayrıntılar/ }))
    expect(screen.getByText("Koşu ayrıntısı")).toBeTruthy()
    expect(screen.getAllByRole("listitem")).toHaveLength(3) // plan gizli
    expect(screen.getByText("2,4 sn")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: /Alt görev/ }))
    fireEvent.click(screen.getByRole("button", { name: /Kod çalıştırdı/ }))
    expect(screen.getByLabelText("Kod").textContent).toBe("print(1)")
    expect(screen.getByLabelText("Sonuç").textContent).toBe("1")
  })

  it("yalnız hatalar süzgeci ve boş durum", () => {
    const { rerender } = render(<RunDetails activity={activity} elapsed={0} documents={new Map()} />)
    fireEvent.click(screen.getByRole("button", { name: /Ayrıntılar/ }))
    fireEvent.click(screen.getByRole("button", { name: "Yalnız hatalar" }))
    expect(screen.getAllByRole("listitem")).toHaveLength(1)
    fireEvent.click(screen.getByRole("button", { name: /Başarısız/ }))
    expect(screen.getByText("zaman aşımı")).toBeTruthy()
    rerender(<RunDetails activity={{ ...activity, steps: [] }} elapsed={0} documents={new Map()} />)
    expect(screen.getByText(/Asistanı çalıştırınca/)).toBeTruthy()
  })
})
