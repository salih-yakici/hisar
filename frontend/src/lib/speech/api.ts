/** Konuşma tanıma: kurulum durumu ve yazıya dökme (Ses stüdyosu ve sohbet aynı uç, aynı anahtar). */
import { queryOptions } from "@tanstack/react-query"

import type { components } from "@/lib/api-types.gen"
import { api, apiUpload } from "@/lib/api-client"
import { STALE } from "@/lib/query-timing"

type VoiceAvailability = components["schemas"]["AvailabilityOut"]

/** Yazıya dökme sonucu (verbose_json; Whisper / vLLM segment zamanlı, kelime zamanı yok). */
export interface TranscriptSegment {
  id: number
  start: number
  end: number
  text: string
  avg_logprob?: number | null
}

interface Transcript {
  text: string
  language?: string | null
  duration?: number | null
  segments?: TranscriptSegment[] | null
}

const speechKeys = {
  availability: ["voice", "availability"] as const,
}

export const availabilityQueryOptions = queryOptions({
  queryKey: speechKeys.availability,
  queryFn: ({ signal }) => api.get<VoiceAvailability>("/voice/availability", { signal }),
  staleTime: STALE.catalog,
})

export const transcribe = ({ file, language, prompt }: { file: File; language: string; prompt: string }) =>
  apiUpload<Transcript>("/voice/transcriptions", file, {
    fields: { ...(language ? { language } : {}), ...(prompt.trim() ? { prompt: prompt.trim() } : {}) },
  })
