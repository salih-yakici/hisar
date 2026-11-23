/** Günlük seriyi haftaya / aya toplar (Analitik trendleri). Hafta pazartesi başlar; anahtar o haftanın / ayın
 * ilk günü (YYYY-MM-DD). Sayısal alanlar toplanır. */
import { toLocalIsoDate } from "@/lib/dates"

type Granularity = "day" | "week" | "month"

export function bucketKey(day: string, granularity: Granularity): string {
  if (granularity === "day") return day
  const d = new Date(`${day}T00:00:00`)
  if (granularity === "month") return toLocalIsoDate(new Date(d.getFullYear(), d.getMonth(), 1))
  const monday = new Date(d)
  monday.setDate(d.getDate() - ((d.getDay() + 6) % 7))
  return toLocalIsoDate(monday)
}
