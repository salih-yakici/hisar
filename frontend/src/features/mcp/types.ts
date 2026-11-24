import type { components } from "@/lib/api-types.gen"

export type { McpCard, McpConnection } from "@/lib/mcp-connections/types"
export type McpConnectInput = components["schemas"]["McpConnectIn"]
export type McpCredentialsInput = components["schemas"]["McpCredentialsIn"]
export type McpMyLink = components["schemas"]["McpMyLinkOut"] // Bağlı hesaplarım (ADR-072)
export type McpTools = components["schemas"]["McpToolsOut"]
export type ToolRule = components["schemas"]["ToolRuleOut"]
export type ToolRuleInput = components["schemas"]["ToolRuleIn"]
export type ToolRuleCondition = components["schemas"]["ToolRuleConditionIO"]
export type ToolRuleTestInput = components["schemas"]["ToolRuleTestIn"]
export type ToolRuleTestResult = components["schemas"]["ToolRuleTestOut"]
export type RuleChannel = NonNullable<ToolRuleInput["channels"]>[number]
export type ApiSourceInput = components["schemas"]["ApiSourceIn"]
export type ApiManualOperation = components["schemas"]["ApiManualOperationIn"]
export type ApiPreview = components["schemas"]["ApiPreviewOut"]
export type ApiOperation = components["schemas"]["ApiOperationOut"]
export type ApiConnectInput = components["schemas"]["ApiConnectIn"]
export type ApiDetail = components["schemas"]["ApiDetailOut"]
export type ApiAuth = ApiConnectInput["auth"]
export type ApiKind = ApiOperation["kind"]
export type ApiTryResult = components["schemas"]["ApiTryOut"]
export type AffectedAssistant = components["schemas"]["AffectedAssistantOut"]
export type AssistantSummary = Pick<components["schemas"]["AssistantOut"], "id" | "slug" | "name">
