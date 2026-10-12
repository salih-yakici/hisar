import type { components } from "@/lib/api-types.gen"

export type Usage = components["schemas"]["UsageOut"]
export type UsageDay = components["schemas"]["UsageDayOut"]
export type MetricsOut = components["schemas"]["MetricsOut"]
export type NamedUsage = components["schemas"]["NamedUsageOut"]
export type AssistantHealthReport = components["schemas"]["AssistantHealthReportOut"]
export type AssistantHealth = components["schemas"]["AssistantHealthOut"]
export type RecentError = components["schemas"]["RecentErrorOut"]
export type RunSummary = components["schemas"]["RunSummaryOut"]
export type RunDetail = components["schemas"]["RunDetailOut"]
export type RunEvent = components["schemas"]["RunEventOut"]
