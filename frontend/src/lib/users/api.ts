/** Kurum kişileri: kullanıcılar, erişim ekranı ve araç kuralı onaylayıcıları aynı uç, aynı anahtar. */
import { queryOptions } from "@tanstack/react-query"

import type { components } from "@/lib/api-types.gen"
import { api } from "@/lib/api-client"

export type User = components["schemas"]["UserOut"]

export const usersKeys = {
  all: ["users"] as const,
  approvers: ["users", "approvers"] as const,
}

export const usersListQueryOptions = queryOptions({
  queryKey: usersKeys.all,
  queryFn: ({ signal }) => api.get<User[]>("/users", { signal }),
})
