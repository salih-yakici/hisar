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
