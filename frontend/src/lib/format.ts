/**
 * Tarih, sayı, yüzde ve süre biçimi seçili dile göre (tr-TR / en-US; docs/10 tasarım kuralı 7). `Intl` ve yerel ayar
 * adı yalnızca burada, `lib/dates.ts` ve `lib/download.ts`'te (S6).
 */
import type { ChartNumberFormat } from "@/lib/charts/chart-spec"
import { currentLanguage, type Language, translate } from "@/lib/i18n"

const INTL_LOCALE: Record<Language, string> = { tr: "tr-TR", en: "en-US" }

/** Seçili dilin `Intl` yerel ayarı. */
const intlLocale = () => INTL_LOCALE[currentLanguage()]

const dateCache = new Map<string, Intl.DateTimeFormat>()
const numberCache = new Map<string, Intl.NumberFormat>()

/** Yerel ayar + seçenek başına tek biçimlendirici (dil değişince yenisi kurulur). */
export function dateFormat(options: Intl.DateTimeFormatOptions): Intl.DateTimeFormat {
  const key = `d|${intlLocale()}|${JSON.stringify(options)}`
  let f = dateCache.get(key)
  if (!f) dateCache.set(key, (f = new Intl.DateTimeFormat(intlLocale(), options)))
  return f
}

export function numberFormat(options: Intl.NumberFormatOptions = {}): Intl.NumberFormat {
  const key = `n|${intlLocale()}|${JSON.stringify(options)}`
  let f = numberCache.get(key)
  if (!f) numberCache.set(key, (f = new Intl.NumberFormat(intlLocale(), options)))
  return f
}

/** "A, B ve C" / "A, B, and C" */
export const formatList = (items: string[]) => new Intl.ListFormat(intlLocale(), { type: "conjunction" }).format(items)

export const formatDateTime = (v: string | Date | null | undefined) =>
  v ? dateFormat({ dateStyle: "medium", timeStyle: "short" }).format(new Date(v)) : "—"
export const formatDate = (v: string | Date | null | undefined) =>
  v ? dateFormat({ dateStyle: "medium" }).format(new Date(v)) : "—"
/** Yalnızca tarih (YYYY-MM-DD, saatsiz takvim günü): yerel gece yarısı olarak okunur (`lib/dates.ts` deseni), UTC'nin
 * batısında bir gün önceye kaymaz. Zaman damgası için `formatDate`. */
export const formatCalendarDate = (v: string | null | undefined) =>
  v ? dateFormat({ dateStyle: "medium" }).format(new Date(`${v}T00:00:00`)) : "—"
const RELATIVE_UNITS = [
  ["day", 86_400],
  ["hour", 3_600],
  ["minute", 60],
] as const
/** "2 dk. önce", "dün"; bir dakikadan yeni olan "şimdi". */
export function formatRelative(v: string | Date, now = Date.now()): string {
  const seconds = Math.min(0, (new Date(v).getTime() - now) / 1000)
  const [unit, size] = RELATIVE_UNITS.find(([, s]) => -seconds >= s) ?? (["second", Infinity] as const)
  return new Intl.RelativeTimeFormat(intlLocale(), { numeric: "auto", style: "short" }).format(
    size === Infinity ? 0 : Math.ceil(seconds / size),
    unit
  )
}
export const formatNumber = (v: number | null | undefined) =>
  v == null ? "—" : numberFormat({ maximumFractionDigits: 0 }).format(v)
/** Ayar değeri (ör. modelin örnekleme parametresi 0,05): ondalık korunur, en çok 4 basamak. */
export const formatDecimal = (v: number) => numberFormat({ maximumFractionDigits: 4 }).format(v)
/** Harcama ve bütçe: platform para birimi (bileşenlerde lib/currency useFormatSpend). Küçük tutarlar kuruş altında
 * 0 görünmesin diye en çok 4 ondalık. */
export const formatSpend = (v: number | null | undefined, currency = "TRY") =>
  v == null
    ? "—"
    : numberFormat({
        style: "currency",
        currency,
        minimumFractionDigits: 2,
        maximumFractionDigits: v !== 0 && Math.abs(v) < 1 ? 4 : 2,
      }).format(v)

/**
 * Yüzde: `formatPercent(0.123)` ya da `formatPercent(3, 4)` (pay / bütün; bütün 0 ise "—"). Basamak tek kural:
 * %10'un altında 1, üstünde 0 ondalık; `digits` verilirse o.
 */
export function formatPercent(value: number, whole?: number, digits?: number): string {
  if (whole !== undefined && !whole) return "—"
  const ratio = whole === undefined ? value : value / whole
  const fraction = digits ?? (Math.abs(ratio) < 0.1 ? 1 : 0)
  return numberFormat({ style: "percent", maximumFractionDigits: fraction }).format(ratio)
}

/** Milisaniye → saniye sayısı (en çok 1 ondalık): 1500 → "1,5". Birim metinde ("{{n}} sn"). */
export const formatSeconds = (ms: number) => numberFormat({ maximumFractionDigits: 1 }).format(ms / 1000)

/** Saniye → saat göstergesi: 65 → "1:05", 3725 → "1:02:05". */
export function formatClock(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds))
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = String(total % 60).padStart(2, "0")
  return h ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`
}

/** Türkçe harf katlama (İ → i, I → ı), dil seçiminden bağımsız: kısa ad ve anahtar önerisi. */
export const lowerTr = (text: string) => text.toLocaleLowerCase("tr-TR")

/** Seçili dilde küçük harf (cümle içine giren etiket). */
export const lowerLocale = (text: string) => text.toLocaleLowerCase(intlLocale())

/** Seçili dilde metin karşılaştırma (sıralama). */
export const compareText = (a: string, b: string) => a.localeCompare(b, intlLocale())

/** 1536 → "1,5 KB" (1024 tabanı). Birim ile sayı arasında bölünmez boşluk. */
export function formatBytes(v: number | null | undefined): string {
  if (v == null) return "—"
  const units = [translate("bayt"), "KB", "MB", "GB"]
  let value = v
  let unit = 0
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024
    unit++
  }
  const n = numberFormat({ maximumFractionDigits: unit === 0 ? 0 : 1 }).format(value)
  return `${n}\u00a0${units[unit]}`
}

/** Kısa sayı (12,3 B): küçük sayılar olduğu gibi; seçili dilde. */
export const formatCompact = (n: number) =>
  Math.abs(n) < 10_000
    ? numberFormat().format(n)
    : numberFormat({ notation: "compact", maximumFractionDigits: 1 }).format(n)

/** Grafik sayı biçimi değer kümesi → `Intl` seçeneği; sabit tablo, sunumdaki Excel biçim koduyla aynı anlam
 * (`docgen/adapters/pptx_chart.py`). Serbest biçim dizesi yok (security koşul 10). */
const CHART_NUMBER: Record<ChartNumberFormat, Intl.NumberFormatOptions> = {
  number: { maximumFractionDigits: 3 },
  integer: { maximumFractionDigits: 0 },
  decimal: { minimumFractionDigits: 2, maximumFractionDigits: 2 },
  percent: { style: "percent", maximumFractionDigits: 0 },
  currency_try: { style: "currency", currency: "TRY", minimumFractionDigits: 2, maximumFractionDigits: 2 },
}
export const formatChartValue = (v: number, format: ChartNumberFormat) => numberFormat(CHART_NUMBER[format]).format(v)

/** Tarayıcının bildiği IANA saat dilimi adları; `current` listede yoksa başa eklenir (kurumun saat dilimi seçicisi). */
export function timeZoneNames(current: string): string[] {
  const names = Intl.supportedValuesOf("timeZone")
  return names.includes(current) ? names : [current, ...names]
}
