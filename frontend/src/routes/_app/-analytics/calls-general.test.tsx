/** Görüşme analitiği › genel sohbetin sesli görüşmesi (GSA): yerleşik asistan ham ad (`general-assistant`) yerine
 * "Genel asistan" adıyla listede, ayrıntıda ve asistan süzgecinde görünür. */
import { screen, waitFor, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { VoiceCallDetail } from "@/features/analytics/types"
import { callStats } from "@/test/fixtures/analytics"
import { PENDING, me, renderRoute, stubApi } from "@/test/app-router"

const ADMIN = me(["voice.calls.view"])
const CALL_ID = "0b6a9f3e-1c2d-4e5f-8a9b-0c1d2e3f4a5b"
const DETAIL: VoiceCallDetail = {
  id: CALL_ID,
  assistant: "general-assistant",
  actor: "ali@test",
  created_at: "2026-11-10T09:00:00Z",
  duration_s: 60,
  turns: 1,
  end_reason: "silence",
  errors: ["stt:speech_unavailable"],
  interruptions: 1,
  latency_avg_ms: 1200,
  analysis_status: "done",
  sentiment: "positive",
  quality_score: 0.5,
  stt: { avg_ms: 200, max_ms: 300 },
  llm: { avg_ms: 800, max_ms: null },
  tts: { avg_ms: null, max_ms: null },
  user_talk_s: 12,
  bot_talk_s: 30,
  latency_p95_ms: 1900,
  summary: "Ali izin sordu.",
  topics: ["izin"],
  reason: "İzin hakkı",
  checklist: [
    { item: "Ad soruldu mu?", result: "met", evidence: "Adınız?", turn: 0 },
    { item: "Yasak ifade?", result: "not_met", evidence: "", turn: null },
  ],
  analysis_error: null,
  purged: false,
  transcript: [
    { seq: 0, role: "assistant", text: "Adınız?", at_ms: 0, interrupted: false },
    { seq: 1, role: "user", text: "Ali", at_ms: 7400, interrupted: false },
    { seq: 2, role: "assistant", text: "On dört", at_ms: 9000, interrupted: true },
  ],
}
const ROW = {
  id: CALL_ID,
  actor: "ayse@ornek.com",
  analysis_status: "done",
  assistant: "general-assistant",
  created_at: "2026-11-22T10:00:00Z",
  duration_s: 95,
  end_reason: "client_left",
  errors: [],
  interruptions: 0,
  latency_avg_ms: 800,
  quality_score: 0.7,
  sentiment: null,
  turns: 4,
}

afterEach(() => vi.unstubAllGlobals())

describe("Görüşme analitiği › genel asistan", () => {
  it("listede ve seçilen görüşmenin ayrıntısında Genel asistan adıyla", async () => {
    stubApi({
      "/assistants": [],
      "/voice/calls": { items: [ROW], total: 1, retention_days: 30 },
      [`/voice/calls/${CALL_ID}`]: DETAIL,
    })
    await renderRoute(`/analytics/calls/list?call=${CALL_ID}`, ADMIN)
    const list = await screen.findByRole("list", { name: "Görüşmeler" })
    expect(within(list).getByRole("button", { pressed: true })).toHaveTextContent("Genel asistan")
    expect(await screen.findByText("Ali izin sordu.")).toBeInTheDocument()
    expect(screen.queryByText(/general-assistant/)).toBeNull()
  })

  it("ayrıntı sayfasında Genel asistan adıyla", async () => {
    stubApi({ "/assistants": [], [`/voice/calls/${CALL_ID}`]: DETAIL })
    await renderRoute(`/analytics/calls/${CALL_ID}`, ADMIN)
    expect(await screen.findByText("Ali izin sordu.")).toBeInTheDocument()
    expect(screen.getAllByText(/Genel asistan/).length).toBeGreaterThan(0)
    expect(screen.queryByText(/general-assistant/)).toBeNull()
  })

  it("asistan süzgecinde genel asistan seçeneği", async () => {
    stubApi({ "/assistants": [], "/voice/calls/summary": callStats(), "/voice/calls": PENDING })
    await renderRoute("/analytics/calls", ADMIN)
    expect(await screen.findByRole("option", { name: "Genel asistan" })).toHaveValue("general-assistant")
  })

  it("kurum ad verdiyse listede, ayrıntıda ve süzgeçte o ad (IKK)", async () => {
    const reads = {
      "/tenants/me": { general_assistant: true, general_assistant_name: "Ada", limits: {} },
      "/assistants": [],
      "/voice/calls": { items: [ROW], total: 1, retention_days: 30 },
      "/voice/calls/summary": callStats(),
      [`/voice/calls/${CALL_ID}`]: DETAIL,
    }
    stubApi(reads)
    const { router } = await renderRoute(`/analytics/calls/list?call=${CALL_ID}`, ADMIN)
    const list = await screen.findByRole("list", { name: "Görüşmeler" })
    await waitFor(() => expect(within(list).getByRole("button", { pressed: true })).toHaveTextContent("Ada"))
    await router.navigate({ to: "/analytics/calls" })
    expect(await screen.findByRole("option", { name: "Ada" })).toHaveValue("general-assistant")
    await router.navigate({ to: "/analytics/calls/$callId", params: { callId: CALL_ID } })
    expect(await screen.findByText("Ali izin sordu.")).toBeInTheDocument()
    expect(screen.getAllByText(/Ada/).length).toBeGreaterThan(0)
    expect(screen.queryByText(/Genel asistan/)).toBeNull()
  })
})
