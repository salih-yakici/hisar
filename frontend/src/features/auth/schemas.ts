import { z } from "zod"

import { k } from "@/lib/i18n"
import { SLUG_PATTERN } from "./slug"
import { limitError } from "@/lib/form-errors"

/** Kurum adı sınırları (backend SignupIn ile aynı). */
const COMPANY_MIN = 2
const COMPANY_MAX = 120
/** E-posta adresinin üst sınırı (RFC 5321). */
const EMAIL_MAX = 254

/** Backend SignupIn ile hizalı (apps/portal_api/api/schemas.py, docs/03 › Kayıt). */
export const signupSchema = z.object({
  company_name: z
    .string()
    .trim()
    .min(COMPANY_MIN, limitError(k("En az {{min}} karakter."), COMPANY_MIN))
    .max(COMPANY_MAX, limitError(k("En fazla {{max}} karakter."), COMPANY_MAX)),
  slug: z.string().trim().regex(SLUG_PATTERN, k("Küçük harfle başlamalı; 3–31 karakter; yalnızca a–z, 0–9 ve tire.")),
})

export type SignupForm = z.infer<typeof signupSchema>

/** Giriş e-posta adımı (backend /auth/login?email=, en fazla 254 karakter). */
export const loginEmailSchema = z.object({
  email: z
    .string()
    .trim()
    .min(1, k("E-posta adresini yaz."))
    .max(EMAIL_MAX, limitError(k("En fazla {{max}} karakter."), EMAIL_MAX))
    .email(k("Geçerli bir e-posta adresi yaz.")),
})

export type LoginEmailForm = z.infer<typeof loginEmailSchema>
