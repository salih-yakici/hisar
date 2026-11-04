import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { api } from "@/lib/api-client"
import { TaskRunView } from "./task-run-view"

const view = () =>
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <TaskRunView taskId="t1" runId="r1" />
    </QueryClientProvider>
  )
const respond = (transcript: unknown) =>
  vi
    .spyOn(api, "get")
    .mockImplementation(async (url: string) => (url.endsWith("/transcript") ? transcript : []) as never)

describe("görev koşusu dökümü (GK)", () => {
  afterEach(() => vi.restoreAllMocks())

  it("süren koşuda son adımı, planı ve iç içe alt görevi gösterir", async () => {
    respond({
      status: "running",
      answer: null,
      steps: [
        { tool: "write_todos", ok: true, arguments: { todos: [{ content: "Bülteni oku", status: "in_progress" }] } },
        {
          tool: "sub_task:research",
          ok: true,
          running: true,
          arguments: { task: "Bülteni oku" },
          steps: [{ tool: "search_documents", ok: true, arguments: { query: "envanter" } }],
        },
      ],
    })
    view()
    expect(await screen.findByText("Çalışıyor: Dokümanlarda aradı: “envanter”")).toBeTruthy()
    expect(screen.getByRole("region", { name: "Plan" })).toBeTruthy()
    expect(screen.getByRole("complementary", { name: "Çalışma paneli" })).toBeTruthy()
    expect(screen.getByText(/Alt görev \(research\): Bülteni oku/)).toBeTruthy()
  })

  it("biten koşuda cevabı sohbetteki gibi biçimli ve atıflı gösterir", async () => {
    respond({
      status: "completed",
      answer: "## Özet\n\n- Kritik açık var [1]",
      steps: [{ tool: "search_documents", ok: true, arguments: { query: "bülten" } }],
      sources: [{ n: 1, document_id: "d1", filename: "bulten.pdf", heading_path: [], page_from: null }],
      files: [],
    })
    view()
    expect(await screen.findByRole("heading", { name: "Özet" })).toBeTruthy()
    expect(screen.getAllByText(/bulten\.pdf/).length).toBeGreaterThan(0)
    expect(screen.getByText("Tamamlandı")).toBeTruthy()
  })

  it("biten koşuda cevabı gösterir, durum satırı yok", async () => {
    respond({ status: "completed", answer: "Rapor hazır.", steps: [] })
    view()
    expect(await screen.findByText("Rapor hazır.")).toBeTruthy()
    expect(screen.queryByRole("status")).toBeNull()
    expect(screen.getByText("Bu koşuda araç kullanılmadı.")).toBeTruthy()
  })
})
