/** Kullanıcının kendi hesabını bağlı sisteme bağlaması (ADR-072): portal yetki adresini kurar, tarayıcı sağlayıcıya
 * gider; dönüşte portal sonucu sorguya yazar (`account=connected` | `account=error&code=…`). */
import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"

export const RESULT_KEYS = ["account", "code"] as const

/** Dönülecek yol: bulunulan sayfa, önceki sonucun sorgusu olmadan. */
export function currentPath(): string {
  const url = new URL(window.location.href)
  for (const k of RESULT_KEYS) url.searchParams.delete(k)
  return url.pathname + (url.search || "")
}

/** Bağlantı ekranı ve sohbetteki "hesabını bağla" kartı aynı yolu kullanır. */
export async function startAccountLink(target: { connection_id: string } | { connection_slug: string }) {
  const { authorize_url } = await api.post<components["schemas"]["McpOAuthStartOut"]>("/mcp/oauth/start", {
    ...target,
    return_to: currentPath(),
  })
  window.location.assign(authorize_url)
}
