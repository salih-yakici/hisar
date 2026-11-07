import type { components } from "@/lib/api-types.gen"

type S = components["schemas"]

export type VoiceAvailability = S["AvailabilityOut"]
export type Voice = S["VoiceOut"]
export type ReadingChange = S["ChangeOut"]
export type Reading = S["NormalizeOut"]
export type LexiconEntry = S["LexiconOut"]
export type LexiconInput = S["LexiconIn"]
export type LexiconKind = "tts" | "stt"

/** Stüdyonun seslendirme ayarları (genel API'deki /v1/audio/speech gövdesiyle aynı alanlar). */
export interface SpeechSettings {
  input: string
  voice: string
  speed: number
  normalize: boolean
}

/** Yazıya dökme sonucu (verbose_json; Whisper / vLLM segment zamanlı, kelime zamanı yok). */
export interface TranscriptSegment {
  id: number
  start: number
  end: number
  text: string
  avg_logprob?: number | null
}

export interface Transcript {
  text: string
  language?: string | null
  duration?: number | null
  segments?: TranscriptSegment[] | null
}
