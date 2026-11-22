import type { QueryClient } from "@tanstack/react-query"

import { meQueryOptions } from "./api"
import type { Me } from "./types"

/**
 * Oturum taslaklarının sahibi (lib/session-state, DZ3 B6): kurum + e-posta. `/auth/me` kullanıcı kimliği dönmüyor;
 * e-posta kurum içinde tekil. Etkin kurumu olmayan oturumda taslak tutulmaz.
 */
export function sessionOwnerOf(me: Me): string | undefined {
  return me.tenant ? `${me.tenant.id}/${me.email}` : undefined
}

/** Rota beforeLoad'ı için (üst rota oturumu önceden yükledi). */
export async function loadSessionOwner(queryClient: QueryClient): Promise<string | undefined> {
  return sessionOwnerOf(await queryClient.ensureQueryData(meQueryOptions))
}
