import { z } from "zod"

import { k } from "@/lib/i18n"
import { limitError } from "@/lib/form-errors"

/** Kurum bütçesi, gerekçe, kategori ve merkezi sözlük sınırları (backend ile aynı). */
const BUDGET_MAX = 1_000_000_000
const REASON_MIN = 3
const REASON_MAX = 300
const CATEGORY_MAX = 40
const TERM_MAX = 80
const READING_MAX = 200

/** Kurum fiyatı (ADR-030): arayüzde indirim yüzdesi, API'de çarpan (1 − indirim/100). Backend OpsBillingIn:
 * 0 < çarpan ≤ 10; arayüz −100 … 95 indirimle sınırlar (en çok 2 kat, en az %5 ödeme). Boş bütçe = sınırsız. */
const number = (v: string) => Number(v.trim().replace(",", "."))

export const billingSchema = z.object({
  discount: z
    .string()
    .trim()
    .min(1, k("İndirim gir; liste fiyatı için 0."))
    .refine((v) => Number.isFinite(number(v)), k("Sayı gir."))
    .refine((v) => number(v) >= -100 && number(v) <= 95, k("−100 ile 95 arasında olmalı.")),
  budget: z
    .string()
    .trim()
    .refine((v) => v === "" || (Number.isFinite(number(v)) && number(v) >= 0), k("Boş bırak ya da 0 veya üstü gir."))
    .refine((v) => v === "" || number(v) <= BUDGET_MAX, limitError(k("En fazla {{max}}."), BUDGET_MAX)),
})

export type BillingInput = z.input<typeof billingSchema>

export function toBillingBody(v: BillingInput) {
  return {
    price_factor: Math.round((1 - number(v.discount) / 100) * 10_000) / 10_000,
    monthly_budget: v.budget.trim() === "" ? null : number(v.budget),
  }
}

export const discountOf = (factor: number) => Math.round((1 - factor) * 10_000) / 100

/** Liste fiyatı (ADR-030 eki): 1M token başına; backend OpsPriceIn 0 … 1.000.000, gerekçe 3–300 karakter. */
const price = z
  .string()
  .trim()
  .min(1, k("Fiyat gir; ücretsiz için 0."))
  .refine((v) => Number.isFinite(number(v)), k("Sayı gir."))
  .refine((v) => number(v) >= 0 && number(v) <= 1_000_000, k("0 ile 1.000.000 arasında olmalı."))

export const priceSchema = z.object({
  priceIn: price,
  priceOut: price,
  reason: z
    .string()
    .trim()
    .min(REASON_MIN, limitError(k("Gerekçe en az {{min}} karakter."), REASON_MIN))
    .max(REASON_MAX, limitError(k("Gerekçe en fazla {{max}} karakter."), REASON_MAX)),
})

export type PriceInput = z.input<typeof priceSchema>

export const toPriceBody = (v: PriceInput) => ({
  price_in: Math.round(number(v.priceIn) * 10_000) / 10_000,
  price_out: Math.round(number(v.priceOut) * 10_000) / 10_000,
  reason: v.reason.trim(),
})

/** Şablon kartı formu (SK): katalog biçiminin kart alanları ve talimat; geri kalanı (model, araçlar, skill'ler)
 * taslakta olduğu gibi kalır, YAML sekmesinden değişir. Kurallar backend'de (`parse_template`); burada yalnızca boşluk
 * ve biçim. Kısa ad yalnızca yeni şablonda girilir. */
export const templateFormSchema = z.object({
  slug: z
    .string()
    .trim()
    .regex(/^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$/, k("Küçük harf, rakam ve tire; 3–50 karakter (ör. satin-alma).")),
  name: z.string().trim().min(1, k("Şablonun adını yaz.")),
  description: z.string().trim().min(1, k("Kartta görünecek kısa açıklamayı yaz.")),
  category: z
    .string()
    .trim()
    .max(CATEGORY_MAX, limitError(k("En fazla {{max}} karakter."), CATEGORY_MAX)),
  example_questions: z.string(),
  system_prompt: z.string().trim().min(1, k("Asistanın talimatını yaz.")),
})

export type TemplateFormInput = z.input<typeof templateFormSchema>

export function templateFormValues(draft: Record<string, unknown> | undefined): TemplateFormInput {
  const text = (key: string) => (typeof draft?.[key] === "string" ? (draft[key] as string) : "")
  const questions = Array.isArray(draft?.example_questions) ? draft.example_questions.map(String) : []
  return {
    slug: text("slug"),
    name: text("name"),
    description: text("description"),
    category: text("category"),
    example_questions: questions.join("\n"),
    system_prompt: text("system_prompt"),
  }
}

/** Form → katalog sözlüğü: taslağın öteki alanları korunur; yeni şablonda model `strong`. */
export function toTemplateDocument(
  draft: Record<string, unknown> | undefined,
  v: TemplateFormInput
): Record<string, unknown> {
  return {
    ...(draft ?? { model: "strong" }),
    slug: v.slug.trim(),
    name: v.name.trim(),
    description: v.description.trim(),
    category: v.category.trim() || "Genel",
    example_questions: v.example_questions
      .split("\n")
      .map((q) => q.trim())
      .filter(Boolean),
    system_prompt: v.system_prompt.trim(),
  }
}

/** Merkezi sözlük kaydı (backend `clean_central` ile hizalı: yazılış 1–80, okunuş 1–200, alan listeden). */
export const CENTRAL_DOMAINS = ["abbreviation", "organization", "finance", "law", "unit", "technology", "word"] as const

export const centralLexiconSchema = z.object({
  term: z
    .string()
    .trim()
    .min(1, k("Yazılışı gir."))
    .max(TERM_MAX, limitError(k("Yazılış en fazla {{max}} karakter."), TERM_MAX)),
  reading: z
    .string()
    .trim()
    .min(1, k("Nasıl okunacağını yaz."))
    .max(READING_MAX, limitError(k("Okunuş en fazla {{max}} karakter."), READING_MAX)),
  caseSensitive: z.boolean(),
  stem: z.boolean(),
  domain: z.enum(CENTRAL_DOMAINS),
})

export type CentralLexiconForm = z.input<typeof centralLexiconSchema>

export const toCentralBody = (v: CentralLexiconForm) => ({
  term: v.term.trim(),
  reading: v.reading.trim(),
  case_sensitive: v.caseSensitive,
  stem: v.stem,
  domain: v.domain,
})

/** Kurum kısıtı (backend OpsLimitIn): değer 0 … `max` tam sayı (tek seferde en çok iki katı), gerekçe zorunlu
 * (denetim kaydı). Varsayılana dönüşte yalnızca gerekçe. Boş değer 0 sayılır. */
export const limitSchemaFor = (max: number, reset: boolean) =>
  z.object({
    value: reset
      ? z.string()
      : z.string().refine(
          (v) => {
            const n = Number(v)
            return Number.isInteger(n) && n >= 0 && n <= max
          },
          limitError(k("0 ile {{max}} arasında tam sayı gir."), max)
        ),
    reason: z
      .string()
      .trim()
      .min(REASON_MIN, limitError(k("Gerekçe en az {{min}} karakter."), REASON_MIN)),
  })

export type LimitFormValues = z.input<ReturnType<typeof limitSchemaFor>>
