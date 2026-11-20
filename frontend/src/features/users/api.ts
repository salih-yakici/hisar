import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { TenantRole, User, UserAccess, UserInviteIn, UserUpdateIn } from "./types"

export const userKeys = {
  all: ["users"] as const,
}

export const usersQueryOptions = queryOptions({
  queryKey: userKeys.all,
  queryFn: ({ signal }) => api.get<User[]>("/users", { signal }),
})

/** "Neden yetkili" (YT2): Keycloak'tan, önbelleksiz; ekran açıkken tazelenmez. */
export const userAccessQueryOptions = (id: string) =>
  queryOptions({
    queryKey: [...userKeys.all, id, "access"] as const,
    queryFn: ({ signal }) => api.get<UserAccess>(`/users/${encodeURIComponent(id)}/access`, { signal }),
  })

/** Kurum rollerinin görünen adları için; anahtar Ayarlar › Roller ile ortak. */
export const tenantRolesQueryOptions = queryOptions({
  queryKey: ["settings", "roles"] as const,
  queryFn: ({ signal }) => api.get<TenantRole[]>("/settings/roles", { signal }),
})

export const inviteUser = (body: UserInviteIn) => api.post<User>("/users", body)

export const updateUser = ({ id, body }: { id: string; body: UserUpdateIn }) =>
  api.patch<User>(`/users/${encodeURIComponent(id)}`, body)

export const removeUser = (id: string) => api.delete<void>(`/users/${encodeURIComponent(id)}`)
