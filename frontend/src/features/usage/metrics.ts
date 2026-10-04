/** Kullanım sayılarının biçimi ve dönem karşılaştırması (saf, testli). */
const compact = new Intl.NumberFormat("tr-TR", { notation: "compact", maximumFractionDigits: 1 })
const whole = new Intl.NumberFormat("tr-TR")

export const formatCompact = (n: number) => (Math.abs(n) < 10_000 ? whole.format(n) : compact.format(n))

/** Önceki döneme göre değişim yüzdesi; önceki 0 ise null (sonsuz artış yerine "yeni"). */
export function percentChange(current: number, previous: number): number | null {
  if (previous === 0) return current === 0 ? 0 : null
  return Math.round(((current - previous) / previous) * 100)
}

export function formatChange(change: number | null): string {
  if (change === null) return "yeni"
  return `${change > 0 ? "+" : ""}${change}%`
}
