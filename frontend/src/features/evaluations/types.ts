import type { ReactNode } from "react"

import type { components } from "@/lib/api-types.gen"

export type EvalCase = components["schemas"]["EvalCaseIO"]
/** Kullanıcının paylaştığı geri bildirim (ADR-036): maskeli soru + asistanın cevabı */
export type EvalCandidate = components["schemas"]["EvalCandidateOut"]
export type EvalRun = components["schemas"]["EvalRunOut"]
export type EvalRunDetail = components["schemas"]["EvalRunDetailOut"]
export type EvalResult = components["schemas"]["EvalResultOut"]
/** İki koşunun karşılaştırması (IAK): base eski, other yeni */
export type EvalComparison = components["schemas"]["EvalComparisonOut"]
export type EvalCriterion = components["schemas"]["EvalCriterionOut"]
export type EvalEstimate = components["schemas"]["EvalEstimateOut"]
/** Formdaki ayarın tabandan farkı (rota verir): çevrilmiş ad ve gösterilebiliyorsa "önce → sonra" */
export type EvalChange = { name: string; value?: string }
/** Kaydedilmemiş form ayarları (asistan formu verir; tip API şemasından, özellikler birbirini import etmez) */
export type EvalDraft = components["schemas"]["AssistantDraftIn"]
/** Ajan senaryosu (ADR-047): beklenen araç ve kayıtlı bağlı sistem yanıtı */
export type EvalTool = components["schemas"]["EvalToolIO"]
export type EvalMock = components["schemas"]["EvalMockIO"]
export type EvalRecord = components["schemas"]["EvalRecordOut"]
/** Panelin URL durumu (rota verir): sekme ve karşılaştırılan koşular */
export const EVAL_TABS = ["results", "compare", "set", "history", "candidates"] as const
export type EvalSearch = { tab?: (typeof EVAL_TABS)[number]; base?: string; other?: string }
export type EvalTarget = components["schemas"]["EvalTarget"]
/** Seçilen tabana göre fark; null: bilinmiyor (yükleniyor ya da taban okunamadı) */
export type EvalChanges = (base: EvalTarget, children: (changes: EvalChange[] | null) => ReactNode) => ReactNode
/** Ortamdaki sürümler (ADR-047); null: ortam boş */
export type EvalEnvironments = { test: number | null; production: number | null }
