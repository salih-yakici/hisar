import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { TenantRole, User, UserAccess, UserInviteIn, UserUpdateIn } from "./types"
import { usersKeys } from "@/lib/users/api"

export const userKeys = {
  all: usersKeys.all,
  access: (id: string) => ["users", id, "access"] as const,
  roles: ["settings", "roles"] as const,
}

/** "Neden yetkili" (YT2): Keycloak'tan, önbelleksiz; ekran açıkken tazelenmez. */
export const userAccessQueryOptions = (id: string) =>
  queryOptions({
    queryKey: userKeys.access(id),
    queryFn: ({ signal }) => api.get<UserAccess>(`/users/${encodeURIComponent(id)}/access`, { signal }),
  })

/** Kurum rollerinin görünen adları için; anahtar Ayarlar › Roller ile ortak. */
export const tenantRolesQueryOptions = queryOptions({
  queryKey: userKeys.roles,
  queryFn: ({ signal }) => api.get<TenantRole[]>("/settings/roles", { signal }),
})

export const inviteUser = (body: UserInviteIn) => api.post<User>("/users", body)

export const updateUser = ({ id, body }: { id: string; body: UserUpdateIn }) =>
  api.patch<User>(`/users/${encodeURIComponent(id)}`, body)

export const removeUser = (id: string) => api.delete<void>(`/users/${encodeURIComponent(id)}`)
