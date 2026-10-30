import { z } from "zod"

import { k } from "@/lib/i18n"

/** Kurum skill'i formu (ADR-045). Sınırlar backend'le aynı: hisar_core/skills.py + limits.toml. */
export const FORMAT_BODY_MAX = 1500
export const TASK_BODY_MAX = 20000
export const FILES_MAX = 10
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

export const skillSchema = z
  .object({
    slug: z.string().regex(SLUG, k("Kısa ad küçük harf, rakam ve tireden oluşmalı (en çok 64).")),
    title: z.string().trim().min(1, k("Ad gerekli.")).max(80, k("Ad en çok 80 karakter.")),
    kind: z.enum(["format", "task"]),
    category: z.string().trim().max(40, k("Kategori en çok 40 karakter.")),
    description: z.string().trim().min(1, k("Açıklama gerekli.")).max(1024, k("Açıklama en çok 1024 karakter.")),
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
      .max(FILES_MAX, k("En çok 10 ek dosya.")),
  })
  .superRefine((v, ctx) => {
    const max = v.kind === "format" ? FORMAT_BODY_MAX : TASK_BODY_MAX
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
