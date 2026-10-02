import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { User, UserInviteIn, UserUpdateIn } from "./types"

export const userKeys = {
  all: ["users"] as const,
}

export const usersQueryOptions = queryOptions({
  queryKey: userKeys.all,
  queryFn: ({ signal }) => api.get<User[]>("/users", { signal }),
})

export const inviteUser = (body: UserInviteIn) => api.post<User>("/users", body)

export const updateUser = ({ id, body }: { id: string; body: UserUpdateIn }) =>
  api.patch<User>(`/users/${encodeURIComponent(id)}`, body)

export const removeUser = (id: string) => api.delete<void>(`/users/${encodeURIComponent(id)}`)
