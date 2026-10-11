import type { components } from "@/lib/api-types.gen"

export type McpCard = components["schemas"]["McpCatalogOut"]
export type McpConnection = components["schemas"]["McpConnectionOut"]
export type McpConnectInput = components["schemas"]["McpConnectIn"]
export type McpTools = components["schemas"]["McpToolsOut"]
export type ToolRule = components["schemas"]["ToolRuleOut"]
export type ToolRuleInput = components["schemas"]["ToolRuleIn"]
export type ToolRuleCondition = components["schemas"]["ToolRuleConditionIO"]
export type ToolRuleTestInput = components["schemas"]["ToolRuleTestIn"]
export type ToolRuleTestResult = components["schemas"]["ToolRuleTestOut"]
export type RuleChannel = NonNullable<ToolRuleInput["channels"]>[number]
export type AffectedAssistant = components["schemas"]["AffectedAssistantOut"]
export type AssistantSummary = Pick<components["schemas"]["AssistantOut"], "id" | "slug" | "name">
