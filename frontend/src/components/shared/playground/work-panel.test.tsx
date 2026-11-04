import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"
import { clock } from "./run-details-model"
import { WorkPanel } from "./work-panel"

const step = (tool: string, args: Record<string, unknown> = {}) => ({ tool, arguments: args, ok: true })
const base = { pending: false, failed: false, steps: [], reply: null }

describe("WorkPanel", () => {
  it("süreyi dakika:saniye yazar", () => {
    expect(clock(72)).toBe("01:12")
  })

  it("boşken ne göreceğini söyler", () => {
    render(<WorkPanel activity={base} />)
    expect(screen.getByText("Hazır")).toBeTruthy()
    expect(screen.getByText(/burada görünür/)).toBeTruthy()
  })

  it("canlıda planı ve plan dışı adımları gösterir", () => {
    const plan = step("write_todos", { todos: [{ content: "Yedekleri tara", status: "in_progress" }] })
    render(<WorkPanel activity={{ ...base, pending: true, steps: [plan, step("list_files")] as never }} />)
    expect(screen.getByText(/Çalışıyor · 00:00/)).toBeTruthy()
    expect(screen.getByText("Yedekleri tara")).toBeTruthy()
    expect(screen.getByText("Adımlar (1)")).toBeTruthy()
    expect(screen.getByText(/dosyalara baktı/)).toBeTruthy()
  })

  it("kurumun kapısı doluyken sırayı gösterir, süre sayılmaz (ADR-087)", () => {
    render(<WorkPanel activity={{ ...base, pending: true, queued: 2 }} />)
    expect(screen.getByText("Sırada · 2. sıra")).toBeTruthy()
    expect(screen.getByText(/koşu sırada bekliyor/)).toBeTruthy()
    expect(screen.queryByText(/Çalışıyor/)).toBeNull()
  })

  it("onay bekleyen cevabı ve hatayı ayırır", () => {
    const reply = { answer: "", sources: [], steps: [], pending_action: { id: "1" } }
    const { rerender } = render(<WorkPanel activity={{ ...base, reply: reply as never }} />)
    expect(screen.getByText("Onayını bekliyor")).toBeTruthy()
    rerender(<WorkPanel activity={{ ...base, failed: true }} />)
    expect(screen.getByText("Hata")).toBeTruthy()
  })
})
