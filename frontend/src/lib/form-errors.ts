import type { FieldValues, Path, UseFormReturn } from "react-hook-form"

import { ApiError } from "@/lib/api-error"
import { errorMessage } from "@/lib/errors"
import { formatNumber } from "@/lib/format"
import { k, translate } from "@/lib/i18n"

/**
 * Sunucu hatasını forma düşürür: alanla ilgili kodlar o alanın altına, validation_error
 * ayrıntıları ilgili alanlara, geri kalanı formun altına (Türkçe, docs/10 kural 3). `fieldMessages`: alanın
 * validation_error metni (çeviri anahtarı); verilmeyen alanda "Geçersiz değer.".
 */
export function applyServerError<T extends FieldValues>(
  form: UseFormReturn<T, unknown, unknown>,
  error: unknown,
  fieldCodes: Partial<Record<string, Path<T>>>,
  fields: readonly Path<T>[],
  fieldMessages: Partial<Record<string, string>> = {}
) {
  if (error instanceof ApiError) {
    const field = fieldCodes[error.code]
    if (field) {
      form.setError(field, { message: errorMessage(error) }, { shouldFocus: true })
      return
    }
    if (error.code === "validation_error") {
      const hit = error.details.map((d) => d.field).filter((f): f is Path<T> => fields.some((p) => p === f))
      if (hit.length) {
        hit.forEach((f, i) =>
          form.setError(f, { message: fieldMessages[f] ?? k("Geçersiz değer.") }, { shouldFocus: i === 0 })
        )
        return
      }
    }
  }
  form.setError("root", { message: errorMessage(error) })
}

/**
 * zod sınır iletisi (S11): sınır metne gömülmez, `{{max}}` / `{{min}}` yer tutucusuyla seçili dilde ve doğrulama
 * anında çevrilir. Kullanım: `.max(NAME_MAX, limitError(k("En fazla {{max}} karakter."), NAME_MAX))`.
 */
export const limitError = (key: string, limit: number) => ({
  error: () => translate(key, { max: formatNumber(limit), min: formatNumber(limit) }),
})

/** Aralık iletisi: `{{min}} ile {{max}} arasında …` doğrulama anında çevrilir (sınır metne gömülmez, S11). */
export const rangeError = (key: string, min: number, max: number) => ({
  error: () => translate(key, { min: formatNumber(min), max: formatNumber(max) }),
})
