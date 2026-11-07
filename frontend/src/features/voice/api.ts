import { queryOptions } from "@tanstack/react-query"

import { api, apiBlob, apiUpload } from "@/lib/api-client"
import type { Reading, SpeechSettings, Transcript, Voice, VoiceAvailability } from "./types"

export const voiceKeys = {
  availability: ["voice", "availability"] as const,
  voices: ["voice", "voices"] as const,
  reading: (text: string) => ["voice", "reading", text] as const,
}

export const availabilityQueryOptions = queryOptions({
  queryKey: voiceKeys.availability,
  queryFn: ({ signal }) => api.get<VoiceAvailability>("/voice/availability", { signal }),
  staleTime: 5 * 60_000,
})

export const voicesQueryOptions = queryOptions({
  queryKey: voiceKeys.voices,
  queryFn: ({ signal }) => api.get<Voice[]>("/voice/voices", { signal }),
  staleTime: 5 * 60_000,
})

/** Okunuş önizlemesi: model çağrısı yok; aynı metin önbellekten. */
export const readingQueryOptions = (text: string) =>
  queryOptions({
    queryKey: voiceKeys.reading(text),
    queryFn: ({ signal }) => api.post<Reading>("/voice/normalize", { input: text }, { signal }),
    staleTime: Infinity,
  })

export const synthesize = (settings: SpeechSettings) =>
  apiBlob("/voice/speech", { ...settings, response_format: "wav" })

export const transcribe = ({ file, language, prompt }: { file: File; language: string; prompt: string }) =>
  apiUpload<Transcript>("/voice/transcriptions", file, {
    fields: { ...(language ? { language } : {}), ...(prompt.trim() ? { prompt: prompt.trim() } : {}) },
  })
