import { z } from "zod"

import { k } from "@/lib/i18n"
import type { ApiKeyCreateIn } from "./types"

/** Backend ApiKeyCreateIn ile hizalı (apps/portal_api/api/schemas.py). Boş alan = sınırsız. */
const optionalNumber = (schema: z.ZodNumber) =>
  z
    .string()
    .trim()
    .transform((v, ctx) => {
      if (v === "") return undefined
      const n = Number(v.replace(",", "."))
      const parsed = schema.safeParse(n)
      if (!parsed.success) {
        ctx.addIssue({ code: "custom", message: parsed.error.issues[0]?.message ?? k("Geçersiz değer.") })
        return z.NEVER
      }
      return parsed.data
    })

export const createKeySchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, k("Anahtara bir ad ver."))
    .max(60, k("En fazla 60 karakter."))
    .regex(
      /^[A-Za-z0-9][A-Za-z0-9 ._-]*$/,
      k("Harf veya rakamla başla; yalnızca harf, rakam, boşluk, nokta, - ve _ kullan.")
    ),
  max_budget: optionalNumber(
    z
      .number({ error: k("Sayı gir.") })
      .min(0, k("Negatif olamaz."))
      .max(1_000_000, k("En fazla 1.000.000."))
  ),
  rpm_limit: optionalNumber(
    z
      .number({ error: k("Sayı gir.") })
      .int(k("Tam sayı gir."))
      .min(1, k("En az 1."))
      .max(100_000, k("En fazla 100.000."))
  ),
})

export type CreateKeyInput = z.input<typeof createKeySchema>
export type CreateKeyValues = z.output<typeof createKeySchema>

export function toCreateBody(v: CreateKeyValues): ApiKeyCreateIn {
  return { name: v.name, max_budget: v.max_budget ?? null, rpm_limit: v.rpm_limit ?? null }
}
