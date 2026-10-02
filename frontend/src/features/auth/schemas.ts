import { z } from "zod"

import { SLUG_PATTERN } from "./slug"

/** Backend SignupIn ile hizalı (portal_api/api/schemas.py, docs/03 › Kayıt). */
export const signupSchema = z.object({
  company_name: z.string().trim().min(2, "En az 2 karakter.").max(120, "En fazla 120 karakter."),
  slug: z
    .string()
    .trim()
    .regex(SLUG_PATTERN, "Küçük harfle başlamalı; 3–31 karakter; yalnızca a–z, 0–9 ve tire."),
})

export type SignupForm = z.infer<typeof signupSchema>
