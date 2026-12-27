/** Kurumun sesleri: ses ekranları ve asistan formunun ses kanalı aynı uç, aynı anahtar. */
import { queryOptions } from "@tanstack/react-query"

import type { components } from "@/lib/api-types.gen"
import { api, apiBlob } from "@/lib/api-client"
import { STALE } from "@/lib/query-timing"

export type Voice = components["schemas"]["VoiceOut"]

export type VoiceProfile = components["schemas"]["VoiceProfileOut"]

export const voicesKeys = {
  all: ["voice", "voices"] as const,
  library: ["voice", "library"] as const,
}

export const voicesListQueryOptions = queryOptions({
  queryKey: voicesKeys.all,
  queryFn: ({ signal }) => api.get<Voice[]>("/voice/voices", { signal }),
  staleTime: STALE.catalog,
})

/** Kurumun ses kütüphanesi (`voice.use`; S4a): ses ekranı ve genel sohbet seçicisi (GSS) aynı uç, aynı anahtar. Kayıt
 * durumunu ve grup kısıtını taşır (`/voice/voices` taşımaz). */
export const voiceLibraryQueryOptions = queryOptions({
  queryKey: voicesKeys.library,
  queryFn: ({ signal }) => api.get<VoiceProfile[]>("/voice/library", { signal }),
})

/** Sesi dinle (GSS Kabul 5): gövdesiz POST, yanıt `audio/wav`; hazır seste katalog örneği, kurum sesinde sabit cümlenin
 * filigranlı seslendirmesi (cümle sunucuda). Kişi başına saatlik sınır kurumdan (429 `rate_limited`). */
export const listenVoice = (voiceId: string, signal?: AbortSignal) =>
  apiBlob(`/voice/voices/${encodeURIComponent(voiceId)}/preview`, undefined, signal)
