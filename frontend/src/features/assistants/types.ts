import type { components } from "@/lib/api-types.gen"

export { hasDefinition, type Assistant, type AssistantCard, type AssistantShowcase } from "@/lib/assistants/types"
export type Template = components["schemas"]["TemplateOut"]
export type Definition = components["schemas"]["DefinitionIO"]
export type RetrievalMode = components["schemas"]["RetrievalMode"]
export type PlanMode = components["schemas"]["PlanMode"]
export type AssistantCreateIn = components["schemas"]["AssistantCreateIn"]
export type AssistantUpdateIn = components["schemas"]["AssistantUpdateIn"]
export type AssistantDraft = components["schemas"]["AssistantDraftIn"]
export type Skill = components["schemas"]["SkillOut"]
