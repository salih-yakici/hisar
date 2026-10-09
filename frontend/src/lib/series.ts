/** Günlük seriyi haftaya / aya toplar (Analitik trendleri). Hafta pazartesi başlar; anahtar o haftanın / ayın
 * ilk günü (YYYY-MM-DD). Sayısal alanlar toplanır. */
export type Granularity = "day" | "week" | "month"

const iso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`

export function bucketKey(day: string, granularity: Granularity): string {
  if (granularity === "day") return day
  const d = new Date(`${day}T00:00:00`)
  if (granularity === "month") return iso(new Date(d.getFullYear(), d.getMonth(), 1))
  const monday = new Date(d)
  monday.setDate(d.getDate() - ((d.getDay() + 6) % 7))
  return iso(monday)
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

/** [start, end] arası bütün günler (boş günler de görünsün). */
export function daysBetween(start: string, end: string): string[] {
  const out: string[] = []
  const d = new Date(`${start}T00:00:00`)
  const last = new Date(`${end}T00:00:00`)
  while (d <= last) {
    out.push(iso(d))
    d.setDate(d.getDate() + 1)
  }
  return out
}
