import { redirect } from "@tanstack/react-router"
import type { QueryClient } from "@tanstack/react-query"

import { ApiError } from "@/lib/api-error"
import { meQueryOptions } from "./api"
import { resolveEntry, type Entry } from "./entry"

/** Rota beforeLoad'ı için: oturum yoksa karşılama sayfası (oradan kayıt / giriş; docs/10). */
export async function requireSession(queryClient: QueryClient, next: string): Promise<Entry> {
  try {
    const me = await queryClient.ensureQueryData(meQueryOptions)
    return resolveEntry(me)
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      throw redirect({ to: "/hos-geldin", search: next === "/" ? {} : { next } })
    }
    throw error
  }
}
