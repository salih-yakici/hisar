import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type {
  GroupSso,
  PermissionInfo,
  RoleAssignments,
  RoleCreateIn,
  RoleUpdateIn,
  SsoRule,
  TenantGroup,
  TenantRole,
  User,
} from "./types"
import { STALE } from "@/lib/query-timing"

const enc = encodeURIComponent
/** Grup adı ağaçtaki yolu (YT3): segmentler ayrı kodlanır, `/` kalır (uç yolu `{name:path}`). */
const groupPath = (name: string) => name.split("/").map(enc).join("/")

/** `users` anahtarı Kullanıcılar ekranıyla ortak: rol / grup değişikliği kişinin izin izdüşümünü değiştirir. */
export const accessKeys = {
  permissions: ["settings", "permissions"] as const,
  roles: ["settings", "roles"] as const,
  assignments: (key: string) => ["settings", "roles", key, "assignments"] as const,
  groups: ["settings", "groups"] as const,
  members: (name: string) => ["settings", "groups", name, "members"] as const,
  sso: (name: string) => ["settings", "groups", name, "sso"] as const,
  users: ["users"] as const,
}

export const permissionsQueryOptions = queryOptions({
  queryKey: accessKeys.permissions,
  queryFn: ({ signal }) => api.get<PermissionInfo[]>("/settings/permissions", { signal }),
  staleTime: STALE.catalog, // katalog sürümle değişir
})

export const rolesQueryOptions = queryOptions({
  queryKey: accessKeys.roles,
  queryFn: ({ signal }) => api.get<TenantRole[]>("/settings/roles", { signal }),
})

export const assignmentsQueryOptions = (key: string) =>
  queryOptions({
    queryKey: accessKeys.assignments(key),
    queryFn: ({ signal }) => api.get<RoleAssignments>(`/settings/roles/${enc(key)}/assignments`, { signal }),
  })

export const groupsQueryOptions = queryOptions({
  queryKey: accessKeys.groups,
  queryFn: ({ signal }) => api.get<TenantGroup[]>("/settings/groups", { signal }),
})

export const membersQueryOptions = (name: string) =>
  queryOptions({
    queryKey: accessKeys.members(name),
    queryFn: ({ signal }) => api.get<User[]>(`/settings/groups/${groupPath(name)}/members`, { signal }),
  })

export const groupSsoQueryOptions = (name: string) =>
  queryOptions({
    queryKey: accessKeys.sso(name),
    queryFn: ({ signal }) => api.get<GroupSso>(`/settings/groups/${groupPath(name)}/sso`, { signal }),
  })

export const usersQueryOptions = queryOptions({
  queryKey: accessKeys.users,
  queryFn: ({ signal }) => api.get<User[]>("/users", { signal }),
})

export const createRole = (body: RoleCreateIn) => api.post<TenantRole>("/settings/roles", body)
export const updateRole = ({ key, body }: { key: string; body: RoleUpdateIn }) =>
  api.put<TenantRole>(`/settings/roles/${enc(key)}`, body)
export const deleteRole = ({ key, force }: { key: string; force: boolean }) =>
  api.delete<void>(`/settings/roles/${enc(key)}${force ? "?force=true" : ""}`)
export const grantRole = ({ key, userId }: { key: string; userId: string }) =>
  api.put<User>(`/settings/roles/${enc(key)}/users/${enc(userId)}`)
export const revokeRole = ({ key, userId }: { key: string; userId: string }) =>
  api.delete<User>(`/settings/roles/${enc(key)}/users/${enc(userId)}`)

/** Kök grup ya da `parent`'ın alt grubu (YT3 K4). */
export const createGroup = ({ name, parent }: { name: string; parent: string | null }) =>
  api.post<TenantGroup>("/settings/groups", parent ? { name, parent } : { name })
export const deleteGroup = ({ name, force }: { name: string; force: boolean }) =>
  api.delete<void>(`/settings/groups/${groupPath(name)}${force ? "?force=true" : ""}`)
export const addMember = ({ name, userId }: { name: string; userId: string }) =>
  api.put<User>(`/settings/groups/${groupPath(name)}/members/${enc(userId)}`)
export const removeMember = ({ name, userId }: { name: string; userId: string }) =>
  api.delete<User>(`/settings/groups/${groupPath(name)}/members/${enc(userId)}`)
export const setGroupRoles = ({ name, roles }: { name: string; roles: string[] }) =>
  api.put<TenantGroup>(`/settings/groups/${groupPath(name)}/roles`, { roles })
/** SSO kuralları (YT3 K5): kurallar VEYA, kural içindeki koşullar VE; eşlemenin tamamı. */
export const setGroupSso = ({ name, rules }: { name: string; rules: SsoRule[] }) =>
  api.put<GroupSso>(`/settings/groups/${groupPath(name)}/sso`, { rules })
