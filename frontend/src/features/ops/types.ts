import type { components } from "@/lib/ops-api-types.gen"

export type OpsTenant = components["schemas"]["OpsTenantOut"]
export type OpsTenantDetail = components["schemas"]["OpsTenantDetailOut"]
export type OpsMcp = components["schemas"]["OpsMcpOut"]
export type OpsMe = components["schemas"]["OpsMeOut"]
export type TenantStatus = "pending_approval" | "provisioning" | "active" | "suspended" | "rejected"
export type OpsTool = components["schemas"]["OpsToolOut"]
export type OpsPrices = components["schemas"]["OpsPricesOut"]
export type OpsModelPrice = components["schemas"]["OpsModelPriceOut"]
export type OpsPriceChange = components["schemas"]["OpsPriceChangeOut"]
export type OpsAssistantHealthList = components["schemas"]["OpsAssistantHealthListOut"]
export type OpsAssistantHealth = components["schemas"]["OpsAssistantHealthOut"]
export type OpsCapacity = components["schemas"]["OpsCapacityOut"]
export type OpsTenantAssistantHealth = components["schemas"]["AssistantHealthReportOut"]
export type OpsLimits = components["schemas"]["OpsLimitsOut"]
export type OpsLimit = components["schemas"]["OpsLimitOut"]
export type OpsSsoRow = components["schemas"]["OpsSsoRowOut"]
export type OpsSsoDetail = components["schemas"]["OpsSsoDetailOut"]
export type OpsTemplateRow = components["schemas"]["OpsTemplateRowOut"]
export type OpsTemplateDetail = components["schemas"]["OpsTemplateDetailOut"]
export type OpsTemplateCard = components["schemas"]["TemplateOut"]
export type TemplateAudience = "all" | "selected"
