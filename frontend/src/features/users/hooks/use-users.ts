import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { inviteUser, removeUser, updateUser, userKeys, usersQueryOptions } from "../api"

export function useUsers() {
  return useQuery(usersQueryOptions)
}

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
