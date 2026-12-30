import { queryOptions } from "@tanstack/react-query"
import type { components } from "@/lib/api-types.gen"

import { api } from "@/lib/api-client"
import { API_BASE } from "@/lib/auth-urls"
import type {
  AssistantHealthReport,
  EndUserUsage,
  RunContent,
  RunDetail,
  RunSummary,
  Usage,
  UsageLimit,
  UsersUsage,
  ValueReport,
  UsagePatterns,
  VoiceCallDetail,
  VoiceCallPage,
  VoiceCallStats,
} from "./types"
import { POLL, STALE } from "@/lib/query-timing"

export const usageKeys = {
  range: (start: string, end: string) => ["usage", start, end] as const,
  health: (start: string, end: string) => ["usage", "assistant-health", start, end] as const,
  runs: (filters: RunFilters) => ["usage", "runs", filters] as const,
  runContent: (id: string) => ["run-content", id] as const,
  run: (id: string) => ["usage", "runs", "one", id] as const,
  users: (start: string, end: string) => ["usage", "users", start, end] as const,
  endUsers: (start: string, end: string) => ["usage", "end-users", start, end] as const,
  limits: ["usage", "limits"] as const,
  value: (start: string, end: string) => ["usage", "value", start, end] as const,
  patterns: (start: string, end: string, assistant?: string) => ["usage", "patterns", start, end, assistant] as const,
  all: ["usage"] as const,
  valueAll: ["usage", "value"] as const,
}

/** Genel bakış desenleri: gün × saat, günlük kanal, kurum konuları, yayın işaretleri. */
export const patternsQueryOptions = (start: string, end: string, assistant?: string) =>
  queryOptions({
    queryKey: usageKeys.patterns(start, end, assistant),
    queryFn: ({ signal }) => api.get<UsagePatterns>(`/usage/patterns?${query({ start, end, assistant })}`, { signal }),
    staleTime: STALE.short,
  })

/** Koşu izi süzgeçleri (ADR-050); boş alan süzmez. */
export type RunFilters = { start: string; end: string; assistant?: string; channel?: string; finish?: string }

const query = (params: Record<string, string | undefined>) =>
  new URLSearchParams(Object.entries(params).filter((e): e is [string, string] => !!e[1])).toString()

/** Görüşme sonucu CSV adresi (GS, K12; oturum çereziyle indirilir): asistan zorunlu, dönem listeyle aynı. */
export const outcomesCsvUrl = (f: Pick<CallFilters, "start" | "end"> & { assistant: string }) =>
  `${API_BASE}/voice/calls/outcomes.csv?${query({ assistant: f.assistant, start: f.start, end: f.end })}`

/** Koşu listesi: en yeni önce, sayfa başına 50; `before` ile daha eskiler. İçerik yok. */
export const runsPage = (filters: RunFilters, before: string | undefined, signal?: AbortSignal) =>
  api.get<RunSummary[]>(`/usage/runs?${query({ ...filters, before })}`, { signal })

export const runQueryOptions = (id: string) =>
  queryOptions({
    queryKey: usageKeys.run(id),
    queryFn: ({ signal }) => api.get<RunDetail>(`/usage/runs/${encodeURIComponent(id)}`, { signal }),
    staleTime: STALE.catalog, // koşu satırı değişmez
  })

/** Koşunun maskeli içeriği (KAY, `analytics.run_detail.view`). Sunucu her isteği denetim kaydına yazar: bir açılış bir
 * istek. Kendiliğinden yenilenmez ve yeniden denenmez; ekran kapanınca unutulur, yeniden açılınca yeniden istenir.
 * Anahtar `usage` dışında (onu geçersizleyen işlem tazelemesin); `signal` yok (yarıda kesilip ikinci kez istenmesin). */
export const runContentQueryOptions = (id: string) =>
  queryOptions({
    queryKey: usageKeys.runContent(id),
    queryFn: () => api.get<RunContent>(`/usage/runs/${encodeURIComponent(id)}/detail`),
    staleTime: STALE.immutable,
    gcTime: 0,
    retry: false,
    refetchOnMount: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  })

/** LiteLLM verisi dakikalar içinde güncellenir; panelde sık yenilemeye gerek yok. */
export const usageQueryOptions = (start: string, end: string) =>
  queryOptions({
    queryKey: usageKeys.range(start, end),
    queryFn: ({ signal }) =>
      api.get<Usage>(`/usage?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`, { signal }),
    staleTime: STALE.short,
  })

/** Asistan sağlığı (ADR-031): içeriksiz koşu özetleri; saklama süresinden eskisi yok. */
export const assistantHealthQueryOptions = (start: string, end: string) =>
  queryOptions({
    queryKey: usageKeys.health(start, end),
    queryFn: ({ signal }) =>
      api.get<AssistantHealthReport>(
        `/usage/assistant-health?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`,
        { signal }
      ),
    staleTime: STALE.short,
  })

/** Asistan ayrıntısı (kalite, memnuniyet, soru konuları): analitik bileşenleri okur. */
export type AssistantInsights = components["schemas"]["AssistantInsightsOut"]

/** Kişi başına kullanım (KK): portal sohbeti, önizleme, görev; bu ayki token bütçe çubuğu için. */
export const usersUsageQueryOptions = (start: string, end: string) =>
  queryOptions({
    queryKey: usageKeys.users(start, end),
    queryFn: ({ signal }) => api.get<UsersUsage>(`/usage/users?${query({ start, end })}`, { signal }),
    staleTime: STALE.short,
  })

/** API son kullanıcıları (`metadata.user_id`): müşterinin kendi uygulamasındaki kişiler. */
export const endUsersQueryOptions = (start: string, end: string) =>
  queryOptions({
    queryKey: usageKeys.endUsers(start, end),
    queryFn: ({ signal }) => api.get<EndUserUsage[]>(`/usage/end-users?${query({ start, end })}`, { signal }),
    staleTime: STALE.short,
  })

export const usageLimitsQueryOptions = queryOptions({
  queryKey: usageKeys.limits,
  queryFn: ({ signal }) => api.get<UsageLimit[]>("/usage/limits", { signal }),
})

const usageLimit = (key: string) => `/usage/limits/${encodeURIComponent(key)}`
export const saveUsageLimit = ({ key, value }: { key: string; value: number }) =>
  api.put<void>(usageLimit(key), { value })
export const resetUsageLimit = (key: string) => api.post<void>(`${usageLimit(key)}/reset`, {})

/** Değer raporu (KK-C): iş, yazma, görev, beğeni ve tahmini kazanılan süre. */
export const valueQueryOptions = (start: string, end: string) =>
  queryOptions({
    queryKey: usageKeys.value(start, end),
    queryFn: ({ signal }) => api.get<ValueReport>(`/usage/value?${query({ start, end })}`, { signal }),
    staleTime: STALE.short,
  })
export const saveValueMinutes = ({ assistantId, minutes }: { assistantId: string; minutes: number | null }) =>
  api.put<void>(`/usage/value/${encodeURIComponent(assistantId)}`, { minutes })

// --- Sesli görüşmeler (SES S6b, ADR-089 ek 3) ------------------------------------------------------------------
export const callKeys = {
  list: (f: CallFilters) => ["voice-calls", "list", f] as const,
  stats: (start: string, end: string, assistant?: string, check?: string, result?: string) =>
    ["voice-calls", "stats", start, end, assistant, check, result] as const,
  one: (id: string) => ["voice-calls", "one", id] as const,
}

/** Görüşme listesi süzgeçleri; boş alan süzmez. `page` 0'dan, sayfa başına 25. */
export type CallFilters = {
  start: string
  end: string
  assistant?: string
  end_reason?: string
  sentiment?: string
  errors?: boolean
  check?: string
  check_result?: string
  page?: number
}
export const CALL_PAGE = 25

export const callsQueryOptions = (f: CallFilters) =>
  queryOptions({
    queryKey: callKeys.list(f),
    queryFn: ({ signal }) =>
      api.get<VoiceCallPage>(
        `/voice/calls?${query({
          start: f.start,
          end: f.end,
          assistant: f.assistant,
          end_reason: f.end_reason,
          sentiment: f.sentiment,
          errors: f.errors ? "true" : undefined,
          check: f.check,
          check_result: f.check_result,
          limit: String(CALL_PAGE),
          offset: String((f.page ?? 0) * CALL_PAGE),
        })}`,
        { signal }
      ),
  })

export const callStatsQueryOptions = (
  start: string,
  end: string,
  assistant?: string,
  check?: string,
  check_result?: string
) =>
  queryOptions({
    queryKey: callKeys.stats(start, end, assistant, check, check_result),
    queryFn: ({ signal }) =>
      api.get<VoiceCallStats>(`/voice/calls/summary?${query({ start, end, assistant, check, check_result })}`, {
        signal,
      }),
  })

/** Ayrıntı: açmak denetim kaydı yazar (sunucu); analiz sürüyorsa kısa aralıkla yenilenir. */
export const callQueryOptions = (id: string) =>
  queryOptions({
    queryKey: callKeys.one(id),
    queryFn: ({ signal }) => api.get<VoiceCallDetail>(`/voice/calls/${encodeURIComponent(id)}`, { signal }),
    staleTime: STALE.short,
    refetchInterval: (q) => (q.state.data?.analysis_status === "pending" ? POLL.running : false),
  })
