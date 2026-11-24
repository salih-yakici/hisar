import { z } from "zod"

import { roleValues } from "@/lib/api-types.gen"
import { groupsField } from "@/lib/groups"
import { k } from "@/lib/i18n"

/** E-posta adresinin üst sınırı (RFC 5321). */
const EMAIL_MAX = 254

const roleField = z.enum(roleValues)

export const inviteSchema = z.object({
  email: z
    .string()
    .trim()
    .min(1, k("E-posta adresini gir."))
    .max(EMAIL_MAX, k("E-posta çok uzun."))
    .regex(/^[^@\s]+@[^@\s]+\.[^@\s]+$/, k("Geçerli bir e-posta adresi gir.")),
  role: roleField,
  groups: groupsField,
})

export const updateSchema = z.object({ role: roleField, groups: groupsField })

export type InviteInput = z.input<typeof inviteSchema>
export type InviteValues = z.output<typeof inviteSchema>
export type UpdateInput = z.input<typeof updateSchema>
export type UpdateValues = z.output<typeof updateSchema>
