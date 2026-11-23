import type { components } from "@/lib/api-types.gen"

export type PermissionInfo = components["schemas"]["PermissionOut"]
export type TenantRole = components["schemas"]["RoleOut"]
export type RoleCreateIn = components["schemas"]["RoleCreateIn"]
export type RoleUpdateIn = components["schemas"]["RoleUpdateIn"]
export type RoleAssignments = components["schemas"]["RoleAssignmentsOut"]
export type { Group } from "@/lib/group-choices/api"
export type { User } from "@/lib/users/api"
export type GroupSso = components["schemas"]["GroupSsoOut"]
export type SsoRule = components["schemas"]["SsoRuleIO"]
export type SsoCondition = components["schemas"]["SsoConditionIO"]
