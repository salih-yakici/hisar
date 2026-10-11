import type { components } from "@/lib/api-types.gen"

export type EvalCase = components["schemas"]["EvalCaseIO"]
/** Kullanıcının paylaştığı geri bildirim (ADR-036): maskeli soru + asistanın cevabı */
export type EvalCandidate = components["schemas"]["EvalCandidateOut"]
export type EvalRun = components["schemas"]["EvalRunOut"]
export type EvalRunDetail = components["schemas"]["EvalRunDetailOut"]
export type EvalResult = components["schemas"]["EvalResultOut"]
/** Kaydedilmemiş form ayarları (asistan formu verir; tip API şemasından, özellikler birbirini import etmez) */
export type EvalDraft = components["schemas"]["AssistantDraftIn"]
/** Ajan senaryosu (ADR-047): beklenen araç ve kayıtlı bağlı sistem yanıtı */
export type EvalTool = components["schemas"]["EvalToolIO"]
export type EvalMock = components["schemas"]["EvalMockIO"]
export type EvalRecord = components["schemas"]["EvalRecordOut"]
export type EvalTarget = "draft" | "test" | "production"
