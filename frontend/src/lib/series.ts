/** Günlük seriyi haftaya / aya toplar (Analitik trendleri). Hafta pazartesi başlar; anahtar o haftanın / ayın
 * ilk günü (YYYY-MM-DD). Sayısal alanlar toplanır. */
import { toLocalIsoDate } from "@/lib/dates"

export type Granularity = "day" | "week" | "month"

export function bucketKey(day: string, granularity: Granularity): string {
  if (granularity === "day") return day
  const d = new Date(`${day}T00:00:00`)
  if (granularity === "month") return toLocalIsoDate(new Date(d.getFullYear(), d.getMonth(), 1))
  const monday = new Date(d)
  monday.setDate(d.getDate() - ((d.getDay() + 6) % 7))
  return toLocalIsoDate(monday)
}

export function bucket<T extends { day: string } & Record<string, number | string>>(
  rows: T[],
  granularity: Granularity
): T[] {
  if (granularity === "day") return rows
  const out = new Map<string, Record<string, number | string>>()
  for (const row of rows) {
    const key = bucketKey(row.day, granularity)
    const acc = out.get(key) ?? { day: key }
    for (const [k, v] of Object.entries(row)) {
      if (k !== "day" && typeof v === "number") acc[k] = ((acc[k] as number | undefined) ?? 0) + v
    }
    out.set(key, acc)
  }
  return [...out.values()] as T[]
}
