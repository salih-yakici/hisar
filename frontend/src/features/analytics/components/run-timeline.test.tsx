/** Koşu zaman çizelgesi: her olay türü kendi etiketiyle; arama ön kontrolü (`route`) yedek model satırına düşmez (AKK). */
import { render, screen, within } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import type { RunDetail, RunEvent } from "../types"
import { RunTimeline } from "./run-timeline"

// `approval` ve `limit` henüz üretilen kümede yok (KAY): ön yüz kaynaktan önce tanır (ADR-098 ek 3)
vi.mock("@/lib/api-types.gen", async (original) => {
  const gen = await original<typeof import("@/lib/api-types.gen")>()
  return { ...gen, runEventOutKValues: [...new Set<string>([...gen.runEventOutKValues, "approval", "limit"])] }
})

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

/** Zaman çizelgesi satırları sırayla: her satırın görünen metni. */
function rows(timeline: RunEvent[]) {
  render(<RunTimeline run={run(timeline)} />)
  const list = within(screen.getByRole("region", { name: "Zaman çizelgesi" })).getByRole("list")
  return within(list)
    .getAllByRole("listitem")
    .map((li) => li.textContent)
}

describe("koşu zaman çizelgesi", () => {
  it("koruma ön kontrolü: etiket ve kararın ayrıntısı; yedek model etiketi yok", () => {
    const [needs, skip] = rows([
      { k: "route", search: true, reason: "model", phase: "guard", ms: 300 },
      { k: "route", search: false, reason: "model", phase: "guard", ms: 250 },
    ])
    expect(needs).toContain("Kaynak koruması ön kontrolü")
    expect(needs).toContain("doküman gerekli")
    expect(skip).toContain("Kaynak koruması ön kontrolü")
    expect(skip).toContain("doküman gerekmez")
    expect(screen.queryByText("Yedek modele geçildi")).not.toBeInTheDocument()
  })

  it("routed kipinin ön kontrolü (phase yok) ve karar verilemeyen ön kontrol", () => {
    const [routed, undecided] = rows([
      { k: "route", search: false, reason: "model" },
      { k: "route", search: true, reason: "timeout" },
    ])
    expect(routed).toContain("Arama ön kontrolü")
    expect(routed).toContain("doküman gerekmez")
    expect(undecided).toContain("Arama ön kontrolü")
    expect(undecided).toContain("karar verilemedi, arandı")
  })

  it("mevcut dört tür kendi etiketiyle (yedek model açık dalında)", () => {
    const [model, tool, retry, fallback] = rows([
      { k: "model", tools: 1, ms: 900, tokens: 120 },
      { k: "tool", tool: "search_documents", ok: true, count: 3, ms: 200 },
      { k: "retry", reason: "empty" },
      { k: "fallback", reason: "gateway_unavailable" },
    ])
    expect(model).toContain("Model turu")
    expect(model).toContain("1 araç istedi")
    expect(tool).toContain("search_documents")
    expect(tool).toContain("3 kayıt")
    expect(retry).toContain("Yeniden istendi")
    expect(retry).toContain("boş cevap")
    expect(fallback).toContain("Yedek modele geçildi")
    expect(fallback).toContain("model servisine ulaşılamadı")
  })

  it("onay ve sınıra takılan çağrı kendi etiketiyle (KAY)", () => {
    const upcoming = [
      { k: "approval", tool: "jira_create" },
      { k: "limit", tool: "run_code", count: 2 },
      { k: "limit", tool: "run_code" },
    ] as unknown as RunEvent[]
    const [approval, limit, uncounted] = rows(upcoming)
    expect(approval).toBe("Yazma onayıjira_create")
    expect(limit).toBe("Araç sınırına takıldırun_code · 2 çağrı yapılmadı")
    expect(uncounted).toBe("Araç sınırına takıldırun_code")
  })
})
