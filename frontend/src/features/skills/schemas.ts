import { z } from "zod"

import { skillKindValues, type components } from "@/lib/api-types.gen"
import { k } from "@/lib/i18n"
import { limitError } from "@/lib/form-errors"
import { TENANT_LIMITS_DEFAULT, type TenantLimits } from "@/lib/tenant-limits/defaults"

/** Kısa ad, ad, kategori ve açıklama sınırları (backend hisar_core/skills.py ile aynı). */
const SLUG_MAX = 64
const TITLE_MAX = 80
const CATEGORY_MAX = 40
const DESCRIPTION_MAX = 1024

const SLUG = /^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$/
const FILE_PATH = /^[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}(?:\/[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}){0,2}$/
const FILE_EXT = /\.(md|txt|json|ya?ml|csv|xml|html|sql|py|sh|js|ts)$/i

export const TOOL_SCOPES = [
  "documents",
  "code",
  "browser",
  "browser_write",
  "connections",
  "connections_write",
] as const

/** Skill gövdesinin kurumdaki sınırı (biçim skill'i türetilmiş alan; ön yüz sabiti kopyalamaz). */
export const bodyMaxOf = (kind: components["schemas"]["SkillKind"], limits: TenantLimits) =>
  kind === "format" ? limits.skill_format_body_max_chars : limits.skill_body_max_chars

/** Kurum skill'i formu (ADR-045): gövde ve ek dosya sınırları kurumdan (`/tenants/me`, sunucu da uygular). */
export const skillSchemaFor = (limits: TenantLimits) =>
  z
    .object({
      slug: z
        .string()
        .regex(SLUG, limitError(k("Kısa ad küçük harf, rakam ve tireden oluşmalı (en çok {{max}})."), SLUG_MAX)),
      title: z
        .string()
        .trim()
        .min(1, k("Ad gerekli."))
        .max(TITLE_MAX, limitError(k("Ad en çok {{max}} karakter."), TITLE_MAX)),
      kind: z.enum(skillKindValues),
      category: z
        .string()
        .trim()
        .max(CATEGORY_MAX, limitError(k("Kategori en çok {{max}} karakter."), CATEGORY_MAX)),
      description: z
        .string()
        .trim()
        .min(1, k("Açıklama gerekli."))
        .max(DESCRIPTION_MAX, limitError(k("Açıklama en çok {{max}} karakter."), DESCRIPTION_MAX)),
      body: z.string().trim().min(1, k("Yönerge gerekli.")),
      tool_scope: z.array(z.enum(TOOL_SCOPES)),
      files: z
        .array(
          z.object({
            path: z
              .string()
              .trim()
              .regex(FILE_PATH, k("Yol harf, rakam, nokta, tire ve en çok iki klasör içerebilir."))
              .regex(FILE_EXT, k("Yalnızca metin dosyası (.md, .txt, .json, .yaml, .csv…).")),
            text: z.string(),
          })
        )
        .max(limits.skill_files_max, limitError(k("En çok {{max}} ek dosya."), limits.skill_files_max)),
    })
    .superRefine((v, ctx) => {
      const max = bodyMaxOf(v.kind, limits)
      if (v.body.trim().length > max)
        ctx.addIssue({ code: "custom", path: ["body"], message: k("Yönerge bu tür için çok uzun.") })
      if (v.kind === "format" && v.files.length)
        ctx.addIssue({ code: "custom", path: ["files"], message: k("Biçim skill'inde ek dosya olmaz.") })
      const seen = new Set<string>()
      v.files.forEach((f, i) => {
        if (seen.has(f.path.trim()))
          ctx.addIssue({ code: "custom", path: ["files", i, "path"], message: k("Aynı yol iki kez.") })
        seen.add(f.path.trim())
      })
    })

export const skillSchema = skillSchemaFor(TENANT_LIMITS_DEFAULT)
export type SkillValues = z.infer<typeof skillSchema>

const TR: Record<string, string> = { ç: "c", ğ: "g", ı: "i", İ: "i", ö: "o", ş: "s", ü: "u" }

/** Ad → kısa ad önerisi ("Kurum JQL kuralları" → "kurum-jql-kurallari"). */
export function slugify(title: string): string {
  return title
    .replace(/[çğıİöşü]/gi, (c) => TR[c] ?? TR[c.toLowerCase()] ?? c)
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 64)
    .replace(/-+$/g, "")
}
