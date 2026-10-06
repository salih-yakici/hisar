import type { components } from "@/lib/ops-api-types.gen"

export type OpsTenant = components["schemas"]["OpsTenantOut"]
export type OpsTenantDetail = components["schemas"]["OpsTenantDetailOut"]
export type OpsMcp = components["schemas"]["OpsMcpOut"]
export type OpsMe = components["schemas"]["OpsMeOut"]
export type TenantStatus = "pending_approval" | "provisioning" | "active" | "suspended" | "rejected"
export type OpsTool = components["schemas"]["OpsToolOut"]
