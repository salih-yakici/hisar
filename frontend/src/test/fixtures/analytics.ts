/** Analitik yanıtları için test yapıcıları: boş bir dönem; testler yalnızca ilgilendiği alanı yazar. */
import type { AssistantHealthReport } from "@/components/shared/assistant-health-panel"
import type { AssistantHealth, Usage, UsagePatterns, VoiceCallStats } from "@/features/analytics/types"

const METRICS = { completion_tokens: 0, failed: 0, prompt_tokens: 0, requests: 0, spend: 0, tokens: 0 }

export const usage = (p: Partial<Usage> = {}): Usage => ({
  by_assistant: [],
  by_key: [],
  by_model: [],
  daily: [],
  start: "2026-10-25",
  end: "2026-11-23",
  month_spend: 0,
  monthly_budget: null,
  previous: METRICS,
  totals: METRICS,
  ...p,
})

export const healthRow = (p: Partial<AssistantHealth> & Pick<AssistantHealth, "slug" | "name">): AssistantHealth => ({
  answered: 0,
  avg_context_tokens: 0,
  avg_ms: 0,
  disliked: 0,
  errors: 0,
  errors_by_category: {},
  liked: 0,
  not_found: 0,
  p95_ms: 0,
  runs: 0,
  windowed: 0,
  ...p,
})

export const health = (p: Partial<AssistantHealthReport> = {}): AssistantHealthReport => ({
  assistants: [],
  connections: [],
  daily: [],
  start: "2026-10-25",
  end: "2026-11-23",
  guard_blocks: [],
  pending_candidates: 0,
  recent_errors: [],
  reliability: [],
  retention_days: 30,
  ...p,
})

export const patterns = (p: Partial<UsagePatterns> = {}): UsagePatterns => ({
  activity: [],
  channels: [],
  events: [],
  start: "2026-10-25",
  end: "2026-11-23",
  topics: [],
  topics_enabled: true,
  ...p,
})

export const callStats = (p: Partial<VoiceCallStats> = {}): VoiceCallStats => ({
  analyzed: 0,
  avg_duration_s: null,
  avg_interruptions: null,
  avg_latency_ms: null,
  avg_llm_ms: null,
  avg_quality: null,
  avg_stt_ms: null,
  avg_totals: {},
  avg_tts_ms: null,
  avg_turns: null,
  calls: 0,
  checks: [],
  daily: [],
  start: "2026-10-25",
  end: "2026-11-23",
  end_reasons: {},
  error_rate: null,
  errors_by_stage: {},
  funnel: { answered: 0, clean: 0, positive: 0, started: 0, user_spoke: 0 },
  latency_pct: {},
  retention_days: 30,
  sentiments: {},
  silence_pct: null,
  talk_bot_pct: null,
  talk_user_pct: null,
  topics: [],
  weekly: [],
  ...p,
})
