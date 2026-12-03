import { render, screen, within } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import type { ChatStepRef } from "@/lib/chat/types"
import { PlanCard, StepItems, latestPlan, stepLabel } from "./steps"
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

  it("başvuru varsa okumayı, yoksa listelemeyi yazar", () => {
    expect(stepLabel(reread({ arguments: { ref: "a1b2" } }))).toBe("Önceki bir araç sonucunu yeniden okudu")
    expect(stepLabel(reread())).toBe("Yeniden okunabilir araç sonuçlarını listeledi")
  })

  it("sonuç ya da kayıt eki yok; başarısız okumada neden gösterilir", () => {
    render(<StepItems steps={[reread({ arguments: { ref: "a1b2" } }), reread({ ok: false, error: "failed" })]} />)
    expect(screen.getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      "Önceki bir araç sonucunu yeniden okudu",
      "Yeniden okunabilir araç sonuçlarını listeledi — başarısız",
    ])
  })
})
