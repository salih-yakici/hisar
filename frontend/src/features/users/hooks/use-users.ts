import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { inviteUser, removeUser, tenantRolesQueryOptions, updateUser, userAccessQueryOptions, userKeys } from "../api"
import { usersListQueryOptions } from "@/lib/users/api"

export function useUsers() {
  return useQuery(usersListQueryOptions)
}

export const useUserAccess = (id: string | null) => useQuery({ ...userAccessQueryOptions(id ?? ""), enabled: !!id })
export const useTenantRoles = (enabled: boolean) => useQuery({ ...tenantRolesQueryOptions, enabled })

function useUserMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: userKeys.all }),
  })
}

export const useInviteUser = () => useUserMutation(inviteUser)
export const useUpdateUser = () => useUserMutation(updateUser)
export const useRemoveUser = () => useUserMutation(removeUser)
