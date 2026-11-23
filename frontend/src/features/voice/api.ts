import { queryOptions } from "@tanstack/react-query"

import { api, apiBlob, apiUpload } from "@/lib/api-client"
import { API_BASE } from "@/lib/auth-urls"
import type {
  Batch,
  BatchDetail,
  BatchInput,
  BatchItem,
  BatchTranscript,
  ConsentLink,
  ConsentView,
  Detection,
  LexiconEntry,
  LexiconInput,
  PhraseCheck,
  Reading,
  SpeechSettings,
  Synthesis,
  Transcript,
  Voice,
  VoiceAction,
  VoiceAvailability,
  VoiceProfile,
  VoiceProfileInput,
} from "./types"
import { STALE } from "@/lib/query-timing"
import type { components } from "@/lib/api-types.gen"

export const voiceKeys = {
  availability: ["voice", "availability"] as const,
  voices: ["voice", "voices"] as const,
  reading: (text: string) => ["voice", "reading", text] as const,
  lexicon: ["voice", "lexicon"] as const,
  library: ["voice", "library"] as const,
  consent: (token: string) => ["voice", "consent", token] as const,
  usage: (id: string) => ["voice", "library", id, "usage"] as const,
  batches: ["voice", "batches"] as const,
  batch: (id: string) => ["voice", "batches", id] as const,
  transcript: (batch: string, item: string) => ["voice", "batches", batch, "transcript", item] as const,
  apiKeys: ["api-keys"] as const,
}

export const availabilityQueryOptions = queryOptions({
  queryKey: voiceKeys.availability,
  queryFn: ({ signal }) => api.get<VoiceAvailability>("/voice/availability", { signal }),
  staleTime: STALE.catalog,
})

export const voicesQueryOptions = queryOptions({
  queryKey: voiceKeys.voices,
  queryFn: ({ signal }) => api.get<Voice[]>("/voice/voices", { signal }),
  staleTime: STALE.catalog,
})

/** Okunuş önizlemesi: model çağrısı yok; aynı metin önbellekten. */
export const readingQueryOptions = (text: string) =>
  queryOptions({
    queryKey: voiceKeys.reading(text),
    queryFn: ({ signal }) => api.post<Reading>("/voice/normalize", { input: text }, { signal }),
    staleTime: STALE.immutable,
  })

export const synthesize = (settings: SpeechSettings) =>
  apiBlob("/voice/speech", { ...settings, response_format: "wav" })

export const transcribe = ({ file, language, prompt }: { file: File; language: string; prompt: string }) =>
  apiUpload<Transcript>("/voice/transcriptions", file, {
    fields: { ...(language ? { language } : {}), ...(prompt.trim() ? { prompt: prompt.trim() } : {}) },
  })

/** Kurum sözlüğü (S3): okuma üye, yazma owner/admin; seslendirmede en geç 60 sn'de geçerli. */
export const lexiconQueryOptions = queryOptions({
  queryKey: voiceKeys.lexicon,
  queryFn: ({ signal }) => api.get<LexiconEntry[]>("/voice/lexicon", { signal }),
})

export const addLexiconEntry = (body: LexiconInput) => api.post<LexiconEntry>("/voice/lexicon", body)

export const updateLexiconEntry = ({ id, body }: { id: string; body: LexiconInput }) =>
  api.put<LexiconEntry>(`/voice/lexicon/${encodeURIComponent(id)}`, body)

export const deleteLexiconEntry = (id: string) => api.delete<void>(`/voice/lexicon/${encodeURIComponent(id)}`)

/** Ses kütüphanesi (S4a): okuma üye, yazma owner/admin; rıza bekleyen ses ses sahibi bağlantıyı kullanınca değişir. */
export const libraryQueryOptions = queryOptions({
  queryKey: voiceKeys.library,
  queryFn: ({ signal }) => api.get<VoiceProfile[]>("/voice/library", { signal }),
})

/** Sesi kullanabilecek API anahtarlarının adları (kurumun anahtar listesi; portalda görünen ad). */
export const apiKeyNamesQueryOptions = queryOptions({
  queryKey: voiceKeys.apiKeys,
  queryFn: ({ signal }) => api.get<components["schemas"]["ApiKeyOut"][]>("/api-keys", { signal }),
  select: (keys: components["schemas"]["ApiKeyOut"][]) => [...new Set(keys.map((k) => k.name))].sort(),
})

const voicePath = (id: string) => `/voice/library/${encodeURIComponent(id)}`

export const createVoice = (body: VoiceProfileInput) => api.post<VoiceProfile>("/voice/library", body)

export const updateVoice = ({ id, body }: { id: string; body: VoiceProfileInput }) =>
  api.put<VoiceProfile>(voicePath(id), body)

export const inviteVoiceOwner = (id: string) => api.post<ConsentLink>(`${voicePath(id)}/invite`)

export const actOnVoice = ({ id, action }: { id: string; action: VoiceAction }) =>
  api.post<VoiceProfile>(`${voicePath(id)}/${action}`)

export const deleteVoice = (id: string) => api.delete<void>(voicePath(id))

/** Kullananlar (YT3 K9): boş = `voice.use` taşıyan herkes; doluysa yalnızca bu gruplar (alt gruplar dahil). */
export const setVoiceAccess = ({ id, groups }: { id: string; groups: string[] }) =>
  api.put<VoiceProfile>(`${voicePath(id)}/access`, { allowed_groups: groups })

export const previewVoice = ({ id, input }: { id: string; input: string }) =>
  apiBlob(`${voicePath(id)}/preview`, { input })

/** Sesin son seslendirmeleri (S4b; owner/admin): kim, kanal, karakter, süre — metin yok. */
export const voiceUsageQueryOptions = (id: string) =>
  queryOptions({
    queryKey: voiceKeys.usage(id),
    queryFn: ({ signal }) => api.get<Synthesis[]>(`${voicePath(id)}/usage`, { signal }),
  })

/** Bu ses bizde mi üretildi? Yüklenen sesteki Fabreon filigranı (S4b). */
export const detectWatermark = (file: File) => apiUpload<Detection>("/voice/detect", file)

/** Ses sahibine iletilen adres: sır # kısmında (sunucuya, loglara gitmez). */
export const consentUrl = (token: string, origin = window.location.origin) => `${origin}/voice-consent#${token}`

/** Girişsiz rıza sayfası: sır her istekte başlıkta. */
const consentHeaders = (token: string) => ({ "X-Voice-Consent": token })

export const consentQueryOptions = (token: string) =>
  queryOptions({
    queryKey: voiceKeys.consent(token),
    queryFn: ({ signal }) => api.get<ConsentView>("/voice/consent", { signal, headers: consentHeaders(token) }),
    retry: false,
    staleTime: STALE.immutable,
  })

export const verifyPhrase = ({ token, file }: { token: string; file: File }) =>
  apiUpload<PhraseCheck>("/voice/consent/phrase", file, { headers: consentHeaders(token) })

export const submitSample = ({ token, file }: { token: string; file: File }) =>
  apiUpload<void>("/voice/consent/sample", file, { headers: consentHeaders(token) })

export const declineConsent = (token: string) =>
  api.post<void>("/voice/consent/decline", undefined, { headers: consentHeaders(token) })

/** Toplu transkripsiyon (S5): taslak → kayıt ekle (tek tek) → başlat; işlenirken liste ve ayrıntı yenilenir. */
const batchPath = (id: string) => `/voice/batches/${encodeURIComponent(id)}`

export const batchesQueryOptions = queryOptions({
  queryKey: voiceKeys.batches,
  queryFn: ({ signal }) => api.get<Batch[]>("/voice/batches", { signal }),
})

export const batchQueryOptions = (id: string) =>
  queryOptions({
    queryKey: voiceKeys.batch(id),
    queryFn: ({ signal }) => api.get<BatchDetail>(batchPath(id), { signal }),
  })

export const transcriptQueryOptions = (batch: string, item: string) =>
  queryOptions({
    queryKey: voiceKeys.transcript(batch, item),
    queryFn: ({ signal }) =>
      api.get<BatchTranscript>(`${batchPath(batch)}/items/${encodeURIComponent(item)}/transcript`, { signal }),
    staleTime: STALE.immutable,
  })

export const createBatch = (body: BatchInput) => api.post<Batch>("/voice/batches", body)

export const addBatchFile = ({ id, file }: { id: string; file: File }) =>
  apiUpload<BatchItem>(`${batchPath(id)}/files`, file)

export const startBatch = (id: string) => api.post<Batch>(`${batchPath(id)}/start`)

export const cancelBatch = (id: string) => api.post<Batch>(`${batchPath(id)}/cancel`)

export const deleteBatch = (id: string) => api.delete<void>(batchPath(id))

/** CSV adresi (oturum çereziyle indirilir). */
export const batchCsvUrl = (id: string) => `${API_BASE}${batchPath(id)}/results.csv`

/** Ses tasarlama: model rastgele aday üretir (1 saat geçerli); seçilen aday tasarlanmış kurum sesi olur. */
export const designCandidates = ({ count, prompt }: { count: number; prompt: string }) =>
  api.post<components["schemas"]["CandidateOut"][]>("/voice/design/candidates", {
    count,
    ...(prompt.trim() ? { prompt: prompt.trim() } : {}),
  })

export const designCandidateUrl = (id: string) => `${API_BASE}/voice/design/candidates/${encodeURIComponent(id)}/audio`

export const createDesignedVoice = (body: {
  candidate_id: string
  name: string
  gender: "kadin" | "erkek"
  description: string
}) => api.post<VoiceProfile>("/voice/design", body)
