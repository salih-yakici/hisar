/** Koşu ekranının içeriği (KAY Aşama 2): adımla kimlikten eşleşme, düz metin (K12), kısaltma ve vazgeçilen işlem. */
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it } from "vitest"

import type { RunContent, RunDetail, RunEvent } from "../types"
import { RunTimeline } from "./run-timeline"

const run = (timeline: RunEvent[]): RunDetail => ({
  id: "r1",
  api_run_id: null,
  assistant_name: "İK asistanı",
  assistant_slug: "ik",
  channel: "portal",
  completion_tokens: 40,
  context_tokens: 0,
  duration_ms: 2400,
  error_category: null,
  error_code: null,
  fallback_used: false,
  finish: "answered",
  guard_rule: null,
  history_dropped: 0,
  model_role: "strong",
  outcome: "answered",
  prompt_tokens: 300,
  request_id: null,
  retries: 0,
  started_at: "2026-12-02T09:00:00Z",
  timeline,
  tool_calls: [],
  turns: 1,
})

const card = () => within(screen.getByRole("region", { name: "Ne yaptı" }))
/** Üst düzey satırların görünen metni, sırayla */
const shown = () => [...card().getByRole("list", { name: "Adımlar" }).children].map((li) => li.textContent)
const person = { id: "u1", email: "deniz@kurgu.test" }

describe("koşu ekranı: içerik (KAY Aşama 2)", () => {
  type Step = RunContent["steps"][number]
  const full = (text: string) => ({ text, state: "full" as const })
  const input = (name: string, text: string) => ({ name, ...full(text) })
  const step = (id: string, over: Partial<Step>): Step => ({
    id,
    inputs: null,
    titles: null,
    files: null,
    output: null,
    message: null,
    ...over,
  })
  const show = (timeline: RunEvent[], steps: Step[], over: Partial<RunContent> = {}) =>
    render(
      <RunTimeline
        run={run(timeline)}
        content={{ data: { state: "written", steps, truncated: false, created_at: null, ...over } }}
      />
    )
  const item = (i: number) => within(card().getByRole("list", { name: "Adımlar" }).children[i] as HTMLElement)

  it("kimlikle eşleşir, sırayla değil: komut, sonuç, bulunanlar, iç adım, dosya adı", () => {
    show(
      [
        { k: "tool", id: "c1", tool: "run_code", language: "python", ok: true, file_count: 1, file_types: ["pdf"] },
        {
          k: "tool",
          id: "c2",
          tool: "sub_task:general",
          ok: true,
          steps: [{ id: "c2/w1", tool: "web_search", ok: true, count: 8 }],
        },
        { k: "tool", id: "c3", tool: "search_documents", ok: true, count: 2 },
        { k: "tool", tool: "calculate", ok: true },
      ],
      [
        step("c3", {
          inputs: [input("query", "teklif koşulları")],
          titles: [full("Teklif-114.docx"), full("Garanti")],
        }),
        step("c2/w1", { inputs: [input("query", "duvar fiyatı 2026")] }),
        step("c2", { inputs: [input("task", "Rakip fiyatlarını özetle"), input("expected_output", "tablo")] }),
        step("c1", {
          inputs: [input("language", "python"), input("code", "print(1)")],
          output: full("3 ürün bulundu"),
          files: [full("TKF-1025.pdf")],
        }),
      ]
    )
    expect(item(0).getByText("print(1)")).toHaveClass("font-mono")
    expect(item(0).getByRole("group")).toHaveTextContent("Sonuç3 ürün bulundu")
    expect(item(1).getByText("TKF-1025.pdf")).toBeInTheDocument()
    expect(item(2).getByText("Rakip fiyatlarını özetle")).toBeInTheDocument()
    expect(within(item(2).getByRole("list")).getByText("duvar fiyatı 2026")).toBeInTheDocument()
    expect(item(3).getByRole("group").querySelector("pre")).toHaveTextContent("Teklif-114.docx Garanti")
    expect(item(4).queryByRole("group")).toBeNull()
  })

  it("bağlı sisteme giden alanlar adıyla; vazgeçilen işlemin içeriği karar satırında; hata iletisi sonuçta", () => {
    show(
      [
        { k: "approval", tool: "mcp:Jira/create_issue", decision: "reject", approver: person },
        { k: "tool", id: "c1", tool: "mcp:Jira/create_issue", ok: false, error: "rejected" },
        { k: "tool", id: "c2", tool: "mcp:Jira/add_comment", ok: false, error: "tool_error" },
      ],
      [
        step("c1", {
          inputs: [input("[alan]", "a"), input("[alan]", "b"), input("token", "[gizlendi]")],
        }),
        step("c2", { message: full("yorum kapalı") }),
      ]
    )
    expect(shown()).toHaveLength(2)
    expect(item(0).getByText("Yazma işleminden vazgeçildi")).toBeInTheDocument()
    expect(item(0).getByText(/^\[alan\]: a/).textContent).toBe("[alan]: a\n[alan]: b\ntoken: [gizlendi]")
    expect(item(1).getByRole("group")).toHaveTextContent("Sonuçyorum kapalı")
  })

  it("içerik düz metin: HTML, markdown ve bağlantı çizilmez; görünmeyen karakter işaretle (K12)", () => {
    const text = '<img src=x onerror="alert(1)"> **kalın** [tıkla](https://kotu.test) https://kotu.test a\u202Eb'
    const { container } = show(
      [{ k: "tool", id: "c1", tool: "run_code", ok: true, file_count: 1 }],
      [step("c1", { inputs: [input("code", text)], output: full(text), files: [full(text)] })]
    )
    const drawn = text.replace("\u202E", "[U+202E]")
    expect(card().getAllByText(drawn)).toHaveLength(3)
    expect(container.querySelector("img, a, strong")).toBeNull()
  })

  it("kısaltılan metin … ile biter, kısaltılamayan söylenir; sığmayan metin altta yazar", () => {
    show(
      [
        { k: "tool", id: "c1", tool: "run_code", ok: true },
        { k: "tool", id: "c2", tool: "web_search", ok: true },
      ],
      [
        step("c1", {
          inputs: [{ name: "code", text: "", state: "dropped" }],
          output: { text: "uzun çıktı", state: "cut" },
        }),
        step("c2", { inputs: [{ name: "query", text: "uzun arama", state: "cut" }] }),
      ],
      { truncated: true }
    )
    expect(item(0).getByText("kısaltılamadı")).toBeInTheDocument()
    expect(item(0).getByText("uzun çıktı…")).toBeInTheDocument()
    expect(item(1).getByText("uzun arama…")).toBeInTheDocument()
    expect(card().getByText("Koşu çok uzun olduğu için bazı adımların ayrıntısı yazılmadı.")).toBeInTheDocument()
    expect(card().queryByText(/bazı adımlar gösterilmedi/)).toBeNull()
  })

  it("düşen adım ve sığmayan metin ayrı cümle; ikisi birden olabilir", () => {
    show(
      [
        { k: "tool", id: "c1", tool: "run_code", ok: true },
        { k: "model", dropped: 12 },
      ],
      [step("c1", { output: full("bir") })],
      { truncated: true }
    )
    expect(card().getByText("Koşu çok uzun olduğu için bazı adımlar gösterilmedi (12).")).toBeInTheDocument()
    expect(card().getByText("Koşu çok uzun olduğu için bazı adımların ayrıntısı yazılmadı.")).toBeInTheDocument()
  })

  it("asistanda olmayan araç: Tanımsız araç, iç adımda da", () => {
    show(
      [
        { k: "tool", id: "c1", tool: "undefined_tool", ok: false, error: "failed" },
        {
          k: "tool",
          id: "c2",
          tool: "sub_task:general",
          ok: true,
          steps: [{ id: "c2/w1", tool: "undefined_tool", ok: false }],
        },
      ],
      []
    )
    expect(card().getAllByText("Tanımsız araç")).toHaveLength(2)
    expect(card().queryByText(/undefined_tool/)).toBeNull()
  })

  it("süzgeç değişince açılmış sonuç başka satırda açık kalmaz", async () => {
    show(
      [
        { k: "tool", id: "c1", tool: "run_code", ok: true },
        { k: "tool", id: "c2", tool: "run_code", ok: false },
      ],
      [step("c1", { output: full("bir") }), step("c2", { message: full("iki") })]
    )
    await userEvent.click(item(0).getByText("Sonuç"))
    expect(item(0).getByRole("group")).toHaveAttribute("open")
    await userEvent.click(card().getByRole("button", { name: "Sorunlar" }))
    expect(item(0).getByRole("group")).not.toHaveAttribute("open")
  })
})
