import type { components } from "@/lib/api-types.gen"

export type EvalCase = components["schemas"]["EvalCaseIO"]
export type EvalRun = components["schemas"]["EvalRunOut"]
export type EvalRunDetail = components["schemas"]["EvalRunDetailOut"]
export type EvalResult = components["schemas"]["EvalResultOut"]
/** Kaydedilmemiş form ayarları (asistan formu verir; tip API şemasından, özellikler birbirini import etmez) */
export type EvalDraft = components["schemas"]["AssistantDraftIn"]
