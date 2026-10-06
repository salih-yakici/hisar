import { z } from "zod"

import { k } from "@/lib/i18n"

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
    .refine((v) => v === "" || number(v) <= 1_000_000_000, k("En fazla 1.000.000.000.")),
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
  reason: z.string().trim().min(3, k("Gerekçe en az 3 karakter.")).max(300, k("Gerekçe en fazla 300 karakter.")),
})

export type PriceInput = z.input<typeof priceSchema>

export const toPriceBody = (v: PriceInput) => ({
  price_in: Math.round(number(v.priceIn) * 10_000) / 10_000,
  price_out: Math.round(number(v.priceOut) * 10_000) / 10_000,
  reason: v.reason.trim(),
})
