import { z } from "zod"

import { skillInTool_scopeValues, skillKindValues, type components } from "@/lib/api-types.gen"
import { formatBytes } from "@/lib/format"
import { k, translate } from "@/lib/i18n"
import { limitError } from "@/lib/form-errors"
import { TENANT_LIMITS_DEFAULT, type TenantLimits } from "@/lib/tenant-limits/defaults"

/** Kısa ad, ad, kategori ve açıklama sınırları (backend hisar_core/skills.py ile aynı). */
const SLUG_MAX = 64
const TITLE_MAX = 80
const CATEGORY_MAX = 40
const DESCRIPTION_MAX = 1024

const SLUG = /^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$/
/** Yolun tek parçasının (klasör ya da ad) uzunluğu; FILE_PATH ile aynı. */
export const PATH_PART_MAX = 64
const FILE_PATH = /^[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}(?:\/[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}){0,2}$/
/** Eklenebilen metin dosyaları (`modules/studio/contract/skills.py` › FILE_EXTENSIONS). */
export const FILE_EXTENSIONS = ["md", "txt", "json", "yaml", "yml", "csv", "xml", "html", "sql", "py", "sh", "js", "ts"]
export const FILE_EXT = new RegExp(`\\.(${FILE_EXTENSIONS.join("|")})$`, "i")
/** Yönergenin kendisi: ek dosya olamaz (sunucu da reddeder). */
export const SKILL_MD = /^skill\.md$/i
export const SKILL_MD_MESSAGE = k("Bu dosya yönergenin kendisi; metnini Yönerge alanına yapıştır.")

/** Sunucunun sakladığı metin: NFC, satır sonu `\n` (`check_files`). */
export const plainText = (text: string) => text.normalize("NFC").replaceAll("\r\n", "\n")
/** Dosyanın toplam sınıra sayılan boyutu: sunucudaki gibi sadeleştirilmiş metnin baytı. */
export const bytesOf = (text: string) => new TextEncoder().encode(plainText(text)).length

/** Alt görevin görebileceği araç grupları: üretilen küme (`SkillIn`), sıra üretilen sıra. */
export const TOOL_SCOPES = skillInTool_scopeValues
export type ToolScope = (typeof TOOL_SCOPES)[number]

const TOOL_SCOPE_SET = new Set<string>(skillInTool_scopeValues)
/**
 * Saklanan kapsamı (`TenantSkillOut.tool_scope`, üretilen tipte `string[]`) form kümesine süzer. Kümede olmayan
 * kapsam yalnızca kümeden kaldırılmış bir kapsamdır; düzenlemede bilinçli olarak düşer (sunucu `SkillIn`'de zaten
 * reddeder; yön daha az araç yetkisi). EN2 adım 3i.
 */
export const isToolScope = (v: string): v is ToolScope => TOOL_SCOPE_SET.has(v)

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
              .regex(FILE_EXT, k("Yalnızca metin dosyası (.md, .txt, .json, .yaml, .csv…)."))
              .refine((path) => !SKILL_MD.test(path), SKILL_MD_MESSAGE),
            // Sunucuyla aynı kural ve cümle; metin kırpılmadan saklanır (TPD)
            text: z.string().refine((text) => text.trim() !== "", k("Dosya boş, içeriğini ekle ya da kaldır")),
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
      const total = limits.skill_total_max_bytes
      if (v.files.reduce((sum, f) => sum + bytesOf(f.text), 0) > total)
        ctx.addIssue({
          code: "custom",
          path: ["files"],
          message: translate(k("Ek dosyaların toplamı en çok {{max}} olabilir."), { max: formatBytes(total) }),
        })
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

/** Türkçe harf → karşılığı, büyüklüğü korunur ("Şablon" → "Sablon"). */
export const asciiTr = (text: string) =>
  text.replace(/[çğıİöşü]/gi, (c) => {
    const ascii = TR[c] ?? TR[c.toLowerCase()] ?? c
    return c === c.toLowerCase() ? ascii : ascii.toUpperCase()
  })

/** Ad → kısa ad önerisi ("Kurum JQL kuralları" → "kurum-jql-kurallari"). */
export function slugify(title: string): string {
  return asciiTr(title)
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 64)
    .replace(/-+$/g, "")
}
