import { render, screen, within } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import type { ChatStepRef } from "@/lib/chat/types"
import { PlanCard, latestPlan, planOf } from "./plan-card"
import { stepLabel } from "./step-labels"
import { StepItems } from "./step-parts"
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
    expect(latestPlan([plan(first), search, plan(second), search])).toEqual({ items: second, assumptions: [] })
    expect(latestPlan([search])).toBeNull()
  })

  it("adım etiketi tamamlanan sayıyı yazar", () => {
    expect(stepLabel(plan(second))).toBe("Planı güncelledi (1/3 tamam)")
  })

  it("kart maddeleri durumlarıyla, ekran okuyucuya durum adıyla gösterir", () => {
    const p = latestPlan([plan(second)])
    if (!p) throw new Error("plan yok")
    render(<PlanCard plan={p} />)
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

describe("plan adımının ekleri (PY, docs/03 › Plan adımı)", () => {
  const step = chatStep({
    tool: "write_todos",
    arguments: {
      todos: [
        { content: "Bülteni oku", status: "completed", id: "s1", skill: "general", required: true, outcome: "done" },
        { content: "Envanterle karşılaştır", status: "completed", id: "s2", skill: "envanter", outcome: "partial" },
        { content: "Sistemi güncelle", status: "completed", id: "s3", skill: "envanter", outcome: "failed" },
        { content: "Rapor yaz", status: "pending", id: "s4", depends_on: ["s2"], required: true },
      ],
      assumptions: ["Kapsam: yalnızca üretim sunucuları", 7],
    },
  })

  it("beceri, zorunluluk ve sonuç okunur; bilinmeyen sonuç ve metin olmayan varsayım atlanır", () => {
    const p = planOf({ todos: [{ content: "x", status: "pending", outcome: "belki", required: "evet" }] })
    expect(p).toEqual({ items: [{ content: "x", status: "pending" }], assumptions: [] })
    expect(latestPlan([step])?.assumptions).toEqual(["Kapsam: yalnızca üretim sunucuları"])
  })

  it("kart zorunlu ve sonuç rozetlerini, özel beceriyi ve varsayımları gösterir; yapılamayan adım üstü çizilmez", () => {
    const p = latestPlan([step])
    if (!p) throw new Error("plan yok")
    render(<PlanCard plan={p} />)
    const card = screen.getByRole("region", { name: "Plan" })
    expect(within(card).getByText("3/4 tamam")).toBeInTheDocument()
    const [first, second, third, fourth] = within(card).getAllByRole("listitem")
    expect(first).toHaveTextContent("Tamam: Bülteni okuZorunlu")
    expect(first).not.toHaveTextContent("general")
    expect(second).toHaveTextContent("Envanterle karşılaştırKısmen yapıldıenvanter")
    expect(third).toHaveTextContent("Yapılamadı")
    expect(within(third).getByText("Sistemi güncelle")).not.toHaveClass("line-through")
    expect(within(first).getByText("Bülteni oku")).toHaveClass("line-through")
    expect(fourth).toHaveTextContent("Bekliyor: Rapor yazZorunlu")
    expect(within(card).getByText("Varsayımlar")).toBeInTheDocument()
    expect(within(card).getByText("Kapsam: yalnızca üretim sunucuları")).toBeInTheDocument()
  })
})

describe("netleştirme adımı (PY kabul 4)", () => {
  const clarify = (questions?: unknown) =>
    chatStep({ tool: "clarify", arguments: questions === undefined ? {} : { questions } })

  it("etiket soru sayısını yazar; gömülü pencerede (sorusuz) genel etiket", () => {
    const qs = [
      { question: "Hangi ortam?", default: "üretim" },
      { question: "Hangi tarih aralığı?", default: "son 30 gün" },
    ]
    expect(stepLabel(clarify(qs))).toBe("Netleştirme için 2 soru sordu")
    expect(stepLabel(clarify())).toBe("Netleştirme sorusu sordu")
  })

  it("adım listesinde sorular önerilen varsayılanla", () => {
    render(
      <StepItems steps={[clarify([{ question: "Hangi ortam?", default: "üretim" }, { question: "Rapor dili?" }])]} />
    )
    const [step] = screen.getAllByRole("listitem")
    expect(step).toHaveTextContent("Netleştirme için 2 soru sordu")
    const questions = within(step)
      .getAllByRole("listitem")
      .map((li) => li.textContent)
    expect(questions).toEqual(["Hangi ortam? — önerilen: üretim", "Rapor dili?"])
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
