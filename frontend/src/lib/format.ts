/** Tarih ve sayı biçimi tr-TR (docs/10 tasarım kuralı 7). */
const LOCALE = "tr-TR"

const dateTime = new Intl.DateTimeFormat(LOCALE, { dateStyle: "medium", timeStyle: "short" })
const date = new Intl.DateTimeFormat(LOCALE, { dateStyle: "medium" })
const integer = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 0 })
const money = new Intl.NumberFormat(LOCALE, { style: "currency", currency: "USD", maximumFractionDigits: 2 })

export const formatDateTime = (v: string | Date | null | undefined) => (v ? dateTime.format(new Date(v)) : "—")
export const formatDate = (v: string | Date | null | undefined) => (v ? date.format(new Date(v)) : "—")
export const formatNumber = (v: number | null | undefined) => (v == null ? "—" : integer.format(v))
/** LiteLLM harcamaları USD cinsinden gelir. */
export const formatSpend = (v: number | null | undefined) => (v == null ? "—" : money.format(v))

const decimal = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 1 })
const UNITS = ["bayt", "KB", "MB", "GB"]

/** 1536 → "1,5 KB" (1024 tabanı, tr-TR). Birim ile sayı arasında bölünmez boşluk. */
export function formatBytes(v: number | null | undefined): string {
  if (v == null) return "—"
  let value = v
  let unit = 0
  while (value >= 1024 && unit < UNITS.length - 1) {
    value /= 1024
    unit++
  }
  return `${unit === 0 ? integer.format(value) : decimal.format(value)}\u00a0${UNITS[unit]}`
}
