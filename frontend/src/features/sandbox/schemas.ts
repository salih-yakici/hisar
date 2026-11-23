import { z } from "zod"

import { limitError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"

/** Alan adı ve not sınırı (backend SandboxDomainIn ile aynı). */
const DOMAIN_MAX = 260
const NOTE_MAX = 200

/** Alan adı ekle (ADR-053): biçimi sunucu denetler (`sandbox_domain_invalid`); burada boşluk ve uzunluk. */
export const domainSchema = z.object({
  domain: z
    .string()
    .trim()
    .min(1, k("Alan adını gir."))
    .max(DOMAIN_MAX, limitError(k("En fazla {{max}} karakter."), DOMAIN_MAX)),
  note: z
    .string()
    .trim()
    .max(NOTE_MAX, limitError(k("En fazla {{max}} karakter."), NOTE_MAX)),
})

export type DomainFormValues = z.input<typeof domainSchema>
