import type { components } from "@/lib/api-types.gen"

export type { TenantMe } from "@/lib/tenant-limits/api"
export type QuestionInsights = components["schemas"]["QuestionInsightsOut"]
export type GeneralAssistant = components["schemas"]["GeneralAssistantOut"]
export type GeneralAssistantInput = components["schemas"]["GeneralAssistantIn"]
export type GeneralAssistantCollections = components["schemas"]["GeneralAssistantCollectionsOut"]
export type AgentSettings = components["schemas"]["AgentSettingsOut"]
export type Sso = components["schemas"]["SsoOut"]
export type SsoInput = components["schemas"]["SsoIn"]
export type PublishRules = components["schemas"]["PublishRulesOut"]
export type RunDetailSettings = components["schemas"]["RunDetailSettingsOut"]
export type RunDetailSettingsInput = components["schemas"]["RunDetailSettingsIn"]
export type ToolLimit = components["schemas"]["ToolLimitOut"]
export type TenantWaitPhrase = components["schemas"]["WaitPhraseOut"]
export type TenantTimezone = components["schemas"]["TimezoneOut"]
export type TenantLogo = components["schemas"]["TenantLogoOut"]
export type ImageInputSetting = components["schemas"]["ImageInputSettingOut"]
export type ImageInputSettingInput = components["schemas"]["ImageInputSettingIn"]
