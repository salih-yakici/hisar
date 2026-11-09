import { z } from "zod"

import { k } from "@/lib/i18n"

/** Sözlük kaydı formu (backend `clean_entry` ile hizalı: yazılış 1–80, okunuş telaffuzda zorunlu ≤ 200, not ≤ 200). */
export const lexiconSchema = z
  .object({
    kind: z.enum(["tts", "stt"]),
    term: z.string().trim().min(1, k("Yazılışı gir.")).max(80, k("Yazılış en fazla 80 karakter.")),
    reading: z.string().trim().max(200, k("Okunuş en fazla 200 karakter.")),
    caseSensitive: z.boolean(),
    note: z.string().trim().max(200, k("Not en fazla 200 karakter.")),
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
  name: z.string().trim().min(1, k("Sese bir ad ver.")).max(60, k("Ad en fazla 60 karakter.")),
  ownerName: z.string().trim().min(1, k("Ses sahibinin adını yaz.")).max(80, k("Ad en fazla 80 karakter.")),
  description: z.string().trim().max(200, k("Açıklama en fazla 200 karakter.")),
  allowedKeys: z.array(z.string()).max(20, k("En çok 20 anahtar seçilebilir.")),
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
  name: z.string().trim().min(1, k("İşe bir ad ver.")).max(80, k("Ad en fazla 80 karakter.")),
  language: z.enum(["tr", "en", "auto"]),
  questions: z
    .string()
    .refine((v) => questionLines(v).length <= 5, k("En çok 5 soru yazabilirsin."))
    .refine((v) => questionLines(v).every((q) => q.length <= 200), k("Her soru en fazla 200 karakter.")),
  night: z.boolean(),
})

export type BatchForm = z.input<typeof batchSchema>

export const toBatchBody = (v: BatchForm) => ({
  name: v.name.trim(),
  language: v.language === "auto" ? null : v.language,
  questions: questionLines(v.questions),
  night: v.night,
})
