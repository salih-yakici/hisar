import { k } from "@/lib/i18n"

/** Tarih aralığı seçici: son N gün (bugün dahil), yerel tarihle. label çeviri anahtarı. */
export const RANGES = [
  { key: "7d", label: k("7 gün"), days: 7 },
  { key: "30d", label: k("30 gün"), days: 30 },
  { key: "90d", label: k("90 gün"), days: 90 },
  { key: "1y", label: k("1 yıl"), days: 365 },
] as const

export type RangeKey = (typeof RANGES)[number]["key"]

const iso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`

export function rangeFor(key: RangeKey, today: Date = new Date()): { start: string; end: string; days: number } {
  const days = RANGES.find((r) => r.key === key)?.days ?? 30
  const start = new Date(today)
  start.setDate(start.getDate() - (days - 1))
  return { start: iso(start), end: iso(today), days }
}
