import { z } from "zod"

/** Backend ile hizalı: grup ^[a-z0-9][a-z0-9_-]{0,40}$, en fazla 20 (docs/03). */
export const GROUP_PATTERN = /^[a-z0-9][a-z0-9_-]{0,40}$/
const MAX_GROUPS = 20

/** "Finans, ik ,  finans" → ["finans", "ik"]: virgülle ayrılır, küçük harfe çevrilir, tekrar atılır. */
export function parseGroups(text: string): string[] {
  const seen = new Set<string>()
  for (const raw of text.split(",")) {
    const g = raw.trim().toLocaleLowerCase("tr-TR")
    if (g) seen.add(g)
  }
  return [...seen]
}

const groupsField = z
  .string()
  .transform((text, ctx) => {
    const groups = parseGroups(text)
    const bad = groups.find((g) => !GROUP_PATTERN.test(g))
    if (bad) {
      ctx.addIssue({
        code: "custom",
        message: `“${bad}” geçersiz: küçük harf, rakam, - ve _ kullan (Türkçe karakter yok), en fazla 41 karakter.`,
      })
      return z.NEVER
    }
    if (groups.length > MAX_GROUPS) {
      ctx.addIssue({ code: "custom", message: `En fazla ${MAX_GROUPS} grup.` })
      return z.NEVER
    }
    return groups
  })

const roleField = z.enum(["owner", "admin", "member"])

export const inviteSchema = z.object({
  email: z
    .string()
    .trim()
    .min(1, "E-posta adresini gir.")
    .max(254, "E-posta çok uzun.")
    .regex(/^[^@\s]+@[^@\s]+\.[^@\s]+$/, "Geçerli bir e-posta adresi gir."),
  role: roleField,
  groups: groupsField,
})

export const updateSchema = z.object({ role: roleField, groups: groupsField })

export type InviteInput = z.input<typeof inviteSchema>
export type InviteValues = z.output<typeof inviteSchema>
export type UpdateInput = z.input<typeof updateSchema>
export type UpdateValues = z.output<typeof updateSchema>
