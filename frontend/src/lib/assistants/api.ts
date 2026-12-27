import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { AssistantCard } from "./types"

/** Asistanlar listesinin anahtarları: asistan, analitik, değerlendirme ve kurum ayarı geçersiz kılmaları aynı kökten. */
export const assistantsKeys = {
  all: ["assistants"] as const,
  usage: ["assistants", "usage"] as const,
  usageOf: (slug: string, start: string, end: string) => ["assistants", "usage", slug, start, end] as const,
}

/** Kişinin görebildiği asistanlar: asistan listesi, araç kuralı kapsamı ve Araçlar sayfası aynı önbelleği okur. */
export const assistantsQueryOptions = queryOptions({
  queryKey: assistantsKeys.all,
  queryFn: ({ signal }) => api.get<AssistantCard[]>("/assistants", { signal }),
})
