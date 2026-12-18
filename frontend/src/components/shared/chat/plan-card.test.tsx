import { render, screen, within } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import type { ChatStepRef } from "@/lib/chat/types"
import { PlanCard, latestPlan } from "./plan-card"
import { StepItems, stepLabel } from "./steps"
import { chatStep } from "@/test/fixtures/chat"

const plan = (todos: unknown): ChatStepRef => chatStep({ tool: "write_todos", arguments: { todos } })
const search = chatStep({ tool: "search_documents", arguments: { query: "x" } })

describe("plan (AM2)", () => {
  const first = [{ content: "Bülteni oku", status: "in_progress" }]
  const second = [
    { content: "Bülteni oku", status: "completed" },
    { content: "Envanterle karşılaştır", status: "in_progress" },
    { content: "Rapor yaz", status: "pending" },
  ]

  it("plan güncellendikçe son liste geçerli; plansız adımlarda yok", () => {
    expect(latestPlan([plan(first), search, plan(second), search])).toEqual(second)
    expect(latestPlan([search])).toBeNull()
  })

  it("adım etiketi tamamlanan sayıyı yazar", () => {
    expect(stepLabel(plan(second))).toBe("Planı güncelledi (1/3 tamam)")
  })

  it("kart maddeleri durumlarıyla, ekran okuyucuya durum adıyla gösterir", () => {
    render(<PlanCard items={latestPlan([plan(second)])!} />)
    const card = screen.getByRole("region", { name: "Plan" })
    expect(within(card).getByText("1/3 tamam")).toBeTruthy()
    const items = within(card).getAllByRole("listitem")
    expect(items.map((li) => li.textContent)).toEqual([
      "Tamam: Bülteni oku",
      "Sürüyor: Envanterle karşılaştır",
      "Bekliyor: Rapor yaz",
    ])
  })
})

describe("araç sonucunu yeniden okuma adımı (BG)", () => {
  const reread = (p: Partial<ChatStepRef> = {}) => chatStep({ tool: "read_tool_result", ...p })
  const LABEL = "Önceki araç sonuçlarına yeniden baktı"

  it("tek, tarafsız etiket; mühürlü adımda (argümansız) da aynı", () => {
    expect(stepLabel(reread({ arguments: { ref: "a1b2" } }))).toBe(LABEL)
    expect(stepLabel(reread())).toBe(LABEL)
  })

  it("sonuç ya da kayıt eki yok; başarısız ref'li okumada neden gösterilir", () => {
    render(
      <StepItems
        steps={[
          reread({ arguments: { ref: "a1b2" } }),
          reread(),
          reread({ arguments: { ref: "a1b2" }, ok: false, error: "failed" }),
        ]}
      />
    )
    expect(screen.getAllByRole("listitem").map((li) => li.textContent)).toEqual([LABEL, LABEL, `${LABEL} — başarısız`])
  })
})
