import type { components } from "@/lib/api-types.gen"

export type Usage = components["schemas"]["UsageOut"]
export type UsageDay = components["schemas"]["UsageDayOut"]
export type MetricsOut = components["schemas"]["MetricsOut"]
export type NamedUsage = components["schemas"]["NamedUsageOut"]
export type { AssistantHealthReport } from "@/components/shared/assistant-health-panel"
export type AssistantHealth = components["schemas"]["AssistantHealthOut"]
export type RecentError = components["schemas"]["RecentErrorOut"]
export type RunSummary = components["schemas"]["RunSummaryOut"]
export type RunDetail = components["schemas"]["RunDetailOut"]
/** Koşunun maskeli içeriği (KAY Aşama 2): çizelgeyle adım kimliğinden eşleşir */
export type RunContent = components["schemas"]["RunDetailContentOut"]
export type RunEvent = components["schemas"]["RunEventOut"]
export type UsersUsage = components["schemas"]["UsersUsageOut"]
export type UserUsage = components["schemas"]["UserUsageOut"]
export type EndUserUsage = components["schemas"]["EndUserUsageOut"]
export type UsageLimit = components["schemas"]["UsageLimitOut"]
export type ValueReport = components["schemas"]["ValueOut"]
export type AssistantValue = components["schemas"]["AssistantValueOut"]
// Sesli görüşmeler (SES S6b)
export type VoiceCall = components["schemas"]["CallOut"]
export type VoiceCallPage = components["schemas"]["CallPageOut"]
export type VoiceCallDetail = components["schemas"]["CallDetailOut"]
export type VoiceCallStats = components["schemas"]["CallStatsOut"]
// Genel bakış desenleri (yeniden tasarım)
export type UsagePatterns = components["schemas"]["UsagePatternsOut"]
export type PatternTopic = components["schemas"]["PatternTopicOut"]
