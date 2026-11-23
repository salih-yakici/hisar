import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { Me, SignupIn, SignupOut } from "./types"
import { STALE } from "@/lib/query-timing"

export const authKeys = {
  me: ["auth", "me"] as const,
}

export const meQueryOptions = queryOptions({
  queryKey: authKeys.me,
  queryFn: ({ signal }) => api.get<Me>("/auth/me", { signal }),
  staleTime: STALE.short,
  retry: false, // 401 yeniden denenmez: girişe gidilir
})

export const submitSignup = (body: SignupIn) => api.post<SignupOut>("/signup", body)

export const logout = () => api.post<{ logout_url: string }>("/auth/logout")
