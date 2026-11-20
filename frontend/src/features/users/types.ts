import type { components } from "@/lib/api-types.gen"

export type User = components["schemas"]["UserOut"]
export type Role = components["schemas"]["Role"]
export type UserInviteIn = components["schemas"]["UserInviteIn"]
export type UserUpdateIn = components["schemas"]["UserUpdateIn"]
export type UserAccess = components["schemas"]["UserAccessOut"]
export type PermissionSource = components["schemas"]["PermissionSourceOut"]
export type TenantRole = components["schemas"]["RoleOut"]
export type ResourceAccess = components["schemas"]["ResourceAccessOut"]
