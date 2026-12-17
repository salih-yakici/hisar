/** Kurumun web araması ayarı (WA, ADR-107): Koruma › İnternette arama paneli ve sihirbazın "İnternette ara" kartı aynı
 * uç ve aynı önbellek anahtarı (özellikler birbirini import etmez). Okuma asistanı görenin, değiştirme
 * `harness.tasks.limits` izninin; yetki backend'de. */
import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"

export type WebSearchSettings = components["schemas"]["WebSearchSettingsOut"]

/** Yerleşik aracın adı (backend `BUILTIN_TOOLS`, asistan tanımının `tools` listesi). */
export const WEB_SEARCH_TOOL = "web_search"

const PATH = "/tenants/me/web-search"

export const webSearchKeys = {
  settings: ["tenant", "web-search"] as const,
}

export const webSearchSettingsQueryOptions = queryOptions({
  queryKey: webSearchKeys.settings,
  queryFn: ({ signal }) => api.get<WebSearchSettings>(PATH, { signal }),
})

export const setWebSearchAllowed = (allowed: boolean) => api.put<WebSearchSettings>(PATH, { allowed })
