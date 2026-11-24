import { z } from "zod"

import { lexiconKindValues } from "@/lib/api-types.gen"
import { k } from "@/lib/i18n"
import { limitError } from "@/lib/form-errors"

/** Sözlük, kurum sesi ve toplu iş alanlarının sınırları (backend clean_draft ile aynı). */
const TERM_MAX = 80
const TEXT_MAX = 200
const VOICE_NAME_MAX = 60
const OWNER_MAX = 80
const KEYS_MAX = 20
const BATCH_NAME_MAX = 80
export const QUESTIONS_MAX = 5

/** Sözlük kaydı formu (backend `clean_entry` ile hizalı: yazılış 1–80, okunuş telaffuzda zorunlu ≤ 200, not ≤ 200). */
export const lexiconSchema = z
  .object({
    kind: z.enum(lexiconKindValues),
    term: z
      .string()
      .trim()
      .min(1, k("Yazılışı gir."))
      .max(TERM_MAX, limitError(k("Yazılış en fazla {{max}} karakter."), TERM_MAX)),
    reading: z
      .string()
      .trim()
      .max(TEXT_MAX, limitError(k("Okunuş en fazla {{max}} karakter."), TEXT_MAX)),
    caseSensitive: z.boolean(),
    note: z
      .string()
      .trim()
      .max(TEXT_MAX, limitError(k("Not en fazla {{max}} karakter."), TEXT_MAX)),
  })
  .refine((v) => v.kind === "stt" || v.reading.length > 0, {
    path: ["reading"],
    message: k("Nasıl okunacağını yaz."),
  })

export type LexiconForm = z.input<typeof lexiconSchema>

export const toLexiconBody = (v: LexiconForm) => ({
  kind: v.kind,
  term: v.term.trim(),
  reading: v.kind === "tts" ? v.reading.trim() : null,
  case_sensitive: v.kind === "tts" && v.caseSensitive,
  note: v.note.trim() || null,
})

/** Kurum sesi formu (backend `clean_draft` ile hizalı: ad 1–60, ses sahibi 1–80, açıklama ≤ 200, en çok 20 anahtar). */
export const voiceProfileSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, k("Sese bir ad ver."))
    .max(VOICE_NAME_MAX, limitError(k("Ad en fazla {{max}} karakter."), VOICE_NAME_MAX)),
  ownerName: z
    .string()
    .trim()
    .min(1, k("Ses sahibinin adını yaz."))
    .max(OWNER_MAX, limitError(k("Ad en fazla {{max}} karakter."), OWNER_MAX)),
  description: z
    .string()
    .trim()
    .max(TEXT_MAX, limitError(k("Açıklama en fazla {{max}} karakter."), TEXT_MAX)),
  allowedKeys: z.array(z.string()).max(KEYS_MAX, limitError(k("En çok {{max}} anahtar seçilebilir."), KEYS_MAX)),
})

export type VoiceProfileForm = z.input<typeof voiceProfileSchema>

export const toVoiceBody = (v: VoiceProfileForm) => ({
  name: v.name.trim(),
  owner_name: v.ownerName.trim(),
  description: v.description.trim(),
  allowed_keys: v.allowedKeys,
})

const questionLines = (text: string) =>
  text
    .split("\n")
    .map((q) => q.trim())
    .filter(Boolean)

/** Toplu iş formu (backend `clean_draft` ile hizalı: ad 1–80, en çok 5 soru, soru ≤ 200, dil tr · en · algıla). */
export const batchSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, k("İşe bir ad ver."))
    .max(BATCH_NAME_MAX, limitError(k("Ad en fazla {{max}} karakter."), BATCH_NAME_MAX)),
  language: z.enum(["tr", "en", "auto"]),
  questions: z
    .string()
    .refine(
      (v) => questionLines(v).length <= QUESTIONS_MAX,
      limitError(k("En çok {{max}} soru yazabilirsin."), QUESTIONS_MAX)
    )
    .refine(
      (v) => questionLines(v).every((q) => q.length <= TEXT_MAX),
      limitError(k("Her soru en fazla {{max}} karakter."), TEXT_MAX)
    ),
  night: z.boolean(),
})

export type BatchForm = z.input<typeof batchSchema>

export const toBatchBody = (v: BatchForm) => ({
  name: v.name.trim(),
  language: v.language === "auto" ? null : v.language,
  questions: questionLines(v.questions),
  night: v.night,
})
