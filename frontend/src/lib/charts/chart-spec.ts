/**
 * Sohbet grafik bloğu (`hisar-chart`): `ChartSpec` sürüm 1'in ön yüz karşılığı (SM, ADR-108 madde 3). Kaynak
 * `backend/modules/docgen/contract/chart.py` (yapı ve tavanlar) ve `modules/docgen/domain/chart.py` (anlam denetimi);
 * ikisine karşı ortak örnek kümesi testi (`chart-spec.test.ts`) aynı sonucu ister. Renk, URL ya da HTML alanı yoktur;
 * bilinmeyen alan okunmaz. Geçersiz blok `null` döner: cevap grafiksiz görünür (security koşul 10).
 */
import { z } from "zod"

/** Sözleşmedeki tavanlar (`CHART_*_MAX`); değiştiğinde iki taraf birlikte değişir (ortak örnek kümesi). */
const CHART_LIMITS = {
  categories: 24,
  series: 6,
  points: 200,
  text: 80,
  title: 120,
} as const

const CHART_NUMBER_FORMATS = ["number", "integer", "decimal", "percent", "currency_try"] as const
export type ChartNumberFormat = (typeof CHART_NUMBER_FORMATS)[number]

const CATEGORY_TYPES = ["column", "bar", "stacked_column", "line", "area", "pie", "doughnut"] as const
const PIE_TYPES: ReadonlySet<string> = new Set(["pie", "doughnut"])

/**
 * Hesap tablosunda formül ya da dış bağlantı sayılan başlangıçlar (`domain/text.py` `FORMULA_LEADS`, `LINK_LEADS`;
 * XlsxWriter `strings_to_formulas` / `strings_to_urls`): iki taraf aynı metni reddeder. Bağlantı başlangıcı büyük /
 * küçük harf duyarsız (Python `str.lower` ile aynı).
 */
const FORMULA_LEADS = ["=", "+", "-", "@", "\t", "\r", "\n", "{="]
const LINK_LEADS = ["http://", "https://", "ftp://", "ftps://", "mailto:", "internal:", "external:", "file://"]
const startsAsSheetToken = (s: string) => {
  const lower = s.toLowerCase()
  return FORMULA_LEADS.some((lead) => s.startsWith(lead)) || LINK_LEADS.some((lead) => lower.startsWith(lead))
}

/** Uzunluk kod noktasıyla (Python `len` ile aynı sayım). */
const length = (s: string) => [...s].length
const cell = (max: number) => z.string().refine((s) => s.trim() !== "" && length(s) <= max && !startsAsSheetToken(s))
const optionalCell = (max: number) => cell(max).nullish()

const common = {
  schema_version: z.literal(1),
  title: optionalCell(CHART_LIMITS.title),
  unit: optionalCell(CHART_LIMITS.text),
  number_format: z.enum(CHART_NUMBER_FORMATS).default("number"),
}

const categoryChart = z
  .object({
    ...common,
    type: z.enum(CATEGORY_TYPES),
    categories: z.array(cell(CHART_LIMITS.text)).min(1).max(CHART_LIMITS.categories),
    series: z
      .array(z.object({ name: cell(CHART_LIMITS.text), values: z.array(z.number()) }))
      .min(1)
      .max(CHART_LIMITS.series),
  })
  .refine((c) => new Set(c.categories).size === c.categories.length)
  .refine((c) => !PIE_TYPES.has(c.type) || c.series.length === 1)
  .refine((c) => c.series.every((s) => s.values.length === c.categories.length))

const scatterChart = z.object({
  ...common,
  type: z.literal("scatter"),
  series: z
    .array(
      z.object({
        name: cell(CHART_LIMITS.text),
        points: z
          .array(z.object({ x: z.number(), y: z.number() }))
          .min(1)
          .max(CHART_LIMITS.points),
      })
    )
    .min(1)
    .max(CHART_LIMITS.series),
})

const chartSpec = z.union([categoryChart, scatterChart])

export type ChartSpec = z.infer<typeof chartSpec>
export type CategoryChartSpec = z.infer<typeof categoryChart>
export type ScatterChartSpec = z.infer<typeof scatterChart>

/** Blok gövdesi (JSON metni) → doğrulanmış grafik; bozuk, tavanı aşan ya da anlamsız blok `null`. */
export function parseChartSpec(body: string): ChartSpec | null {
  try {
    const parsed = chartSpec.safeParse(JSON.parse(body))
    return parsed.success ? parsed.data : null
  } catch {
    return null
  }
}
