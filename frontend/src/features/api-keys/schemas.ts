import { z } from "zod"

import { k } from "@/lib/i18n"
import type { ApiKeyCreateIn } from "./types"
import { limitError } from "@/lib/form-errors"

/** Anahtar adı, bütçe ve dakikalık istek sınırları (backend ApiKeyCreateIn ile aynı). */
const NAME_MAX = 60
const BUDGET_MAX = 1_000_000
const RPM_MIN = 1
const RPM_MAX = 100_000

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
    .max(NAME_MAX, limitError(k("En fazla {{max}} karakter."), NAME_MAX))
    .regex(
      /^[A-Za-z0-9][A-Za-z0-9 ._-]*$/,
      k("Harf veya rakamla başla; yalnızca harf, rakam, boşluk, nokta, - ve _ kullan.")
    ),
  max_budget: optionalNumber(
    z
      .number({ error: k("Sayı gir.") })
      .min(0, k("Negatif olamaz."))
      .max(BUDGET_MAX, limitError(k("En fazla {{max}}."), BUDGET_MAX))
  ),
  rpm_limit: optionalNumber(
    z
      .number({ error: k("Sayı gir.") })
      .int(k("Tam sayı gir."))
      .min(RPM_MIN, limitError(k("En az {{min}}."), RPM_MIN))
      .max(RPM_MAX, limitError(k("En fazla {{max}}."), RPM_MAX))
  ),
})

export type CreateKeyInput = z.input<typeof createKeySchema>
export type CreateKeyValues = z.output<typeof createKeySchema>

export function toCreateBody(v: CreateKeyValues): ApiKeyCreateIn {
  return { name: v.name, max_budget: v.max_budget ?? null, rpm_limit: v.rpm_limit ?? null }
}
