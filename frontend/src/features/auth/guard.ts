import { redirect } from "@tanstack/react-router"
import type { QueryClient } from "@tanstack/react-query"

import { ApiError } from "@/lib/api-error"
import { loginUrl } from "@/lib/auth-urls"
import { meQueryOptions } from "./api"
import { resolveEntry, type Entry } from "./entry"

/** Rota beforeLoad'ı için: oturum yoksa Keycloak girişine tam sayfa yönlendirme. */
export async function requireSession(queryClient: QueryClient, next: string): Promise<Entry> {
  try {
    const me = await queryClient.ensureQueryData(meQueryOptions)
    return resolveEntry(me)
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      throw redirect({ href: loginUrl(next), reloadDocument: true })
    }
    throw error
  }
}
