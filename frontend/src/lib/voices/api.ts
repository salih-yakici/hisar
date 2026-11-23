/** Kurumun sesleri: ses ekranları ve asistan formunun ses kanalı aynı uç, aynı anahtar. */
import { queryOptions } from "@tanstack/react-query"

import type { components } from "@/lib/api-types.gen"
import { api } from "@/lib/api-client"
import { STALE } from "@/lib/query-timing"

export type Voice = components["schemas"]["VoiceOut"]

export const voicesKeys = {
  all: ["voice", "voices"] as const,
}

export const voicesListQueryOptions = queryOptions({
  queryKey: voicesKeys.all,
  queryFn: ({ signal }) => api.get<Voice[]>("/voice/voices", { signal }),
  staleTime: STALE.catalog,
})
