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
