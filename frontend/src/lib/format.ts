/** Tarih ve sayı biçimi seçili dile göre (tr-TR / en-US; docs/10 tasarım kuralı 7). */
import { intlLocale, translate } from "@/lib/i18n"

const cache = new Map<string, Intl.DateTimeFormat | Intl.NumberFormat>()

/** Yerel ayar + seçenek başına tek biçimlendirici (dil değişince yenisi kurulur). */
export function dateFormat(options: Intl.DateTimeFormatOptions): Intl.DateTimeFormat {
  const key = `d|${intlLocale()}|${JSON.stringify(options)}`
  let f = cache.get(key)
  if (!f) cache.set(key, (f = new Intl.DateTimeFormat(intlLocale(), options)))
  return f as Intl.DateTimeFormat
}

export function numberFormat(options: Intl.NumberFormatOptions = {}): Intl.NumberFormat {
  const key = `n|${intlLocale()}|${JSON.stringify(options)}`
  let f = cache.get(key)
  if (!f) cache.set(key, (f = new Intl.NumberFormat(intlLocale(), options)))
  return f as Intl.NumberFormat
}

export const formatDateTime = (v: string | Date | null | undefined) =>
  v ? dateFormat({ dateStyle: "medium", timeStyle: "short" }).format(new Date(v)) : "—"
export const formatDate = (v: string | Date | null | undefined) =>
  v ? dateFormat({ dateStyle: "medium" }).format(new Date(v)) : "—"
export const formatNumber = (v: number | null | undefined) =>
  v == null ? "—" : numberFormat({ maximumFractionDigits: 0 }).format(v)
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

/** Tarayıcının bildiği IANA saat dilimi adları; `current` listede yoksa başa eklenir (kurumun saat dilimi seçicisi). */
export function timeZoneNames(current: string): string[] {
  const names = Intl.supportedValuesOf("timeZone")
  return names.includes(current) ? names : [current, ...names]
}
