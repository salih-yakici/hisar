import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  accessKeys,
  addMember,
  assignmentsQueryOptions,
  createGroup,
  createRole,
  deleteGroup,
  deleteRole,
  grantRole,
  groupSsoQueryOptions,
  groupsQueryOptions,
  membersQueryOptions,
  permissionsQueryOptions,
  removeMember,
  revokeRole,
  rolesQueryOptions,
  setGroupRoles,
  setGroupSso,
  updateRole,
} from "../api"
import { usersListQueryOptions } from "@/lib/users/api"

export const usePermissionCatalog = () => useQuery(permissionsQueryOptions)
export const useRoles = (enabled = true) => useQuery({ ...rolesQueryOptions, enabled })
export const useGroups = () => useQuery(groupsQueryOptions)
export const useAccessUsers = (enabled = true) => useQuery({ ...usersListQueryOptions, enabled })
export const useRoleAssignments = (key: string | null) =>
  useQuery({ ...assignmentsQueryOptions(key ?? ""), enabled: !!key })
export const useGroupMembers = (name: string | null) =>
  useQuery({ ...membersQueryOptions(name ?? ""), enabled: !!name })
export const useGroupSso = (name: string, enabled: boolean) => useQuery({ ...groupSsoQueryOptions(name), enabled })

/** Listede rol başına atama sayısı (kurum rolleri; en çok `tenant_roles_max` istek, önbellekli). */
export function useAssignmentCounts(keys: string[]) {
  return useQueries({
    queries: keys.map((key) => assignmentsQueryOptions(key)),
    combine: (results) =>
      Object.fromEntries(
        keys.map((key, i) => {
          const data = results[i]?.data
          return [key, data ? { users: data.users.length, groups: data.groups.length } : undefined]
        })
      ) as Record<string, { users: number; groups: number } | undefined>,
  })
}

/** Rol / grup değişikliği atamaları, grupları ve kişilerin izin izdüşümünü birlikte etkiler: hepsi tazelenir. */
function useAccessMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: accessKeys.roles }),
        queryClient.invalidateQueries({ queryKey: accessKeys.groups }),
        queryClient.invalidateQueries({ queryKey: accessKeys.users }),
      ]),
  })
}

export const useCreateRole = () => useAccessMutation(createRole)
export const useUpdateRole = () => useAccessMutation(updateRole)
export const useDeleteRole = () => useAccessMutation(deleteRole)
export const useGrantRole = () => useAccessMutation(grantRole)
export const useRevokeRole = () => useAccessMutation(revokeRole)
export const useCreateGroup = () => useAccessMutation(createGroup)
export const useDeleteGroup = () => useAccessMutation(deleteGroup)
export const useAddMember = () => useAccessMutation(addMember)
export const useRemoveMember = () => useAccessMutation(removeMember)
export const useUpdateGroupRoles = () => useAccessMutation(setGroupRoles)

/** SSO eşlemesi yalnızca o grubun eşlemesini değiştirir (üyelik bir sonraki SSO girişinde, Keycloak'ta). */
export function useUpdateGroupSso() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: setGroupSso,
    onSuccess: (data, { name }) => queryClient.setQueryData(accessKeys.sso(name), data),
  })
}
