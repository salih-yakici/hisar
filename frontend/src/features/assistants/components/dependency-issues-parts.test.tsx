/** Bağımlılık listesi (SAS): değerlendirme sorunlarının düğmesi Değerlendir adımına götürür. */
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import type { DependencyIssue } from "@/features/assistants/api"
import { DependencyList } from "@/features/assistants/components/dependency-issues-parts"

vi.mock("@tanstack/react-router", () => ({
  Link: ({ children }: { children: React.ReactNode }) => <a href="/">{children}</a>,
}))

const issue = (kind: string): DependencyIssue =>
  ({ kind, severity: "warning", target: "eval", subject: "x", message: "Araç artık yok.", case: 2 }) as DependencyIssue

describe("bağımlılık listesi › adım bağlantısı (SAS)", () => {
  it("eval_tool_missing: “Değerlendirmeye git” onStep('evaluate') çağırır", async () => {
    const onStep = vi.fn()
    render(<DependencyList issues={[issue("eval_tool_missing")]} onStep={onStep} />)
    await userEvent.click(screen.getByRole("button", { name: "Değerlendirmeye git" }))
    expect(onStep).toHaveBeenCalledWith("evaluate")
  })

  it("yetenek sorunu Yeteneklere götürür", async () => {
    const onStep = vi.fn()
    render(<DependencyList issues={[issue("skill_missing")]} onStep={onStep} />)
    await userEvent.click(screen.getByRole("button", { name: "Yeteneklere git" }))
    expect(onStep).toHaveBeenCalledWith("capabilities")
  })
})
