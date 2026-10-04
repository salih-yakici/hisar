import type { components } from "@/lib/api-types.gen"

export type Guardrails = components["schemas"]["GuardrailsOut"]
export type GuardrailsInput = components["schemas"]["GuardrailsIn"]
export type GuardrailEntity = components["schemas"]["GuardrailEntityOut"]
export type CustomRule = components["schemas"]["GuardrailCustomRuleIO"]
export type GuardrailPreview = components["schemas"]["GuardrailPreviewOut"]
export type GuardrailAction = CustomRule["action"]
