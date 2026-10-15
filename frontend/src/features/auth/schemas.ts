import { z } from "zod"

import { k } from "@/lib/i18n"
import { SLUG_PATTERN } from "./slug"

/** Backend SignupIn ile hizalı (apps/portal_api/api/schemas.py, docs/03 › Kayıt). */
export const signupSchema = z.object({
  company_name: z.string().trim().min(2, k("En az 2 karakter.")).max(120, k("En fazla 120 karakter.")),
  slug: z.string().trim().regex(SLUG_PATTERN, k("Küçük harfle başlamalı; 3–31 karakter; yalnızca a–z, 0–9 ve tire.")),
})

export type SignupForm = z.infer<typeof signupSchema>
