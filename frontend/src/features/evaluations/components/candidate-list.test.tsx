import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { CandidateList } from "./candidate-list"

const CANDIDATE = {
  id: "c-1",
  question: "Yıllık izin kaç gün?",
  answer: "**14** gün.",
  rating: -1,
  reason: "wrong",
  note: null,
  created_at: null,
}

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
}

function stubApi(write: () => Response) {
  const bodies: unknown[] = []
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      if (init?.method === "POST") {
        bodies.push(JSON.parse(String(init.body)))
        return Promise.resolve(write())
      }
      return Promise.resolve(json(200, url.endsWith("/candidates") ? [CANDIDATE] : []))
    })
  )
  return bodies
}

async function openDialog() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <CandidateList assistantId="a-1" />
    </QueryClientProvider>
  )
  await userEvent.click(await screen.findByRole("button", { name: "Sete ekle" }))
  return screen.getByRole("dialog")
}

afterEach(() => vi.unstubAllGlobals())

describe("CandidateList › sete ekleme formu", () => {
  it("soru ve beğenilmeyen cevapta doğru cevap zorunlu; ifade sayısı sınırlı", async () => {
    const bodies = stubApi(() => json(200, []))
    await openDialog()
    await userEvent.clear(screen.getByLabelText("Soru"))
    fireEvent.change(screen.getByLabelText("Geçmesi gereken ifadeler"), {
      target: { value: Array.from({ length: 11 }, (_, i) => `ifade ${i}`).join(", ") },
    })
    await userEvent.click(screen.getAllByRole("button", { name: "Sete ekle" }).at(-1)!)
    expect(await screen.findByText("Soruyu yaz.")).toBeInTheDocument()
    expect(screen.getByText("Beğenilmeyen cevap için doğru cevabı yaz.")).toBeInTheDocument()
    expect(screen.getByText("En fazla 10 ifade.")).toBeInTheDocument()
    expect(screen.getByLabelText("Soru")).toHaveAttribute("aria-invalid", "true")
    expect(bodies).toHaveLength(0)
  })

  it("sette olan soruda sunucu hatası soru alanının altında; gövde formdan", async () => {
    const bodies = stubApi(() =>
      json(409, { error: { code: "eval_case_duplicate", message: "raw english", request_id: "r-1" } })
    )
    await openDialog()
    await userEvent.type(screen.getByLabelText("Beklenen cevap"), " 20 gün ")
    await userEvent.type(screen.getByLabelText("Geçmesi gereken ifadeler"), "20 gün, ,İK")
    await userEvent.click(screen.getAllByRole("button", { name: "Sete ekle" }).at(-1)!)
    expect(await screen.findByText("Bu soru sette zaten var. Soruyu değiştir ya da adayı yoksay.")).toBeInTheDocument()
    expect(screen.getByLabelText("Soru")).toHaveAttribute("aria-invalid", "true")
    expect(bodies[0]).toEqual({
      question: "Yıllık izin kaç gün?",
      expected: "20 gün",
      must_include: ["20 gün", "İK"],
      tag: "geri-bildirim",
      refuse: false,
    })
  })
})
