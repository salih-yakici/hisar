import type { components } from "@/lib/api-types.gen"

export type Template = components["schemas"]["TemplateOut"]
export type Assistant = components["schemas"]["AssistantOut"]
/** YT3 K7: yalnızca kullanana vitrin (tanım yok); liste ve tekil okuma `access`'e göre ikisinden biri döner */
export type AssistantShowcase = components["schemas"]["AssistantShowcaseOut"]
export type AssistantCard = Assistant | AssistantShowcase
/** Tanım görünür mü (`görür` ve üstü): Studio ekranları yalnızca bunları açar; vitrin sohbet ekranında */
export const hasDefinition = (a: AssistantCard): a is Assistant => a.access !== "use"
export type Definition = components["schemas"]["DefinitionIO"]
export type RetrievalMode = components["schemas"]["RetrievalMode"]
export type PlanMode = components["schemas"]["PlanMode"]
export type AssistantCreateIn = components["schemas"]["AssistantCreateIn"]
export type AssistantUpdateIn = components["schemas"]["AssistantUpdateIn"]
export type AssistantDraft = components["schemas"]["AssistantDraftIn"]
export type Skill = components["schemas"]["SkillOut"]
